"""Item crafting, repair and use, as libs/dbat/src/commands/other/items.cpp (split from act.other.c): create (form),
recharge, srepair, upgrade, ingest, plant, forgery, appraise, disguise, use, value (wimpy), compare, break and fix.

A majin's ingesting ends in a death, and magic items cast spells: both raise until fighting and the spells are
ported (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.act_item import do_wear
from dbat.commands.cmdargs import find_carried, find_char, reject
from dbat.commands.command import ported
from dbat.consts import (
    ADMLVL_NONE,
    APPLY_FEAT,
    APPLY_LIFEMAX,
    APPLY_REGEN,
    APPLY_SKILL,
    APPLY_TRAIN,
    BONUS_HEALER,
    ITEM_ARMOR,
    ITEM_POTION,
    ITEM_SCROLL,
    ITEM_WEAPON,
    MATERIAL_FOOD,
    MATERIAL_LIQUID,
    MATERIAL_ORGANIC,
    MATERIAL_PAPER,
    MAX_OBJ_AFFECT,
    NUM_WEARS,
    POS_SLEEPING,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_5SEC,
    SCMD_QUAFF,
    SCMD_RECITE,
    SCMD_USE,
    SCMD_WIMPY,
    SKILL_APPRAISE,
    SKILL_CONCENTRATION,
    SKILL_CREATE,
    SKILL_DISGUISE,
    SKILL_FIRST_AID,
    SKILL_FORGERY,
    SKILL_REPAIR,
    SKILL_SLEIGHT_OF_HAND,
    SKILL_SPOT,
    VAL_ALL_HEALTH,
    VAL_ALL_MATERIAL,
    VAL_ARMOR_APPLYAC,
    VAL_WEAPON_DAMDICE,
    VAL_WEAPON_DAMSIZE,
    WEAR_HEAD,
    act_to,
    admin_flag,
    aff_flag,
    apply_types,
    extra_flag,
    find_flag,
    mob_flag,
    player_flag,
    room_flag,
    size_names,
)
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_absorbs,
    char_get_admlevel,
    char_get_bonuses,
    char_get_con_cooldown,
    char_get_equipment,
    char_get_exp,
    char_get_eye,
    char_get_hairl,
    char_get_height,
    char_get_in_room,
    char_get_inventory,
    char_get_master,
    char_get_position,
    char_get_practice_points,
    char_get_upgrade,
    char_get_weight,
    char_get_wimp_level,
    char_set_absorbs,
    char_set_con_cooldown,
    char_set_eye,
    char_set_hairl,
    char_set_height,
    char_set_practice_points,
    char_set_upgrade,
    char_set_wait,
    char_set_weight,
    char_set_wimp_level,
    getBaseKI,
    getBasePL,
    getBaseST,
    obj_get_bitvector,
    obj_get_carried_by,
    obj_get_cost,
    obj_get_level,
    obj_get_short_description,
    obj_get_size,
    obj_get_type_flag,
    obj_get_value,
    obj_get_weight,
    obj_set_level,
    obj_set_size,
    obj_set_value,
    obj_set_weight,
)
from dbat.entities.character_utils import (
    can_kill,
    char_adm_flagged,
    char_aff_flagged,
    char_aff_set,
    char_get_level,
    char_get_mob_spec,
    char_get_name,
    char_get_pc_height,
    char_get_pc_weight,
    char_get_skill,
    char_get_speedi,
    char_is_android,
    char_is_majin,
    char_is_npc,
    char_mob_flagged,
    char_plr_flagged,
    char_plr_set,
    decCurHealth,
    decCurHealthPercent,
    decCurKI,
    decCurST,
    decCurSTPercent,
    gainBaseKI,
    gainBasePL,
    gainBaseST,
    getCurCarriedWeight,
    getCurKI,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxCarryWeight,
    getMaxKI,
    getMaxST,
    improve_skill,
    incCurHealth,
    incCurKI,
    incCurST,
    is_soft_cap,
    know_skill,
    null_affect,
    restoreST,
    reveal_hiding,
    send_to_char,
    send_to_imm,
)
from dbat.entities.extract import extract_obj
from dbat.entities.iterate import char_inventory
from dbat.entities.object_utils import obj_extra_flagged, obj_extra_set
from dbat.entities.objects import add_unique_id, obj_get_vnum, read_object
from dbat.entities.relocate import obj_from_char, obj_to_char, obj_to_room
from dbat.entities.room_utils import room_flagged
from dbat.flag_set import flag_names
from dbat.name_table import type_name
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.structs import GameWorld, char_data, flag_set, obj_data, obj_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.fight import die
from dbat.systems.guild import handle_ingest_learn
from dbat.systems.local_limits import gain_exp
from dbat.systems.races import get_size
from dbat.systems.search import generic_find, get_char_vis, get_obj_in_list_vis, search_target
from dbat.systems.spec_procs import shop_keeper
from dbat.systems.spell_parser import mag_objectmagic
from dbat.systems.spells import roll_skill
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.cint import cdiv, int32, nn
from dbat.util.ctype import is_digit
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import axion_dice, large_rand, rand_number
from dbat.util.stringutils import AN, add_commas, parse_int, str_eq_nocase
from dbat.vnum import opt_ge, opt_le, raw_or_none

__all__ = [
    "do_appraise",
    "do_break",
    "do_compare",
    "do_disguise",
    "do_fix",
    "do_forgery",
    "do_form",
    "do_ingest",
    "do_plant",
    "do_recharge",
    "do_srepair",
    "do_upgrade",
    "do_use",
    "do_value",
]


def _boost_obj(g: GameWorld, obj: obj_data, ch: char_data) -> None:
    """Worn equipment made by someone level 30 or more gets their level, rounded down to ten (at most 100), and
    stats to match."""
    level = char_get_level(ch)
    if level < 30:
        return

    boost = cdiv(min(level, 100), 10) * 10
    obj_set_level(obj, boost)
    obj.affected[0].location = 17
    obj.affected[0].modifier += boost * level
    obj.affected[1].location = 1 if obj_get_vnum(g, obj) == obj_vnum(91) else 3  # pants
    obj.affected[1].modifier = cdiv(boost, 20)


# What concentration takes off the ki a creation costs: the first row the skill reaches.
_DISCOUNTS = ((100, 0.5), (90, 0.6), (80, 0.65), (70, 0.7), (60, 0.75), (50, 0.8), (40, 0.85), (30, 0.9), (20, 0.95))


def _concentration_discount(ch: char_data) -> float:
    skill = char_get_skill(ch, SKILL_CONCENTRATION)
    return next((discount for least, discount in _DISCOUNTS if skill >= least), 1.0)


@dataclass(slots=True)
class _form_request:
    what: str  # the creation's name
    arg2: str
    arg3: str  # the rest of the line
    skill: int
    discount: float


def _has_ki_for(g: GameWorld, ch: char_data, req: _form_request, cost: int) -> bool:
    if getCurKI(g, ch) >= cost:
        return True
    send_to_char(g, ch, "You do not have enough ki to create {}\r\n", req.what)
    return False


def _conjure(g: GameWorld, vnum: obj_vnum) -> obj_data:
    obj = nn(read_object(g, vnum))
    add_unique_id(g, obj)
    return obj


def _created(g: GameWorld, ch: char_data, obj: obj_data, cost: int, cooldown: bool = True) -> None:
    """The end of every creation: obj (the last made) is shown off and paid for."""
    reveal_hiding(g, ch, 0)
    if cooldown:
        char_set_con_cooldown(ch, 10)
    act(g, "You hold out your hand and create $p out of your ki!", True, ch, obj, None, act_target(act_to.actor))
    act(g, "$n holds out $s hand and creates $p out of thin air!", True, ch, obj, None, act_target(act_to.room))
    decCurKI(g, ch, cost, 0)


# A better grade of a creation, by name, for those with the skill: 0 is the lowest, i the i-th row's.
_GRADES = (("mid", 50), ("high", 75), ("highest", 100))
_WEAPON_GRADES = (("mid", 30), ("high", 50), ("higher", 75), ("highest", 100))


def _pick_grade(
    g: GameWorld, ch: char_data, word: str, skill: int, grades: tuple[tuple[str, int], ...], syntax: str
) -> int:
    if not word:
        send_to_char(
            g,
            ch,
            "Making lowest quality version of object. To make a higher quality use, Syntax: create (type) ({})\r\n",
            syntax,
        )
        send_to_char(g, ch, "If you are capable you will make it. If not you will make a low quality version.\r\n")
        return 0
    return next((i + 1 for i, (name, least) in enumerate(grades) if str_eq_nocase(word, name) and skill >= least), 0)


@dataclass(frozen=True, slots=True, kw_only=True)
class _creation:
    """Most creations differ only in these."""

    cost: Callable[[int, int], int]  # of max ki and skill
    vnums: tuple[int, ...]  # by grade, if graded
    graded: bool = False
    boosted: bool = False  # worn equipment, made better by a high level
    on_floor: bool = False  # or in hand
    no_rent: bool = False
    sized: bool = False
    cooldown: bool = True


def _make(c: _creation) -> Callable[[GameWorld, char_data, _form_request], None]:
    def make(g: GameWorld, ch: char_data, req: _form_request) -> None:
        cost = c.cost(getMaxKI(g, ch), req.skill)
        cost = int(cost * req.discount)

        if not _has_ki_for(g, ch, req, cost):
            return

        grade = _pick_grade(g, ch, req.arg2, req.skill, _GRADES, "mid | high | highest") if c.graded else 0

        obj = _conjure(g, obj_vnum(c.vnums[grade]))
        if c.boosted:
            _boost_obj(g, obj, ch)
        if c.on_floor:
            obj_to_room(g, obj, char_get_in_room(ch))
        else:
            obj_to_char(g, obj, ch)
        if c.no_rent:
            obj_extra_set(obj, extra_flag.norent, True)
            obj_extra_set(obj, extra_flag.nosell, True)
        if c.sized:
            obj_set_size(obj, get_size(ch))
        _created(g, ch, obj, cost, c.cooldown)

    return make


def _cheap(max_ki: int, skill: int) -> int:
    return cdiv(max_ki, skill * 2)


def _fifth(max_ki: int, skill: int) -> int:
    return cdiv(max_ki, 5)


def _nearly_all(max_ki: int, skill: int) -> int:
    return max_ki - 1


_FOOD = _creation(
    cost=lambda max_ki, skill: cdiv(max_ki, max(cdiv(skill, 2), 1)), vnums=(70, 1510, 1511, 1512), graded=True
)
_WATER = _creation(cost=_cheap, vnums=(71, 1513, 1514, 1515), graded=True)
_LIGHT = _creation(cost=_cheap, vnums=(72,), sized=True)
_BAG = _creation(cost=_cheap, vnums=(319,))
_MATTRESS = _creation(cost=lambda max_ki, skill: cdiv(max_ki, skill), vnums=(16,), cooldown=False)
_PANTS = _creation(cost=_fifth, vnums=(91,), boosted=True, sized=True)
_GI = _creation(cost=_fifth, vnums=(92,), boosted=True, sized=True)
_WRIST = _creation(cost=_fifth, vnums=(1528,), boosted=True, sized=True)
_BOOTS = _creation(cost=_fifth, vnums=(1532,), boosted=True, sized=True)
_SHURIKEN = _creation(cost=lambda max_ki, skill: cdiv(max_ki, 4), vnums=(19053,), no_rent=True, sized=True)
_KACHIN = _creation(cost=_nearly_all, vnums=(87,), on_floor=True, sized=True)

# By grade
_WEAPONS = (
    ("sword", (90, 1516, 1517, 1518, 1519)),
    ("dagger", (1536, 1537, 1538, 1539, 1540)),
    ("club", (1541, 1542, 1543, 1544, 1545)),
    ("spear", (1546, 1547, 1548, 1549, 1550)),
    ("gun", (1551, 1552, 1553, 1554, 1555)),
)


def _weapon(g: GameWorld, ch: char_data, req: _form_request) -> None:
    cost = cdiv(getMaxKI(g, ch), 5)
    cost = int(cost * req.discount)

    if not _has_ki_for(g, ch, req, cost):
        return
    if not req.arg2:
        send_to_char(g, ch, "What type of weapon?\r\nSyntax: create weapon (sword | club | spear | dagger | gun)\r\n")
        return

    grade = _pick_grade(g, ch, req.arg3, req.skill, _WEAPON_GRADES, "mid | high | higher | highest")
    kind = next((vnums for name, vnums in _WEAPONS if str_eq_nocase(req.arg2, name)), None)
    if kind is None:
        send_to_char(g, ch, "What type of weapon?\r\nSyntax: create weapon (sword | club | spear | dagger | gun)\r\n")
        return

    obj = _conjure(g, obj_vnum(kind[grade]))
    obj_to_char(g, obj, ch)
    obj_set_size(obj, get_size(ch))
    _created(g, ch, obj, cost)


def _clothesbeam(g: GameWorld, ch: char_data, req: _form_request) -> None:
    """A full set of clothes, put on a follower"""
    cost = cdiv(getMaxKI(g, ch), 2)
    cost = int(cost * req.discount)

    if not _has_ki_for(g, ch, req, cost):
        return
    if not req.arg2:
        send_to_char(g, ch, "Who do you want to hit with clothesbeam?\r\nSyntax: create clothesbeam (target)\r\n")
        return

    vict = get_char_vis(g, ch, search_target(req.arg2), find_flag.char_room)
    if vict is None:
        send_to_char(g, ch, "Clothesbeam who?\r\nSyntax: create clothesbeam (target)\r\n")
        return
    if char_get_master(g, vict) is not ch:
        send_to_char(g, ch, "They must be following you first.\r\n")
        return

    obj: obj_data | None = None
    for vnum in (92, 91, 1528, 1528, 1532):  # gi, pants, two wristbands, boots
        obj = _conjure(g, obj_vnum(vnum))
        _boost_obj(g, obj, ch)
        obj_to_char(g, obj, vict)
        obj_set_size(obj, get_size(vict))
    do_wear(g, vict, "all", 0, 0)
    _created(g, ch, nn(obj), cost)


def _elixir(g: GameWorld, ch: char_data, req: _form_request) -> None:
    cost = getMaxKI(g, ch) - 1
    cost = int(cost * req.discount)

    if not _has_ki_for(g, ch, req, cost):
        return
    if getCurPL(g, ch) < getEffMaxPL(g, ch):
        send_to_char(g, ch, "You need to be at full powerlevel to create {}\r\n", req.what)
        return
    if char_get_practice_points(g, ch) < 10:
        send_to_char(g, ch, "You do not have enough PS to create {}, you need at least 10.\r\n", req.what)
        return

    obj = _conjure(g, obj_vnum(86))
    obj_to_room(g, obj, char_get_in_room(ch))
    obj_set_size(obj, get_size(ch))
    _created(g, ch, obj, cost)
    decCurHealthPercent(g, ch, 1, 1)
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) - 10)


def _senzu(g: GameWorld, ch: char_data, req: _form_request) -> None:
    """Costs everything, and no less with concentration"""
    cost = getMaxKI(g, ch)
    cost2 = getEffMaxPL(g, ch) - 1

    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to create {}, you need full ki.\r\n", req.what)
        return
    if getCurPL(g, ch) <= cost2:
        send_to_char(g, ch, "You do not have enough powerlevel to create {}, you need to be at full.\r\n", req.what)
        return
    if getCurST(g, ch) < getMaxST(g, ch):
        send_to_char(g, ch, "You do not have enough stamina to create {}, you need to be at full.\r\n", req.what)
        return
    if char_get_practice_points(g, ch) < 50:
        send_to_char(g, ch, "You do not have enough PS to create {}, you need at least 50.\r\n", req.what)
        return

    obj = _conjure(g, obj_vnum(1))
    obj_to_char(g, obj, ch)
    _created(g, ch, obj, cost)
    decCurHealth(g, ch, cost2, 0)
    decCurSTPercent(g, ch, 1, 1)
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) - 50)


@dataclass(frozen=True, slots=True)
class _form_kind:
    name: str
    skill: int  # the creation skill it takes
    menu: str
    make: Callable[[GameWorld, char_data, _form_request], None]


# In the menu's order. Names match exactly.
_FORMS = (
    _form_kind("food", 0, "create food\r\n", _make(_FOOD)),
    _form_kind("water", 0, "create water\r\n", _make(_WATER)),
    _form_kind("light", 20, "create light\r\n", _make(_LIGHT)),
    _form_kind("bag", 30, "create bag\r\n", _make(_BAG)),
    _form_kind("mattress", 40, "create mattress\r\n", _make(_MATTRESS)),
    _form_kind("weapon", 50, "create weapon (sword | club | dagger | spear | gun )\r\n", _weapon),
    _form_kind("pants", 50, "create pants\r\n", _make(_PANTS)),
    _form_kind("gi", 50, "create gi\r\n", _make(_GI)),
    _form_kind("wristband", 50, "create wristband\r\n", _make(_WRIST)),
    _form_kind("boots", 50, "create boots\r\n", _make(_BOOTS)),
    _form_kind("clothesbeam", 60, "create clothesbeam (target)\r\n", _clothesbeam),
    _form_kind("shuriken", 70, "create shuriken\r\n", _make(_SHURIKEN)),
    _form_kind("senzu", 80, "create senzu\r\n", _senzu),
    _form_kind("kachin", 90, "create kachin\r\n", _make(_KACHIN)),
    _form_kind("elixir", 100, "create elixir\r\n", _elixir),
)


@ported("do_form")
def do_form(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_word(argument)
    arg2, rest = take_word(rest)
    arg3 = skip_spaces(rest)  # the rest of the line, as half_chop left it

    if not know_skill(g, ch, SKILL_CREATE):
        return

    skill = char_get_skill(ch, SKILL_CREATE)

    if not arg:
        menu = "".join(f.menu for f in _FORMS if skill >= f.skill)
        send_to_char(
            g, ch, "What do you want to create?\r\n@GCreation @WMenu@n\r\n@D---------------@n\r\n@w{}\r\n", menu
        )
        return
    reveal_hiding(g, ch, 0)

    kind = next((f for f in _FORMS if f.name == arg), None)
    if kind is None:
        send_to_char(g, ch, "Create what?\r\n")
        return
    if skill < kind.skill:
        send_to_char(g, ch, "What do you want to create?\r\n")
        return

    kind.make(g, ch, _form_request(kind.name, arg2, arg3, skill, _concentration_discount(ch)))


@ported("do_recharge")
def do_recharge(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch) or not char_is_android(ch):
        send_to_char(g, ch, "Only androids can use recharge\r\n")
        return
    if char_get_con_cooldown(ch) > 0:
        send_to_char(g, ch, "You must wait a short period before your nanites can convert your ki.\r\n")
        return
    if not char_plr_flagged(ch, player_flag.repair):
        send_to_char(g, ch, "You are not a repair model android.\r\n")
        return
    cost = cdiv(getMaxST(g, ch), 20)
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to recharge your stamina.\r\n")
        return
    if getCurST(g, ch) >= getMaxST(g, ch):
        send_to_char(g, ch, "Your energy reserves are already full.\r\n")
        return
    reveal_hiding(g, ch, 0)
    char_set_con_cooldown(ch, 10)
    act(
        g,
        "You focus your ki into your energy reserves, recharging them some.",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(g, "$n stops and glows green briefly.", True, ch, None, None, act_target(act_to.room))
    decCurKI(g, ch, cost, 0)
    if getCurST(g, ch) + cost * 2 < getMaxST(g, ch):
        incCurST(g, ch, cost * 2, True)
    else:
        restoreST(ch, False)
        send_to_char(g, ch, "You are fully recharged now.\r\n")
    char_set_wait(ch, PULSE_2SEC)


@ported("do_srepair")
def do_srepair(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_is_android(ch):
        send_to_char(g, ch, "Only androids can use repair, maybe you want 'fix' instead?\r\n")
        return
    if char_get_con_cooldown(ch) > 0:
        send_to_char(g, ch, "You must wait a short period before your nanites can repair you.\r\n")
        return
    if not char_is_npc(ch) and not char_plr_flagged(ch, player_flag.repair):
        send_to_char(g, ch, "You are not a repair model android.\r\n")
        return
    cost = cdiv(getEffMaxPL(g, ch), 40)
    if getCurST(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough stamina to repair yourself.\r\n")
        return
    if getCurPL(g, ch) >= getEffMaxPL(g, ch):
        send_to_char(g, ch, "You are already at full functionality and do not require repairs.\r\n")
        return
    reveal_hiding(g, ch, 0)
    char_set_con_cooldown(ch, 10)
    act(
        g,
        "You repair some of your outer casings and internal systems, with the small nano-robots contained in your body.",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "$n stops a moment as small glowing particles move across $s body.",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )

    # and a fifth of the wear off everything worn
    repaired = False
    for i in range(NUM_WEARS):
        if char_is_npc(ch):
            break
        obj = char_get_equipment(ch, i)
        if obj is None or obj_get_value(obj, VAL_ALL_HEALTH) >= 100:
            continue
        obj_set_value(obj, VAL_ALL_HEALTH, min(obj_get_value(obj, VAL_ALL_HEALTH) + 20, 100))
        obj_extra_set(obj, extra_flag.broken, False)
        repaired = True
    if repaired:
        send_to_char(g, ch, "@GYour nano-robots also repair all of your equipment a little bit.@n\r\n")

    decCurST(g, ch, cost, 0)
    heal = cost * 2
    if char_get_bonuses(ch, BONUS_HEALER) > 0:
        heal = int(heal + heal * 0.25)
    if incCurHealth(g, ch, heal, True) == getEffMaxPL(g, ch):
        send_to_char(g, ch, "You are fully repaired now.\r\n")
    if not char_is_npc(ch) and rand_number(g, 1, 3) == 2 and getCurKI(g, ch) < getMaxKI(g, ch):
        send_to_char(
            g, ch, "@GThe repairs have managed to relink power reserves and boost your current energy level.@n\r\n"
        )
        incCurKI(g, ch, cost, True)
    char_set_wait(ch, PULSE_2SEC)


@dataclass(frozen=True, slots=True)
class _upgradable:
    """What upgrade and augment can raise"""

    name: str
    cost: int  # in upgrade points, per upgrade
    bonus: tuple[int, int, int, int, int, int, int]  # per upgrade, times the level, by _UPGRADE_TIERS
    gain: Callable[[char_data, int, bool], int]


# The levels each bonus starts at
_UPGRADE_TIERS = (90, 80, 70, 60, 50, 25, 0)
_UPGRADABLE = (
    _upgradable("powerlevel", 75, (5000, 2500, 2000, 1300, 500, 250, 150), gainBasePL),
    _upgradable("ki", 40, (3650, 2450, 1800, 1250, 400, 200, 120), gainBaseKI),
    _upgradable("stamina", 50, (3650, 2450, 1800, 1250, 500, 200, 120), gainBaseST),
)


def _upgradable_named(name: str) -> _upgradable | None:
    return next((u for u in _UPGRADABLE if str_eq_nocase(u.name, name)), None)


def _augment(g: GameWorld, ch: char_data, what: str) -> None:
    """upgrade augment (what): an augmentation kit, for androids of level 80 or more"""
    if char_get_level(ch) < 80:
        send_to_char(g, ch, "You need to be at least level 80 to use these kits.\r\n")
        return
    kit = get_obj_in_list_vis(g, ch, search_target("Augmentation"), char_get_inventory(ch))
    if kit is None:
        send_to_char(g, ch, "You don't have a Circuit Augmentation Kit.\r\n")
        return
    gain = 0
    if char_get_level(ch) <= 100:
        gain = int(getEffMaxPL(g, ch) * 0.005)
    if char_get_level(ch) == 100:
        gain = min(gain, 10000000)
    u = _upgradable_named(what)
    if u is None:
        send_to_char(g, ch, "What do you want to augment? Powerlevel, ki, or stamina?\r\n")
        return
    obj_from_char(g, kit)
    extract_obj(g, kit)
    act(
        g,
        str_format("@WYou install the circuits and upgrade your maximum {}.@n", u.name),
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(g, "@C$n@W installs some circuits and upgrades $s systems.@n", True, ch, None, None, act_target(act_to.room))
    u.gain(ch, gain, True)
    send_to_char(g, ch, "@gGain @D[@G+{}@D]\r\n", add_commas(gain))


@ported("do_upgrade")
def do_upgrade(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if char_is_npc(ch) or not char_is_android(ch):
        send_to_char(g, ch, "You are not an android!\r\n")
        return
    if not arg:
        if not char_plr_flagged(ch, player_flag.absorb):
            send_to_char(
                g,
                ch,
                "@c--------@D[@rUpgrade Menu@D]@c--------\r\n@cUpgrade @RPowerlevel@D: @Y75 @WPoints\r\n@cUpgrade @CKi        @D: @Y40 @WPoints\r\n@cUpgrade @GStamina   @D: @Y50 @WPoints\r\n@D            -----------\r\n",
            )
        send_to_char(
            g,
            ch,
            "@cAugment @RPowerlevel\r\n@cAugment @CKi\r\n@cAugment @GStamina\r\n@WCurrent Upgrade Points @D[@y{}@D]@n\r\n",
            add_commas(char_get_upgrade(ch)),
        )
        return
    if str_eq_nocase("augment", arg):
        _augment(g, ch, arg2)
        return
    if char_plr_flagged(ch, player_flag.absorb):
        send_to_char(g, ch, "You are an absorb model and can only upgrade with augmentation kits.\r\n")
        return
    if is_soft_cap(ch, 0, 1.0):
        send_to_char(g, ch, "@mYou are unable to spend anymore UGP right now (Softcap)@n\r\n")
        return
    u = _upgradable_named(arg)
    if u is None:
        send_to_char(g, ch, "That is not a valid upgrade option.\r\n")
        return
    if not arg2:
        send_to_char(g, ch, "How many times do you want to increase {}?", arg)
        return
    count = parse_int(arg2)
    if count <= 0 or count > 1000:
        send_to_char(g, ch, "It needs to be between 1-1000\r\n")
        return
    tier = next(i for i, least in enumerate(_UPGRADE_TIERS) if char_get_level(ch) >= least)
    bonus = int32(count * char_get_level(ch) * u.bonus[tier])
    cost = count * u.cost
    if cost > char_get_upgrade(ch):
        send_to_char(
            g,
            ch,
            "You need {} upgrade points, and only have {}.\r\n",
            add_commas(cost),
            add_commas(char_get_upgrade(ch)),
        )
        return
    if is_soft_cap(ch, bonus, 1.0):
        send_to_char(g, ch, "@mYou can't spend that much UGP on it as it will go over your softcap.@n\r\n")
        return
    char_set_upgrade(ch, char_get_upgrade(ch) - cost)
    send_to_char(g, ch, "You upgrade your system and gain {} {}!", add_commas(bonus), arg)
    u.gain(ch, bonus, True)


def _cannot_ingest(g: GameWorld, ch: char_data, vict: char_data) -> str:
    """Why a majin of ch's level and appetite can't ingest vict, if they can't"""
    level, absorbs = char_get_level(ch), char_get_absorbs(ch)
    if absorbs > 3:
        return "You already have already ingested 4 people.\r\n"
    if level < 25:
        return "You can't ingest yet.\r\n"
    if (
        (100 > level >= 75 and absorbs == 3)
        or (75 > level >= 50 and absorbs == 2)
        or (50 > level >= 25 and absorbs == 1)
    ):
        return "You already have ingested as much as you can. You'll have to get more experienced.\r\n"
    if getEffMaxPL(g, vict) >= getBasePL(ch) * 3:
        return "You are too weak to ingest them into your body!\r\n"
    if char_aff_flagged(vict, aff_flag.sanctuary):
        return "You can't ingest them, they have a barrier!\r\n"
    return ""


