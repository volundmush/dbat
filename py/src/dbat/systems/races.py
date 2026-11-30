"""Races, as libs/dbat/src/systems/races.cpp: what loading and saving mobs use, the soft caps, and the forms' tables
and their unlocking; each race's texts are its class's (dbat.races)."""

from __future__ import annotations

import dataclasses

from dbat.consts import (
    ADMLVL_IMMORT,
    NUM_SEX,
    NUM_WEARS,
    SEX_NEUTRAL,
    SIZE_UNDEFINED,
    ExtraFlag,
    PlayerFlag,
    act_to,
)
from dbat.entities import Character, MobTemplate, Object
from dbat.entities.accessors import (
    char_get_practice_points,
    char_get_rp,
    char_get_transclass,
    char_get_transcost,
    char_set_practice_points,
    char_set_rp,
    char_set_transcost,
    getBasePL,
)
from dbat.entities.character_utils import (
    char_body_flagged,
    char_body_set,
    char_ether_stream,
    char_is_npc,
    send_to_char,
    trans_req,
)
from dbat.net.messages import act, act_target
from dbat.races import SOFTCAP_FIXED, Race
from dbat.structs import GameWorld, transform_bonus
from dbat.systems.transformations import base_form, oozaru_form
from dbat.util.log import mud_log
from dbat.util.match import partial_match
from dbat.util.rng import dice
from dbat.util.stringutils import add_commas, str_eq_nocase

__all__ = [
    "bring_to_cap",
    "calc_soft_cap",
    "get_size",
    "invalid_race",
    "race_check_can_transform",
    "race_check_trans_unlock",
    "race_current_form",
    "race_current_trans_tier",
    "race_display_forms",
    "race_display_trans_req",
    "race_echo_revert",
    "race_echo_transform",
    "race_find",
    "race_find_form",
    "race_flag_to_tier",
    "race_rpp_refund",
    "racial_body_parts",
    "set_height_and_weight_by_race",
    "wield_type",
]


def set_height_and_weight_by_race(g: GameWorld, ch: Character) -> None:
    """An NPC's height and weight, rolled for its race and sex."""
    if not char_is_npc(ch):
        return
    race = ch.race
    sex = ch.sex
    if sex < SEX_NEUTRAL or sex >= NUM_SEX:
        mud_log("Invalid gender in set_height_and_weight_by_race: {:d}", sex)
        sex = SEX_NEUTRAL
    height, heightdie, weight, weightfac = race.heights, race.height_die, race.weights, race.weight_factor
    mod = dice(g, 2, heightdie)
    ch.height = height[sex] + mod
    mod *= weightfac
    mod = mod // 100
    ch.weight = weight[sex] + mod


def get_size(ch: MobTemplate) -> int:
    """ch's size, its race's if it has none of its own (which is then its own)."""
    if ch.size == SIZE_UNDEFINED:
        ch.size = ch.race.size
    return ch.size


_TRANS_FLAGS = (
    PlayerFlag.TRANS1,
    PlayerFlag.TRANS2,
    PlayerFlag.TRANS3,
    PlayerFlag.TRANS4,
    PlayerFlag.TRANS5,
    PlayerFlag.TRANS6,
)


def _plr_flagged(ch: Character, flag: PlayerFlag) -> bool:
    return not char_is_npc(ch) and ch.player_specials is not None and flag in ch.player_specials.player_flags


def race_current_trans_tier(ch: Character) -> int:
    for i, flag in enumerate(_TRANS_FLAGS):
        if _plr_flagged(ch, flag):
            return i + 1
    return 0


hoshi_birth = transform_bonus(bonus=0, mult=2, drain=0, flag=PlayerFlag.TRANS1)
hoshi_life = transform_bonus(bonus=0, mult=3, drain=0, flag=PlayerFlag.TRANS2)

