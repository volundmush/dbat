"""The game's data structs, generated from the C++ headers by tools/gen_py_structs.py:
don't edit.

Each is the C++ struct of the same name, its fields in the same order with the same defaults.
A field of a type not ported yet (the DG engine's internals, sockets and the like) is
`object | None`, always None. Unlike the C++'s, these are references: copying one, as a mob is
copied from its prototype, needs code that copies it as the C++ does (PYTHON_PORT.md §0, "Value
semantics")."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar

from dbat.c_enum import c_enum
from dbat.consts import (
    admin_flag,
    aff_flag,
    body_part,
    exit_flag,
    extra_flag,
    house_flag,
    mag_component,
    mag_routine,
    mag_save,
    mob_flag,
    pindex_flag,
    player_flag,
    pref_flag,
    room_flag,
    shop_flag,
    skill_flag,
    skill_kind,
    spell_target,
    trade_flag,
    wear_flag,
    zone_flag,
)
from dbat.dg.program import program
from dbat.dg.vars import var_store
from dbat.flag_set import flag_set
from dbat.registry import id_list, id_table, vnum_table
from dbat.util.cfloat import float32
from dbat.util.cint import int8, int16, uint8, uint16
from dbat.util.formatting import Char
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, room_vnum, shop_vnum, trig_vnum, zone_vnum

__all__ = [
    "SIZEOF",
    "GameWorld",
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
    "char_data",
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
    "guild_data",
    "help_index_element",
    "house_control_file",
    "house_control_rec",
    "mail_letter",
    "mapstruct",
    "mob_index_data",
    "mob_special_data",
    "obj_affected_type",
    "obj_data",
    "obj_index_data",
    "obj_spellbook_spell",
    "output_buffer",
    "pclean_criteria_data",
    "player_index_element",
    "player_special_data",
    "pobj_order",
    "q_element",
    "queue",
    "reset_com",
    "room_data",
    "room_direction_data",
    "room_numbers",
    "run_result",
    "save_list_data",
    "script_data",
    "script_memory",
    "script_owner",
    "shop_buy_data",
    "shop_data",
    "skill_data",
    "social_messg",
    "spell_info_type",
    "stack_data",
    "tick_data",
    "time_data",
    "time_info_data",
    "transform_bonus",
    "transforms_available",
    "trig_data",
    "trig_index_data",
    "txt_line",
    "txt_q",
    "wait_event_data",
    "weather_data",
    "zone_data",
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
    "char_data": 1800,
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
    "zone_data": 144,
    "trig_data": 224,
    "script_data": 64,
    "wait_event_data": 24,
    "script_memory": 48,
    "run_result": 8,
    "dg_run_ctx": 200,
    "disabled_data": 56,
    "feat_info": 24,
    "spell_info_type": 432,
    "attack_hit_type": 32,
    "help_index_element": 72,
    "room_direction_data": 136,
    "room_data": 336,
    "guild_data": 976,
    "obj_spellbook_spell": 8,
    "obj_data": 640,
    "shop_buy_data": 40,
    "shop_data": 392,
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

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"type": int16, "duration": int16}

    type: int = 0  # int16_t: a store wraps, as C's does
    duration: int = 0  # int16_t: a store wraps, as C's does
    modifier: int = 0
    location: int = 0
    specific: int = 0
    bitvector: aff_flag = aff_flag(0)

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class assembly_data:
    """dbat/assemblies.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"uchAssemblyType": uint8}

    lVnum: obj_vnum = obj_vnum(0)
    lNumComponents: int = 0
    uchAssemblyType: int = 0  # unsigned char: a store wraps, as C's does
    pComponents: list[component_data] = field(default_factory=lambda: [])

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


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

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {
        "minimum_position": int8,
        "minimum_level": int16,
        "minimum_admlevel": int16,
    }

    command: str = ""
    sort_as: str = ""
    minimum_position: int = 0  # int8_t: a store wraps, as C's does
    command_pointer: object | None = None
    minimum_level: int = 0  # int16_t: a store wraps, as C's does
    minimum_admlevel: int = 0  # int16_t: a store wraps, as C's does
    subcmd: int = 0

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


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

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {
        "str": int8,
        "intel": int8,
        "wis": int8,
        "dex": int8,
        "con": int8,
        "cha": int8,
    }

    str: int = 0  # int8_t: a store wraps, as C's does
    intel: int = 0  # int8_t: a store wraps, as C's does
    wis: int = 0  # int8_t: a store wraps, as C's does
    dex: int = 0  # int8_t: a store wraps, as C's does
    con: int = 0  # int8_t: a store wraps, as C's does
    cha: int = 0  # int8_t: a store wraps, as C's does

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class skill_data:
    """dbat/characters.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"base": int8, "mod": int8, "perf": int8}

    base: int = 0  # int8_t: a store wraps, as C's does
    mod: int = 0  # int8_t: a store wraps, as C's does
    perf: int = 0  # int8_t: a store wraps, as C's does

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class player_special_data:
    """dbat/characters.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"freeze_level": int8, "invis_level": int16, "bad_pws": uint8}

    poofin: str = ""
    poofout: str = ""
    aliases: list[alias_data] = field(default_factory=lambda: [])
    last_tell: int = 0
    last_olc_targ: object | None = None
    last_olc_mode: int = 0
    host: str = ""
    wimp_level: int = 0
    freeze_level: int = 0  # int8_t: a store wraps, as C's does
    invis_level: int = 0  # int16_t: a store wraps, as C's does
    load_room: room_vnum | None = room_vnum(0)
    skills: dict[int, skill_data] = field(default_factory=lambda: {})
    pref: flag_set[pref_flag] = field(default_factory=lambda: flag_set(pref_flag))
    player_flags: flag_set[player_flag] = field(default_factory=lambda: flag_set(player_flag))
    bad_pws: int = 0  # uint8_t: a store wraps, as C's does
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

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class mob_special_data:
    """dbat/characters.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {
        "attack_type": int8,
        "default_pos": int8,
        "damnodice": int8,
        "damsizedice": int8,
    }

    memory: id_list = field(default_factory=lambda: id_list())
    newitem: int = 0
    attack_type: int = 0  # int8_t: a store wraps, as C's does
    default_pos: int = 0  # int8_t: a store wraps, as C's does
    damnodice: int = 0  # int8_t: a store wraps, as C's does
    damsizedice: int = 0  # int8_t: a store wraps, as C's does

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class char_data:
    """dbat/characters.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {
        "sex": int8,
        "weight": uint8,
        "height": uint8,
        "hairl": int8,
        "hairs": int8,
        "hairc": int8,
        "skin": int8,
        "eye": int8,
        "distfea": int8,
        "position": int8,
        "song": int16,
        "fury": int16,
        "clones": int16,
    }

    id: int = 0
    idnum: int = 0
    pfilepos: int = 0
    nr: mob_vnum | None = mob_vnum(0)
    in_room: room_vnum | None = room_vnum(0)
    was_in_room: room_vnum | None = room_vnum(0)
    wait: int = 0
    name: str = ""
    short_descr: str = ""
    long_descr: str = ""
    description: str = ""
    title: str = ""
    size: int = 0
    sex: int = 0  # int8_t: a store wraps, as C's does
    race: int = 0
    chclass: int = 0
    admlevel: int = 0
    admflags: flag_set[admin_flag] = field(default_factory=lambda: flag_set(admin_flag))
    hometown: room_vnum | None = room_vnum(0)
    time: time_data = field(default_factory=lambda: time_data())
    weight: int = 0  # uint8_t: a store wraps, as C's does
    height: int = 0  # uint8_t: a store wraps, as C's does
    alignment: int = 0
    hairl: int = 0  # int8_t: a store wraps, as C's does
    hairs: int = 0  # int8_t: a store wraps, as C's does
    hairc: int = 0  # int8_t: a store wraps, as C's does
    skin: int = 0  # int8_t: a store wraps, as C's does
    eye: int = 0  # int8_t: a store wraps, as C's does
    distfea: int = 0  # int8_t: a store wraps, as C's does
    aura: int = 0
    feature: str = ""
    rdisplay: str = ""
    voice: str = ""
    real_abils: abil_data = field(default_factory=lambda: abil_data())
    aff_abils: abil_data = field(default_factory=lambda: abil_data())
    player_specials: player_special_data | None = None
    mob_specials: mob_special_data = field(default_factory=lambda: mob_special_data())
    affected: list[affected_type] = field(default_factory=lambda: [])
    equipment: list[obj_data | None] = field(default_factory=lambda: [None] * 23)
    carrying: id_list = field(default_factory=lambda: id_list())
    carry_weight: int = 0
    carry_items: int = 0
    desc: descriptor_data | None = None
    loguser: str = ""
    proto_script: list[trig_vnum] = field(default_factory=lambda: [])
    script: script_data | None = None
    memory: script_memory | None = None
    followers: id_list = field(default_factory=lambda: id_list())
    master_uid: int = 0
    master_id: int = 0
    fighting_uid: int = 0
    position: int = 0  # int8_t: a store wraps, as C's does
    timer: int = 0
    sits_uid: int = 0
    blocks_uid: int = 0
    blocked_uid: int = 0
    absorbing_uid: int = 0
    absorbby_uid: int = 0
    defender_uid: int = 0
    defending_uid: int = 0
    poisonby_uid: int = 0
    grap: int = 0
    grappling_uid: int = 0
    grappled_uid: int = 0
    skill_slots: int = 0
    forgeting: int = 0
    forgetcount: int = 0
    mob_flags: flag_set[mob_flag] = field(default_factory=lambda: flag_set(mob_flag))
    affected_by: flag_set[aff_flag] = field(default_factory=lambda: flag_set(aff_flag))
    song: int = 0  # short: a store wraps, as C's does
    powerattack: int = 0
    combatexpertise: int = 0
    gold: int = 0
    bank_gold: int = 0
    lastint: int = 0
    level: int = 0
    exp: int = 0
    upgrade: int = 0
    race_level: int = 0
    level_adj: int = 0
    basepl: int = 0
    baseki: int = 0
    basest: int = 0
    max_mana: int = 0
    max_hit: int = 0
    max_move: int = 0
    max_ki: int = 0
    health: float = 0.0
    energy: float = 0.0
    stamina: float = 0.0
    life: float = 0.0
    suppression: int = 0
    charge: int = 0
    chargeto: int = 0
    barrier: int = 0
    boosts: int = 0
    altitude: int = 0
    spam: int = 0
    lastpl: int = 0
    lboard: list[int] = field(default_factory=lambda: [0] * 5)
    absorbs: int = 0
    ingestLearned: int = 0
    sleeptime: int = 0
    foodr: int = 0
    overf: bool = False
    tail_growth: int = 0
    rage_meter: int = 0
    fury: int = 0  # short: a store wraps, as C's does
    listenroom: room_vnum | None = room_vnum(0)
    eavesdir: int = 0
    arenawatch: int = 0
    drag_uid: int = 0
    dragged_uid: int = 0
    mindlink_uid: int = 0
    lasthit: int = 0
    limbs: list[int] = field(default_factory=lambda: [0] * 4)
    limb_condition: list[int] = field(default_factory=lambda: [0] * 4)
    bodyparts: flag_set[body_part] = field(default_factory=lambda: flag_set(body_part))
    rewtime: int = 0
    genome: list[int] = field(default_factory=lambda: [0] * 2)
    rp: int = 0
    trp: int = 0
    rbank: int = 0
    combo: int = 0
    lastattack: int = 0
    combhits: int = 0
    ping: int = 0
    radar1: room_vnum | None = room_vnum(0)
    radar2: room_vnum | None = room_vnum(0)
    radar3: room_vnum | None = room_vnum(0)
    starphase: int = 0
    mimic: int = 0
    ccpoints: int = 0
    negcount: int = 0
    bonuses: list[int] = field(default_factory=lambda: [0] * 52)
    choice: int = 0
    cooldown: int = 0
    backstabcool: int = 0
    con_cooldown: int = 0
    con_sdcooldown: int = 0
    gooptime: int = 0
    death_type: int = 0
    dcount: int = 0
    droom: room_vnum | None = room_vnum(0)
    deathtime: int = 0
    moltexp: int = 0
    moltlevel: int = 0
    majinizer: int = 0
    majinize: int = 0
    speedboost: int = 0
    armor_last: int = 0
    accuracy: int = 0
    armor: int = 0
    transclass: int = 0
    transcost: list[int] = field(default_factory=lambda: [0] * 6)
    kaioken: int = 0
    accuracy_mod: int = 0
    fishstate: int = 0
    temp_prompt: str = ""
    personality: int = 0
    combine: int = 0
    linker: bool = False
    throws: int = 0
    lifeperc: int = 0
    mobcharge: int = 0
    preference: int = 0
    aggtimer: int = 0
    blesslvl: int = 0
    lifebonus: int = 0
    asb: int = 0
    regen: int = 0
    original_uid: int = 0
    clones: int = 0  # short: a store wraps, as C's does
    relax_count: int = 0

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class transform_bonus:
    """dbat/transformations.hpp"""

    bonus: int = 0
    mult: float = 0.0
    drain: float = 0.0
    flag: player_flag | None = None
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

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"year": int16}

    hours: int = 0
    day: int = 0
    month: int = 0
    year: int = 0  # int16_t: a store wraps, as C's does

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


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

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"bad_pws": int8, "idle_tics": int8}

    sock: object | None = None  # net::socket
    host: str = ""
    bad_pws: int = 0  # int8_t: a store wraps, as C's does
    idle_tics: int = 0  # int8_t: a store wraps, as C's does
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
    character: char_data | None = None
    original: char_data | None = None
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

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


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

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"exp_multiplier": float32}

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
    exp_multiplier: float = 0.0  # float: a store rounds, as C's does

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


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

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"DFLT_PORT": uint16}

    DFLT_PORT: int = 0  # uint16_t: a store wraps, as C's does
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

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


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
class zone_data:
    """dbat/zones.hpp"""

    number: zone_vnum = zone_vnum(0)
    name: str = ""
    builders: str = ""
    lifespan: int = 0
    age: int = 0
    bot: int = 0
    top: int = 0
    reset_mode: int = 0
    min_level: int = 0
    max_level: int = 0
    zone_flags: flag_set[zone_flag] = field(default_factory=lambda: flag_set(zone_flag))
    cmd: list[reset_com] = field(default_factory=lambda: [])


