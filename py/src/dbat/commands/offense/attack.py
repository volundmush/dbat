"""Weapon attacks, as libs/dbat/src/commands/offense/attack.cpp: attack, and the off hand's follow-up.

Each kind of weapon (by its damage type) is a weapon_style: the skill it uses, what each hit says, and what it does
besides (a slash cuts limbs, a dagger backstabs, a club tires). attack is a blow with the main hand, or the off hand if
that's all there is; a second weapon then may follow up with a blow of its own, off_hand_attack(), which has its own
costs and wording."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.combat.kinds import AttackKind, DamageSort, HitSpot
from dbat.commands.base import Command
from dbat.consts import (
    AffFlag,
    AttackType,
    BonusTrait,
    ExtraFlag,
    FightPreference,
    ItemType,
    Limb,
    MobFlag,
    PlayerFlag,
    Position,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    handle_speed,
)
from dbat.entities.flags import has_flag
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.systems.combat import (
    backstab,
    boom_headshot,
    calc_critical,
    check_def,
    club_stamina,
    cut_limb,
    dam_eq_loc,
    damage_weapon,
    damtype,
    gun_dam,
    handle_cooldown,
    handle_defender,
    handle_defense,
    handle_disarm,
    handle_multihit,
    hurt,
    roll_accuracy,
    roll_hitloc,
)
from dbat.systems.guild import slot_count
from dbat.systems.techniques import tech_handle_posmodifier, tech_handle_targeting, tech_handle_zanzoken
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number

__all__ = ["CmdAttack"]


@dataclass(slots=True, eq=False)
class weapon_shot:
    """A blow being struck, as the styles' hooks see it"""

    g: GameWorld
    ch: Character
    vict: Character
    style: weapon_style
    main: bool  # the main blow, not the off hand's follow-up
    skill: int  # init_skill()'s roll
    wlvl: int  # the weapon's level, 0 to 5
    stcost: int  # the stamina it costs
    dmg: int = 0
    hitspot: int = 0  # 1 the stomach (or chest), 2 an arm, 3 a leg, 4 the face, 5 the chest (or stomach)
    beforepl: int = 0  # the victim's PL before it


@dataclass(slots=True, frozen=True, eq=False)
class weapon_style:
    skill: Skill
    gun: bool  # it costs zenni, not stamina, and can't be disarmed by a parry
    main_hits: tuple[act_msgs, ...]  # to_char, to_vict and to_room, by hit spot
    off_hits: tuple[act_msgs, ...]  # quirk: the follow-up's own wording
    # each may be None
    face_mastery: Callable[[weapon_shot], bool] | None = None  # a hit to the face is a critical one better
    before_hit: Callable[[weapon_shot], bool] | None = None  # true if that was the blow
    after_hit: Callable[[weapon_shot], None] | None = None


