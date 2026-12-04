"""What fighting gives: experience for a kill, shared with a group or not; practice and upgrade points; and the gains of
sparring, and a saiyan's of any fight."""

from __future__ import annotations

from typing import Final

from dbat.combat.arith import add_share
from dbat.combat.groups import leader_sensei
from dbat.combat.kinds import DamageSort
from dbat.consts import AffFlag, BonusTrait, MobFlag, PlayerFlag, PrefFlag, RoomFlag, WearSlot, act_to
from dbat.entities import Character
from dbat.entities.character_utils import send_to_imm
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import room_get_gravity, room_of
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.util.formatting import str_format
from dbat.util.rng import large_rand, rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import obj_vnum, raw_or_none, room_vnum
lazy from dbat.combat.death import die
lazy from dbat.commands.objects import CmdGet
lazy from dbat.entities.objects import obj_get_vnum
lazy from dbat.systems.class_ import level_exp
lazy from dbat.systems.local_limits import gain_exp

__all__ = ["kill_gain", "kill_points", "saiyan_gain", "slay", "solo_gain", "spar_gain", "take_spoils"]


def slay(ch: Character, vict: Character) -> None:
    """ch kills vict outright, and has what comes of it."""
    die(vict, ch)
    kill_gain(ch, vict)
    take_spoils(ch, vict)


def take_spoils(ch: Character, vict: Character) -> None:
    """A player's autogold and autoloot, after a kill."""
    if ch.is_npc() or ch is vict:
        return
    if has_flag(ch, PrefFlag.AUTOGOLD):
        CmdGet.run(ch, "all.zenni corpse")
    if has_flag(ch, PrefFlag.AUTOLOOT):
        CmdGet.run(ch, "all corpse")


def kill_gain(ch: Character, victim: Character) -> None:
    """The experience for a kill."""
    if has_flag(ch, AffFlag.GROUP):
        _group_gain(ch, victim)
    else:
        solo_gain(ch, victim)


# What is left of the experience for someone weaker, by the share of the killer's power level they don't reach
_WEAKER: Final = ((0.05, 0.05), (0.1, 0.1), (0.15, 0.15), (0.25, 0.25), (0.5, 0.5))
_WEAKER_IN_GROUP: Final = (*_WEAKER, (0.9, 0.65), (1, 0.7))


def _by_strength(
    ch: Character, victim: Character, exp: int, tiers: tuple[tuple[float, float], ...], *, veteran: float
) -> int:
    """A player's experience for one so strong; veteran: the share of it the weakest are worth at level 100."""
    if ch.is_npc():
        return exp
    mine, theirs = ch.effective_maximum_power_level(), victim.effective_maximum_power_level()
    if mine * 0.025 >= theirs:
        return int(exp * veteran) if ch.total_level() >= 100 else 1
    left = next((left for share, left in tiers if mine * share >= theirs), None)
    return int(exp * left) if left is not None else exp


def _by_nature(ch: Character, victim: Character, exp: int) -> int:
    """What is left of it for a husk, and what the killer's gifts make of it."""
    if victim.is_npc() and has_flag(victim, MobFlag.HUSK):
        exp = exp // 10
    if ch.has_bonus(BonusTrait.PRODIGY):
        exp = add_share(exp, 0.25)
    if ch.race is Race.SAIYAN:
        exp = add_share(exp, 0.50)
    elif ch.race is Race.HALFBREED:
        exp = add_share(exp, 0.40)
    elif ch.race is Race.ICER:
        exp = add_share(exp, -0.20)
    return exp


