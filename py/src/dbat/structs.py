"""The game's data structs, first generated from the C++ headers by tools/gen_py_structs.py and
maintained by hand since (the headers are frozen, and the fields are plain Python numbers now:
PYTHON_PORT.md §8.4).

Each is the C++ struct of the same name, its fields in the same order with the same defaults.
A field of a type not ported yet (the DG engine's internals, sockets and the like) is
`object | None`, always None. Unlike the C++'s, these are references: copying one, as a mob is
copied from its prototype, needs code that copies it as the C++ does (PYTHON_PORT.md §0, "Value
semantics")."""

from __future__ import annotations

import copy
import sys
import time
from dataclasses import dataclass, field
lazy from collections.abc import Iterator

from dbat.consts import (
    AdminLevel,
    AffFlag,
    Apply,
    AssemblyType,
    AuctionState,
    Ban,
    Condition,
    ConnectionState,
    ContextHelp,
    CreationMethod,
    ExitFlag,
    History,
    HouseFlag,
    HouseMode,
    ItemType,
    PindexFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    SaveKind,
    ScriptType,
    Sky,
    Stat,
    Sun,
)
from dbat.dg.variables import Variables
from dbat.entities.world_edits import WorldEdits
from dbat.registry import id_list, id_table, vnum_table
from dbat.skills import Ability, Skill
from dbat.util.formatting import Char
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, room_vnum, shop_vnum, trig_vnum, vnum, zone_vnum
lazy from dbat.commands.base import Entry
lazy from dbat.commands.table import CommandTable
lazy from dbat.consts import (
    REQUEST_FILE,
    VAL_ALL_HEALTH,
    VAL_ALL_MAXHEALTH,
    VAL_MONEY_SIZE,
    Material,
    RoomFlag,
    WearFlag,
)
lazy from dbat.dg.registry import new_object_id, register_object
lazy from dbat.dg.scheduler import Scheduler
lazy from dbat.dg.triggers import Trigger, TriggerPrototype
lazy from dbat.dg.uids import Uid, UidKind, character_named, everyone, log_lookup_miss, targetable_character
lazy from dbat.entities import Character, Guild, MobPrototype, Object, ObjectPrototype, Room, Shop, Zone
lazy from dbat.entities.assemblies import assembly_place
lazy from dbat.entities.flags import has_flag, set_flag
lazy from dbat.entities.iterate import chars_in_room_list, each_member_of, objs_in_content_list, walk
lazy from dbat.entities.object_utils import money_desc
lazy from dbat.entities.objects import clear_object, obj_get_vnum
lazy from dbat.net.messages import arena_watch
lazy from dbat.net.session import GameSession
lazy from dbat.net.transport import Transport
lazy from dbat.storage.files import append as append_file
lazy from dbat.storage.paths import file_size
lazy from dbat.systems.search import isname
lazy from dbat.util.formatting import str_format
lazy from dbat.util.log import mud_log
lazy from dbat.util.rng import rand_number
lazy from dbat.util.stringutils import CAP, asctime_text, parse_int, str_eq_nocase
lazy from dbat.vnum import raw_or_none, vnum_range

__all__ = [
    "SIZEOF",
    "Account",
    "ChargenDraft",
    "GameWorld",
    "abil_data",
    "act_msgs",
    "advance_data",
    "affected_type",
    "alias_data",
    "assembly_data",
    "autowiz_data",
    "ban_list_element",
    "board_info",
    "board_memory",
    "board_msg",
    "component_data",
    "config_data",
    "crash_save_data",
    "creation_data",
    "dg_run_ctx",
    "disabled_data",
    "extra_descr_data",
    "feat_info",
    "game_data",
    "game_operation",
    "help_index_element",
    "house_control_file",
    "house_control_rec",
    "mail_letter",
    "mapstruct",
    "mob_special_data",
    "obj_affected_type",
    "obj_spellbook_spell",
    "player_index_element",
    "player_special_data",
    "reset_com",
    "room_direction_data",
    "room_numbers",
    "run_result",
    "save_list_data",
    "script_data",
    "script_memory",
    "script_owner",
    "shop_buy_data",
    "skill_data",
    "social_messg",
    "tick_data",
    "time_data",
    "time_info_data",
    "transform_bonus",
    "transforms_available",
    "wait_event_data",
    "weather_data",
]

# Each struct's sizeof() in the C++ (64-bit Linux), for the boot's logs of how much memory records take
SIZEOF: dict[str, int] = {
    "Account": 280,
    "extra_descr_data": 64,
    "obj_affected_type": 12,
    "affected_type": 20,
    "assembly_data": 32,
    "component_data": 8,
    "ban_list_element": 88,
    "board_msg": 120,
    "board_memory": 48,
    "board_info": 2456,
    "alias_data": 72,
    "time_data": 40,
    "abil_data": 6,
    "skill_data": 3,
    "player_special_data": 1632,
    "mob_special_data": 32,
    "Character": 1800,
    "transform_bonus": 112,
    "transforms_available": 16,
    "weather_data": 16,
    "time_info_data": 16,
    "ChargenDraft": 52,
    "QueuedLine": 40,
    "CommandQueue": 88,
    "OutputBuffer": 40,
    "GameSession": 1216,
    "act_msgs": 56,
    "game_data": 168,
    "crash_save_data": 28,
    "room_numbers": 36,
    "game_operation": 224,
    "autowiz_data": 8,
    "tick_data": 36,
    "advance_data": 2,
    "creation_data": 4,
    "config_data": 544,
    "event": 32,
    "queue": 160,
    "q_element": 32,
    "script_owner": 16,
    "reset_com": 96,
    "Zone": 144,
    "Trigger": 224,
    "script_data": 64,
    "wait_event_data": 24,
    "script_memory": 48,
    "run_result": 8,
    "dg_run_ctx": 200,
    "disabled_data": 56,
    "feat_info": 24,
    "help_index_element": 72,
    "room_direction_data": 136,
    "Room": 336,
    "Guild": 976,
    "obj_spellbook_spell": 8,
    "Object": 640,
    "shop_buy_data": 40,
    "Shop": 392,
    "house_control_rec": 216,
    "house_control_file": 32,
    "mail_letter": 56,
    "mapstruct": 8,
    "save_list_data": 8,
    "GameWorld": 815912,
    "player_index_element": 88,
    "social_messg": 608,
    "obj_index_data": 24,
    "mob_index_data": 24,
    "trig_index_data": 24,
}


