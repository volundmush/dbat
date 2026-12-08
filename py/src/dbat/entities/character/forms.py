"""Character methods: forms (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: E501 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

import functools
from typing import TYPE_CHECKING

lazy from dbat.consts import AffFlag, PlayerFlag, RoomFlag, act_to
lazy from dbat.entities import Character
lazy from dbat.entities.character_utils import MOON_TIMECHECK, room_planet_zenith
lazy from dbat.entities.flags import has_flag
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
            has_flag(g.room(r), RoomFlag.VEGETA)
            or has_flag(g.room(r), RoomFlag.EARTH)
            or has_flag(g.room(r), RoomFlag.FRIGID)
            or has_flag(g.room(r), RoomFlag.AETHER)
        )

    def moon_ok(self: Character) -> bool:
        g = self.world
        return self.has_moon() and MOON_TIMECHECK(g) and self._oozaru_ok()

    def transformation_requirement(self: Character, trans: int) -> int:
        """The base PL ch's race needs for its form of tier trans, by their transformation class (0 for none)."""
        if self.race is Race.SAIYAN and has_flag(self, PlayerFlag.LSSJ):
            tiers = _LSSJ_REQUIREMENTS
        else:
            tiers = _form_requirements().get(self.race, ())
        if not 1 <= trans <= len(tiers) or not 1 <= self.transclass <= 3:
            return 0
        return tiers[trans - 1][self.transclass - 1]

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
                    "@gYour @De@Wx@wo@Ds@Wk@we@Dl@We@wt@Do@Wn@g begins to crack. You quickly shed it and reveal a stronger version that was growing beneath it! At the same time you feel your adrenal sacs to be more efficient@n",
                    True,
                    self,
                    None,
                    None,
                    act_target(act_to.actor),
                )
                act(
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
            has_flag(g.room(r), RoomFlag.EARTH)
            or has_flag(g.room(r), RoomFlag.AETHER)
            or has_flag(g.room(r), RoomFlag.NAMEK)
            or room_planet_zenith(g, r)
        )


# The base PL a race needs for each of its forms, tier 1 on, by transformation class (1, 2, 3)
type _Tiers = tuple[tuple[int, int, int], ...]


@functools.cache
def _form_requirements() -> dict[Race, _Tiers]:
    return {
        Race.HUMAN: (
            (1_500_000, 1_800_000, 2_100_000),
            (37_500_000, 35_000_000, 32_500_000),
            (200_000_000, 190_000_000, 185_000_000),
            (1_400_000_000, 1_200_000_000, 1_100_000_000),
        ),
        Race.HALFBREED: (
            (1_500_000, 1_400_000, 1_200_000),
            (60_000_000, 55_000_000, 50_000_000),
            (1_200_000_000, 1_050_000_000, 950_000_000),
        ),
        Race.SAIYAN: (
            (1_400_000, 1_200_000, 1_100_000),
            (60_000_000, 55_000_000, 50_000_000),
            (160_000_000, 150_000_000, 140_000_000),
            (1_800_000_000, 1_625_000_000, 1_400_000_000),
        ),
        Race.NAMEK: (
            (400_000, 360_000, 335_000),
            (10_000_000, 9_500_000, 8_000_000),
            (240_000_000, 220_000_000, 200_000_000),
            (950_000_000, 900_000_000, 875_000_000),
        ),
        Race.ICER: (
            (550_000, 500_000, 450_000),
            (20_000_000, 17_500_000, 15_000_000),
            (180_000_000, 150_000_000, 125_000_000),
            (880_000_000, 850_000_000, 820_000_000),
        ),
        Race.MAJIN: (
            (2_400_000, 2_200_000, 2_000_000),
            (50_000_000, 45_000_000, 40_000_000),
            (1_800_000_000, 1_550_000_000, 1_300_000_000),
        ),
        Race.TRUFFLE: (
            (3_800_000, 3_600_000, 3_500_000),
            (400_000_000, 300_000_000, 200_000_000),
            (1_550_000_000, 1_450_000_000, 1_250_000_000),
        ),
        Race.MUTANT: (
            (200_000, 180_000, 160_000),
            (30_000_000, 27_500_000, 25_000_000),
            (750_000_000, 700_000_000, 675_000_000),
        ),
        Race.KAI: (
            (3_250_000, 3_000_000, 2_850_000),
            (700_000_000, 650_000_000, 625_000_000),
            (1_500_000_000, 1_300_000_000, 1_250_000_000),
        ),
        Race.KONATSU: (
            (2_000_000, 1_800_000, 1_600_000),
            (250_000_000, 225_000_000, 200_000_000),
            (1_600_000_000, 1_400_000_000, 1_300_000_000),
        ),
        Race.ANDROID: (
            (1_200_000, 1_000_000, 850_000),
            (8_500_000, 8_000_000, 7_750_000),
            (55_000_000, 50_000_000, 40_000_000),
            (325_000_000, 300_000_000, 275_000_000),
            (900_000_000, 800_000_000, 750_000_000),
            (1_300_000_000, 1_200_000_000, 1_100_000_000),
        ),
        Race.BIO: (
            (2_000_000, 1_800_000, 1_700_000),
            (30_000_000, 25_000_000, 20_000_000),
            (235_000_000, 220_000_000, 210_000_000),
            (1_500_000_000, 1_300_000_000, 1_150_000_000),
        ),
    }


# a legendary super saiyan's, in place of a saiyan's
_LSSJ_REQUIREMENTS: _Tiers = (
    (600_000, 500_000, 450_000),
    (300_000_000, 250_000_000, 225_000_000),
)
