"""Combos: a run of strikes, each the one asked for; and the blow that follows another at once."""

from __future__ import annotations

import math
from functools import cache
from typing import Final

from dbat.combat.arith import add_share, tier
from dbat.combat.kinds import AttackKind
from dbat.consts import PlayerFlag
from dbat.entities import Character
from dbat.entities.flags import set_flag
from dbat.net.messages import ActMessages, act_triple
from dbat.races import Race
from dbat.skills import Skill
from dbat.util.rng import axion_dice, rand_number
lazy from dbat.commands.base import Command
lazy from dbat.commands.offense.attack import CmdAttack
lazy from dbat.commands.offense.melee import CmdElbow, CmdKick, CmdKnee, CmdPunch, CmdRoundhouse, CmdUppercut
lazy from dbat.commands.offense.melee_special import CmdBash, CmdHeadbutt, CmdHeeldrop, CmdSlam, CmdTailwhip

__all__ = ["combo_damage", "combo_goes_on", "combo_mastery", "multihit"]

K = AttackKind  # (for the tables)

_SKILLS: Final = {
    K.PUNCH: Skill.PUNCH, K.KICK: Skill.KICK, K.KNEE: Skill.KNEE, K.ELBOW: Skill.ELBOW, K.ROUNDHOUSE: Skill.ROUNDHOUSE,
    K.SLAM: Skill.SLAM, K.UPPERCUT: Skill.UPPERCUT, K.TAILWHIP: Skill.TAILWHIP, K.BASH: Skill.BASH,
    K.HEADBUTT: Skill.HEADBUTT, K.HEELDROP: Skill.HEELDROP,
}  # fmt: skip


def combo_mastery(ch: Character) -> int:
    """How many blows a combo can have before it finishes: more for each strike mastered."""
    count = 22 + sum(1 for skill in _SKILLS.values() if ch.skill(skill) >= 100)
    if count == 26:
        return count + 1
    return count + 2 if count >= 27 else count


# What a combo of so many blows adds to damage: the share of it for each blow, and the times it is had again
_DAMAGE: Final = ((30, (0.15, 12)), (20, (0.1, 10)), (10, (0.1, 5)), (6, (0.1, 1.5)), (2, (0.05, 0.2)))


def combo_damage(ch: Character, damage: int, finishes: bool) -> int:
    if finishes:
        return damage * 15
    shares = tier(ch.combhits, _DAMAGE)
    if shares is None:
        return 0
    each, times = shares
    bonus = int(damage * (ch.combhits * each))
    return bonus + damage * times if isinstance(times, int) else int(bonus + damage * times)


# What a combo asks for next, by a roll of 1 to the die: (up to this roll, the strikes that may be, tried in order). One
# is asked for if they know it and, for one with odds (die, needed), that comes up too; if none is, it is rolled again.
type _Ask = tuple[AttackKind, int, int]
type _Asks = tuple[int, tuple[tuple[int, tuple[_Ask, ...]], ...]]


def _asks(*kinds: AttackKind, die: int = 0, needed: int = 0) -> tuple[_Ask, ...]:
    return tuple((kind, die, needed) for kind in kinds)