# Transformation bonuses, indexed by tier (1-6); entry 0 is unused. Missing tiers are zeroed.
MAX_TRANS_TIER = 6


def _table(*rows: tuple[int, float, float, PlayerFlag]) -> list[transform_bonus]:
    """A race's forms, by tier: entry 0 and those past the rows given are all zeroes."""
    out = [transform_bonus() for _ in range(MAX_TRANS_TIER + 1)]
    for tier, (bonus, mult, drain, flag) in enumerate(rows, 1):
        out[tier] = transform_bonus(bonus=bonus, mult=mult, drain=drain, flag=flag)
    return out


human_trans_bonus = _table(
    (1000000, 2.0, 0.1, PlayerFlag.TRANS1),
    (12000000, 3.0, 0.2, PlayerFlag.TRANS2),
    (50000000, 4.0, 0.2, PlayerFlag.TRANS3),
    (270000000, 4.5, 0.2, PlayerFlag.TRANS4),
)

saiyan_trans_bonus = _table(
    (800000, 2.0, 0.1, PlayerFlag.TRANS1),
    (20000000, 3.0, 0.2, PlayerFlag.TRANS2),
    (80000000, 4.0, 0.2, PlayerFlag.TRANS3),
    (182000000, 5.5, 0.2, PlayerFlag.TRANS4),
)

namekian_trans_bonus = _table(
    (200000, 2.0, 0.1, PlayerFlag.TRANS1),
    (4000000, 3.0, 0.2, PlayerFlag.TRANS2),
    (65000000, 4.0, 0.2, PlayerFlag.TRANS3),
    (230000000, 4.5, 0.2, PlayerFlag.TRANS4),
)

konatsu_trans_bonus = _table(
    (1000000, 2.0, 0.1, PlayerFlag.TRANS1),
    (56000000, 4.0, 0.2, PlayerFlag.TRANS2),
    (290000000, 5.0, 0.2, PlayerFlag.TRANS3),
)

icer_trans_bonus = _table(
    (400000, 2.0, 0.1, PlayerFlag.TRANS1),
    (7000000, 3.0, 0.2, PlayerFlag.TRANS2),
    (45000000, 4.0, 0.2, PlayerFlag.TRANS3),
    (200000000, 5.0, 0.2, PlayerFlag.TRANS4),
)

saiyan_trans_bonus_legendary = _table(
    (800000, 2.0, 0.1, PlayerFlag.TRANS1),
    (185000000, 5.5, 0.0, PlayerFlag.TRANS2),
)

truffle_trans_bonus = _table(
    (1300000, 3.0, 0.1, PlayerFlag.TRANS1),
    (80000000, 4.0, 0.2, PlayerFlag.TRANS2),
    (300000000, 5.0, 0.2, PlayerFlag.TRANS3),
)

kai_trans_bonus = _table(
    (1100000, 3.0, 0.1, PlayerFlag.TRANS1),
    (115000000, 4.0, 0.2, PlayerFlag.TRANS2),
    (270000000, 5.0, 0.2, PlayerFlag.TRANS3),
)

halfbreed_trans_bonus = _table(
    (900000, 2.0, 0.1, PlayerFlag.TRANS1),
    (16500000, 4.0, 0.2, PlayerFlag.TRANS2),
    (240000000, 5.0, 0.2, PlayerFlag.TRANS3),
)

mutant_trans_bonus = _table(
    (100000, 2.0, 0.1, PlayerFlag.TRANS1),
    (8500000, 3.0, 0.2, PlayerFlag.TRANS2),
    (80000000, 4.0, 0.2, PlayerFlag.TRANS3),
)

majin_trans_bonus = _table(
    (1250000, 2.0, 0.0, PlayerFlag.TRANS1),
    (15000000, 3.0, 0.0, PlayerFlag.TRANS2),
    (340000000, 4.5, 0.0, PlayerFlag.TRANS3),
)

