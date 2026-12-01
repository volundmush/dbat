"""The game's data structs, first generated from the C++ headers by tools/gen_py_structs.py and
maintained by hand since (the headers are frozen, and the fields are plain Python numbers now:
PYTHON_PORT.md §8.4).

Each is the C++ struct of the same name, its fields in the same order with the same defaults.
A field of a type not ported yet (the DG engine's internals, sockets and the like) is
`object | None`, always None. Unlike the C++'s, these are references: copying one, as a mob is
copied from its prototype, needs code that copies it as the C++ does (PYTHON_PORT.md §0, "Value
semantics")."""

from __future__ import annotations

from dataclasses import dataclass, field
lazy from collections.abc import Iterator

from dbat.c_enum import c_enum
from dbat.consts import (
    AffFlag,
    ExitFlag,
    HouseFlag,
    PindexFlag,
    PlayerFlag,
    PrefFlag,
)
from dbat.dg.program import Program
from dbat.dg.variables import Variables
from dbat.registry import id_list, id_table, vnum_table
from dbat.skills import Ability, Skill
from dbat.util.formatting import Char
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, room_vnum, shop_vnum, trig_vnum, zone_vnum
lazy from dbat.entities import Character, Guild, MobPrototype, Object, ObjectPrototype, Room, Shop, Zone
lazy from dbat.entities.iterate import each_member_of, walk

__all__ = [
    "SIZEOF",
    "GameWorld",
    "Trigger",
    "abil_data",
    "account",
    "act_msgs",
    "advance_data",
    "affected_type",
    "aging_data",
    "alias_data",
    "assembly_data",
    "attack_hit_type",
    "autowiz_data",
    "ban_list_element",
    "board_info",
    "board_memory",
    "board_msg",
    "chargen_draft",
    "command_info",
    "component_data",
    "con_state",
    "config_data",
    "crash_save_data",
    "creation_data",
    "descriptor_data",
    "dg_run_ctx",
    "disabled_data",
    "event",
    "extra_descr_data",
    "feat_info",
    "game_data",
    "game_operation",
    "gauntlet_mob",
    "help_index_element",
    "house_control_file",
    "house_control_rec",
    "mail_letter",
    "mapstruct",
    "mob_special_data",
    "obj_affected_type",
    "obj_spellbook_spell",
    "output_buffer",
    "pclean_criteria_data",
    "player_index_element",
    "player_special_data",
    "pobj_order",
    "q_element",
    "queue",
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
    "stack_data",
    "tick_data",
    "time_data",
    "time_info_data",
    "transform_bonus",
    "transforms_available",
    "trig_index_data",
    "txt_line",
    "txt_q",
    "wait_event_data",
    "weather_data",
]

# Each struct's sizeof() in the C++ (64-bit Linux), for the boot's logs of how much memory records take
SIZEOF: dict[str, int] = {
    "account": 280,
    "extra_descr_data": 64,
    "obj_affected_type": 12,
    "affected_type": 20,
    "assembly_data": 32,
    "component_data": 8,
    "ban_list_element": 88,
    "board_msg": 120,
    "board_memory": 48,
    "board_info": 2456,
    "aging_data": 48,
    "command_info": 56,
    "alias_data": 72,
    "time_data": 40,
    "pclean_criteria_data": 8,
    "abil_data": 6,
    "skill_data": 3,
    "player_special_data": 1632,
    "mob_special_data": 32,
    "Character": 1800,
    "transform_bonus": 112,
    "transforms_available": 16,
    "weather_data": 16,
    "time_info_data": 16,
    "chargen_draft": 52,
    "pobj_order": 152,
    "txt_line": 40,
    "txt_q": 88,
    "output_buffer": 40,
    "descriptor_data": 1216,
    "act_msgs": 56,
    "con_state": 32,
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
    "attack_hit_type": 32,
    "help_index_element": 72,
    "room_direction_data": 136,
    "Room": 336,
    "Guild": 976,
    "obj_spellbook_spell": 8,
    "Object": 640,
    "shop_buy_data": 40,
    "Shop": 392,
    "stack_data": 404,
    "house_control_rec": 216,
    "house_control_file": 32,
    "mail_letter": 56,
    "mapstruct": 8,
    "save_list_data": 8,
    "GameWorld": 815912,
    "player_index_element": 88,
    "gauntlet_mob": 8,
    "social_messg": 608,
    "obj_index_data": 24,
    "mob_index_data": 24,
    "trig_index_data": 24,
}


