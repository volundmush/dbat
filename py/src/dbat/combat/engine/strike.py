"""Strikes: a punch, a kick and the rest. They cost stamina rather than charged ki, a parry of one is a counterblow, and
a hit can be burned by a fire shield and lead to a multihit."""

from __future__ import annotations

from enum import Enum, auto
from typing import ClassVar, Final

from dbat.combat.accuracy import critical, roll_place
from dbat.combat.damage import attack_damage
from dbat.combat.engine.attack import Attack
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, HitSpot
from dbat.consts import AffFlag, BonusTrait, Limb, MobFlag, WearSlot, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.net.messages import act, act_msgs, act_target
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.util.rng import rand_number
lazy from dbat.systems.combat import dam_eq_loc, handle_multihit
lazy from dbat.systems.techniques import tech_handle_fireshield

__all__ = ["Needs", "Strike"]


class Needs(Enum):
    """What of the attacker's a strike needs whole."""

    HANDS = auto()  # arms, and a hand free of weapons
    LEGS = auto()  # legs, a broken one being hurt further
    NOTHING = auto()


_KNOCKED_OUT: Final = act_msgs("@C$N@W is knocked out!@n", "@WYou are knocked out!@n", "@C$N@W is knocked out!@n", True)


class Strike(Attack):
    required = (*Attack.required, "stamina_share", "burns")
    ki_aim = False

    stamina_share: ClassVar[int]  # the attacker needs a 1/this share of their max power level in stamina
    burns: ClassVar[str]  # what of the attacker a fire shield burns when it hits
    needs: ClassVar[Needs] = Needs.HANDS
    not_while_singing: ClassVar[bool] = False
    counter_spot: ClassVar[HitSpot] = HitSpot.ARM  # where a counterblow counts as landing
    block_kind: ClassVar[AttackKind | None] = None  # what it counts as when blocked, if not kind
    limb_chance: ClassVar[int] = 0  # a Hit's, on an arm or a leg
    hurts_legs: ClassVar[bool] = False  # a hit on a leg can hurt one (quirk: if not, an arm)
    spent_hurts_first: ClassVar[bool] = False  # quirk: a miss of one with no stamina left hurts before it is paid for
    spent_free: ClassVar[bool] = False  # quirk: and is then free

    stcost: int  # what a hit or a strike at an object costs in stamina; anything else, half
    spot: HitSpot  # what place counts as

    @classmethod
    def check(cls) -> None:
        if len(cls.text.landings) != 5:
            raise TypeError(f"{cls.__qualname__} can land in {len(cls.text.landings)} places, not 5")

    # ---- before it is made ----

    def prepare(self) -> bool:
        self.stcost = self.ch.physical_cost(self.skill)  # (rolled even for one who can't make it)
        if not self.able() or not self.body_ready() or not self.someone_named():
            return False
        if not self.ch.has_points_for(0, self.ch.effective_maximum_power_level() // self.stamina_share):
            return False
        self.roll = self.ch.skill_for_attempt(self.skill)
        return self.find_target()

    def able(self) -> bool:
        if self.not_while_singing and self.ch.is_playing_song():
            return False
        return self.ch.can_bear_gravity() and bool(self.ch.check_skill(self.skill))

    def body_ready(self) -> bool:
        ch = self.ch
        match self.needs:
            case Needs.HANDS:
                if not ch.limbs_usable(0):
                    return False
                if ch.equipment[WearSlot.WIELD] is not None and ch.equipment[WearSlot.OFFHAND] is not None:
                    self.send("Your hands are full!\r\n")
                    return False
                return True
            case Needs.LEGS:
                return _legs_ready(ch)
            case Needs.NOTHING:
                return True

    # ---- at someone ----

    def to_hit(self) -> int:
        ch = self.ch
        needed = ch.chance_to_hit()
        if ch.sensei is Sensei.KABITO and not ch.is_npc() and ch.skill_base(Skill.FIGHTING_ARTS) >= 75:
            needed = int(needed - needed * 0.2)
        return needed

    def pay(self, stamina: int) -> None:
        self.ch.pay_points(0, stamina)

    def tire_victim(self, share: int) -> None:
        """Avoiding it costs the victim a 1/that share of their max power level in stamina."""
        self.vict.pay_points(0, self.vict.effective_maximum_power_level() // share)

    def vanished(self) -> None:
        self.ch.combo = None
        self.ch.combhits = 0
        self.pay(self.stcost // 2)
        self.tire_victim(200)

    def resolve(self) -> None:
        if self.chance >= self.needed - 20:
            self.landed()
        elif self.vict.current_stamina() <= 0:
            self.missed_spent()
        elif self.parries():
            self.parried()
        elif self.avoids(self.avoiding.block):
            self.blocked()
        elif self.avoids(self.avoiding.dodge):
            self.dodged()
        else:
            self.missed()

    def missed_spent(self) -> None:
        """A miss of someone with no stamina left to avoid it."""
        self.tell(self.text.spent)
        if self.spent_hurts_first:
            Hit(self.ch, self.vict, 0).deal()
            self.pay(0 if self.spent_free else self.stcost // 2)
        else:
            self.pay(self.stcost // 2)
            Hit(self.ch, self.vict, 0).deal()

    def parries(self) -> bool:
        vict = self.vict
        return self.avoiding.parry > rand_number(self.g, 1, 140) and (
            not vict.is_npc() or not has_flag(vict, MobFlag.DUMMY)
        )

    def parried(self) -> None:
        """And answered with a blow."""
        self.tell(self.text.parry)
        self.vict.improve_skill(Skill.PARRY, 0)
        self.pay(self.stcost // 2)
        self.tire_victim(500)
        damage = attack_damage(self.vict, AttackKind.COUNTER, self.roll)
        damage = int(damage * critical(self.ch, self.counter_spot))
        Hit(self.vict, self.ch, damage, DamageSort.COUNTER).deal()

    def blocked(self) -> None:
        self.tell(self.text.block)
        self.vict.improve_skill(Skill.BLOCK, 0)
        self.pay(self.stcost // 2)
        self.tire_victim(500)
        kind = self.block_kind if self.block_kind is not None else self.kind
        Hit(self.ch, self.vict, attack_damage(self.ch, kind, self.roll) // 4).deal()

    def dodged(self) -> None:
        self.tell(self.text.dodge)
        self.vict.improve_skill(Skill.DODGE, 0)
        self.pay(self.stcost // 2)
        Hit(self.ch, self.vict, 0).deal()

    def missed(self) -> None:
        self.tell(self.text.miss)
        self.pay(self.stcost // 2)
        Hit(self.ch, self.vict, 0).deal()

    def landed(self) -> None:
        self.land()
        tech_handle_fireshield(self.g, self.ch, self.vict, self.burns)
        self.after_hit()
        self.pay(self.stcost)
        handle_multihit(self.g, self.ch, self.vict)

    def land(self) -> None:
        """Where it hit, and what that does."""
        self.dmg = attack_damage(self.ch, self.kind, self.roll)
        self.bonus_damage()
        self.place = roll_place(self.ch, self.vict, self.roll)
        self.spot, msgs = self.text.landings[self.place - 1]
        self.tell(msgs)
        self.on_landing()
        if self.spot is not HitSpot.BODY or self.ch.has_bonus(BonusTrait.SOFT):
            self.dmg = int(self.dmg * self.critical())
        self.before_damage()
        on_limb = self.spot in (HitSpot.ARM, HitSpot.LEG)
        Hit(
            self.ch,
            self.vict,
            self.dmg,
            limb_chance=self.limb_chance if on_limb else 0,
            leg=self.hurts_legs and self.spot is HitSpot.LEG,
        ).deal()
        dam_eq_loc(self.g, self.vict, self.spot)

    # What a strike may have of its own

    def bonus_damage(self) -> None:
        """Once its damage is rolled, before where it lands is."""

    def on_landing(self) -> None:
        """Once it's told where it landed."""

    def critical(self) -> float:
        """What landing there multiplies its damage by."""
        return critical(self.ch, self.spot)

    def before_damage(self) -> None:
        """Once all its damage is known."""

    def after_hit(self) -> None:
        """After a hit and the fire shield, before it is paid for."""

    def knock_out(self, *, die: int, least: int) -> bool:
        """The victim may be knocked out, by a roll of 1 to die; whether they were."""
        vict = self.vict
        if (
            has_flag(vict, AffFlag.KNOCKED)
            or rand_number(self.g, 1, die) < least
            or vict.current_power_level() <= self.ch.current_power_level() // 5
            or has_flag(vict, AffFlag.SANCTUARY)
        ):
            return False
        self.tell(_KNOCKED_OUT)
        vict.knock_out()
        return True

    # ---- at something ----

    def at_object(self) -> None:
        if not self.ch.can_kill(None, self.obj, 0):  # (nor anything broken)
            return
        self.tell_at_object()
        Hit(self.ch, self.obj, self.ch.current_power_level() // 10000 + self.ch.aff_abils.str).deal()
        self.pay(self.stcost)


_LEGS: Final = (
    (
        Limb.RIGHT_LEG,
        Limb.LEFT_LEG,
        "Using your broken right leg has damaged it more!@n\r\n",
        "@RYour right leg has fallen apart!@n",
        "@r$n@R's right leg has fallen apart!@n",
    ),
    (
        Limb.LEFT_LEG,
        Limb.RIGHT_LEG,
        "Using your broken left leg has damaged it more!@n\r\n",
        "@RYour left leg has fallen apart!@n",
        "@r$n@R's left leg has fallen apart!@n",
    ),
)


def _legs_ready(ch: Character) -> bool:
    """Whether a kicker can kick; a broken leg, if the other is gone, is hurt further."""
    if not ch.limbs_usable(1):
        return False
    g = ch.world
    for limb, other, worse, gone_char, gone_room in _LEGS:
        if 0 < ch.limb(limb) < 50 and ch.limb(other) < 0:
            ch.send(worse)
            ch.set_limb(limb, ch.limb(limb) - rand_number(g, 3, 5))
            if ch.limb(limb) < 0:
                act(g, gone_char, True, ch, None, None, act_target(act_to.actor))
                act(g, gone_room, True, ch, None, None, act_target(act_to.room))
            break
    return True
