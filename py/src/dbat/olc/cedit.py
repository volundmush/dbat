"""The configuration editor, as libs/dbat/src/olc/cedit.cpp: its options, the editor, and what loading and saving the
config file use.

Every configuration option is one row of CEDIT_OPTIONS, in the order the config file lists them. The row drives the
editor's menu line and prompt, load_config()'s parsing (config_load_option()) and save_config()'s output.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto

from dbat.consts import (
    MAX_INPUT_LENGTH,
    AdminLevel,
    ConnectionState,
    CreationMethod,
    LogLevel,
    SaveKind,
)
from dbat.entities import Zone
from dbat.entities.location import Location, means_place
from dbat.game_enum import member_or
from dbat.olc.editor import Editor, text_or_undefined, yes_or_no
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.text_editor import TextSlot, smash_tilde
from dbat.storage import etc, history
from dbat.storage.files import TextFile
from dbat.structs import Config, GameWorld
from dbat.systems.spec_assign import assign_rooms
from dbat.util.asserts import nn
from dbat.util.cint import INT32_MAX
from dbat.util.cscan import c_strtod, strtof_prefix
from dbat.util.ctype import SPACES, is_space
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import parse_int, take_int
from dbat.value_semantics import assign
from dbat.vnum import raw_or_none, room_vnum, vnum_or_none
lazy from dbat.net.session import GameSession

__all__ = ["CEDIT_OPTIONS", "ConfigEditor", "ConfigOption", "OptionType", "config_load_option", "config_text",
           "install_config", "save_config", "start_config_editor"]  # fmt: skip

UINT16_MAX = 65535


class OptionType(Enum):
    BOOL = auto()  # bool, toggled from the menu
    INT = auto()  # int
    ROOM = auto()  # room_vnum that must exist
    METHOD = auto()  # int, an index into creation_methods[]
    PORT = auto()  # uint16_t
    FLOAT = auto()  # float
    MSG = auto()  # str, one line stored with a trailing "\r\n"
    STR = auto()  # str, one line, may be empty
    TEXT = auto()  # str, several lines ending in "~" in the file, may be empty


CT_BOOL, CT_INT, CT_ROOM, CT_METHOD, CT_PORT, CT_FLOAT, CT_MSG, CT_STR, CT_TEXT = OptionType


@dataclass(frozen=True, slots=True)
class ConfigOption:
    key: str  # config file key
    type: OptionType
    field: str  # where the option is in a Config: "play.pk_allowed"
    comment: str = ""  # comment lines written before it in the file, if any
    or_none: bool = False  # a CT_ROOM option that may be none (a donation room): none reads and writes as -1
    section: str = ""  # starts this section of the file
    noblank: bool = False  # no blank line after it in the file
    old_admlevel: bool = False  # the file may hold an old-style level (level_cap and up)
    range: bool = False  # min/max apply
    min: int = 0
    max: int = 0
    menu: str = ""  # the submenu (its main menu key) and the key in it; "" if not edited
    choice: str = ""
    label: str = ""  # menu text, padded, before the ": "
    suffix: str = ""  # menu text after the value
    prompt: str = ""
    note: str = ""  # sent after it is toggled

    def get(self, c: Config) -> object:
        """The option's value in c."""
        holder, name = self._holder(c)
        v = getattr(holder, name)
        return v.id if isinstance(v, CreationMethod) else v

    def set(self, c: Config, value: object) -> None:
        holder, name = self._holder(c)
        if self.type == CT_METHOD:
            assert isinstance(value, int)
            value = member_or(CreationMethod, value, CreationMethod.METHOD_1, "the game's configuration")
        setattr(holder, name, value)

    def _holder(self, c: Config) -> tuple[object, str]:
        section, name = self.field.split(".")
        return getattr(c, section), name

    def is_string(self) -> bool:
        return self.type in (CT_MSG, CT_STR, CT_TEXT)

    def room_number(self, c: Config) -> int:
        """A CT_ROOM option's room, as a number: -1 for none."""
        v = self.get(c)
        assert isinstance(v, Location)
        return raw_or_none(v.vnum)

    def set_room(self, g: GameWorld, c: Config, n: int) -> None:
        self.set(c, g.at(vnum_or_none(room_vnum, n) if self.or_none else n))

    def described(self) -> Field:
        """The option as the field tables describe it"""
        kind = {
            CT_BOOL: FieldKind.TOGGLE, CT_FLOAT: FieldKind.DECIMAL, CT_ROOM: FieldKind.VNUM,
            CT_METHOD: FieldKind.CHOICE, CT_MSG: FieldKind.TEXT, CT_STR: FieldKind.TEXT, CT_TEXT: FieldKind.TEXT_BLOCK,
        }.get(self.type, FieldKind.NUMBER)  # fmt: skip
        return Field(self.field, kind, self.label.strip() or self.key,
                     choices=CreationMethod if self.type == CT_METHOD else None,
                     low=self.min if self.range else None, high=self.max if self.range else None)  # fmt: skip


INT_MAX = INT32_MAX