_FIRST: Final[_Asks] = (24, (
    (5, _asks(K.PUNCH)), (10, _asks(K.KICK)), (14, _asks(K.ELBOW)), (17, _asks(K.KNEE)), (19, _asks(K.ROUNDHOUSE)),
    (21, _asks(K.UPPERCUT)), (22, _asks(K.HEELDROP)), (23, ()), (24, _asks(K.SLAM)),
))  # fmt: skip
_RARE: Final = _asks(K.BASH, K.TAILWHIP, K.HEADBUTT, die=2, needed=2)
_NEXT: Final[tuple[tuple[int, _Asks], ...]] = (  # by how many blows there have been
    (20, (34, (
        (8, _asks(K.ELBOW)), (16, _asks(K.KNEE)), (21, _asks(K.UPPERCUT)), (26, _asks(K.ROUNDHOUSE)),
        (34, (*_RARE, *_asks(K.HEELDROP, K.SLAM))),
    ))),
    (15, (36, (
        (10, _asks(K.ELBOW)), (20, _asks(K.KNEE)), (23, _asks(K.PUNCH)), (24, ()), (27, _asks(K.KICK)), (28, ()),
        (30, _asks(K.UPPERCUT)), (34, _asks(K.ROUNDHOUSE)), (35, (*_RARE, *_asks(K.SLAM))),
        (36, (*_RARE, *_asks(K.HEELDROP))),
    ))),
    (10, (34, (
        (5, _asks(K.ELBOW)), (10, _asks(K.KNEE)), (18, _asks(K.PUNCH)), (26, _asks(K.KICK)), (29, _asks(K.UPPERCUT)),
        (31, _asks(K.ROUNDHOUSE)), (33, (*_RARE, *_asks(K.SLAM))), (34, (*_RARE, *_asks(K.HEELDROP))),
    ))),
    (5, (30, (
        (4, _asks(K.ELBOW)), (8, _asks(K.KNEE)), (18, _asks(K.PUNCH)), (22, _asks(K.TAILWHIP, die=3, needed=2)),
        (23, _asks(K.BASH, die=3, needed=2)), (25, _asks(K.HEADBUTT, die=3, needed=2)),
        (26, _asks(K.HEELDROP, die=3, needed=3)), (27, _asks(K.SLAM, die=3, needed=3)), (28, _asks(K.KICK)),
        (29, _asks(K.UPPERCUT)), (30, _asks(K.ROUNDHOUSE)),
    ))),
    (0, (30, (
        (3, _asks(K.ELBOW)), (6, _asks(K.KNEE)), (10, _asks(K.UPPERCUT, die=2, needed=2)),
        (14, _asks(K.ROUNDHOUSE, die=2, needed=2)), (18, _asks(K.PUNCH)),
        (22, _asks(K.BASH, K.TAILWHIP, K.HEADBUTT, K.HEELDROP, K.SLAM, die=3, needed=2)), (30, _asks(K.KICK)),
    ))),
)  # fmt: skip

_AN: Final = (K.ELBOW, K.UPPERCUT)


def _ask(ch: Character, asks: _Asks) -> AttackKind | None:
    """A strike they know, set as the one asked for; None if they know none of them."""
    die, rows = asks
    if not any(ch.skill(_SKILLS[kind]) > 0 for _, kinds in rows for kind, _, _ in kinds):
        return None
    while True:
        roll = rand_number(ch.world, 1, die)
        for kind, odds, needed in next(kinds for upto, kinds in rows if roll <= upto):
            if ch.skill(_SKILLS[kind]) > 0 and (not odds or rand_number(ch.world, 1, odds) == needed):
                ch.combo = kind
                return kind


def _end(ch: Character) -> None:
    ch.combo = None
    ch.combhits = 0


def combo_goes_on(ch: Character, vict: Character) -> bool:
    """Whether the strike just made was the one asked for, and another is; if none was, one may be."""
    if ch.is_npc():
        return False
    last = ch.last_blow
    if last is None or not last.physical:
        if ch.combo is not None:
            ch.send("@RYou have cut your combo short with the wrong attack!@n\r\n")
        _end(ch)
        return False
    if sum(1 for skill in _SKILLS.values() if ch.skill(skill) >= 1) < 3:
        return False
    if ch.combo is None and rand_number(ch.world, 1, 100) > _chance_of_none(ch, vict, last):
        kind = _ask(ch, _FIRST)
        if kind is None:
            return False
        ch.send("@GYou have a chance for a COMBO! Try {}@R {} @Gnext!@n\r\n", "an" if kind in _AN else "a", kind.label)
        return False
    if last is not ch.combo:
        if ch.combo is not None:
            ch.send("@GCombo failed! Try harder next time!@n\r\n")
        _end(ch)
        return False
    ch.combhits += 1
    if ch.combhits > combo_mastery(ch):
        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Combo FINISHED for massive damage@G!@n\r\n", ch.combhits)
        return False
    _, asks = next(row for row in _NEXT if ch.combhits >= row[0])
    kind = _ask(ch, asks)
    if kind is None:
        _end(ch)
        return False
    ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try {}@G!@n\r\n", ch.combhits, _named(kind))
    return True


