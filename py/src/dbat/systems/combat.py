"""The Real Dragonball Battle System's utilities, as libs/dbat/src/systems/combat.cpp: what attacks share (hitting,
defending, damage and its types, hurting and dying, cooldowns, combos), and the area attacks' upkeep (huge_update,
homing_update)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from functools import cache

from dbat.combat.kinds import AttackKind
from dbat.consts import (
    PlayerFlag,
    act_to,
)
from dbat.entities import Character
from dbat.entities.flags import set_flag
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
lazy from dbat.commands.base import Command
lazy from dbat.commands.offense.attack import CmdAttack
lazy from dbat.commands.offense.melee import CmdElbow, CmdKick, CmdKnee, CmdPunch, CmdRoundhouse, CmdUppercut
lazy from dbat.commands.offense.melee_special import CmdBash, CmdHeadbutt, CmdHeeldrop, CmdSlam, CmdTailwhip
lazy from dbat.net.messages import act, act_target

__all__ = [
    "handle_multihit",
]


# The physical attacks a combo or the last attack repeats, by number: (command, whether it counts as a second throw in
# a combo)
@cache
def _physical_attacks() -> dict[AttackKind | None, tuple[type[Command], bool]]:
    return {
        AttackKind.PUNCH: (CmdPunch, False), AttackKind.KICK: (CmdKick, False), AttackKind.ELBOW: (CmdElbow, False), AttackKind.KNEE: (CmdKnee, False),
        AttackKind.ROUNDHOUSE: (CmdRoundhouse, False), AttackKind.UPPERCUT: (CmdUppercut, False), AttackKind.SLAM: (CmdSlam, True), AttackKind.HEELDROP: (CmdHeeldrop, True),
        AttackKind.BASH: (CmdBash, True), AttackKind.HEADBUTT: (CmdHeadbutt, False), AttackKind.TAILWHIP: (CmdTailwhip, True),
    }  # fmt: skip


def handle_multihit(g: GameWorld, ch: Character, vict: Character) -> None:
    perc = ch.aff_abils.dex
    prob = vict.aff_abils.dex

    # Let's give the victim a bit of automatic favor due to "luck"
    prob += rand_number(g, 1, 15)
    # Some otherwise inclined "luck" for the attacker
    perc += rand_number(g, -5, 5)

    if ch.throws >= 3:
        ch.throws = 0
        return
    if ch.throws == -1:
        ch.throws = 0

    # Racial bonuses
    if ch.race is Race.KONATSU:
        perc = int(perc * 1.5)
    if ch.has_genome(Race.KONATSU):
        perc = int(perc * 1.4)

    if ch.is_npc():
        perc = int(perc - perc * 0.3)

    # Weapons have less chance to multihit
    if ch.last_blow is AttackKind.WEAPON:
        perc = int(perc * 0.75)

    amt = 70

    style = ch.skill(Skill.FIGHTING_ARTS)
    for least, cut in ((100, 0.1), (80, 0.08), (60, 0.06), (40, 0.04), (20, 0.02)):
        if style >= least:
            amt = int(amt - amt * cut)
            break

    # Critical Failure
    if axion_dice(g, 0) < amt:
        prob += 500

    # Success!
    if perc >= prob:
        act(
            g,
            "@Y...in a lightning flash of speed you attack @y$N@Y again!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        act(
            g,
            "@Y...in a lightning flash of speed @y$n@Y attacks YOU again!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
        act(
            g,
            "@Y...in a lightning flash of speed @y$n@Y attacks @y$N@Y again!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.notvict),
        )
        ch.throws += 1
        set_flag(ch, PlayerFlag.MULTIHIT, True)
        buf = str_format("{}", vict.display_name())
        if ch.combo is not None:
            attack = _physical_attacks().get(ch.combo)
            if attack is not None:
                attack[0].run(ch, buf)
                if attack[1]:
                    ch.throws += 1
        elif ch.last_blow is AttackKind.WEAPON:
            CmdAttack.run(ch, buf)
        else:
            # Repeat the last physical attack command that was issued instead of always falling back to punch/kick.
            # (unknown / weapon attack: fall back to punch)
            _physical_attacks().get(ch.last_blow, (CmdPunch, False))[0].run(ch, buf)
