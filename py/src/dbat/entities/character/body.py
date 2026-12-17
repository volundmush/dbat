"""Character methods: body (PORT_HISTORY.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.combat.kinds import Hold
from dbat.consts import Limb, Mutation, WearSlot
from dbat.races import GENOMES
from dbat.sparse import set_or_drop
lazy from dbat.consts import PULSE_1SEC, AffFlag, MobFlag, PlayerFlag
lazy from dbat.entities import Character
lazy from dbat.entities.flags import has_flag, set_flag
lazy from dbat.races import Race
lazy from dbat.util.rng import rand_number

if TYPE_CHECKING:
    pass

__all__ = ["Body"]


class Body:
    __slots__ = ()

    def set_body_part(self: Character, where: WearSlot, on: bool) -> None:
        self.bodyparts = self.bodyparts.with_bit(where.id, on)

    def has_body_part(self: Character, where: WearSlot) -> bool:
        return self.bodyparts.has_bit(where.id)

    def limb(self: Character, limb: Limb) -> int:
        """A limb's condition, out of 100: broken below 50, gone at 0 or less."""
        return self.limbs.get(limb, 0)

    def set_limb(self: Character, limb: Limb, condition: int) -> None:
        set_or_drop(self.limbs, limb, condition, 0)

    def limb_is_cybernetic(self: Character, limb: Limb) -> bool:
        """Whether the limb is a cybernetic one, which nothing mends or regrows."""
        flag = {Limb.RIGHT_ARM: PlayerFlag.CRARM, Limb.LEFT_ARM: PlayerFlag.CLARM, Limb.RIGHT_LEG: PlayerFlag.CRLEG,
                Limb.LEFT_LEG: PlayerFlag.CLLEG}[limb]  # fmt: skip
        return has_flag(self, flag)

    def has_genome(self: Character, race: Race) -> bool:
        """Whether it's a bio-android with this race's genome."""
        return self.race is Race.BIO and race in self.genomes

    def add_genome(self: Character, race: Race) -> bool:
        """A bio-android's genome, if it's one there is, it hasn't it yet, and it has room; False if not."""
        if race not in GENOMES or race in self.genomes or len(self.genomes) >= 2:
            return False
        self.genomes.append(race)
        return True

    def has_mutation(self: Character, mutation: Mutation) -> bool:
        """Whether it's a mutant with this mutation."""
        return self.race is Race.MUTANT and mutation in self.mutations

    def add_mutation(self: Character, mutation: Mutation) -> bool:
        """A mutant's mutation, if it hasn't it yet and has room; False if not."""
        if mutation in self.mutations or len(self.mutations) >= 2:
            return False
        self.mutations.append(mutation)
        return True

    def is_giant(self: Character) -> bool:
        """Grown by kyodaika."""
        return has_flag(self, AffFlag.KYODAIKA)

    def has_tail(self: Character) -> bool:
        if not self.race.has_tail():
            return False
        if self.race in (Race.ICER, Race.BIO):
            return has_flag(self, PlayerFlag.TAIL)
        return has_flag(self, PlayerFlag.STAIL)

    def lose_tail(self: Character) -> None:
        """ch's tail, if they have one, off: left lying in the room, an oozaru reverting."""
        from dbat.combat.corpse import Severed, leave_part
        from dbat.systems.weather import oozaru_revert

        if not self.has_tail():
            return
        if self.race in (Race.ICER, Race.BIO):
            set_flag(self, PlayerFlag.TAIL, False)
            leave_part(self, Severed.TAIL)
            self.tail_growth = 0
        elif self.race in (Race.SAIYAN, Race.HALFBREED):
            set_flag(self, PlayerFlag.STAIL, False)
            leave_part(self, Severed.TAIL)
            if has_flag(self, PlayerFlag.OOZARU):
                oozaru_revert(self)
            self.tail_growth = 0

    def gain_tail(self: Character, announce: bool) -> None:
        """ch's tail back, if their race has one and they lack it (a saiyan's, under a full moon, makes an oozaru)."""
        from dbat.systems.weather import oozaru_transform

        if self.has_tail():
            return
        if self.race in (Race.ICER, Race.BIO):
            set_flag(self, PlayerFlag.TAIL, True)
        elif self.race in (Race.SAIYAN, Race.HALFBREED):
            set_flag(self, PlayerFlag.STAIL, True)
            if self.moon_ok():
                oozaru_transform(self)

    def has_arms(self: Character) -> bool:
        """Whether ch has an arm to use (an NPC's, a sound one, or a cybernetic one), and isn't held so it can't."""
        arms = (
            (self.is_npc() and (has_flag(self, MobFlag.LARM) or has_flag(self, MobFlag.RARM)))
            or self.limb(Limb.RIGHT_ARM) > 0
            or self.limb(Limb.LEFT_ARM) > 0
            or has_flag(self, PlayerFlag.CRARM)
            or has_flag(self, PlayerFlag.CLARM)
        )
        grappling, grappled = self.grappling, self.grappled
        free = (
            (grappling is None and grappled is None)
            or (grappling is not None and self.hold is Hold.GRAB)
            or (grappled is not None and self.hold is not Hold.HOLD and self.hold is not Hold.WRAP)
        )
        return arms and free

    def _has_legs(self: Character) -> bool:
        """Whether ch has a leg to use, and isn't held so it can't (unlike an arm, a wrap leaves the legs free)."""
        legs = (
            (self.is_npc() and (has_flag(self, MobFlag.LLEG) or has_flag(self, MobFlag.RLEG)))
            or self.limb(Limb.RIGHT_LEG) > 0
            or self.limb(Limb.LEFT_LEG) > 0
            or has_flag(self, PlayerFlag.CRLEG)
            or has_flag(self, PlayerFlag.CLLEG)
        )
        grappling, grappled = self.grappling, self.grappled
        free = (
            (grappling is None and grappled is None)
            or (grappling is not None and self.hold is Hold.GRAB)
            or (grappled is not None and self.hold is not Hold.HOLD)
        )
        return legs and free

    def limbs_usable(self: Character, type_: int) -> bool:
        """Whether ch can use their arms (type_ 0) or legs (more than 0) just now, telling them why not."""
        g = self.world
        from dbat.net.messages import To, act

        if self.is_npc():
            return not (has_flag(self, AffFlag.ENSNARED) and rand_number(g, 1, 100) <= 90)
        if self.grappling and self.hold is not Hold.GRAB:
            self.send("You are too busy grappling!\r\n")
            return False
        if self.grappled and self.hold in (Hold.HOLD, Hold.WRAP):
            self.send("You are unable to move while in this hold! Try using 'escape' to get out of it!\r\n")
            return False
        if self.is_playing_song():
            return False
        if type_ == 0:
            if not self.has_arms():
                self.send("You have no available arms!\r\n")
                return False
            if has_flag(self, AffFlag.ENSNARED) and rand_number(g, 1, 100) <= 90:
                self.send("You are unable to move your arms while bound by this strong silk!\r\n")
                self.wait = PULSE_1SEC
                return False
            if has_flag(self, AffFlag.ENSNARED):
                act("You manage to break the silk ensnaring your arms!", self, to=To.ACTOR)
                act("$n manages to break the silk ensnaring $s arms!", self)
                set_flag(self, AffFlag.ENSNARED, False)
            if self.equipment[WearSlot.WIELD] and self.equipment[WearSlot.OFFHAND]:
                self.send("Your hands are full!\r\n")
                return False
        elif type_ > 0 and not self._has_legs():
            self.send("You have no working legs!\r\n")
            return False
        return True

    def restore_limbs(self: Character, announce: bool) -> None:
        """Every limb but a cybernetic one made whole, a lost one regrown."""
        for limb in Limb:
            if self.limb_is_cybernetic(limb):
                continue
            if announce:
                if self.limb(limb) <= 0:
                    self.send(f"Your {limb.label} grows back!\r\n")
                elif self.limb(limb) < 50:
                    self.send(f"Your {limb.label} is no longer broken!\r\n")
            self.set_limb(limb, 100)
        self.gain_tail(announce)
