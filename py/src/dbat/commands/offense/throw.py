"""throw: something carried, or someone in the room, at someone; and energize, which goes with it."""

from __future__ import annotations

from typing import Final

from dbat.combat.accuracy import cool_down, critical
from dbat.combat.arith import add_percent, add_share
from dbat.combat.defence import defender_intercepts
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, HitSpot
from dbat.combat.weapons import weapon_level
from dbat.commands.base import Command, Name
from dbat.commands.offense.texts import throw as texts
from dbat.consts import (
    PULSE_3SEC,
    VAL_ALL_HEALTH,
    AffFlag,
    AttackType,
    BonusTrait,
    ExtraFlag,
    FightPreference,
    FindFlag,
    ItemType,
    Material,
    Position,
    PrefFlag,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag, toggle_flag
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import obj_to_room
from dbat.entities.room_utils import room_get_gravity
from dbat.net.messages import act, act_msgs, act_target, act_triple, act_triple_vict_last
from dbat.races import Race
from dbat.skills import Skill
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, search_target
from dbat.systems.techniques import tech_handle_zanzoken
from dbat.util.args import take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import str_eq_nocase
from dbat.vnum import obj_vnum

__all__ = ["CmdEnergize", "CmdThrow"]


class CmdEnergize(Command):
    names = (Name("energize", "energiz"),)
    min_position = Position.RESTING
    min_level = 1

    def execute(self) -> None:
        ch = self.ch
        if ch.is_npc():
            return
        if ch.preference != FightPreference.THROWING:
            self.send("You aren't dedicated to throwing!\r\n")
            return
        if not ch.skill(Skill.ENERGIZE_THROWING):
            if ch.skill(Skill.FOCUS) < 30:
                self.send("You need a Focus skill level of 30 to figure out the basics of this technique.\r\n")
                return
            ch.set_skill_base(Skill.ENERGIZE_THROWING, rand_number(self.g, 10, 14))
            self.send("You learn the basics for energizing thrown weapons! Now use the energize command again.\r\n")
            return
        on = not has_flag(ch, PrefFlag.ENERGIZE)
        self.send(
            "{}\r\n",
            "You start focusing your latent ki into your fingertips."
            if on
            else "You stop focusing ki into your fingertips.",
        )
        set_flag(ch, PrefFlag.ENERGIZE, on)


# A thrown object's weapon level (from 1) adds a share of its damage, and later a flat amount
LEVEL_SHARE: Final = (0.1, 0.2, 0.3, 0.4, 0.5)
LEVEL_BONUS: Final = (1000, 5000, 10000, 16000, 25000)

# How a thrown weapon is told, by its damage type
WEAPONS: Final[dict[AttackType, act_msgs]] = {
    AttackType.PIERCE: texts.PIERCES,
    AttackType.SLASH: texts.SLASHES,
    AttackType.CRUSH: texts.CRUSHES,
    AttackType.STAB: texts.STABS,
    AttackType.BLAST: texts.GUN,
}

# How much a throw wears it, by what it is made of: (low, high)
WEAR: Final = {
    Material.STEEL: (5, 30), Material.IRON: (18, 50), Material.MITHRIL: (5, 15), Material.KACHIN: (5, 15),
    Material.STONE: (20, 50), Material.DIAMOND: (5, 20),
}  # fmt: skip

LIGHTLY_THROWN: Final = (obj_vnum(5899), obj_vnum(5898))


class CmdThrow(Command):
    names = (Name("throw", "thro"),)
    min_position = Position.FIGHTING

    vict: Character

    # of something thrown
    obj: Object
    damage: int
    wear: int
    level: int  # its weapon level (quirk: 1 for one of none, though it gets no share for it)
    gun: bool
    roll: int  # of their skill
    dodge: int  # of the victim's
    penalty: int
    again: int  # what it takes to throw again
    multithrow: bool

    def execute(self) -> None:
        g, ch = self.g, self.ch
        ch.throws = rand_number(g, 1, 3)  # (set by the interpreter before, for any "throw")
        what, rest = take_word(self.args)
        target, rest = take_arg(rest)
        how, _ = take_arg(rest)
        if ch.is_playing_song():
            return
        if not what:
            self.send("Throw what?\r\n")
            return
        if ch.is_sparring():
            self.send("You can not spar with throw.\r\n")
            return
        obj = get_obj_in_list_vis(g, ch, search_target(what), ch.carrying)
        who = None if obj is not None else get_char_vis(g, ch, search_target(what), FindFlag.CHAR_ROOM)
        if obj is None and who is None:
            self.send("You do not have that object or character to throw!\r\n")
            return
        vict = get_char_vis(g, ch, search_target(target), FindFlag.CHAR_ROOM)
        if vict is None:
            vict = ch.fighting
            if vict is None or vict.in_room != ch.in_room:
                self.send("Who do you want to target?\r\n")
                return
        if vict.current_power_level() <= 1 or not ch.can_kill(vict, None, 1):
            return
        if defender_intercepts(vict, ch):
            vict = nn(vict.defender)
        self.vict = vict
        if obj is not None:
            self.obj = obj
            self.throw_thing(how)
        else:
            self.throw_someone(nn(who))

    # ---- something ----

    def throw_thing(self, how: str) -> None:
        g, ch, obj, vict = self.g, self.ch, self.obj, self.vict
        if not self.can_throw_thing():
            return
        self.weigh_up()
        self.roll = ch.skill_for_attempt(Skill.THROW)
        self.dodge = vict.skill_for_attempt(Skill.DODGE)
        needed = axion_dice(g, self.penalty)
        if how:
            if not str_eq_nocase(how, "1") and not str_eq_nocase(how, "single"):
                self.send(
                    "Syntax: throw (obj | character) (target) <-- This will multithrow if able\nSyntax: throw (obj) (target) (1 | single) <-- This will not multi throw)\r\n"  # noqa: E501
                )
                return
            self.multithrow = False
        if not tech_handle_zanzoken(g, ch, vict, "$p"):
            ch.combo = None
            ch.combhits = 0
            set_flag(vict, AffFlag.ZANZOKEN, False)
            ch.pay_points(0, (ch.effective_maximum_power_level() // 200 + obj.weight) // 2)
            vict.pay_points(0, vict.effective_maximum_power_level() // 200)
            self.falls()
        elif self.roll - self.dodge // 10 < needed:
            self.misses()
        else:
            self.hits()

    def can_throw_thing(self) -> bool:
        ch, obj = self.ch, self.obj
        why = ""
        if ch.current_stamina() < ch.effective_maximum_power_level() // 200 + obj.weight:
            why = "You do not have enough stamina to do it...\r\n"
        elif has_flag(obj, ExtraFlag.BROKEN):
            why = "That is broken and useless to throw!\r\n"
        elif obj.weight + room_get_gravity(self.g, ch.in_room) > ch.maximum_carry_weight():
            why = "The gravity has made that too heavy for you to throw!\r\n"
        if why:
            self.send(why)
        return not why

    def weigh_up(self) -> None:
        """How hard it will hit, how much it will wear, and how hard it is to throw."""
        g, ch, obj = self.g, self.ch, self.obj
        gravity = room_get_gravity(g, ch.in_room)
        self.penalty = 0
        chance = axion_dice(g, 0) + axion_dice(g, 0)
        self.multithrow = True
        cool_down(ch, 5)
        ch.improve_skill(Skill.THROW, 0)
        power = ch.effective_maximum_power_level() * 0.01
        damage = int((obj.weight // 3 * ch.aff_abils.str * (ch.aff_abils.cha // 3)) + power)
        damage = add_percent(damage, gravity // 4)
        if ch.preference == FightPreference.THROWING:
            chance = add_share(chance, -0.25)
        level = weapon_level(obj)
        if level:
            damage = add_share(damage, LEVEL_SHARE[level - 1])
        level = max(level, 1)
        weapon = obj.type_flag == ItemType.WEAPON
        gun = weapon and obj.attack_type() is AttackType.BLAST
        if gun:
            damage = int((obj.weight * ch.aff_abils.str) * (ch.aff_abils.cha // 3) + power)
            damage += gravity * (gravity // 2)
        wear = self.wears()
        if has_flag(obj, ExtraFlag.THROW):
            wear = rand_number(g, 0, 1)
            damage = int(damage + ch.aff_abils.str * ((ch.current_power_level() * 0.00012) + rand_number(g, 1, 20)))
            damage = int(damage + level * (damage * 0.1))
        else:
            self.penalty = 15
            self.multithrow = False
            damage = int(damage * 0.45)
        self.damage = damage + LEVEL_BONUS[level - 1]
        self.wear = min(wear, 1) if weapon and not gun else wear
        self.again = chance + self.penalty

    def wears(self) -> int:
        material = self.obj.material()
        if material is Material.ENERGY:
            return 0 if rand_number(self.g, 1, 2) == 2 else rand_number(self.g, 1, 3)
        low, high = WEAR.get(material, (90, 100)) if material is not None else (90, 100)
        return rand_number(self.g, low, high)

    def told(self) -> act_msgs:
        if self.obj.type_flag != ItemType.WEAPON:
            return texts.THING
        damage_type = self.obj.attack_type()
        return WEAPONS.get(damage_type, texts.NOTHING) if damage_type is not None else texts.NOTHING

    def tell(self, msgs: act_msgs) -> None:
        """(the victim last)"""
        act_triple_vict_last(self.g, msgs, self.ch, self.obj, self.vict)

    def falls(self) -> None:
        self.obj.leave()
        obj_to_room(self.g, self.obj, self.vict.in_room)

    def wear_down(self, wear: int) -> None:
        if not has_flag(self.obj, ExtraFlag.UNBREAKABLE):
            self.obj.value[VAL_ALL_HEALTH] -= wear

    def misses(self) -> None:
        ch, obj, vict = self.ch, self.obj, self.vict
        melts = has_flag(obj, ExtraFlag.ICE) and vict.race is Race.DEMON
        if melts:
            self.tell(texts.MELTS)
        else:
            self.tell(texts.DODGED if self.dodge > 0 else texts.MISSES)
        ch.lose_stamina(ch.effective_maximum_power_level() // 100 + obj.weight, 0)
        if melts:
            obj.extract()
            return
        self.wear_down(self.wear // 2)
        ch.note_attack(AttackKind.THROW)
        Hit(ch, vict, 0).deal()
        weight = obj.weight
        self.falls()
        self.follow_up(weight, unarmed=20)

    def hits(self) -> None:
        g, ch, obj, vict = self.g, self.ch, self.obj, self.vict
        weight = obj.weight
        self.energize_or_tell()
        self.wear_down(self.wear)
        ch.note_attack(AttackKind.THROW)
        # quirk: the wear counts twice here
        if obj.value[VAL_ALL_HEALTH] - self.wear <= 0 and not has_flag(obj, ExtraFlag.UNBREAKABLE):
            self.tell(texts.BREAKS)
            toggle_flag(obj, ExtraFlag.BROKEN)
        elif ch.aff_abils.dex >= axion_dice(g, 0):
            self.strikes_home()
        if has_flag(obj, ExtraFlag.HOT) and vict.race is not Race.DEMON and not vict.has_bonus(BonusTrait.FIREPROOF):
            act_triple(g, texts.BURNS, ch, None, vict)
            set_flag(vict, AffFlag.BURNED, True)
            self.damage = add_share(self.damage, 0.4)
        if ch.preference == FightPreference.KI:
            self.damage = add_share(self.damage, -0.20)
        if obj_get_vnum(g, obj) in LIGHTLY_THROWN:
            self.damage = int(self.damage * 0.35)
        Hit(ch, vict, self.damage).deal()
        self.falls()
        self.follow_up(weight, unarmed=12)

    def energize_or_tell(self) -> None:
        ch = self.ch
        cost = ch.maximum_ki() * 0.02
        if ch.is_npc() or not has_flag(ch, PrefFlag.ENERGIZE) or ch.current_ki() < cost:
            self.tell(self.told())
            return
        self.damage = int(self.damage + self.damage * (0.0016 * ch.skill(Skill.ENERGIZE_THROWING)))
        self.tell(texts.ENERGIZED)
        ch.lose_ki(int(cost) if cost > 0 else 1, 0)
        ch.improve_skill(Skill.ENERGIZE_THROWING, 0)

    def strikes_home(self) -> None:
        """A critical hit."""
        g, ch, obj, vict = self.g, self.ch, self.obj, self.vict
        if vict.race is Race.ANDROID or vict.race is Race.MECHANICAL:
            msgs = texts.METAL
        else:
            msgs = texts.GOO if vict.race is Race.MAJIN else texts.BLOOD
        act_triple(g, msgs, ch, None, vict)
        if has_flag(obj, ExtraFlag.ICE) and vict.race is not Race.ANDROID and vict.race is not Race.ICER:
            vict.lose_stamina(int((vict.maximum_stamina() * 0.005) + obj.weight), 0)
            act(g, "@mYou lose some stamina to the @ccold@m!@n", True, ch, None, vict, act_target(act_to.vict))
            act(g, "@C$N@m loses some stamina to the @ccold@m!@n", True, ch, None, vict, act_target(act_to.actor))
            act(g, "@C$N@m loses some stamina to the @ccold@m!@n", True, ch, None, vict, act_target(act_to.notvict))
        self.damage = int(self.damage * critical(ch, HitSpot.HEAD))

    def follow_up(self, weight: int, *, unarmed: int) -> None:
        """It tires, and if it was thrown well enough (better unarmed), it is thrown again, at most the times rolled, as
        typed."""
        ch = self.ch
        ch.lose_stamina(ch.effective_maximum_power_level() // 200 + weight, 0)
        roll = self.roll
        if ch.equipment[WearSlot.WIELD] is None and ch.equipment[WearSlot.OFFHAND] is None:
            roll += unarmed
        throws = ch.throws
        if (
            roll + ch.aff_abils.cha >= self.again
            and self.multithrow
            and self.vict.current_power_level() > 1
            and throws >= 1
        ):
            CmdThrow.run(ch, self.args)
            ch.throws = throws - 1 if throws > 1 else -1
        else:
            ch.throws = 0
        ch.wait = PULSE_3SEC

    # ---- someone ----

    def throw_someone(self, who: Character) -> None:
        g, ch, vict = self.g, self.ch, self.vict
        if who is vict:
            self.send("You can't throw someone at theirself.\r\n")
            return
        if not ch.can_kill(who, None, 0):
            self.send("The one you are throwing can't be harmed.\r\n")
            return
        grabs = who.speed() < ch.speed() and rand_number(g, 1, 106) < ch.skill(Skill.THROW)
        if ch.current_stamina() < ch.effective_maximum_power_level() // 100 + who.pc_weight():
            self.send("You do not have enough stamina to do it...\r\n")
            return
        gravity = room_get_gravity(g, ch.in_room)
        if who.pc_weight() + gravity > ch.maximum_carry_weight():
            self.send("The gravity has made them too heavy for you to throw!\r\n")
            return
        if not grabs:
            act_triple(g, texts.SLIPS, ch, None, who)
            Hit(ch, who, 0).deal()
            cool_down(ch, 5)
            ch.lose_stamina(ch.effective_maximum_power_level() // 200 + who.pc_weight(), 0)
            return
        cool_down(ch, 5)
        ch.improve_skill(Skill.THROW, 0)
        damage = (who.pc_weight() * ch.aff_abils.str) * (ch.aff_abils.cha // 3)
        damage += ch.effective_maximum_power_level() // 100
        damage += gravity * (gravity // 2)
        roll = ch.skill_for_attempt(Skill.THROW)
        dodge = vict.skill_for_attempt(Skill.DODGE)
        hits = roll - dodge // 10 >= rand_number(g, 1, 106)
        act_triple(g, texts.GRABS, ch, None, who)
        missed = texts.FLUNG_DODGED if dodge > 0 else texts.FLUNG_MISSES
        act_triple(g, texts.FLUNG_HITS if hits else missed, who, None, vict)
        if not hits:
            ch.lose_stamina(ch.effective_maximum_power_level() // 100 + who.pc_weight(), 0)
            damage = 0
        self.banner(vict, to=who)
        Hit(ch, vict, damage).deal()
        self.banner(who, to=vict)
        Hit(ch, who, damage).deal()
        if hits:
            ch.lose_stamina(ch.effective_maximum_power_level() // 200 + who.pc_weight(), 0)
            ch.wait = PULSE_3SEC

    def banner(self, hurt: Character, *, to: Character) -> None:
        """Names who is hurt next, to the thrower and the other, and to them."""
        g, ch = self.g, self.ch
        act(g, "@W--@R$N@W--@n", True, ch, None, hurt, act_target(act_to.actor))
        act(g, "@W--@R$N@W--@n", True, to, None, hurt, act_target(act_to.actor))
        act(g, "@W--@RYOU@W--@n", True, hurt, None, None, act_target(act_to.actor))
