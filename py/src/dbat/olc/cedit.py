"""The configuration editor's options, as libs/dbat/src/olc/cedit.cpp: so far the table, and what loading and saving
the config file use (P7 ports the editor itself).

Every configuration option is one row of CEDIT_OPTIONS, in the order the config file lists them. The row drives the
editor's menu line and prompt, load_config()'s parsing (config_load_option()) and save_config()'s output.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

from dbat.consts import ADMLVL_IMPL, NUM_CREATION_METHODS, SL_CFG
from dbat.io.reader import c_atol, c_strtod, text_reader
from dbat.io.writer import text_writer
from dbat.olc.genolc import in_save_list, remove_from_save_list
from dbat.structs import GameWorld, config_data, zone_data
from dbat.util.cfloat import float32
from dbat.util.cint import INT32_MAX, int32
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import str_eq_nocase
from dbat.vnum import raw_or_none, room_vnum, vnum_or_none

__all__ = ["CEDIT_OPTIONS", "cedit_option", "config_load_option", "save_config"]

UINT16_MAX = 65535


class cedit_type(Enum):
    BOOL = auto()  # bool, toggled from the menu
    INT = auto()  # int
    ROOM = auto()  # room_vnum that must exist
    METHOD = auto()  # int, an index into creation_methods[]
    PORT = auto()  # uint16_t
    FLOAT = auto()  # float
    MSG = auto()  # str, one line stored with a trailing "\r\n"
    STR = auto()  # str, one line, may be empty
    TEXT = auto()  # str, several lines ending in "~" in the file, may be empty


CT_BOOL, CT_INT, CT_ROOM, CT_METHOD, CT_PORT, CT_FLOAT, CT_MSG, CT_STR, CT_TEXT = cedit_type


@dataclass(frozen=True, slots=True)
class cedit_option:
    key: str  # config file key
    type: cedit_type
    field: str  # where the option is in a config_data: "play.pk_allowed"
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

    def get(self, c: config_data) -> object:
        """The option's value in c."""
        holder, name = self._holder(c)
        return getattr(holder, name)

    def set(self, c: config_data, value: object) -> None:
        holder, name = self._holder(c)
        setattr(holder, name, value)

    def _holder(self, c: config_data) -> tuple[object, str]:
        section, name = self.field.split(".")
        return getattr(c, section), name

    def is_string(self) -> bool:
        return self.type in (CT_MSG, CT_STR, CT_TEXT)

    def room_number(self, c: config_data) -> int:
        """A CT_ROOM option's room, as a number: -1 for none."""
        v = self.get(c)
        assert v is None or isinstance(v, room_vnum)
        return raw_or_none(v)

    def set_room(self, c: config_data, n: int) -> None:
        self.set(c, vnum_or_none(room_vnum, n) if self.or_none else room_vnum(n))


INT_MAX = INT32_MAX