# What each says of a hit (generated from the old code, typos and all)
SLASHING = (
    act_msgs(
        "@WYou slash @C$N@W across the stomach!@n",
        "@c$n@W slashes you across the stomach!@n",
        "@c$n@W slashes @C$N@W across the stomach!@n",
        True,
    ),
    act_msgs(
        "@WYou slash @C$N@W across the arm!@n",
        "@c$n@W slashes you across the arm!@n",
        "@c$n@W slashes @C$N@W across the arm!@n",
        True,
    ),
    act_msgs(
        "@WYou slash @C$N@W across the leg!@n",
        "@c$n@W slashes you across the leg!@n",
        "@c$n@W slashes @C$N@W across the leg!@n",
        True,
    ),
    act_msgs(
        "@WYou slash @C$N@W across the face!@n",
        "@c$n@W slashes you across the face!@n",
        "@c$n@W slashes @C$N@W across the face!@n",
        True,
    ),
    act_msgs(
        "@WYou slash @C$N@W across the chest!@n",
        "@c$n@W slashes you across the chest!@n",
        "@c$n@W slashes @C$N@W across the chest!@n",
        True,
    ),
)
PIERCING_MAIN = (
    act_msgs(
        "@WYou pierce @C$N's@W stomach!@n", "@c$n@W pierces your stomach!@n", "@c$n@W pierces @C$N's@W stomach!@n", True
    ),
    act_msgs("@WYou pierce @C$N's@W arm!@n", "@c$n@W pierces your arm!@n", "@c$n@W pierces @C$N's@W arm!@n", True),
    act_msgs("@WYou pierce @C$N's@W leg!@n", "@c$n@W pierces your leg!@n", "@c$n@W pierces @C$N's@W leg!@n", True),
    act_msgs("@WYou pierce @C$N's@W face!@n", "@c$n@W pierces your face!@n", "@c$n@W pierces @C$N's@W face!@n", True),
    act_msgs(
        "@WYou pierce @C$N's@W chest!@n", "@c$n@W pierces your chest!@n", "@c$n@W pierces @C$N's@W chest!@n", True
    ),
)
PIERCING_OFF = (
    act_msgs(
        "@WYou pierce @C$N's@W stomach!@n", "@c$n@W pierces your stomach!@n", "@c$n@W pierces @C$N's@W stomach!@n", True
    ),
    act_msgs("@WYou pierce @C$N's@W arm!@n", "@c$n@W pierces your arm!@n", "@c$n@W pierces @C$N'@W arm!@n", True),
    act_msgs("@WYou pierce @C$N's@W leg!@n", "@c$n@W pierces your leg!@n", "@c$n@W pierces @C$N's@W leg!@n", True),
    act_msgs("@WYou pierce @C$N's@W face!@n", "@c$n@W pierces your face!@n", "@c$n@W pierces @C$N's@W face!@n", True),
    act_msgs(
        "@WYou pierce @C$N's@W chest!@n", "@c$n@W pierces your chest!@n", "@c$n@W pierces @C$N's@W chest!@n", True
    ),
)
CRUSHING_MAIN = (
    act_msgs("@WYou crush @C$N's@W chest!@n", "@c$n@W crushes your chest!@n", "@c$n@W crushes @C$N's@W chest@n", True),
    act_msgs("@WYou crush @C$N's@W arm!@n", "@c$n@W crushes your arm!@n", "@c$n@W crushes @C$N's@W arm!@n", True),
    act_msgs("@WYou crush @C$N's@W leg!@n", "@c$n@W crushes your leg!@n", "@c$n@W crushes @C$N's@W leg!@n", True),
    act_msgs(
        "@WYou crush @C$N@W in the face!@n",
        "@c$n@W crushes you in the face!@n",
        "@c$n@W crushes @C$N@W in the face!@n",
        True,
    ),
    act_msgs(
        "@WYou crush @C$N's@W stomach!@n", "@c$n@W crushes your stomach!@n", "@c$n@W crushes @C$N's@W stomach@n", True
    ),
)
CRUSHING_OFF = (
    act_msgs(
        "@WYou crush @C$N's@W stomach!@n", "@c$n@W crushes your stomach!@n", "@c$n@W crushes @C$N's@W stomach!@n", True
    ),
    act_msgs("@WYou crush @C$N's@W arm!@n", "@c$n@W crushes your arm!@n", "@c$n@W crushes @C$N's@W arm!@n", True),
    act_msgs("@WYou crush @C$N's@W leg!@n", "@c$n@W crushes your leg!@n", "@c$n@W crushes @C$N's@W leg!@n", True),
    act_msgs("@WYou crush @C$N's@W face!@n", "@c$n@W crushes your face!@n", "@c$n@W crushes @C$N'@W face!@n", True),
    act_msgs("@WYou crush @C$N's@W chest!@n", "@c$n@W crushes your chest!@n", "@c$n@W crushes @C$N's@W chest!@n", True),
)
STABBING_MAIN = (
    act_msgs("@WYou stab @C$N's@W chest!@n", "@c$n@W stabs your chest!@n", "@c$n@W stabs @C$N's@W chest!@n", True),
    act_msgs("@WYou stab @C$N's@W arm!@n", "@c$n@W stabs your arm!@n", "@c$n@W stabs @C$N's@W arm!@n", True),
    act_msgs("@WYou stab @C$N's@W leg!@n", "@c$n@W stabs your leg!@n", "@c$n@W stabs @C$N's@W leg!@n", True),
    act_msgs(
        "@WYou stab @C$N@W in the face!@n",
        "@c$n@W stabs you in the face!@n",
        "@c$n@W stabs @C$N@W in the face!@n",
        True,
    ),
    act_msgs("@WYou stab @C$N's@W stomach!@n", "@c$n@W stabs your stomach!@n", "@c$n@W stabs @C$N's@W stomach@n", True),
)
STABBING_OFF = (
    act_msgs(
        "@WYou stab @C$N's@W stomach!@n", "@c$n@W stabs your stomach!@n", "@c$n@W stabs @C$N's@W stomach!@n", True
    ),
    act_msgs("@WYou stab @C$N's@W arm!@n", "@c$n@W stabs your arm!@n", "@c$n@W stabs @C$N's@W arm!@n", True),
    act_msgs("@WYou stab @C$N's@W leg!@n", "@c$n@W stabs your leg!@n", "@c$n@W stabs @C$N's@W leg!@n", True),
    act_msgs("@WYou stab @C$N's@W face!@n", "@c$n@W stabs your face!@n", "@c$n@W stabs @C$N'@W face!@n", True),
    act_msgs("@WYou stab @C$N's@W chest!@n", "@c$n@W stabs your chest!@n", "@c$n@W stabs @C$N's@W chest!@n", True),
)
SHOOTING_MAIN = (
    act_msgs("@WYou blast @C$N's@W chest!@n", "@c$n@W blasts your chest!@n", "@c$n@W blasts @C$N's@W chest!@n", True),
    act_msgs("@WYou blast @C$N's@W arm!@n", "@c$n@W blasts your arm!@n", "@c$n@W blasts @C$N's@W arm!@n", True),
    act_msgs("@WYou blast @C$N's@W leg!@n", "@c$n@W blasts your leg!@n", "@c$n@W blasts @C$N's@W leg!@n", True),
    act_msgs(
        "@WYou blast @C$N@W in the face!@n",
        "@c$n@W blasts you in the face!@n",
        "@c$n@W blasts @C$N@W in the face!@n",
        True,
    ),
    act_msgs(
        "@WYou blast @C$N's@W stomach!@n", "@c$n@W blasts your stomach!@n", "@c$n@W blasts @C$N's@W stomach@n", True
    ),
)
SHOOTING_OFF = (
    act_msgs(
        "@WYou blast @C$N's@W stomach!@n", "@c$n@W blasts your stomach!@n", "@c$n@W blasts @C$N's@W stomach!@n", True
    ),
    act_msgs("@WYou blast @C$N's@W arm!@n", "@c$n@W blasts your arm!@n", "@c$n@W blasts @C$N's@W arm!@n", True),
    act_msgs("@WYou blast @C$N's@W leg!@n", "@c$n@W blasts your leg!@n", "@c$n@W blasts @C$N's@W leg!@n", True),
    act_msgs("@WYou blast @C$N's@W face!@n", "@c$n@W blasts your face!@n", "@c$n@W blasts @C$N'@W face!@n", True),
    act_msgs("@WYou blast @C$N's@W chest!@n", "@c$n@W blasts your chest!@n", "@c$n@W blasts @C$N's@W chest!@n", True),
)
BRAWLING_MAIN = (
    act_msgs("@WYou whack @C$N's@W chest!@n", "@c$n@W whacks your chest!@n", "@c$n@W whacks @C$N's@W chest!@n", True),
    act_msgs("@WYou whack @C$N's@W arm!@n", "@c$n@W whacks your arm!@n", "@c$n@W whacks @C$N's@W arm!@n", True),
    act_msgs("@WYou whack @C$N's@W leg!@n", "@c$n@W whacks your leg!@n", "@c$n@W whacks @C$N's@W leg!@n", True),
    act_msgs(
        "@WYou whack @C$N@W in the face!@n",
        "@c$n@W whacks you in the face!@n",
        "@c$n@W whacks @C$N@W in the face!@n",
        True,
    ),
    act_msgs(
        "@WYou whack @C$N's@W stomach!@n", "@c$n@W whacks your stomach!@n", "@c$n@W whacks @C$N's@W stomach@n", True
    ),
)
BRAWLING_OFF = (
    act_msgs(
        "@WYou whack @C$N's@W stomach!@n", "@c$n@W whacks your stomach!@n", "@c$n@W whacks @C$N's@W stomach!@n", True
    ),
    act_msgs("@WYou whack @C$N's@W arm!@n", "@c$n@W whacks your arm!@n", "@c$n@W whacks @C$N's@W arm!@n", True),
    act_msgs("@WYou whack @C$N's@W leg!@n", "@c$n@W whacks your leg!@n", "@c$n@W whacks @C$N's@W leg!@n", True),
    act_msgs("@WYou whack @C$N's@W face!@n", "@c$n@W whacks your face!@n", "@c$n@W whacks @C$N'@W face!@n", True),
    act_msgs("@WYou whack @C$N's@W chest!@n", "@c$n@W whacks your chest!@n", "@c$n@W whacks @C$N's@W chest!@n", True),
)