@dataclass(slots=True, eq=False)
class account:
    """dbat/account.hpp"""

    user: str = ""
    email: str = ""
    pass_: str = ""
    total: int = 0
    rpp: int = 0
    slots: list[str] = field(default_factory=lambda: [""] * 5)
    level: int = 0
    customfile: bool = False
    rbank: int = 0


@dataclass(slots=True, eq=False)
class extra_descr_data:
    """dbat/extradesc.hpp"""

    keyword: str = ""
    description: str = ""


@dataclass(slots=True, eq=False)
class obj_affected_type:
    """dbat/affected.hpp"""

    location: int = 0
    specific: int = 0
    modifier: int = 0


@dataclass(slots=True, eq=False)
class affected_type:
    """dbat/affected.hpp"""

    type: Ability | None = None  # the skill or spell it comes from
    duration: int = 0
    modifier: int = 0
    location: int = 0
    specific: int = 0
    bitvector: AffFlag = AffFlag.DONTUSE  # one flag (an affect's), bit 0 by default


@dataclass(slots=True, eq=False)
class assembly_data:
    """dbat/assemblies.hpp"""

    lVnum: obj_vnum = obj_vnum(0)
    lNumComponents: int = 0
    uchAssemblyType: int = 0
    pComponents: list[component_data] = field(default_factory=lambda: [])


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
    type: int = 0
    date: int = 0
    name: str = ""
    next: ban_list_element | None = None


@dataclass(slots=True, eq=False)
class board_msg:
    """dbat/boards.hpp"""

    timestamp: int = 0
    subject: str = ""
    data: str = ""
    next: board_msg | None = None
    prev: board_msg | None = None
    name: str = ""


@dataclass(slots=True, eq=False)
class board_memory:
    """dbat/boards.hpp"""

    timestamp: int = 0
    next: board_memory | None = None
    name: str = ""


@dataclass(slots=True, eq=False)
class board_info:
    """dbat/boards.hpp"""

    read_lvl: int = 0
    write_lvl: int = 0
    remove_lvl: int = 0
    num_messages: int = 0
    vnum: obj_vnum = obj_vnum(0)
    next: board_info | None = None
    messages: board_msg | None = None
    version: int = 0
    memory: list[board_memory | None] = field(default_factory=lambda: [None] * 301)


@dataclass(slots=True, eq=False)
class aging_data:
    """dbat/consts/races.hpp"""

    adult: int = 0
    classdice: list[list[int]] = field(default_factory=lambda: [[0] * 2 for _ in range(3)])
    middle: int = 0
    old: int = 0
    venerable: int = 0
    maxdice: list[int] = field(default_factory=lambda: [0] * 2)


