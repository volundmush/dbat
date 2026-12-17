"""What fighting gives: experience for a kill, shared with a group or not; practice and upgrade points; and the gains of
sparring, and a saiyan's of any fight."""

from __future__ import annotations

from typing import Final

from dbat.combat.arith import add_share
from dbat.combat.groups import leader_sensei
from dbat.combat.kinds import DamageSort
from dbat.combat.ledger import Lesson
from dbat.combat.threat import can_threaten
from dbat.consts import AffFlag, BonusTrait, MobFlag, PlayerFlag, PrefFlag, RoomFlag, WearSlot
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import room_get_gravity
from dbat.net.messages import To, act
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.util.rng import large_rand, rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import obj_vnum, raw_or_none, room_vnum
lazy from dbat.combat.death import die
lazy from dbat.commands.objects import CmdGet
lazy from dbat.systems.class_ import level_exp
lazy from dbat.systems.local_limits import gain_exp, is_full_of_exp

__all__ = [
    "DEALING_SHARE", "NOTHING_TO_LEARN", "TAKING_SHARE", "earner", "kill_gain", "kill_points", "kill_worth",
    "learn_from_hit", "lessons_on", "saiyan_gain", "slay", "solo_gain", "spar_gain", "take_spoils",
]  # fmt: skip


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


def kill_gain(ch: Character, victim: Character, *, blow_counted: bool = False) -> None:
    """The experience for a kill. blow_counted: the killing blow was a hit, which counted in the fight's lessons
    already; otherwise (a beheading, a liquefying, poison) what was left of the victim is counted as that blow."""
    if not blow_counted and lessons_on(ch) and not earner(ch).is_npc():
        learn_from_hit(ch, victim, victim.current_power_level())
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


def earner(ch: Character) -> Character:
    """Who gains by what ch does: ch, or for a clone its maker."""
    return ch.original if ch.is_npc() and ch.original is not None else ch


def _solo_worth(ch: Character, victim: Character) -> int:
    """A kill's experience before its nature counts: by the victim's, as strong as ch is."""
    return _by_strength(ch, victim, min(2000000, victim.exp), _WEAKER, veteran=0.04)


def _as_earned(ch: Character, victim: Character, exp: int) -> int:
    """exp as ch earns it: by their nature, the victim's kaioken and their gear; at least 1."""
    exp = _by_nature(ch, victim, exp)
    if has_flag(victim, MobFlag.KNOWKAIO):
        exp = add_share(exp, 0.25)
    return max(ch.gear_experience(exp), 1)


def kill_worth(ch: Character, victim: Character) -> int:
    """What killing victim alone is worth to ch (no clone: who earns, see earner()), when ch did the work."""
    return _as_earned(ch, victim, _solo_worth(ch, victim))


# ---- combat lessons (PORT_HISTORY.md §8.20) ----

DEALING_SHARE: Final = 0.5  # of a foe's worth, paid as its whole health is taken while it can fight back
TAKING_SHARE: Final = 0.25  # of a foe's worth, paid as one's own whole health is lost to it


def lessons_on(ch: Character) -> bool:
    """Whether fights teach as they go (the game's combat_lessons switch)."""
    return ch.world.config_info.play.combat_lessons


def _lesson(mob: Character, player: Character) -> Lesson:
    return mob.world.combat_ledgers.setdefault(mob.id, {}).setdefault(player.id, Lesson())