def _off_hand_follows(g: GameWorld, ch: Character, vict: Character | None) -> None:
    """A second weapon follows up a blow, as often as dual wielding allows"""
    if (
        vict is not None and vict.current_power_level() > 1 and axion_dice(g, 0) < ch.skill(Skill.DUAL_WIELD)
        and ch.equipment[WearSlot.WIELD] is not None and ch.equipment[WearSlot.OFFHAND] is not None
    ):  # fmt: skip
        _off_hand_attack(g, ch)


def _slash_face_mastery(s: weapon_shot) -> bool:
    return s.main and not s.ch.is_npc() and has_flag(s.ch, PlayerFlag.THANDW) and s.ch.skill_base(Skill.TWOHAND) >= 100


def _brawl_face_mastery(s: weapon_shot) -> bool:
    return s.ch.skill(Skill.BRAWL) >= 100


def _slash_cuts(s: weapon_shot) -> None:
    """A slash that takes enough off may take a limb with it"""
    if s.beforepl - s.vict.current_power_level() >= s.vict.effective_maximum_power_level() * 0.025:
        cut_limb(s.g, s.ch, s.vict, s.wlvl, s.hitspot)


def _pierce_first(s: weapon_shot) -> bool:
    """The main blow may be a backstab, when not yet fighting; or a dagger finds its mark by dexterity"""
    if s.main and s.ch.fighting is None and backstab(s.g, s.ch, s.vict, s.wlvl, s.dmg):
        _off_hand_follows(s.g, s.ch, s.vict)
        s.ch.pay_points(0, s.stcost)
        return True
    s.dmg = int(s.dmg + (s.dmg * 0.01) * (s.ch.aff_abils.dex * 0.5))
    return False


