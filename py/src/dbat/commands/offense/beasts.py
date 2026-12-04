"""What beasts do: breathe fire, ram, strike with fangs (mobs only), and bite."""

from __future__ import annotations

from dbat.combat.arith import add_share
from dbat.combat.damage import attack_damage
from dbat.combat.engine.beast import BeastAttack
from dbat.combat.kinds import AttackKind
from dbat.commands.base import Name
from dbat.commands.offense.texts import beasts as texts
from dbat.consts import AffFlag, Mutation, Position, act_to
from dbat.net.messages import act, act_target
from dbat.skills import Skill
from dbat.systems.techniques import tech_handle_burn
from dbat.util.rng import axion_dice, rand_number

__all__ = ["Breath", "CmdBite", "FangStrike", "Ram"]


class Breath(BeastAttack):
    title = "breath"
    text = texts.BREATH
    stamina_share = 5000
    needs_share = 200
    cooldown = 10
    kill_mode = 1
    surer = 15

    def blocked_damage(self, damage: int) -> int:
        tech_handle_burn(self.g, self.ch, self.vict, 3)
        return int(damage * 0.8)

    def bonus_damage(self) -> None:
        self.dmg += self.dmg * 2

    def after_hit(self) -> None:
        tech_handle_burn(self.g, self.ch, self.vict, 3)


class Ram(BeastAttack):
    title = "ram"
    text = texts.RAM
    stamina_share = 200
    needs_share = 200
    cooldown = 4
    surer = -5
    limb_chance = 190
    hurts_legs = True

    def blocked_damage(self, damage: int) -> int:
        return add_share(damage, -0.2)

    def bonus_damage(self) -> None:
        self.dmg = add_share(self.dmg, 1.1)


class FangStrike(BeastAttack):
    title = "fang strike"
    text = texts.FANG_STRIKE
    stamina_share = 400
    needs_share = 400
    cooldown = 4
    surer = 5
    can_parry = True

    def bonus_damage(self) -> None:
        self.dmg = add_share(self.dmg, 0.5)

    def after_hit(self) -> None:
        self.vict.lose_stamina(int(self.dmg * 0.25), 0)


class CmdBite(BeastAttack):
    names = (Name("bite", "bit"),)
    min_position = Position.FIGHTING
    skill = Skill.PUNCH
    title = "bite"
    text = texts.BITE
    stamina_share = 500
    needs_share = 200
    cooldown = 4
    can_parry = True
    counter_kind = AttackKind.WEAPON  # quirk: so that it's the parrier's last attack

    def stamina_cost(self) -> int:
        return 20 + super().stamina_cost()

    def able(self) -> bool:
        ch = self.ch
        if not ch.is_npc() and not ch.has_mutation(Mutation.POISONOUS):
            self.send("You don't want to put that in your mouth, you don't know where it has been!\r\n")
            return False
        return ch.can_bear_gravity()

    def skill_roll(self) -> int:
        roll = super().skill_roll()
        return roll if roll > 0 else 60

    def bonus_damage(self) -> None:
        if not self.ch.is_npc():  # (the heeldrop it was rolled as comes to nothing)
            self.dmg = attack_damage(self.ch, AttackKind.PUNCH, self.roll)
        self.dmg = add_share(self.dmg, 0.25)

    def landed(self) -> None:
        self.land()
        self.poison()
        self.pay(self.stcost)

    def poison(self) -> None:
        g, ch, vict = self.g, self.ch, self.vict
        if ch.is_npc() or axion_dice(g, 0) <= vict.aff_abils.con or rand_number(g, 1, 5) != 5:
            return
        act(g, "@R$N@r was poisoned by your bite!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@rYou were poisoned by the bite!@n", True, ch, None, vict, act_target(act_to.vict))
        vict.poisonby = ch
        vict.assign_affect(AffFlag.POISON, Skill.POISON, ch.aff_abils.intel // 50 + 1, 0, 0, 0, 0, 0, 0)