CEDIT_OPTIONS: tuple[cedit_option, ...] = (
    cedit_option(
        key="pk_allowed",
        comment="* Is player killing allowed on the mud?\n",
        type=CT_BOOL,
        field="play.pk_allowed",
        section="Game Play Options",
        menu="G",
        choice="A",
        label="Player Killing Allowed  ",
    ),
    cedit_option(
        key="pt_allowed",
        comment="* Is player thieving allowed on the mud?\n",
        type=CT_BOOL,
        field="play.pt_allowed",
        menu="G",
        choice="B",
        label="Player Thieving Allowed ",
    ),
    cedit_option(
        key="level_can_shout",
        comment="* What is the minimum level a player can shout/gossip/etc?\n",
        type=CT_INT,
        field="play.level_can_shout",
        menu="G",
        choice="C",
        label="Minimum Level To Shout  ",
        prompt="Enter the minimum level a player must be to shout, gossip, etc : ",
    ),
    cedit_option(
        key="holler_move_cost",
        comment="* How many movement points does shouting cost the player?\n",
        type=CT_INT,
        field="play.holler_move_cost",
        menu="G",
        choice="D",
        label="Holler Move Cost        ",
        prompt="Enter the amount it costs (in move points) to holler : ",
    ),
    cedit_option(
        key="tunnel_size",
        comment="* How many players can fit in a tunnel?\n",
        type=CT_INT,
        field="play.tunnel_size",
        menu="G",
        choice="E",
        label="Tunnel Size             ",
        prompt="Enter the maximum number of people allowed in a tunnel : ",
    ),
    cedit_option(
        key="max_exp_gain",
        comment="* Maximum experience gainable per kill?\n",
        type=CT_INT,
        field="play.max_exp_gain",
        menu="G",
        choice="F",
        label="Maximum Experience Gain ",
        prompt="Enter the maximum gain of experience per kill for players : ",
    ),
    cedit_option(
        key="max_exp_loss",
        comment="* Maximum experience loseable per death?\n",
        type=CT_INT,
        field="play.max_exp_loss",
        menu="G",
        choice="G",
        label="Maximum Experience Loss ",
        prompt="Enter the maximum loss of experience per death for players : ",
    ),
    cedit_option(
        key="max_npc_corpse_time",
        comment="* Number of tics before NPC corpses decompose.\n",
        type=CT_INT,
        field="play.max_npc_corpse_time",
        menu="G",
        choice="H",
        label="Max Time for NPC Corpse ",
        prompt="Enter the number of tics before NPC corpses decompose : ",
    ),
    cedit_option(
        key="max_pc_corpse_time",
        comment="* Number of tics before PC corpses decompose.\n",
        type=CT_INT,
        field="play.max_pc_corpse_time",
        menu="G",
        choice="I",
        label="Max Time for PC Corpse  ",
        prompt="Enter the number of tics before PC corpses decompose : ",
    ),
    cedit_option(
        key="idle_void",
        comment="* Number of tics before a PC is sent to the void.\n",
        type=CT_INT,
        field="play.idle_void",
        menu="G",
        choice="J",
        label="Tics before PC sent to void ",
        prompt="Enter the number of tics before PC's are sent to the void (idle) : ",
    ),
    cedit_option(
        key="idle_rent_time",
        comment="* Number of tics before a PC is autorented.\n",
        type=CT_INT,
        field="play.idle_rent_time",
        menu="G",
        choice="K",
        label="Tics before PC is autosaved ",
        prompt="Enter the number of tics before PC's are automatically rented and forced to quit : ",
    ),
    cedit_option(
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
    cedit_option(
        key="dts_are_dumps",
        comment="* Should the items in death traps be junked automatically?\n",
        type=CT_BOOL,
        field="play.dts_are_dumps",
        menu="G",
        choice="M",
        label="Death Traps Junk Items      ",
    ),
    cedit_option(
        key="load_into_inventory",
        comment="* When an immortal loads an object, should it load into their inventory?\n",
        type=CT_BOOL,
        field="play.load_into_inventory",
        menu="G",
        choice="N",
        label="Objects Load Into Inventory ",
    ),
    cedit_option(
        key="track_through_doors",
        comment="* Should PC's be able to track through hidden or closed doors?\n",
        type=CT_BOOL,
        field="play.track_through_doors",
        menu="G",
        choice="O",
        label="Track Through Doors         ",
    ),
    cedit_option(
        key="level_cap",
        comment="* What is the level that cannot be attained?\n",
        type=CT_INT,
        field="play.level_cap",
        menu="G",
        choice="R",
        label="Unattainable Level          ",
        prompt="Enter the number a character cannot level to : ",
    ),
    cedit_option(
        key="stack_mobs",
        comment="* Stack mobiles when showing contents of rooms?\n",
        type=CT_BOOL,
        field="play.stack_mobs",
        menu="G",
        choice="1",
        label="Stack Mobiles in room descs ",
    ),
    cedit_option(
        key="stack_objs",
        comment="* Stack objects when showing contents of rooms?\n",
        type=CT_BOOL,
        field="play.stack_objs",
        menu="G",
        choice="2",
        label="Stack Objects in room descs ",
    ),
    cedit_option(
        key="mob_fighting",
        comment="* Allow aggressive mobs to attack other mobs?\n",
        type=CT_BOOL,
        field="play.mob_fighting",
        menu="G",
        choice="3",
        label="Allow mobs to fight mobs    ",
    ),
    cedit_option(
        key="disp_closed_doors",
        comment="* Should closed doors be shown on autoexit / exit?\n",
        type=CT_BOOL,
        field="play.disp_closed_doors",
        menu="G",
        choice="P",
        label="Display Closed Doors        ",
    ),
    cedit_option(
        key="reroll_stats",
        comment="* Should players be able to reroll stats at creation?\n",
        type=CT_BOOL,
        field="play.reroll_player",
        menu="N",
        choice="B",
        label="Players can reroll stats on creation ",
    ),
    cedit_option(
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
    cedit_option(
        key="compression",
        comment="* Should compression be used if the client supports it?\n",
        type=CT_BOOL,
        field="play.enable_compression",
        menu="G",
        choice="8",
        label="Allow MCCP2 stream compression (recommended)",
    ),
    cedit_option(
        key="enable_languages",
        comment="* Should spoken languages be used?\n",
        type=CT_BOOL,
        field="play.enable_languages",
        menu="G",
        choice="9",
        label="Allow spoken languages ",
    ),
    cedit_option(
        key="all_items_unique",
        comment="* Should all items be treated as unique?\n",
        type=CT_BOOL,
        field="play.all_items_unique",
        menu="G",
        choice="S",
        label="Treat all Objects as Unique ",
    ),
    cedit_option(
        key="exp_multiplier",
        comment="* Amount of in game experience multiplier.\n",
        type=CT_FLOAT,
        field="play.exp_multiplier",
        menu="G",
        choice="T",
        label="Experience multiplier       ",
        prompt="Enter the multiplier a player will recieve to experience gained : ",
    ),
    cedit_option(
        key="ok",
        comment="* Text sent to players when OK is all that is needed.\n",
        type=CT_MSG,
        field="play.OK",
        menu="G",
        choice="4",
        label="OK Message Text         ",
        prompt="Enter the OK message : ",
    ),
    cedit_option(
        key="noperson",
        comment="* Text sent to players when noone is available.\n",
        type=CT_MSG,
        field="play.NOPERSON",
        menu="G",
        choice="5",
        label="NOPERSON Message Text   ",
        prompt="Enter the NOPERSON message : ",
    ),
    cedit_option(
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
    cedit_option(
        key="free_rent",
        comment="* Should the MUD allow you to 'rent' for free?  (i.e. if you just quit,\n* your objects are saved at no cost, as in Merc-type MUDs.)\n",  # noqa: E501 - the C++'s text
        type=CT_BOOL,
        field="csd.free_rent",
        section="Rent/Crashsave Options",
        menu="C",
        choice="A",
        label="Free Rent          ",
    ),
    cedit_option(
        key="max_obj_save",
        comment="* Maximum number of items players are allowed to rent.\n",
        type=CT_INT,
        field="csd.max_obj_save",
        menu="C",
        choice="B",
        label="Max Objects Saved  ",
        prompt="Enter the maximum number of items players can rent : ",
    ),
    cedit_option(
        key="min_rent_cost",
        comment="* Receptionist's surcharge on top of item costs.\n",
        type=CT_INT,
        field="csd.min_rent_cost",
        menu="C",
        choice="C",
        label="Minimum Rent Cost  ",
        prompt="Enter the surcharge on top of item costs : ",
    ),
    cedit_option(
        key="auto_save",
        comment="* Should the game automatically save people?\n",
        type=CT_BOOL,
        field="csd.auto_save",
        menu="C",
        choice="D",
        label="Auto Save          ",
    ),
    cedit_option(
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
    cedit_option(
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
    cedit_option(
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
    cedit_option(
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
    cedit_option(
        key="immort_start_room",
        comment="* The virtual number of the room that immorts should enter at.\n",
        type=CT_ROOM,
        field="room_nums.immort_start_room",
        menu="R",
        choice="B",
        label="Immortal Start Room ",
        prompt="Enter the room's vnum where immortals should load into : ",
    ),
    cedit_option(
        key="frozen_start_room",
        comment="* The virtual number of the room that frozen people should enter at.\n",
        type=CT_ROOM,
        field="room_nums.frozen_start_room",
        menu="R",
        choice="C",
        label="Frozen Start Room   ",
        prompt="Enter the room's vnum where frozen people should load into : ",
    ),
    cedit_option(
        key="donation_room_1",
        comment="* The virtual numbers of the donation rooms.  Note: Add donation rooms\n* sequentially (1 & 2 before 3). If you don't, you might not be able to\n* donate. Use -1 for 'no such room'.\n",  # noqa: E501 - the C++'s text
        type=CT_ROOM,
        field="room_nums.donation_room_1",
        or_none=True,
        noblank=True,
        menu="R",
        choice="1",
        label="Donation Room #1    ",
        prompt="Enter the vnum for donation room #1 : ",
    ),
    cedit_option(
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
    cedit_option(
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
    cedit_option(
        key="DFLT_PORT",
        comment="* This is the default port on which the game should run if no port is\n* given on the command-line.  NOTE WELL: If you're using the\n* 'autorun' script, the port number there will override this setting.\n* Change the PORT= line in autorun instead of (or in addition to)\n* changing this.\n",  # noqa: E501 - the C++'s text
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
    cedit_option(
        key="DFLT_IP",
        comment="* IP address to which the MUD should bind.\n",
        type=CT_STR,
        field="operation.DFLT_IP",
        menu="O",
        choice="B",
        label="Default IP   ",
        prompt="Enter the default IP Address : ",
    ),
    cedit_option(
        key="DFLT_DIR",
        comment="* default directory to use as data directory.\n",
        type=CT_STR,
        field="operation.DFLT_DIR",
        menu="O",
        choice="C",
        label="Default Directory   ",
        prompt="Enter the default directory : ",
    ),
    cedit_option(
        key="LOGNAME",
        comment="* What file to log messages to (ex: 'log/syslog').\n",
        type=CT_STR,
        field="operation.LOGNAME",
        menu="O",
        choice="D",
        label="Logfile Name        ",
        prompt="Enter the name of the logfile : ",
    ),
    cedit_option(
        key="max_playing",
        comment="* Maximum number of players allowed before game starts to turn people away.\n",
        type=CT_INT,
        field="operation.max_playing",
        menu="O",
        choice="E",
        label="Max Players         ",
        prompt="Enter the maximum number of players : ",
    ),
    cedit_option(
        key="max_filesize",
        comment="* Maximum size of bug, typo, and idea files in bytes (to prevent bombing).\n",
        type=CT_INT,
        field="operation.max_filesize",
        menu="O",
        choice="F",
        label="Max Filesize        ",
        prompt="Enter the maximum size of the logs : ",
    ),
    cedit_option(
        key="max_bad_pws",
        comment="* Maximum number of password attempts before disconnection.\n",
        type=CT_INT,
        field="operation.max_bad_pws",
        menu="O",
        choice="G",
        label="Max Bad Pws         ",
        prompt="Enter the maximum number of password attempts : ",
    ),
    cedit_option(
        key="siteok_everyone",
        comment="* Is the site ok for everyone except those that are banned?\n",
        type=CT_BOOL,
        field="operation.siteok_everyone",
        menu="O",
        choice="H",
        label="Site Ok Everyone    ",
    ),
    cedit_option(
        key="use_new_socials",
        comment="* If you want to use the original social file format\n* and disable Aedit, set to 0, otherwise, 1.\n",
        type=CT_BOOL,
        field="operation.use_new_socials",
        menu="O",
        choice="J",
        label="Use new socials file",
        note="Please note that using the stock social file will disable AEDIT.\r\n",
    ),
    cedit_option(
        key="nameserver_is_slow",
        comment="* Unused: sites are always recorded as numeric addresses.\n",
        type=CT_BOOL,
        field="operation.nameserver_is_slow",
        menu="O",
        choice="I",
        label="Name Server Is Slow ",
    ),
    cedit_option(
        key="auto_save_olc",
        comment="* Should OLC autosave to disk (1) or save internally (0).\n",
        type=CT_BOOL,
        field="operation.auto_save_olc",
        menu="O",
        choice="K",
        label="OLC autosave to disk",
    ),
    cedit_option(
        key="MENU",
        comment="* The entrance/exit menu.\n",
        type=CT_TEXT,
        field="operation.MENU",
        menu="O",
        choice="L",
        label="Main Menu           ",
        prompt="Enter the new MENU :\r\n\r\n",
    ),
    cedit_option(
        key="WELC_MESSG",
        comment="* The welcome message.\n",
        type=CT_TEXT,
        field="operation.WELC_MESSG",
        menu="O",
        choice="M",
        label="Welcome Message     ",
        prompt="Enter the new welcome message :\r\n\r\n",
    ),
    cedit_option(
        key="START_MESSG",
        comment="* NEWBIE start message.\n",
        type=CT_TEXT,
        field="operation.START_MESSG",
        menu="O",
        choice="N",
        label="Start Message       ",
        prompt="Enter the new newbie start message :\r\n\r\n",
    ),
    cedit_option(
        key="use_autowiz",
        comment="* Should the game automatically create a new wizlist/immlist every time\n* someone immorts, or is promoted to a higher (or lower) god level?\n",  # noqa: E501 - the C++'s text
        type=CT_BOOL,
        field="autowiz.use_autowiz",
        section="Autowiz Options",
        menu="A",
        choice="A",
        label="Use the autowiz        ",
    ),
    cedit_option(
        key="min_wizlist_lev",
        comment="* If yes, what is the lowest level which should be on the wizlist?\n",
        type=CT_INT,
        field="autowiz.min_wizlist_lev",
        old_admlevel=True,
        range=True,
        min=0,
        max=ADMLVL_IMPL,
        menu="A",
        choice="B",
        label="Minimum wizlist level  ",
        prompt="Enter the minimum level for players to appear on the wizlist : ",
    ),
    cedit_option(
        key="allow_multiclass",
        comment="* Should characters be allowed to advance in multiple classes?\n",
        type=CT_BOOL,
        field="advance.allow_multiclass",
        section="Character Advancement Options",
        menu="D",
        choice="A",
        label="Allow multiclass       ",
    ),
    cedit_option(
        key="allow_prestige",
        comment="* Should characters be allowed to advance in prestige classes?\n",
        type=CT_BOOL,
        field="advance.allow_prestige",
        menu="D",
        choice="B",
        label="Allow Prestige Classes ",
    ),
    cedit_option(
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
    cedit_option(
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
    cedit_option(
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
    cedit_option(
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
    cedit_option(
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
    cedit_option(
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
    cedit_option(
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
    cedit_option(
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
    cedit_option(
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
    cedit_option(
        key="method",
        comment="*Character creation method.\n",
        type=CT_METHOD,
        field="creation.method",
        range=True,
        min=0,
        max=NUM_CREATION_METHODS - 1,
        menu="N",
        choice="A",
        label="Character Creation Method ",
    ),
)


def _option_keyed(tag: str) -> cedit_option | None:
    """The option the config file calls tag, or None."""
    return next((o for o in CEDIT_OPTIONS if str_eq_nocase(tag, o.key)), None)


def config_load_option(g: GameWorld, tag: str, value: str, reader: text_reader) -> None:
    """Called by load_config() for each "tag = value" line of the config file; load_error if a text runs out."""
    o = _option_keyed(tag)
    if o is None:
        for old in ("auto_level", "immort_level_ok"):
            if str_eq_nocase(tag, old):
                mud_log("Ignoring obsolete config option {}", old)
        return

    c = g.config_info
    match o.type:
        case cedit_type.BOOL:
            o.set(c, c_atol(value) != 0)  # as atoi(), and the game only asked whether it was 0
        case cedit_type.ROOM:
            o.set_room(c, int32(c_atol(value)))  # as atoi()
        case cedit_type.INT | cedit_type.METHOD:
            num = int32(c_atol(value))  # as atoi()
            if o.old_admlevel and num >= c.play.level_cap:
                num += 1 - c.play.level_cap
            o.set(c, num)
        case cedit_type.PORT:
            o.set(c, c_atol(value) & 0xFFFF)
        case cedit_type.FLOAT:
            o.set(c, float32(c_strtod(value)))
        case cedit_type.MSG:
            o.set(c, f"{value}\r\n")
        case cedit_type.STR:
            o.set(c, value)
        case cedit_type.TEXT:
            o.set(c, reader.tilde_string(f"config option {o.key}"))


def save_config(g: GameWorld, zone: zone_data | None = None) -> bool:
    """Writes the configuration to its file; False if it couldn't (and it stays listed as unsaved)."""
    out = text_writer(g.config_info.CONFFILE)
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
            out.print("{}* [ {} ]\n", "" if first else "\n\n\n", o.section)
        first = False
        v = o.get(c)
        if o.is_string() and not v:
            continue
        if o.comment:
            out.write(o.comment)
        match o.type:
            case cedit_type.BOOL:
                out.print("{} = {:d}\n", o.key, int(bool(v)))
            case cedit_type.ROOM:
                out.print("{} = {:d}\n", o.key, o.room_number(c))
            case cedit_type.INT | cedit_type.METHOD | cedit_type.PORT:
                assert isinstance(v, int)
                out.print("{} = {:d}\n", o.key, v)
            case cedit_type.FLOAT:
                assert isinstance(v, float)
                out.print("{} = {:.2f}\n", o.key, v)
            case cedit_type.MSG | cedit_type.STR:
                assert isinstance(v, str)
                out.print("{} = {}\n", o.key, v.replace("\r", ""))
            case cedit_type.TEXT:
                assert isinstance(v, str)
                out.write(str_format("{} = \n{}~\n", o.key, v.replace("\r", "")))
        if not o.noblank:
            out.write("\n")

    if not out.commit():
        return False  # still listed as unsaved
    if in_save_list(g, None, SL_CFG):
        remove_from_save_list(g, None, SL_CFG)
    return True
