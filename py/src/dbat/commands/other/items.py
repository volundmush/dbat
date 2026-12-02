"""Item crafting, repair and use, as libs/dbat/src/commands/other/items.cpp (split from act.other.c): create (form),
recharge, srepair, upgrade, ingest, plant, forgery, appraise, disguise, use, value (wimpy), compare, break and fix.

A majin's ingesting ends in a death, and magic items cast spells: both raise until fighting and the spells are
ported (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.act_item import do_wear
from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import find_carried, find_char, reject
from dbat.consts import (
    ADMLVL_IMMORT,
    ADMLVL_NONE,
    APPLY_FEAT,
    APPLY_LIFEMAX,
    APPLY_REGEN,
    APPLY_SKILL,
    APPLY_TRAIN,
    BONUS_HEALER,
    ITEM_ARMOR,
    ITEM_POTION,
    ITEM_WEAPON,
    MATERIAL_FOOD,
    MATERIAL_LIQUID,
    MATERIAL_ORGANIC,
    MATERIAL_PAPER,
    MAX_OBJ_AFFECT,
    NUM_WEARS,
    POS_RESTING,
    POS_SITTING,
    POS_SLEEPING,
    POS_STANDING,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_5SEC,
    VAL_ALL_HEALTH,
    VAL_ALL_MATERIAL,
    VAL_ARMOR_APPLYAC,
    VAL_WEAPON_DAMDICE,
    VAL_WEAPON_DAMSIZE,
    WEAR_HEAD,
    AdminFlag,
    AffFlag,
    ExtraFlag,
    FindFlag,
    MobFlag,
    PlayerFlag,
    RoomFlag,
    act_to,
    apply_types,
    size_names,
)
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.flags import has_flag, set_flag, toggle_flag
from dbat.entities.objects import obj_get_vnum, read_object
from dbat.entities.relocate import obj_to_room
from dbat.entities.room_utils import room_of
from dbat.name_table import type_name
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.races import Race
from dbat.skills import Skill, label_of
from dbat.structs import GameWorld, obj_vnum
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
from dbat.util.asserts import nn
from dbat.util.ctype import is_digit
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, large_rand, rand_number
from dbat.util.stringutils import AN, add_commas, parse_int, str_eq_nocase
from dbat.vnum import opt_ge, opt_le, raw_or_none

__all__ = [
    "CmdAppraise",
    "CmdBreak",
    "CmdCompare",
    "CmdCreate",
    "CmdDisguise",
    "CmdFix",
    "CmdForgery",
    "CmdIngest",
    "CmdPlant",
    "CmdRecharge",
    "CmdRepair",
    "CmdSwallow",
    "CmdUpgrade",
    "CmdUse",
    "CmdWimpy",
    "UseBase",
]


def _boost_obj(g: GameWorld, obj: Object, ch: Character) -> None:
    """Worn equipment made by someone level 30 or more gets their level, rounded down to ten (at most 100), and
    stats to match."""
    level = ch.total_level()
    if level < 30:
        return

    boost = min(level, 100) // 10 * 10
    obj.level = boost
    obj.affected[0].location = 17
    obj.affected[0].modifier += boost * level
    obj.affected[1].location = 1 if obj_get_vnum(g, obj) == obj_vnum(91) else 3  # pants
    obj.affected[1].modifier = boost // 20


# What concentration takes off the ki a creation costs: the first row the skill reaches.
_DISCOUNTS = ((100, 0.5), (90, 0.6), (80, 0.65), (70, 0.7), (60, 0.75), (50, 0.8), (40, 0.85), (30, 0.9), (20, 0.95))


def _concentration_discount(ch: Character) -> float:
    skill = ch.skill(Skill.CONCENTRATION)
    return next((discount for least, discount in _DISCOUNTS if skill >= least), 1.0)


@dataclass(slots=True)
class _form_request:
    what: str  # the creation's name
    arg2: str
    arg3: str  # the rest of the line
    skill: int
    discount: float


def _has_ki_for(g: GameWorld, ch: Character, req: _form_request, cost: int) -> bool:
    if ch.current_ki() >= cost:
        return True
    ch.send("You do not have enough ki to create {}\r\n", req.what)
    return False


def _conjure(g: GameWorld, vnum: obj_vnum) -> Object:
    obj = nn(read_object(g, vnum))
    obj.add_unique_id()
    return obj


def _created(g: GameWorld, ch: Character, obj: Object, cost: int, cooldown: bool = True) -> None:
    """The end of every creation: obj (the last made) is shown off and paid for."""
    ch.reveal_hiding(0)
    if cooldown:
        ch.con_cooldown = 10
    act(g, "You hold out your hand and create $p out of your ki!", True, ch, obj, None, act_target(act_to.actor))
    act(g, "$n holds out $s hand and creates $p out of thin air!", True, ch, obj, None, act_target(act_to.room))
    ch.lose_ki(cost, 0)


# A better grade of a creation, by name, for those with the skill: 0 is the lowest, i the i-th row's.
_GRADES = (("mid", 50), ("high", 75), ("highest", 100))
_WEAPON_GRADES = (("mid", 30), ("high", 50), ("higher", 75), ("highest", 100))


def _pick_grade(
    g: GameWorld, ch: Character, word: str, skill: int, grades: tuple[tuple[str, int], ...], syntax: str
) -> int:
    if not word:
        ch.send(
            "Making lowest quality version of object. To make a higher quality use, Syntax: create (type) ({})\r\n",
            syntax,
        )
        ch.send("If you are capable you will make it. If not you will make a low quality version.\r\n")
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


def _make(c: _creation) -> Callable[[GameWorld, Character, _form_request], None]:
    def make(g: GameWorld, ch: Character, req: _form_request) -> None:
        cost = c.cost(ch.maximum_ki(), req.skill)
        cost = int(cost * req.discount)

        if not _has_ki_for(g, ch, req, cost):
            return

        grade = _pick_grade(g, ch, req.arg2, req.skill, _GRADES, "mid | high | highest") if c.graded else 0

        obj = _conjure(g, obj_vnum(c.vnums[grade]))
        if c.boosted:
            _boost_obj(g, obj, ch)
        if c.on_floor:
            obj_to_room(g, obj, ch.in_room)
        else:
            ch.inventory.add(obj)
        if c.no_rent:
            set_flag(obj, ExtraFlag.NORENT, True)
            set_flag(obj, ExtraFlag.NOSELL, True)
        if c.sized:
            obj.size = get_size(ch)
        _created(g, ch, obj, cost, c.cooldown)

    return make


def _cheap(max_ki: int, skill: int) -> int:
    return max_ki // (skill * 2)


def _fifth(max_ki: int, skill: int) -> int:
    return max_ki // 5


def _nearly_all(max_ki: int, skill: int) -> int:
    return max_ki - 1


_FOOD = _creation(cost=lambda max_ki, skill: max_ki // max(skill // 2, 1), vnums=(70, 1510, 1511, 1512), graded=True)
_WATER = _creation(cost=_cheap, vnums=(71, 1513, 1514, 1515), graded=True)
_LIGHT = _creation(cost=_cheap, vnums=(72,), sized=True)
_BAG = _creation(cost=_cheap, vnums=(319,))
_MATTRESS = _creation(cost=lambda max_ki, skill: max_ki // skill, vnums=(16,), cooldown=False)
_PANTS = _creation(cost=_fifth, vnums=(91,), boosted=True, sized=True)
_GI = _creation(cost=_fifth, vnums=(92,), boosted=True, sized=True)
_WRIST = _creation(cost=_fifth, vnums=(1528,), boosted=True, sized=True)
_BOOTS = _creation(cost=_fifth, vnums=(1532,), boosted=True, sized=True)
_SHURIKEN = _creation(cost=lambda max_ki, skill: max_ki // 4, vnums=(19053,), no_rent=True, sized=True)
_KACHIN = _creation(cost=_nearly_all, vnums=(87,), on_floor=True, sized=True)

# By grade
_WEAPONS = (
    ("sword", (90, 1516, 1517, 1518, 1519)),
    ("dagger", (1536, 1537, 1538, 1539, 1540)),
    ("club", (1541, 1542, 1543, 1544, 1545)),
    ("spear", (1546, 1547, 1548, 1549, 1550)),
    ("gun", (1551, 1552, 1553, 1554, 1555)),
)


def _weapon(g: GameWorld, ch: Character, req: _form_request) -> None:
    cost = ch.maximum_ki() // 5
    cost = int(cost * req.discount)

    if not _has_ki_for(g, ch, req, cost):
        return
    if not req.arg2:
        ch.send("What type of weapon?\r\nSyntax: create weapon (sword | club | spear | dagger | gun)\r\n")
        return

    grade = _pick_grade(g, ch, req.arg3, req.skill, _WEAPON_GRADES, "mid | high | higher | highest")
    kind = next((vnums for name, vnums in _WEAPONS if str_eq_nocase(req.arg2, name)), None)
    if kind is None:
        ch.send("What type of weapon?\r\nSyntax: create weapon (sword | club | spear | dagger | gun)\r\n")
        return

    obj = _conjure(g, obj_vnum(kind[grade]))
    ch.inventory.add(obj)
    obj.size = get_size(ch)
    _created(g, ch, obj, cost)


def _clothesbeam(g: GameWorld, ch: Character, req: _form_request) -> None:
    """A full set of clothes, put on a follower"""
    cost = ch.maximum_ki() // 2
    cost = int(cost * req.discount)

    if not _has_ki_for(g, ch, req, cost):
        return
    if not req.arg2:
        ch.send("Who do you want to hit with clothesbeam?\r\nSyntax: create clothesbeam (target)\r\n")
        return

    vict = get_char_vis(g, ch, search_target(req.arg2), FindFlag.CHAR_ROOM)
    if vict is None:
        ch.send("Clothesbeam who?\r\nSyntax: create clothesbeam (target)\r\n")
        return
    if vict.master is not ch:
        ch.send("They must be following you first.\r\n")
        return

    obj: Object | None = None
    for vnum in (92, 91, 1528, 1528, 1532):  # gi, pants, two wristbands, boots
        obj = _conjure(g, obj_vnum(vnum))
        _boost_obj(g, obj, ch)
        vict.inventory.add(obj)
        obj.size = get_size(vict)
    do_wear(g, vict, "all", None, 0)
    _created(g, ch, nn(obj), cost)


def _elixir(g: GameWorld, ch: Character, req: _form_request) -> None:
    cost = ch.maximum_ki() - 1
    cost = int(cost * req.discount)

    if not _has_ki_for(g, ch, req, cost):
        return
    if ch.current_power_level() < ch.effective_maximum_power_level():
        ch.send("You need to be at full powerlevel to create {}\r\n", req.what)
        return
    if ch.practice_points < 10:
        ch.send("You do not have enough PS to create {}, you need at least 10.\r\n", req.what)
        return

    obj = _conjure(g, obj_vnum(86))
    obj_to_room(g, obj, ch.in_room)
    obj.size = get_size(ch)
    _created(g, ch, obj, cost)
    ch.lose_health_percent(1, 1)
    ch.practice_points = ch.practice_points - 10


def _senzu(g: GameWorld, ch: Character, req: _form_request) -> None:
    """Costs everything, and no less with concentration"""
    cost = ch.maximum_ki()
    cost2 = ch.effective_maximum_power_level() - 1

    if ch.current_ki() < cost:
        ch.send("You do not have enough ki to create {}, you need full ki.\r\n", req.what)
        return
    if ch.current_power_level() <= cost2:
        ch.send("You do not have enough powerlevel to create {}, you need to be at full.\r\n", req.what)
        return
    if ch.current_stamina() < ch.maximum_stamina():
        ch.send("You do not have enough stamina to create {}, you need to be at full.\r\n", req.what)
        return
    if ch.practice_points < 50:
        ch.send("You do not have enough PS to create {}, you need at least 50.\r\n", req.what)
        return

    obj = _conjure(g, obj_vnum(1))
    ch.inventory.add(obj)
    _created(g, ch, obj, cost)
    ch.lose_health(cost2, 0)
    ch.lose_stamina_percent(1, 1)
    ch.practice_points = ch.practice_points - 50


@dataclass(frozen=True, slots=True)
class _form_kind:
    name: str
    skill: int  # the creation skill it takes
    menu: str
    make: Callable[[GameWorld, Character, _form_request], None]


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


class CmdCreate(Command):
    names = (Name("create", "crea"),)
    priority = 10
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_word(argument)
        arg2, rest = take_word(rest)
        arg3 = skip_spaces(rest)  # the rest of the line, as half_chop left it

        if not ch.knows_skill(Skill.CREATE):
            return

        skill = ch.skill(Skill.CREATE)

        if not arg:
            menu = "".join(f.menu for f in _FORMS if skill >= f.skill)
            ch.send("What do you want to create?\r\n@GCreation @WMenu@n\r\n@D---------------@n\r\n@w{}\r\n", menu)
            return
        ch.reveal_hiding(0)

        kind = next((f for f in _FORMS if f.name == arg), None)
        if kind is None:
            ch.send("Create what?\r\n")
            return
        if skill < kind.skill:
            ch.send("What do you want to create?\r\n")
            return

        kind.make(g, ch, _form_request(kind.name, arg2, arg3, skill, _concentration_discount(ch)))


class CmdRecharge(Command):
    names = (Name("recharge", "rechar"),)
    priority = 10
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc() or ch.race is not Race.ANDROID:
            ch.send("Only androids can use recharge\r\n")
            return
        if ch.con_cooldown > 0:
            ch.send("You must wait a short period before your nanites can convert your ki.\r\n")
            return
        if not has_flag(ch, PlayerFlag.REPAIR):
            ch.send("You are not a repair model android.\r\n")
            return
        cost = ch.maximum_stamina() // 20
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki to recharge your stamina.\r\n")
            return
        if ch.current_stamina() >= ch.maximum_stamina():
            ch.send("Your energy reserves are already full.\r\n")
            return
        ch.reveal_hiding(0)
        ch.con_cooldown = 10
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
        ch.lose_ki(cost, 0)
        if ch.current_stamina() + cost * 2 < ch.maximum_stamina():
            ch.gain_stamina(cost * 2, True)
        else:
            ch.restore_stamina(False)
            ch.send("You are fully recharged now.\r\n")
        ch.wait = PULSE_2SEC


class CmdRepair(Command):
    names = (Name("repair", "repai"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.race is not Race.ANDROID:
            ch.send("Only androids can use repair, maybe you want 'fix' instead?\r\n")
            return
        if ch.con_cooldown > 0:
            ch.send("You must wait a short period before your nanites can repair you.\r\n")
            return
        if not ch.is_npc() and not has_flag(ch, PlayerFlag.REPAIR):
            ch.send("You are not a repair model android.\r\n")
            return
        cost = ch.effective_maximum_power_level() // 40
        if ch.current_stamina() < cost:
            ch.send("You do not have enough stamina to repair yourself.\r\n")
            return
        if ch.current_power_level() >= ch.effective_maximum_power_level():
            ch.send("You are already at full functionality and do not require repairs.\r\n")
            return
        ch.reveal_hiding(0)
        ch.con_cooldown = 10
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
            if ch.is_npc():
                break
            obj = ch.worn[i]
            if obj is None or obj.value[VAL_ALL_HEALTH] >= 100:
                continue
            obj.value[VAL_ALL_HEALTH] = min(obj.value[VAL_ALL_HEALTH] + 20, 100)
            set_flag(obj, ExtraFlag.BROKEN, False)
            repaired = True
        if repaired:
            ch.send("@GYour nano-robots also repair all of your equipment a little bit.@n\r\n")

        ch.lose_stamina(cost, 0)
        heal = cost * 2
        if ch.bonuses[BONUS_HEALER] > 0:
            heal = int(heal + heal * 0.25)
        if ch.gain_health(heal, True) == ch.effective_maximum_power_level():
            ch.send("You are fully repaired now.\r\n")
        if not ch.is_npc() and rand_number(g, 1, 3) == 2 and ch.current_ki() < ch.maximum_ki():
            ch.send("@GThe repairs have managed to relink power reserves and boost your current energy level.@n\r\n")
            ch.gain_ki(cost, True)
        ch.wait = PULSE_2SEC


@dataclass(frozen=True, slots=True)
class _upgradable:
    """What upgrade and augment can raise"""

    name: str
    cost: int  # in upgrade points, per upgrade
    bonus: tuple[int, int, int, int, int, int, int]  # per upgrade, times the level, by _UPGRADE_TIERS
    gain: Callable[[Character, int, bool], int]


# The levels each bonus starts at
_UPGRADE_TIERS = (90, 80, 70, 60, 50, 25, 0)
_UPGRADABLE = (
    _upgradable("powerlevel", 75, (5000, 2500, 2000, 1300, 500, 250, 150), Character.gain_base_power_level),
    _upgradable("ki", 40, (3650, 2450, 1800, 1250, 400, 200, 120), Character.gain_base_ki),
    _upgradable("stamina", 50, (3650, 2450, 1800, 1250, 500, 200, 120), Character.gain_base_stamina),
)


def _upgradable_named(name: str) -> _upgradable | None:
    return next((u for u in _UPGRADABLE if str_eq_nocase(u.name, name)), None)


def _augment(g: GameWorld, ch: Character, what: str) -> None:
    """upgrade augment (what): an augmentation kit, for androids of level 80 or more"""
    if ch.total_level() < 80:
        ch.send("You need to be at least level 80 to use these kits.\r\n")
        return
    kit = get_obj_in_list_vis(g, ch, search_target("Augmentation"), ch.carrying)
    if kit is None:
        ch.send("You don't have a Circuit Augmentation Kit.\r\n")
        return
    gain = 0
    if ch.total_level() <= 100:
        gain = int(ch.effective_maximum_power_level() * 0.005)
    if ch.total_level() == 100:
        gain = min(gain, 10000000)
    u = _upgradable_named(what)
    if u is None:
        ch.send("What do you want to augment? Powerlevel, ki, or stamina?\r\n")
        return
    kit.leave()
    kit.extract()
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
    ch.send("@gGain @D[@G+{}@D]\r\n", add_commas(gain))


class CmdUpgrade(Command):
    names = (Name("upgrade", "upgrad"),)
    min_position = POS_RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if ch.is_npc() or ch.race is not Race.ANDROID:
            ch.send("You are not an android!\r\n")
            return
        if not arg:
            if not has_flag(ch, PlayerFlag.ABSORB):
                ch.send(
                    "@c--------@D[@rUpgrade Menu@D]@c--------\r\n@cUpgrade @RPowerlevel@D: @Y75 @WPoints\r\n@cUpgrade @CKi        @D: @Y40 @WPoints\r\n@cUpgrade @GStamina   @D: @Y50 @WPoints\r\n@D            -----------\r\n"
                )
            ch.send(
                "@cAugment @RPowerlevel\r\n@cAugment @CKi\r\n@cAugment @GStamina\r\n@WCurrent Upgrade Points @D[@y{}@D]@n\r\n",
                add_commas(ch.upgrade),
            )
            return
        if str_eq_nocase("augment", arg):
            _augment(g, ch, arg2)
            return
        if has_flag(ch, PlayerFlag.ABSORB):
            ch.send("You are an absorb model and can only upgrade with augmentation kits.\r\n")
            return
        if ch.at_soft_cap(0, 1.0):
            ch.send("@mYou are unable to spend anymore UGP right now (Softcap)@n\r\n")
            return
        u = _upgradable_named(arg)
        if u is None:
            ch.send("That is not a valid upgrade option.\r\n")
            return
        if not arg2:
            ch.send("How many times do you want to increase {}?", arg)
            return
        count = parse_int(arg2)
        if count <= 0 or count > 1000:
            ch.send("It needs to be between 1-1000\r\n")
            return
        tier = next(i for i, least in enumerate(_UPGRADE_TIERS) if ch.total_level() >= least)
        bonus = count * ch.total_level() * u.bonus[tier]
        cost = count * u.cost
        if cost > ch.upgrade:
            ch.send("You need {} upgrade points, and only have {}.\r\n", add_commas(cost), add_commas(ch.upgrade))
            return
        if ch.at_soft_cap(bonus, 1.0):
            ch.send("@mYou can't spend that much UGP on it as it will go over your softcap.@n\r\n")
            return
        ch.upgrade = ch.upgrade - cost
        ch.send("You upgrade your system and gain {} {}!", add_commas(bonus), arg)
        u.gain(ch, bonus, True)


def _cannot_ingest(g: GameWorld, ch: Character, vict: Character) -> str:
    """Why a majin of ch's level and appetite can't ingest vict, if they can't"""
    level, absorbs = ch.total_level(), ch.absorbs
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
    if vict.effective_maximum_power_level() >= ch.basepl * 3:
        return "You are too weak to ingest them into your body!\r\n"
    if has_flag(vict, AffFlag.SANCTUARY):
        return "You can't ingest them, they have a barrier!\r\n"
    return ""