def _takes_after(g: GameWorld, ch: char_data, vict: char_data) -> None:
    """What ingesting vict changes about ch's looks: one thing, each in turn a one in three chance"""
    if rand_number(g, 1, 3) == 3:
        send_to_char(g, ch, "You get {}'s eye color.\r\n", char_get_name(vict))
        char_set_eye(ch, char_get_eye(vict))
    elif rand_number(g, 1, 3) == 3:
        send_to_char(g, ch, "{} changes your height.\r\n", char_get_name(vict))
        mine, theirs = char_get_pc_height(g, ch), char_get_pc_height(g, vict)
        if mine > theirs:
            char_set_height(ch, char_get_height(ch) - cdiv(mine - theirs, 2))
        elif mine < theirs:
            char_set_height(ch, char_get_height(ch) + cdiv(theirs - mine, 2))
        else:
            char_set_height(ch, theirs)
    elif rand_number(g, 1, 3) == 3:
        send_to_char(g, ch, "{} changes your weight.\r\n", char_get_name(vict))
        mine, theirs = char_get_pc_weight(g, ch), char_get_pc_weight(g, vict)
        if mine > theirs:
            char_set_weight(ch, char_get_weight(ch) - cdiv(mine - theirs, 2))
        elif mine < theirs:
            char_set_weight(ch, char_get_weight(ch) + cdiv(theirs - mine, 2))
        else:
            char_set_weight(ch, theirs)
    else:
        send_to_char(g, ch, "Your forelock length changes because of {}.\r\n", char_get_name(vict))
        char_set_hairl(ch, char_get_hairl(vict))