bio_trans_bonus = _table(
    (1000000, 2.0, 0.0, PlayerFlag.TRANS1),
    (8000000, 3.0, 0.0, PlayerFlag.TRANS2),
    (70000000, 3.5, 0.0, PlayerFlag.TRANS3),
    (400000000, 4.0, 0.0, PlayerFlag.TRANS4),
)

android_trans_bonus_sense = _table(
    (12500000, 1.0, 0.0, PlayerFlag.TRANS1),
    (50000000, 1.0, 0.0, PlayerFlag.TRANS2),
    (312000000, 1.0, 0.0, PlayerFlag.TRANS3),
    (2500000000, 1.0, 0.0, PlayerFlag.TRANS4),
    (5000000000, 1.0, 0.0, PlayerFlag.TRANS5),
    (10000000000, 1.0, 0.0, PlayerFlag.TRANS6),
)

android_trans_bonus = _table(
    (5000000, 1.0, 0.0, PlayerFlag.TRANS1),
    (20000000, 1.0, 0.0, PlayerFlag.TRANS2),
    (125000000, 1.0, 0.0, PlayerFlag.TRANS3),
    (1000000000, 1.0, 0.0, PlayerFlag.TRANS4),
    (2500000000, 1.0, 0.0, PlayerFlag.TRANS5),
    (5000000000, 1.0, 0.0, PlayerFlag.TRANS6),
)


def race_current_form(g: GameWorld, ch: Character) -> transform_bonus:
    """The form ch is in: its bonus, multiplier and drain."""
    if _plr_flagged(ch, PlayerFlag.OOZARU):
        return oozaru_form
    if ch.race is Race.HOSHIJIN:
        if ch.starphase == 1:  # birth phase
            hoshi_form = dataclasses.replace(hoshi_birth)
            bon_mult = 4.0
        elif ch.starphase == 2:  # life phase
            hoshi_form = dataclasses.replace(hoshi_life)
            bon_mult = 8.0
        else:  # 0, the death phase, or any other
            return base_form
        if char_ether_stream(g, ch):
            bon_mult += 0.5
        hoshi_form.bonus = int((getBasePL(ch) * 0.1) * bon_mult)
        return hoshi_form
    tier = race_current_trans_tier(ch)
    if not tier:
        return base_form
    table = ch.race.trans_table(ch)
    if not table:
        return base_form
    return table[tier]


def invalid_race(ch: Character, obj: Object) -> bool:
    """Whether obj is barred to ch's race, by its anti- and only- flags (never for an immortal)."""
    if ch.admlevel >= ADMLVL_IMMORT:
        return False
    if ExtraFlag.ANTI_HUMAN in obj.extra_flags and ch.race is Race.HUMAN:
        return True
    if ExtraFlag.ANTI_SAIYAN in obj.extra_flags and ch.race is Race.SAIYAN:
        return True
    if ExtraFlag.ANTI_ICER in obj.extra_flags and ch.race is Race.ICER:
        return True
    if ExtraFlag.ANTI_KONATSU in obj.extra_flags and ch.race is Race.KONATSU:
        return True
    if ExtraFlag.ONLY_HUMAN in obj.extra_flags and ch.race is not Race.HUMAN:
        return True
    if ExtraFlag.ONLY_ICER in obj.extra_flags and ch.race is not Race.ICER:
        return True
    if ExtraFlag.ONLY_SAIYAN in obj.extra_flags and ch.race is not Race.SAIYAN:
        return True
    return ExtraFlag.ONLY_KONATSU in obj.extra_flags and ch.race is not Race.KONATSU


# Each race's body parts, by wear position: 0 for a part it hasn't got (races.cpp)


def racial_body_parts(ch: Character) -> None:
    for i in range(1, NUM_WEARS):
        if ch.race.body_parts[i]:
            char_body_set(ch, i, True)
        elif char_body_flagged(ch, i):
            char_body_set(ch, i, False)