def _takes_after(g: GameWorld, ch: Character, vict: Character) -> None:
    """What ingesting vict changes about ch's looks: one thing, each in turn a one in three chance"""
    if rand_number(g, 1, 3) == 3:
        ch.send("You get {}'s eye color.\r\n", vict.display_name())
        ch.eye = vict.eye
    elif rand_number(g, 1, 3) == 3:
        ch.send("{} changes your height.\r\n", vict.display_name())
        mine, theirs = ch.pc_height(), vict.pc_height()
        if mine > theirs:
            ch.height = ch.height - (mine - theirs) // 2
        elif mine < theirs:
            ch.height = ch.height + (theirs - mine) // 2
        else:
            ch.height = theirs
    elif rand_number(g, 1, 3) == 3:
        ch.send("{} changes your weight.\r\n", vict.display_name())
        mine, theirs = ch.pc_weight(), vict.pc_weight()
        if mine > theirs:
            ch.weight = ch.weight - (mine - theirs) // 2
        elif mine < theirs:
            ch.weight = ch.weight + (theirs - mine) // 2
        else:
            ch.weight = theirs
    else:
        ch.send("Your forelock length changes because of {}.\r\n", vict.display_name())
        ch.hairl = vict.hairl


class CmdIngest(Command):
    names = (Name("ingest", "inges"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.race is not Race.MAJIN:
            ch.send("You are not a majin, you can not ingest.\r\n")
            return
        arg, _ = take_arg(argument)
        if not arg:
            ch.send("Who do you want to ingest?\r\n")
            return
        vict = find_char(g, ch, search_target(arg), FindFlag.CHAR_ROOM, "Ingest who?\r\n")
        if reject(vict, g, ch):
            return
        if not ch.can_kill(vict, None, 0):
            return
        absorbby = vict.absorbby
        if absorbby is not None:
            ch.send("{} is already absorbing from them!", absorbby.display_name())
            return
        why = _cannot_ingest(g, ch, vict)
        if why:
            ch.send(why)
            return
        ch.reveal_hiding(0)
        if has_flag(vict, AffFlag.ZANZOKEN) and vict.current_stamina() >= 1 and vict.position != POS_SLEEPING:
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
            set_flag(vict, AffFlag.ZANZOKEN, False)
            ch.wait = PULSE_3SEC
            return
        # quirk: ch's speed is matched against ch's own
        if ch.speed() + rand_number(g, 1, 5) < ch.speed() + rand_number(g, 1, 5):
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
            ch.wait = PULSE_3SEC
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
        ch.absorbs = ch.absorbs + 1
        pl, stam, ki = vict.basepl // 6, vict.basest // 6, vict.baseki // 6
        ch.gain_base_power_level(pl, True)
        ch.gain_base_stamina(stam, True)
        ch.gain_base_ki(ki, True)
        if not vict.is_npc() and not ch.is_npc():
            send_to_imm(
                g,
                str_format(
                    "[PK] {} killed {} at room [{:d}]\r\n",
                    ch.display_name(),
                    vict.display_name(),
                    raw_or_none(vict.in_room),
                ),
            )
            set_flag(vict, PlayerFlag.ABSORBED, True)
        ch.send(
            "@D[@mINGEST@D] @rPL@W: @D(@y{}@D) @cKi@W: @D(@y{}@D) @gSt@W: @D(@y{}@D)@n\r\n",
            add_commas(pl),
            add_commas(ki),
            add_commas(stam),
        )
        _takes_after(g, ch, vict)
        handle_ingest_learn(g, ch, vict)
        die(g, vict, None)


class CmdPlant(Command):
    names = (Name("plant", "plan"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if has_flag(room_of(g, ch.in_room), RoomFlag.PEACEFUL):
            ch.send("This room just has such a peaceful, easy feeling...\r\n")
            return
        obj_name, rest = take_arg(argument)
        vict_name, rest = take_arg(rest)

        vict = find_char(g, ch, search_target(vict_name), FindFlag.CHAR_ROOM, "Plant what on who?\r\n")
        if reject(vict, g, ch):
            return
        if vict is ch:
            ch.send("Come on now, that's rather stupid!\r\n")
            return
        if has_flag(vict, MobFlag.NOKILL) and ch.admlevel == ADMLVL_NONE:
            ch.send("That isn't such a good idea...\r\n")
            return

        roll = roll_skill(g, ch, Skill.SLEIGHT_OF_HAND) + rand_number(g, 1, 3)
        fail = rand_number(g, 1, 105)
        detect = 0 if vict.position < POS_SLEEPING else roll_skill(g, vict, Skill.SPOT) + rand_number(g, 1, 3)
        # NO NO With Imp's and Shopkeepers, and if player planting is not allowed
        if (has_flag(vict, AdminFlag.NOSTEAL) or vict.special_procedure() is shop_keeper) and ch.admlevel < 5:
            roll = -10

        obj = find_carried(g, ch, search_target(obj_name), "You don't have that to plant on them.\r\n")
        if reject(obj, g, ch):
            return
        tries_on_you, tries_on_them = "@C$n@w tries to plant $p@w on you!@n", "@C$n@w tries to plant $p@w on @c$N@w!@n"
        if roll <= detect and roll <= fail:
            ch.reveal_hiding(0)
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
        elif obj.weight + vict.carried_weight() > vict.maximum_carry_weight():
            ch.reveal_hiding(0)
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
                act(
                    g,
                    "@c$N@w looks around after feeling $S pockets.@n",
                    True,
                    ch,
                    obj,
                    vict,
                    act_target(act_to.notvict),
                )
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
            obj.leave()
            vict.inventory.add(obj)
        ch.wait = PULSE_2SEC


def _between(v: obj_vnum | None, low: int, high: int) -> bool:
    return opt_ge(v, obj_vnum(low)) and opt_le(v, obj_vnum(high))


def _unforgeable(g: GameWorld, obj: Object) -> str:
    """Why obj can't be forged, if it can't"""
    vnum = obj_get_vnum(g, obj)
    if vnum is None:  # a corpse, money or the like: there's no prototype to make the copy from
        return "You can not make a forgery of that!\r\n"
    if opt_ge(vnum, obj_vnum(60000)) or vnum == obj_vnum(0):
        return "You can not make a forgery of that! It's far too squishy...."
    if _between(vnum, 18800, 18999) or _between(vnum, 19080, 19199) or _between(vnum, 4, 6):
        return "You can not make a forgery of that!\r\n"
    if has_flag(obj, ExtraFlag.PROTECTED):
        return "You don't know where to begin with this work of ART.\r\n"
    return ""


def _usable_kit(g: GameWorld, ch: Character, vnum: obj_vnum) -> Object | None:
    """The first of ch's kits of this number that's neither broken nor fake"""
    return next(
        (
            obj
            for obj in ch.inventory
            if obj_get_vnum(g, obj) == vnum
            and not has_flag(obj, ExtraFlag.BROKEN)
            and not has_flag(obj, ExtraFlag.FORGED)
        ),
        None,
    )


class CmdForgery(Command):
    names = (Name("forgery", "forg"),)
    min_position = POS_RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.is_npc() or not ch.knows_skill(Skill.FORGERY):
            return
        if not arg:
            ch.send("Okay, make a forgery of what?\r\n")
            return
        original = find_carried(g, ch, search_target(arg), "You want to make a fake copy of what?\r\n")
        if reject(original, g, ch):
            return
        kit = _usable_kit(g, ch, obj_vnum(19))
        if kit is None:
            ch.send("You need a forgery kit.\r\n")
            return
        if obj_get_vnum(g, original) == obj_vnum(19):
            ch.send("You can't duplicate a forgery kit.\r\n")
            return
        if has_flag(original, ExtraFlag.FORGED) or has_flag(original, ExtraFlag.BROKEN):
            ch.send(
                "{} is {}\r\n",
                original.short_description,
                "forgery, there is no reason to make a fake of a fake!"
                if has_flag(original, ExtraFlag.FORGED)
                else "broken, there is no reason to make a fake of this mess!",
            )
            ch.wait = PULSE_2SEC
            return
        why = _unforgeable(g, original)
        if why:
            ch.send(why)
            return

        ch.reveal_hiding(0)
        act(
            g,
            "@c$n@w looks at $p, begins to work on forging a fake copy of it.@n",
            True,
            ch,
            original,
            None,
            act_target(act_to.room),
        )
        ch.improve_skill(Skill.FORGERY, 1)
        if ch.skill(Skill.FORGERY) < axion_dice(g, 0):
            if rand_number(g, 1, 10) >= 9:  # Uh oh
                ch.send(
                    "In the middle of creating a forgery of {} you screw up. The fabrication unit built into the forgery kit melts and bonds with the original. You clumsy mistake with the Estex Titanium drill has broken both.\r\n",
                    original.short_description,
                )
                kit.extract()
                original.extract()
                return
            ch.send(
                "You start to make a forgery of {} but screw up and waste your forgery kit..\r\n",
                original.short_description,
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
            kit.leave()
            kit.extract()
            ch.wait = PULSE_2SEC
            return

        fake = nn(read_object(g, nn(obj_get_vnum(g, original))))  # _unforgeable() refused one with no prototype
        fake.add_unique_id()
        set_flag(fake, ExtraFlag.FORGED, True)
        # lighter than the real thing; weighed before it's carried, so the carrier counts what it really weighs
        fake.weight = rand_number(g, fake.weight // 2, fake.weight)
        ch.inventory.add(fake)
        kit.leave()
        kit.extract()
        ch.send("You make an excellent forgery of {}@n!\r\n", original.short_description)
        act(g, "@c$n@w makes a perfect forgery of $p.@n", True, ch, original, None, act_target(act_to.room))
        ch.wait = PULSE_2SEC


_WEAPON_LEVELS = (
    (ExtraFlag.WEAPLVL1, "Weapon Level: 1\nDamage Bonus: 5%\r\n"),
    (ExtraFlag.WEAPLVL2, "Weapon Level: 2\nDamage Bonus: 10%\r\n"),
    (ExtraFlag.WEAPLVL3, "Weapon Level: 3\nDamage Bonus: 20%\r\n"),
    (ExtraFlag.WEAPLVL4, "Weapon Level: 4\nDamage Bonus: 30%\r\n"),
    (ExtraFlag.WEAPLVL5, "Weapon Level: 5\nDamage Bonus: 50%\r\n"),
)


def _token_slots(obj: Object) -> str:
    """How full obj's token slots are, if it has any; quirk: two filled slots show nothing"""
    filled = has_flag(obj, ExtraFlag.SLOTS_FILLED)
    if has_flag(obj, ExtraFlag.SLOT1):
        return "Token Slots  : @m1/1@n\n" if filled else "Token Slots  : @m0/1@n\n"
    if has_flag(obj, ExtraFlag.SLOT2) and not filled:
        return "Token Slots  : @m1/2@n\n" if has_flag(obj, ExtraFlag.SLOT_ONE) else "Token Slots  : @m0/2@n\n"
    return ""


def _appraise_bonuses(g: GameWorld, ch: Character, obj: Object) -> None:
    """The bonuses obj gives, as appraise lists them after "Bonuses:" """
    found = False
    for i in range(MAX_OBJ_AFFECT):
        aff = obj.affected[i]
        if not aff.modifier:
            continue
        percent = aff.location in (APPLY_REGEN, APPLY_TRAIN, APPLY_LIFEMAX)
        ch.send(
            "{} {:+d}{} to {}",
            "," if found else "",
            aff.modifier,
            "%" if percent else "",
            type_name(apply_types, aff.location),
        )
        found = True
        if aff.location == APPLY_FEAT:
            ch.send(" ({})", g.feat_list[aff.specific].name)
        elif aff.location == APPLY_SKILL:
            ch.send(" ({})", label_of(aff.specific))
    if not found:
        ch.send(" None")
    ch.send("\nSpecial: {}\r\n", obj.bitvector.label_list() or "None ")


class CmdAppraise(Command):
    names = (Name("appraise", "apprais"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.is_npc() or not ch.knows_skill(Skill.APPRAISE):
            return
        if not arg:
            ch.send("Okay, appraise what?\r\n")
            return
        obj = find_carried(g, ch, search_target(arg), "You want to appraise what?\r\n")
        if reject(obj, g, ch):
            return

        ch.reveal_hiding(0)
        act(g, "@c$n@w looks at $p, turning it over in $s hands.@n", True, ch, obj, None, act_target(act_to.room))
        ch.improve_skill(Skill.APPRAISE, 1)
        # what's said of it instead, either side of its name, and how ch looks
        before, after, look = "", "", ""  # after: none, if it is looked at as usual
        if ch.skill(Skill.APPRAISE) < axion_dice(g, -10):
            before = "You fail to perceive the worth of "
            after = ".."
            look = "@c$n@w looks stumped about $p.@n"
        elif has_flag(obj, ExtraFlag.BROKEN):
            after = " is broken!"
            look = "@c$n@w looks at $p and frowns.@n"
        elif has_flag(obj, ExtraFlag.FORGED):
            after = " is fake and worthless!"
            look = "@c$n@w looks at $p with an angry face.@n"
        if after:
            ch.send("{}{}{}\r\n", before, obj.short_description, after)
            act(g, look, True, ch, obj, None, act_target(act_to.room))
            ch.wait = PULSE_2SEC
            return

        weapon = obj.type_flag == ITEM_WEAPON
        displevel = 20 if weapon and has_flag(obj, ExtraFlag.CUSTOM) else obj.level
        ch.send("{} is worth: {}\r\nMin Lvl: {:d}\r\n", obj.short_description, add_commas(obj.cost), displevel)
        if weapon:
            line = next((line for flag, line in _WEAPON_LEVELS if has_flag(obj, flag)), None)
            if line is not None:
                ch.send(line)
        ch.send("Size: {}\r\n", size_names[obj.size])
        slots = _token_slots(obj)
        if slots:
            ch.send(slots)
        ch.send("Bonuses:")
        act(
            g,
            "@c$n@w looks at $p and nods, a satisfied look on $s face.@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        _appraise_bonuses(g, ch, obj)
        ch.wait = PULSE_2SEC


class CmdDisguise(Command):
    names = (Name("disguise", "disguis"),)

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            ch.send("You forgot your disguise off in mobland.\r\n")
            return
        if has_flag(ch, PlayerFlag.DISGUISED):
            ch.send("You stop disguising yourself.\r\n")
            set_flag(ch, PlayerFlag.DISGUISED, False)
            act(g, "@C$n @wpulls off $s disguise and reveals $mself!", True, ch, None, None, act_target(act_to.room))
            return
        if not ch.knows_skill(Skill.DISGUISE):
            return
        if ch.worn[WEAR_HEAD] is None:
            ch.send("You can't disguise your identity without anything on your head.\r\n")
            return
        if ch.current_stamina() < ch.current_stamina() // 50:  # quirk: never so, as it's measured against itself
            ch.send("You are too tired to try that right now.\r\n")
            return
        if ch.skill(Skill.DISGUISE) > axion_dice(g, -10):
            ch.send("You managed to disguise yourself with some skilled manipulation of your headwear.\r\n")
            act(
                g,
                "@C$n @wmanages to disguise $mself with some skilled manipulation of $s headwear.",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            set_flag(ch, PlayerFlag.DISGUISED, True)
            return
        ch.send("You finish attempting to disguise yourself, but realize you failed and need to try again.\r\n")
        act(
            g,
            "@C$n @wattempts and fails to disguise $mself properly and must try again.",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.lose_stamina(ch.maximum_stamina() // 50, 0)


def _use_supply(g: GameWorld, ch: Character, item: Object) -> None:
    """use (medical supplies): each of these does its own thing; anything else isn't to be used"""
    match raw_or_none(obj_get_vnum(g, item)):
        case 381:  # stamina injector
            if ch.current_stamina() >= ch.maximum_stamina():
                ch.send("Your stamina is full.\r\n")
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
            if ch.skill(Skill.FIRST_AID) > 0:
                ch.send(
                    "@CYour skill in First Aid has helped increase the use of the injector. You gain more stamina as a result.@n\r\n"
                )
                ch.gain_stamina(int(ch.maximum_stamina() * 0.25), True)
            else:
                ch.gain_stamina(int(ch.maximum_stamina() * 0.1), True)
            item.extract()
        case 382:  # burn salve
            if not has_flag(ch, AffFlag.BURNED):
                ch.send("You are not burned.\r\n")
                return
            act(g, "@WYou gently apply the salve to your burns.@n", True, ch, item, None, act_target(act_to.actor))
            act(g, "@C$n@W gently applies a burn salve to $s burns.@n", True, ch, item, None, act_target(act_to.room))
            set_flag(ch, AffFlag.BURNED, False)
            item.extract()
        case 383:  # antitoxin
            if not has_flag(ch, AffFlag.POISON):
                ch.send("You are not poisoned.\r\n")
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
            ch.remove_empty_affects_setting(AffFlag.POISON)
            item.extract()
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
            if has_flag(ch, AffFlag.BLIND):
                act(g, "@WYour eyesight has returned!@n", True, ch, item, None, act_target(act_to.actor))
                act(g, "@C$n@W eyesight seems to have returned.@n", True, ch, item, None, act_target(act_to.room))
                ch.remove_empty_affects_setting(AffFlag.BLIND)
            refreshed = True
            if float(ch.current_power_level()) <= ch.effective_maximum_power_level() * 0.99:
                ch.gain_health(
                    large_rand(
                        g,
                        int(ch.effective_maximum_power_level() * 0.08),
                        int(ch.effective_maximum_power_level() * 0.16),
                    ),
                    True,
                )
            elif (
                float(ch.current_ki()) <= ch.effective_maximum_power_level() * 0.99
            ):  # quirk: ki measured against powerlevel
                ch.gain_ki(large_rand(g, int(ch.maximum_ki() * 0.08), int(ch.maximum_ki() * 0.16)), True)
            elif float(ch.current_stamina()) <= ch.maximum_stamina() * 0.99:
                ch.gain_stamina(large_rand(g, int(ch.maximum_stamina() * 0.08), int(ch.maximum_stamina() * 0.16)), True)
            else:
                refreshed = False
            if refreshed:
                ch.send("@CYou feel refreshed!\r\n")
            item.extract()
        case _:
            ch.send("That is not something you can apparently use.\r\n")


class UseBase(Command):
    """Use, or swallow, something carried. What isn't refused here works its magic."""

    def execute(self) -> None:
        g, ch = self.g, self.ch
        arg, rest = take_word(self.args)
        buf = skip_spaces(rest)

        if not arg:
            ch.send("What do you want to {}?\r\n", self.name)
            return
        t = search_target(arg)
        mag_item = get_obj_in_list_vis(g, ch, t, ch.carrying)
        arg = t.name  # the finder took off any "2."
        if mag_item is None:
            ch.send("You don't seem to have {} {}.\r\n", AN(arg), arg)
            return
        self.use(mag_item, buf)

    def use(self, item: Object, rest: str) -> None:
        raise NotImplementedError


class CmdUse(UseBase):
    names = ("use",)
    min_position = POS_SITTING
    min_level = 1

    def use(self, item: Object, rest: str) -> None:
        if self.ch.race is Race.ANDROID:
            self.ch.send("You are not biological enough to use these, Tincan.\r\n")
            return
        _use_supply(self.g, self.ch, item)


class CmdSwallow(UseBase):
    names = (Name("swallow", "swall"),)
    min_position = POS_RESTING

    def use(self, item: Object, rest: str) -> None:
        ch = self.ch
        refusal = ""
        if item.type_flag != ITEM_POTION:
            refusal = "You can only swallow beans.\r\n"
        elif ch.race is Race.ANDROID:
            refusal = "You can't swallow beans, you are an android.\r\n"
        elif has_flag(item, ExtraFlag.FORGED):
            refusal = "You can't swallow that, it is fake!\r\n"
        elif has_flag(item, ExtraFlag.BROKEN):
            refusal = "You can't swallow that, it is broken!\r\n"
        if refusal:
            ch.send(refusal)
            return
        mag_objectmagic(self.g, ch, item, rest)


class CmdWimpy(Command):
    """Sets the powerlevel below which they flee"""

    names = ("wimpy",)

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_arg(argument)

        if not arg:
            if ch.wimp_level:
                ch.send("Your current wimp level is {:d} powerlevel.\r\n", ch.wimp_level)
            else:
                ch.send("At the moment, you're not a wimp.  (sure, sure...)\r\n")
            return
        if not is_digit(arg[0]):
            ch.send("Specify a value.  (0 to disable)\r\n")
            return
        # 'wimp_level' is a player_special. -gg 2/25/98
        if ch.is_npc():
            return
        value_lev = parse_int(arg)
        if value_lev == 0:
            ch.send("Okay, you'll now tough out fights to the bitter end.\r\n")
            ch.wimp_level = 0
        elif value_lev < 0:
            ch.send("Heh, heh, heh.. we are jolly funny today, eh?\r\n")
        elif value_lev > ch.effective_maximum_power_level():
            ch.send("That doesn't make much sense, now does it?\r\n")
        elif value_lev > ch.effective_maximum_power_level() * 0.5:
            ch.send("You can't set your wimp level above half your powerlevel.\r\n")
        else:
            ch.send("Okay, you'll wimp out if you drop below {:d} powerlevel.\r\n", value_lev)
            ch.wimp_level = value_lev


def _comparable_worth(obj: Object) -> int:
    """What compare goes by, for the kinds of things it can compare"""
    if obj.type_flag == ITEM_ARMOR:
        return obj.value[VAL_ARMOR_APPLYAC]
    return (1 + obj.value[VAL_WEAPON_DAMSIZE]) * obj.value[VAL_WEAPON_DAMDICE]


class CmdCompare(Command):
    names = (Name("compare", "comp"),)
    priority = 20
    min_position = POS_RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg1, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not arg1 or not arg2:
            ch.send("Compare what to what?\n\r")
            return
        o1, _, obj1 = generic_find(g, arg1, FindFlag.OBJ_INV | FindFlag.OBJ_EQUIP, ch)
        o2, _, obj2 = generic_find(g, arg2, FindFlag.OBJ_INV | FindFlag.OBJ_EQUIP, ch)
        if o1 is None or o2 is None:
            ch.send("You do not have that item.\r\n")
            return
        obj1, obj2 = nn(obj1), nn(obj2)
        if obj1 is obj2:
            msg = "You compare $p to itself.  It looks about the same."
        elif obj1.type_flag != obj2.type_flag or obj1.type_flag not in (ITEM_ARMOR, ITEM_WEAPON):
            msg = "You can't compare $p and $P."
        else:
            value1, value2 = _comparable_worth(obj1), _comparable_worth(obj2)
            if value1 == value2:
                msg = "$p and $P look about the same."
            else:
                msg = "$p looks better than $P." if value1 > value2 else "$p looks worse than $P."
        act(g, msg, False, ch, obj1, obj2, act_target(act_to.actor))


class CmdBreak(Command):
    names = ("break",)
    priority = 10
    min_position = POS_STANDING
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not arg:
            ch.send("Usually you break SOMETHING.\r\n")
            return
        found, _, obj = generic_find(g, arg, FindFlag.OBJ_INV | FindFlag.OBJ_EQUIP, ch)
        if found is None or obj is None:
            ch.send("Can't seem to find what you want to break!\r\n")
            return
        if has_flag(obj, ExtraFlag.BROKEN):
            ch.send("Seems like it's already broken!\r\n")
            return
        ch.send("You ruin {}.\r\n", obj.short_description)
        act(g, "$n ruins $p.", False, ch, obj, None, act_target(act_to.room))
        obj.value[VAL_ALL_HEALTH] = 0
        toggle_flag(obj, ExtraFlag.BROKEN)


def _unfixable(obj: Object) -> str:
    """Why obj can't be fixed, if it can't"""
    if obj.value[VAL_ALL_HEALTH] >= 100:
        return "But it isn't even damaged!\r\n"
    if has_flag(obj, ExtraFlag.FORGED):
        return "That is fake, why bother fixing it?\r\n"
    if obj.value[VAL_ALL_MATERIAL] in (MATERIAL_ORGANIC, MATERIAL_FOOD, MATERIAL_PAPER, MATERIAL_LIQUID):
        return "You can't repair that.\r\n"
    return ""


def _fix_thing(g: GameWorld, ch: Character, obj: Object, kit: Object) -> None:
    """fix (obj), with a repair kit"""
    if ch.skill(Skill.FIX) < axion_dice(g, 0):
        act(g, "You try to repair $p but screw up..", True, ch, obj, None, act_target(act_to.actor))
        act(g, "$n tries to repair $p but screws up..", True, ch, obj, None, act_target(act_to.room))
        kit.extract()
        ch.improve_skill(Skill.FIX, 1)
        ch.wait = PULSE_2SEC
        return
    if obj.value[VAL_ALL_HEALTH] + ch.skill(Skill.FIX) < 100:
        ch.send("You repair {} a bit.\r\n", obj.short_description)
        act(g, "$n repairs $p a bit.", False, ch, obj, None, act_target(act_to.room))
        obj.value[VAL_ALL_HEALTH] = obj.value[VAL_ALL_HEALTH] + ch.skill(Skill.FIX)
    else:
        ch.send("You repair {} completely.\r\n", obj.short_description)
        act(g, "$n repairs $p completely.", False, ch, obj, None, act_target(act_to.room))
        obj.value[VAL_ALL_HEALTH] = 100
    set_flag(obj, ExtraFlag.BROKEN, False)
    # Something not carried teaches a little, once, until a lucky fix makes it teach again
    if (
        obj.carried_by is None
        and not has_flag(ch, PlayerFlag.REPLEARN)
        and (level_exp(ch, ch.total_level() + 1) - ch.exp > 0 or ch.total_level() >= 100)
    ):
        gain = int((level_exp(ch, ch.total_level() + 1) * 0.0003) * ch.skill(Skill.FIX))
        ch.send("@mYou've learned a bit from repairing it. @D[@gEXP@W: @G+{}@D]@n\r\n", add_commas(gain))
        set_flag(ch, PlayerFlag.REPLEARN, True)
        gain_exp(g, ch, gain)
    elif rand_number(g, 2, 12) >= 10 and has_flag(ch, PlayerFlag.REPLEARN):
        set_flag(ch, PlayerFlag.REPLEARN, False)
        ch.send("@mYou think you might be on to something...@n\r\n")
    ch.improve_skill(Skill.FIX, 1)
    kit.extract()
    ch.wait = PULSE_2SEC


def _fix_self(g: GameWorld, ch: Character, kit: Object) -> None:
    """fix self, an android's body, with a repair kit"""
    if ch.current_power_level() >= ch.effective_maximum_power_level():
        ch.send("Your body is already in peak condition.\r\n")
        return
    if ch.skill(Skill.FIX) < axion_dice(g, 0):
        act(g, "You try to repair your body but screw up..", True, ch, None, None, act_target(act_to.actor))
        act(g, "$n tries to repair $s body but screws up..", True, ch, None, None, act_target(act_to.room))
        kit.extract()
        ch.improve_skill(Skill.FIX, 1)
        ch.wait = PULSE_5SEC
        return
    act(g, "You use the repair kit to fix part of your body...", True, ch, None, None, act_target(act_to.actor))
    act(g, "$n works on their body with a repair kit.", True, ch, None, None, act_target(act_to.room))
    add = int((ch.effective_maximum_power_level() * 0.005 + 10) * ch.skill(Skill.FIX))
    kit.extract()
    if ch.gain_health(add, True) == ch.effective_maximum_power_level():
        ch.send("Your body has been totally repaired.\r\n")
    else:
        ch.send("Your body still needs some work done to it.\r\n")
    ch.wait = PULSE_5SEC


class CmdFix(Command):
    names = ("fix",)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.knows_skill(Skill.FIX):
            return
        if not arg:
            ch.send("Usually you fix SOMETHING.\r\n")
            return
        self = str_eq_nocase("self", arg)
        if self and ch.race is not Race.ANDROID:
            ch.send("Only androids can fix their bodies with repair kits.\r\n")
            return
        obj: Object | None = None
        if not self:
            found, _, obj = generic_find(g, arg, FindFlag.OBJ_INV | FindFlag.OBJ_EQUIP | FindFlag.OBJ_ROOM, ch)
            if found is None or obj is None:
                ch.send("Can't seem to find what you want to fix!\r\n")
                return
            why = _unfixable(obj)
            if why:
                ch.send(why)
                return
        # custom gear takes an orb
        custom = obj is not None and obj_get_vnum(g, obj) in (obj_vnum(20099), obj_vnum(20098))
        kit = _usable_kit(g, ch, obj_vnum(13593 if custom else 48))
        if kit is None:
            ch.send(
                "You do not even have a Nano-tech Repair Orb.\r\n"
                if custom
                else "You do not even have a repair kit.\r\n"
            )
            return
        if self:
            _fix_self(g, ch, kit)
        else:
            _fix_thing(g, ch, nn(obj), kit)