def _club_tires(s: weapon_shot) -> None:
    club_stamina(s.g, s.ch, s.vict, s.wlvl, s.dmg)


# By damage type, as in STYLE_DAMTYPES, and then anything else
_SLASH_STYLE, _PIERCE_STYLE, _CRUSH_STYLE, _STAB_STYLE, _GUN_STYLE, _BRAWL_STYLE = range(6)
STYLE_DAMTYPES = (AttackType.SLASH, AttackType.PIERCE, AttackType.CRUSH, AttackType.STAB, AttackType.BLAST)
WEAPON_STYLES = (
    weapon_style(Skill.SWORD, False, SLASHING, SLASHING, _slash_face_mastery, None, _slash_cuts),
    weapon_style(Skill.DAGGER, False, PIERCING_MAIN, PIERCING_OFF, None, _pierce_first, None),
    weapon_style(Skill.CLUB, False, CRUSHING_MAIN, CRUSHING_OFF, None, None, _club_tires),
    weapon_style(Skill.SPEAR, False, STABBING_MAIN, STABBING_OFF),
    weapon_style(Skill.GUN, True, SHOOTING_MAIN, SHOOTING_OFF),
    weapon_style(Skill.BRAWL, False, BRAWLING_MAIN, BRAWLING_OFF, _brawl_face_mastery),
)


def _style_of(weapon: Object) -> weapon_style:
    damtype = weapon.attack_type()
    return WEAPON_STYLES[STYLE_DAMTYPES.index(damtype) if damtype in STYLE_DAMTYPES else len(STYLE_DAMTYPES)]


def _is_style(s: weapon_shot, style: int) -> bool:
    return s.style is WEAPON_STYLES[style]


def _take_up(g: GameWorld, ch: Character, style: weapon_style) -> int:
    """Taking up the weapon rolls its skill, and practises it"""
    skill = ch.skill_for_attempt(style.skill)
    ch.improve_skill(style.skill, 1)
    return skill


LEVEL_FLAGS = (ExtraFlag.WEAPLVL1, ExtraFlag.WEAPLVL2, ExtraFlag.WEAPLVL3, ExtraFlag.WEAPLVL4, ExtraFlag.WEAPLVL5)
LEVEL_SHARE = (0.05, 0.1, 0.2, 0.3, 0.5)  # the damage a weapon's level adds
GUN_COSTS = (0, 0, 2, 4, 6, 12)  # zenni a shot, by the gun's level
SPEAR_REACH = (0.04, 0.08, 0.12, 0.2, 0.25)  # a spear's level adds this, two-handed


def _weapon_level(weapon: Object) -> int:
    for i in range(5):
        if has_flag(weapon, LEVEL_FLAGS[i]):
            return i + 1
    return 0


WEAPON_PARRIED = act_msgs(
    "@C$N@W intercepts and parries your attack with $S own!@n",
    "@WYou intercept and parry @C$n's@W attack with one of your own!@n",
    "@C$N@W intercepts and parries @c$n's@W attack with one of $S own!@n",
    True,
)
WEAPON_BLOCKED = act_msgs(
    "@C$N@W moves quickly and blocks your attack!@n",
    "@WYou move quickly and block @C$n's@W attack!@n",
    "@C$N@W moves quickly and blocks @c$n's@W attack!@n",
    True,
)
WEAPON_DODGED = act_msgs(
    "@C$N@W manages to dodge your attack!@n",
    "@WYou dodge @C$n's@W attack!@n",
    "@C$N@W manages to dodge @c$n's@W attack!@n",
    True,
)
WEAPON_MISSED = act_msgs(
    "@WYou can't believe it but your attack misses!@n",
    "@C$n@W moves to attack you, but misses!@n",
    "@c$n@W moves to attack @C$N@W, but somehow misses!@n",
    True,
)


