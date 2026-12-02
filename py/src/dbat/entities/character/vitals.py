"""Character methods: vitals (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: E501 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

lazy import copy

from dbat.consts import BonusTrait, FightPreference
lazy from dbat.consts import AffFlag, PlayerFlag, act_to
lazy from dbat.entities import Character, MobTemplate
lazy from dbat.entities.character_utils import (
    CHARGE_NEEDED,
    PHYSICAL_COSTS,
    c_ratio,
    clampHealth,
    dec_share,
    inc_share,
    min1,
)
lazy from dbat.entities.flags import has_flag, set_flag
lazy from dbat.entities.iterate import room_people
lazy from dbat.races import Race
lazy from dbat.senseis import Sensei
lazy from dbat.skills import Skill
lazy from dbat.systems.races import race_current_form
lazy from dbat.util.formatting import str_format
lazy from dbat.util.rng import rand_number
lazy from dbat.util.stringutils import add_commas, str_eq_nocase, until_nul

__all__ = ["Vitals", "VitalsTemplate"]


class Vitals:
    __slots__ = ()

    def effective_base_power_level(self: Character) -> int:
        original = self.original
        if original is not None:
            return original.effective_base_power_level()
        if self.clones:
            return self.basepl // (self.clones + 1)
        return self.basepl

    def maximum_power_level_in_form(self: Character) -> int:
        g = self.world
        form = race_current_form(g, self)
        if form.flag is not None:
            total = int((form.bonus + self.effective_base_power_level()) * form.mult)
        else:
            total = int(self.effective_base_power_level() * form.mult)
        return total + self.max_hit

    def maximum_power_level(self: Character) -> int:
        total = self.maximum_power_level_in_form()
        if self.kaioken > 0:
            total += total // 10 * self.kaioken
        if AffFlag.METAMORPH in self.affected_by:
            total = int(total + total * 0.6)
        return total

    def effective_maximum_power_level(self: Character) -> int:
        maxpl = self.maximum_power_level()
        if self.is_npc():
            return maxpl
        snar = self.encumbrance()
        return int(maxpl * (1.0 - snar))

    def current_power_level(self: Character) -> int:
        health = clampHealth(self.health)
        if self.suppression > 0:
            return int(self.effective_maximum_power_level() * min(health, self.suppression / 100))
        return int(self.effective_maximum_power_level() * health)

    def _current_power_level_percent(self: Character) -> float:
        return float(self.current_power_level()) / float(self.maximum_power_level())

    def effective_base_ki(self: Character) -> int:
        original = self.original
        if original is not None:
            return original.effective_base_ki()
        if self.clones:
            return self.baseki // (self.clones + 1)
        return self.baseki

    def maximum_ki(self: Character) -> int:
        g = self.world
        form = race_current_form(g, self)
        if form.flag is not None:
            total = int((form.bonus + self.effective_base_ki()) * form.mult)
        else:
            total = self.effective_base_ki()
        return total + self.max_ki

    def current_ki(self: Character) -> int:
        return int(self.maximum_ki() * clampHealth(self.energy))

    def current_ki_percent(self: Character) -> float:
        return c_ratio(self.current_ki(), self.maximum_ki())

    def set_current_ki_percent(self: Character, amt: float) -> int:
        self.energy = clampHealth(amt)
        return self.current_ki()

    def percent_of_maximum_ki(self: Character, amt: float) -> int:
        return int(self.maximum_ki() * abs(amt))

    def effective_base_stamina(self: Character) -> int:
        original = self.original
        if original is not None:
            return original.effective_base_stamina()
        if self.clones:
            return self.basest // (self.clones + 1)
        return self.basest

    def maximum_stamina(self: Character) -> int:
        g = self.world
        form = race_current_form(g, self)
        if form.flag is not None:
            total = int((form.bonus + self.effective_base_stamina()) * form.mult)
        else:
            total = self.effective_base_stamina()
        return total + self.max_move

    def current_stamina(self: Character) -> int:
        return int(self.maximum_stamina() * clampHealth(self.stamina))

    def current_stamina_percent(self: Character) -> float:
        return c_ratio(self.current_stamina(), self.maximum_stamina())

    def set_current_stamina_percent(self: Character, amt: float) -> int:
        """the legacy move field this stored into no longer exists (quirk: it sets nothing)"""
        return max(0, int(self.maximum_stamina() * abs(amt)))

    def maximum_health(self: Character) -> int:
        return self.maximum_power_level()

    def current_health(self: Character) -> int:
        return self.current_power_level()

    def current_health_percent(self: Character) -> float:
        return self._current_power_level_percent()

    def set_current_health_percent(self: Character, amt: float) -> int:
        self.health = clampHealth(amt)
        return self.current_health()

    def set_current_health(self: Character, amt: int) -> int:
        """Changes nothing: the legacy hit field this stored into no longer exists."""
        return max(0, abs(amt))

    def percent_of_maximum_health(self: Character, amt: float) -> int:
        return int(self.maximum_power_level() * abs(amt))

    def maximum_life_force(self: Character) -> int:
        if self.race is Race.DEMON:
            return int((self._half_ki_and_stamina() * 0.75) + self.life_bonuses())
        if self.race is Race.KONATSU:
            return int((self._half_ki_and_stamina() * 0.85) + self.life_bonuses())
        return int(self._half_ki_and_stamina() + self.life_bonuses())

    def current_life_force(self: Character) -> int:
        return int(self.maximum_life_force() * clampHealth(self.life))

    def ki(self: Character) -> int:
        """Always 0: the C++'s returns that."""
        return 0

    def set_ki(self: Character, v: int) -> None:
        """Does nothing: the C++'s is empty."""

    def suppressed(self: Character) -> int:
        return 0

    def set_suppressed(self: Character, v: int) -> None:
        """Does nothing: the C++'s is empty."""

    def gain_base_power_level_percent(self: Character, amt: float, trans_mult: bool) -> int:
        return self.gain_base_power_level(int(self.basepl * amt), trans_mult)

    def lose_base_power_level_percent(self: Character, amt: float, trans_mult: bool) -> int:
        return self.lose_base_power_level(int(self.basepl * amt), trans_mult)

    def gain_base_all_percent(self: Character, amt: float, trans_mult: bool) -> None:
        """ch's base PL, ki and stamina each up by a share of itself."""
        self.gain_base_power_level(int(self.basepl * amt), trans_mult)
        self.gain_base_ki(int(self.baseki * amt), trans_mult)
        self.gain_base_stamina(int(self.basest * amt), trans_mult)

    def is_full_life_force(self: Character) -> bool:
        return self.life >= 1.0

    def is_full_vitals(self: Character) -> bool:
        return self.is_full_health() and self.is_full_ki() and self.is_full_stamina()

    def restore_health(self: Character, announce: bool) -> None:
        if not self.is_full_health():
            self.health = 1

    def restore_ki(self: Character, announce: bool) -> None:
        if not self.is_full_ki():
            self.energy = 1

    def restore_stamina(self: Character, announce: bool) -> None:
        if not self.is_full_stamina():
            self.stamina = 1

    def restore_life_force(self: Character, announce: bool) -> None:
        if not self.life >= 1.0:
            self.life = 1

    def restore_vitals(self: Character, announce: bool) -> None:
        self.restore_health(announce)
        self.restore_ki(announce)
        self.restore_stamina(announce)

    def lose_health(self: Character, amt: int, floor: int) -> int:
        """ch's health down by amt (as a part of their effective max PL), not below floor; their PL after."""
        fl = 0.0
        eff = float(self.effective_maximum_power_level())
        if floor > 0:
            fl = 0.0 if eff == 0.0 else float(floor) / eff
        loss = 0.0 if eff == 0.0 else float(abs(amt)) / eff
        newhealth = self.health - loss
        if newhealth != newhealth:
            newhealth = 0.0
        self.health = fl if fl > newhealth else newhealth  # MAX(): the second when they're equal
        self.health = clampHealth(self.health)
        return self.current_power_level()

    def lose_health_percent(self: Character, amt: float, floor: int) -> int:
        """ch's health down by amt (a share of the whole), not below floor; their health after."""
        fl = 0.0
        if floor > 0:
            eff = float(self.effective_maximum_power_level())
            fl = 0.0 if eff == 0.0 else float(floor) / eff
        newhealth = self.health - abs(amt)
        if newhealth != newhealth:  # fixnan()
            newhealth = 0.0
        self.health = clampHealth(fl if fl > newhealth else newhealth)  # MAX(): the second when they're equal
        return self.current_health()

    def lose_ki(self: Character, amt: int, floor: int) -> int:
        self.energy = dec_share(self.energy, amt, floor, self.maximum_ki())
        return self.current_ki()

    def lose_ki_percent(self: Character, amt: float, floor: int) -> int:
        """ch's ki down by a share (not held to 0 to 1, unlike decCurKI()); a debugging line for one player kept."""
        if str_eq_nocase(until_nul(self.name), "Wayland"):
            self.send("decCurKIPercent called with: {:f}\r\n", amt)
        fl = 0.0
        if floor > 0:
            fl = float(floor) / float(self.maximum_ki())
        new = self.energy - abs(amt)
        self.energy = fl if fl > new else new
        return self.current_ki()

    def lose_stamina(self: Character, amt: int, floor: int) -> int:
        self.stamina = dec_share(self.stamina, amt, floor, self.maximum_stamina())
        return self.current_stamina()

    def lose_stamina_percent(self: Character, amt: float, floor: int) -> int:
        """ch's stamina down by a share (not held to 0 to 1, unlike decCurST())."""
        fl = 0.0
        if floor > 0:
            fl = float(floor) / float(self.maximum_stamina())
        new = self.stamina - abs(amt)
        self.stamina = fl if fl > new else new
        return self.current_stamina()

    def lose_life_force(self: Character, amt: int, floor: int) -> int:
        self.life = dec_share(self.life, amt, floor, self.maximum_life_force())
        return self.current_life_force()

    def lose_life_force_percent(self: Character, amt: float, floor: int) -> int:
        """ch's life force down by a share (not held to 0 to 1)."""
        fl = 0.0
        if floor > 0:
            fl = float(floor) / float(self.maximum_life_force())
        new = self.life - abs(amt)
        self.life = fl if fl > new else new
        return self.current_life_force()

    def gain_health(self: Character, amt: int, limit_max: bool) -> int:
        """ch's health up by amt (as a part of their effective max PL); their PL after."""
        self.health = inc_share(self.health, amt, limit_max, self.effective_maximum_power_level())
        return self.current_power_level()

    def gain_health_percent(self: Character, amt: float, limit_max: bool) -> int:
        self.health += abs(amt)
        if limit_max:
            self.health = min1(self.health)
        if self.health != self.health:
            self.health = 0.0
        return self.current_power_level()

    def gain_ki(self: Character, amt: int, limit_max: bool) -> int:
        self.energy = inc_share(self.energy, amt, limit_max, self.maximum_ki())
        return self.current_ki()

    def gain_ki_percent(self: Character, amt: float, limit_max: bool) -> int:
        if limit_max:
            self.energy = min1(self.energy + abs(amt))
        else:
            self.energy += abs(amt)
        return self.current_ki()

    def gain_stamina(self: Character, amt: int, limit_max: bool) -> int:
        self.stamina = inc_share(self.stamina, amt, limit_max, self.maximum_stamina())
        return self.current_stamina()

    def gain_stamina_percent(self: Character, amt: float, limit_max: bool) -> int:
        if limit_max:
            self.stamina = min1(self.stamina + abs(amt))
        else:
            self.stamina += abs(amt)
        return self.maximum_stamina()

    def gain_life_force(self: Character, amt: int, limit_max: bool) -> int:
        self.life = inc_share(self.life, amt, limit_max, self.maximum_life_force())
        return self.current_life_force()

    def gain_life_force_percent(self: Character, amt: float, limit_max: bool) -> int:
        if limit_max:
            self.life = min(1.0, self.life + abs(amt))
        else:
            self.life += abs(amt)
        return self.current_life_force()

    def at_soft_cap(self: Character, type_: int, mult: float) -> bool:
        """Whether ch has reached the soft cap of their level for a power (type 0 PL, 1 ki, 2 stamina), or for all of
        them together, as their race caps; always for an NPC, never at level 100."""
        from dbat.races import SOFTCAP_FIXED, SOFTCAP_VARIABLE
        from dbat.systems.races import calc_soft_cap

        if self.is_npc():
            return True
        if self.level >= 100:
            return False
        cur_cap = calc_soft_cap(self) * mult
        against = 0
        kind = self.race.soft_cap_type(self)
        if kind == SOFTCAP_FIXED:
            against = (self.basepl, self.baseki, self.basest)[type_] if 0 <= type_ <= 2 else 0
        elif kind == SOFTCAP_VARIABLE:
            against = self.basepl + self.baseki + self.basest
            if self.race is Race.ANDROID and type_ > 0:
                cur_cap += type_
        return against >= cur_cap

    def roll_stats(self: Character, type_: int, bonus: int) -> int:
        """Used to roll starting PL/KI/ST in character creation: type 0 is PL (by strength), 1 ki (by intelligence), 2
        stamina (by constitution); any other type rolls bonus to bonus."""
        g = self.world
        base_num = max_num = bonus
        if type_ == 0:
            base_num, max_num = self.real_abils.str * 3, self.real_abils.str * 5
        elif type_ == 1:
            base_num, max_num = self.real_abils.intel * 3, self.real_abils.intel * 5
        elif type_ == 2:
            base_num, max_num = self.real_abils.con * 3, self.real_abils.con * 5
        return rand_number(g, base_num, max_num) + bonus

    def apply_kaioken(self: Character, times: int, announce: bool) -> None:
        g = self.world
        from dbat.net.messages import act, act_target

        self.kaioken = times
        set_flag(self, PlayerFlag.POWERUP, False)
        if announce:
            self.send("@rA dark red aura bursts up around your body as you achieve Kaioken x {:d}!@n\r\n", times)
            act(g, "@rA dark red aura bursts up around @R$n@r as they achieve a level of Kaioken!@n", True, self, None, None,
                act_target(act_to.room))  # fmt: skip

    def remove_kaioken(self: Character, announce: int) -> None:
        """ch out of kaioken, if in it: announce 1 dropping out, 2 losing focus, else nothing said."""
        g = self.world
        from dbat.net.messages import act, act_target

        if not self.kaioken:
            return
        self.kaioken = 0
        if announce == 1:
            self.send("You drop out of kaioken.\r\n")
            act(g, "$n@w drops out of kaioken.@n", True, self, None, None, act_target(act_to.room))
        elif announce == 2:
            self.send("You lose focus and your kaioken disappears.\r\n")
            act(g, "$n loses focus and $s kaioken aura disappears.", True, self, None, None, act_target(act_to.room))

    def demon_refill_life_force(self: Character, num: int) -> None:
        """Each demon in ch's room short of life force feeds ch some (quirk: ch is refilled, the demon told it drew)."""
        g = self.world
        from dbat.net.messages import act, act_target

        for tch in room_people(g, self.in_room):
            if tch.race is not Race.DEMON:
                continue
            if tch.current_life_force() >= tch.maximum_life_force():
                continue
            self.gain_life_force(num, True)
            act(g, "@CYou feel the life energy from @c$N@C's cursed body flow out and you draw it into yourself!@n", True,
                tch, None, self, act_target(act_to.actor))  # fmt: skip

    def has_points_for(self: Character, ki: int, st: int) -> bool:
        """Whether they have enough stamina or charged ki to preform the skill"""
        if self.preference == FightPreference.HAND_TO_HAND and self.charge >= self.maximum_ki() * 0.1:
            st = int(st - st * 0.5)

        fail = False
        if self.is_npc():
            if self.current_ki() < ki:
                self.send("You do not have enough ki!\r\n")
                fail = True
            if self.current_stamina() < st:
                self.send("You do not have enough stamina!\r\n")
                fail = True
        else:
            if not self.gravity_cost(st) and ki <= 0:
                self.send("You do not have enough stamina to perform it in this gravity!\r\n")
                return False
            if self.charge < ki:
                self.send("You do not have enough ki charged.\r\n")
                perc = int(self.maximum_ki() * 0.01)
                for times in CHARGE_NEEDED:
                    if ki >= perc * times:
                        self.send(str_format("You need at least {:d} percent charged.\r\n", times + 1))
                        break
                else:
                    if ki >= 1:
                        self.send("You need at least 1 percent charged.\r\n")
                fail = True
            if self.is_non_powerup_race():
                if has_flag(self, PlayerFlag.TRANS1):
                    st = int(st - st * 0.2)
                elif has_flag(self, PlayerFlag.TRANS2):
                    st = int(st - st * 0.4)
                elif has_flag(self, PlayerFlag.TRANS3):
                    st = int(st - st * 0.6)
                elif has_flag(self, PlayerFlag.TRANS4):
                    st = int(st - st * 0.8)
            if self.current_stamina() < st:
                self.send("You do not have enough stamina.\r\n@C{}@n needed.\r\n", add_commas(st))
                fail = True
        return not fail

    def pay_points(self: Character, ki: float, st: int) -> None:
        """Subtract the stamina or ki required"""
        if self.total_level() > 1 and not self.is_npc():
            if ki == 0:
                before = self.current_stamina()  # (an int in the C++: the stamina is cut to 32 bits)
                if self.gravity_cost(0) and before > self.current_stamina():
                    self.send("You exert more stamina in this gravity.\r\n")
            if self.charge <= self.maximum_ki() * ki:
                self.charge = 0
            if self.charge > self.maximum_ki() * ki:
                self.charge = int(self.charge - self.maximum_ki() * ki)
            if self.charge < 0:
                self.charge = 0
            if self.kaioken > 0:
                st += st // 20 * self.kaioken
            if has_flag(self, AffFlag.HASS):
                st = int(st + st * 0.3)
            if not self.is_npc() and self.has_bonus(BonusTrait.HARD_WORKER):
                st = int(st - st * 0.25)
            elif not self.is_npc() and self.has_bonus(BonusTrait.SLACKER):
                st = int(st + st * 0.25)
            if self.race is Race.ICER:
                for flag, mult in (
                    (PlayerFlag.TRANS1, 1.05),
                    (PlayerFlag.TRANS2, 1.1),
                    (PlayerFlag.TRANS3, 1.15),
                    (PlayerFlag.TRANS4, 1.20),
                ):
                    if has_flag(self, flag):
                        st = int(st * mult)
                        break
            if self.preference == FightPreference.HAND_TO_HAND and self.charge >= self.maximum_ki() * 0.1:
                st = int(st - st * 0.5)
                self.charge -= st
                if self.charge < 0:
                    self.charge = 0
            if self.is_non_powerup_race():
                for flag, cut in (
                    (PlayerFlag.TRANS1, 0.2),
                    (PlayerFlag.TRANS2, 0.4),
                    (PlayerFlag.TRANS3, 0.6),
                    (PlayerFlag.TRANS4, 0.8),
                ):
                    if has_flag(self, flag):
                        st = int(st - st * cut)
                        break
            self.lose_stamina(st, 0)
        if self.is_npc():
            self.lose_ki(int(ki), 0)
            self.lose_stamina(st, 0)

    def physical_cost(self: Character, skill: Skill) -> int:
        g = self.world
        share = PHYSICAL_COSTS.get(skill)
        result = self.effective_maximum_power_level() // share if share is not None else 0

        cou1 = 1 + rand_number(g, 1, 20)
        cou2 = cou1 + rand_number(g, 1, 6)

        result += rand_number(g, cou1, cou2)

        style = self.skill_base(Skill.FIGHTING_ARTS)
        if style >= 100:
            result = int(result - result * 0.4)
        elif style >= 75:
            if self.sensei is Sensei.TSUNA:
                result = int(result - result * 0.40)
            elif self.sensei is Sensei.TAPION and skill in (Skill.PUNCH, Skill.KICK):
                result = int(result - result * 0.35)
            elif self.sensei is Sensei.JINTO:
                result = int(result - result * (0.45 if self.skill_base(skill) >= 100 else 0.25))
            else:
                result = int(result - result * 0.25)
        elif style >= 50:
            result = int(result - result * 0.25)

        if self.race is Race.ANDROID:
            result = int(result * 0.25)

        return result

    def life_bonus(self: Character) -> float:
        if self.race is not Race.ARLIAN:
            return 0
        molt = self.moltlevel // 100  # int division, as the C++
        return ((self.maximum_ki() * 0.01) * molt) + ((self.maximum_stamina() * 0.01) * molt)

    def life_bonuses(self: Character) -> float:
        total = self.life_bonus() + self.bless_bonus() + self.pose_bonus()
        return total * ((self.lifebonus + 100) * 0.01) if self.lifebonus > 0 else total

    def bless_bonus(self: Character) -> float:
        if not has_flag(self, AffFlag.BLESS):
            return 0
        lvl = self.blesslvl
        if lvl >= 100:
            return self._half_ki_and_stamina() * 0.1
        if lvl >= 60:
            return self._half_ki_and_stamina() * 0.05
        return self._half_ki_and_stamina() * 0.02 if lvl >= 40 else 0

    def pose_share(self: Character) -> float:
        if self.is_npc() or not self.has_affect_setting(AffFlag.SPECIAL_POSE):
            return 0
        skill = self.skill(Skill.SPECIAL_POSE)
        return 0.15 if skill >= 100 else 0.1 if skill >= 60 else 0.05 if skill >= 40 else 0

    def pose_bonus(self: Character) -> float:
        return self._half_ki_and_stamina() * self.pose_share()

    def _half_ki_and_stamina(self: Character) -> float:
        return (self.maximum_ki() * 0.5) + (self.maximum_stamina() * 0.5)


