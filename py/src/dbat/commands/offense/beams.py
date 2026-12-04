"""The beams."""

from __future__ import annotations

from dbat.combat.arith import add_share, tier
from dbat.combat.engine.ki import Absorbed, KiAttack, Scatter
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, Outcome
from dbat.commands.base import Name
from dbat.commands.movement import do_simple_move
from dbat.commands.offense.texts import beams as texts
from dbat.consts import (
    PULSE_2SEC,
    PULSE_3SEC,
    AffFlag,
    Direction,
    Position,
)
from dbat.entities.flags import has_flag
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.systems.combat import handle_multihit
from dbat.util.rng import rand_number

__all__ = [
    "CmdBeam",
    "CmdDodonpa",
    "CmdDualbeam",
    "CmdFinalflash",
    "CmdGalikgun",
    "CmdKamehameha",
    "CmdMasenko",
    "CmdTribeam",
]


class CmdGalikgun(KiAttack):
    names = (Name("galikgun", "galik"),)
    min_position = Position.FIGHTING
    skill = Skill.GALIK_GUN
    kind = AttackKind.GALIK_GUN
    title = "Galik Gun"
    text = texts.GALIKGUN
    share = 0.15
    least = 0.1
    cooldown = 6
    perfections = True
    block_improves = True
    absorbed_costs = Absorbed.ONE

    def landed(self) -> None:
        super().landed()
        handle_multihit(self.g, self.ch, self.vict)


class CmdFinalflash(KiAttack):
    names = ("finalflash",)
    min_position = Position.FIGHTING
    skill = Skill.FINAL_FLASH
    kind = AttackKind.FINAL_FLASH
    title = "Final Flash"
    text = texts.FINAL_FLASH
    share = 0.2
    least = 0.10
    cooldown = 7
    limb_chance = 180
    power_critical = True
    scatter = Scatter(damage=10, cap=90)


class CmdTribeam(KiAttack):
    names = (Name("tribeam", "tribe"),)
    priority = 10
    min_position = Position.FIGHTING
    skill = Skill.TRIBEAM
    kind = AttackKind.TRIBEAM
    title = "Tribeam"
    text = texts.TRIBEAM
    share = 0.2
    least = 0.10
    cooldown = 7
    limb_chance = 180
    scatter = Scatter(damage=10, cap=90)

    def bonus_damage(self) -> None:
        share = self.by_skill(0.20, 0.10, 0.05)
        if share is not None:
            self.dmg = int(self.dmg + self.ch.maximum_life_force() * share)

    def after_hit(self) -> None:
        if not self.vict.is_npc():
            self.vict.wait = PULSE_2SEC


