"""Character methods: combat (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: E501, SIM102 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

from dbat.combat.kinds import AttackKind, Hold
from dbat.consts import BonusTrait, Condition, Mutation, Position
lazy from dbat.consts import (
    AffFlag,
    ExtraFlag,
    MobFlag,
    PlayerFlag,
    PrefFlag,
    RoomFlag,
    act_to,
)
lazy from dbat.entities import Character, MobTemplate, Object
lazy from dbat.entities.character_utils import BREAKABLE_UNBREAKABLES, GRAV_NEEDS, GRAV_THRESHOLDS
lazy from dbat.entities.flags import has_flag, set_flag
lazy from dbat.net.messages import act, act_target
lazy from dbat.races import Race
lazy from dbat.senseis import Sensei
lazy from dbat.skills import Skill, Spell
lazy from dbat.util.rng import axion_dice, rand_number
lazy from dbat.vnum import obj_vnum

__all__ = ["Combat", "CombatTemplate"]


class Combat:
    __slots__ = ()

    @property
    def last_blow(self: Character) -> AttackKind | None:
        """What their last attack was; None once their fire shield has burned someone since."""
        return self.lastattack if not self.burns else None

    def note_attack(self: Character, kind: AttackKind) -> None:
        self.lastattack = kind
        self.burns = 0

    def seize(self: Character, vict: Character, hold: Hold) -> None:
        self.grappling = vict
        vict.grappled = self
        self.hold = vict.hold = hold

    def release_held(self: Character) -> None:
        """Lets go of whoever they have in a hold."""
        held = self.grappling
        if held is not None:
            held.grappled = None
            self.grappling = None
            self.hold = held.hold = None

    def break_hold(self: Character) -> None:
        """Gets loose of whoever has them in a hold."""
        holder = self.grappled
        if holder is not None:
            holder.grappling = None
            self.grappled = None
            self.hold = holder.hold = None

    def burned_back(self: Character) -> bool:
        """Whether their fire shield has burned someone and the damage is still to be dealt."""
        return self.burns > 0

    def can_kill(self: Character, vict: Character | None, obj: Object | None, num: int) -> bool:
        """Whether ch may attack vict (or obj), telling them why not. num: 0 a melee attack, 2 a ki one (which the
        afterlife allows), 3 a tier 4 or area one (which a spiral can't stop)."""
        # Target Related
        if not self.is_npc() and has_flag(self, PlayerFlag.HEALT):
            self.send("You are inside a healing tank!\r\n")
            return False
        if self.carry_weight > self.maximum_carry_weight():
            self.send("You are weighted down too much!\r\n")
            return False
        if vict is not None:
            return self._may_attack(vict, num) and self._reaches(vict, num)
        if obj is not None:
            return self._may_break(obj)
        self.send("Error: Report to imm.")
        return False

    def _may_attack(self: Character, vict: Character, num: int) -> bool:
        """Whether nothing stops ch attacking vict (telling ch what does)."""
        g = self.world
        if vict.current_power_level() <= 0 and vict.fighting:
            return False
        if has_flag(g.room(self.in_room), RoomFlag.PEACEFUL):
            self.send("This room just has such a peaceful, easy feeling...\r\n")
            return False
        if vict is self:
            self.send("That's insane, don't hurt yourself. Hurt others! That's the key to life ^_^\r\n")
            return False
        if vict.gooptime > 0:
            self.send("It seems like it'll be hard to kill them right now...\r\n")
            return False
        if self.carried_character():
            self.send("You are too busy protecting the person on your shoulder!\r\n")
            return False
        if vict.carrier():
            self.send("They are being protected by someone else!\r\n")
            return False
        if has_flag(vict, AffFlag.PARALYZE):
            self.send("They are a statue, just leave them alone...\r\n")
            return False
        if has_flag(vict, MobFlag.NOKILL):
            self.send("But they are not to be killed!\r\n")
            return False
        if self.majinize == vict.id:
            self.send("You can not harm your master!\r\n")
            return False
        if (self.has_bonus(BonusTrait.COWARD)
                and float(vict.effective_maximum_power_level()) > float(self.effective_maximum_power_level()) + (self.effective_maximum_power_level() * 0.5)
                and not self.fighting):  # fmt: skip
            self.send("You are too cowardly to start anything with someone so much stronger than yourself!\r\n")
            return False
        if vict.majinize == self.id:
            self.send("You can not harm your servant.\r\n")
            return False
        if ((self.grappling and self.hold is not Hold.GRAB)
                or (self.grappled and self.hold in (Hold.HOLD, Hold.WRAP))):  # fmt: skip
            self.send("You are too busy grappling!{}\r\n", " Try 'escape'!" if self.grappled is not None else "")  # fmt: skip
            return False
        if self.grappling and self.grappling is not vict:
            self.send("You can't reach that far in your current position!\r\n")
            return False
        if self.grappled and self.grappled is not vict:
            self.send("You can't reach that far in your current position!\r\n")
            return False
        if (not self.is_npc() and not vict.is_npc() and has_flag(self, AffFlag.SPIRIT)
                and (not self.is_sparring() or not vict.is_sparring()) and num != 2):  # fmt: skip
            self.send("You can not fight other players in AL/Hell.\r\n")
            return False
        if (vict.total_level() <= 8 and not self.is_npc() and not vict.is_npc()
                and (not self.is_sparring() or not vict.is_sparring())):  # fmt: skip
            self.send("Newbie Shield Protects them!\r\n")
            return False
        if (self.total_level() <= 8 and not self.is_npc() and not vict.is_npc()
                and (not self.is_sparring() or not vict.is_sparring())):  # fmt: skip
            self.send("Newbie Shield Protects you until level 8.\r\n")
            return False
        if has_flag(vict, PlayerFlag.SPIRAL) and num != 3:
            self.send(
                "Due to the nature of their current technique anything less than a Tier 4 or AOE attack will not work on them.\r\n"
            )
            return False
        absorbing = self.absorbing
        if absorbing is not None:
            self.send("You are too busy absorbing {}!\r\n", absorbing.display_name())
            return False
        absorbby = self.absorbby
        if absorbby is not None:
            self.send("You are too busy being absorbed by {}!\r\n", absorbby.display_name())
            return False
        return True

    def _reaches(self: Character, vict: Character, num: int) -> bool:
        """Whether ch can reach vict, up or down (a Namek stretching to), telling ch why not."""
        from dbat.net.messages import act, act_target

        if vict.altitude != self.altitude and self.race is Race.NAMEK:
            act("@GYou stretch your limbs toward @g$N@G in an attempt to hit $M!@n", True, self, None, vict,
                act_target(act_to.actor))  # fmt: skip
            act("@g$n@G stretches $s limbs toward @RYOU@G in an attempt to land a hit!@n", True, self, None, vict,
                act_target(act_to.vict))  # fmt: skip
            act("@g$n@G stretches $s limbs toward @g$N@G in an attempt to hit $M!@n", True, self, None, vict,
                act_target(act_to.notvict))  # fmt: skip
            return True
        if has_flag(self, AffFlag.FLYING) and not has_flag(vict, AffFlag.FLYING) and num == 0:
            self.send("You are too far above them.\r\n")
            return False
        if not has_flag(self, AffFlag.FLYING) and has_flag(vict, AffFlag.FLYING) and num == 0:
            self.send("They are too far above you.\r\n")
            return False
        if not self.is_npc() and self.altitude > vict.altitude and not vict.is_npc() and num == 0:
            if vict.altitude < 0:
                vict.altitude = self.altitude
                return True
            self.send("You are too far above them.\r\n")
            return False
        if not self.is_npc() and self.altitude < vict.altitude and not vict.is_npc() and num == 0:
            if vict.altitude > 2:
                vict.altitude = self.altitude
                return True
            self.send("They are too far above you.\r\n")
            return False
        return True

    def _may_break(self: Character, obj: Object) -> bool:
        """Whether ch may attack obj, telling ch why not."""
        g = self.world
        from dbat.entities.objects import obj_get_vnum

        if has_flag(g.room(self.in_room), RoomFlag.PEACEFUL):
            self.send("This room just has such a peaceful, easy feeling...\r\n")
            return False
        if has_flag(obj, ExtraFlag.UNBREAKABLE) and obj_get_vnum(obj) not in BREAKABLE_UNBREAKABLES:
            self.send("You can't hit that, it is protected by the immortals!\r\n")
            return False
        if has_flag(self, AffFlag.FLYING):
            self.send("You are too far above it.\r\n")
            return False
        if has_flag(obj, ExtraFlag.BROKEN):
            self.send("It is already broken!\r\n")
            return False
        return True

    def _escapes(self: Character, blocker: Character, how: str) -> None:
        from dbat.net.messages import act, act_target

        act(
            f"$n proves $s great skill and escapes from $N{how}!",
            True,
            self,
            None,
            blocker,
            act_target(act_to.notvict),
        )
        act(
            f"$n proves $s great skill and escapes from {'your attempted block' if how else 'you'}!",
            True,
            self,
            None,
            blocker,
            act_target(act_to.vict),
        )
        act(
            f"Using your great skill you manage to escape from $N{how}!",
            True,
            self,
            None,
            blocker,
            act_target(act_to.actor),
        )
        self.blocked = None
        blocker.blocks = None

    def gets_past_blockers(self: Character) -> bool:
        """Whether ch gets past whoever blocks their way (saying so either way)."""
        g = self.world
        from dbat.net.messages import act, act_target

        blocker = self.blocked
        if blocker is None:
            return True

        if self.speed() < blocker.speed() and blocker.position > Position.SITTING:
            if not has_flag(blocker, AffFlag.BLIND) and not has_flag(blocker, PlayerFlag.EYEC):
                minimum = min(blocker.aff_abils.cha + rand_number(g, 5, 20), 100)
                escape = self.skill(Skill.ESCAPE)
                if not escape or (escape and escape < rand_number(g, minimum, 120)):
                    act(
                        "$n tries to leave, but can't outrun $N!",
                        True,
                        self,
                        None,
                        blocker,
                        act_target(act_to.notvict),
                    )
                    act(
                        "$n tries to leave, but can't outrun you!",
                        True,
                        self,
                        None,
                        blocker,
                        act_target(act_to.vict),
                    )
                    act("You try to leave, but can't outrun $N!", True, self, None, blocker, act_target(act_to.actor))
                    if has_flag(self, AffFlag.FLYING) and not has_flag(blocker, AffFlag.FLYING) and self.altitude == 1:
                        blocker.send("You're now floating in the air.\r\n")
                        set_flag(blocker, AffFlag.FLYING, True)
                        blocker.altitude = self.altitude
                    elif (
                        has_flag(self, AffFlag.FLYING) and not has_flag(blocker, AffFlag.FLYING) and self.altitude == 2
                    ):
                        blocker.send("You're now floating high in the sky.\r\n")
                        set_flag(blocker, AffFlag.FLYING, True)
                        blocker.altitude = self.altitude
                    return False
            self._escapes(blocker, "'s attempted block")
        elif blocker.position <= Position.SITTING:
            self._escapes(blocker, "")
        else:
            self._escapes(blocker, "'s attempted block")
        return True

    def chance_to_hit(self: Character) -> int:
        g = self.world
        num = axion_dice(g, 0)

        if self.is_npc():
            return num

        if self.condition(Condition.DRUNK) > 4:
            num += self.condition(Condition.DRUNK)

        return num

    def is_sparring(self: Character) -> bool:
        if self.is_npc() and has_flag(self, MobFlag.SPAR):
            return True
        return not self.is_npc() and has_flag(self, PlayerFlag.SPAR)

    # ---- a mob's memory of who attacked it (mobact.cpp's remember() and clearMemory()) ----

    def remember_attacker(self: Character, victim: Character) -> None:
        """A mob remembers the player who attacked it, unless one of them is sparring or the player is above hassle."""
        if not self.is_npc() or victim.is_npc() or has_flag(victim, PrefFlag.NOHASSLE):
            return
        present = self.mob_specials.memory.contains(victim.idnum)
        if not present and not has_flag(self, MobFlag.SPAR) and not has_flag(victim, PlayerFlag.SPAR):
            self.mob_specials.memory.add(victim.idnum)

    def remembers(self: Character, victim: Character) -> bool:
        """Whether a mob remembers victim attacking it."""
        return self.mob_specials.memory.contains(victim.idnum)

    def forget_attackers(self: Character) -> None:
        self.mob_specials.memory.clear()

    def spar_trains(self: Character) -> bool:
        f = self.fighting
        return (f is not None and not self.is_npc() and has_flag(self, PlayerFlag.SPAR) and not f.is_npc()
                and has_flag(f, PlayerFlag.SPAR))  # fmt: skip

    def _is_grappling_hold(self: Character) -> bool:
        return self.grappling is not None or self.grappled is not None

    def _speed_base(self: Character) -> int:
        cha = self.aff_abils.cha
        per = 1200 if self.race is Race.BIO else 1000
        return (cha * self.aff_abils.dex) * (self.effective_maximum_power_level() // per) // per + (
            cha * (self.kaioken * 100)
        )

    def _speed_encumbered(self: Character) -> float:
        return self._speed_base() - (self._speed_base() * self.encumbrance())

    def _speed_floored(self: Character) -> float:
        return self._speed_encumbered() if self._speed_encumbered() > self.aff_abils.cha else self.aff_abils.cha

    def situational_speed(self: Character) -> float:
        if self._is_grappling_hold():
            return self.aff_abils.cha
        if self.is_konatsu_or_demon() and has_flag(self, AffFlag.FLYING):
            return self._speed_floored() * 1.25
        return self._speed_floored()

    def _speed_racial_bonus(self: Character) -> float:
        if self.race is not Race.ARLIAN:
            return 0
        if has_flag(self, AffFlag.SHELL):
            return self._speed_floored() * -0.5
        return self._speed_floored() * 0.5 if self.is_male() and has_flag(self, AffFlag.FLYING) else 0

    def _speed_mutant_boost(self: Character) -> float:
        if self.has_mutation(Mutation.EXTREME_SPEED):
            return (self.situational_speed() + self._speed_racial_bonus() + self.speedboost) * 0.3
        return 0

    def speed(self: Character) -> float:
        return self.situational_speed() + self._speed_racial_bonus() + self.speedboost + self._speed_mutant_boost()

    def second_roll_check(self: Character) -> bool:
        g = self.world
        figure = int(10 + self.total_level() * 1.6)

        chance = axion_dice(g, 0) + axion_dice(g, 0) + rand_number(g, 0, 20)

        return figure >= chance

    def purge_homing(self: Character) -> None:
        g = self.world
        from dbat.entities.objects import obj_get_vnum

        for obj in g.room_contents(self.in_room):
            if obj_get_vnum(obj) in (obj_vnum(80), obj_vnum(81)):
                if obj.target is self or obj.user is self:
                    act(
                        "$p @wloses its target and flies off into the distance.@n",
                        True,
                        None,
                        obj,
                        None,
                        act_target(act_to.room),
                    )
                    obj.extract()
                    continue

    def dispel_ash(self: Character) -> None:
        g = self.world
        from dbat.entities.objects import obj_get_vnum

        ash = None
        for obj in g.room_contents(self.in_room):
            if obj_get_vnum(obj) == obj_vnum(1306):
                ash = obj

        if ash is not None:
            roll = axion_dice(g, 0)
            bonus = {3: 0, 2: 10, 1: 20}.get(ash.cost)
            if bonus is not None and self.aff_abils.intel + bonus > roll:
                act(
                    "@GYou clear the air with the shockwaves of your power!@n",
                    True,
                    self,
                    ash,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    "@C$n@G clears the air with the shockwaves of $s power!@n",
                    True,
                    self,
                    ash,
                    None,
                    act_target(act_to.room),
                )
                ash.extract()

    def gravity_cost(self: Character, num: int) -> bool:
        g = self.world
        from dbat.entities.room_utils import room_get_gravity

        cost = 0
        if not self._can_tolerate_gravity(room_get_gravity(g, self.in_room)):
            cost = room_get_gravity(g, self.in_room) ^ 2  # (quirk: a bitwise xor, meant a square)

        if not num:
            if cost:
                self.send("You sweat bullets straining against the current gravity.\r\n")
            if self.current_stamina() > cost:
                self.lose_stamina(cost, 0)
                return True
            self.lose_stamina(cost, 0)
            return False
        return self.current_stamina() > cost + num

    def can_bear_gravity(self: Character) -> bool:
        """Gravity Related"""
        g = self.world
        from dbat.entities.room_utils import room_get_gravity

        grav = room_get_gravity(g, self.in_room)
        need = GRAV_NEEDS.get(grav)
        if (
            need is not None
            and self.effective_maximum_power_level() < need
            and (grav != 10 or (self.sensei is not Sensei.BARDOCK and not self.is_npc()))
        ):
            self.send("You are hardly able to move in this gravity!\r\n")
            return False
        return True

    def _can_tolerate_gravity(self: Character, grav: int) -> bool:
        if self.is_npc():
            return True
        tolerance = max(0, self.sensei.gravity_tolerance())
        if tolerance >= grav:
            return True
        return self.maximum_power_level() >= GRAV_THRESHOLDS.get(grav, 0)

    def knock_out(self: Character) -> None:
        set_flag(self, AffFlag.KNOCKED, True)
        if has_flag(self, AffFlag.FLYING):
            set_flag(self, AffFlag.FLYING, False)
            self.altitude = 0
        self.position = Position.SLEEPING

    def cure_knockout(self: Character, announce: bool) -> None:
        from dbat.commands.movement import carry_drop
        from dbat.net.messages import act, act_target

        if has_flag(self, AffFlag.KNOCKED):
            if announce:
                act(
                    "@W$n@W is no longer senseless, and wakes up.@n",
                    False,
                    self,
                    None,
                    None,
                    act_target(act_to.room),
                )
                self.send("You are no longer knocked out, and wake up!@n\r\n")
            carrier = self.carrier()
            if carrier is not None:
                carry_drop(carrier, 0 if carrier.alignment > 50 else 1)
            set_flag(self, AffFlag.KNOCKED, False)
            self.position = Position.SITTING

    def _cure_burn(self: Character, announce: bool) -> None:
        from dbat.net.messages import act, act_target

        if has_flag(self, AffFlag.BURNED):
            if announce:
                self.send("Your burns are healed now.\r\n")
                act("$n@w's burns are now healed.@n", True, self, None, None, act_target(act_to.room))
            set_flag(self, AffFlag.BURNED, False)

    def _cure_poison(self: Character, announce: bool) -> None:
        """(quirk: said whether or not ch was poisoned)"""
        from dbat.net.messages import act, act_target

        act("@C$n@W suddenly looks a lot better!@b", False, self, None, None, act_target(act_to.notvict))
        self.remove_affects_of(Spell.POISON)

    def restore_status(self: Character, announce: bool) -> None:
        self.cure_knockout(announce)
        self._cure_burn(announce)
        self._cure_poison(announce)


class CombatTemplate:
    __slots__ = ()

    def is_konatsu_or_demon(self: MobTemplate) -> bool:
        return self.race is Race.KONATSU or self.race is Race.DEMON
