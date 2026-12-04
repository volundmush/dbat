"""Blows with weapons: the main hand's, and the off hand's that may follow. What a weapon does is its Style's."""

from __future__ import annotations

from typing import ClassVar, Final

from dbat.combat.accuracy import cool_down, critical, roll_place
from dbat.combat.arith import add_share, tier
from dbat.combat.damage import attack_damage
from dbat.combat.defence import Defences, defender_intercepts
from dbat.combat.engine.attack import Attack
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, HitSpot
from dbat.combat.weapons import (
    Mark,
    backstab,
    cut_limb,
    disarm,
    gun_damage,
    headshot,
    tire,
    weapon_level,
    wear_out,
)
from dbat.commands.offense.texts import weapons as texts
from dbat.consts import (
    AffFlag,
    AttackType,
    BonusTrait,
    FightPreference,
    ItemType,
    Limb,
    PlayerFlag,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag
from dbat.net.messages import act, act_msgs, act_target
from dbat.races import Race
from dbat.skills import Skill
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number
lazy from dbat.combat.worn import damage_worn
lazy from dbat.systems.combat import handle_multihit
lazy from dbat.systems.guild import slot_count
lazy from dbat.systems.techniques import tech_handle_zanzoken

__all__ = ["MainBlow", "OffHandBlow", "Style", "WeaponBlow"]

LEVEL_SHARE: Final = (0.05, 0.1, 0.2, 0.3, 0.5)  # the damage a weapon's level adds
GUN_COSTS: Final = (0, 0, 2, 4, 6, 12)  # zenni a shot, by the gun's level
SPEAR_REACH: Final = (0.04, 0.08, 0.12, 0.2, 0.25)  # a spear's level adds this, two-handed


class Style:
    """What kind of weapon it is: the skill it goes by, how its hits are told, and what else it does."""

    skill: Skill
    gun: bool = False  # it costs zenni, not stamina, and can't be disarmed by a parry

    def __init__(self, skill: Skill, main: tuple[act_msgs, ...], off: tuple[act_msgs, ...]) -> None:
        self.skill = skill
        self.main = main
        self.off = off  # quirk: the follow-up's own wording

    def bonus(self, blow: WeaponBlow) -> None:
        """What skill with it, or a race's way with it, adds."""

    def reach(self, blow: WeaponBlow) -> None:
        """What two hands on it add."""

    def practised(self, blow: WeaponBlow) -> None:
        """What the roll of their skill with it adds."""

    def masters_face(self, blow: WeaponBlow) -> bool:
        """Whether a hit to the face is a critical one better."""
        return False

    def before_hit(self, blow: WeaponBlow) -> bool:
        """True if that was the blow."""
        return False

    def after_hit(self, blow: WeaponBlow) -> None: ...


class Sword(Style):
    def bonus(self, blow: WeaponBlow) -> None:
        if blow.ch.race is Race.KONATSU:
            blow.dmg = add_share(blow.dmg, 0.25)

    def masters_face(self, blow: WeaponBlow) -> bool:
        ch = blow.ch
        return blow.main and not ch.is_npc() and has_flag(ch, PlayerFlag.THANDW) and ch.skill_base(Skill.TWOHAND) >= 100

    def after_hit(self, blow: WeaponBlow) -> None:
        """A slash that takes enough off may take a limb with it."""
        vict = blow.vict
        if blow.power_before - vict.current_power_level() >= vict.effective_maximum_power_level() * 0.025:
            cut_limb(blow.ch, vict, blow.level, blow.mark)


class Dagger(Style):
    def before_hit(self, blow: WeaponBlow) -> bool:
        """The main blow may be a backstab, when not yet fighting; or it finds its mark by dexterity."""
        ch = blow.ch
        if blow.main and ch.fighting is None and backstab(ch, blow.vict, blow.level, blow.dmg):
            blow.off_hand_follows()
            ch.pay_points(0, blow.stcost)
            return True
        blow.dmg = int(blow.dmg + (blow.dmg * 0.01) * (ch.aff_abils.dex * 0.5))
        return False


class Club(Style):
    def after_hit(self, blow: WeaponBlow) -> None:
        tire(blow.ch, blow.vict, blow.level, blow.dmg)


class Spear(Style):
    def reach(self, blow: WeaponBlow) -> None:
        if blow.level:
            blow.dmg = add_share(blow.dmg, SPEAR_REACH[blow.level - 1])

    def practised(self, blow: WeaponBlow) -> None:
        """quirk: skill adds less at 100 than at 50"""
        share = tier(blow.roll, ((100, 0.04), (50, 0.1)))
        if share is not None:
            blow.dmg = add_share(blow.dmg, share)


class Gun(Style):
    gun = True


class Brawl(Style):
    """Anything else swung."""

    def bonus(self, blow: WeaponBlow) -> None:
        share = tier(blow.ch.skill(Skill.BRAWL), ((100, 0.5), (50, 0.2)))
        if share is not None:
            blow.dmg = add_share(blow.dmg, share)

    def masters_face(self, blow: WeaponBlow) -> bool:
        return blow.ch.skill(Skill.BRAWL) >= 100


SPEAR: Final = Spear(Skill.SPEAR, texts.STABBING_MAIN, texts.STABBING_OFF)
BRAWL: Final = Brawl(Skill.BRAWL, texts.BRAWLING_MAIN, texts.BRAWLING_OFF)
STYLES: Final[dict[AttackType, Style]] = {
    AttackType.SLASH: Sword(Skill.SWORD, texts.SLASHING, texts.SLASHING),
    AttackType.PIERCE: Dagger(Skill.DAGGER, texts.PIERCING_MAIN, texts.PIERCING_OFF),
    AttackType.CRUSH: Club(Skill.CLUB, texts.CRUSHING_MAIN, texts.CRUSHING_OFF),
    AttackType.STAB: SPEAR,
    AttackType.BLAST: Gun(Skill.GUN, texts.SHOOTING_MAIN, texts.SHOOTING_OFF),
}


class WeaponBlow(Attack):
    required = ("kind", "title", "text", "main", "marks", "vanish_tires")
    kind = AttackKind.WEAPON
    title = "attack"
    text = texts.WEAPON
    ki_aim = False

    main: ClassVar[bool]  # the main blow, not the off hand's follow-up
    marks: ClassVar[tuple[Mark, ...]]  # where each of roll_place()'s places is
    vanish_tires: ClassVar[int]  # a zanzoken from it costs the victim a 1/this share of their power level

    weapon: Object
    style: Style
    gun: bool  # it is paid for and does damage as a gun
    level: int  # the weapon's, 0 to 5
    stcost: int
    mark: Mark
    power_before: int  # the victim's power level before it landed

    @classmethod
    def key(cls) -> str:
        return "attack"

    def take_up(self, weapon: Object) -> None:
        """The weapon, and its style; taking it up rolls its skill, and practises it."""
        self.weapon = weapon
        self.level = weapon_level(weapon)
        damage_type = weapon.attack_type()
        self.style = STYLES.get(damage_type, BRAWL) if damage_type is not None else BRAWL

    def practise_style(self) -> None:
        self.roll = self.ch.skill_for_attempt(self.style.skill)
        self.ch.improve_skill(self.style.skill, 1)

    def cooldown_time(self) -> int:
        return 4 if self.ch.preference != FightPreference.HAND_TO_HAND else 8

    def pay(self, stamina: int) -> None:
        if not self.style.gun:
            self.ch.pay_points(0, stamina)

    # ---- at someone ----

    def strike_at(self) -> None:
        """Once the victim is known."""
        self.aim()
        if tech_handle_zanzoken(self.g, self.ch, self.vict, self.title):
            self.resolve()
        else:
            self.vanished()

    def vanished(self) -> None:
        self.pay(self.stcost // 3)
        self.tire_victim(self.vanish_tires)

    def resolve(self) -> None:
        if self.chance >= self.needed - 20:
            self.landed()
        elif self.vict.current_stamina() <= 0:
            self.missed()
        elif self.parries():
            self.parried()
        elif self.avoids(self.avoiding.block):
            self.blocked()
        elif self.avoids(self.avoiding.dodge):
            self.dodged()
        else:
            self.missed()

    def parried(self) -> None:
        self.tell(self.text.parry)
        if not self.style.gun:
            disarm(self.ch, self.vict)
        self.vict.improve_skill(Skill.PARRY, 0)
        self.pay(self.stcost)
        self.tire_victim(500)
        damage = attack_damage(self.vict, AttackKind.COUNTER, self.roll)
        damage = int(damage * critical(self.ch, HitSpot.ARM))
        Hit(self.vict, self.ch, damage, DamageSort.COUNTER).deal()

    def blocked(self) -> None:
        self.tell(self.text.block)
        self.vict.improve_skill(Skill.BLOCK, 0)
        self.pay(self.stcost)
        self.tire_victim(500)
        Hit(self.ch, self.vict, attack_damage(self.ch, self.kind, self.roll) // 4).deal()

    def dodged(self) -> None:
        self.tell(self.text.dodge)
        self.vict.improve_skill(Skill.DODGE, 0)
        self.pay(self.stcost)
        Hit(self.ch, self.vict, 0).deal()

    def missed(self) -> None:
        self.tell(self.text.miss)
        self.pay(self.stcost // 3)
        Hit(self.ch, self.vict, 0).deal()

    def landed(self) -> None:
        self.dmg = attack_damage(self.ch, self.kind, self.roll)
        if self.level:
            self.dmg = add_share(self.dmg, LEVEL_SHARE[self.level - 1])
        self.style.bonus(self)
        self.handed()
        self.style.practised(self)
        if self.gun:
            self.dmg = gun_damage(self.ch, self.level)
        self.place = roll_place(self.ch, self.vict, self.roll)
        self.power_before = self.vict.current_power_level()
        self.find_mark()
        if self.land():
            self.followed_up()

    def handed(self) -> None:
        """What both hands on it add."""

    def find_mark(self) -> None:
        # quirk: a soft fist's critical on the body is only the main blow's, but for the first place
        if self.ch.has_bonus(BonusTrait.SOFT) and (self.place == 1 or (self.main and self.place == 3)):
            self.dmg = int(self.dmg * critical(self.ch, HitSpot.BODY))
        self.mark = self.marks[self.place - 1]

    def land(self) -> bool:
        """It lands where aimed; false if it was something else (a backstab)."""
        if self.style.before_hit(self):
            return False
        self.tell((self.style.main if self.main else self.style.off)[self.mark.index])
        match self.mark:
            case Mark.ARM | Mark.LEG:
                self.dmg = int(self.dmg * critical(self.ch, self.mark.spot))
            case Mark.FACE:
                better = 1.0 if self.style.masters_face(self) else 0
                self.dmg = int(self.dmg * (critical(self.ch, HitSpot.HEAD) + better))
            case _:
                pass
        Hit(self.ch, self.vict, self.dmg).deal()
        damage_worn(self.vict, self.mark.spot)
        self.style.after_hit(self)
        return True

    def followed_up(self) -> None:
        raise NotImplementedError

    def fireshield_burns(self, weapon: Object | None, *, tells: bool = True) -> None:
        """A fire shield burns the weapon that hit it, unless its wielder is fireproof (when the victim hears so)."""
        ch, vict = self.ch, self.vict
        if vict.current_power_level() <= 0 or has_flag(vict, AffFlag.SPIRIT) or not has_flag(vict, AffFlag.FIRESHIELD):
            return
        if not ch.has_bonus(BonusTrait.FIREPROOF) and ch.race is not Race.DEMON:
            self.tell(texts.FIRESHIELD_BURNS)
            Hit(vict, weapon, vict.skill(Skill.FIRESHIELD) // 2).deal()
        elif tells:
            vict.send("@RThey appear to be fireproof!@n\r\n")

    def off_hand_follows(self) -> None:
        """A second weapon follows up a blow, as often as dual wielding allows."""
        ch = self.ch
        if (
            self.vict.current_power_level() > 1
            and axion_dice(self.g, 0) < ch.skill(Skill.DUAL_WIELD)
            and ch.equipment[WearSlot.WIELD] is not None
            and ch.equipment[WearSlot.OFFHAND] is not None
        ):
            OffHandBlow.run(ch)


class MainBlow(WeaponBlow):
    """A blow with the main hand's weapon, or the off hand's if that's all there is, at a victim or an object."""

    main = True
    marks = (Mark.STOMACH, Mark.FACE, Mark.CHEST, Mark.ARM, Mark.LEG)
    vanish_tires = 150

    def execute(self) -> None:
        ch = self.ch
        self.word, _ = take_arg(self.args)
        android = ch.race is Race.ANDROID
        self.stcost = ch.effective_maximum_power_level() // 150
        if android:
            self.stcost = int(self.stcost * 0.25)
        if ch.is_playing_song():
            return
        in_main = ch.equipment[WearSlot.WIELD]
        weapon = in_main if in_main is not None else ch.equipment[WearSlot.OFFHAND]
        if weapon is None:
            self.send(
                "You need to wield a weapon to use this, without one try punch, kick, or other no weapon attacks.\r\n"
            )
            return
        if not ch.can_bear_gravity() or not self.someone_named():
            return
        self.stcost = int(self.stcost + weapon.weight * 0.25) if android else self.stcost + weapon.weight
        if not ch.has_points_for(0, self.stcost) or not self.find_target():
            return
        self.take_up(weapon)
        # quirk: a gun in the off hand alone is free, and does a weapon's damage, not a gun's
        self.gun = self.style.gun and in_main is not None
        if self.obj is None and not ch.can_kill(self.vict, None, 1 if self.style.gun else 0):
            return
        self.practise_style()
        cool_down(ch, self.cooldown_time())
        if self.gun and not self.pays_for_shot():
            return
        if self.obj is not None:
            self.at_object()
        else:
            self.at_victim()

    def pays_for_shot(self) -> bool:
        cost = GUN_COSTS[self.level]
        if self.ch.gold < cost:
            self.send("You do not have enough zenni. You need {:d} zenni per shot for that level of gun.\r\n", cost)
            return False
        self.ch.gold -= cost
        return True

    def at_object(self) -> None:
        ch = self.ch
        if not ch.can_kill(None, self.obj, 0):
            return
        self.tell_at_object()
        Hit(ch, self.obj, ch.current_power_level() // 10000 + ch.aff_abils.str).deal()
        self.pay(self.stcost)

    def at_victim(self) -> None:
        if defender_intercepts(self.vict, self.ch):
            self.vict = nn(self.vict.defender)
        self.strike_at()

    def to_hit(self) -> int:
        """quirk: both hands on it make it harder to hit with"""
        return super().to_hit() + (15 if has_flag(self.ch, PlayerFlag.THANDW) else 0)

    def handed(self) -> None:
        ch = self.ch
        if not has_flag(ch, PlayerFlag.THANDW):
            return
        self.dmg = add_share(self.dmg, 1.2)
        if not ch.is_npc() and not self.style.gun:
            share = tier(ch.skill_base(Skill.TWOHAND), ((100, 0.5), (75, 0.25), (50, 0.1)))
            if share is not None:
                self.dmg = add_share(self.dmg, share)
            self.style.reach(self)

    def find_mark(self) -> None:
        super().find_mark()
        if has_flag(self.ch, PlayerFlag.THANDW) and self.gun and self.mark is not Mark.FACE and headshot(self.ch):
            self.mark = Mark.FACE
            self.send("@GBoom headshot!@n\r\n")

    def followed_up(self) -> None:
        g, ch = self.g, self.ch
        if not self.style.gun:
            in_main = ch.equipment[WearSlot.WIELD]
            if in_main is not None:
                self.fireshield_burns(in_main)
            else:  # quirk: the victim isn't told when an off hand alone is fireproof
                self.fireshield_burns(ch.equipment[WearSlot.OFFHAND], tells=False)
            self.pay(self.stcost)
            wear_out(ch, self.weapon, self.vict)
        if not ch.is_npc() and has_flag(ch, PlayerFlag.THANDW):
            _learn_or_practise(ch, Skill.TWOHAND, True, "@GYou learn the very basics of two-handing your weapon!@n\r\n")
        off = ch.equipment[WearSlot.OFFHAND]
        if off is not None:
            _learn_or_practise(
                ch,
                Skill.DUAL_WIELD,
                off.type_flag != ItemType.LIGHT,
                "@GYou learn the very basics of dual-wielding!@n\r\n",
            )
            self.off_hand_follows()
        handle_multihit(g, ch, self.vict)


def _learn_or_practise(ch: Character, skill: Skill, may: bool, learnt: str) -> None:
    """Learns skill (at 10 to 15) if it hasn't it, has a slot for it, and may; or else practises it."""
    if not ch.skill(skill) and slot_count(ch) + 1 <= ch.skill_slots and may:
        ch.set_skill_base(skill, rand_number(ch.world, 10, 15))
        ch.send("{}", learnt)
    else:
        ch.improve_skill(skill, 0)


# A mob's skill with its off hand, by its level: (most, low, high) (quirk: never used, as mobs keep no dual wield skill
# to follow up with)
_MOB_OFF_HAND: Final = (
    (10, 30, 50), (20, 30, 60), (30, 30, 70), (50, 40, 80), (70, 50, 90), (80, 60, 100), (90, 70, 100), (100, 80, 100),
    (2147483647, 95, 100),
)  # fmt: skip


class OffHandBlow(WeaponBlow):
    """The off hand's follow-up, at whoever ch is fighting here."""

    main = False
    # quirk: what would land on an arm or a leg lands on the chest
    marks = (Mark.STOMACH, Mark.FACE, Mark.CHEST, Mark.CHEST, Mark.CHEST)
    vanish_tires = 200

    mastered: bool  # dual wielding

    def execute(self) -> None:
        ch = self.ch
        weapon = ch.equipment[WearSlot.OFFHAND]
        if weapon is None:
            return
        self.stcost = ch.effective_maximum_power_level() // 150 + weapon.weight
        if ch.race is Race.ANDROID:
            self.stcost = int(self.stcost * 0.25)
        if not ch.can_bear_gravity():
            return
        if not ch.has_arms():
            self.send("With what arms!?\r\n")
            return
        _strain_broken_arm(ch)
        if ch.fighting is None or not ch.has_points_for(0, self.stcost):
            return
        self.take_up(weapon)
        self.gun = self.style.gun
        self.practise_style()
        self.mastered = False
        if not self.gun:
            skill = ch.skill_base(Skill.DUAL_WIELD)
            self.mastered = skill >= 100
            less = tier(skill, ((100, 0.30), (50, 0.25)))
            if less is not None:
                self.stcost = add_share(self.stcost, -less)
        if ch.is_npc():
            _, low, high = next(b for b in _MOB_OFF_HAND if ch.total_level() <= b[0])
            self.roll = rand_number(self.g, low, high)
        foe = ch.fighting
        here = foe is not None and foe.in_room == ch.in_room  # pyright: ignore[reportUnnecessaryComparison]
        if self.gun:
            if ch.gold < 1:
                self.send("You do not have enough zenni. You need 1 zenni per shot.\r\n")
                return
            ch.gold -= 1
        cool_down(ch, self.cooldown_time())
        if not here:  # fighting someone elsewhere
            self.send("Error! Please report.\r\n")
            return
        self.vict = foe
        if ch.can_kill(foe, None, 1 if self.gun else 0):
            self.strike_at()

    def defences(self) -> Defences:
        avoiding = super().defences()
        if not self.mastered:
            return avoiding
        # quirk: each is cut by a tenth of the parry that is left
        parry = add_share(avoiding.parry, -0.1)
        return Defences(parry, int(avoiding.block - parry * 0.1), int(avoiding.dodge - parry * 0.1))

    def followed_up(self) -> None:
        if not self.style.gun:
            self.fireshield_burns(self.ch.equipment[WearSlot.OFFHAND])
            self.pay(self.stcost)


# Using an arm broken (above 0 and below 50) when the other is gone hurts it more: (arm, other, strained, to_char,
# to_room)
_ARMS: Final = (
    (
        Limb.RIGHT_ARM,
        Limb.LEFT_ARM,
        "Using your broken right arm has damaged it more!@n\r\n",
        "@RYour right arm has fallen apart!@n",
        "@r$n@R's right arm has fallen apart!@n",
    ),
    (
        Limb.LEFT_ARM,
        Limb.RIGHT_ARM,
        "Using your broken left arm has damaged it more!@n\r\n",
        "@RYour left arm has fallen apart!@n",
        "@r$n@R's left arm has fallen apart!@n",
    ),
)


def _strain_broken_arm(ch: Character) -> None:
    g = ch.world
    for arm, other, strained, to_char, to_room in _ARMS:
        if 0 < ch.limb(arm) < 50 and ch.limb(other) < 0:
            ch.send(strained)
            ch.set_limb(arm, ch.limb(arm) - rand_number(g, 3, 5))
            if ch.limb(arm) < 0:
                act(g, to_char, True, ch, None, None, act_target(act_to.actor))
                act(g, to_room, True, ch, None, None, act_target(act_to.room))
            return