CEDIT_OPTIONS: tuple[ConfigOption, ...] = (
    ConfigOption(
        key="pk_allowed",
        comment="* Is player killing allowed on the mud?\n",
        type=CT_BOOL,
        field="play.pk_allowed",
        section="Game Play Options",
        menu="G",
        choice="A",
        label="Player Killing Allowed  ",
    ),
    ConfigOption(
        key="pt_allowed",
        comment="* Is player thieving allowed on the mud?\n",
        type=CT_BOOL,
        field="play.pt_allowed",
        menu="G",
        choice="B",
        label="Player Thieving Allowed ",
    ),
    ConfigOption(
        key="level_can_shout",
        comment="* What is the minimum level a player can shout/gossip/etc?\n",
        type=CT_INT,
        field="play.level_can_shout",
        menu="G",
        choice="C",
        label="Minimum Level To Shout  ",
        prompt="Enter the minimum level a player must be to shout, gossip, etc : ",
    ),
    ConfigOption(
        key="holler_move_cost",
        comment="* How many movement points does shouting cost the player?\n",
        type=CT_INT,
        field="play.holler_move_cost",
        menu="G",
        choice="D",
        label="Holler Move Cost        ",
        prompt="Enter the amount it costs (in move points) to holler : ",
    ),
    ConfigOption(
        key="tunnel_size",
        comment="* How many players can fit in a tunnel?\n",
        type=CT_INT,
        field="play.tunnel_size",
        menu="G",
        choice="E",
        label="Tunnel Size             ",
        prompt="Enter the maximum number of people allowed in a tunnel : ",
    ),
    ConfigOption(
        key="max_exp_gain",
        comment="* Maximum experience gainable per kill?\n",
        type=CT_INT,
        field="play.max_exp_gain",
        menu="G",
        choice="F",
        label="Maximum Experience Gain ",
        prompt="Enter the maximum gain of experience per kill for players : ",
    ),
    ConfigOption(
        key="max_exp_loss",
        comment="* Maximum experience loseable per death?\n",
        type=CT_INT,
        field="play.max_exp_loss",
        menu="G",
        choice="G",
        label="Maximum Experience Loss ",
        prompt="Enter the maximum loss of experience per death for players : ",
    ),
    ConfigOption(
        key="max_npc_corpse_time",
        comment="* Number of tics before NPC corpses decompose.\n",
        type=CT_INT,
        field="play.max_npc_corpse_time",
        menu="G",
        choice="H",
        label="Max Time for NPC Corpse ",
        prompt="Enter the number of tics before NPC corpses decompose : ",
    ),
    ConfigOption(
        key="max_pc_corpse_time",
        comment="* Number of tics before PC corpses decompose.\n",
        type=CT_INT,
        field="play.max_pc_corpse_time",
        menu="G",
        choice="I",
        label="Max Time for PC Corpse  ",
        prompt="Enter the number of tics before PC corpses decompose : ",
    ),
    ConfigOption(
        key="idle_void",
        comment="* Number of tics before a PC is sent to the void.\n",
        type=CT_INT,
        field="play.idle_void",
        menu="G",
        choice="J",
        label="Tics before PC sent to void ",
        prompt="Enter the number of tics before PC's are sent to the void (idle) : ",
    ),
    ConfigOption(
        key="idle_rent_time",
        comment="* Number of tics before a PC is autorented.\n",
        type=CT_INT,
        field="play.idle_rent_time",
        menu="G",
        choice="K",
        label="Tics before PC is autosaved ",
        prompt="Enter the number of tics before PC's are automatically rented and forced to quit : ",
    ),
    ConfigOption(
        key="idle_max_level",
        comment="* Admin level and above of players whom are immune to idle penalties.\n",
        type=CT_INT,
        field="play.idle_max_level",
        old_admlevel=True,
        menu="G",
        choice="L",
        label="Level Immune To IDLE        ",
        prompt="Enter the level a player must be to become immune to IDLE : ",
    ),
    ConfigOption(
        key="dts_are_dumps",
        comment="* Should the items in death traps be junked automatically?\n",
        type=CT_BOOL,
        field="play.dts_are_dumps",
        menu="G",
        choice="M",
        label="Death Traps Junk Items      ",
    ),
    ConfigOption(
        key="load_into_inventory",
        comment="* When an immortal loads an object, should it load into their inventory?\n",
        type=CT_BOOL,
        field="play.load_into_inventory",
        menu="G",
        choice="N",
        label="Objects Load Into Inventory ",
    ),
    ConfigOption(
        key="track_through_doors",
        comment="* Should PC's be able to track through hidden or closed doors?\n",
        type=CT_BOOL,
        field="play.track_through_doors",
        menu="G",
        choice="O",
        label="Track Through Doors         ",
    ),
    ConfigOption(
        key="level_cap",
        comment="* What is the level that cannot be attained?\n",
        type=CT_INT,
        field="play.level_cap",
        menu="G",
        choice="R",
        label="Unattainable Level          ",
        prompt="Enter the number a character cannot level to : ",
    ),
    ConfigOption(
        key="stack_mobs",
        comment="* Stack mobiles when showing contents of rooms?\n",
        type=CT_BOOL,
        field="play.stack_mobs",
        menu="G",
        choice="1",
        label="Stack Mobiles in room descs ",
    ),
    ConfigOption(
        key="stack_objs",
        comment="* Stack objects when showing contents of rooms?\n",
        type=CT_BOOL,
        field="play.stack_objs",
        menu="G",
        choice="2",
        label="Stack Objects in room descs ",
    ),
    ConfigOption(
        key="mob_fighting",
        comment="* Allow aggressive mobs to attack other mobs?\n",
        type=CT_BOOL,
        field="play.mob_fighting",
        menu="G",
        choice="3",
        label="Allow mobs to fight mobs    ",
    ),
    ConfigOption(
        key="disp_closed_doors",
        comment="* Should closed doors be shown on autoexit / exit?\n",
        type=CT_BOOL,
        field="play.disp_closed_doors",
        menu="G",
        choice="P",
        label="Display Closed Doors        ",
    ),
    ConfigOption(
        key="reroll_stats",
        comment="* Should players be able to reroll stats at creation?\n",
        type=CT_BOOL,
        field="play.reroll_player",
        menu="N",
        choice="B",
        label="Players can reroll stats on creation ",
    ),
    ConfigOption(
        key="initial_points",
        comment="* How many points in players initial points pool if using point pool creation?\n",
        type=CT_INT,
        field="play.initial_points",
        range=True,
        min=0,
        max=INT_MAX,
        menu="N",
        choice="C",
        label="Number of points in initial points pool for pool generation methods ",
        suffix=" ",
        prompt="Enter size of initial points pool. (0 or greater). ",
    ),
    ConfigOption(
        key="compression",
        comment="* Should compression be used if the client supports it?\n",
        type=CT_BOOL,
        field="play.enable_compression",
        menu="G",
        choice="8",
        label="Allow MCCP2 stream compression (recommended)",
    ),
    ConfigOption(
        key="enable_languages",
        comment="* Should spoken languages be used?\n",
        type=CT_BOOL,
        field="play.enable_languages",
        menu="G",
        choice="9",
        label="Allow spoken languages ",
    ),
    ConfigOption(
        key="all_items_unique",
        comment="* Should all items be treated as unique?\n",
        type=CT_BOOL,
        field="play.all_items_unique",
        menu="G",
        choice="S",
        label="Treat all Objects as Unique ",
    ),
    ConfigOption(
        key="exp_multiplier",
        comment="* Amount of in game experience multiplier.\n",
        type=CT_FLOAT,
        field="play.exp_multiplier",
        menu="G",
        choice="T",
        label="Experience multiplier       ",
        prompt="Enter the multiplier a player will receive to experience gained : ",
    ),
    ConfigOption(
        key="combat_lessons",
        comment="* Should fights pay experience as they go, and none for a foe that can't fight back?\n",
        type=CT_BOOL,
        field="play.combat_lessons",
        menu="G",
        choice="U",
        label="Combat lessons          ",
    ),
    ConfigOption(
        key="ok",
        comment="* Text sent to players when OK is all that is needed.\n",
        type=CT_MSG,
        field="play.OK",
        menu="G",
        choice="4",
        label="OK Message Text         ",
        prompt="Enter the OK message : ",
    ),
    ConfigOption(
        key="noperson",
        comment="* Text sent to players when noone is available.\n",
        type=CT_MSG,
        field="play.NOPERSON",
        menu="G",
        choice="5",
        label="NOPERSON Message Text   ",
        prompt="Enter the NOPERSON message : ",
    ),
    ConfigOption(
        key="noeffect",
        comment="* Text sent to players when an effect fails.\n",
        type=CT_MSG,
        field="play.NOEFFECT",
        noblank=True,
        menu="G",
        choice="6",
        label="NOEFFECT Message Text   ",
        prompt="Enter the NOEFFECT message : ",
    ),
    ConfigOption(
        key="free_rent",
        comment=(
            "* Should the MUD allow you to 'rent' for free?  (i.e. if you just quit,\n"
            "* your objects are saved at no cost, as in Merc-type MUDs.)\n"
        ),
        type=CT_BOOL,
        field="csd.free_rent",
        section="Rent/Crashsave Options",
        menu="C",
        choice="A",
        label="Free Rent          ",
    ),
    ConfigOption(
        key="max_obj_save",
        comment="* Maximum number of items players are allowed to rent.\n",
        type=CT_INT,
        field="csd.max_obj_save",
        menu="C",
        choice="B",
        label="Max Objects Saved  ",
        prompt="Enter the maximum number of items players can rent : ",
    ),
    ConfigOption(
        key="min_rent_cost",
        comment="* Receptionist's surcharge on top of item costs.\n",
        type=CT_INT,
        field="csd.min_rent_cost",
        menu="C",
        choice="C",
        label="Minimum Rent Cost  ",
        prompt="Enter the surcharge on top of item costs : ",
    ),
    ConfigOption(
        key="auto_save",
        comment="* Should the game automatically save people?\n",
        type=CT_BOOL,
        field="csd.auto_save",
        menu="C",
        choice="D",
        label="Auto Save          ",
    ),
    ConfigOption(
        key="autosave_time",
        comment="* If auto_save = 1, how often (in minutes) should the game save people's objects?\n",
        type=CT_INT,
        field="csd.autosave_time",
        menu="C",
        choice="E",
        label="Auto Save Time     ",
        suffix=" minute(s)",
        prompt="Enter how often (in minutes) should the MUD save players : ",
    ),
    ConfigOption(
        key="crash_file_timeout",
        comment="* Lifetime of crashfiles and force-rent (idlesave) files in days.\n",
        type=CT_INT,
        field="csd.crash_file_timeout",
        menu="C",
        choice="F",
        label="Crash File Timeout ",
        suffix=" day(s)",
        prompt="Enter the lifetime of crash and idlesave files (days) : ",
    ),
    ConfigOption(
        key="rent_file_timeout",
        comment="* Lifetime of normal rent files in days.\n",
        type=CT_INT,
        field="csd.rent_file_timeout",
        menu="C",
        choice="G",
        label="Rent File Timeout  ",
        suffix=" day(s)",
        prompt="Enter the lifetime of normal rent files (days) : ",
    ),
    ConfigOption(
        key="mortal_start_room",
        comment="* The virtual number of the room that mortals should enter at.\n",
        type=CT_ROOM,
        field="room_nums.mortal_start_room",
        section="Room Numbers",
        menu="R",
        choice="A",
        label="Mortal Start Room   ",
        prompt="Enter the room's vnum where mortals should load into : ",
    ),
    ConfigOption(
        key="immort_start_room",
        comment="* The virtual number of the room that immorts should enter at.\n",
        type=CT_ROOM,
        field="room_nums.immort_start_room",
        menu="R",
        choice="B",
        label="Immortal Start Room ",
        prompt="Enter the room's vnum where immortals should load into : ",
    ),
    ConfigOption(
        key="frozen_start_room",
        comment="* The virtual number of the room that frozen people should enter at.\n",
        type=CT_ROOM,
        field="room_nums.frozen_start_room",
        menu="R",
        choice="C",
        label="Frozen Start Room   ",
        prompt="Enter the room's vnum where frozen people should load into : ",
    ),
    ConfigOption(
        key="donation_room_1",
        comment=(
            "* The virtual numbers of the donation rooms.  Note: Add donation rooms\n"
            "* sequentially (1 & 2 before 3). If you don't, you might not be able to\n"
            "* donate. Use -1 for 'no such room'.\n"
        ),
        type=CT_ROOM,
        field="room_nums.donation_room_1",
        or_none=True,
        noblank=True,
        menu="R",
        choice="1",
        label="Donation Room #1    ",
        prompt="Enter the vnum for donation room #1 : ",
    ),
    ConfigOption(
        key="donation_room_2",
        comment="",
        type=CT_ROOM,
        field="room_nums.donation_room_2",
        or_none=True,
        noblank=True,
        menu="R",
        choice="2",
        label="Donation Room #2    ",
        prompt="Enter the vnum for donation room #2 : ",
    ),
    ConfigOption(
        key="donation_room_3",
        comment="",
        type=CT_ROOM,
        field="room_nums.donation_room_3",
        or_none=True,
        menu="R",
        choice="3",
        label="Donation Room #3    ",
        prompt="Enter the vnum for donation room #3 : ",
    ),
    ConfigOption(
        key="DFLT_PORT",
        comment=(
            "* This is the default port on which the game should run if no port is\n"
            "* given on the command-line.  NOTE WELL: If you're using the\n"
            "* 'autorun' script, the port number there will override this setting.\n"
            "* Change the PORT= line in autorun instead of (or in addition to)\n"
            "* changing this.\n"
        ),
        type=CT_PORT,
        field="operation.DFLT_PORT",
        section="Game Operation Options",
        range=True,
        min=1,
        max=UINT16_MAX,
        menu="O",
        choice="A",
        label="Default Port ",
        prompt="Enter the default port number : ",
    ),
    ConfigOption(
        key="DFLT_IP",
        comment="* IP address to which the MUD should bind.\n",
        type=CT_STR,
        field="operation.DFLT_IP",
        menu="O",
        choice="B",
        label="Default IP   ",
        prompt="Enter the default IP Address : ",
    ),
    ConfigOption(
        key="DFLT_DIR",
        comment="* default directory to use as data directory.\n",
        type=CT_STR,
        field="operation.DFLT_DIR",
        menu="O",
        choice="C",
        label="Default Directory   ",
        prompt="Enter the default directory : ",
    ),
    ConfigOption(
        key="LOGNAME",
        comment="* What file to log messages to (ex: 'log/syslog').\n",
        type=CT_STR,
        field="operation.LOGNAME",
        menu="O",
        choice="D",
        label="Logfile Name        ",
        prompt="Enter the name of the logfile : ",
    ),
    ConfigOption(
        key="max_playing",
        comment="* Maximum number of players allowed before game starts to turn people away.\n",
        type=CT_INT,
        field="operation.max_playing",
        menu="O",
        choice="E",
        label="Max Players         ",
        prompt="Enter the maximum number of players : ",
    ),
    ConfigOption(
        key="max_filesize",
        comment="* Maximum size of bug, typo, and idea files in bytes (to prevent bombing).\n",
        type=CT_INT,
        field="operation.max_filesize",
        menu="O",
        choice="F",
        label="Max Filesize        ",
        prompt="Enter the maximum size of the logs : ",
    ),
    ConfigOption(
        key="max_bad_pws",
        comment="* Maximum number of password attempts before disconnection.\n",
        type=CT_INT,
        field="operation.max_bad_pws",
        menu="O",
        choice="G",
        label="Max Bad Pws         ",
        prompt="Enter the maximum number of password attempts : ",
    ),
    ConfigOption(
        key="siteok_everyone",
        comment="* Is the site ok for everyone except those that are banned?\n",
        type=CT_BOOL,
        field="operation.siteok_everyone",
        menu="O",
        choice="H",
        label="Site Ok Everyone    ",
    ),
    ConfigOption(
        key="use_new_socials",
        comment="* If you want to use the original social file format\n* and disable Aedit, set to 0, otherwise, 1.\n",
        type=CT_BOOL,
        field="operation.use_new_socials",
        menu="O",
        choice="J",
        label="Use new socials file",
        note="Please note that using the stock social file will disable AEDIT.\r\n",
    ),
    ConfigOption(
        key="nameserver_is_slow",
        comment="* Unused: sites are always recorded as numeric addresses.\n",
        type=CT_BOOL,
        field="operation.nameserver_is_slow",
        menu="O",
        choice="I",
        label="Name Server Is Slow ",
    ),
    ConfigOption(
        key="auto_save_olc",
        comment="* Should OLC autosave to disk (1) or save internally (0).\n",
        type=CT_BOOL,
        field="operation.auto_save_olc",
        menu="O",
        choice="K",
        label="OLC autosave to disk",
    ),
    ConfigOption(
        key="MENU",
        comment="* The entrance/exit menu.\n",
        type=CT_TEXT,
        field="operation.MENU",
        menu="O",
        choice="L",
        label="Main Menu           ",
        prompt="Enter the new MENU :\r\n\r\n",
    ),
    ConfigOption(
        key="WELC_MESSG",
        comment="* The welcome message.\n",
        type=CT_TEXT,
        field="operation.WELC_MESSG",
        menu="O",
        choice="M",
        label="Welcome Message     ",
        prompt="Enter the new welcome message :\r\n\r\n",
    ),
    ConfigOption(
        key="START_MESSG",
        comment="* NEWBIE start message.\n",
        type=CT_TEXT,
        field="operation.START_MESSG",
        menu="O",
        choice="N",
        label="Start Message       ",
        prompt="Enter the new newbie start message :\r\n\r\n",
    ),
    ConfigOption(
        key="use_autowiz",
        comment=(
            "* Should the game automatically create a new wizlist/immlist every time\n"
            "* someone immorts, or is promoted to a higher (or lower) god level?\n"
        ),
        type=CT_BOOL,
        field="autowiz.use_autowiz",
        section="Autowiz Options",
        menu="A",
        choice="A",
        label="Use the autowiz        ",
    ),
    ConfigOption(
        key="min_wizlist_lev",
        comment="* If yes, what is the lowest level which should be on the wizlist?\n",
        type=CT_INT,
        field="autowiz.min_wizlist_lev",
        old_admlevel=True,
        range=True,
        min=0,
        max=AdminLevel.IMPLEMENTOR,
        menu="A",
        choice="B",
        label="Minimum wizlist level  ",
        prompt="Enter the minimum level for players to appear on the wizlist : ",
    ),
    ConfigOption(
        key="allow_multiclass",
        comment="* Should characters be allowed to advance in multiple classes?\n",
        type=CT_BOOL,
        field="advance.allow_multiclass",
        section="Character Advancement Options",
        menu="D",
        choice="A",
        label="Allow multiclass       ",
    ),
    ConfigOption(
        key="allow_prestige",
        comment="* Should characters be allowed to advance in prestige classes?\n",
        type=CT_BOOL,
        field="advance.allow_prestige",
        menu="D",
        choice="B",
        label="Allow Prestige Classes ",
    ),
    ConfigOption(
        key="pulse_viol",
        comment="*Speed of Violence system. 0 - 10 (10) being the slowest.\n",
        type=CT_INT,
        field="ticks.pulse_violence",
        section="Game Speed Options",
        range=True,
        min=0,
        max=10,
        menu="T",
        choice="A",
        label="Pulse Violence Time  ",
        prompt="Enter the Speed of the violence system (1 - 10) 10 = Slowest : ",
    ),
    ConfigOption(
        key="pulse_mobile",
        comment="*Speed of Mobile actions. 0 - 20 (20) being the slowest.\n",
        type=CT_INT,
        field="ticks.pulse_mobile",
        range=True,
        min=1,
        max=20,
        menu="T",
        choice="B",
        label="Mobile Action Time   ",
        prompt="Enter the Speed of the Mobile Actions (1 - 20) 20 = Slowest : ",
    ),
    ConfigOption(
        key="pulse_zone",
        comment="*Zone updates. 0 - 20 (20) being the slowest.\n",
        type=CT_INT,
        field="ticks.pulse_zone",
        range=True,
        min=1,
        max=20,
        menu="T",
        choice="C",
        label="Zone Time            ",
        prompt="Enter Zone update time : ",
    ),
    ConfigOption(
        key="pulse_autosave",
        comment="*Autosave. 0 - 100 (100) being the slowest.\n",
        type=CT_INT,
        field="ticks.pulse_autosave",
        range=True,
        min=1,
        max=100,
        menu="T",
        choice="D",
        label="Autosave Time        ",
        prompt="Enter time for autosaving : ",
    ),
    ConfigOption(
        key="pulse_idlepwd",
        comment="*Idling passwords. 0 - 30 (30) being the slowest.\n",
        type=CT_INT,
        field="ticks.pulse_idlepwd",
        range=True,
        min=2,
        max=30,
        menu="T",
        choice="E",
        label="Idle Password Time   ",
        prompt="Enter the time to kill connection waiting for password : ",
    ),
    ConfigOption(
        key="pulse_sanity",
        comment="*Sanity check time.. 0 - 50 (50) being the slowest.\n",
        type=CT_INT,
        field="ticks.pulse_sanity",
        range=True,
        min=1,
        max=50,
        menu="T",
        choice="F",
        label="Sanity Check Time    ",
        prompt="Enter the sanity check time : ",
    ),
    ConfigOption(
        key="pulse_usage",
        comment="*Usage time.  0 - 10 (10) being the slowest in minutes.\n",
        type=CT_INT,
        field="ticks.pulse_usage",
        range=True,
        min=0,
        max=10,
        menu="T",
        choice="G",
        label="Usage Check Time     ",
        prompt="Enter the usage check time : ",
    ),
    ConfigOption(
        key="pulse_timesave",
        comment="*Timesaving. 0 - 50 (50) being the slowest in minutes.\n",
        type=CT_INT,
        field="ticks.pulse_timesave",
        range=True,
        min=1,
        max=50,
        menu="T",
        choice="H",
        label="Timesave Time        ",
        prompt="Enter timesave : ",
    ),
    ConfigOption(
        key="pulse_current",
        comment="*Current update time. 0 - 30 (30) being the slowest.\n",
        type=CT_INT,
        field="ticks.pulse_current",
        range=True,
        min=0,
        max=30,
        menu="T",
        choice="I",
        label="Currents Update Time ",
        prompt="Enter Current update time : ",
    ),
    ConfigOption(
        key="method",
        comment="*Character creation method.\n",
        type=CT_METHOD,
        field="creation.method",
        range=True,
        min=0,
        max=len(CreationMethod) - 1,
        menu="N",
        choice="A",
        label="Character Creation Method ",
    ),
)