@dataclass(slots=True, eq=False)
class trig_data:
    """dbat/dg_scripts.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"attach_type": uint8, "data_type": uint8}

    index: trig_index_data | None = None
    attach_type: int = 0  # uint8_t: a store wraps, as C's does
    data_type: int = 0  # uint8_t: a store wraps, as C's does
    name: str = ""
    trigger_type: int = 0
    program: program | None = None
    run: object | None = None  # dg::run_state
    refusal_logged: bool = False
    narg: int = 0
    arglist: str = ""
    wait_event: event | None = None
    purged: bool = False
    var_list: var_store = field(default_factory=lambda: var_store())
    next: trig_data | None = None
    id: int = 0
    extracted: bool = False
    owner_gone: bool = False

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class script_data:
    """dbat/dg_scripts.hpp"""

    types: int = 0
    trig_list: trig_data | None = None
    global_vars: var_store = field(default_factory=lambda: var_store())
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
    next: script_memory | None = None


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

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"level": int16}

    next: disabled_data | None = None
    command: command_info | None = None
    disabled_by: str = ""
    level: int = 0  # int16_t: a store wraps, as C's does
    subcmd: int = 0

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class feat_info:
    """dbat/feats.hpp"""

    name: str = ""
    in_game: bool = False
    can_learn: bool = False
    can_stack: bool = False


@dataclass(slots=True, eq=False)
class spell_info_type:
    """dbat/spells.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"min_position": int8}

    min_position: int = 0  # int8_t: a store wraps, as C's does
    mana_min: int = 0
    mana_max: int = 0
    mana_change: int = 0
    ki_min: int = 0
    ki_max: int = 0
    ki_change: int = 0
    min_level: list[int] = field(default_factory=lambda: [0] * 31)
    routines: flag_set[mag_routine] = field(default_factory=lambda: flag_set(mag_routine))
    violent: bool = False
    targets: flag_set[spell_target] = field(default_factory=lambda: flag_set(spell_target))
    name: str = ""
    wear_off_msg: str = ""
    race_can_learn: list[int] = field(default_factory=lambda: [0] * 24)
    skilltype: flag_set[skill_kind] = field(default_factory=lambda: flag_set(skill_kind))
    flags: flag_set[skill_flag] = field(default_factory=lambda: flag_set(skill_flag))
    save_flags: flag_set[mag_save] = field(default_factory=lambda: flag_set(mag_save))
    comp_flags: flag_set[mag_component] = field(default_factory=lambda: flag_set(mag_component))
    can_learn_skill: list[int] = field(default_factory=lambda: [0] * 31)
    spell_level: int = 0
    school: int = 0
    domain: int = 0

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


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
    exit_info: flag_set[exit_flag] = field(default_factory=lambda: flag_set(exit_flag))
    key: obj_vnum | None = obj_vnum(0)
    to_room: room_vnum | None = room_vnum(0)
    dclock: int = 0
    dchide: int = 0
    dcskill: int = 0
    dcmove: int = 0
    failsavetype: int = 0
    dcfailsave: int = 0
    failroom: room_vnum | None = room_vnum(0)
    totalfailroom: room_vnum | None = room_vnum(0)