@dataclass(slots=True, eq=False)
class Account:
    """A user account: its name, email and password, its character slots, and its RPP (dbat/account.hpp)."""

    user: str = ""
    email: str = ""
    password: str = ""
    total: int = 0
    rpp: int = 0
    slots: list[str] = field(default_factory=lambda: [""] * 5)
    level: int = 0
    customfile: bool = False
    rbank: int = 0

    def set_empty(self) -> None:
        """What a session holds before it has logged in to an account."""
        self.user = "Empty"
        self.password = "Empty"
        self.email = "Empty"
        self.slots = ["Empty"] * len(self.slots)

    def load(self, name: str) -> bool:
        """name's account file read over this one; False if there's none, or it can't be read (which is logged)."""
        from dbat.storage.players import account_path, read_account

        got = read_account(name, self)
        if got is None:
            return False
        if not got:
            mud_log("ERROR: could not load user, {}, from filename, {}.", name, account_path(name) or "")
            return False
        return True

    def save(self) -> None:
        """Writes the account (none without a name), its name capitalised and its empty slots "Empty"; the name is
        capitalised here too once it's written."""
        from dbat.storage.players import write_account

        if not self.user:
            return
        saved = copy.copy(self)
        saved.slots = [slot or "Empty" for slot in self.slots]
        saved.user = CAP(saved.user)
        if write_account(self.user, saved):
            self.user = saved.user

    def create(self) -> bool:
        """Writes a new account's file, with three slots, all empty, and no RPP, and takes those; False if it
        couldn't be written."""
        from dbat.storage.players import write_account

        made = Account(user=CAP(self.user), email=self.email, password=self.password, total=3, rpp=0,
                       slots=["Empty"] * 5, level=0, customfile=False, rbank=0)  # fmt: skip
        if not write_account(self.user, made):
            return False
        # (no customs file yet: entering the game first makes one)
        self.user = made.user
        self.total = made.total
        self.rpp = made.rpp
        self.rbank = made.rbank
        self.slots = list(made.slots)
        self.level = made.level
        self.customfile = made.customfile
        return True

    def delete(self, g: GameWorld) -> bool:
        """Removes the account's file and its characters from the player index; False if it has no file."""
        from dbat.storage.players import account_path, delete_account
        from dbat.systems.player_index import remove_player

        if account_path(self.user) is None:
            return False
        for slot in self.slots:
            if not str_eq_nocase(slot, "Empty"):
                player_i = g.player_index(slot)
                if player_i >= 0:
                    remove_player(g, player_i)
        delete_account(self.user)
        return True

    def empty_slots_named(self, name: str) -> None:
        """Empties every slot holding name (a character deleted or missing)."""
        self.slots = ["Empty" if str_eq_nocase(name, slot) else slot for slot in self.slots]


@dataclass(slots=True, eq=False)
class extra_descr_data:
    """dbat/extradesc.hpp"""

    keyword: str = ""
    description: str = ""


@dataclass(slots=True, eq=False)
class obj_affected_type:
    """dbat/affected.hpp"""

    location: Apply = Apply.NONE
    specific: int = 0
    modifier: int = 0

    def is_blank(self) -> bool:
        return self.location is Apply.NONE and self.modifier == 0 and self.specific == 0


@dataclass(slots=True, eq=False)
class affected_type:
    """dbat/affected.hpp"""

    type: Ability | None = None  # the skill or spell it comes from
    duration: int = 0
    modifier: int = 0
    location: Apply = Apply.NONE
    specific: int = 0
    bitvector: AffFlag = AffFlag.DONTUSE  # one flag (an affect's), bit 0 by default


@dataclass(slots=True, eq=False)
class assembly_data:
    """dbat/assemblies.hpp"""

    lVnum: obj_vnum = obj_vnum(0)
    uchAssemblyType: AssemblyType = AssemblyType.MAKE
    components: list[component_data] = field(default_factory=lambda: [])


@dataclass(slots=True, eq=False)
class component_data:
    """dbat/assemblies.hpp"""

    bExtract: bool = False
    bInRoom: bool = False
    lVnum: obj_vnum = obj_vnum(0)


@dataclass(slots=True, eq=False)
class ban_list_element:
    """dbat/ban.hpp"""

    site: str = ""
    type: Ban = Ban.NONE
    date: int = 0
    name: str = ""


@dataclass(slots=True, eq=False)
class board_msg:
    """dbat/boards.hpp"""

    timestamp: int = 0
    subject: str = ""
    data: str = ""
    name: str = ""


@dataclass(slots=True, eq=False)
class board_memory:
    """dbat/boards.hpp"""

    timestamp: int = 0
    name: str = ""


@dataclass(slots=True, eq=False)
class board_info:
    """dbat/boards.hpp"""

    read_lvl: int = 0
    write_lvl: int = 0
    remove_lvl: int = 0
    vnum: obj_vnum = obj_vnum(0)
    messages: list[board_msg] = field(default_factory=lambda: [])  # newest first
    version: int = 0
    memory: dict[int, list[board_memory]] = field(default_factory=lambda: {})  # by memory_slot(), newest first


@dataclass(slots=True, eq=False)
class alias_data:
    """dbat/command.hpp"""

    alias: str = ""
    replacement: str = ""
    type: int = 0


@dataclass(slots=True, eq=False)
class time_data:
    """dbat/characters.hpp"""

    birth: int = 0
    created: int = 0
    maxage: int = 0
    logon: int = 0
    played: int = 0


@dataclass(slots=True, eq=False)
class abil_data:
    """dbat/characters.hpp"""

    str: int = 0
    intel: int = 0
    wis: int = 0
    dex: int = 0
    con: int = 0
    cha: int = 0


@dataclass(slots=True, eq=False)
class skill_data:
    """dbat/characters.hpp"""

    base: int = 0
    mod: int = 0
    perf: int = 0


