"""Ki attacks: galik gun, kamehameha and the rest. They cost a share of the charged ki; androids can absorb some, some
can be parried, and one that is dodged goes on into the room, or after the victim."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import ClassVar, Final

from dbat.combat.accuracy import critical, roll_place
from dbat.combat.arith import add_share, tier
from dbat.combat.corpse import Severed, leave_part
from dbat.combat.damage import attack_damage
from dbat.combat.death import die
from dbat.combat.engine.attack import Attack
from dbat.combat.engine.text import CutText, SeverText
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, Flight, HitSpot, Outcome
from dbat.combat.rewards import kill_gain
from dbat.consts import AffFlag, AttackType, BonusTrait, DeathType, Limb, PrefFlag, WearSlot, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import room_get_dmg, room_set_dmg
from dbat.net.messages import act, act_msgs, act_target, send_to_room
from dbat.races import Race
from dbat.skills import Skill
from dbat.util.args import take_arg
from dbat.util.rng import rand_number
lazy from dbat.commands.objects import CmdGet
lazy from dbat.systems.combat import dam_eq_loc, dodge_ki, parry_ki
lazy from dbat.systems.techniques import tech_handle_android_absorb, tech_handle_arms, tech_handle_charge

__all__ = ["Absorbed", "Cutter", "KiAttack", "Scatter", "SwordAttack", "charge_share"]


class Absorbed(Enum):
    """What an attack costs if an android absorbs it."""

    ONE = auto()  # all the charge (quirk: a share of 1, not a point)
    ALL = auto()  # as for any other ending


@dataclass(slots=True, frozen=True)
class Scatter:
    """What an attack that is dodged, or parried, does to the room: so much damage, while it has at most cap."""

    damage: int = 5
    cap: int = 95
    explosion: str = "@wA bright explosion erupts from the impact!\r\n"  # told to the room when dodged; empty for none


def charge_share(ch: Character) -> float:
    """What share of their max ki ch has charged."""
    return ch.charge / ch.maximum_ki()


class KiAttack(Attack):
    required = (*Attack.required, "share", "least")
    ki_aim = True
    kill_mode = 1

    share: ClassVar[float]  # of the charge, that it uses
    least: ClassVar[float]  # ... and that it can be made with
    not_while_singing: ClassVar[bool] = False
    needs_arms: ClassVar[bool] = True
    needs_free_hand: ClassVar[bool] = False
    targets_first: ClassVar[bool] = False  # quirk: the target is found before the charge is checked, not after
    perfections: ClassVar[bool] = False  # 1 uses 5% more, 2 adds 5 to the chance, 3 takes 5% off the least and the cost
    surer: ClassVar[int] = 0  # added to the chance at the last
    absorbed_costs: ClassVar[Absorbed | None] = None  # none if androids can't absorb it
    parry_title: ClassVar[str] = ""  # as parry_ki() names it, if not title
    blockable: ClassVar[bool] = True
    block_improves: ClassVar[bool] = False  # blocking it improves the victim's block skill
    block_tires: ClassVar[bool] = True  # ... and costs them stamina
    block_kind: ClassVar[AttackKind | None] = None  # what it counts as when blocked, if not kind
    scatter: ClassVar[Scatter | None] = Scatter()  # none if it doesn't go on into the room
    dodge_improves: ClassVar[bool] = True  # if it scatters, dodging it improves the victim's dodge
    dodge_kind: ClassVar[AttackKind | None] = None  # what it counts as once dodged, if not kind
    dodge_flight: ClassVar[Flight] = Flight.STRAIGHT  # how it goes on when dodged
    steers: ClassVar[Flight | None] = None  # a miss goes on too, homing or guided
    limb_chance: ClassVar[int] = 190  # a Hit's, on an arm or a leg
    hurts_legs: ClassVar[bool] = True  # a hit on a leg can hurt one (quirk: if not, an arm)
    soft_critical: ClassVar[bool] = True  # soft hands soften a hit on the body
    power_critical: ClassVar[bool] = False  # a hit on the head does 3 times the damage, 5 for a power hitter
    worn_first: ClassVar[bool] = False  # quirk: a hit on an arm or a leg damages what is worn before it hurts
    obj_kind: ClassVar[AttackKind | None] = None  # what it counts as at an object, if not kind

    uses: float  # the share it is made with
    minimum: float
    pays: bool  # this shot is paid for
    power_before: int  # the victim's power level before it landed
    spot: HitSpot  # what place counts as

    @classmethod
    def check(cls) -> None:
        if len(cls.text.landings) < 5:
            raise TypeError(f"{cls.__qualname__} can land in {len(cls.text.landings)} places, not 5")

    # ---- before it is made ----

    def prepare(self) -> bool:
        self.uses, self.minimum, self.pays = self.share, self.least, True
        if not self.able() or not self.body_ready() or not self.someone_named() or not self.armed_first():
            return False
        if self.targets_first and not self.find_target():
            return False
        if not self.charged() or not self.armed():
            return False
        self.roll = self.ch.skill_for_attempt(self.skill)
        return self.targets_first or self.find_target()

    def able(self) -> bool:
        if self.not_while_singing and self.ch.is_playing_song():
            return False
        return self.ch.can_bear_gravity() and self.ch.check_skill(self.skill)

    def body_ready(self) -> bool:
        ch = self.ch
        if self.needs_arms and not ch.limbs_usable(0):
            return False
        if (
            self.needs_free_hand
            and ch.equipment[WearSlot.WIELD] is not None
            and ch.equipment[WearSlot.OFFHAND] is not None
        ):
            self.send("Your hands are full!\r\n")
            return False
        return True

    def armed_first(self) -> bool:
        """What it needs in hand, checked before the charge."""
        return True

    def armed(self) -> bool:
        """... or after."""
        return True

    def charged(self) -> bool:
        """How much of their charge they'll use, by what they ask for and how perfected it is; whether they have it."""
        ch = self.ch
        match self.perfection():
            case 1:
                self.uses += 0.05
            case 3:
                self.minimum -= 0.05
                if self.minimum <= 0.0:
                    self.minimum = 0.01
            case _:
                pass
        asked, _ = take_arg(self.rest)
        ok, self.uses = tech_handle_charge(self.g, ch, asked, self.minimum, self.uses)
        if not ok:
            return False
        if ch.maximum_ki() * self.uses > ch.charge:
            self.uses = charge_share(ch)
        return bool(ch.has_points_for(int(ch.maximum_ki() * self.minimum), self.stamina_needed()))

    def stamina_needed(self) -> int:
        return 0

    def perfection(self) -> int:
        return self.ch.skill_perfection(self.skill) if self.perfections else 0

    # ---- at someone ----

    def accuracy(self) -> int:
        chance = super().accuracy()
        return chance + 5 if self.perfection() == 2 else chance

    def aim(self) -> None:
        super().aim()
        self.chance += self.surer

    def pay(self, outcome: Outcome) -> None:
        self.ch.pay_points(self.cost(outcome), 0)
        self.paid(outcome)

    def pay_shot(self, outcome: Outcome) -> None:
        if self.pays:
            self.pay(outcome)

    def cost(self, outcome: Outcome) -> float:
        """The share of the charge it costs: perfection 3 takes 5% off, if it uses more than the least."""
        return self.uses - 0.05 if self.perfection() == 3 and self.uses > self.minimum else self.uses

    def vanished(self) -> None:
        self.pay(Outcome.ZANZOKEN)
        self.tire_victim(200)
        self.finish(Outcome.ZANZOKEN)

    def resolve(self) -> None:
        self.shoot()

    def shoot(self) -> Outcome:
        """One shot: how it ended."""
        outcome = self.shot()
        if outcome is not Outcome.ABSORBED:
            self.finish(outcome)
        return outcome

    def shot(self) -> Outcome:
        if self.gets_through():
            self.landed()
            return Outcome.HIT
        if self.vict.current_stamina() <= 0:
            self.missed_spent()
            return Outcome.SPENT
        if self.absorbed():
            return Outcome.ABSORBED
        if self.text.parry.to_char and self.parries():
            self.parried()
            return Outcome.BLOCKED
        if self.blockable and self.avoids(self.avoiding.block):
            self.blocked()
            return Outcome.BLOCKED
        if self.avoids(self.avoiding.dodge):
            self.dodged()
            return Outcome.DODGED
        self.missed()
        return Outcome.MISSED

    def gets_through(self) -> bool:
        return self.chance >= self.needed - 20

    def hit_for_nothing(self) -> None:
        Hit(self.ch, self.vict, 0, DamageSort.KI).deal()

    def missed_spent(self) -> None:
        """A miss of someone with no stamina left to avoid it."""
        self.tell(self.text.spent)
        self.steer()
        self.pay_shot(Outcome.SPENT)
        self.hit_for_nothing()

    def steer(self) -> None:
        """One that homes, or is guided, goes after a victim who got away from it."""
        if self.steers is not None:
            self.goes_on(self.steers)

    def goes_on(self, flight: Flight) -> None:
        kind = self.dodge_kind if self.dodge_kind is not None else self.kind
        dodge_ki(self.g, self.ch, self.vict, flight, kind, self.roll, self.skill)

    def absorbed(self) -> bool:
        if self.absorbed_costs is None or not tech_handle_android_absorb(self.g, self.ch, self.vict):
            return False
        if self.absorbed_costs is Absorbed.ONE:
            self.ch.pay_points(1, 0)
        else:
            self.pay(Outcome.ABSORBED)
        return True

    def parried(self) -> None:
        self.tell(self.text.parry)
        self.tire_victim(200)
        self.deflected()
        self.pay_shot(Outcome.BLOCKED)
        if self.scatter is not None:
            self.scatters(self.scatter)

    def deflected(self) -> None:
        """Parried, it goes on at someone or something else."""
        parry_ki(
            self.g, self.uses, self.ch, self.vict, self.parry_title or self.title, self.chance, self.needed, self.roll,
            self.kind,
        )  # fmt: skip

    def scatters(self, scatter: Scatter) -> None:
        """The room the attacker is in takes the stray blast's damage."""
        here = self.ch.in_room
        if room_get_dmg(self.g, here) <= scatter.cap:
            room_set_dmg(self.g, here, room_get_dmg(self.g, here) + scatter.damage)

    def blocked(self) -> None:
        self.tell(self.text.block)
        if self.block_improves:
            self.vict.improve_skill(Skill.BLOCK, 0)
        self.pay_shot(Outcome.BLOCKED)
        if self.block_tires:
            self.tire_victim(500)
        kind = self.block_kind if self.block_kind is not None else self.kind
        self.dmg = attack_damage(self.ch, kind, self.roll, self.uses) // 4
        Hit(self.ch, self.vict, self.dmg, DamageSort.KI).deal()

    def dodged(self) -> None:
        self.tell(self.text.dodge)
        if self.scatter is not None:
            if self.scatter.explosion:
                send_to_room(self.g, self.vict.in_room, self.scatter.explosion)
            self.goes_on(self.dodge_flight)
            self.scatters(self.scatter)
            if self.dodge_improves:
                self.vict.improve_skill(Skill.DODGE, 0)
        self.pay_shot(Outcome.DODGED)
        self.hit_for_nothing()

    def missed(self) -> None:
        self.tell(self.text.miss)
        self.steer()
        self.pay_shot(Outcome.MISSED)
        self.hit_for_nothing()

    def landed(self) -> None:
        self.before_landing()
        for _ in range(self.times()):
            self.land()
            if self.vict.current_power_level() <= 0:
                break
        self.after_hit()
        self.pay_shot(Outcome.HIT)

    def land(self) -> None:
        """Where it hit, and what that does."""
        self.dmg = attack_damage(self.ch, self.kind, self.roll, self.uses)
        self.bonus_damage()
        self.power_before = self.vict.current_power_level()
        self.place = self.locate()
        if not 1 <= self.place <= len(self.text.landings):
            return
        self.spot, msgs = self.text.landings[self.place - 1]
        self.tell(msgs)
        self.strike()

    def locate(self) -> int:
        return roll_place(self.ch, self.vict, self.roll)

    def strike(self) -> None:
        """The hit where it landed."""
        self.critical()
        on_limb = self.spot in (HitSpot.ARM, HitSpot.LEG)
        if on_limb and self.worn_first:
            self.damage_worn(self.spot)
        Hit(
            self.ch,
            self.vict,
            self.dmg,
            DamageSort.KI,
            limb_chance=self.limb_chance if on_limb else 0,
            leg=self.hurts_legs and self.spot is HitSpot.LEG,
        ).deal()
        if not (on_limb and self.worn_first):
            self.damage_worn(self.spot)

    def critical(self) -> None:
        """What landing there makes of its damage."""
        match self.spot:
            case HitSpot.BODY:
                if self.soft_critical and self.ch.has_bonus(BonusTrait.SOFT):
                    self.dmg = int(self.dmg * critical(self.ch, HitSpot.BODY))
            case HitSpot.HEAD if self.power_critical:
                self.dmg *= 5 if self.ch.has_bonus(BonusTrait.POWER_HIT) else 3
            case _:
                self.dmg = int(self.dmg * critical(self.ch, self.spot))

    def damage_worn(self, spot: HitSpot) -> None:
        dam_eq_loc(self.g, self.vict, spot)

    # What a ki attack may have of its own

    def bonus_damage(self) -> None:
        """Once its damage is rolled, before where it lands is."""

    def before_landing(self) -> None:
        """Once it got through."""

    def times(self) -> int:
        """How many times it lands."""
        return 1

    def after_hit(self) -> None:
        """Once it has landed, before it is paid for."""

    def paid(self, outcome: Outcome) -> None:
        """Right after it is paid for, however it ended."""

    def finish(self, outcome: Outcome) -> None:
        """Last of all, however it ended at someone but absorbed."""

    # For what they have

    def by_skill[T](self, at_100: T, at_60: T, at_40: T) -> T | None:
        """The one of those that their skill in it reaches."""
        return tier(self.ch.skill(self.skill), ((100, at_100), (60, at_60), (40, at_40)))

    def add_by_skill(self, at_100: float, at_60: float, at_40: float) -> None:
        """That share more damage."""
        share = self.by_skill(at_100, at_60, at_40)
        if share is not None:
            self.dmg = add_share(self.dmg, share)

    def refund(self, share: float) -> None:
        """They get back this share of what it used, at full skill (60 gets 0.1, 40 0.05)."""
        back = self.by_skill(share, 0.1, 0.05)
        if back is not None:
            self.ch.gain_ki(int((self.ch.maximum_ki() * self.uses) * back), True)

    # ---- at something ----

    def at_object(self) -> None:
        if self.ch.can_kill(None, self.obj, 1):  # (nor anything broken)
            self.strike_object()

    def strike_object(self) -> None:
        self.dmg = self.object_damage()
        self.tell_at_object()
        Hit(self.ch, self.obj, self.dmg).deal()
        self.ch.pay_points(self.uses, 0)
        self.paid(Outcome.OBJECT)

    def object_damage(self) -> int:
        kind = self.obj_kind if self.obj_kind is not None else self.kind
        return attack_damage(self.ch, kind, self.roll, self.uses) // 10


