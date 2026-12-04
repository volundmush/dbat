"""Attacks with water: water razor, water spikes, koteiru bakuha."""

from __future__ import annotations

from dbat.combat.arith import tier
from dbat.combat.engine.ki import KiAttack
from dbat.combat.kinds import AttackKind, HitSpot, Outcome
from dbat.commands.base import Name
from dbat.commands.offense.texts import water as texts
from dbat.consts import (
    PULSE_3SEC,
    AffFlag,
    Position,
    act_to,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.skills import Skill
from dbat.util.rng import rand_number

__all__ = ["CmdKoteiru", "CmdWaterrazor", "CmdWaterspikes"]


def feed_barrier(attack: KiAttack) -> None:
    """Attacks of water feed the attacker's barrier."""
    ch = attack.ch
    if not has_flag(ch, AffFlag.SANCTUARY):
        return
    share = tier(ch.skill(Skill.AQUA_BARRIER), ((100, 0.1), (60, 0.05), (40, 0.02)))
    if share is not None:
        ch.barrier = int(ch.barrier + attack.dmg * share)
    ch.barrier = min(ch.barrier, ch.maximum_ki())


class CmdWaterrazor(KiAttack):
    names = (Name("waterrazor", "waterraz"),)
    min_position = Position.STANDING
    skill = Skill.WATER_RAZOR
    kind = AttackKind.WATER_RAZOR
    title = "Water Razor"
    text = texts.WATER_RAZOR
    share = 0.14
    least = 0.05
    cooldown = 6
    avoid_die = 130
    blockable = False
    limb_chance = 0
    hurts_legs = False
    scatter = None

    def may_attack(self) -> bool:
        if not super().may_attack():
            return False
        if self.vict.race is Race.ANDROID:
            self.send("There is not a necessary amount of water in cybernetic creatures.\r\n")
            return False
        return True

    def bonus_damage(self) -> None:
        feed_barrier(self)

    def damage_worn(self, spot: HitSpot) -> None:
        """It's their water it cuts with."""

    def paid(self, outcome: Outcome) -> None:
        if outcome is not Outcome.HIT:
            return
        vict = self.vict
        if vict.current_power_level() > 0 if vict.is_npc() else not has_flag(vict, AffFlag.SPIRIT):
            reduction = self.power_before - vict.current_power_level()
            vict.lose_ki(reduction, 0)
            vict.lose_stamina(reduction, 0)

    def at_object(self) -> None:
        self.send("You can not hurt an inanimate object with this technique.\r\n")


class CmdWaterspikes(KiAttack):
    names = (Name("waterspikes", "waterspik"),)
    min_position = Position.STANDING
    skill = Skill.WATER_SPIKES
    kind = AttackKind.WATER_SPIKES
    title = "Water Spikes"
    text = texts.WATER_SPIKES
    share = 0.14
    least = 0.05
    cooldown = 6
    avoid_die = 130
    perfections = True
    block_tires = False
    block_kind = AttackKind.BEAM
    dodge_improves = False
    limb_chance = 190
    worn_first = True

    def bonus_damage(self) -> None:
        feed_barrier(self)

    def critical(self) -> None:
        if self.spot not in (HitSpot.ARM, HitSpot.LEG):
            super().critical()

    def after_hit(self) -> None:
        if self.place == 2:
            self.knock_out(die=3, least=2)

    def paid(self, outcome: Outcome) -> None:
        self.refund(0.3)
        if self.ch.skill_perfection(Skill.WATER_SPIKES) == 3 and not (outcome is Outcome.HIT and self.place == 4):
            self.ch.wait = PULSE_3SEC


class CmdKoteiru(KiAttack):
    names = ("koteiru",)
    min_position = Position.FIGHTING
    skill = Skill.KOTEIRU_BAKUHA
    kind = AttackKind.KOTEIRU_BAKUHA
    title = "Koteiru Bakuha"
    text = texts.KOTEIRU
    share = 0.3
    least = 0.1
    cooldown = 7
    avoid_die = 130
    blockable = False
    worn_first = True
    scatter = None

    def paid(self, outcome: Outcome) -> None:
        if outcome is not Outcome.HIT or self.vict.current_power_level() <= 1:
            return
        g, vict = self.g, self.vict
        if rand_number(g, 1, 4) == 1 and not has_flag(vict, AffFlag.FROZEN) and vict.race is not Race.DEMON:
            act(g, "@CYour body completely freezes!@n", True, vict, None, None, act_target(act_to.actor))
            act(g, "@c$n's@C body completely freezes!@n", True, vict, None, None, act_target(act_to.room))
            set_flag(vict, AffFlag.FROZEN, True)