fields(Config, *(o.described() for o in CEDIT_OPTIONS if o.menu))


def _option_keyed(tag: str) -> ConfigOption | None:
    """The option the config file calls tag, or None."""
    return next((o for o in CEDIT_OPTIONS if tag.lower() == o.key.lower()), None)


def config_load_option(g: GameWorld, tag: str, value: str, read_text: Callable[[str], str]) -> None:
    """Called by load_config() for each "tag = value" line of the config file (read_text(what) reads a "~" text
    from it); LoadError if a text runs out."""
    o = _option_keyed(tag)
    if o is None:
        for old in ("auto_level", "immort_level_ok"):
            if tag.lower() == old.lower():
                mud_log(f"Ignoring obsolete config option {old}")
        return

    c = g.config_info
    match o.type:
        case OptionType.BOOL:
            o.set(c, parse_int(value) != 0)  # as atoi(), and the game only asked whether it was 0
        case OptionType.ROOM:
            o.set_room(g, c, parse_int(value))  # as atoi()
        case OptionType.INT | OptionType.METHOD:
            num = parse_int(value)  # as atoi()
            if o.old_admlevel and num >= c.play.level_cap:
                num += 1 - c.play.level_cap
            o.set(c, num)
        case OptionType.PORT:
            o.set(c, parse_int(value) & 0xFFFF)
        case OptionType.FLOAT:
            o.set(c, c_strtod(value))
        case OptionType.MSG:
            o.set(c, f"{value}\r\n")
        case OptionType.STR:
            o.set(c, value)
        case OptionType.TEXT:
            o.set(c, read_text(f"config option {o.key}"))