class SwordAttack(KiAttack):
    """One made with a sword."""

    not_while_singing = True
    sword_first: ClassVar[bool] = False  # the sword is checked before the charge is, rather than after

    def body_ready(self) -> bool:
        return bool(tech_handle_arms(self.g, self.ch))

    def armed_first(self) -> bool:
        return not self.sword_first or self.holds_sword()

    def armed(self) -> bool:
        return self.sword_first or self.holds_sword()

    def holds_sword(self) -> bool:
        weapon = self.ch.equipment[WearSlot.WIELD]
        if weapon is None:
            self.send("You need to wield a sword to use this.\r\n")
            return False
        if weapon.attack_type() is not AttackType.SLASH:
            self.send("You are not wielding a sword, you need one to use this technique.\r\n")
            return False
        return True


_CUTS_REGENERATE: Final = (Race.MAJIN, Race.BIO)


class Cutter(KiAttack):
    """One that cuts: it can kill at a stroke, or take off a limb or a tail."""

    sever_odds: ClassVar[int] = 70  # a roll of 1 to 100 at or above this takes a limb off

    def cleave(self, text: CutText) -> bool:
        """The hit, which kills if it's a fifth of the victim's power level; whether it was only a hit."""
        vict = self.vict
        if self.dmg <= vict.effective_maximum_power_level() // 5:
            Hit(self.ch, vict, self.dmg, DamageSort.KI).deal()
            return True
        if (
            vict.race in _CUTS_REGENERATE
            and vict.skill(Skill.REGENERATE) > rand_number(self.g, 1, 101)
            and vict.current_ki() >= vict.maximum_ki() // 40
        ):
            self.tell(text.regenerates)
            vict.lose_ki(vict.maximum_ki() // 40, 0)
            Hit(self.ch, vict, self.dmg, DamageSort.KI).deal()
            return False
        self.tell(text.kills)
        if text.beheads:
            vict.death_type = DeathType.HEAD
            if vict.race not in _CUTS_REGENERATE:
                leave_part(vict, Severed.HEAD)
        self.slay()
        return False

    def slay(self) -> None:
        ch, vict = self.ch, self.vict
        die(vict, ch)
        kill_gain(ch, vict)
        if ch.is_npc() or ch is vict:
            return
        if has_flag(ch, PrefFlag.AUTOGOLD):
            CmdGet.run(ch, "all.zenni corpse")
        if has_flag(ch, PrefFlag.AUTOLOOT):
            CmdGet.run(ch, "all corpse")

    def sever(self, text: SeverText, left: Limb, right: Limb) -> None:
        """Perhaps takes off one of a player's limbs."""
        vict = self.vict
        if rand_number(self.g, 1, 100) < self.sever_odds or vict.is_npc() or has_flag(vict, AffFlag.SANCTUARY):
            return
        if vict.limb(left) > 0 and not self.ch.is_sparring() and rand_number(self.g, 1, 2) == 2:
            limb, msgs = left, text.left
        elif vict.limb(right) > 0 and not self.ch.is_sparring():
            limb, msgs = right, text.right
        else:
            return
        others = act_to.vict if text.told_to_vict else act_to.notvict
        act(self.g, msgs.to_char, True, self.ch, None, vict, act_target(act_to.actor))
        act(self.g, msgs.to_vict, True, self.ch, None, vict, act_target(act_to.vict))
        act(self.g, msgs.to_room, True, self.ch, None, vict, act_target(others))
        vict.set_limb(limb, 0)
        leave_part(vict, Severed.of(limb))

    def cut_tail(self, msgs: act_msgs) -> None:
        if self.vict.has_tail():
            self.tell(msgs)
            self.vict.lose_tail()