@dataclass(slots=True, eq=False)
class command_info:
    """dbat/command.hpp"""

    command: str = ""
    sort_as: str = ""
    minimum_position: int = 0
    command_pointer: object | None = None
    minimum_level: int = 0
    minimum_admlevel: int = 0
    subcmd: int = 0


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
class pclean_criteria_data:
    """dbat/characters.hpp"""

    level: int = 0
    days: int = 0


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
    last_olc_targ: object | None = None
    last_olc_mode: int = 0
    host: str = ""
    wimp_level: int = 0
    freeze_level: int = 0
    invis_level: int = 0
    load_room: room_vnum | None = room_vnum(0)
    skills: dict[Skill, skill_data] = field(default_factory=lambda: {})
    pref: PrefFlag = field(default_factory=lambda: PrefFlag(0))
    player_flags: PlayerFlag = field(default_factory=lambda: PlayerFlag(0))
    bad_pws: int = 0
    conditions: list[int] = field(default_factory=lambda: [0] * 3)
    practice_points: int = 0
    comm_hist: list[list[str]] = field(default_factory=lambda: [[] for _ in range(10)])
    olc_zone: zone_vnum | None = zone_vnum(0)
    speaking: int = 0
    color_choices: list[str] = field(default_factory=lambda: [""] * 16)
    murder: int = 0
    trainstr: int = 0
    trainint: int = 0
    traincon: int = 0
    trainwis: int = 0
    trainagl: int = 0
    trainspd: int = 0
    carrying_uid: int = 0
    carried_by_uid: int = 0
    racial_pref: int = 0
    gauntlet: int = 0
    tlevel: int = 0
    ability_trains: int = 0
    feat_points: int = 0


@dataclass(slots=True, eq=False)
class mob_special_data:
    """dbat/characters.hpp"""

    memory: id_list = field(default_factory=lambda: id_list())
    newitem: int = 0
    attack_type: int = 0
    default_pos: int = 0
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
    sky: int = 0
    sunlight: int = 0


@dataclass(slots=True, eq=False)
class time_info_data:
    """dbat/weather.hpp"""

    hours: int = 0
    day: int = 0
    month: int = 0
    year: int = 0


@dataclass(slots=True, eq=False)
class chargen_draft:
    """dbat/chargen_draft.hpp"""

    size: int = -1
    answers: list[int] = field(default_factory=lambda: [0] * 9)
    age: int = -1
    alignment: int = 0
    forget: bool = False


@dataclass(slots=True, eq=False)
class pobj_order:
    """dbat/obj_edit.hpp"""

    class kind(c_enum):
        none = 0
        custom = 1
        restring = 2

    class step(c_enum):
        none = 0
        main = 1
        name_ = 2
        short_desc = 3
        long_desc = 4
        type = 5
        weapon = 6
        quit = 7

    what: pobj_order.kind = kind(0)
    asking: pobj_order.step = step(0)
    name: str = ""
    short_desc: str = ""
    long_desc: str = ""
    was: str = ""
    type: int = 0
    weapon: int = 0
    restrung_id: int = 0


@dataclass(slots=True, eq=False)
class txt_line:
    """dbat/descriptor.hpp"""

    text: str = ""
    aliased: bool = False


@dataclass(slots=True, eq=False)
class txt_q:
    """dbat/descriptor.hpp"""

    lines: list[txt_line] = field(default_factory=lambda: [])
    typed: int = 0


@dataclass(slots=True, eq=False)
class output_buffer:
    """dbat/descriptor.hpp"""

    text: str = ""
    large: bool = False


@dataclass(slots=True, eq=False)
class descriptor_data:
    """dbat/descriptor.hpp"""

    sock: object | None = None  # net::socket
    host: str = ""
    bad_pws: int = 0
    idle_tics: int = 0
    connected: int = 0
    desc_num: int = 0
    login_time: int = 0
    str: object | None = None
    edit_text: str = ""
    draft: str = ""
    backstr: str = ""
    max_str: int = 0
    mail_to: int = 0
    has_prompt: bool = False
    ready: object | None = None  # net::readiness
    raw_input: str = ""
    last_input: str = ""
    out: output_buffer = field(default_factory=lambda: output_buffer())
    history: list[str] = field(default_factory=lambda: [""] * 5)
    history_pos: int = 0
    input: txt_q = field(default_factory=lambda: txt_q())
    character: Character | None = None
    original: Character | None = None
    snooping: descriptor_data | None = None
    snoop_by: descriptor_data | None = None
    olc: object | None = None  # std::unique_ptr<olc_session>
    acct: account = field(default_factory=lambda: account())
    loadplay: str = ""
    writenew: int = 0
    chargen: chargen_draft = field(default_factory=lambda: chargen_draft())
    newsbuf: str = ""
    pobj: pobj_order = field(default_factory=lambda: pobj_order())
    shipmenu: int = 0
    shipsize: int = 0
    shipextra: list[int] = field(default_factory=lambda: [0] * 4)
    shields: int = 0
    armor: int = 0
    drive: int = 0
    shipweap: int = 0
    title: str = ""