def install_config(g: GameWorld, config: Config) -> None:
    """An edited copy put in place of the configuration (cedit's save, and the admin panel's)."""
    # see if we need to reassign spec procs on rooms
    reassign = g.config_info.play.dts_are_dumps != config.play.dts_are_dumps
    config.CONFFILE = g.config_info.CONFFILE
    assign(g.config_info, config)
    if reassign:  # if we changed the dts to/from dumps, reassign - Welcor
        _reassign_rooms(g)
    g.mark_unsaved(None, SaveKind.CFG)


def save_config(g: GameWorld, zone: Zone | None = None) -> bool:
    """Writes the configuration into the database; False if it couldn't (and it stays listed as unsaved)."""
    if not etc.save_config(g):
        return False  # still listed as unsaved
    if g.is_unsaved(None, SaveKind.CFG):
        g.mark_saved(None, SaveKind.CFG)
    return True


def config_text(g: GameWorld) -> str:
    """The configuration as its file, etc/config, has it (dbat.export's)."""
    out = TextFile(g.config_info.CONFFILE)
    out.write(
        "* This file is autogenerated by OasisOLC (CEdit).\n"
        "* Please note the following information about this file's format.\n"
        "*\n"
        "* - If variable is a yes/no or true/false based variable, use 1's and 0's\n"
        "*   where YES or TRUE = 1 and NO or FALSE = 0.\n"
        "* - Variable names in this file are case-insensitive.  Variable values\n"
        "*   are not case-insensitive.\n"
        "* -----------------------------------------------------------------------\n"
        "* Lines starting with * are comments, and are not parsed.\n"
        "* -----------------------------------------------------------------------\n\n"
    )
    c = g.config_info
    first = True
    for o in CEDIT_OPTIONS:
        if o.section:
            out.print(f"{'' if first else '\n\n\n'}* [ {o.section} ]\n")
        first = False
        v = o.get(c)
        if o.is_string() and not v:
            continue
        if o.comment:
            out.write(o.comment)
        match o.type:
            case OptionType.BOOL:
                out.print(f"{o.key} = {int(bool(v))}\n")
            case OptionType.ROOM:
                out.print(f"{o.key} = {o.room_number(c)}\n")
            case OptionType.INT | OptionType.METHOD | OptionType.PORT:
                assert isinstance(v, int)
                out.print(f"{o.key} = {v}\n")
            case OptionType.FLOAT:
                assert isinstance(v, float)
                out.print(f"{o.key} = {v:.2f}\n")
            case OptionType.MSG | OptionType.STR:
                assert isinstance(v, str)
                out.print(f"{o.key} = {v.replace('\r', '')}\n")
            case OptionType.TEXT:
                assert isinstance(v, str)
                out.write(f"{o.key} = \n{v.replace('\r', '')}~\n")
        if not o.noblank:
            out.write("\n")

    return out.text