@dataclass(slots=True, eq=False)
class room_data:
    """dbat/rooms.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"light": int8}

    number: room_vnum = room_vnum(0)
    zone: zone_data | None = None
    sector_type: int = 0
    name: str = ""
    description: str = ""
    ex_description: list[extra_descr_data] = field(default_factory=lambda: [])
    dir_option: list[room_direction_data | None] = field(default_factory=lambda: [None] * 12)
    room_flags: flag_set[room_flag] = field(default_factory=lambda: flag_set(room_flag))
    proto_script: list[trig_vnum] = field(default_factory=lambda: [])
    script: script_data | None = None
    light: int = 0  # int8_t: a store wraps, as C's does
    func: object | None = None
    contents: id_list = field(default_factory=lambda: id_list())
    people: id_list = field(default_factory=lambda: id_list())
    timed: int = 0
    dmg: int = 0
    gravity: int = 0
    geffect: int = 0

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class guild_data:
    """dbat/guild.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"charge": float32}

    vnum: guild_vnum = guild_vnum(0)
    skills: list[bool] = field(default_factory=lambda: [False] * 600)
    charge: float = 0.0  # float: a store rounds, as C's does
    no_such_skill: str = ""
    not_enough_gold: str = ""
    minlvl: int = 0
    gm: mob_vnum | None = mob_vnum(0)
    with_who: flag_set[trade_flag] = field(default_factory=lambda: flag_set(trade_flag))
    open: int = 0
    close: int = 0
    func: object | None = None
    feats: list[bool] = field(default_factory=lambda: [False] * 252)

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class obj_spellbook_spell:
    """dbat/objects.hpp"""

    spellname: int = 0
    pages: int = 0