class CmdDodonpa(KiAttack):
    names = (Name("dodonpa", "dodon"),)
    min_position = Position.FIGHTING
    skill = Skill.DODONPA
    kind = AttackKind.DODONPA
    title = "Dodonpa"
    text = texts.DODONPA
    share = 0.1
    least = 0.05
    cooldown = 6
    perfections = True

    def after_hit(self) -> None:
        if rand_number(self.g, 1, 3) == 2:
            self.vict.lose_ki(self.dmg // 4, 0)
            self.vict.send("@RYou feel some of your ki drained away by the attack!@n\r\n")

    def paid(self, outcome: Outcome) -> None:
        if outcome is not Outcome.OBJECT and self.ch.skill_perfection(Skill.DODONPA) == 3:
            self.ch.wait = PULSE_3SEC


class CmdMasenko(KiAttack):
    names = (Name("masenko", "masenk"),)
    priority = 10
    min_position = Position.FIGHTING
    skill = Skill.MASENKO
    kind = AttackKind.MASENKO
    title = "Masenko"
    text = texts.MASENKO
    share = 0.15
    least = 0.05
    cooldown = 6
    perfections = True
    absorbed_costs = Absorbed.ALL

    def bonus_damage(self) -> None:
        ch = self.ch
        if ch.skill(Skill.MASENKO) >= 100:
            self.dmg = add_share(self.dmg, 0.08)
        if ch.sensei is Sensei.PICCOLO:
            share = tier(ch.skill_base(Skill.FIGHTING_ARTS), ((100, 0.08), (60, 0.05), (40, 0.03)))
            if share is not None:
                self.dmg = int(self.dmg + (ch.maximum_ki() * share))

    def after_hit(self) -> None:
        if rand_number(self.g, 1, 2) == 2 and not has_flag(self.vict, AffFlag.SANCTUARY):
            self.vict.send("@RThe attack seems to have taken a toll on your stamina!@n\r\n")
            self.vict.lose_stamina(self.dmg // 4, 0)


class CmdKamehameha(KiAttack):
    names = (Name("kamehameha", "kame"),)
    min_position = Position.FIGHTING
    skill = Skill.KAMEHAMEHA
    kind = AttackKind.KAMEHAMEHA
    title = "KameHameHa Wave"
    text = texts.KAMEHAMEHA
    share = 0.15
    least = 0.05
    cooldown = 6
    perfections = True
    block_improves = True
    absorbed_costs = Absorbed.ALL

    def paid(self, outcome: Outcome) -> None:
        if outcome is Outcome.ABSORBED:
            return
        self.refund(0.25)
        if self.ch.skill_perfection(Skill.KAMEHAMEHA) == 3:
            self.ch.wait = PULSE_3SEC


class CmdDualbeam(KiAttack):
    names = (Name("dualbeam", "dualbea"),)
    min_position = Position.FIGHTING
    skill = Skill.DUAL_BEAM
    kind = AttackKind.DUAL_BEAM
    title = "Dualbeam"
    text = texts.DUALBEAM
    share = 0.1
    least = 0.05
    cooldown = 6

    def resolve(self) -> None:
        """Two shots, the second a fifth less likely to land; the last is paid for, or the one that leaves them down."""
        vict = self.vict
        if (has_flag(vict, AffFlag.SPIRIT) or vict.current_power_level() <= 0) and not vict.is_npc():
            return
        self.pays = False
        if self.shoot() is Outcome.HIT and vict.current_power_level() <= 0:
            self.pay(Outcome.HIT)
            return
        self.pays = True
        self.chance -= self.chance // 5
        self.shoot()

    def locate(self) -> int:
        """Those skilled in it can find the head."""
        place = super().locate()
        least = self.by_skill(60, 80, 95)
        return 2 if least is not None and rand_number(self.g, 1, 100) >= least else place


class CmdBeam(KiAttack):
    names = (Name("beam", "bea"),)
    min_position = Position.FIGHTING
    skill = Skill.BEAM
    kind = AttackKind.BEAM
    title = "beam"
    text = texts.BEAM
    share = 0.1
    least = 0.01
    cooldown = 5
    needs_free_hand = True
    block_improves = True
    limb_chance = 195
    absorbed_costs = Absorbed.ONE
    scatter = Scatter(explosion="")

    def paid(self, outcome: Outcome) -> None:
        """A master's can push them away."""
        if outcome is not Outcome.HIT:
            return
        g, ch, vict = self.g, self.ch, self.vict
        roll = rand_number(g, 1, 100)
        if (
            vict.current_power_level() <= 0
            or self.dmg <= vict.effective_maximum_power_level() // 4
            or (tier(self.roll, ((100, 20), (75, 10), (50, 5))) or 0) < roll
        ):
            return
        rand_number(g, 0, len(Direction))  # (a roll that comes to nothing: the first way open is taken)
        way = next((d for d in Direction if vict.can_go(d)), None)
        if way is not None:
            self.tell(texts.BEAM_PUSHES)
            do_simple_move(g, vict, way, True)
        else:
            self.tell(texts.BEAM_SLAMS)
            self.dmg *= 2
            Hit(ch, vict, self.dmg, DamageSort.KI, limb_chance=195, leg=True).deal()