# ---- the configuration editor ----


def _reassign_rooms(g: GameWorld) -> None:
    for vnum in g.rooms.vnums():  # remove old funcs
        room = g.room(vnum)  # room_set_func()
        if room is not None:
            room.func = None
    assign_rooms(g)  # reassign spec_procs


def _whole_number(typed: str) -> int | None:
    """An integer, with trailing spaces only"""
    taken = take_int(typed)  # as strtol() read it
    if taken is None or not all(is_space(c) for c in taken[1]):
        return None
    read = taken[0]  # held to a long long's range, so past an int
    if read < -(2**31) or read > INT_MAX:
        return None
    return read


def _real_number(text: str) -> float | None:
    """A float, with trailing spaces only"""
    text = text.lstrip(SPACES)
    read, used = strtof_prefix(text)
    if used == 0 or text[used:].lstrip(SPACES):
        return None
    return read


class ConfigEditor(Editor):
    """The configuration editor: a copy of the configuration, put in its place when saved"""

    def __init__(self, d: GameSession, frm: Config) -> None:
        super().__init__(d)
        self.config = copy.deepcopy(frm)
        self.config.CONFFILE = ""
        self.submenu = ""  # the submenu shown or last shown, by its main menu key
        self.option: ConfigOption | None = None  # the option being asked for

    def log_leave(self) -> None:
        mudlog(
            self.world,
            LogLevel.BRIEF,
            AdminLevel.IMMORTAL,
            True,
            f"OLC: {self.ch.display_name()} stops editing the game configuration",
        )

    def install(self) -> None:
        """Puts the edited copy in place of the configuration"""
        install_config(self.world, self.config)

    def menu(self) -> None:
        self.clear_screen()
        self.send(
            "OasisOLC MUD Configuration Editor\r\n@WA@B) @CAutowiz Options\r\n@WC@B) @CCrashsave/Rent Options\r\n"
            "@WD@B) @CaDvancement Options\r\n@WG@B) @CGame Play Options\r\n@WN@B) @CNew Character Creation Options\r\n"
            "@WO@B) @COperation Options\r\n@WR@B) @CRoom Numbers\r\n@WT@B) @CGame Tick Options\r\n@WQ@B) @CQuit\r\n"
            "@WEnter your choice : @n"
        )
        self.ask(self.main_choice)

    def main_choice(self, line: str) -> None:
        key = line[:1].upper()
        if key == "Q":
            self.ask(self.save_answer, "Do you wish to save your changes? : ")
        elif key and key in "ACDGNORT":
            self.show_submenu(key)
        else:
            self.send("That is an invalid choice!\r\n")
            self.menu()

    def show_option(self, o: ConfigOption) -> None:
        """One option's line in its submenu"""
        c = self.config
        v = o.get(c)
        if o.type == CT_BOOL:
            # the operation options always showed YES/NO
            value = ("YES" if v else "NO") if o.menu == "O" else ("Yes" if v else "No")
        elif o.type in (CT_INT, CT_PORT):
            value = f"{v:d}"
        elif o.type == CT_ROOM:
            value = f"{o.room_number(c)}"
        elif o.type == CT_METHOD:
            assert isinstance(v, int)
            value = f"{v} \r\n   {CreationMethod.label_of(v)}"
        elif o.type == CT_FLOAT:
            value = f"{v:.2f}"
        else:
            value = str(v) or "<None>"
        if o.type == CT_TEXT:
            self.send(f"@W{o.choice}@B) @C{o.label}: \r\n@n{value}@n\r\n")
        else:  # a message ends in its own newline
            self.send(f"@W{o.choice}@B) @C{o.label}: @c{value}{o.suffix}{'' if o.type == CT_MSG else '\r\n'}")

    def show_submenu(self, which: str) -> None:
        """A submenu lists its options by key, letters first"""
        self.clear_screen()
        self.send("\r\n\r\n")
        for key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ123456789":
            for o in CEDIT_OPTIONS:
                if o.menu == which and o.choice == key:
                    self.show_option(o)
        self.send("@WQ@B) @CExit To The Main Menu\r\n@WEnter your choice : @n")
        self.submenu = which
        self.ask(self.submenu_choice)

    def submenu_choice(self, line: str) -> None:
        key = line[:1].upper()
        if key == "Q":
            self.menu()
            return
        found = next((o for o in CEDIT_OPTIONS if key and o.menu == self.submenu and o.choice == key), None)
        if found is None:
            self.send("\r\nThat is an invalid choice!\r\n")
            self.show_submenu(self.submenu)
            return
        if found.type != CT_BOOL:
            self.ask_option(found)
            return
        found.set(self.config, not found.get(self.config))
        if found.note:
            self.ch.send(found.note)
        self.show_submenu(self.submenu)

    def ask_option(self, o: ConfigOption) -> None:
        """Asks for a new value of option o"""
        self.option = o
        if o.type == CT_METHOD:
            self.clear_screen()
            for m in CreationMethod:
                self.send(f"@W{m.id}@B) @C{m.label}@n\r\n")
            self.send("Choose character creation type: ")
        elif o.type == CT_TEXT:
            holder, name = o._holder(self.config)  # pyright: ignore[reportPrivateUsage]
            text = getattr(holder, name)
            self.clear_screen()
            send_editor_help(self.d)
            self.send(o.prompt)
            if text:
                self.send(text)
            self.edit_text(TextSlot(holder, name), MAX_INPUT_LENGTH, lambda _: self.show_submenu(o.menu))
            return
        else:
            self.send(o.prompt)
        self.ask(self.option_answer)

    def option_answer(self, line: str) -> None:
        if self.set(line):
            self.show_submenu(nn(self.option).menu)

    def set(self, line: str) -> bool:
        """Stores the value typed for the option asked for. Bad input stores nothing: it gets a message and the prompt
        again, and False is returned."""
        g = self.world
        o = nn(self.option)
        c = self.config
        if o.type == CT_MSG:  # the text as typed, then a newline
            o.set(c, text_or_undefined(smash_tilde(line)) + "\r\n")
            return True
        if o.type == CT_STR:
            if line:
                o.set(c, line)
                return True
        elif o.type == CT_FLOAT:
            real = _real_number(line)
            if real is not None:
                o.set(c, real)
                return True
        elif o.type == CT_ROOM and (means_place(line) or _whole_number(line) is not None):
            there = g.find_location(line.strip())
            if there is None:
                self.send("That room doesn't exist!\r\n")
                self.ask_option(o)
                return False
            o.set(c, there)
            return True
        elif o.type in (CT_INT, CT_METHOD, CT_PORT):  # the integer types
            read = _whole_number(line)
            if read is not None:
                if o.range and (read < o.min or read > o.max):
                    if o.max == INT_MAX:
                        self.send(f"Please enter a number {o.min} or higher.\r\n")
                    else:
                        self.send(f"Please enter a number between {o.min} - {o.max}.\r\n")
                    self.ask_option(o)
                    return False
                if o.type == CT_PORT:
                    o.set(c, read & 0xFFFF)
                else:
                    o.set(c, read)
                return True
        self.send("That is an invalid choice!\r\n")
        self.ask_option(o)
        return False

    def save_answer(self, line: str) -> None:
        g = self.world
        save = yes_or_no(line)
        if save is None:
            self.send("\r\nThat is an invalid choice!\r\n")
            self.send("Do you wish to save your changes? : ")
            return
        if not save:
            self.send("Game configuration not saved to memory.\r\n")
            self.leave()
            return
        ch = self.ch
        before = history.snapshot(g, "config", "game")
        self.install()
        history.record(g, self.who(), "config", "game", before)
        mudlog(
            g,
            LogLevel.COMPLETE,
            max(AdminLevel.BUILDER, ch.invis_level),
            True,
            f"OLC: {ch.display_name()} modifies the game configuration.",
        )
        self.leave()
        if g.config_info.operation.auto_save_olc:
            save_config(g, None)
            self.send("Game configuration saved to disk.\r\n")
        else:
            self.send("Game configuration saved to memory.\r\n")


def start_config_editor(d: GameSession) -> None:
    """do_oasis_cedit() with no argument: the configuration copied into the editor, and its menu."""
    g = d.world
    editor = ConfigEditor(d, g.config_info)
    editor.attach()
    editor.menu()
    editor.open(ConnectionState.CEDIT)
    mudlog(
        g,
        LogLevel.BRIEF,
        AdminLevel.IMMORTAL,
        True,
        f"OLC: {editor.ch.display_name()} starts editing the game configuration.",
    )
