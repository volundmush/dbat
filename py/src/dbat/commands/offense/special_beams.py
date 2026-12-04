"""The special beams."""

from __future__ import annotations

from typing import Final

from dbat.combat.accuracy import critical
from dbat.combat.arith import add_share
from dbat.combat.engine.ki import Absorbed, KiAttack, Scatter
from dbat.combat.kinds import AttackKind, HitSpot, Outcome
from dbat.commands.base import Name
from dbat.commands.offense.texts import special_beams as texts
from dbat.consts import (
    PULSE_3SEC,
    AffFlag,
    BonusTrait,
    ExtraFlag,
    Position,
    act_to,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import room_get_geffect, room_set_geffect
from dbat.net.messages import act, act_target, send_to_room
from dbat.races import Race
from dbat.skills import Skill
from dbat.systems.techniques import tech_handle_burn
from dbat.util.rng import rand_number
from dbat.vnum import obj_vnum

__all__ = ["CmdDeathbeam", "CmdHonoo", "CmdKousengan", "CmdPsychic", "CmdSbc", "CmdSeishou", "in_flames", "shock_mind"]


GLACIER_WALL: Final = obj_vnum(79)
RUBY: Final = obj_vnum(6600)


def ruby_flares(ch: Character) -> bool:
    """Whether they had a hot ruby, which aids fire; spent."""
    g = ch.world
    ruby = next((o for o in ch.inventory if obj_get_vnum(g, o) == RUBY and has_flag(o, ExtraFlag.HOT)), None)
    if ruby is None:
        return False
    act(g, "@RYour $p@R flares up and disappears. Your fire attack has been aided!@n", True, ch, ruby, None,
        act_target(act_to.actor))  # fmt: skip
    act(g, "@R$n's@R $p@R flares up and disappears!@n", True, ch, ruby, None, act_target(act_to.room))
    ruby.extract()
    return True


def in_flames(attack: KiAttack) -> None:
    """What fire does to them, and a ruby to the fire."""
    vict = attack.vict
    if ruby_flares(attack.ch):
        attack.dmg = add_share(attack.dmg, 0.2)
    if vict.has_bonus(BonusTrait.FIREPROOF):
        attack.dmg = add_share(attack.dmg, -0.4)
    elif vict.has_bonus(BonusTrait.FIRE_PRONE):
        attack.dmg = add_share(attack.dmg, 0.4)
    set_flag(vict, AffFlag.ASHED, True)


def shock_mind(vict: Character) -> None:
    """The victim's mind may be shocked."""
    g = vict.world
    if not has_flag(vict, AffFlag.SHOCKED) and rand_number(g, 1, 4) == 4 and not has_flag(vict, AffFlag.SANCTUARY):
        act(g, "@MYour mind has been shocked!@n", True, vict, None, None, act_target(act_to.actor))
        act(g, "@M$n@m's mind has been shocked!@n", True, vict, None, None, act_target(act_to.room))
        set_flag(vict, AffFlag.SHOCKED, True)


class CmdHonoo(KiAttack):
    names = (Name("honoo", "hono"),)
    min_position = Position.FIGHTING
    skill = Skill.HONOO
    kind = AttackKind.HONOO
    title = "Honoo"
    text = texts.HONOO
    share = 0.125
    least = 0.1
    cooldown = 6
    needs_arms = False
    perfections = True
    absorbed_costs = Absorbed.ONE

    def locate(self) -> int:
        place = super().locate()
        in_flames(self)
        return place

    def after_hit(self) -> None:
        tech_handle_burn(self.g, self.ch, self.vict, 3)

    def paid(self, outcome: Outcome) -> None:
        if outcome in (Outcome.SPENT, Outcome.HIT):
            self.evaporate()
        if outcome is Outcome.HIT:
            set_flag(self.vict, AffFlag.ASHED, False)

    def finish(self, outcome: Outcome) -> None:
        if outcome not in (Outcome.SPENT, Outcome.HIT):
            self.evaporate()

    def evaporate(self) -> None:
        """The water where they are."""
        g, here = self.g, self.ch.in_room
        depth = room_get_geffect(g, here)
        if depth < -1:
            send_to_room(g, here, "The water surrounding the area evaporates some!\r\n")
            room_set_geffect(g, here, depth + 1)
        elif depth == -1:
            send_to_room(g, here, "The water surrounding the area evaporates completely away!\r\n")
            room_set_geffect(g, here, 0)

    def object_damage(self) -> int:
        return super().object_damage() * (3 if obj_get_vnum(self.g, self.obj) == GLACIER_WALL else 1)


class CmdPsychic(KiAttack):
    names = (Name("psychic", "psychi"),)
    min_position = Position.FIGHTING
    skill = Skill.PSYCHIC_BLAST
    kind = AttackKind.PSYCHIC_BLAST
    title = "Psychic Blast"
    text = texts.PSYCHIC_BLAST
    share = 0.125
    least = 0.1
    cooldown = 6
    perfections = True
    absorbed_costs = Absorbed.ONE

    def after_hit(self) -> None:
        vict = self.vict
        if vict.charge > 0 and rand_number(self.g, 1, 3) == 2:
            vict.charge = max(0, vict.charge - self.dmg // 5)
            vict.send("@RYou lose some of your charged ki!@n\r\n")
        shock_mind(self.vict)


class CmdSbc(KiAttack):
    names = ("sbc",)
    min_position = Position.FIGHTING
    skill = Skill.SPECIAL_BEAM_CANNON
    kind = AttackKind.SPECIAL_BEAM_CANNON
    title = "Special Beam Cannon"
    text = texts.SPECIAL_BEAM_CANNON
    share = 0.15
    least = 0.05
    cooldown = 7
    blockable = False
    limb_chance = 180
    scatter = Scatter(damage=10, cap=90)


class CmdKousengan(KiAttack):
    names = ("kousengan",)
    min_position = Position.FIGHTING
    skill = Skill.KOUSENGAN
    kind = AttackKind.KOUSENGAN
    title = "kousengan"
    text = texts.KOUSENGAN
    share = 0.05
    least = 0.01
    cooldown = 5
    not_while_singing = True
    needs_arms = False
    targets_first = True
    dodge_kind = AttackKind.DEATHBEAM
    power_critical = True
    surer = 15

    def bonus_damage(self) -> None:
        """A barrier weakens it."""
        if has_flag(self.vict, AffFlag.SANCTUARY):
            self.dmg = int(self.dmg * critical(self.ch, HitSpot.ARM))

    def after_hit(self) -> None:
        vict = self.vict
        if not has_flag(vict, AffFlag.BURNED) and rand_number(self.g, 1, 4) == 3 and vict.race is not Race.DEMON:
            vict.send("@RYou are burned by the attack!@n\r\n")
            self.send("@RThey are burned by the attack!@n\r\n")
            set_flag(vict, AffFlag.BURNED, True)


class CmdDeathbeam(KiAttack):
    names = (Name("deathbeam", "deathbea"),)
    min_position = Position.FIGHTING
    skill = Skill.DEATHBEAM
    kind = AttackKind.DEATHBEAM
    title = "Deathbeam"
    text = texts.DEATHBEAM
    share = 0.1
    least = 0.05
    cooldown = 5
    perfections = True
    surer = 15

    def after_hit(self) -> None:
        if self.vict.current_power_level() >= 2:
            share = self.by_skill(0.4, 0.2, 0.05)
            if share is not None:
                self.vict.lose_life_force(int(self.dmg * share), -1)

    def paid(self, outcome: Outcome) -> None:
        if self.ch.skill_perfection(Skill.DEATHBEAM) == 3:
            self.ch.wait = PULSE_3SEC


class CmdSeishou(KiAttack):
    names = (Name("seishou", "seisho"),)
    min_position = Position.FIGHTING
    skill = Skill.SEISHOU_ENKO
    kind = AttackKind.SEISHOU_ENKO
    title = "Seishou Enko"
    text = texts.SEISHOU
    share = 0.15
    least = 0.05
    cooldown = 4
    avoid_die = 130
    not_while_singing = True
    needs_arms = False
    blockable = False
    limb_chance = 0
    hurts_legs = False
    obj_kind = AttackKind.BEAM
    scatter = None

    def cost(self, outcome: Outcome) -> float:
        return self.uses if outcome is Outcome.HIT else self.uses / 4

    def bonus_damage(self) -> None:
        if self.ch.moltlevel >= 150:
            self.dmg *= 2

    def locate(self) -> int:
        return (1, 2, 2, 2, 3, 4, 5)[rand_number(self.g, 1, 7) - 1]