def _due(cap: int, done: int, whole: int) -> int:
    """What of cap is earned by done out of whole (all of it, at most)."""
    return min(cap, cap * done // whole) if whole > 0 else 0


def _pay(ch: Character, gained: int) -> bool:
    """Pays ch a lesson; not if they can hold no more experience (it stays owed until they level). Whether it did."""
    if ch.total_level() >= 100:  # turned into PL, ki and stamina, which gain_exp tells on a line of their own
        gain_exp(ch, gained)
        ch.send("\r\n")
        return True
    if is_full_of_exp(ch, gained):
        return False
    ch.send(f"@D[@Y+ @G{add_commas(gained)} @mExp@D]@n\r\n")
    gain_exp(ch, gained, remind=False)
    return True


def learn_from_hit(attacker: Character, victim: Character, damage: int) -> None:
    """What a hit between a player and a mob teaches the player, before it lands: a share of the mob's worth by the
    share of its health taken while it could fight back, or by the share of their own health lost to it. Each is
    capped, per mob, at its share of the mob's worth. Fights between players teach nothing this way."""
    if damage <= 0 or not lessons_on(attacker):
        return
    learner = earner(attacker)
    if not learner.is_npc() and victim.is_npc() and victim.original is None:
        _learn_by_dealing(learner, attacker, victim, damage)
    elif attacker.is_npc() and attacker.original is None and not victim.is_npc():
        _learn_by_taking(victim, attacker, damage)


def _learn_by_dealing(learner: Character, body: Character, mob: Character, damage: int) -> None:
    """learner (or their clone, the body) hits mob."""
    dealt = min(damage, mob.current_power_level())
    if dealt <= 0 or learner.in_arena():
        return
    lesson = _lesson(mob, learner)
    lesson.dealt += dealt
    if not can_threaten(mob, body):
        return
    lesson.threatened += dealt
    due = _due(int(kill_worth(learner, mob) * DEALING_SHARE), lesson.threatened, mob.effective_maximum_power_level())
    if due > lesson.paid_dealing and _pay(learner, due - lesson.paid_dealing):
        lesson.paid_dealing = due


def _learn_by_taking(player: Character, mob: Character, damage: int) -> None:
    taken = min(damage, player.current_power_level())
    if taken <= 0 or player.in_arena():
        return
    lesson = _lesson(mob, player)
    lesson.taken += taken
    due = _due(int(kill_worth(player, mob) * TAKING_SHARE), lesson.taken, player.effective_maximum_power_level())
    if due > lesson.paid_taking and _pay(player, due - lesson.paid_taking):
        lesson.paid_taking = due


NOTHING_TO_LEARN: Final = "@RThey never stood a chance against you. There's nothing to learn from that.@n\r\n"


def _threat_ratio(body: Character, victims_side: list[Character], victim: Character) -> float:
    """How much of the damage those on victims_side (by who earns) dealt victim was dealt while it could fight back:
    by a mob's ledger, or for a player (who keeps none) whether they could as they fell, fighting body."""
    if not victim.is_npc() or victim.original is not None:
        return 1.0 if can_threaten(victim, body) else 0.0
    ledger = victim.world.combat_ledgers.get(victim.id, {})
    lessons = [ledger[who.id] for who in victims_side if who.id in ledger]
    dealt = sum(lesson.dealt for lesson in lessons)
    return sum(lesson.threatened for lesson in lessons) / dealt if dealt else 0.0


def _victory_share(exp: int, ratio: float, victim: Character) -> int:
    """What is left of a kill's experience when fights teach as they go: of a mob, the half not taught during the
    fight; of a player, all of it; either by the share of the damage dealt while the victim could fight back (at
    least 1, if any was)."""
    if ratio <= 0:
        return 0
    kept = 1 - DEALING_SHARE if victim.is_npc() and victim.original is None else 1.0
    return max(1, int(exp * kept * ratio))


def solo_gain(ch: Character, victim: Character) -> None:
    body, ch = ch, earner(ch)
    exp = _solo_worth(ch, victim)
    if victim.lasthit not in (0, ch.idnum):
        ch.send("@RYou didn't do most of the work for this victory.@n\r\n")
        exp = 1
    exp = lost = _as_earned(ch, victim, exp)
    if lessons_on(ch) and not ch.is_npc():
        exp = _victory_share(exp, _threat_ratio(body, [ch], victim), victim)
        if exp <= 0:
            ch.send(NOTHING_TO_LEARN)
    if exp > 1:
        ch.send(f"You receive {add_commas(exp)} experience points.\r\n")
    elif exp == 1 or not lessons_on(ch) or ch.is_npc():
        ch.send("You receive one lousy experience point. That fight was hardly worth it...\r\n")
    if not ch.is_npc() and exp > 0:
        gain_exp(ch, exp)
    gain_exp(victim, -lost if victim.is_npc() else -(lost // 5))


def _group_gain(ch: Character, victim: Character) -> None:
    g = ch.world
    leader = ch.master or ch
    levels = members = 0
    if has_flag(leader, AffFlag.GROUP) and leader.in_room == ch.in_room:
        levels = leader.total_level()
        members = 1
    for fol in leader.followers:
        if has_flag(fol, AffFlag.GROUP) and fol.in_room == ch.in_room:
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
    sharing = [who for who in (leader, *leader.followers) if has_flag(who, AffFlag.GROUP) and who.in_room == ch.in_room]
    ratio = _threat_ratio(ch, [earner(who) for who in sharing], victim) if lessons_on(ch) else 1.0
    _share_gain(leader, base, victim, ratio)
    for fol in leader.followers:
        if has_flag(fol, AffFlag.GROUP) and fol.in_room == ch.in_room:
            _share_gain(fol, base, victim, ratio)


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


def _share_gain(ch: Character, base: int, victim: Character, ratio: float) -> None:
    """One of a group's share of the experience; ratio: the share of the group's damage dealt while the victim could
    fight back (when fights teach as they go)."""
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
    taught = lessons_on(ch) and not ch.is_npc()
    if taught:
        share = _victory_share(share, ratio, victim)
    if taught and share <= 0:
        ch.send(NOTHING_TO_LEARN)
        return
    if share > 1:
        ch.send(f"You receive your share of experience -- {add_commas(share)} points.\r\n")
    else:
        ch.send("You receive your share of experience -- one measly little point!\r\n")
    gain_exp(ch, share)


def _leaders_gift(ch: Character, share: int) -> int:
    """What the leader's sensei gives each of the group for a kill: the share of experience, as it changes it."""

    def told(gift: str) -> None:
        ch.send(f"You receive a bonus from your group's leader! @D[@G{gift}@D]@n\r\n")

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
        ch.send(f"You receive a bonus from your group's leader! @D[@G{gift}@D]@n\r\n")

    if ch.race is not Race.ANDROID:
        ch.gain_health_percent(0.01, True)
        ch.gain_ki_percent(0.01, True)
        ch.gain_stamina_percent(0.01, True)
    elif has_flag(leader, PlayerFlag.ABSORB):
        ch.gain_ki_percent(0.02, True)
        ch.gain_stamina_percent(0.02, True)
        told("2% ST/Ki Recovered!")
    elif has_flag(leader, PlayerFlag.REPAIR):
        ch.gain_health_percent(0.02, True)
        told("2% PL Repaired")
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
        g.send_to_imm(
            f"[PK] {killer.display_name()} killed {ch.display_name()} at room [{raw_or_none(killer.in_room)}]\r\n",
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
        killer.send(f"@D[@G+{points} @BPS@D]@n\r\n")


def _upgrade_points(ch: Character, killer: Character) -> None:
    table = _UPGRADES_REPAIR if has_flag(killer, PlayerFlag.REPAIR) else _UPGRADES
    above = killer.total_level() - ch.total_level()
    points, unit = next((points, unit) for more, points, unit in table if above > more)
    if not points:
        killer.send("@D[@G+0 @mUpgrade Point @r-WEAK-@D]@n\r\n")
        return
    killer.upgrade += points
    killer.send(f"@D[@G+{points} @mUpgrade {unit}@D]@n\r\n")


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
    ch.send(f"@D[@YSaiyan @RBlood@D] @WYou feel {feels}. @D[@G+{add_commas(gain)}@D]@n\r\n")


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
    room = ch.world.room(ch.in_room)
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


def _too_few_sessions(cost: int) -> str:
    return f"@RYou need at least {cost} Practice Sessions in order to gain while sparring here.@n\r\n"


def spar_gain(ch: Character, vict: Character, sort: DamageSort, dmg: int) -> None:
    """What two who spar gain by a hit: the attacker, and the one hit if both are players."""
    if ch.is_npc():
        return
    cost = 2
    if _working_out(ch):
        cost += 2 if _in_hbtc(ch) else 1
    difference = 0 if vict.is_npc() else abs(ch.total_level() - vict.total_level())
    if _attacker_gain(ch, vict, sort, dmg, cost, difference) and not vict.is_npc():
        _defender_gain(ch, vict, dmg, cost, difference)


def _attacker_gain(ch: Character, vict: Character, sort: DamageSort, dmg: int, cost: int, difference: int) -> bool:
    """Whether the one hit may gain too: not if their levels are too far apart."""
    g = ch.world
    hard = dmg > vict.effective_maximum_power_level() // 10
    chance = _relaxed(ch, rand_number(g, 20, 100) if hard else rand_number(g, 1, 75))
    mult = _gravity(ch, ch)
    shoulders = ch.equipment[WearSlot.SHOULDERS]
    if shoulders is not None and shoulders.item_number == WEIGHTED_SHOULDERS:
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
        return True
    worth = _spar_worth(ch.total_level())
    gain = int(int(worth * 0.7) * 1.5) if vict.is_npc() else large_rand(g, int(worth * 0.7), worth)
    if difference >= 51:
        ch.send(TOO_DIFFERENT)
        return False
    gain = _level_cut(gain, difference)
    bonus = 1
    if not vict.is_npc() and has_flag(vict, PrefFlag.INSTRUCT) and vict.practice_points > 10:
        vict.send("You instruct them in proper fighting techniques and strategies.\r\n")
        act("You take $N's instruction to heart and gain more experience.\r\n", ch, vict=vict, to=To.ACTOR)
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
        ch.send(_too_few_sessions(cost))
        return True
    ch.practice_points -= cost
    gain *= bonus
    gain_exp(ch, gain)
    ch.send(f"@D[@Y+ @G{add_commas(gain)} @mExp@D]@n ")
    if not vict.is_npc():
        if sort is DamageSort.PHYSICAL and rand_number(g, 1, 5) >= 4:
            ch.send(f"@D[@Y+ @R{add_commas(power) if power > 0 else 'SOFT-CAP'} @rPL@D]@n ")
            ch.gain_base_power_level(power, False)
        elif sort is DamageSort.KI and rand_number(g, 1, 5) >= 4:
            ch.send(f"@D[@Y+ @C{add_commas(ki) if ki > 0 else 'SOFT-CAP'} @cKi@D]@n ")
            ch.gain_base_ki(ki, False)
    ch.send(f"@D[@R- @M{cost} @mPS@D]@n ")
    ch.send("\r\n")
    return True


def _defender_gain(ch: Character, vict: Character, dmg: int, cost: int, difference: int) -> None:
    g = ch.world
    hard = dmg > vict.effective_maximum_power_level() // 4
    chance = _relaxed(vict, rand_number(g, 1, 100) if hard else rand_number(g, 1, 70))
    mult = _gravity(vict, ch)
    low, high = 0.4, 0.8
    if has_flag(g.room(vict.in_room), RoomFlag.WORKOUT) or has_flag(g.room(ch.in_room), RoomFlag.HBTC):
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
        vict.send(_too_few_sessions(cost))
        return
    vict.practice_points -= cost
    vict.send(f"@D[@Y+ @G{add_commas(gain)} @mExp@D]@n ")
    gain_exp(vict, vict.gear_experience(gain))
    if rand_number(g, 1, 5) >= 4:
        vict.send(f"@D[@Y+ @G{add_commas(stamina) if stamina > 0 else 'SOFT-CAP'} @gSt@D]@n ")
        vict.gain_base_stamina(stamina, False)
    vict.send(f"@D[@R- @M{cost} @mPS@D]@n ")
    vict.send("\r\n")
