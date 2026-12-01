"""Character methods: forms (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: E501 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

from typing import TYPE_CHECKING

lazy from dbat.consts import AffFlag, PlayerFlag, RoomFlag, act_to
lazy from dbat.entities import Character
lazy from dbat.entities.character_utils import MOON_TIMECHECK, room_planet_zenith
lazy from dbat.entities.flags import has_flag
lazy from dbat.entities.room_utils import room_of
lazy from dbat.net.messages import act, act_target
lazy from dbat.races import Race
lazy from dbat.util.rng import rand_number
lazy from dbat.util.stringutils import add_commas

if TYPE_CHECKING:
    pass

__all__ = ["Forms"]


class Forms:
    __slots__ = ()

    def is_transformed(self: Character) -> bool:
        return any(
            has_flag(self, f)
            for f in (
                PlayerFlag.TRANS1,
                PlayerFlag.TRANS2,
                PlayerFlag.TRANS3,
                PlayerFlag.TRANS4,
                PlayerFlag.TRANS5,
                PlayerFlag.TRANS6,
                PlayerFlag.OOZARU,
            )
        )

    def _oozaru_ok(self: Character) -> bool:
        return (
            (self.race is Race.SAIYAN or self.race is Race.HALFBREED)
            and has_flag(self, PlayerFlag.STAIL)
            and not (self.is_transformed())
        )

    def has_moon(self: Character) -> bool:
        g = self.world
        r = self.in_room
        return (
            has_flag(room_of(g, r), RoomFlag.VEGETA)
            or has_flag(room_of(g, r), RoomFlag.EARTH)
            or has_flag(room_of(g, r), RoomFlag.FRIGID)
            or has_flag(room_of(g, r), RoomFlag.AETHER)
        )

    def moon_ok(self: Character) -> bool:
        g = self.world
        return self.has_moon() and MOON_TIMECHECK(g) and self._oozaru_ok()

    def transformation_requirement(self: Character, trans: int) -> int:
        """The base PL ch's race needs for its form of tier trans, by their transformation class (0 for none)."""
        requirement: int = 0
        if self.race is Race.HUMAN:
            _sw1 = trans
            if _sw1 == 1:
                if self.transclass == 1:
                    requirement = 1500000
                elif self.transclass == 2:
                    requirement = 1800000
                elif self.transclass == 3:
                    requirement = 2100000
            elif _sw1 == 2:
                if self.transclass == 1:
                    requirement = 37500000
                elif self.transclass == 2:
                    requirement = 35000000
                elif self.transclass == 3:
                    requirement = 32500000
            elif _sw1 == 3:
                if self.transclass == 1:
                    requirement = 200000000
                elif self.transclass == 2:
                    requirement = 190000000
                elif self.transclass == 3:
                    requirement = 185000000
            elif _sw1 == 4:
                if self.transclass == 1:
                    requirement = 1400000000
                elif self.transclass == 2:
                    requirement = 1200000000
                elif self.transclass == 3:
                    requirement = 1100000000
        if self.race is Race.HALFBREED:
            _sw2 = trans
            if _sw2 == 1:
                if self.transclass == 1:
                    requirement = 1500000
                elif self.transclass == 2:
                    requirement = 1400000
                elif self.transclass == 3:
                    requirement = 1200000
            elif _sw2 == 2:
                if self.transclass == 1:
                    requirement = 60000000
                elif self.transclass == 2:
                    requirement = 55000000
                elif self.transclass == 3:
                    requirement = 50000000
            elif _sw2 == 3:
                if self.transclass == 1:
                    requirement = 1200000000
                elif self.transclass == 2:
                    requirement = 1050000000
                elif self.transclass == 3:
                    requirement = 950000000
        if self.race is Race.SAIYAN:
            if has_flag(self, PlayerFlag.LSSJ):
                _sw3 = trans
                if _sw3 == 1:
                    if self.transclass == 1:
                        requirement = 600000
                    elif self.transclass == 2:
                        requirement = 500000
                    elif self.transclass == 3:
                        requirement = 450000
                elif _sw3 == 2:
                    if self.transclass == 1:
                        requirement = 300000000
                    elif self.transclass == 2:
                        requirement = 250000000
                    elif self.transclass == 3:
                        requirement = 225000000
            else:
                _sw4 = trans
                if _sw4 == 1:
                    if self.transclass == 1:
                        requirement = 1400000
                    elif self.transclass == 2:
                        requirement = 1200000
                    elif self.transclass == 3:
                        requirement = 1100000
                elif _sw4 == 2:
                    if self.transclass == 1:
                        requirement = 60000000
                    elif self.transclass == 2:
                        requirement = 55000000
                    elif self.transclass == 3:
                        requirement = 50000000
                elif _sw4 == 3:
                    if self.transclass == 1:
                        requirement = 160000000
                    elif self.transclass == 2:
                        requirement = 150000000
                    elif self.transclass == 3:
                        requirement = 140000000
                elif _sw4 == 4:
                    if self.transclass == 1:
                        requirement = 1800000000
                    elif self.transclass == 2:
                        requirement = 1625000000
                    elif self.transclass == 3:
                        requirement = 1400000000
        if self.race is Race.NAMEK:
            _sw5 = trans
            if _sw5 == 1:
                if self.transclass == 1:
                    requirement = 400000
                elif self.transclass == 2:
                    requirement = 360000
                elif self.transclass == 3:
                    requirement = 335000
            elif _sw5 == 2:
                if self.transclass == 1:
                    requirement = 10000000
                elif self.transclass == 2:
                    requirement = 9500000
                elif self.transclass == 3:
                    requirement = 8000000
            elif _sw5 == 3:
                if self.transclass == 1:
                    requirement = 240000000
                elif self.transclass == 2:
                    requirement = 220000000
                elif self.transclass == 3:
                    requirement = 200000000
            elif _sw5 == 4:
                if self.transclass == 1:
                    requirement = 950000000
                elif self.transclass == 2:
                    requirement = 900000000
                elif self.transclass == 3:
                    requirement = 875000000
        if self.race is Race.ICER:
            _sw6 = trans
            if _sw6 == 1:
                if self.transclass == 1:
                    requirement = 550000
                elif self.transclass == 2:
                    requirement = 500000
                elif self.transclass == 3:
                    requirement = 450000
            elif _sw6 == 2:
                if self.transclass == 1:
                    requirement = 20000000
                elif self.transclass == 2:
                    requirement = 17500000
                elif self.transclass == 3:
                    requirement = 15000000
            elif _sw6 == 3:
                if self.transclass == 1:
                    requirement = 180000000
                elif self.transclass == 2:
                    requirement = 150000000
                elif self.transclass == 3:
                    requirement = 125000000
            elif _sw6 == 4:
                if self.transclass == 1:
                    requirement = 880000000
                elif self.transclass == 2:
                    requirement = 850000000
                elif self.transclass == 3:
                    requirement = 820000000
        if self.race is Race.MAJIN:
            _sw7 = trans
            if _sw7 == 1:
                if self.transclass == 1:
                    requirement = 2400000
                elif self.transclass == 2:
                    requirement = 2200000
                elif self.transclass == 3:
                    requirement = 2000000
            elif _sw7 == 2:
                if self.transclass == 1:
                    requirement = 50000000
                elif self.transclass == 2:
                    requirement = 45000000
                elif self.transclass == 3:
                    requirement = 40000000
            elif _sw7 == 3:
                if self.transclass == 1:
                    requirement = 1800000000
                elif self.transclass == 2:
                    requirement = 1550000000
                elif self.transclass == 3:
                    requirement = 1300000000
        if self.race is Race.TRUFFLE:
            _sw8 = trans
            if _sw8 == 1:
                if self.transclass == 1:
                    requirement = 3800000
                elif self.transclass == 2:
                    requirement = 3600000
                elif self.transclass == 3:
                    requirement = 3500000
            elif _sw8 == 2:
                if self.transclass == 1:
                    requirement = 400000000
                elif self.transclass == 2:
                    requirement = 300000000
                elif self.transclass == 3:
                    requirement = 200000000
            elif _sw8 == 3:
                if self.transclass == 1:
                    requirement = 1550000000
                elif self.transclass == 2:
                    requirement = 1450000000
                elif self.transclass == 3:
                    requirement = 1250000000
        if self.race is Race.MUTANT:
            _sw9 = trans
            if _sw9 == 1:
                if self.transclass == 1:
                    requirement = 200000
                elif self.transclass == 2:
                    requirement = 180000
                elif self.transclass == 3:
                    requirement = 160000
            elif _sw9 == 2:
                if self.transclass == 1:
                    requirement = 30000000
                elif self.transclass == 2:
                    requirement = 27500000
                elif self.transclass == 3:
                    requirement = 25000000
            elif _sw9 == 3:
                if self.transclass == 1:
                    requirement = 750000000
                elif self.transclass == 2:
                    requirement = 700000000
                elif self.transclass == 3:
                    requirement = 675000000
        if self.race is Race.KAI:
            _sw10 = trans
            if _sw10 == 1:
                if self.transclass == 1:
                    requirement = 3250000
                elif self.transclass == 2:
                    requirement = 3000000
                elif self.transclass == 3:
                    requirement = 2850000
            elif _sw10 == 2:
                if self.transclass == 1:
                    requirement = 700000000
                elif self.transclass == 2:
                    requirement = 650000000
                elif self.transclass == 3:
                    requirement = 625000000
            elif _sw10 == 3:
                if self.transclass == 1:
                    requirement = 1500000000
                elif self.transclass == 2:
                    requirement = 1300000000
                elif self.transclass == 3:
                    requirement = 1250000000
        if self.race is Race.KONATSU:
            _sw11 = trans
            if _sw11 == 1:
                if self.transclass == 1:
                    requirement = 2000000
                elif self.transclass == 2:
                    requirement = 1800000
                elif self.transclass == 3:
                    requirement = 1600000
            elif _sw11 == 2:
                if self.transclass == 1:
                    requirement = 250000000
                elif self.transclass == 2:
                    requirement = 225000000
                elif self.transclass == 3:
                    requirement = 200000000
            elif _sw11 == 3:
                if self.transclass == 1:
                    requirement = 1600000000
                elif self.transclass == 2:
                    requirement = 1400000000
                elif self.transclass == 3:
                    requirement = 1300000000
        if self.race is Race.ANDROID:
            _sw12 = trans
            if _sw12 == 1:
                if self.transclass == 1:
                    requirement = 1200000
                elif self.transclass == 2:
                    requirement = 1000000
                elif self.transclass == 3:
                    requirement = 850000
            elif _sw12 == 2:
                if self.transclass == 1:
                    requirement = 8500000
                elif self.transclass == 2:
                    requirement = 8000000
                elif self.transclass == 3:
                    requirement = 7750000
            elif _sw12 == 3:
                if self.transclass == 1:
                    requirement = 55000000
                elif self.transclass == 2:
                    requirement = 50000000
                elif self.transclass == 3:
                    requirement = 40000000
            elif _sw12 == 4:
                if self.transclass == 1:
                    requirement = 325000000
                elif self.transclass == 2:
                    requirement = 300000000
                elif self.transclass == 3:
                    requirement = 275000000
            elif _sw12 == 5:
                if self.transclass == 1:
                    requirement = 900000000
                elif self.transclass == 2:
                    requirement = 800000000
                elif self.transclass == 3:
                    requirement = 750000000
            elif _sw12 == 6:
                if self.transclass == 1:
                    requirement = 1300000000
                elif self.transclass == 2:
                    requirement = 1200000000
                elif self.transclass == 3:
                    requirement = 1100000000
        if self.race is Race.BIO:
            _sw13 = trans
            if _sw13 == 1:
                if self.transclass == 1:
                    requirement = 2000000
                elif self.transclass == 2:
                    requirement = 1800000
                elif self.transclass == 3:
                    requirement = 1700000
            elif _sw13 == 2:
                if self.transclass == 1:
                    requirement = 30000000
                elif self.transclass == 2:
                    requirement = 25000000
                elif self.transclass == 3:
                    requirement = 20000000
            elif _sw13 == 3:
                if self.transclass == 1:
                    requirement = 235000000
                elif self.transclass == 2:
                    requirement = 220000000
                elif self.transclass == 3:
                    requirement = 210000000
            elif _sw13 == 4:
                if self.transclass == 1:
                    requirement = 1500000000
                elif self.transclass == 2:
                    requirement = 1300000000
                elif self.transclass == 3:
                    requirement = 1150000000
        return requirement

    def _is_full_power_super_saiyan(self: Character) -> bool:
        return (
            (self.race is Race.SAIYAN or self.race is Race.HALFBREED)
            and has_flag(self, PlayerFlag.FPSSJ)
            and has_flag(self, PlayerFlag.TRANS1)
        )

    def is_non_powerup_race(self: Character) -> bool:
        return (
            self.race is Race.HUMAN
            or ((self.race is Race.SAIYAN or self.race is Race.HALFBREED) and not self._is_full_power_super_saiyan() and not has_flag(self, PlayerFlag.LSSJ) and not has_flag(self, PlayerFlag.OOZARU))
            or self.race is Race.NAMEK or self.race is Race.MUTANT or self.race is Race.ICER or self.race is Race.KAI or self.race is Race.KONATSU
            or self.race is Race.DEMON or self.race is Race.KANASSAN
        )  # fmt: skip

    def molt_threshold(self: Character) -> int:
        """How many evolution points an arlian's next molt takes."""
        max_ = 2000000000 * 250
        if self.race is not Race.ARLIAN:
            return 0
        molt = self.moltlevel
        base = ((molt + 1) * (self.basepl * 0.02)) * self.aff_abils.con
        if molt < 100:
            threshold = int(int(base / 4) * 0.25)
        elif molt < 200:
            threshold = int(int(base / 2) * 0.20)
        elif molt < 400:
            threshold = int(int(base) * 0.17)
        elif molt < 800:
            threshold = int(int(base * 2) * 0.15)
        else:
            threshold = int(int(base * 4) * 0.12)
        return min(threshold, max_)

    def _armor_evolve(self: Character) -> int:
        molt = self.moltlevel
        for most, value in (
            (5, 8),
            (10, 12),
            (20, 15),
            (30, 20),
            (40, 30),
            (50, 50),
            (75, 100),
            (100, 150),
            (500, 200),
        ):
            if molt <= most:
                return value
        return 220

    def evolve(self: Character, dmg: int) -> None:
        g = self.world
        if self.is_npc() or self.race is not Race.ARLIAN:
            return

        moltgain = int(dmg * 0.5)
        level = self.total_level()
        if level == 100:
            moltgain += 100000
        elif level >= 90:
            moltgain += level * 1000
        elif level >= 75:
            moltgain += level * 500
        elif level >= 50:
            moltgain += level * 250
        elif level >= 10:
            moltgain += level * 50

        self.moltexp += moltgain

        if has_flag(self, AffFlag.SPIRIT):
            self.send(
                "You are dead and all evolution experience is reduced. Gains are divided by 100 or reduced to a minimum of 1.\r\n"
            )
            moltgain = moltgain // 100  # (after it was added: quirk)

        if self.moltexp > self.molt_threshold():
            if self.moltlevel <= level * 2 or level >= 100:
                self.moltexp = 0
                self.moltlevel += 1
                rand1 = 0.02
                rand2 = 0.03
                if rand_number(g, 1, 4) == 3:
                    rand1 += 0.02
                    rand2 += 0.02
                elif rand_number(g, 1, 4) >= 3:
                    rand1 += 0.01
                    rand2 += 0.01
                plgain = int(self.basepl * rand1)
                stamgain = int(self.basest * rand2)
                armorgain = self._armor_evolve()
                self.gain_base_power_level(plgain, False)
                self.gain_base_stamina(stamgain, False)
                self.armor += armorgain
                if self.armor > 50000:
                    self.armor = 50000
                act(
                    g,
                    "@gYour @De@Wx@wo@Ds@Wk@we@Dl@We@wt@Do@Wn@g begins to crack. You quickly shed it and reveal a stronger version that was growing beneath it! At the same time you feel your adrenal sacs to be more efficient@n",
                    True,
                    self,
                    None,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@G$n's@g @De@Wx@wo@Ds@Wk@we@Dl@We@wt@Do@Wn@g begins to crack. Suddenly $e sheds the damaged @De@Wx@wo@Ds@Wk@we@Dl@We@wt@Do@Wn and reveals a stronger version that had been growing underneath!@n",
                    True,
                    self,
                    None,
                    None,
                    act_target(act_to.room),
                )
                self.send("@D[@RPL@W: @G+{}@D] [@gStamina@W: @G+{}@D] [@wArmor Index@W: @G+{}@D]@n\r\n", add_commas(plgain), add_commas(stamgain), "50k CAP" if self.armor >= 50000 else add_commas(armorgain))  # fmt: skip
            else:
                self.send(
                    "@gYou are unable to evolve while your evolution level is higher than twice your character level.@n\r\n"
                )

    def in_ether_stream(self: Character) -> bool:
        """Whether ch is where the ether stream flows (Earth, Aether, Namek or Zenith)."""
        g = self.world
        # race_current_form() gets here for characters not in a room, such as saving during logout
        if self.in_room is None:
            return False
        r = self.in_room
        return (
            has_flag(room_of(g, r), RoomFlag.EARTH)
            or has_flag(room_of(g, r), RoomFlag.AETHER)
            or has_flag(room_of(g, r), RoomFlag.NAMEK)
            or room_planet_zenith(g, r)
        )