@dataclass(slots=True, eq=False)
class act_msgs:
    """dbat/comm.hpp"""

    to_char: str = ""
    to_vict: str = ""
    to_room: str = ""
    hide: bool = False


@dataclass(slots=True, eq=False)
class con_state:
    """dbat/con_states.hpp"""

    state: int = 0
    parse: object | None = None
    prompt: object | None = None
    olc: bool = False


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
    imc_enabled: int = 0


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

    method: int = 0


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
class event:
    """dbat/dg_event.hpp"""

    func: object | None = None
    event_obj: object | None = None
    free_obj: object | None = None
    q_el: q_element | None = None


@dataclass(slots=True, eq=False)
class queue:
    """dbat/dg_event.hpp"""

    head: list[q_element | None] = field(default_factory=lambda: [None] * 10)
    tail: list[q_element | None] = field(default_factory=lambda: [None] * 10)


@dataclass(slots=True, eq=False)
class q_element:
    """dbat/dg_event.hpp"""

    data: object | None = None
    key: int = 0
    prev: q_element | None = None
    next: q_element | None = None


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
class Trigger:
    """dbat/dg_scripts.hpp"""

    index: trig_index_data | None = None
    attach_type: int = 0
    data_type: int = 0
    name: str = ""
    trigger_type: int = 0
    program: Program | None = None
    run: object | None = None  # dg::run_state
    refusal_logged: bool = False
    narg: int = 0
    arglist: str = ""
    wait_event: event | None = None
    purged: bool = False
    var_list: Variables = field(default_factory=lambda: Variables())
    # what followed it when it left its script: a walk of the triggers in progress goes on from there (quirk: as
    # the C++'s linked list did, where a removed trigger kept its next pointer, into triggers removed with it)
    removed_next: Trigger | None = None
    id: int = 0
    extracted: bool = False
    owner_gone: bool = False


@dataclass(slots=True, eq=False)
class script_data:
    """dbat/dg_scripts.hpp"""

    types: int = 0
    triggers: list[Trigger] = field(default_factory=lambda: [])  # first to last, as the C++'s list ran
    global_vars: Variables = field(default_factory=lambda: Variables())
    purged: bool = False
    context: int = 0
    next: script_data | None = None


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
    owner_type: int = 0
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

    next: disabled_data | None = None
    command: command_info | None = None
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
class attack_hit_type:
    """dbat/spells.hpp"""

    singular: str = ""
    plural: str = ""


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


@dataclass(slots=True, eq=False)
class shop_buy_data:
    """dbat/shop.hpp"""

    type: int = 0
    keywords: str = ""


@dataclass(slots=True, eq=False)
class stack_data:
    """dbat/shop.hpp"""

    data: list[int] = field(default_factory=lambda: [0] * 100)
    len: int = 0


@dataclass(slots=True, eq=False)
class house_control_rec:
    """dbat/house.hpp"""

    vnum: room_vnum | None = room_vnum(0)
    atrium: room_vnum | None = room_vnum(0)
    exit_num: int = 0
    built_on: int = 0
    mode: int = 0
    owner: int = 0
    num_of_guests: int = 0
    guests: list[int] = field(default_factory=lambda: [0] * 10)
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
    type: int = 0


