"""The barrages."""

from __future__ import annotations

from dbat.combat.arith import tier
from dbat.combat.engine.ki import Absorbed, KiAttack, Scatter
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, Flight, Outcome
from dbat.commands.base import Name
from dbat.commands.offense.special_beams import shock_mind
from dbat.commands.offense.texts import barrages as texts
from dbat.consts import (
    AffFlag,
    Position,
    act_to,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.util.rng import rand_number

__all__ = ["CmdBarrage", "CmdRenzokou", "CmdScatter", "CmdTsuihidan"]


class CmdBarrage(KiAttack):
    names = ("barrage",)
    min_position = Position.FIGHTING
    skill = Skill.PSYCHIC_BARRAGE
    kind = AttackKind.PSYCHIC_BARRAGE
    title = "Psychic Barrage"
    text = texts.PSYCHIC_BARRAGE
    share = 0.2
    least = 0.15
    cooldown = 7

    def after_hit(self) -> None:
        g, vict = self.g, self.vict
        if not has_flag(vict, AffFlag.MBREAK) and rand_number(g, 1, 4) == 4 and not has_flag(vict, AffFlag.SANCTUARY):
            act(g, "@mYour mind's eye has been shattered, you can't charge ki until you recover!@n", True, vict, None,
                None, act_target(act_to.actor))  # fmt: skip
            act(g, "@M$n@m's mind has been damaged by the attack!@n", True, vict, None, None, act_target(act_to.room))
            set_flag(vict, AffFlag.MBREAK, True)
        else:
            shock_mind(self.vict)


class CmdScatter(KiAttack):
    names = (Name("scatter", "scatte"),)
    min_position = Position.FIGHTING
    skill = Skill.SCATTER_SHOT
    kind = AttackKind.BALEFIRE
    title = "Scatter Shot"
    text = texts.SCATTER_SHOT
    share = 0.3
    least = 0.15
    kill_mode = 3
    limb_chance = 170
    scatter = Scatter(damage=20, cap=80, explosion="@wBright explosions erupts from the impacts!\r\n")

    def cooldown_time(self) -> int:
        if self.ch.sensei is not Sensei.PICCOLO:
            return 8
        return tier(self.ch.skill_base(Skill.FIGHTING_ARTS), ((100, 5), (75, 6), (40, 7))) or 8

    def aim(self) -> None:
        super().aim()
        self.chance += rand_number(self.g, 10, 20)


class CmdRenzokou(KiAttack):
    names = (Name("renzokou", "renzo"),)
    priority = 10
    min_position = Position.FIGHTING
    skill = Skill.RENZOKOU_ENERGY_DAN
    kind = AttackKind.RENZOKOU
    title = "Renzokou Energy Dan"
    text = texts.RENZOKOU
    share = 0.125
    least = 0.05
    cooldown = 5
    targets_first = True
    absorbed_costs = Absorbed.ONE
    scatter = None

    cheaper: float  # the share of the cost that mastery leaves
    count: int  # how many of them hit

    def aim(self) -> None:
        super().aim()
        roll = rand_number(self.g, 1, 100)
        self.cheaper = 1
        if roll <= (tier(self.roll, ((100, 10), (50, 5))) or 0):
            self.cheaper = 0.25
            self.send("@GYour mastery of the technique has made your use of energy more efficient!@n\r\n")
        elif roll <= (tier(self.roll, ((100, 20), (75, 10), (50, 5))) or 0):
            self.cheaper = 0.5
            self.send("@GYour mastery of the technique has made your use of energy as efficient as possible!@n\r\n")

    def cost(self, outcome: Outcome) -> float:
        return self.uses * self.cheaper if self.cheaper != 1 else self.uses

    def gets_through(self) -> bool:
        """How many of them do, by how far off the aim is. (quirk: none, for one a little off)"""
        short = self.needed - self.chance
        self.count = 0
        for more_than, count in ((20, 0), (15, 10), (10, 25), (5, 50)):
            if short > more_than:
                self.count = count
                break
        else:
            if short < 0:
                self.count = 100
        if self.count > 0:
            if self.ch.sensei is Sensei.NAIL:
                self.count += self.by_skill(200, 100, 40) or 0
            if rand_number(self.g, 1, 5) >= 5:
                self.count += rand_number(self.g, -15, 25)
        return self.count != 0

    def deflected(self) -> None:
        """They go nowhere."""

    def locate(self) -> int:
        """Where doesn't matter: how many is what is told."""
        return tier(self.count, ((100, 1), (75, 2), (50, 3), (25, 4), (10, 5))) or 0

    def strike(self) -> None:
        self.dmg = self.dmg // 100 if self.place == 5 else int(self.dmg * 0.01)
        self.dmg *= self.count
        Hit(self.ch, self.vict, self.dmg, DamageSort.KI).deal()


class CmdTsuihidan(KiAttack):
    names = (Name("tsuihidan", "tsuihida"),)
    priority = 10
    min_position = Position.FIGHTING
    skill = Skill.TSUIHIDAN
    kind = AttackKind.TSUIHIDAN
    title = "Tsuihidan"
    text = texts.TSUIHIDAN
    share = 0.1
    least = 0.05
    cooldown = 5
    parry_title = "tsuihidan"
    steers = Flight.HOMING
    limb_chance = 195
    soft_critical = False
    absorbed_costs = Absorbed.ONE
    scatter = None

    mastered: bool

    def aim(self) -> None:
        super().aim()
        roll = rand_number(self.g, 1, 100)
        self.mastered = (tier(self.roll, ((100, 20), (75, 10), (50, 5))) or 0) >= roll

    def vanished(self) -> None:
        self.tire_victim(200)
        self.goes_on(Flight.HOMING)
        self.hit_for_nothing()
        self.pay(Outcome.ZANZOKEN)

    def missed_spent(self) -> None:
        """quirk: hurts for nothing before it is paid for, and again after"""
        self.tell(self.text.spent)
        self.steer()
        self.hit_for_nothing()
        self.pay_shot(Outcome.SPENT)
        self.hit_for_nothing()

    def after_hit(self) -> None:
        if self.mastered:
            self.vict.lose_stamina(self.dmg, 0)
            self.tell(texts.TSUIHIDAN_SAPS)