@dataclass(slots=True, eq=False)
class player_special_data:
    """dbat/characters.hpp"""

    poofin: str = ""
    poofout: str = ""
    aliases: list[alias_data] = field(default_factory=lambda: [])
    last_tell: int = 0
    host: str = ""
    wimp_level: int = 0
    freeze_level: int = 0
    invis_level: int = 0
    load_room: room_vnum | None = room_vnum(0)
    skills: dict[Skill, skill_data] = field(default_factory=lambda: {})
    pref: PrefFlag = field(default_factory=lambda: PrefFlag(0))
    player_flags: PlayerFlag = field(default_factory=lambda: PlayerFlag(0))
    bad_pws: int = 0
    conditions: dict[Condition, int] = field(default_factory=lambda: {})  # through Character.condition()
    practice_points: int = 0
    comm_hist: dict[History, list[str]] = field(default_factory=lambda: {})
    olc_zone: zone_vnum | None = zone_vnum(0)
    speaking: int = 0
    color_choices: dict[int, str] = field(default_factory=lambda: {})  # those that aren't the default
    training: dict[Stat, int] = field(default_factory=lambda: {})  # through Character.training()
    carrying_uid: int | None = None
    carried_by_uid: int | None = None
    racial_pref: int = 0
    gauntlet: int = 0
    tlevel: int = 0
    ability_trains: int = 0
    feat_points: int = 0


@dataclass(slots=True, eq=False)
class mob_special_data:
    """dbat/characters.hpp"""

    memory: id_list = field(default_factory=lambda: id_list())
    attack_type: int = 0
    default_pos: Position = Position.DEAD
    damnodice: int = 0
    damsizedice: int = 0


@dataclass(slots=True, eq=False)
class transform_bonus:
    """dbat/transformations.hpp"""

    bonus: int = 0
    mult: float = 0.0
    drain: float = 0.0
    flag: PlayerFlag | None = None
    rpp_cost: int = 0
    requires_pl: int = 0
    name: str = ""
    msg_transform_self: str = ""
    msg_transform_others: str = ""


@dataclass(slots=True, eq=False)
class transforms_available:
    """dbat/transformations.hpp"""

    number: int = 0
    bonuses: transform_bonus | None = None


@dataclass(slots=True, eq=False)
class weather_data:
    """dbat/weather.hpp"""

    pressure: int = 0
    change: int = 0
    sky: Sky = Sky.CLOUDLESS
    sunlight: Sun = Sun.DARK


@dataclass(slots=True, eq=False)
class time_info_data:
    """dbat/weather.hpp"""

    hours: int = 0
    day: int = 0
    month: int = 0
    year: int = 0


@dataclass(slots=True, eq=False)
class ChargenDraft:
    """What character creation has chosen so far that isn't on the character yet (dbat/chargen_draft.hpp)."""

    size: int = -1
    answers: list[int] = field(default_factory=lambda: [0] * 9)
    age: int = -1
    alignment: int = 0
    forget: bool = False


@dataclass(slots=True, eq=False)
class act_msgs:
    """dbat/comm.hpp"""

    to_char: str = ""
    to_vict: str = ""
    to_room: str = ""
    hide: bool = False


@dataclass(slots=True, eq=False)
class game_data:
    """dbat/config.hpp"""

    pk_allowed: bool = False
    pt_allowed: bool = False
    level_can_shout: int = 0
    holler_move_cost: int = 0
    tunnel_size: int = 0
    max_exp_gain: int = 0
    max_exp_loss: int = 0
    max_npc_corpse_time: int = 0
    max_pc_corpse_time: int = 0
    idle_void: int = 0
    idle_rent_time: int = 0
    idle_max_level: int = 0
    dts_are_dumps: bool = False
    load_into_inventory: bool = False
    track_through_doors: bool = False
    level_cap: int = 0
    stack_mobs: bool = False
    stack_objs: bool = False
    mob_fighting: bool = False
    OK: str = ""
    NOPERSON: str = ""
    NOEFFECT: str = ""
    disp_closed_doors: bool = False
    reroll_player: bool = False
    initial_points: int = 0
    enable_compression: bool = False
    enable_languages: bool = False
    all_items_unique: bool = False
    exp_multiplier: float = 0.0


@dataclass(slots=True, eq=False)
class crash_save_data:
    """dbat/config.hpp"""

    free_rent: bool = False
    max_obj_save: int = 0
    min_rent_cost: int = 0
    auto_save: bool = False
    autosave_time: int = 0
    crash_file_timeout: int = 0
    rent_file_timeout: int = 0


@dataclass(slots=True, eq=False)
class room_numbers:
    """dbat/config.hpp"""

    mortal_start_room: room_vnum = room_vnum(0)
    immort_start_room: room_vnum = room_vnum(0)
    frozen_start_room: room_vnum = room_vnum(0)
    donation_room_1: room_vnum | None = room_vnum(0)
    donation_room_2: room_vnum | None = room_vnum(0)
    donation_room_3: room_vnum | None = room_vnum(0)


@dataclass(slots=True, eq=False)
class game_operation:
    """dbat/config.hpp"""

    DFLT_PORT: int = 0
    DFLT_IP: str = ""
    DFLT_DIR: str = ""
    LOGNAME: str = ""
    max_playing: int = 0
    max_filesize: int = 0
    max_bad_pws: int = 0
    siteok_everyone: bool = False
    nameserver_is_slow: bool = False
    use_new_socials: bool = False
    auto_save_olc: bool = False
    MENU: str = ""
    WELC_MESSG: str = ""
    START_MESSG: str = ""


@dataclass(slots=True, eq=False)
class autowiz_data:
    """dbat/config.hpp"""

    use_autowiz: bool = False
    min_wizlist_lev: int = 0


@dataclass(slots=True, eq=False)
class tick_data:
    """dbat/config.hpp"""

    pulse_violence: int = 0
    pulse_mobile: int = 0
    pulse_zone: int = 0
    pulse_autosave: int = 0
    pulse_idlepwd: int = 0
    pulse_sanity: int = 0
    pulse_usage: int = 0
    pulse_timesave: int = 0
    pulse_current: int = 0


@dataclass(slots=True, eq=False)
class advance_data:
    """dbat/config.hpp"""

    allow_multiclass: bool = False
    allow_prestige: bool = False


@dataclass(slots=True, eq=False)
class creation_data:
    """dbat/config.hpp"""

    method: CreationMethod = CreationMethod.METHOD_1


@dataclass(slots=True, eq=False)
class config_data:
    """dbat/config.hpp"""

    CONFFILE: str = ""
    play: game_data = field(default_factory=lambda: game_data())
    csd: crash_save_data = field(default_factory=lambda: crash_save_data())
    room_nums: room_numbers = field(default_factory=lambda: room_numbers())
    operation: game_operation = field(default_factory=lambda: game_operation())
    autowiz: autowiz_data = field(default_factory=lambda: autowiz_data())
    advance: advance_data = field(default_factory=lambda: advance_data())
    ticks: tick_data = field(default_factory=lambda: tick_data())
    creation: creation_data = field(default_factory=lambda: creation_data())