@dataclass(slots=True, eq=False)
class GameWorld:
    """dbat/game_world.hpp"""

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
    cmd_say: int = 0
    cmd_tell: int = 0
    cmd_emote: int = 0
    cmd_slap: int = 0
    cmd_puke: int = 0
    trig_index: vnum_table[trig_vnum, trig_index_data] = field(
        default_factory=lambda: vnum_table[trig_vnum, trig_index_data](trig_index_data)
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
    event_q: queue | None = None
    player_table: list[player_index_element] = field(default_factory=lambda: [])
    top_of_p_table: int = 0
    top_of_p_file: int = 0
    top_idnum: int = 0
    descriptors: id_table[descriptor_data] = field(default_factory=lambda: id_table[descriptor_data]())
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
    complete_cmd_info: list[command_info] = field(default_factory=lambda: [])
    cmd_sort_info: list[int] = field(default_factory=lambda: [])
    spell_sort_info: list[int] = field(default_factory=lambda: [0] * 600)
    feat_list: list[feat_info] = field(default_factory=lambda: [feat_info() for _ in range(252)])
    feat_sort_info: list[int] = field(default_factory=lambda: [0] * 750)
    disabled_first: disabled_data | None = None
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
    context_help_list: list[str] = field(default_factory=lambda: [""] * 140)
    bboards: board_info | None = None
    BOARDNEWBUI: int = 0
    BOARDNEWCOD: int = 0
    BOARDNEWDUO: int = 0
    BOARDNEWIMM: int = 0
    BOARDNEWMORT: int = 0
    mail: list[mail_letter] = field(default_factory=lambda: [])
    house_control: list[house_control_rec] = field(default_factory=lambda: [house_control_rec() for _ in range(1000)])
    num_of_houses: int = 0
    ban_list: ban_list_element | None = None
    invalid_list: list[str] = field(default_factory=lambda: [])
    g_pAssemblyTable: list[assembly_data] = field(default_factory=lambda: [])
    g_lNumAssemblies: int = 0
    SHENRON: int = 0
    DRAGONC: int = 0
    dballtime: int = 0
    WISHTIME: int = 0
    DRAGONR: room_vnum | None = room_vnum(0)
    DRAGONZ: zone_vnum = zone_vnum(0)
    WISH: list[int] = field(default_factory=lambda: [0] * 2)
    EDRAGON_uid: int = 0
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
    ch_selling_uid: int = 0
    ch_buying_uid: int = 0
    obj_selling_uid: int = 0
    aucstat: int = 0
    curbid: int = 0
    bfs_queue_head: object | None = None
    bfs_queue_tail: object | None = None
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

    def each_connection(self) -> Iterator[descriptor_data]:
        """Every connection, playing or not."""
        return walk([(num, 0) for num, _ in self.descriptors.visit()], self.descriptors.find, lambda _: 0)

    def each_fighting(self) -> Iterator[Character]:
        return each_member_of(self.combat_list)

    def each_affected(self) -> Iterator[Character]:
        return each_member_of(self.affect_list)


@dataclass(slots=True, eq=False)
class player_index_element:
    """dbat/players.hpp"""

    name: str = ""
    id: int = 0
    level: int = 0
    admlevel: int = 0
    flags: PindexFlag = field(default_factory=lambda: PindexFlag(0))
    last: int = 0
    ship: int = 0
    shiproom: int = 0
    played: int = 0


@dataclass(slots=True, eq=False)
class gauntlet_mob:
    """dbat/reset.hpp"""

    vroom: room_vnum = room_vnum(0)
    vmob: mob_vnum = mob_vnum(0)


@dataclass(slots=True, eq=False)
class social_messg:
    """dbat/social.hpp"""

    act_nr: int = 0
    command: str = ""
    sort_as: str = ""
    hide: int = 0
    min_victim_position: int = 0
    min_char_position: int = 0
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


@dataclass(slots=True, eq=False)
class trig_index_data:
    """dbat/index.hpp"""

    vnum: trig_vnum = trig_vnum(0)
    number: int = 0
    func: object | None = None
    proto: Trigger | None = None