@dataclass(slots=True, eq=False)
class obj_data:
    """dbat/objects.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"type_flag": int8, "worn_on": int16}

    item_number: obj_vnum | None = obj_vnum(0)
    in_room: room_vnum | None = room_vnum(0)
    room_loaded: room_vnum | None = room_vnum(0)
    value: list[int] = field(default_factory=lambda: [0] * 16)
    type_flag: int = 0  # int8_t: a store wraps, as C's does
    level: int = 0
    wear_flags: flag_set[wear_flag] = field(default_factory=lambda: flag_set(wear_flag))
    extra_flags: flag_set[extra_flag] = field(default_factory=lambda: flag_set(extra_flag))
    weight: int = 0
    cost: int = 0
    timer: int = 0
    bitvector: flag_set[aff_flag] = field(default_factory=lambda: flag_set(aff_flag))
    size: int = 0
    affected: list[obj_affected_type] = field(default_factory=lambda: [obj_affected_type() for _ in range(6)])
    name: str = ""
    description: str = ""
    short_description: str = ""
    action_description: str = ""
    ex_description: list[extra_descr_data] = field(default_factory=lambda: [])
    carried_by: char_data | None = None
    worn_by: char_data | None = None
    worn_on: int = 0  # int16_t: a store wraps, as C's does
    in_obj: obj_data | None = None
    contains: id_list = field(default_factory=lambda: id_list())
    id: int = 0
    generation: int = 0
    unique_id: int = 0
    proto_script: list[trig_vnum] = field(default_factory=lambda: [])
    script: script_data | None = None
    sitting_uid: int = 0
    scoutfreq: int = 0
    lload: int = 0
    healcharge: int = 0
    kicharge: int = 0
    kitype: int = 0
    user_uid: int = 0
    target_uid: int = 0
    distance: int = 0
    foob: int = 0
    aucter: int = 0
    curBidder: int = 0
    aucTime: int = 0
    bid: int = 0
    startbid: int = 0
    auctname: str = ""
    posttype: int = 0
    posted_to_uid: int = 0
    fellow_wall_uid: int = 0
    cost_per_day: int = 0
    sbinfo: list[obj_spellbook_spell] | None = None

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class shop_buy_data:
    """dbat/shop.hpp"""

    type: int = 0
    keywords: str = ""


@dataclass(slots=True, eq=False)
class shop_data:
    """dbat/shop.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"profit_buy": float32, "profit_sell": float32}

    vnum: shop_vnum = shop_vnum(0)
    producing: list[obj_vnum] = field(default_factory=lambda: [])
    profit_buy: float = 0.0  # float: a store rounds, as C's does
    profit_sell: float = 0.0  # float: a store rounds, as C's does
    type: list[shop_buy_data] = field(default_factory=lambda: [])
    no_such_item1: str = ""
    no_such_item2: str = ""
    missing_cash1: str = ""
    missing_cash2: str = ""
    do_not_buy: str = ""
    message_buy: str = ""
    message_sell: str = ""
    temper1: int = 0
    bitvector: flag_set[shop_flag] = field(default_factory=lambda: flag_set(shop_flag))
    keeper: mob_vnum | None = mob_vnum(0)
    with_who: flag_set[trade_flag] = field(default_factory=lambda: flag_set(trade_flag))
    in_room: list[room_vnum] = field(default_factory=lambda: [])
    open1: int = 0
    open2: int = 0
    close1: int = 0
    close2: int = 0
    bankAccount: int = 0
    lastsort: int = 0
    func: object | None = None

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class stack_data:
    """dbat/shop.hpp"""

    data: list[int] = field(default_factory=lambda: [0] * 100)
    len: int = 0