@dataclass(slots=True, eq=False)
class script_owner:
    """dbat/dg/owner.hpp"""

    kind: int = 0
    id: int = 0


@dataclass(slots=True, eq=False)
class reset_com:
    """dbat/zones.hpp"""

    command: Char = Char(0)
    if_flag: bool = False
    arg1: int = 0
    arg2: int = 0
    arg3: int = 0
    arg4: int = 0
    arg5: int = 0
    line: int = 0
    sarg1: str = ""
    sarg2: str = ""


@dataclass(slots=True, eq=False)
class script_data:
    """dbat/dg_scripts.hpp"""

    types: int = 0
    triggers: list[Trigger] = field(default_factory=lambda: [])  # first to last, as the C++'s list ran
    global_vars: Variables = field(default_factory=lambda: Variables())
    context: int = 0


@dataclass(slots=True, eq=False)
class wait_event_data:
    """dbat/dg_scripts.hpp"""

    trigger_id: int = 0
    owner: script_owner = field(default_factory=lambda: script_owner())


@dataclass(slots=True, eq=False)
class script_memory:
    """dbat/dg_scripts.hpp"""

    id: int = 0
    cmd: str = ""


@dataclass(slots=True, eq=False)
class run_result:
    """dbat/dg_scripts.hpp"""

    value: int = 0
    owner_gone: bool = False


@dataclass(slots=True, eq=False)
class dg_run_ctx:
    """dbat/dg_scripts.hpp"""

    active: bool = False
    trig_vnum: int = 0
    trig_name: str = ""
    owner_type: ScriptType = ScriptType.MOB
    owner_name: str = ""
    owner_vnum: int = 0
    owner_uid: int = 0
    room_vnum: int = 0
    instance_id: int = 0
    line_number: int = 0
    line: str = ""
    actor: str = ""
    actor_uid: int = 0


@dataclass(slots=True, eq=False)
class disabled_data:
    """dbat/disabled.hpp"""

    command: Entry | None = None
    disabled_by: str = ""
    level: int = 0
    subcmd: int = 0


@dataclass(slots=True, eq=False)
class feat_info:
    """dbat/feats.hpp"""

    name: str = ""
    in_game: bool = False
    can_learn: bool = False
    can_stack: bool = False


@dataclass(slots=True, eq=False)
class help_index_element:
    """dbat/help.hpp"""

    keywords: str = ""
    entry: str = ""
    duplicate: int = 0
    min_level: int = 0


@dataclass(slots=True, eq=False)
class room_direction_data:
    """dbat/rooms.hpp"""

    general_description: str = ""
    keyword: str = ""
    exit_info: ExitFlag = field(default_factory=lambda: ExitFlag(0))
    key: obj_vnum | None = obj_vnum(0)
    to_room: room_vnum | None = room_vnum(0)
    dclock: int = 0
    dchide: int = 0
    dcskill: Skill | None = None  # the skill a move that way is checked against
    dcmove: int = 0
    failsavetype: int = 0
    dcfailsave: int = 0
    failroom: room_vnum | None = room_vnum(0)
    totalfailroom: room_vnum | None = room_vnum(0)


@dataclass(slots=True, eq=False)
class obj_spellbook_spell:
    """dbat/objects.hpp"""

    spellname: int = 0
    pages: int = 0

    def is_blank(self) -> bool:
        return self.spellname == 0 and self.pages == 0


@dataclass(slots=True, eq=False)
class shop_buy_data:
    """dbat/shop.hpp"""

    type: ItemType = ItemType.UNDEFINED
    keywords: str = ""


@dataclass(slots=True, eq=False)
class house_control_rec:
    """dbat/house.hpp"""

    vnum: room_vnum | None = room_vnum(0)
    atrium: room_vnum | None = room_vnum(0)
    exit_num: int = 0
    built_on: int = 0
    mode: HouseMode = HouseMode.PRIVATE
    owner: int = 0
    guests: list[int] = field(default_factory=lambda: [])  # up to MAX_GUESTS
    last_payment: int = 0
    bitvector: HouseFlag = field(default_factory=lambda: HouseFlag(0))
    builtby: int = 0
    spare2: int = 0
    spare3: int = 0
    spare4: int = 0
    spare5: int = 0
    spare6: int = 0
    spare7: int = 0


@dataclass(slots=True, eq=False)
class house_control_file:
    """dbat/house.hpp"""

    houses: list[house_control_rec] = field(default_factory=lambda: [])
    missing: bool = False
    converted: bool = False


@dataclass(slots=True, eq=False)
class mail_letter:
    """dbat/mail.hpp"""

    to: int = 0
    from_: int = 0
    time: int = 0
    text: str = ""


@dataclass(slots=True, eq=False)
class mapstruct:
    """dbat/maputils.hpp"""

    x: int = 0
    y: int = 0


@dataclass(slots=True, eq=False)
class save_list_data:
    """dbat/game_world.hpp"""

    zone: zone_vnum = zone_vnum(0)
    type: SaveKind = SaveKind.MOB


