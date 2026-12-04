"""What weapons do besides hurting: wear out, be knocked from the hand, take off limbs, tire, find a back or a head."""

from __future__ import annotations

from enum import Enum
from typing import Final

from dbat.combat.arith import add_share, tier
from dbat.combat.corpse import Severed, leave_part
from dbat.combat.hit import Hit
from dbat.combat.kinds import HitSpot
from dbat.combat.rewards import slay
from dbat.commands.offense.texts import weapons as texts
from dbat.consts import (
    VAL_ALL_HEALTH,
    AffFlag,
    BonusTrait,
    ExtraFlag,
    Limb,
    Material,
    MobFlag,
    PlayerFlag,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.relocate import obj_to_room
from dbat.net.messages import act, act_target, act_triple, act_triple_vict_last
from dbat.races import Race
from dbat.skills import Skill
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import obj_vnum
lazy from dbat.commands.objects import perform_remove
lazy from dbat.entities.objects import obj_get_vnum

__all__ = [
    "WEAPON_LEVELS",
    "Mark",
    "backstab",
    "cut_limb",
    "disarm",
    "gun_damage",
    "headshot",
    "tire",
    "weapon_level",
    "wear_out",
]

WEAPON_LEVELS: Final = (
    ExtraFlag.WEAPLVL1, ExtraFlag.WEAPLVL2, ExtraFlag.WEAPLVL3, ExtraFlag.WEAPLVL4, ExtraFlag.WEAPLVL5,
)  # fmt: skip
BOUND_SWORD: Final = obj_vnum(20098)  # it can't be dropped


class Mark(Enum):
    """Where a weapon's blow is aimed: its place among a style's messages, and what it counts as. (Which of the first
    and the last is the stomach and which the chest is each style's own)"""

    STOMACH = 0, HitSpot.BODY
    ARM = 1, HitSpot.ARM
    LEG = 2, HitSpot.LEG
    FACE = 3, HitSpot.HEAD
    CHEST = 4, HitSpot.BODY

    def __init__(self, index: int, spot: HitSpot) -> None:
        self.index = index
        self.spot = spot


def weapon_level(weapon: Object) -> int:
    """0 to 5."""
    return next((level for level, flag in enumerate(WEAPON_LEVELS, 1) if has_flag(weapon, flag)), 0)


# The PLs at which a victim's body ranks for breaking weapons, highest first
_PL_RANKS: Final = (
    (2000000000 * 5, 10), (2000000000 * 4, 9), (2000000000 * 2, 8), (2000000000, 7), (500000000, 6), (250000000, 5),
    (100000000, 4), (50000000, 3), (25000000, 2), (1000000, 1),
)  # fmt: skip

# How hard each material is, for breaking weapons (1 for the rest)
_HARDNESS: Final[dict[Material | None, int]] = {
    Material.STEEL: 4, Material.IRON: 2, Material.COPPER: 2, Material.BRASS: 2, Material.METAL: 2, Material.SILVER: 5,
    Material.KACHIN: 9, Material.CRYSTAL: 7, Material.DIAMOND: 8, Material.PAPER: 0, Material.COTTON: 0,
    Material.SATIN: 0, Material.SILK: 0, Material.BURLAP: 0, Material.VELVET: 0, Material.HEMP: 0, Material.WAX: 0,
}  # fmt: skip

# How badly it's worn, by how much
_WORN: Final = ((8, texts.WEAPON_CRACKS), (6, texts.WEAPON_CHIPS), (3, texts.WEAPON_PIECE), (1, texts.WEAPON_NICK))


def wear_out(ch: Character, weapon: Object, vict: Character) -> None:
    """What striking vict's body does to ch's weapon."""
    g = ch.world
    if has_flag(weapon, ExtraFlag.UNBREAKABLE):
        return
    wear = (tier(vict.current_power_level(), _PL_RANKS) or 0) - _HARDNESS.get(weapon.material(), 1)
    if has_flag(ch, AffFlag.CURSE):
        wear += 3
    elif has_flag(ch, AffFlag.BLESS):
        wear = min(wear, 1) if rand_number(g, 1, 3) == 3 else 0
    if ch.skill(Skill.HANDLING) >= axion_dice(g, 10):
        to_char, to_room = texts.WEAPON_HANDLED
        act(g, to_char, True, ch, weapon, None, act_target(act_to.actor))
        act(g, to_room, True, ch, weapon, None, act_target(act_to.room))
        wear = 0
    if wear <= 0:
        return
    weapon.value[VAL_ALL_HEALTH] -= wear
    if weapon.value[VAL_ALL_HEALTH] <= 0:
        act_triple(g, texts.WEAPON_SHATTERS, ch, weapon, vict)
        set_flag(weapon, ExtraFlag.BROKEN, True)
        # quirk: the victim puts theirs away
        perform_remove(g, vict, WearSlot.WIELD)
        perform_remove(g, vict, WearSlot.OFFHAND)
        return
    msgs = tier(wear, _WORN)
    if msgs is not None:
        act_triple(g, msgs, ch, weapon, vict)


def disarm(ch: Character, vict: Character) -> None:
    """vict, parrying, may knock ch's weapon from their hand."""
    g = ch.world
    mine, theirs = rand_number(g, -10, 10), rand_number(g, -10, 10)
    mine += ch.aff_abils.str + ch.aff_abils.dex
    theirs += vict.aff_abils.str + vict.aff_abils.dex
    if not ch.is_npc() and has_flag(ch, PlayerFlag.THANDW):
        mine += 5
    if rand_number(g, 1, 100) <= 50 and ch.race is not Race.KONATSU:  # quirk: half the time they haven't a chance
        mine = -500
    elif rand_number(g, 1, 100) <= 75:
        mine = int(mine * 1.5)
    if vict.race is Race.KONATSU:
        mine = int(mine * 0.75)
    keeps = ch.skill(Skill.HANDLING) >= axion_dice(g, 10)
    slot = WearSlot.WIELD if ch.equipment[WearSlot.WIELD] is not None else WearSlot.OFFHAND
    weapon = ch.equipment[slot]
    if mine >= theirs or weapon is None:
        return
    act_triple_vict_last(g, texts.DISARM_SAVED if keeps else texts.DISARMED, ch, weapon, vict)
    if not keeps:
        perform_remove(g, ch, slot)
        if obj_get_vnum(g, weapon) != BOUND_SWORD:
            weapon.leave()
            obj_to_room(g, weapon, ch.in_room)


def headshot(ch: Character) -> bool:
    """Whether two steady hands find the head."""
    g, skill = ch.world, ch.skill_base(Skill.TWOHAND)
    if skill >= 100:
        return rand_number(g, 1, 5) >= 3
    if skill >= 75:
        return rand_number(g, 1, 5) == 5
    return skill >= 50 and rand_number(g, 1, 6) == 6


def gun_damage(ch: Character, level: int) -> int:
    damage = {1: 50, 2: 200, 3: 750, 4: 2000, 5: 7500}.get(level, 100)
    if ch.skill(Skill.GUN) >= 100:
        damage *= 2
    elif ch.skill(Skill.GUN) >= 50:
        damage = add_share(damage, 0.5)
    damage *= ch.aff_abils.dex * (ch.total_level() // 5 + 1)
    most = ch.effective_maximum_power_level() * 0.4
    return damage if damage <= most else int(most)


def tire(ch: Character, vict: Character, level: int, damage: int) -> None:
    """A club's blow takes stamina."""
    drain = {1: 0.05, 2: 0.1, 3: 0.15, 4: 0.2, 5: 0.25}.get(level, 0.0)
    drain += tier(ch.skill(Skill.CLUB), ((100, 0.1), (50, 0.05))) or 0
    drained = int(damage * drain)
    vict.lose_stamina(drained, 0)
    ch.send("@D[@YVictim's @GStamina @cLoss@W: @g{}@D]@n\r\n", add_commas(drained))
    vict.send("@D[@rYour @GStamina @cLoss@W: @g{}@D]@n\r\n", add_commas(drained))


def backstab(ch: Character, vict: Character, level: int, damage: int) -> bool:
    """Whether a dagger found vict's back, and was the blow."""
    g = ch.world
    roll = rand_number(g, 1, 100)
    if ch.backstabcool > 0:
        return False
    chance, bonus = {1: (10, 0.5), 2: (15, 2.0), 3: (20, 3.0), 4: (25, 4.0), 5: (30, 4.0)}.get(level, (0, 0.0))
    if ch.has_bonus(BonusTrait.POWER_HIT):
        bonus += 2
    chance += tier(ch.skill(Skill.DAGGER), ((100, 20), (50, 10))) or 0
    ch.backstabcool = 10
    if chance < roll:
        return False
    stealth = ch.skill(Skill.MOVE_SILENTLY) + ch.skill(Skill.SPOT) + ch.aff_abils.dex + rand_number(g, -5, 5)
    # quirk: the victim notices by the attacker's dexterity
    notice = vict.skill(Skill.SPOT) + vict.skill(Skill.LISTEN) + ch.aff_abils.dex + rand_number(g, -5, 5)
    if stealth <= notice:
        return False
    act_triple(g, texts.BACKSTAB, ch, None, vict)
    Hit(ch, vict, add_share(damage, bonus)).deal()
    return True


def _loses(ch: Character, vict: Character, limb: str) -> None:
    g = ch.world
    act(g, str_format("@R$N@r loses $s {}!@n", limb), True, ch, None, vict, act_target(act_to.actor))
    act(g, str_format("@RYOU lose your {}!@n", limb), True, ch, None, vict, act_target(act_to.vict))
    act(g, str_format("@R$N@r loses $s {}!@n", limb), True, ch, None, vict, act_target(act_to.notvict))


# A player's limbs, and what losing one sets its condition to (quirk: only the left arm's is 0)
_PLAYER_ARMS: Final = ((Limb.LEFT_ARM, 0), (Limb.RIGHT_ARM, 100))
_PLAYER_LEGS: Final = ((Limb.LEFT_LEG, 100), (Limb.RIGHT_LEG, 100))
_MOB_ARMS: Final = ((MobFlag.LARM, Severed.LEFT_ARM), (MobFlag.RARM, Severed.RIGHT_ARM))
_MOB_LEGS: Final = ((MobFlag.LLEG, Severed.LEFT_LEG), (MobFlag.RLEG, Severed.RIGHT_LEG))


def cut_limb(ch: Character, vict: Character, level: int, mark: Mark) -> None:
    """A slash may take off a limb, or the head."""
    g = ch.world
    roll = rand_number(g, 1, 10000)
    chance, behead = {1: (25, 0), 2: (50, 0), 3: (100, 5), 4: (200, 10), 5: (200, 50)}.get(level, (0, 0))
    chance += tier(ch.skill(Skill.SWORD), ((100, 100), (50, 50))) or 0
    beheads = behead >= roll and mark is Mark.FACE
    if (not beheads and chance < roll) or vict.current_power_level() <= 1:
        return
    if beheads:
        act_triple(g, texts.BEHEADED, ch, None, vict)
        leave_part(vict, Severed.HEAD)
        slay(ch, vict)
        return
    arm = vict.has_arms() and rand_number(g, 1, 2) == 2
    if vict.is_npc():
        for flag, part in _MOB_ARMS if arm else _MOB_LEGS:
            if has_flag(vict, flag):
                set_flag(vict, flag, False)
                leave_part(vict, part)
                _loses(ch, vict, part.label)
                return
        return
    for limb, left in _PLAYER_ARMS if arm else _PLAYER_LEGS:
        if vict.limb(limb) > 0:
            part = Severed.of(limb)
            vict.set_limb(limb, left)
            if part.cybernetic is not None and has_flag(vict, part.cybernetic):
                set_flag(vict, part.cybernetic, False)
            _loses(ch, vict, part.label)
            leave_part(vict, part)
            return
