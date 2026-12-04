"""spiral: the spiral comet, blast upon blast from a vortex, each round (combat.rounds) after the first."""

from __future__ import annotations

from typing import ClassVar, Self

from dbat.combat.accuracy import cool_down, speed_edge
from dbat.combat.damage import attack_damage
from dbat.combat.defence import defences, defender_intercepts, evasion
from dbat.combat.engine.ki import KiAttack
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, HitSpot, Outcome
from dbat.commands.base import Command
from dbat.commands.offense.texts import spiral as texts
from dbat.consts import FindFlag, PlayerFlag, Position, act_to
from dbat.entities import Character
from dbat.entities.flags import set_flag
from dbat.net.messages import act, act_target
from dbat.skills import Skill
from dbat.systems.search import get_char_vis, search_target
from dbat.systems.techniques import tech_handle_zanzoken
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number

__all__ = ["CmdSpiral", "SpiralBlast"]


class SpiralBlast(KiAttack):
    """Each blast after the first."""

    skill = Skill.SPIRAL_COMET
    kind = AttackKind.SPIRAL_BLAST
    title = "Spiral Comet Blast"
    text = texts.BLAST
    share = 0.01
    least = 0.01
    avoid_die = 130
    block_tires = False
    block_kind = AttackKind.BEAM
    dodge_improves = False
    dodge_kind = AttackKind.SPIRAL_BLAST
    worn_first = True

    costs: ClassVar[float] = 0.05  # (more than what it does is worth)

    @classmethod
    def key(cls) -> str:
        return "spiral"

    @classmethod
    def fire(cls, ch: Character, vict: Character | None, roll: int) -> None:
        """One blast at vict, or whoever ch is fighting; or, for want of one or of charge, the vortex ends."""
        vict = vict if vict is not None else ch.fighting
        if vict is None:
            cls.end(ch, "@WHaving lost your target you slow down until your vortex disappears, and end your attack.@n")
        elif ch.charge <= 0:
            cls.end(
                ch, "@WHaving no more charged ki you slow down until your vortex disappears, and end your attack.@n"
            )
        else:
            blast: Self = cls(ch, "")
            blast.obj, blast.vict, blast.roll = None, vict, roll
            blast.uses, blast.minimum, blast.pays = cls.share, cls.least, True
            blast.at_victim()

    @staticmethod
    def end(ch: Character, why: str) -> None:
        g = ch.world
        act(g, why, True, ch, None, None, act_target(act_to.actor))
        act(g, "@C$n@W slows down until $s vortex disappears.@n", True, ch, None, None, act_target(act_to.room))
        set_flag(ch, PlayerFlag.SPIRAL, False)

    def at_victim(self) -> None:
        self.aim()
        if tech_handle_zanzoken(self.g, self.ch, self.vict, self.title):
            self.resolve()
        else:
            self.vanished()

    def aim(self) -> None:
        evaded = evasion(self.vict)
        self.needed = axion_dice(self.g, 0)
        evaded -= speed_edge(self.ch, self.vict)
        avoiding = defences(self.vict)
        self.avoiding, self.chance = avoiding.placed(self.vict, self.roll - min(max(evaded // 4, 0), 69))

    def gets_through(self) -> bool:
        return self.chance >= self.needed

    def cost(self, outcome: Outcome) -> float:
        return self.costs

    def blocked(self) -> None:
        self.tell(self.text.block)
        self.pay(Outcome.BLOCKED)
        damage = attack_damage(self.ch, AttackKind.BEAM, self.roll, 0.05) // 4
        Hit(self.ch, self.vict, damage, DamageSort.KI).deal()

    def locate(self) -> int:
        return rand_number(self.g, 1, 5)

    def critical(self) -> None:
        match self.spot:
            case HitSpot.HEAD:
                self.dmg *= 2
            case HitSpot.ARM | HitSpot.LEG:
                self.dmg //= 2
            case _:
                pass


class FirstBlast(SpiralBlast):
    kind = AttackKind.SPIRAL_COMET
    share = 0.5
    costs = 0.5


class CmdSpiral(Command):
    names = ("spiral",)
    priority = 10
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        word, _ = take_arg(self.args)
        if not ch.can_bear_gravity() or not ch.check_skill(Skill.SPIRAL_COMET) or not ch.limbs_usable(0):
            return
        if not word and ch.fighting is None:
            self.send("Direct it at who?\r\n")
            return
        if not ch.has_points_for(int(ch.maximum_ki() * 0.5), 0):
            return
        roll = ch.skill_for_attempt(Skill.SPIRAL_COMET)
        vict = get_char_vis(g, ch, search_target(word), FindFlag.CHAR_ROOM)
        if vict is None and (vict := ch.fighting) is None:
            self.send("Nothing around here by that name.")
            return
        if not ch.can_kill(vict, None, 3):
            return
        if defender_intercepts(vict, ch):
            vict = nn(vict.defender)
        set_flag(ch, PlayerFlag.SPIRAL, True)
        ch.improve_skill(Skill.SPIRAL_COMET, 0)
        to_char, to_room = texts.VORTEX
        act(g, to_char, True, ch, None, None, act_target(act_to.actor))
        act(g, to_room, True, ch, None, None, act_target(act_to.room))
        FirstBlast.fire(ch, vict, roll)
        cool_down(ch, 8)