class VitalsTemplate:
    __slots__ = ()

    def base_power_level(self: MobTemplate) -> int:
        return self.basepl

    def base_ki(self: MobTemplate) -> int:
        return self.baseki

    def base_stamina(self: MobTemplate) -> int:
        return self.basest

    def gain_base_power_level(self: MobTemplate, amt: int, trans_mult: bool) -> int:
        self.basepl = self.basepl + amt
        return self.basepl

    def gain_base_ki(self: MobTemplate, amt: int, trans_mult: bool) -> int:
        self.baseki = self.baseki + amt
        return self.baseki

    def gain_base_stamina(self: MobTemplate, amt: int, trans_mult: bool) -> int:
        self.basest = self.basest + amt
        return self.basest

    def lose_base_power_level(self: MobTemplate, amt: int, trans_mult: bool) -> int:
        self.basepl = max(1, self.basepl - amt)
        return self.basepl

    def is_full_health(self: MobTemplate) -> bool:
        return self.health >= 1.0

    def is_full_ki(self: MobTemplate) -> bool:
        return self.energy >= 1.0

    def is_full_stamina(self: MobTemplate) -> bool:
        return self.stamina >= 1

    def reset_affected_abilities(self: MobTemplate) -> None:
        """The affected abilities made a copy of the real ones."""
        self.aff_abils = copy.copy(self.real_abils)