@ported("do_ingest")
def do_ingest(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_is_majin(ch):
        send_to_char(g, ch, "You are not a majin, you can not ingest.\r\n")
        return
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Who do you want to ingest?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "Ingest who?\r\n")
    if reject(vict, g, ch):
        return
    if not can_kill(g, ch, vict, None, 0):
        return
    absorbby = char_get_absorbby(g, vict)
    if absorbby is not None:
        send_to_char(g, ch, "{} is already absorbing from them!", char_get_name(absorbby))
        return
    why = _cannot_ingest(g, ch, vict)
    if why:
        send_to_char(g, ch, why)
        return
    reveal_hiding(g, ch, 0)
    if char_aff_flagged(vict, aff_flag.zanzoken) and getCurST(g, vict) >= 1 and char_get_position(vict) != POS_SLEEPING:
        act_triple(
            g,
            act_msgs(
                "@C$N@c disappears, avoiding your attempted ingestion!@n",
                "@cYou disappear, avoiding @C$n's@c attempted @ringestion@c before reappearing!@n",
                "@C$N@c disappears, avoiding @C$n's@c attempted @ringestion@c before reappearing!@n",
            ),
            ch,
            None,
            vict,
        )
        char_aff_set(vict, aff_flag.zanzoken, False)
        char_set_wait(ch, PULSE_3SEC)
        return
    # quirk: ch's speed is matched against ch's own
    if char_get_speedi(g, ch) + rand_number(g, 1, 5) < char_get_speedi(g, ch) + rand_number(g, 1, 5):
        act_triple(
            g,
            act_msgs(
                "@WYou fling a piece of goo at @c$N@W, and try to ingest $M! $E manages to avoid your blob of goo though!@n",
                "@C$n@W flings a piece of goo at you, you manage to avoid it though!@n",
                "@C$n@w flings a piece of goo at @c$N@W, but the goo misses $M@W!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        char_set_wait(ch, PULSE_3SEC)
        return
    act_triple(
        g,
        act_msgs(
            "@WYou flings a piece of goo at @c$N@W! The goo engulfs $M and then returns to your body!@n",
            "@C$n@W flings a piece of goo at you! The goo engulfs your body and then returns to @C$n@W!@n",
            "@C$n@w flings a piece of goo at @c$N@W! The goo engulfs $M and then return to @C$n@W!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    char_set_absorbs(ch, char_get_absorbs(ch) + 1)
    pl, stam, ki = cdiv(getBasePL(vict), 6), cdiv(getBaseST(vict), 6), cdiv(getBaseKI(vict), 6)
    gainBasePL(ch, pl, True)
    gainBaseST(ch, stam, True)
    gainBaseKI(ch, ki, True)
    if not char_is_npc(vict) and not char_is_npc(ch):
        send_to_imm(
            g,
            str_format(
                "[PK] {} killed {} at room [{:d}]\r\n",
                char_get_name(ch),
                char_get_name(vict),
                raw_or_none(char_get_in_room(vict)),
            ),
        )
        char_plr_set(vict, player_flag.absorbed, True)
    send_to_char(
        g,
        ch,
        "@D[@mINGEST@D] @rPL@W: @D(@y{}@D) @cKi@W: @D(@y{}@D) @gSt@W: @D(@y{}@D)@n\r\n",
        add_commas(pl),
        add_commas(ki),
        add_commas(stam),
    )
    _takes_after(g, ch, vict)
    handle_ingest_learn(g, ch, vict)
    die(g, vict, None)


@ported("do_plant")
def do_plant(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if room_flagged(g, char_get_in_room(ch), room_flag.peaceful):
        send_to_char(g, ch, "This room just has such a peaceful, easy feeling...\r\n")
        return
    obj_name, rest = take_arg(argument)
    vict_name, rest = take_arg(rest)

    vict = find_char(g, ch, search_target(vict_name), find_flag.char_room, "Plant what on who?\r\n")
    if reject(vict, g, ch):
        return
    if vict is ch:
        send_to_char(g, ch, "Come on now, that's rather stupid!\r\n")
        return
    if char_mob_flagged(vict, mob_flag.nokill) and char_get_admlevel(ch) == ADMLVL_NONE:
        send_to_char(g, ch, "That isn't such a good idea...\r\n")
        return

    roll = roll_skill(g, ch, SKILL_SLEIGHT_OF_HAND) + rand_number(g, 1, 3)
    fail = rand_number(g, 1, 105)
    detect = 0 if char_get_position(vict) < POS_SLEEPING else roll_skill(g, vict, SKILL_SPOT) + rand_number(g, 1, 3)
    # NO NO With Imp's and Shopkeepers, and if player planting is not allowed
    if (char_adm_flagged(vict, admin_flag.nosteal) or char_get_mob_spec(g, vict) is shop_keeper) and char_get_admlevel(
        ch
    ) < 5:
        roll = -10

    obj = find_carried(g, ch, search_target(obj_name), "You don't have that to plant on them.\r\n")
    if reject(obj, g, ch):
        return
    tries_on_you, tries_on_them = "@C$n@w tries to plant $p@w on you!@n", "@C$n@w tries to plant $p@w on @c$N@w!@n"
    if roll <= detect and roll <= fail:
        reveal_hiding(g, ch, 0)
        act(g, tries_on_you, True, ch, obj, vict, act_target(act_to.vict))
        act(g, tries_on_them, True, ch, obj, vict, act_target(act_to.notvict))
        act(
            g,
            "@wYou try and fail to plant $p@w on @c$N@w, and $E notices!@n",
            True,
            ch,
            obj,
            vict,
            act_target(act_to.actor),
        )
    elif roll <= fail:
        act(
            g,
            "@wYou try and fail to plant $p@w on @c$N@w! However no one seemed to notice.@n",
            True,
            ch,
            obj,
            vict,
            act_target(act_to.actor),
        )
    elif obj_get_weight(obj) + getCurCarriedWeight(vict) > getMaxCarryWeight(g, vict):
        reveal_hiding(g, ch, 0)
        act(g, tries_on_you, True, ch, obj, vict, act_target(act_to.vict))
        act(g, tries_on_them, True, ch, obj, vict, act_target(act_to.notvict))
        act(
            g,
            "@wYou try and fail to plant $p@w on @c$N@w because $E can't carry the weight. It seems $E noticed the attempt!@n",
            True,
            ch,
            obj,
            vict,
            act_target(act_to.actor),
        )
    else:
        if roll <= detect:
            act(
                g,
                "@cYou feel like the weight of your inventory has changed.@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            act(g, "@c$N@w looks around after feeling $S pockets.@n", True, ch, obj, vict, act_target(act_to.notvict))
            act(
                g,
                "@wYou plant $p@w on @c$N@w! @c$N @wseems to notice the change in weight in their inventory.@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
        else:
            act(
                g,
                "@wYou plant $p@w on @c$N@w! No one noticed, whew....@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
        obj_from_char(g, obj)
        obj_to_char(g, obj, vict)
    char_set_wait(ch, PULSE_2SEC)


def _between(v: obj_vnum | None, low: int, high: int) -> bool:
    return opt_ge(v, obj_vnum(low)) and opt_le(v, obj_vnum(high))


def _unforgeable(g: GameWorld, obj: obj_data) -> str:
    """Why obj can't be forged, if it can't"""
    vnum = obj_get_vnum(g, obj)
    if vnum is None:  # a corpse, money or the like: there's no prototype to make the copy from
        return "You can not make a forgery of that!\r\n"
    if opt_ge(vnum, obj_vnum(60000)) or vnum == obj_vnum(0):
        return "You can not make a forgery of that! It's far too squishy...."
    if _between(vnum, 18800, 18999) or _between(vnum, 19080, 19199) or _between(vnum, 4, 6):
        return "You can not make a forgery of that!\r\n"
    if obj_extra_flagged(obj, extra_flag.protected_):
        return "You don't know where to begin with this work of ART.\r\n"
    return ""


def _usable_kit(g: GameWorld, ch: char_data, vnum: obj_vnum) -> obj_data | None:
    """The first of ch's kits of this number that's neither broken nor fake"""
    return next(
        (
            obj
            for obj in char_inventory(g, ch)
            if obj_get_vnum(g, obj) == vnum
            and not obj_extra_flagged(obj, extra_flag.broken)
            and not obj_extra_flagged(obj, extra_flag.forged)
        ),
        None,
    )


@ported("do_forgery")
def do_forgery(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch) or not know_skill(g, ch, SKILL_FORGERY):
        return
    if not arg:
        send_to_char(g, ch, "Okay, make a forgery of what?\r\n")
        return
    original = find_carried(g, ch, search_target(arg), "You want to make a fake copy of what?\r\n")
    if reject(original, g, ch):
        return
    kit = _usable_kit(g, ch, obj_vnum(19))
    if kit is None:
        send_to_char(g, ch, "You need a forgery kit.\r\n")
        return
    if obj_get_vnum(g, original) == obj_vnum(19):
        send_to_char(g, ch, "You can't duplicate a forgery kit.\r\n")
        return
    if obj_extra_flagged(original, extra_flag.forged) or obj_extra_flagged(original, extra_flag.broken):
        send_to_char(
            g,
            ch,
            "{} is {}\r\n",
            obj_get_short_description(original),
            "forgery, there is no reason to make a fake of a fake!"
            if obj_extra_flagged(original, extra_flag.forged)
            else "broken, there is no reason to make a fake of this mess!",
        )
        char_set_wait(ch, PULSE_2SEC)
        return
    why = _unforgeable(g, original)
    if why:
        send_to_char(g, ch, why)
        return

    reveal_hiding(g, ch, 0)
    act(
        g,
        "@c$n@w looks at $p, begins to work on forging a fake copy of it.@n",
        True,
        ch,
        original,
        None,
        act_target(act_to.room),
    )
    improve_skill(g, ch, SKILL_FORGERY, 1)
    if char_get_skill(ch, SKILL_FORGERY) < axion_dice(g, 0):
        if rand_number(g, 1, 10) >= 9:  # Uh oh
            send_to_char(
                g,
                ch,
                "In the middle of creating a forgery of {} you screw up. The fabrication unit built into the forgery kit melts and bonds with the original. You clumsy mistake with the Estex Titanium drill has broken both.\r\n",
                obj_get_short_description(original),
            )
            extract_obj(g, kit)
            extract_obj(g, original)
            return
        send_to_char(
            g,
            ch,
            "You start to make a forgery of {} but screw up and waste your forgery kit..\r\n",
            obj_get_short_description(original),
        )
        act(
            g,
            "@c$n@w tried to duplicate $p but screws up somehow.@n",
            True,
            ch,
            original,
            None,
            act_target(act_to.room),
        )
        obj_from_char(g, kit)
        extract_obj(g, kit)
        char_set_wait(ch, PULSE_2SEC)
        return

    fake = nn(read_object(g, nn(obj_get_vnum(g, original))))  # _unforgeable() refused one with no prototype
    add_unique_id(g, fake)
    obj_extra_set(fake, extra_flag.forged, True)
    # lighter than the real thing; weighed before it's carried, so the carrier counts what it really weighs
    obj_set_weight(fake, rand_number(g, cdiv(obj_get_weight(fake), 2), obj_get_weight(fake)))
    obj_to_char(g, fake, ch)
    obj_from_char(g, kit)
    extract_obj(g, kit)
    send_to_char(g, ch, "You make an excellent forgery of {}@n!\r\n", obj_get_short_description(original))
    act(g, "@c$n@w makes a perfect forgery of $p.@n", True, ch, original, None, act_target(act_to.room))
    char_set_wait(ch, PULSE_2SEC)


_WEAPON_LEVELS = (
    (extra_flag.weaplvl1, "Weapon Level: 1\nDamage Bonus: 5%\r\n"),
    (extra_flag.weaplvl2, "Weapon Level: 2\nDamage Bonus: 10%\r\n"),
    (extra_flag.weaplvl3, "Weapon Level: 3\nDamage Bonus: 20%\r\n"),
    (extra_flag.weaplvl4, "Weapon Level: 4\nDamage Bonus: 30%\r\n"),
    (extra_flag.weaplvl5, "Weapon Level: 5\nDamage Bonus: 50%\r\n"),
)


def _token_slots(obj: obj_data) -> str:
    """How full obj's token slots are, if it has any; quirk: two filled slots show nothing"""
    filled = obj_extra_flagged(obj, extra_flag.slots_filled)
    if obj_extra_flagged(obj, extra_flag.slot1):
        return "Token Slots  : @m1/1@n\n" if filled else "Token Slots  : @m0/1@n\n"
    if obj_extra_flagged(obj, extra_flag.slot2) and not filled:
        return "Token Slots  : @m1/2@n\n" if obj_extra_flagged(obj, extra_flag.slot_one) else "Token Slots  : @m0/2@n\n"
    return ""


def _appraise_bonuses(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    """The bonuses obj gives, as appraise lists them after "Bonuses:" """
    found = False
    for i in range(MAX_OBJ_AFFECT):
        aff = obj.affected[i]
        if not aff.modifier:
            continue
        percent = aff.location in (APPLY_REGEN, APPLY_TRAIN, APPLY_LIFEMAX)
        send_to_char(
            g,
            ch,
            "{} {:+d}{} to {}",
            "," if found else "",
            aff.modifier,
            "%" if percent else "",
            type_name(apply_types, aff.location),
        )
        found = True
        if aff.location == APPLY_FEAT:
            send_to_char(g, ch, " ({})", g.feat_list[aff.specific].name)
        elif aff.location == APPLY_SKILL:
            send_to_char(g, ch, " ({})", g.spell_info[aff.specific].name)
    if not found:
        send_to_char(g, ch, " None")
    send_to_char(g, ch, "\nSpecial: {}\r\n", flag_names(obj_get_bitvector(obj)))


@ported("do_appraise")
def do_appraise(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch) or not know_skill(g, ch, SKILL_APPRAISE):
        return
    if not arg:
        send_to_char(g, ch, "Okay, appraise what?\r\n")
        return
    obj = find_carried(g, ch, search_target(arg), "You want to appraise what?\r\n")
    if reject(obj, g, ch):
        return

    reveal_hiding(g, ch, 0)
    act(g, "@c$n@w looks at $p, turning it over in $s hands.@n", True, ch, obj, None, act_target(act_to.room))
    improve_skill(g, ch, SKILL_APPRAISE, 1)
    # what's said of it instead, either side of its name, and how ch looks
    before, after, look = "", "", ""  # after: none, if it is looked at as usual
    if char_get_skill(ch, SKILL_APPRAISE) < axion_dice(g, -10):
        before = "You fail to perceive the worth of "
        after = ".."
        look = "@c$n@w looks stumped about $p.@n"
    elif obj_extra_flagged(obj, extra_flag.broken):
        after = " is broken!"
        look = "@c$n@w looks at $p and frowns.@n"
    elif obj_extra_flagged(obj, extra_flag.forged):
        after = " is fake and worthless!"
        look = "@c$n@w looks at $p with an angry face.@n"
    if after:
        send_to_char(g, ch, "{}{}{}\r\n", before, obj_get_short_description(obj), after)
        act(g, look, True, ch, obj, None, act_target(act_to.room))
        char_set_wait(ch, PULSE_2SEC)
        return

    weapon = obj_get_type_flag(obj) == ITEM_WEAPON
    displevel = 20 if weapon and obj_extra_flagged(obj, extra_flag.custom) else obj_get_level(obj)
    send_to_char(
        g,
        ch,
        "{} is worth: {}\r\nMin Lvl: {:d}\r\n",
        obj_get_short_description(obj),
        add_commas(obj_get_cost(obj)),
        displevel,
    )
    if weapon:
        line = next((line for flag, line in _WEAPON_LEVELS if obj_extra_flagged(obj, flag)), None)
        if line is not None:
            send_to_char(g, ch, line)
    send_to_char(g, ch, "Size: {}\r\n", size_names[obj_get_size(obj)])
    slots = _token_slots(obj)
    if slots:
        send_to_char(g, ch, slots)
    send_to_char(g, ch, "Bonuses:")
    act(g, "@c$n@w looks at $p and nods, a satisfied look on $s face.@n", True, ch, obj, None, act_target(act_to.room))
    _appraise_bonuses(g, ch, obj)
    char_set_wait(ch, PULSE_2SEC)


@ported("do_disguise")
def do_disguise(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        send_to_char(g, ch, "You forgot your disguise off in mobland.\r\n")
        return
    if char_plr_flagged(ch, player_flag.disguised):
        send_to_char(g, ch, "You stop disguising yourself.\r\n")
        char_plr_set(ch, player_flag.disguised, False)
        act(g, "@C$n @wpulls off $s disguise and reveals $mself!", True, ch, None, None, act_target(act_to.room))
        return
    if not know_skill(g, ch, SKILL_DISGUISE):
        return
    if char_get_equipment(ch, WEAR_HEAD) is None:
        send_to_char(g, ch, "You can't disguise your identity without anything on your head.\r\n")
        return
    if getCurST(g, ch) < cdiv(getCurST(g, ch), 50):  # quirk: never so, as it's measured against itself
        send_to_char(g, ch, "You are too tired to try that right now.\r\n")
        return
    if char_get_skill(ch, SKILL_DISGUISE) > axion_dice(g, -10):
        send_to_char(g, ch, "You managed to disguise yourself with some skilled manipulation of your headwear.\r\n")
        act(
            g,
            "@C$n @wmanages to disguise $mself with some skilled manipulation of $s headwear.",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        char_plr_set(ch, player_flag.disguised, True)
        return
    send_to_char(g, ch, "You finish attempting to disguise yourself, but realize you failed and need to try again.\r\n")
    act(
        g,
        "@C$n @wattempts and fails to disguise $mself properly and must try again.",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    decCurST(g, ch, cdiv(getMaxST(g, ch), 50), 0)


def _use_supply(g: GameWorld, ch: char_data, item: obj_data) -> None:
    """use (medical supplies): each of these does its own thing; anything else isn't to be used"""
    match raw_or_none(obj_get_vnum(g, item)):
        case 381:  # stamina injector
            if getCurST(g, ch) >= getMaxST(g, ch):
                send_to_char(g, ch, "Your stamina is full.\r\n")
                return
            act(
                g,
                "@WYou place the $p@W against your chest and feel a rush of stamina as it automatically administers the dose.@n",
                True,
                ch,
                item,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W places an $p@W against $s chest and a loud click is heard.@n",
                True,
                ch,
                item,
                None,
                act_target(act_to.room),
            )
            if char_get_skill(ch, SKILL_FIRST_AID) > 0:
                send_to_char(
                    g,
                    ch,
                    "@CYour skill in First Aid has helped increase the use of the injector. You gain more stamina as a result.@n\r\n",
                )
                incCurST(g, ch, int(getMaxST(g, ch) * 0.25), True)
            else:
                incCurST(g, ch, int(getMaxST(g, ch) * 0.1), True)
            extract_obj(g, item)
        case 382:  # burn salve
            if not char_aff_flagged(ch, aff_flag.burned):
                send_to_char(g, ch, "You are not burned.\r\n")
                return
            act(g, "@WYou gently apply the salve to your burns.@n", True, ch, item, None, act_target(act_to.actor))
            act(g, "@C$n@W gently applies a burn salve to $s burns.@n", True, ch, item, None, act_target(act_to.room))
            char_aff_set(ch, aff_flag.burned, False)
            extract_obj(g, item)
        case 383:  # antitoxin
            if not char_aff_flagged(ch, aff_flag.poison):
                send_to_char(g, ch, "You are not poisoned.\r\n")
                return
            act(
                g,
                "@WYou place the $p@W against your neck and feel a rush of relief as the antitoxiin enters your bloodstream.@n",
                True,
                ch,
                item,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W places an $p@W against $s neck and a loud click is heard.@n",
                True,
                ch,
                item,
                None,
                act_target(act_to.room),
            )
            null_affect(g, ch, aff_flag.poison)
            extract_obj(g, item)
        case 385:  # restorative vial
            act(
                g,
                "@WYou drink the contents of the vial before disposing of it.@n",
                True,
                ch,
                item,
                None,
                act_target(act_to.actor),
            )
            act(g, "@C$n@W dinks a $p and then disposes of it.@n", True, ch, item, None, act_target(act_to.room))
            if char_aff_flagged(ch, aff_flag.blind):
                act(g, "@WYour eyesight has returned!@n", True, ch, item, None, act_target(act_to.actor))
                act(g, "@C$n@W eyesight seems to have returned.@n", True, ch, item, None, act_target(act_to.room))
                null_affect(g, ch, aff_flag.blind)
            refreshed = True
            if float(getCurPL(g, ch)) <= getEffMaxPL(g, ch) * 0.99:
                incCurHealth(g, ch, large_rand(g, int(getEffMaxPL(g, ch) * 0.08), int(getEffMaxPL(g, ch) * 0.16)), True)
            elif float(getCurKI(g, ch)) <= getEffMaxPL(g, ch) * 0.99:  # quirk: ki measured against powerlevel
                incCurKI(g, ch, large_rand(g, int(getMaxKI(g, ch) * 0.08), int(getMaxKI(g, ch) * 0.16)), True)
            elif float(getCurST(g, ch)) <= getMaxST(g, ch) * 0.99:
                incCurST(g, ch, large_rand(g, int(getMaxST(g, ch) * 0.08), int(getMaxST(g, ch) * 0.16)), True)
            else:
                refreshed = False
            if refreshed:
                send_to_char(g, ch, "@CYou feel refreshed!\r\n")
            extract_obj(g, item)
        case _:
            send_to_char(g, ch, "That is not something you can apparently use.\r\n")


@ported("do_use")
def do_use(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_word(argument)
    buf = skip_spaces(rest)

    if not arg:
        send_to_char(g, ch, "What do you want to {}?\r\n", g.complete_cmd_info[cmd].command)
        return
    if subcmd not in (SCMD_RECITE, SCMD_QUAFF, SCMD_USE):
        mud_log("SYSERR: Unknown subcmd {:d} passed to do_use.", subcmd)
        return
    t = search_target(arg)
    mag_item = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    arg = t.name  # the finder took off any "2."
    if mag_item is None:
        send_to_char(g, ch, "You don't seem to have {} {}.\r\n", AN(arg), arg)
        return

    refusal = ""
    if subcmd == SCMD_QUAFF:
        if obj_get_type_flag(mag_item) != ITEM_POTION:
            refusal = "You can only swallow beans.\r\n"
        elif char_is_android(ch):
            refusal = "You can't swallow beans, you are an android.\r\n"
        elif obj_extra_flagged(mag_item, extra_flag.forged):
            refusal = "You can't swallow that, it is fake!\r\n"
        elif obj_extra_flagged(mag_item, extra_flag.broken):
            refusal = "You can't swallow that, it is broken!\r\n"
    elif subcmd == SCMD_RECITE:
        if obj_get_type_flag(mag_item) != ITEM_SCROLL:
            refusal = "You can only recite scrolls.\r\n"
    elif char_is_android(ch):
        refusal = "You are not biological enough to use these, Tincan.\r\n"
    else:
        _use_supply(g, ch, mag_item)
        return
    if refusal:
        send_to_char(g, ch, refusal)
        return
    mag_objectmagic(g, ch, mag_item, buf)


@ported("do_value")
def do_value(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """wimpy, the only value it sets now"""
    arg, _ = take_arg(argument)

    if subcmd != SCMD_WIMPY:
        mud_log("Unknown subcmd to do_value {:d} called by {}", subcmd, char_get_name(ch))
        return
    if not arg:
        if char_get_wimp_level(g, ch):
            send_to_char(g, ch, "Your current wimp level is {:d} powerlevel.\r\n", char_get_wimp_level(g, ch))
        else:
            send_to_char(g, ch, "At the moment, you're not a wimp.  (sure, sure...)\r\n")
        return
    if not is_digit(arg[0]):
        send_to_char(g, ch, "Specify a value.  (0 to disable)\r\n")
        return
    # 'wimp_level' is a player_special. -gg 2/25/98
    if char_is_npc(ch):
        return
    value_lev = parse_int(arg)
    if value_lev == 0:
        send_to_char(g, ch, "Okay, you'll now tough out fights to the bitter end.\r\n")
        char_set_wimp_level(g, ch, 0)
    elif value_lev < 0:
        send_to_char(g, ch, "Heh, heh, heh.. we are jolly funny today, eh?\r\n")
    elif value_lev > getEffMaxPL(g, ch):
        send_to_char(g, ch, "That doesn't make much sense, now does it?\r\n")
    elif value_lev > getEffMaxPL(g, ch) * 0.5:
        send_to_char(g, ch, "You can't set your wimp level above half your powerlevel.\r\n")
    else:
        send_to_char(g, ch, "Okay, you'll wimp out if you drop below {:d} powerlevel.\r\n", value_lev)
        char_set_wimp_level(g, ch, value_lev)


def _comparable_worth(obj: obj_data) -> int:
    """What compare goes by, for the kinds of things it can compare"""
    if obj_get_type_flag(obj) == ITEM_ARMOR:
        return obj_get_value(obj, VAL_ARMOR_APPLYAC)
    return int32((1 + obj_get_value(obj, VAL_WEAPON_DAMSIZE)) * obj_get_value(obj, VAL_WEAPON_DAMDICE))


@ported("do_compare")
def do_compare(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg1 or not arg2:
        send_to_char(g, ch, "Compare what to what?\n\r")
        return
    o1, _, obj1 = generic_find(g, arg1, flag_set(find_flag, [find_flag.obj_inv, find_flag.obj_equip]), ch)
    o2, _, obj2 = generic_find(g, arg2, flag_set(find_flag, [find_flag.obj_inv, find_flag.obj_equip]), ch)
    if o1 is None or o2 is None:
        send_to_char(g, ch, "You do not have that item.\r\n")
        return
    obj1, obj2 = nn(obj1), nn(obj2)
    if obj1 is obj2:
        msg = "You compare $p to itself.  It looks about the same."
    elif obj_get_type_flag(obj1) != obj_get_type_flag(obj2) or obj_get_type_flag(obj1) not in (ITEM_ARMOR, ITEM_WEAPON):
        msg = "You can't compare $p and $P."
    else:
        value1, value2 = _comparable_worth(obj1), _comparable_worth(obj2)
        if value1 == value2:
            msg = "$p and $P look about the same."
        else:
            msg = "$p looks better than $P." if value1 > value2 else "$p looks worse than $P."
    act(g, msg, False, ch, obj1, obj2, act_target(act_to.actor))


@ported("do_break")
def do_break(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "Usually you break SOMETHING.\r\n")
        return
    found, _, obj = generic_find(g, arg, flag_set(find_flag, [find_flag.obj_inv, find_flag.obj_equip]), ch)
    if found is None or obj is None:
        send_to_char(g, ch, "Can't seem to find what you want to break!\r\n")
        return
    if obj_extra_flagged(obj, extra_flag.broken):
        send_to_char(g, ch, "Seems like it's already broken!\r\n")
        return
    send_to_char(g, ch, "You ruin {}.\r\n", obj_get_short_description(obj))
    act(g, "$n ruins $p.", False, ch, obj, None, act_target(act_to.room))
    obj_set_value(obj, VAL_ALL_HEALTH, 0)
    obj.extra_flags.toggle(extra_flag.broken)


def _unfixable(obj: obj_data) -> str:
    """Why obj can't be fixed, if it can't"""
    if obj_get_value(obj, VAL_ALL_HEALTH) >= 100:
        return "But it isn't even damaged!\r\n"
    if obj_extra_flagged(obj, extra_flag.forged):
        return "That is fake, why bother fixing it?\r\n"
    if obj_get_value(obj, VAL_ALL_MATERIAL) in (MATERIAL_ORGANIC, MATERIAL_FOOD, MATERIAL_PAPER, MATERIAL_LIQUID):
        return "You can't repair that.\r\n"
    return ""


def _fix_thing(g: GameWorld, ch: char_data, obj: obj_data, kit: obj_data) -> None:
    """fix (obj), with a repair kit"""
    if char_get_skill(ch, SKILL_REPAIR) < axion_dice(g, 0):
        act(g, "You try to repair $p but screw up..", True, ch, obj, None, act_target(act_to.actor))
        act(g, "$n tries to repair $p but screws up..", True, ch, obj, None, act_target(act_to.room))
        extract_obj(g, kit)
        improve_skill(g, ch, SKILL_REPAIR, 1)
        char_set_wait(ch, PULSE_2SEC)
        return
    if obj_get_value(obj, VAL_ALL_HEALTH) + char_get_skill(ch, SKILL_REPAIR) < 100:
        send_to_char(g, ch, "You repair {} a bit.\r\n", obj_get_short_description(obj))
        act(g, "$n repairs $p a bit.", False, ch, obj, None, act_target(act_to.room))
        obj_set_value(obj, VAL_ALL_HEALTH, obj_get_value(obj, VAL_ALL_HEALTH) + char_get_skill(ch, SKILL_REPAIR))
    else:
        send_to_char(g, ch, "You repair {} completely.\r\n", obj_get_short_description(obj))
        act(g, "$n repairs $p completely.", False, ch, obj, None, act_target(act_to.room))
        obj_set_value(obj, VAL_ALL_HEALTH, 100)
    obj_extra_set(obj, extra_flag.broken, False)
    # Something not carried teaches a little, once, until a lucky fix makes it teach again
    if (
        obj_get_carried_by(obj) is None
        and not char_plr_flagged(ch, player_flag.replearn)
        and (level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) > 0 or char_get_level(ch) >= 100)
    ):
        gain = int((level_exp(ch, char_get_level(ch) + 1) * 0.0003) * char_get_skill(ch, SKILL_REPAIR))
        send_to_char(g, ch, "@mYou've learned a bit from repairing it. @D[@gEXP@W: @G+{}@D]@n\r\n", add_commas(gain))
        char_plr_set(ch, player_flag.replearn, True)
        gain_exp(g, ch, gain)
    elif rand_number(g, 2, 12) >= 10 and char_plr_flagged(ch, player_flag.replearn):
        char_plr_set(ch, player_flag.replearn, False)
        send_to_char(g, ch, "@mYou think you might be on to something...@n\r\n")
    improve_skill(g, ch, SKILL_REPAIR, 1)
    extract_obj(g, kit)
    char_set_wait(ch, PULSE_2SEC)


def _fix_self(g: GameWorld, ch: char_data, kit: obj_data) -> None:
    """fix self, an android's body, with a repair kit"""
    if getCurPL(g, ch) >= getEffMaxPL(g, ch):
        send_to_char(g, ch, "Your body is already in peak condition.\r\n")
        return
    if char_get_skill(ch, SKILL_REPAIR) < axion_dice(g, 0):
        act(g, "You try to repair your body but screw up..", True, ch, None, None, act_target(act_to.actor))
        act(g, "$n tries to repair $s body but screws up..", True, ch, None, None, act_target(act_to.room))
        extract_obj(g, kit)
        improve_skill(g, ch, SKILL_REPAIR, 1)
        char_set_wait(ch, PULSE_5SEC)
        return
    act(g, "You use the repair kit to fix part of your body...", True, ch, None, None, act_target(act_to.actor))
    act(g, "$n works on their body with a repair kit.", True, ch, None, None, act_target(act_to.room))
    add = int((getEffMaxPL(g, ch) * 0.005 + 10) * char_get_skill(ch, SKILL_REPAIR))
    extract_obj(g, kit)
    if incCurHealth(g, ch, add, True) == getEffMaxPL(g, ch):
        send_to_char(g, ch, "Your body has been totally repaired.\r\n")
    else:
        send_to_char(g, ch, "Your body still needs some work done to it.\r\n")
    char_set_wait(ch, PULSE_5SEC)


@ported("do_fix")
def do_fix(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not know_skill(g, ch, SKILL_REPAIR):
        return
    if not arg:
        send_to_char(g, ch, "Usually you fix SOMETHING.\r\n")
        return
    self = str_eq_nocase("self", arg)
    if self and not char_is_android(ch):
        send_to_char(g, ch, "Only androids can fix their bodies with repair kits.\r\n")
        return
    obj: obj_data | None = None
    if not self:
        found, _, obj = generic_find(
            g, arg, flag_set(find_flag, [find_flag.obj_inv, find_flag.obj_equip, find_flag.obj_room]), ch
        )
        if found is None or obj is None:
            send_to_char(g, ch, "Can't seem to find what you want to fix!\r\n")
            return
        why = _unfixable(obj)
        if why:
            send_to_char(g, ch, why)
            return
    # custom gear takes an orb
    custom = obj is not None and obj_get_vnum(g, obj) in (obj_vnum(20099), obj_vnum(20098))
    kit = _usable_kit(g, ch, obj_vnum(13593 if custom else 48))
    if kit is None:
        send_to_char(
            g,
            ch,
            "You do not even have a Nano-tech Repair Orb.\r\n" if custom else "You do not even have a repair kit.\r\n",
        )
        return
    if self:
        _fix_self(g, ch, kit)
    else:
        _fix_thing(g, ch, nn(obj), kit)
