"""The ki balls."""

from __future__ import annotations

from dbat.combat.accuracy import critical
from dbat.combat.arith import tier
from dbat.combat.engine.ki import Absorbed, KiAttack, Scatter
from dbat.combat.kinds import AttackKind, Flight, HitSpot, Outcome
from dbat.commands.base import Name
from dbat.commands.offense.texts import kiballs as texts
from dbat.consts import (
    AffFlag,
    Position,
    act_to,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.skills import Skill
from dbat.systems.techniques import tech_handle_crashdown
from dbat.util.rng import rand_number

__all__ = [
    "CmdBlessedhammer",
    "CmdCrusher",
    "CmdDeathball",
    "CmdKiball",
    "CmdSpiritball",
]


class CmdCrusher(KiAttack):
    names = (Name("crusher", "crushe"),)
    min_position = Position.FIGHTING
    skill = Skill.CRUSHER_BALL
    kind = AttackKind.CRUSHER_BALL
    title = "Crusher Ball"
    text = texts.CRUSHER
    share = 0.2
    least = 0.10
    cooldown = 7
    perfections = True
    limb_chance = 180
    scatter = Scatter(damage=10, cap=90)

    def after_hit(self) -> None:
        if rand_number(self.g, 1, 3) == 3:
            tech_handle_crashdown(self.g, self.ch, self.vict)


class CmdBlessedhammer(KiAttack):
    names = (Name("blessedhammer", "bham"),)
    min_position = Position.FIGHTING
    skill = Skill.BLESSED_HAMMER
    kind = AttackKind.KOUSENGAN
    title = "@WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@C"
    text = texts.BLESSED_HAMMER
    share = 0.05
    least = 0.01
    cooldown = 5
    needs_arms = False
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


class CmdDeathball(KiAttack):
    names = (Name("deathball", "deathbal"),)
    min_position = Position.FIGHTING
    skill = Skill.DEATHBALL
    kind = AttackKind.DEATHBALL
    title = "Deathball"
    text = texts.DEATHBALL
    share = 0.3
    least = 0.15
    cooldown = 8
    kill_mode = 3
    blockable = False
    limb_chance = 170
    scatter = Scatter(damage=20, cap=80)

    def aim(self) -> None:
        super().aim()
        self.chance -= rand_number(self.g, 8, 10)

    def critical(self) -> None:
        """quirk: an arm counts as the head"""
        match self.spot:
            case HitSpot.HEAD:
                self.dmg *= 4
            case HitSpot.ARM:
                self.dmg = int(self.dmg * critical(self.ch, HitSpot.HEAD))
            case _:
                super().critical()


class CmdSpiritball(KiAttack):
    names = ("spiritball",)
    min_position = Position.FIGHTING
    skill = Skill.SPIRIT_BALL
    kind = AttackKind.SPIRIT_BALL
    title = "Spirit Ball"
    text = texts.SPIRITBALL
    share = 0.25
    least = 0.20
    cooldown = 8
    kill_mode = 3
    parry_title = "spiritball"
    steers = Flight.GUIDED
    limb_chance = 170
    scatter = None

    def vanished(self) -> None:
        self.pay(Outcome.ZANZOKEN)
        self.goes_on(Flight.GUIDED)
        self.hit_for_nothing()
        self.tire_victim(200)

    def missed_spent(self) -> None:
        """quirk: hurts for nothing twice"""
        super().missed_spent()
        self.hit_for_nothing()

    def parried(self) -> None:
        super().parried()
        self.hit_for_nothing()


class CmdKiball(KiAttack):
    names = (Name("kiball", "kibal"),)
    min_position = Position.FIGHTING
    skill = Skill.KIBALL
    kind = AttackKind.KIBALL
    title = "kiball"
    text = texts.KIBALL
    share = 0.05
    least = 0.01
    cooldown = 5
    needs_free_hand = True
    block_improves = True
    limb_chance = 195
    absorbed_costs = Absorbed.ONE
    scatter = Scatter(damage=2, cap=98, explosion="")

    volley: int

    def aim(self) -> None:
        super().aim()
        self.volley = 1
        if rand_number(self.g, 1, 100) <= (tier(self.roll, ((100, 30), (75, 15), (50, 10))) or 0):
            self.volley = rand_number(self.g, 2, 3)

    def before_landing(self) -> None:
        if self.volley > 1:
            g, ch, vict = self.g, self.ch, self.vict
            act(g, "@CYour expertise has allowed you to fire multiple shots in a row!@n", True, ch, None, vict,
                act_target(act_to.actor))  # fmt: skip
            act(g, "@C$n's@C expertise has allowed $m to fire multiple shots in a row!@n", True, ch, None, vict,
                act_target(act_to.room))  # fmt: skip

    def times(self) -> int:
        return self.volley