def _named(kind: AttackKind) -> str:
    if kind is K.BASH:
        return "bash"
    return f"an@R {kind.label}" if kind in _AN else f"a @R{kind.label}"


def _chance_of_none(ch: Character, vict: Character, last: AttackKind) -> int:
    """What a roll of 1 to 100 must beat for one to start: the faster, and the plainer the strike, the less."""
    mine, theirs = int(ch.speed()), int(vict.speed())
    percent = mine / theirs * 100.0 if theirs != 0 else math.inf
    if percent < 1:
        faster = 1
    elif percent > 100:
        faster = 100
    else:
        faster = int(percent)
    chance = max(100 - faster, 1) + 25
    if last in (K.PUNCH, K.KICK):
        chance -= 10
    elif last in (K.ELBOW, K.KNEE):
        chance -= 5
    return chance


# ---- one blow after another ----


# What each strike is repeated by, and whether it counts as a second throw in a combo
@cache
def _strikes() -> dict[AttackKind | None, tuple[type[Command], bool]]:
    return {
        K.PUNCH: (CmdPunch, False), K.KICK: (CmdKick, False), K.ELBOW: (CmdElbow, False), K.KNEE: (CmdKnee, False),
        K.ROUNDHOUSE: (CmdRoundhouse, False), K.UPPERCUT: (CmdUppercut, False), K.SLAM: (CmdSlam, True),
        K.HEELDROP: (CmdHeeldrop, True), K.BASH: (CmdBash, True), K.HEADBUTT: (CmdHeadbutt, False),
        K.TAILWHIP: (CmdTailwhip, True),
    }  # fmt: skip


_AGAIN: Final = ActMessages(
    "@Y...in a lightning flash of speed you attack @y$N@Y again!@n",
    "@Y...in a lightning flash of speed @y$n@Y attacks YOU again!@n",
    "@Y...in a lightning flash of speed @y$n@Y attacks @y$N@Y again!@n",
    True,
)


def multihit(ch: Character, vict: Character) -> None:
    """A blow that landed may be followed by another at once: the one a combo asks for, or the same."""
    g = ch.world
    theirs = vict.aff_abils.dex + rand_number(g, 1, 15)
    mine = ch.aff_abils.dex + rand_number(g, -5, 5)
    if ch.throws >= 3:
        ch.throws = 0
        return
    if ch.throws == -1:
        ch.throws = 0
    if ch.race is Race.KONATSU:
        mine = int(mine * 1.5)
    if ch.has_genome(Race.KONATSU):
        mine = int(mine * 1.4)
    if ch.is_npc():
        mine = add_share(mine, -0.3)
    if ch.last_blow is K.WEAPON:
        mine = int(mine * 0.75)
    failure = 70
    less = tier(ch.skill(Skill.FIGHTING_ARTS), ((100, 0.1), (80, 0.08), (60, 0.06), (40, 0.04), (20, 0.02)))
    if less is not None:
        failure = add_share(failure, -less)
    if axion_dice(g, 0) < failure:
        theirs += 500
    if mine < theirs:
        return
    act_triple(_AGAIN, ch, None, vict)
    ch.throws += 1
    set_flag(ch, PlayerFlag.MULTIHIT, True)
    target = vict.display_name()
    if ch.combo is not None:
        command, counts_twice = _strikes()[ch.combo]
        command.run(ch, target)
        if counts_twice:
            ch.throws += 1
    elif ch.last_blow is K.WEAPON:
        CmdAttack.run(ch, target)
    else:  # (a punch, for an attack that isn't a strike)
        _strikes().get(ch.last_blow, (CmdPunch, False))[0].run(ch, target)