def solo_gain(ch: Character, victim: Character) -> None:
    g = ch.world
    if ch.is_npc() and ch.original is not None:  # a clone's are its maker's
        ch = ch.original
    exp = _by_strength(ch, victim, min(2000000, victim.exp), _WEAKER, veteran=0.04)
    if victim.lasthit not in (0, ch.idnum):
        ch.send("@RYou didn't do most of the work for this victory.@n\r\n")
        exp = 1
    exp = _by_nature(ch, victim, exp)
    if has_flag(victim, MobFlag.KNOWKAIO):
        exp = add_share(exp, 0.25)
    exp = max(ch.gear_experience(exp), 1)
    if exp > 1:
        ch.send("You receive {} experience points.\r\n", add_commas(exp))
    else:
        ch.send("You receive one lousy experience point. That fight was hardly worth it...\r\n")
    if not ch.is_npc():
        gain_exp(g, ch, exp)
    gain_exp(g, victim, -exp if victim.is_npc() else -(exp // 5))


def _group_gain(ch: Character, victim: Character) -> None:
    g = ch.world
    leader = ch.master or ch
    levels = members = 0
    if has_flag(leader, AffFlag.GROUP) and leader.in_room == ch.in_room:
        levels = leader.total_level()
        members = 1
    for fol in leader.followers:
        if (
            has_flag(fol, AffFlag.GROUP)
            and fol.in_room == ch.in_room
            and (
                not fol.is_weighted() or fol.effective_maximum_power_level() >= ch.effective_maximum_power_level() * 0.5
            )
        ):
            levels += fol.total_level()
            members += 1
    if members == 1 or ch.in_arena():
        solo_gain(ch, victim)
        return
    exp = victim.exp + members - 1  # round up to the next highest
    if not victim.is_npc():  # prevent illegal xp creation when killing players
        exp = min(g.config_info.play.max_exp_loss * 2, exp)
    base = 0
    if levels >= 1:
        base = max(1, exp // levels)
        percent = 20 * members
        base += base // 100 * (60 if percent >= 80 else percent)
    _share_gain(leader, base, victim)
    for fol in leader.followers:
        if has_flag(fol, AffFlag.GROUP) and fol.in_room == ch.in_room:
            _share_gain(fol, base, victim)


def _group_struck(ch: Character, victim: Character) -> bool:
    """Whether one of ch's group did most of the work."""
    master = ch.master
    if any(has_flag(fol, AffFlag.GROUP) and victim.lasthit == fol.idnum for fol in ch.followers):
        return True
    if master is None:
        return False
    return master.idnum == victim.lasthit or any(
        has_flag(fol, AffFlag.GROUP) and victim.lasthit == fol.idnum for fol in master.followers if fol is not ch
    )


def _share_gain(ch: Character, base: int, victim: Character) -> None:
    """One of a group's share of the experience."""
    if ch.in_arena():
        return
    share = min(2000000, base * ch.total_level())
    share = _by_strength(ch, victim, share, _WEAKER_IN_GROUP, veteran=0.05)
    if victim.lasthit not in (0, ch.idnum) and not _group_struck(ch, victim):
        ch.send("@RYou didn't do most of the work for this kill.@n\r\n")
        share = 1
    share = _by_nature(ch, victim, share)
    if ch.has_bonus(BonusTrait.LOYAL) and ch.master is not None:
        share = add_share(share, 0.2)
    if ch.master is not None and ch.master is not ch:
        share = add_share(share, 0.15)
    if has_flag(victim, MobFlag.KNOWKAIO):
        share = add_share(share, 0.25)
    ch.combatexpertise += 1
    expertise = (ch.combatexpertise + 1) // 20
    share = add_share(share, 0.16) if expertise > share * 0.16 else int(share + (share * 0.02) * expertise)
    share = ch.gear_experience(_leaders_gift(ch, share))
    if share > 1:
        ch.send("You receive your share of experience -- {} points.\r\n", add_commas(share))
    else:
        ch.send("You receive your share of experience -- one measly little point!\r\n")
    gain_exp(ch.world, ch, share)


def _leaders_gift(ch: Character, share: int) -> int:
    """What the leader's sensei gives each of the group for a kill: the share of experience, as it changes it."""

    def told(gift: str) -> None:
        ch.send("You receive a bonus from your group's leader! @D[@G{}@D]@n\r\n", gift)

    leader = ch.master or ch
    match leader_sensei(ch):
        case Sensei.ROSHI:
            told("+2 PS!")
            ch.practice_points += 2
        case Sensei.KRANE:
            told("+5% Exp!")
            share = add_share(share, 0.05)
        case Sensei.NAIL:
            ch.gain_ki_percent(0.04, True)
            told("4% Ki Regenerated!")
        case Sensei.KABITO:
            ch.gain_ki_percent(0.02, True)
            ch.gain_stamina_percent(0.02, True)
            ch.gain_health_percent(0.02, True)
            told("2% PL/ST/Ki Regenerated!")
        case Sensei.ANDSIX:
            _androids_gift(ch, leader)
        case Sensei.PICCOLO:
            ch.gain_stamina_percent(0.04, True)
            told("4% ST Regenerated!")
        case Sensei.JINTO if leader.starphase == 1:
            share = add_share(share, 0.05)
            told("+5% Exp!")
        case Sensei.JINTO if leader.starphase == 2:
            share = add_share(share, 0.1)
            told("+10% Exp!")
        case _:
            pass
    return share


def _androids_gift(ch: Character, leader: Character) -> None:
    """An android leader's, by how the leader is built."""

    def told(gift: str) -> None:
        ch.send("You receive a bonus from your group's leader! @D[@G{}@D]@n\r\n", gift)

    if ch.race is not Race.ANDROID:
        ch.gain_health_percent(0.01, True)
        ch.gain_ki_percent(0.01, True)
        ch.gain_stamina_percent(0.01, True)
    elif has_flag(leader, PlayerFlag.ABSORB):
        ch.gain_ki_percent(0.02, True)
        ch.gain_stamina_percent(0.02, True)
        told("2% PL/ST/Ki Recovered!")
    elif has_flag(leader, PlayerFlag.REPAIR):
        ch.gain_health_percent(0.02, True)
        told("5% PL Repaired")
    elif has_flag(leader, PlayerFlag.SENSEM) and not has_flag(ch, PlayerFlag.ABSORB):
        ch.upgrade += 5
        told("+5 @mUpgrade Points")


# The android killer's upgrade points, by how many levels above the dead they are: (more than, points, what they're
# called); repairers get fewer
_UPGRADES_REPAIR: Final = (
    (15, 0, ""), (10, 3, "Point"), (8, 6, "Points"), (4, 12, "Points"), (2, 16, "Points"), (-(10**9), 28, "Points"),
)  # fmt: skip
_UPGRADES: Final = (
    (15, 0, ""), (10, 5, "Point"), (6, 12, "Points"), (4, 18, "Points"), (2, 28, "Points"), (-(10**9), 36, "Points"),
)  # fmt: skip


def kill_points(ch: Character, killer: Character) -> None:
    """A player's practice and upgrade points for killing ch."""
    g = killer.world
    if not ch.is_npc():
        send_to_imm(
            g,
            str_format(
                "[PK] {} killed {} at room [{:d}]\r\n",
                killer.display_name(),
                ch.display_name(),
                raw_or_none(killer.in_room),
            ),
        )
    if killer.race is not Race.SAIYAN or rand_number(g, 1, 2) == 2:
        _practice_points(ch, killer)
    if killer.race is Race.ANDROID and not has_flag(killer, PlayerFlag.ABSORB):
        _upgrade_points(ch, killer)


def _practice_points(ch: Character, killer: Character) -> None:
    if rand_number(killer.world, 1, 6) < 5 or (
        level_exp(killer, killer.total_level() + 1) - killer.exp <= 0 and killer.total_level() != 100
    ):
        return
    points = int(killer.aff_abils.wis * 0.35)
    if killer.total_level() > ch.total_level() + 5:
        points = int(points * 0.2)
    elif killer.total_level() > ch.total_level() + 2:
        points = int(points * 0.5)
    if killer.race is Race.HUMAN or killer.has_genome(Race.HUMAN):
        points = int(points * 1.25)
    if killer.race is Race.HALFBREED:
        points = int(points * 0.6)
    if ch.is_npc() and has_flag(ch, MobFlag.HUSK) and killer.practice_points > 50 and ch.race is Race.BIO:
        killer.send("@D[@G+0 @BPS @cCapped at 50 for Absorb@D]@n\r\n")
    else:
        killer.practice_points += points
        killer.send("@D[@G+{:d} @BPS@D]@n\r\n", points)


def _upgrade_points(ch: Character, killer: Character) -> None:
    table = _UPGRADES_REPAIR if has_flag(killer, PlayerFlag.REPAIR) else _UPGRADES
    above = killer.total_level() - ch.total_level()
    points, unit = next((points, unit) for more, points, unit in table if above > more)
    if not points:
        killer.send("@D[@G+0 @mUpgrade Point @r-WEAK-@D]@n\r\n")
        return
    killer.upgrade += points
    killer.send("@D[@G+{:d} @mUpgrade {}@D]@n\r\n", points, unit)


# ---- a saiyan's blood ----

# What it adds, by the level above which it applies: (above, low per level, high per level)
_SAIYAN_BLOOD: Final = ((99, 300, 500), (80, 150, 200), (60, 80, 100), (50, 20, 25), (40, 8, 10), (30, 5, 8))


def saiyan_gain(ch: Character, vict: Character) -> None:
    g = ch.world
    level = ch.total_level()
    gain = rand_number(g, level * 6, level * 8)
    for above, low, high in _SAIYAN_BLOOD:
        if level > above:
            gain += rand_number(g, level * low, level * high)
            break
    if ch.has_genome(Race.SAIYAN):
        gain = gain // 2
    if rand_number(g, 1, 22) < 18 or (level != 100 and level_exp(ch, level + 1) - ch.exp <= 0):
        return
    if vict.effective_maximum_power_level() < ch.effective_maximum_power_level() // 10:
        ch.send("@D[@YSaiyan @RBlood@D] @WThey are too weak to inspire your saiyan soul!@n\r\n")
        return
    available = [stat for stat in (0, 1, 2) if not ch.at_soft_cap(stat, 1.5)]
    if not available:
        ch.send("@D[@YSaiyan @RBlood@D] @WYou feel you have reached your current limits.@n\r\n")
        return
    match available[rand_number(g, 0, len(available) - 1)]:
        case 0:
            ch.gain_base_power_level(gain, False)
            feels = "slightly stronger"
        case 1:
            ch.gain_base_ki(gain, False)
            feels = "your spirit grow"
        case _:
            ch.gain_base_stamina(gain, False)
            feels = "slightly more vigorous"
    ch.send("@D[@YSaiyan @RBlood@D] @WYou feel {}. @D[@G+{}@D]@n\r\n", feels, add_commas(gain))


# ---- sparring ----

# A sparring partner's experience, by level: (at least, per level)
_SPAR_EXP: Final = (
    (70, 10000), (60, 6000), (50, 5000), (45, 2500), (40, 2200), (35, 1500), (30, 1200), (25, 550), (20, 400),
    (15, 250), (10, 100), (5, 50),
)  # fmt: skip

WEIGHTED_SHOULDERS: Final = obj_vnum(1127)


def _spar_worth(level: int) -> int:
    return min(level * next((per for least, per in _SPAR_EXP if level >= least), 30), 500000)


def _relaxed(ch: Character, chance: int) -> int:
    """A chance cut by how long they've relaxed."""
    if ch.relax_count >= 464:
        return 0
    if ch.relax_count >= 232:
        return add_share(chance, -0.5)
    if ch.relax_count >= 116:
        return add_share(chance, -0.2)
    return chance


def _in_hbtc(ch: Character) -> bool:
    return ch.in_room is not None and room_vnum(19100) <= ch.in_room <= room_vnum(19199)


def _working_out(ch: Character) -> bool:
    room = room_of(ch.world, ch.in_room)
    return has_flag(room, RoomFlag.WORKOUT) or has_flag(room, RoomFlag.HBTC)


def _level_cut(gain: int, difference: int) -> int:
    for least, keep in ((40, 0.05), (30, 0.10), (20, 0.25), (10, 0.50)):
        if difference >= least:
            return int(gain * keep)
    return gain


def _capped(ch: Character) -> bool:
    """Whether their next level's experience is more than full."""
    return level_exp(ch, ch.total_level() + 1) - ch.exp < 0 and ch.total_level() < 100


def _gravity(ch: Character, at: Character) -> int:
    """How much what ch trains gains by where at is."""
    return ch.total_level() * (room_get_gravity(ch.world, at.in_room) // 5 + 6)


TOO_DIFFERENT: Final = "The difference in your levels is too great for you to gain anything.\r\n"
TOO_FEW_SESSIONS: Final = "@RYou need at least {:d} Practice Sessions in order to gain while sparring here.@n\r\n"


def spar_gain(ch: Character, vict: Character, sort: DamageSort, dmg: int) -> None:
    """What two who spar gain by a hit: the attacker, and the one hit if both are players."""
    if ch.is_npc():
        return
    cost = 2
    if _working_out(ch):
        cost += 2 if _in_hbtc(ch) else 1
    difference = _attacker_gain(ch, vict, sort, dmg, cost)
    if difference is not None and not vict.is_npc():
        _defender_gain(ch, vict, dmg, cost, difference)


def _attacker_gain(ch: Character, vict: Character, sort: DamageSort, dmg: int, cost: int) -> int | None:
    """Gives how many levels are between them, if that mattered (quirk: 0 for no gain to judge it by); None to stop."""
    g = ch.world
    hard = dmg > vict.effective_maximum_power_level() // 10
    chance = _relaxed(ch, rand_number(g, 20, 100) if hard else rand_number(g, 1, 75))
    mult = _gravity(ch, ch)
    shoulders = ch.equipment[WearSlot.SHOULDERS]
    if shoulders is not None and obj_get_vnum(g, shoulders) == WEIGHTED_SHOULDERS:
        mult *= 4
    low, high = 0.4, 0.8
    if _working_out(ch):
        mult = int(mult * (1.75 if _in_hbtc(ch) else 1.25))
        low, high = 0.8, 1.2
    power = large_rand(g, int(mult * low), int(mult * high))
    ki = large_rand(g, int(mult * low), int(mult * high))
    if _capped(ch):
        power = ki = 0
    if chance < rand_number(g, 60, 75):
        return 0
    worth = _spar_worth(ch.total_level())
    difference = 0
    if vict.is_npc():
        gain = int(int(worth * 0.7) * 1.5)
    else:
        gain = large_rand(g, int(worth * 0.7), worth)
        difference = abs(ch.total_level() - vict.total_level())
    if difference >= 51:
        ch.send(TOO_DIFFERENT)
        return None
    gain = _level_cut(gain, difference)
    bonus = 1
    if not vict.is_npc() and has_flag(vict, PrefFlag.INSTRUCT) and vict.practice_points > 10:
        vict.send("You instruct them in proper fighting techniques and strategies.\r\n")
        act(g, "You take $N's instruction to heart and gain more experience.\r\n", False, ch, None, vict,
            act_target(act_to.actor))  # fmt: skip
        vict.practice_points -= 10
        bonus = 2
    if ch.race is Race.SAIYAN:
        gain = add_share(gain, 0.50)
    if ch.race is Race.HALFBREED:
        gain = add_share(gain, 0.40)
    if ch.race is Race.ICER or ch.has_genome(Race.ICER):
        gain = add_share(gain, -0.20)
    if _working_out(ch):
        gain = int(gain * (1.5 if _in_hbtc(ch) else 1.25))
    gain = ch.gear_experience(gain)
    if ch.practice_points < cost:
        ch.send(TOO_FEW_SESSIONS, cost)
        return difference
    ch.practice_points -= cost
    gain *= bonus
    gain_exp(g, ch, gain)
    ch.send("@D[@Y+ @G{} @mExp@D]@n ", add_commas(gain))
    if not vict.is_npc():
        if sort is DamageSort.PHYSICAL and rand_number(g, 1, 5) >= 4:
            ch.send("@D[@Y+ @R{} @rPL@D]@n ", add_commas(power) if power > 0 else "SOFT-CAP")
            ch.gain_base_power_level(power, False)
        elif sort is DamageSort.KI and rand_number(g, 1, 5) >= 4:
            ch.send("@D[@Y+ @C{} @cKi@D]@n ", add_commas(ki) if ki > 0 else "SOFT-CAP")
            ch.gain_base_ki(ki, False)
    ch.send("@D[@R- @M{:d} @mPS@D]@n ", cost)
    ch.send("\r\n")
    return difference


def _defender_gain(ch: Character, vict: Character, dmg: int, cost: int, difference: int) -> None:
    g = ch.world
    hard = dmg > vict.effective_maximum_power_level() // 4
    chance = _relaxed(vict, rand_number(g, 1, 100) if hard else rand_number(g, 1, 70))
    mult = _gravity(vict, ch)
    low, high = 0.4, 0.8
    if has_flag(room_of(g, vict.in_room), RoomFlag.WORKOUT) or has_flag(room_of(g, ch.in_room), RoomFlag.HBTC):
        mult = int(mult * (1.75 if _in_hbtc(vict) else 1.25))
        low, high = 0.8, 1.2
    stamina = large_rand(g, int(mult * low), int(mult * high))
    if _capped(vict):
        stamina = 0
    if chance < rand_number(g, 60, 75):
        return
    worth = _spar_worth(vict.total_level())
    gain = large_rand(g, int(worth * 0.7), worth)
    if difference > 50:
        ch.send(TOO_DIFFERENT)
        return
    gain = _level_cut(gain, difference)
    if vict.race is Race.SAIYAN or vict.race is Race.HALFBREED:
        gain = add_share(gain, 0.30)
    if vict.race is Race.ICER:
        gain = add_share(gain, -0.10)
    if _working_out(ch):
        gain = int(gain * (1.5 if _in_hbtc(ch) else 1.25))
    if vict.practice_points < cost:
        vict.send(TOO_FEW_SESSIONS, cost)
        return
    vict.practice_points -= cost
    vict.send("@D[@Y+ @G{} @mExp@D]@n ", add_commas(gain))
    gain_exp(g, vict, vict.gear_experience(gain))
    if rand_number(g, 1, 5) >= 4:
        vict.send("@D[@Y+ @G{} @gSt@D]@n ", add_commas(stamina) if stamina > 0 else "SOFT-CAP")
        vict.gain_base_stamina(stamina, False)
    vict.send("@D[@R- @M{:d} @mPS@D]@n ", cost)
    vict.send("\r\n")