def _weapon_defended(s: weapon_shot, prob: int, perc: int, pry: int, blk: int, dge: int) -> bool:
    """It misses, or the victim parries, blocks or dodges it (unless too tired to), and is paid for: or it lands
    (false)"""
    g = s.g
    ch = s.ch
    vict = s.vict
    pays = not s.style.gun

    if prob >= perc - 20:
        return False
    if vict.current_stamina() > 0:
        if pry > rand_number(g, 1, 140) and (not vict.is_npc() or not has_flag(vict, MobFlag.DUMMY)):
            act_triple(g, WEAPON_PARRIED, ch, None, vict)
            if not s.style.gun:
                handle_disarm(g, ch, vict)
            vict.improve_skill(Skill.PARRY, 0)
            if pays:
                ch.pay_points(0, s.stcost)
            vict.pay_points(0, vict.effective_maximum_power_level() // 500)
            dmg = damtype(g, vict, AttackKind.COUNTER, s.skill, 0)
            dmg = int(dmg * calc_critical(g, ch, 1))
            hurt(g, 0, 0, vict, ch, None, dmg, DamageSort.COUNTER)
            return True
        if blk > axion_dice(g, 10):
            act_triple(g, WEAPON_BLOCKED, ch, None, vict)
            vict.improve_skill(Skill.BLOCK, 0)
            if pays:
                ch.pay_points(0, s.stcost)
            vict.pay_points(0, vict.effective_maximum_power_level() // 500)
            dmg = damtype(g, ch, AttackKind.WEAPON, s.skill, 0) // 4
            hurt(g, 0, 0, ch, vict, None, dmg, DamageSort.PHYSICAL)
            return True
        if dge > axion_dice(g, 10):
            act_triple(g, WEAPON_DODGED, ch, None, vict)
            vict.improve_skill(Skill.DODGE, 0)
            if pays:
                ch.pay_points(0, s.stcost)
            hurt(g, 0, 0, ch, vict, None, 0, DamageSort.PHYSICAL)
            return True
    act_triple(g, WEAPON_MISSED, ch, None, vict)
    if pays:
        ch.pay_points(0, s.stcost // 3)
    hurt(g, 0, 0, ch, vict, None, 0, DamageSort.PHYSICAL)
    return True


def _weapon_bonuses(s: weapon_shot) -> None:
    """What the weapon's level, the brawler's skill and a Konatsu's way with a sword add"""
    if s.wlvl:
        s.dmg = int(s.dmg + s.dmg * LEVEL_SHARE[s.wlvl - 1])
    if _is_style(s, _BRAWL_STYLE):
        if s.ch.skill(Skill.BRAWL) >= 100:
            s.dmg = int(s.dmg + s.dmg * 0.5)
            s.wlvl = 5
        elif s.ch.skill(Skill.BRAWL) >= 50:
            s.dmg = int(s.dmg + s.dmg * 0.2)
            s.wlvl = 3
    if _is_style(s, _SLASH_STYLE) and s.ch.race is Race.KONATSU:
        s.dmg = int(s.dmg + s.dmg * 0.25)


def _spear_skill(s: weapon_shot) -> None:
    """quirk: a spear's skill adds less at 100 than at 50"""
    if not _is_style(s, _STAB_STYLE):
        return
    if s.skill >= 100:
        s.dmg = int(s.dmg + s.dmg * 0.04)
    elif s.skill >= 50:
        s.dmg = int(s.dmg + s.dmg * 0.1)


# Where roll_hitloc()'s 1 (the stomach) to 5 (a leg) lands, as a hit spot: quirk: the off hand's arm and leg hits land
# on the chest, and a soft fist's critical on the body is only the main blow's
MAIN_SPOTS = (1, 4, 5, 2, 3)
OFF_SPOTS = (1, 4, 5, 5, 5)


def _aim(s: weapon_shot, roll: int) -> None:
    if s.ch.has_bonus(BonusTrait.SOFT) and (roll == 1 or (s.main and roll == 3)):
        s.dmg = int(s.dmg * calc_critical(s.g, s.ch, 2))
    s.hitspot = (MAIN_SPOTS if s.main else OFF_SPOTS)[roll - 1]


EQ_BY_SPOT = (HitSpot.BODY, HitSpot.ARM, HitSpot.LEG, HitSpot.HEAD, HitSpot.BODY)


def _weapon_lands(s: weapon_shot) -> bool:
    """It lands where aimed: false if it was something else (a backstab)"""
    if s.style.before_hit is not None and s.style.before_hit(s):
        return False
    act_triple(s.g, (s.style.main_hits if s.main else s.style.off_hits)[s.hitspot - 1], s.ch, None, s.vict)
    if s.hitspot in (2, 3):
        s.dmg = int(s.dmg * calc_critical(s.g, s.ch, 1))
    elif s.hitspot == 4:
        if s.style.face_mastery is not None and s.style.face_mastery(s):
            mult = calc_critical(s.g, s.ch, 0)
            mult += 1.0
            s.dmg = int(s.dmg * mult)
        else:
            s.dmg = int(s.dmg * calc_critical(s.g, s.ch, 0))
    hurt(s.g, 0, 0, s.ch, s.vict, None, s.dmg, DamageSort.PHYSICAL)
    dam_eq_loc(s.g, s.vict, EQ_BY_SPOT[s.hitspot - 1])
    if s.style.after_hit is not None:
        s.style.after_hit(s)
    return True


FIRESHIELD_BURNS = act_msgs(
    "@c$N's@W fireshield burns your weapon!@n",
    "@C$n's@W weapon is burned by your fireshield!@n",
    "@c$n's@W weapon is burned by @C$N's@W fireshield!@n",
    True,
)


def _fireshield_burns(g: GameWorld, ch: Character, vict: Character, weapon: Object | None, tells: bool) -> None:
    """A fireshield burns the weapon that hit it, unless its wielder is fireproof (when, if tells, the victim hears
    so)"""
    if vict.current_power_level() <= 0 or has_flag(vict, AffFlag.SPIRIT) or not has_flag(vict, AffFlag.FIRESHIELD):
        return
    if not ch.has_bonus(BonusTrait.FIREPROOF) and ch.race is not Race.DEMON:
        act_triple(g, FIRESHIELD_BURNS, ch, None, vict)
        damdam = vict.skill(Skill.FIRESHIELD) // 2
        hurt(g, 0, 0, vict, None, weapon, damdam, DamageSort.PHYSICAL)
    elif tells:
        vict.send("@RThey appear to be fireproof!@n\r\n")


def _learn_or_practise(g: GameWorld, ch: Character, skill: Skill, may: bool, learnt: str) -> None:
    """Learns skill (at 10 to 15) if it hasn't it, has a slot for it, and may; or else practises it"""
    if not ch.skill(skill) and slot_count(ch) + 1 <= ch.skill_slots and may:
        ch.set_skill_base(skill, rand_number(g, 10, 15))
        ch.send("{}", learnt)
    else:
        ch.improve_skill(skill, 0)


# Using an arm broken (above 0 and below 50) when the other is gone hurts it more: (arm, other, strained, to_char, to_room)
_ARMS = (
    (
        Limb.RIGHT_ARM,
        Limb.LEFT_ARM,
        "Using your broken right arm has damaged it more!@n\r\n",
        "@RYour right arm has fallen apart!@n",
        "@r$n@R's right arm has fallen apart!@n",
    ),
    (
        Limb.LEFT_ARM,
        Limb.RIGHT_ARM,
        "Using your broken left arm has damaged it more!@n\r\n",
        "@RYour left arm has fallen apart!@n",
        "@r$n@R's left arm has fallen apart!@n",
    ),
)


def _strain_broken_arm(g: GameWorld, ch: Character) -> None:
    for arm, other, strained, to_char, to_room in _ARMS:
        if 0 < ch.limb(arm) < 50 and ch.limb(other) < 0:
            ch.send("{}", strained)
            ch.set_limb(arm, ch.limb(arm) - rand_number(g, 3, 5))
            if ch.limb(arm) < 0:
                act(g, to_char, True, ch, None, None, act_target(act_to.actor))
                act(g, to_room, True, ch, None, None, act_target(act_to.room))
            return


# A mob's skill with its off hand, by its level: (most, low, high) (quirk: never used, as mobs keep no dual wield skill
# to follow up with)
MOB_OFF_HAND_SKILL = (
    (10, 30, 50),
    (20, 30, 60),
    (30, 30, 70),
    (50, 40, 80),
    (70, 50, 90),
    (80, 60, 100),
    (90, 70, 100),
    (100, 80, 100),
    (2147483647, 95, 100),
)


def _off_hand_attack(g: GameWorld, ch: Character) -> None:
    """The off hand's follow-up, at whoever ch is fighting here"""
    weapon = ch.equipment[WearSlot.OFFHAND]
    if weapon is None:
        return
    stcost = ch.effective_maximum_power_level() // 150 + weapon.weight
    if ch.race is Race.ANDROID:
        stcost = int(stcost * 0.25)

    if not ch.can_bear_gravity():
        return
    if not ch.has_arms():
        ch.send("With what arms!?\r\n")
        return
    _strain_broken_arm(g, ch)
    if ch.fighting is None or not ch.has_points_for(0, stcost):
        return

    style = _style_of(weapon)
    skill = _take_up(g, ch, style)
    dualwield = 0
    if not style.gun:
        if ch.skill_base(Skill.DUAL_WIELD) >= 100:
            dualwield = 3
            stcost = int(stcost - stcost * 0.30)
        elif ch.skill_base(Skill.DUAL_WIELD) >= 75:
            dualwield = 2
            stcost = int(stcost - stcost * 0.25)
        elif ch.skill_base(Skill.DUAL_WIELD) >= 50:
            dualwield = 1
            stcost = int(stcost - stcost * 0.25)
    if ch.is_npc():
        _, low, high = next(b for b in MOB_OFF_HAND_SKILL if ch.total_level() <= b[0])
        skill = rand_number(g, low, high)
    vict = None
    foe = ch.fighting  # looked up again: what ran since the check above may have ended the fight
    if foe is not None and foe.in_room == ch.in_room:  # pyright: ignore[reportUnnecessaryComparison]
        vict = foe
    if style.gun:
        if ch.gold < 1:
            ch.send("You do not have enough zenni. You need 1 zenni per shot.\r\n")
            return
        ch.gold -= 1
    handle_cooldown(g, ch, 4 if ch.preference != FightPreference.HAND_TO_HAND else 8)
    if vict is None:  # fighting someone elsewhere
        ch.send("Error! Please report.\r\n")
        return
    if not ch.can_kill(vict, None, 1 if style.gun else 0):
        return

    index = check_def(g, vict)
    prob = roll_accuracy(g, ch, skill, False)
    perc = ch.chance_to_hit()
    index -= handle_speed(g, ch, vict)
    avo = index // 4
    pry, blk, dge = handle_defense(g, vict)
    if dualwield == 3:
        pry = int(pry - pry * 0.1)
        blk = int(blk - pry * 0.1)
        dge = int(dge - pry * 0.1)  # pry, This is intentional
    prob -= avo
    pry, blk, dge, prob = tech_handle_posmodifier(vict, pry, blk, dge, prob)
    if not tech_handle_zanzoken(g, ch, vict, "attack"):
        if not style.gun:
            ch.pay_points(0, stcost // 3)
        vict.pay_points(0, vict.effective_maximum_power_level() // 200)
        return

    s = weapon_shot(g, ch, vict, style, False, skill, _weapon_level(weapon), stcost)
    if _weapon_defended(s, prob, perc, pry, blk, dge):
        return
    s.dmg = damtype(g, ch, AttackKind.WEAPON, skill, 0)
    _weapon_bonuses(s)
    if style.gun:
        s.dmg = gun_dam(g, ch, s.wlvl)
    roll = roll_hitloc(g, ch, vict, skill)
    s.beforepl = vict.current_power_level()
    _spear_skill(s)
    _aim(s, roll)
    _weapon_lands(s)
    if not style.gun:
        _fireshield_burns(g, ch, vict, ch.equipment[WearSlot.OFFHAND], True)
        ch.pay_points(0, stcost)


class CmdAttack(Command):
    """A blow with the main hand's weapon, or the off hand's if that's all there is, at a victim or an object"""

    names = ("attack",)
    priority = 10
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        stcost = ch.effective_maximum_power_level() // 150

        if ch.race is Race.ANDROID:
            stcost = int(stcost * 0.25)
        if ch.is_playing_song():
            return
        weapon = ch.equipment[WearSlot.WIELD]
        in_main = weapon is not None
        if not in_main:
            weapon = ch.equipment[WearSlot.OFFHAND]
        if weapon is None:
            ch.send(
                "You need to wield a weapon to use this, without one try punch, kick, or other no weapon attacks.\r\n"
            )
            return
        if not ch.can_bear_gravity():
            return
        if not arg and ch.fighting is None:
            ch.send("Direct it at who?\r\n")
            return
        if ch.race is not Race.ANDROID:
            stcost += weapon.weight
        else:
            stcost = int(stcost + weapon.weight * 0.25)
        if not ch.has_points_for(0, stcost):
            return

        found, vict, obj = tech_handle_targeting(g, ch, arg)
        if not found:
            return
        style = _style_of(weapon)
        if vict is not None and not ch.can_kill(vict, None, 1 if style.gun else 0):
            return
        skill = _take_up(g, ch, style)
        wlvl = _weapon_level(weapon)
        # quirk: a gun in the off hand alone is free, and does a weapon's damage, not a gun's
        gun = style.gun and in_main

        handle_cooldown(g, ch, 4 if ch.preference != FightPreference.HAND_TO_HAND else 8)
        if gun:
            if ch.gold < GUN_COSTS[wlvl]:
                ch.send(
                    "You do not have enough zenni. You need {:d} zenni per shot for that level of gun.\r\n",
                    GUN_COSTS[wlvl],
                )
                return
            ch.gold -= GUN_COSTS[wlvl]

        if vict is None:
            if obj is None:
                ch.send("Error! Please report.\r\n")
                return
            if not ch.can_kill(None, obj, 0):
                return
            if has_flag(obj, ExtraFlag.BROKEN):
                ch.send("It is broken already!\r\n")
                return
            dmg = ch.current_power_level() // 10000 + ch.aff_abils.str
            act(g, "@WYou attack $p@W as hard as you can!@n", True, ch, obj, None, act_target(act_to.actor))
            act(g, "@C$n@W attacks $p@W extremely hard!@n", True, ch, obj, None, act_target(act_to.room))
            hurt(g, 0, 0, ch, None, obj, dmg, DamageSort.PHYSICAL)
            if not style.gun:
                ch.pay_points(0, stcost)
            return

        if handle_defender(g, vict, ch):
            vict = nn(vict.defender)
        index = check_def(g, vict)
        prob = roll_accuracy(g, ch, skill, False)
        perc = ch.chance_to_hit()
        index -= handle_speed(g, ch, vict)
        avo = index // 4
        pry, blk, dge = handle_defense(g, vict)
        prob -= avo
        if has_flag(ch, PlayerFlag.THANDW):
            perc += 15
        pry, blk, dge, prob = tech_handle_posmodifier(vict, pry, blk, dge, prob)
        if not tech_handle_zanzoken(g, ch, vict, "attack"):
            if not style.gun:
                ch.pay_points(0, stcost // 3)
            vict.pay_points(0, vict.effective_maximum_power_level() // 150)
            return

        s = weapon_shot(g, ch, vict, style, True, skill, wlvl, stcost)
        if _weapon_defended(s, prob, perc, pry, blk, dge):
            return
        s.dmg = damtype(g, ch, AttackKind.WEAPON, skill, 0)
        _weapon_bonuses(s)
        if has_flag(ch, PlayerFlag.THANDW):
            s.dmg = int(s.dmg + s.dmg * 1.2)
        if not ch.is_npc() and has_flag(ch, PlayerFlag.THANDW) and not style.gun:
            if ch.skill_base(Skill.TWOHAND) >= 100:
                s.dmg = int(s.dmg + s.dmg * 0.5)
            elif ch.skill_base(Skill.TWOHAND) >= 75:
                s.dmg = int(s.dmg + s.dmg * 0.25)
            elif ch.skill_base(Skill.TWOHAND) >= 50:
                s.dmg = int(s.dmg + s.dmg * 0.1)
            if _is_style(s, _STAB_STYLE) and s.wlvl:
                s.dmg = int(s.dmg + s.dmg * SPEAR_REACH[s.wlvl - 1])
        _spear_skill(s)
        if gun:
            s.dmg = gun_dam(g, ch, s.wlvl)
        roll = roll_hitloc(g, ch, vict, skill)
        s.beforepl = vict.current_power_level()
        _aim(s, roll)
        if has_flag(ch, PlayerFlag.THANDW) and gun and s.hitspot != 4 and boom_headshot(g, ch):
            s.hitspot = 4
            ch.send("@GBoom headshot!@n\r\n")
        if not _weapon_lands(s):
            return

        if not style.gun:
            wield1 = ch.equipment[WearSlot.WIELD]
            if wield1 is not None:
                _fireshield_burns(g, ch, vict, wield1, True)
            else:  # quirk: the victim isn't told when an off hand alone is fireproof
                _fireshield_burns(g, ch, vict, ch.equipment[WearSlot.OFFHAND], False)
            ch.pay_points(0, stcost)
            damage_weapon(g, ch, weapon, vict)
        if not ch.is_npc() and has_flag(ch, PlayerFlag.THANDW):
            _learn_or_practise(
                g, ch, Skill.TWOHAND, True, "@GYou learn the very basics of two-handing your weapon!@n\r\n"
            )
        off = ch.equipment[WearSlot.OFFHAND]
        if off is not None:
            _learn_or_practise(
                g,
                ch,
                Skill.DUAL_WIELD,
                off.type_flag != ItemType.LIGHT,
                "@GYou learn the very basics of dual-wielding!@n\r\n",
            )
            _off_hand_follows(g, ch, vict)
        handle_multihit(g, ch, vict)