@dataclass(slots=True, eq=False)
class GameWorld(WorldEdits):
    """dbat/game_world.hpp (and what the editors change, from WorldEdits)"""

    rooms: vnum_table[room_vnum, Room] = field(init=False)  # the entity tables: made in __post_init__, for the world
    characters: id_table[Character] = field(default_factory=lambda: id_table[Character]())
    objects: id_table[Object] = field(default_factory=lambda: id_table[Object]())
    extracted_objects: list[Object | None] = field(default_factory=lambda: [])
    affect_list: id_table[Character] = field(default_factory=lambda: id_table[Character]())
    combat_list: id_table[Character] = field(default_factory=lambda: id_table[Character]())
    mob_prototypes: vnum_table[mob_vnum, MobPrototype] = field(init=False)  # with what the C++'s mob_index held
    max_mob_id: int = 0
    object_prototypes: vnum_table[obj_vnum, ObjectPrototype] = field(init=False)  # with what the C++'s obj_index held
    max_obj_id: int = 0
    obj_unique_hash_pools: object | None = None
    mob_specials_used: int = 0
    number_of_assassins: int = 0
    xap_objs: bool = False
    zones: vnum_table[zone_vnum, Zone] = field(init=False)
    reset_q: list[zone_vnum] = field(default_factory=lambda: [])
    shops: vnum_table[shop_vnum, Shop] = field(init=False)
    guilds: vnum_table[guild_vnum, Guild] = field(init=False)
    trigger_prototypes: vnum_table[trig_vnum, TriggerPrototype] = field(
        default_factory=lambda: vnum_table[trig_vnum, TriggerPrototype](TriggerPrototype)
    )
    triggers: id_table[Trigger] = field(default_factory=lambda: id_table[Trigger]())
    max_trig_id: int = 0
    extracted_triggers: list[Trigger | None] = field(default_factory=lambda: [])
    dg_ctx: dg_run_ctx = field(default_factory=lambda: dg_run_ctx())
    dg_owner_purged: bool = False
    dg_eval_depth: int = 0
    dg_act_check: int = 0
    script_depth: int = 0
    warned_mob_lookup: bool = False
    warned_obj_lookup: bool = False
    scheduler: Scheduler = field(default_factory=lambda: Scheduler())  # timed events: the scripts' waits
    player_table: list[player_index_element] = field(default_factory=lambda: [])
    top_of_p_table: int = 0
    top_of_p_file: int = 0
    top_idnum: int = 0
    descriptors: id_table[GameSession] = field(default_factory=lambda: id_table[GameSession]())
    buf_large_in_use: int = 0
    buf_largecount: int = 0
    buf_overflows: int = 0
    buf_switches: int = 0
    max_players: int = 0
    listener: object | None = None  # net::socket
    port: int = 0
    fCopyOver: bool = False
    launch_args: list[str] = field(default_factory=lambda: [])
    launch_dir: str = ""
    last_desc: int = 0
    circle_shutdown: int = 0
    circle_reboot: int = 0
    circle_restrict: int = 0
    copyover_timer: int = 0
    boot_time: int = 0
    pulse: int = 0
    mins_since_crashsave: int = 0
    last_act_message: str = ""
    mini_mud: int = 0
    no_mail: int = 0
    no_rent_check: int = 0
    no_specials: int = 0
    scheck: int = 0
    time_info: time_info_data = field(default_factory=lambda: time_info_data())
    weather_info: weather_data = field(default_factory=lambda: weather_data())
    rng_seed: int = 0
    pinned_time: int = 0
    config_info: config_data = field(default_factory=lambda: config_data())
    exp_multiplier: float = 0.0
    r_mortal_start_room: room_vnum = room_vnum(0)
    r_immort_start_room: room_vnum = room_vnum(0)
    r_frozen_start_room: room_vnum = room_vnum(0)
    level_version: str = ""
    level_vernum: int = 0
    save_classes: list[list[int]] = field(default_factory=lambda: [[0] * 31 for _ in range(3)])
    basehit_classes: list[int] = field(default_factory=lambda: [0] * 31)
    commands: CommandTable = field(default_factory=lambda: CommandTable(()))  # what a typed word names
    feat_list: list[feat_info] = field(default_factory=lambda: [feat_info() for _ in range(252)])
    feat_sort_info: list[int] = field(default_factory=lambda: [0] * 750)
    disabled: list[disabled_data] = field(default_factory=lambda: [])  # newest first
    disabled_unknown: list[str] = field(default_factory=lambda: [])  # disabled.cmds' lines for commands the game hasn't
    soc_mess_list: list[social_messg] = field(default_factory=lambda: [])
    top_of_socialt: int = 0
    background: str = ""
    credits: str = ""
    handbook: str = ""
    help: str = ""
    ihelp: str = ""
    immlist: str = ""
    imotd: str = ""
    info: str = ""
    motd: str = ""
    news: str = ""
    policies: str = ""
    wizlist: str = ""
    GREETANSI: str = ""
    GREETINGS: str = ""
    help_table: list[help_index_element] = field(default_factory=lambda: [])
    context_help_list: list[str] = field(default_factory=lambda: [""] * (len(ContextHelp) + 1))
    bboards: list[board_info] = field(default_factory=lambda: [])  # newest first
    BOARDNEWBUI: int = 0
    BOARDNEWCOD: int = 0
    BOARDNEWDUO: int = 0
    BOARDNEWIMM: int = 0
    BOARDNEWMORT: int = 0
    mail: list[mail_letter] = field(default_factory=lambda: [])
    houses: list[house_control_rec] = field(default_factory=lambda: [])  # up to MAX_HOUSES
    ban_list: list[ban_list_element] = field(default_factory=lambda: [])  # newest first
    invalid_list: list[str] = field(default_factory=lambda: [])
    assemblies: list[assembly_data] = field(default_factory=lambda: [])  # in vnum order
    SHENRON: int = 0
    DRAGONC: int = 0
    dballtime: int = 0
    WISHTIME: int = 0
    DRAGONR: room_vnum | None = room_vnum(0)
    DRAGONZ: zone_vnum = zone_vnum(0)
    WISH: list[int] = field(default_factory=lambda: [0] * 2)
    EDRAGON_uid: int | None = None
    SHADOW_DRAGON1: room_vnum | None = room_vnum(0)
    SHADOW_DRAGON2: room_vnum | None = room_vnum(0)
    SHADOW_DRAGON3: room_vnum | None = room_vnum(0)
    SHADOW_DRAGON4: room_vnum | None = room_vnum(0)
    SHADOW_DRAGON5: room_vnum | None = room_vnum(0)
    SHADOW_DRAGON6: room_vnum | None = room_vnum(0)
    SHADOW_DRAGON7: room_vnum | None = room_vnum(0)
    ERAPLAYERS: int = 0
    HEDITS: int = 0
    HIGHPCOUNT: int = 0
    LASTNEWS: int = 0
    LASTPAYTYPE: int = 0
    MAJIN_ALLOWED: int = 0
    MOON_UP: int = 0
    PCOUNT: int = 0
    SAIYAN_ALLOWED: int = 0
    SELFISHMETER: int = 0
    TOPCOUNTDOWN: int = 0
    TOPLOADED: int = 0
    TOP_OF_NEWS: int = 0
    INTERESTTIME: int = 0
    LASTINTEREST: int = 0
    LASTPAYOUT: int = 0
    NEWSUPDATE: int = 0
    PCOUNTDATE: int = 0
    PCOUNTDAY: int = 0
    topname: list[str] = field(default_factory=lambda: [""] * 25)
    toppoint: list[int] = field(default_factory=lambda: [0] * 25)
    ch_selling_uid: int | None = None
    ch_buying_uid: int | None = None
    obj_selling_uid: int | None = None
    aucstat: AuctionState = AuctionState.NULL_STATE
    curbid: int = 0
    mapnums: list[list[room_vnum | None]] = field(default_factory=lambda: [[None] * 200 for _ in range(200)])
    save_list: list[save_list_data] = field(default_factory=lambda: [])
    extractions_pending: int = 0
    zone_update_timer: int = 0

    def __post_init__(self) -> None:
        """The entity tables, whose entities are made knowing this world."""
        self.rooms = vnum_table[room_vnum, Room](lambda: Room(self))
        self.mob_prototypes = vnum_table[mob_vnum, MobPrototype](lambda: MobPrototype(self))
        self.object_prototypes = vnum_table[obj_vnum, ObjectPrototype](lambda: ObjectPrototype(self))
        self.zones = vnum_table[zone_vnum, Zone](lambda: Zone(self))
        self.shops = vnum_table[shop_vnum, Shop](lambda: Shop(self))
        self.guilds = vnum_table[guild_vnum, Guild](lambda: Guild(self))

    def each_character(self) -> Iterator[Character]:
        """Every character in the game, NPCs and players alike."""
        return walk(
            [(id_, 0) for id_, _ in self.characters.visit()], lambda id_: self.characters.find(id_), lambda _: 0
        )

    def each_object(self) -> Iterator[Object]:
        """Every object in the game, wherever it is."""
        return walk([(id_, 0) for id_, _ in self.objects.visit()], lambda id_: self.objects.find(id_), lambda _: 0)

    def each_connection(self) -> Iterator[GameSession]:
        """Every connection, playing or not."""
        return walk([(num, 0) for num, _ in self.descriptors.visit()], self.descriptors.find, lambda _: 0)

    def accept(self, transport: Transport, host: str) -> GameSession:
        """A new session on transport, from host, at the account name's prompt (its first prompt is the greeting's).
        Numbers run from 1 to 999 and wrap, skipping any still in use."""
        from dbat.consts import HOST_LENGTH, ConnectionState
        from dbat.net.session import GameSession

        d = GameSession(self, transport, host[:HOST_LENGTH])
        d.login_time = self.now()
        d.has_prompt = True
        d.state = ConnectionState.GET_USER
        while True:
            self.last_desc += 1
            if self.last_desc == 1000:
                self.last_desc = 1
            if not (self.descriptors.find(self.last_desc) is not None and self.descriptors.size() < 999):
                break
        d.number = self.last_desc
        self.descriptors.add(d.number, d)
        return d

    def each_fighting(self) -> Iterator[Character]:
        return each_member_of(self.combat_list)

    def each_affected(self) -> Iterator[Character]:
        return each_member_of(self.affect_list)

    def room(self, vnum: room_vnum | None) -> Room | None:
        return self.rooms.find(vnum) if vnum is not None else None

    def obj_proto(self, vnum: obj_vnum | None) -> ObjectPrototype | None:
        return self.object_prototypes.find(vnum) if vnum is not None else None

    def mob_proto(self, vnum: mob_vnum | None) -> MobPrototype | None:
        return self.mob_prototypes.find(vnum) if vnum is not None else None

    def zone(self, vnum: zone_vnum) -> Zone | None:
        """(zones.cpp)"""
        return self.zones.find(vnum)

    def zone_holding(self, vnum: int | vnum | None) -> Zone | None:
        """The first zone, in vnum order, whose range holds vnum (a room's, an object's or a mob's); None for none."""
        n = raw_or_none(vnum) if not isinstance(vnum, int) else vnum
        for _, zone in self.zones.visit():  # no snapshot: nothing changes the zones meanwhile
            if zone.bot <= n <= zone.top:
                return zone
        return None

    def house(self, vnum: room_vnum | None) -> house_control_rec | None:
        return next((h for h in self.houses if h.vnum == vnum), None)

    def guild(self, vnum: guild_vnum) -> Guild | None:
        """The guild numbered vnum, or None."""
        return self.guilds.find(vnum)

    def shop(self, vnum: shop_vnum) -> Shop | None:
        """The shop numbered vnum, or None."""
        return self.shops.find(vnum)

    def vehicle(self, vnum: obj_vnum) -> Object | None:
        """(systems/vehicles.cpp) A vehicle of that vnum lying in a room, if there is one."""
        for _, i in self.objects.visit():
            if i.type_flag == ItemType.VEHICLE and i.in_room is not None and obj_get_vnum(i) == vnum:
                return i
        return None

    def character_by_uid(self, uid: Uid) -> Character | None:
        """The character uid names (none, quietly, if it names something else)."""
        if uid.kind is not UidKind.CHARACTER:
            return None
        ch = self.characters.find(uid.id)
        if ch is None:
            log_lookup_miss(self, "find_char", "character", uid)
        return ch

    def object_by_uid(self, uid: Uid) -> Object | None:
        """The object uid names (none, quietly, if it names something else)."""
        if uid.kind is not UidKind.OBJECT:
            return None
        obj = self.objects.find(uid.id)
        if obj is None:
            log_lookup_miss(self, "find_obj", "object", uid)
        return obj

    def room_by_uid(self, uid: Uid) -> Room | None:
        """The room uid names."""
        return self.room(room_vnum(uid.id)) if uid.kind is UidKind.ROOM and uid.id >= 0 else None

    def by_uid(self, uid: Uid) -> Character | Object | Room | None:
        """Whatever uid names."""
        if uid.kind is UidKind.CHARACTER:
            return self.character_by_uid(uid)
        if uid.kind is UidKind.OBJECT:
            return self.object_by_uid(uid)
        return self.room_by_uid(uid)

    def object_by_id(self, id_: int) -> Object | None:
        """The object of that id (a miss logged, as by UID)."""
        return self.object_by_uid(Uid(UidKind.OBJECT, id_))

    def find_character(self, name: str) -> Character | None:
        """The first character in the world by name, or by UID."""
        if (uid := Uid.parse(name)) is not None:
            return targetable_character(self.character_by_uid(uid))
        return character_named(self, name, everyone(self))

    def find_object(self, name: str) -> Object | None:
        """The object in the world with that name, or UID."""
        if (uid := Uid.parse(name)) is not None:
            return self.object_by_uid(uid)
        return next((o for _, o in list(self.objects.visit()) if isname(name, o.name)), None)

    def find_room(self, name: str) -> Room | None:
        """A room by UID or vnum."""
        if (uid := Uid.parse(name)) is not None:
            return self.room_by_uid(uid)
        return self.room(room_vnum(parse_int(name)))

    def player_index(self, name: str) -> int:
        for i in range(self.top_of_p_table + 1):
            if str_eq_nocase(self.player_table[i].name, name):
                return i
        return -1

    def player_name(self, id_: int) -> str | None:
        for i in range(self.top_of_p_table + 1):
            if self.player_table[i].id == id_:
                return self.player_table[i].name
        return None

    def player_id(self, name: str) -> int:
        i = self.player_index(name)
        return self.player_table[i].id if i >= 0 else -1

    def player_name_or(self, id_: int, otherwise: str) -> str:
        """(players.cpp) The name of the player of that idnum, or otherwise."""
        name = self.player_name(id_)
        return name if name is not None else otherwise

    def board(self, board_vnum: obj_vnum) -> board_info | None:
        return next((board for board in self.bboards if board.vnum == board_vnum), None)

    def board_proto(self, vnum: obj_vnum) -> ObjectPrototype | None:
        """The prototype of a board's object, or None if it has none."""
        return self.object_prototypes.find(vnum)

    def assembly(self, v: obj_vnum) -> assembly_data | None:
        i = assembly_place(self, v)
        return self.assemblies[i] if i < len(self.assemblies) and self.assemblies[i].lVnum == v else None

    def find_assembly(self, pszAssemblyName: str) -> obj_vnum | None:
        """The first assembly whose object is named so."""
        from dbat.systems.search import isname

        if not pszAssemblyName:
            return None
        for a in self.assemblies:
            proto = self.obj_proto(a.lVnum)
            if proto is None:
                mud_log("SYSERR: assemblyFindAssembly(): Invalid vnum #{:d} in assembly table.", raw_or_none(a.lVnum))
            elif isname(pszAssemblyName, proto.name):
                return a.lVnum
        return None

    def shop_count(self, range_: vnum_range) -> int:
        return sum(1 for shop in self.shops.all() if range_.holds(shop.vnum))

    def guild_count(self, range_: vnum_range) -> int:
        return sum(1 for guild in self.guilds.all() if range_.holds(guild.vnum))

    def room_people(self, room: room_vnum | Room | None) -> Iterator[Character]:
        """The characters in a room (by its vnum, or the room itself)."""
        from dbat.entities import Room

        r = room if isinstance(room, Room) else self.room(room)
        return iter(r.occupants) if r is not None else iter(())

    def room_contents(self, room: room_vnum | Room | None) -> Iterator[Object]:
        """The objects lying in a room."""
        from dbat.entities import Room

        r = room if isinstance(room, Room) else self.room(room)
        return iter(r.inventory) if r is not None else iter(())

    def room_contents_slot(self, room: room_vnum | None) -> id_list | None:
        r = self.room(room)
        return r.contents if r is not None else None

    def first_char(self, list_: id_list) -> Character | None:
        return self.characters.find(list_.newest()) if list_ else None

    def first_obj(self, list_: id_list) -> Object | None:
        """The newest member of a list, as the head of the old linked lists was, or None if it is empty."""
        return self.objects.find(list_.newest()) if list_ else None

    def characters_in(self, list_: id_list) -> Iterator[Character]:
        """The characters in list, which must be a room's people, for code that is handed one."""
        return chars_in_room_list(self, list_)

    def objects_in(self, list_: id_list) -> Iterator[Object]:
        """The objects in list: any of the three lists above, for code that is handed one."""
        return objs_in_content_list(self, list_)

    def players_in_room(self, room: room_vnum | None) -> int:
        num_players = 0
        for i in self.each_connection():
            if i.state != ConnectionState.PLAYING:
                continue
            if i.character is None:
                continue
            if self.room(i.character.in_room) is None:
                continue
            if i.character.in_room != room:
                continue
            if i.character.admlevel >= AdminLevel.IMMORTAL and has_flag(i.character, PrefFlag.NOHASSLE):
                continue  # Ignore Imms
            num_players += 1
        return num_players

    def mob_in_room(self, mob: mob_vnum, room: room_vnum | None) -> bool:
        found = False
        for i in self.each_character():
            if i.mob_vnum() == mob and i.in_room == room:
                found = True
        return found

    def read_object(self, nr: obj_vnum) -> Object | None:
        """A new object from the prototype nr, or None (logged) if there's no such prototype."""
        proto = self.obj_proto(nr)
        if proto is None:
            mud_log("Object (V) {:d} does not exist in database.", nr)
            return None
        return proto.spawn()

    def read_mobile(self, nr: mob_vnum) -> Character | None:
        """A new mob from the prototype nr, or None (logged) if there's no such prototype."""
        proto = self.mob_proto(nr)
        if proto is None:
            mud_log("WARNING: Mobile vnum {:d} does not exist in database.", nr)
            return None
        return proto.spawn()

    def create_object(self) -> Object:
        """A new object of no prototype, added to the object list."""
        obj = Object(self)
        clear_object(obj)
        obj.id = new_object_id(self)
        register_object(obj)
        obj.generation = self.now()
        obj.unique_id = -1
        obj.scripts.assign_from_prototype()
        return obj

    def create_money(self, amount: int) -> Object | None:
        """A pile of so much money, made from nothing (no prototype)."""

        if amount <= 0:
            mud_log("SYSERR: Try to create negative or 0 money. ({:d})", amount)
            return None
        obj = self.create_object()
        descr = extra_descr_data()

        obj.name = "zenni money"
        descr.keyword = "zenni money"
        if amount == 1:
            obj.short_description = "a single zenni"
            obj.description = "One miserable zenni is lying here"
            descr.description = "It's just one miserable little zenni."
        else:
            obj.short_description = money_desc(amount)
            obj.description = CAP(str_format("{} is lying here", money_desc(amount)))
            if amount < 10:
                descr.description = str_format("There is {:d} zenni.", amount)
            elif amount < 100:
                descr.description = str_format("There is about {:d} zenni.", 10 * (amount // 10))
            elif amount < 1000:
                descr.description = str_format("It looks to be about {:d} zenni.", 100 * (amount // 100))
            elif amount < 100000:
                descr.description = str_format(
                    "You guess there is, maybe, {:d} zenni.",
                    1000 * (amount // 1000 + rand_number(self, 0, amount // 1000)),
                )
            else:
                descr.description = "There are is LOT of zenni."

        obj.ex_description = [descr]
        obj.type_flag = ItemType.MONEY
        obj.value[(7)] = Material.GOLD.id
        obj.value[VAL_ALL_MAXHEALTH] = 100
        obj.value[VAL_ALL_HEALTH] = 100
        obj.wear_flags = WearFlag(0)
        set_flag(obj, WearFlag.TAKE, True)
        obj.value[VAL_MONEY_SIZE] = amount
        obj.cost = amount
        obj.item_number = None
        return obj

    def send_to_room(self, room: room_vnum | None, text: str) -> None:
        """text to everyone in room with a descriptor, and to the players watching it (the arena) or listening in."""
        if room is None:
            return
        r = self.room(room)
        if r is not None:
            for id_ in r.people.ids():
                i = self.characters.find(id_)
                if i is not None and i.desc is not None:
                    i.desc.send(text)
        for _, d in self.descriptors.visit():
            if d.state != ConnectionState.PLAYING or d.character is None:
                continue
            ch = d.character
            if (
                ch.player_specials is not None
                and PrefFlag.ARENAWATCH in ch.player_specials.pref
                and arena_watch(ch) == room
            ):
                d.send("@c-----@CArena@c-----@n\r\n{}\r\n@c-----@CArena@c-----@n\r\n", text)
            if ch.listenroom is not None and ch.listenroom.value > 0:
                roll = rand_number(self, 1, 101)
                if ch.listenroom == room and ch.skill(Skill.EAVESDROP) > roll:
                    d.send("-----Eavesdrop-----\r\n{}\r\n-----Eavesdrop-----\r\n", text)

    def send_to_all(self, text: str) -> None:
        """text to everyone playing."""

        for i in self.each_connection():
            if i.state != ConnectionState.PLAYING:
                continue
            i.send(text)

    def send_to_outdoor(self, text: str) -> None:
        """text to everyone playing who's awake and outdoors."""

        if not text:
            return
        for i in self.each_connection():
            if i.state != ConnectionState.PLAYING or i.character is None:
                continue
            if not i.character.is_awake() or not i.character.is_outside():
                continue
            i.send(text)

    def send_to_moon(self, text: str) -> None:
        """text to everyone playing who's awake and can see a moon."""

        if not text:
            return
        for i in self.each_connection():
            if i.state != ConnectionState.PLAYING or i.character is None:
                continue
            if not i.character.is_awake() or not i.character.has_moon():
                continue
            i.send(text)

    def send_to_planet(self, type_: int, planet: RoomFlag, text: str) -> None:
        """text to everyone awake on the planet (type 0), or to those outside there who spot it."""
        from dbat.util.rng import axion_dice

        if not text:
            return
        for i in self.each_connection():
            tch = i.character
            if i.state != ConnectionState.PLAYING or tch is None:
                continue
            if not tch.is_awake() or not has_flag(self.room(tch.in_room), planet):
                continue
            if type_ == 0 or (tch.is_outside() and tch.skill(Skill.SPOT) >= axion_dice(self, -5)):
                i.send(text)

    def send_to_range(self, start: room_vnum, finish: room_vnum, text: str) -> None:
        """text to everyone with a descriptor in the rooms from start to finish (Thx to Jamie Nelson of 4D)."""
        from dbat.util.log import mud_log

        if start > finish:
            mud_log("send_to_range passed start room value greater then finish.")
            return
        for j in self.rooms.vnums():
            if start <= j <= finish:
                for i in self.room_people(j):
                    if i.desc is not None:
                        i.desc.send(text)

    def send_to_imm(self, text: str) -> None:
        """(broadcast.cpp) text to the immortals playing who log, and to the log."""
        if not text:
            return

        for _, i in self.descriptors.visit():
            c = i.character
            if i.state != ConnectionState.PLAYING or c is None:
                continue
            if c.admlevel == AdminLevel.MORTAL or not has_flag(c, PrefFlag.LOG2) or has_flag(c, PlayerFlag.WRITING):
                continue
            i.send("@g[ Log: ")
            i.send(text)
            i.send(" ]@n\n")
        mud_log("{}", text)

    def log_imm_action(self, text: str) -> None:
        """An immortal's deed, written to the request file (unless it has grown too big)."""
        try:
            size = file_size(REQUEST_FILE)
        except OSError as e:
            print(f"SYSERR: Can't stat() file: {e.strerror}", file=sys.stderr)
            return
        if size >= self.config_info.operation.max_filesize * 4:
            return
        if not append_file(REQUEST_FILE, str_format("{:<15.15} :: {}\n", asctime_text(self.now())[4:], text)):
            print("SYSERR: log_imm_action", file=sys.stderr)

    def now(self) -> int:
        """The time, as the game sees it: pinned_time if it's set (for the tests), else the clock."""
        return self.pinned_time if self.pinned_time else int(time.time())


@dataclass(slots=True, eq=False)
class player_index_element:
    """dbat/players.hpp"""

    name: str = ""
    id: int = 0
    level: int = 0
    admlevel: AdminLevel = AdminLevel.MORTAL
    flags: PindexFlag = field(default_factory=lambda: PindexFlag(0))
    last: int = 0
    ship: int = 0
    shiproom: int = 0
    played: int = 0


@dataclass(slots=True, eq=False)
class social_messg:
    """dbat/social.hpp"""

    act_nr: int = 0
    command: str = ""
    sort_as: str = ""
    hide: int = 0
    min_victim_position: Position = Position.DEAD
    min_char_position: Position = Position.DEAD
    min_level_char: int = 0
    char_no_arg: str | None = None
    others_no_arg: str | None = None
    char_found: str | None = None
    others_found: str | None = None
    vict_found: str | None = None
    char_body_found: str | None = None
    others_body_found: str | None = None
    vict_body_found: str | None = None
    not_found: str | None = None
    char_auto: str | None = None
    others_auto: str | None = None
    char_obj_found: str | None = None
    others_obj_found: str | None = None