@dataclass(slots=True, eq=False)
class house_control_rec:
    """dbat/house.hpp"""

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"exit_num": int16}

    vnum: room_vnum | None = room_vnum(0)
    atrium: room_vnum | None = room_vnum(0)
    exit_num: int = 0  # int16_t: a store wraps, as C's does
    built_on: int = 0
    mode: int = 0
    owner: int = 0
    num_of_guests: int = 0
    guests: list[int] = field(default_factory=lambda: [0] * 10)
    last_payment: int = 0
    bitvector: flag_set[house_flag] = field(default_factory=lambda: flag_set(house_flag))
    builtby: int = 0
    spare2: int = 0
    spare3: int = 0
    spare4: int = 0
    spare5: int = 0
    spare6: int = 0
    spare7: int = 0

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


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

    _narrow: ClassVar[dict[str, Callable[[Any], Any]]] = {"port": uint16, "exp_multiplier": float32}

    rooms: vnum_table[room_vnum, room_data] = field(default_factory=lambda: vnum_table[room_vnum, room_data](room_data))
    characters: id_table[char_data] = field(default_factory=lambda: id_table[char_data]())
    objects: id_table[obj_data] = field(default_factory=lambda: id_table[obj_data]())
    extracted_objects: list[obj_data | None] = field(default_factory=lambda: [])
    affect_list: id_table[char_data] = field(default_factory=lambda: id_table[char_data]())
    combat_list: id_table[char_data] = field(default_factory=lambda: id_table[char_data]())
    mob_index: vnum_table[mob_vnum, mob_index_data] = field(
        default_factory=lambda: vnum_table[mob_vnum, mob_index_data](mob_index_data)
    )
    mob_proto: vnum_table[mob_vnum, char_data] = field(
        default_factory=lambda: vnum_table[mob_vnum, char_data](char_data)
    )
    max_mob_id: int = 0
    obj_index: vnum_table[obj_vnum, obj_index_data] = field(
        default_factory=lambda: vnum_table[obj_vnum, obj_index_data](obj_index_data)
    )
    obj_proto: vnum_table[obj_vnum, obj_data] = field(default_factory=lambda: vnum_table[obj_vnum, obj_data](obj_data))
    max_obj_id: int = 0
    obj_unique_hash_pools: object | None = None
    mob_specials_used: int = 0
    number_of_assassins: int = 0
    xap_objs: bool = False
    zones: vnum_table[zone_vnum, zone_data] = field(default_factory=lambda: vnum_table[zone_vnum, zone_data](zone_data))
    reset_q: list[zone_vnum] = field(default_factory=lambda: [])
    shops: vnum_table[shop_vnum, shop_data] = field(default_factory=lambda: vnum_table[shop_vnum, shop_data](shop_data))
    guilds: vnum_table[guild_vnum, guild_data] = field(
        default_factory=lambda: vnum_table[guild_vnum, guild_data](guild_data)
    )
    cmd_say: int = 0
    cmd_tell: int = 0
    cmd_emote: int = 0
    cmd_slap: int = 0
    cmd_puke: int = 0
    trig_index: vnum_table[trig_vnum, trig_index_data] = field(
        default_factory=lambda: vnum_table[trig_vnum, trig_index_data](trig_index_data)
    )
    triggers: id_table[trig_data] = field(default_factory=lambda: id_table[trig_data]())
    max_trig_id: int = 0
    extracted_triggers: list[trig_data | None] = field(default_factory=lambda: [])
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
    port: int = 0  # uint16_t: a store wraps, as C's does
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
    exp_multiplier: float = 0.0  # float: a store rounds, as C's does
    r_mortal_start_room: room_vnum = room_vnum(0)
    r_immort_start_room: room_vnum = room_vnum(0)
    r_frozen_start_room: room_vnum = room_vnum(0)
    level_version: str = ""
    level_vernum: int = 0
    save_classes: list[list[int]] = field(default_factory=lambda: [[0] * 31 for _ in range(3)])
    basehit_classes: list[int] = field(default_factory=lambda: [0] * 31)
    complete_cmd_info: list[command_info] = field(default_factory=lambda: [])
    cmd_sort_info: list[int] = field(default_factory=lambda: [])
    spell_info: list[spell_info_type] = field(default_factory=lambda: [spell_info_type() for _ in range(600)])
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

    if not TYPE_CHECKING:  # so that the checker still checks the names of the fields assigned

        def __setattr__(self, name: str, value: Any) -> None:
            wrap = self._narrow.get(name)
            object.__setattr__(self, name, value if wrap is None else wrap(value))


@dataclass(slots=True, eq=False)
class player_index_element:
    """dbat/players.hpp"""

    name: str = ""
    id: int = 0
    level: int = 0
    admlevel: int = 0
    flags: flag_set[pindex_flag] = field(default_factory=lambda: flag_set(pindex_flag))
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
class obj_index_data:
    """dbat/index.hpp"""

    vnum: obj_vnum = obj_vnum(0)
    number: int = 0
    func: object | None = None
    proto: trig_data | None = None


@dataclass(slots=True, eq=False)
class mob_index_data:
    """dbat/index.hpp"""

    vnum: mob_vnum = mob_vnum(0)
    number: int = 0
    func: object | None = None
    proto: trig_data | None = None


@dataclass(slots=True, eq=False)
class trig_index_data:
    """dbat/index.hpp"""

    vnum: trig_vnum = trig_vnum(0)
    number: int = 0
    func: object | None = None
    proto: trig_data | None = None
