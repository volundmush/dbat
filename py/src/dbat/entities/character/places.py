"""Character methods: places (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: E501 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.consts import Direction, ExitDisplay, Sector
lazy from dbat.consts import AffFlag, PlayerFlag, PrefFlag, RoomFlag, act_to
lazy from dbat.entities import Character
lazy from dbat.entities.flags import has_flag, set_flag
lazy from dbat.entities.room_utils import room_of
lazy from dbat.skills import Skill
lazy from dbat.structs import room_direction_data
lazy from dbat.util.asserts import nn
lazy from dbat.util.rng import axion_dice, rand_number
lazy from dbat.vnum import room_vnum, zone_vnum

if TYPE_CHECKING:
    pass

__all__ = ["Places"]


class Places:
    __slots__ = ()

    def exit(self: Character, door: Direction) -> room_direction_data | None:
        g = self.world
        from dbat.entities.room_utils import room_get_dir_option

        return room_get_dir_option(g, self.in_room, door)

    def exit_beyond(self: Character, door: Direction) -> room_direction_data | None:
        """The exit the same way from the room past ch's exit that way."""
        g = self.world
        from dbat.entities.room_utils import room_get_dir_option

        first = self.exit(door)
        assert first is not None
        return room_get_dir_option(g, first.to_room, door)

    def exit_display_level(self: Character) -> ExitDisplay:
        """(NA, the full exits alone, can't be set.)"""
        if self.is_npc():
            return ExitDisplay.OFF
        if has_flag(self, PrefFlag.FULL_EXIT):
            return ExitDisplay.COMPLETE if has_flag(self, PrefFlag.AUTOEXIT) else ExitDisplay.NA
        return ExitDisplay.NORMAL if has_flag(self, PrefFlag.AUTOEXIT) else ExitDisplay.OFF

    def can_go(self: Character, door: Direction) -> bool:
        from dbat.consts import ExitFlag

        exit_ = self.exit(door)
        return exit_ is not None and exit_.to_room is not None and ExitFlag.CLOSED not in exit_.exit_info

    def is_outside(self: Character) -> bool:
        """Under the open sky: no roof by the room's flags, nor by its sector."""
        g = self.world
        from dbat.consts import RoomFlag
        from dbat.entities.room_utils import room_sect

        roomflag = (not has_flag(room_of(g, self.in_room), RoomFlag.INDOORS) and not has_flag(room_of(g, self.in_room), RoomFlag.UNDERGROUND)
                    and not has_flag(room_of(g, self.in_room), RoomFlag.SPACE))  # fmt: skip
        sect = room_sect(g, self.in_room)
        return roomflag and sect not in (Sector.INSIDE, Sector.UNDERWATER, Sector.IMPORTANT, Sector.SHOP, Sector.SPACE)

    def in_arena(self: Character) -> bool:
        return self.in_room is not None and 17800 <= self.in_room.value <= 17874

    def zone_number(self: Character) -> zone_vnum:
        """The number of the zone ch is in (who must be in a room)."""
        g = self.world
        from dbat.entities.room_utils import room_get_zone

        return nn(room_get_zone(g, self.in_room)).number

    def in_past(self: Character) -> bool:
        g = self.world
        return has_flag(room_of(g, self.in_room), RoomFlag.PAST)

    def in_northran(self: Character) -> bool:
        return self._in_room_range(17900, 17999)

    def _in_room_range(self: Character, low_rnum: int, high_rnum: int) -> bool:
        return self.in_room is not None and room_vnum(low_rnum) <= self.in_room <= room_vnum(high_rnum)

    def teleport_to(self: Character, rnum: room_vnum | None) -> None:
        g = self.world
        from dbat.combat.fighting import update_position
        from dbat.commands.informative.look import look_at_room
        from dbat.entities.relocate import char_to_room

        self.leave()
        char_to_room(g, self, rnum)
        look_at_room(g, self.in_room, self, 0)
        update_position(self)

    def ghostify(self: Character) -> None:
        self.restore(True)
        set_flag(self, AffFlag.SPIRIT, True)
        set_flag(self, AffFlag.ETHEREAL, True)

        if not has_flag(self, PrefFlag.LKEEP):
            if has_flag(self, PlayerFlag.CLLEG):
                set_flag(self, PlayerFlag.CLLEG, False)
            if has_flag(self, PlayerFlag.CRLEG):
                set_flag(self, PlayerFlag.CRLEG, False)
            if has_flag(self, PlayerFlag.CRARM):
                set_flag(self, PlayerFlag.CRARM, False)
            if has_flag(self, PlayerFlag.CLARM):
                set_flag(self, PlayerFlag.CLARM, False)

        set_flag(self, AffFlag.KNOCKED, False)
        set_flag(self, AffFlag.SLEEP, False)
        set_flag(self, AffFlag.PARALYZE, False)

    def resurrect(self: Character, mode: int) -> None:
        """A dead player back among the living: mode 1 an immortal's raising, others leave them weakened (0 for 40 hours,
        2 for 50, any other for 100)."""
        g = self.world
        from dbat.commands.informative.look import look_at_room
        from dbat.entities.relocate import char_to_room
        from dbat.net.messages import act, act_target

        self.restore(True)
        set_flag(self, AffFlag.ETHEREAL, False)
        set_flag(self, AffFlag.SPIRIT, False)
        set_flag(self, PlayerFlag.PDEATH, False)
        self.leave()
        droom = self.droom
        if droom is not None and droom != room_vnum(0) and droom != room_vnum(1):
            char_to_room(g, self, droom)
        else:
            char_to_room(g, self, self.sensei.start_room())
        look_at_room(g, self.in_room, self, 0)

        dur = 100
        if mode == 1:
            return
        if mode == 0:
            dur = 40
        elif mode == 2:
            dur = 50

        if self.total_level() > 9:
            losschance = axion_dice(g, 0)
            self.send(
                "@RThe the strain of this type of revival has caused you to be in a weakened state for a few hours (Game time)! Strength, constitution, wisdom, intelligence, speed, and agility have been reduced by a fifth for the duration.@n\r\n"
            )
            str_ = -1 * (self.real_abils.str // 5)
            intel = -1 * (self.real_abils.intel // 5)
            wis = -1 * (self.real_abils.wis // 5)
            spd = -1 * (self.real_abils.cha // 5)
            con = -1 * (self.real_abils.con // 5)
            agl = -1 * (self.real_abils.dex // 5)
            self.assign_affect(AffFlag.WEAKENED_STATE, Skill.WARP_POOL, dur, str_, con, intel, agl, wis, spd)
            if losschance >= 100:
                psloss = rand_number(g, 100, 300)
                self.practice_points = self.practice_points - psloss
                self.send("@R...and a loss of @r{:d}@R PS!@n", psloss)
                if self.practice_points < 0:
                    self.practice_points = 0
        self.deathtime = 0
        act(g, "$n's body forms in a pool of @Bblue light@n.", True, self, None, None, act_target(act_to.room))

    def restore(self: Character, announce: bool) -> None:
        """ch whole again: vitals, limbs (and tail), status, life force."""
        self.restore_vitals(announce)
        self.restore_limbs(announce)
        self.restore_status(announce)
        self.restore_life_force(announce)

    def restore_by(self: Character, healer: Character) -> None:
        g = self.world
        from dbat.net.messages import act, act_target

        self.restore(True)
        act(
            g,
            "You have been fully healed by $N!",
            False,
            self,
            None,
            healer,
            act_target(act_to.actor, even_asleep=True),
        )