_SOFT_CAP_FIXED = (500, 1500, 5000, 15000, 20000, 80000, 200000, 250000, 800000, 1500000)


def _calc_tier(ch: Character) -> int:
    """(character_utils.cpp's calcTier())"""

    tier = ch.level // 10
    if ch.level % 10 == 0:
        tier -= 1
    return min(max(tier, 0), 9)


def calc_soft_cap(ch: Character) -> int:
    """(character_utils.cpp)"""

    return ch.level * ch.race.soft_caps(ch)[_calc_tier(ch)]


def bring_to_cap(ch: Character) -> None:
    """(commands/other/training.cpp)"""
    from dbat.entities.accessors import getBaseKI, getBasePL, getBaseST
    from dbat.entities.character_utils import gainBaseKI, gainBasePL, gainBaseST

    p_trans = ch.race.can_transform and not ch.race.can_revert
    cap = calc_soft_cap(ch)
    if ch.race.soft_cap_type(ch) == SOFTCAP_FIXED:
        if getBasePL(ch) < cap:
            gainBasePL(ch, cap - getBasePL(ch) - 1, p_trans)
        if getBaseKI(ch) < cap:
            gainBaseKI(ch, cap - getBaseKI(ch) - 1, p_trans)
        if getBaseST(ch) < cap:
            gainBaseST(ch, cap - getBaseST(ch) - 1, p_trans)


def wield_type(chsize: int, weap: Object) -> int:
    """How one of chsize holds weap: light, one-handed or two-handed."""
    from dbat import consts as c
    from dbat.util.log import mud_log

    if weap.type_flag != c.ITEM_WEAPON:
        return c.WIELD_TWOHAND if c.ExtraFlag.TWO_HANDED in weap.extra_flags else c.WIELD_ONEHAND
    if chsize > weap.size:
        return c.WIELD_LIGHT
    if chsize >= weap.size - 1:
        return c.WIELD_ONEHAND
    if chsize < weap.size - 1:
        return c.WIELD_TWOHAND
    mud_log("unknown size vector in wield_type: chsize={:d}, weapsize={:d}", chsize, weap.size)
    return c.WIELD_NONE


def race_check_can_transform(g: GameWorld, ch: Character) -> bool:
    """Whether ch can transform just now (not as an oozaru, nor in kaioken), telling them why not."""
    # No point checking for Saiyan/Halfbreed because it's just as expensive to check for the Oozaru flag.
    if _plr_flagged(ch, PlayerFlag.OOZARU):
        send_to_char(g, ch, "You are the great Oozaru right now and can't transform!\r\n")
        return False
    if ch.kaioken > 0:
        send_to_char(g, ch, "You are in kaioken right now and can't transform!\r\n")
        return False
    return True


def race_flag_to_tier(flag: PlayerFlag | None) -> int:
    """The tier a form's flag stands for; 0 for none."""
    if flag is None or flag not in _TRANS_FLAGS:
        return 0
    return _TRANS_FLAGS.index(flag) + 1


def race_find_form(ch: Character, arg: str) -> transform_bonus | None:
    """The form of ch's race named arg (all zeroes for a race with names but no table), or None."""
    table = ch.race.trans_table(ch)
    for name, tier in ch.race.form_names(ch):
        if str_eq_nocase(name, arg):
            return table[tier] if table else transform_bonus()
    return None


def race_check_trans_unlock(g: GameWorld, ch: Character, tier: int) -> bool:
    """Whether ch has (or now pays for) the form of tier, telling them what it costs or lacks."""
    problem = ch.race.unlock_problem(ch, tier)  # a requirement that isn't paid
    if problem:
        send_to_char(g, ch, problem)
        return False

    rpp_cost = ch.race.unlock_rpp_cost(ch, tier)
    if rpp_cost and not char_get_transcost(ch, tier - 1):
        if char_get_rp(ch) < rpp_cost:
            send_to_char(g, ch, "You need {:d} RPP in order to unlock this transformation.\r\n", rpp_cost)
            return False
        char_set_rp(ch, char_get_rp(ch) - rpp_cost)
        char_set_transcost(ch, tier - 1, 1)
        send_to_char(g, ch, "You pay {:d} RPP to permanently unlock this transformation!\r\n", rpp_cost)

    ps_cost = ch.race.unlock_ps_cost(tier)  # Android upgrades cost PS instead of RPP; anything can
    if ps_cost and not char_get_transcost(ch, tier - 1):
        if char_get_practice_points(g, ch) < ps_cost:
            send_to_char(
                g,
                ch,
                "You need {:d} practice points in order to obtain a transformation for the first time.\r\n",
                ps_cost,
            )
            return False
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) - ps_cost)
        char_set_transcost(ch, tier - 1, 1)
        send_to_char(g, ch, "You pay {:d} PS to permanently unlock this transformation!\r\n", ps_cost)

    return True


def _bpl_req(ch: Character, tier: int) -> str:
    """A form's base PL requirement as race_display_forms() shows it: hidden until ch is within three quarters."""
    return add_commas(trans_req(ch, tier)) if getBasePL(ch) >= trans_req(ch, tier) * 0.75 else "??????????"


def race_display_forms(g: GameWorld, ch: Character) -> None:
    """'transform' alone: ch's forms with their base PL requirements."""
    menu = ch.race.forms(ch)
    if menu is None:
        send_to_char(g, ch, "You do not have a transformation.\r\n")
        return
    send_to_char(g, ch, menu.header)
    send_to_char(g, ch, menu.divider)
    for tier, label in enumerate(menu.rows, 1):
        send_to_char(g, ch, label + "@R-@G {} BPL Req\r\n", _bpl_req(ch, tier))
    send_to_char(g, ch, menu.divider)


def race_display_trans_req(g: GameWorld, ch: Character) -> None:
    _sw1 = char_get_transclass(ch)
    if _sw1 == 1:
        send_to_char(g, ch, "\r\n@RYou have @rterrible@R transformation BPL Requirements.@n\r\n")
    elif _sw1 == 2:
        send_to_char(g, ch, "\r\n@CYou have @caverage@C transformation BPL Requirements.@n\r\n")
    elif _sw1 == 3:
        send_to_char(g, ch, "\r\n@GYou have @gGREAT@G transformation BPL Requirements.@n\r\n")


def race_echo_transform(g: GameWorld, ch: Character, tier: int) -> None:
    """Tells ch and the room about ch transforming to tier."""
    echo = ch.race.transform_echo(ch, tier)
    if echo is None:
        send_to_char(
            g,
            ch,
            "You strain and scream and... hold on, you don't have a transformation. How did this happen? Go tell an "
            "admin!\r\n",
        )
        return
    act(g, echo[0], True, ch, None, None, act_target(act_to.actor))
    act(g, echo[1], True, ch, None, None, act_target(act_to.room))


def race_echo_revert(g: GameWorld, ch: Character, tier: int) -> None:
    """Tells ch and the room about ch reverting from tier (nothing for a race whose forms say nothing)."""
    echo = ch.race.revert_echo(ch, tier)
    if echo is not None:
        act(g, echo[0], True, ch, None, None, act_target(act_to.actor))
        act(g, echo[1], True, ch, None, None, act_target(act_to.room))


def race_find(arg: str, sex: int, pc_only: bool) -> Race | None:
    """The race named exactly arg (ignoring case) that may have sex, and be played if pc_only; None for none."""
    return partial_match(arg, [r for r in Race.all() if (r.playable or not pc_only) and r.allows_sex(sex)], exact=True)


def race_rpp_refund(r: Race) -> int:
    """RPP refunded for deleting a character of race r: none (quirk: the C++'s table is commented out)."""
    return 0
