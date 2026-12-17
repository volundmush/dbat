"""A zone and its reset commands, as libs/dbat/include/dbat/zones.hpp's zone_data.

Its rooms are those whose `zone` it is (Room.move_to_zone()), whatever their numbers. The range bot..top is only for
the mobs, objects, shops, guilds and triggers whose files it divides, and for finding a new room a number."""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from dataclasses import dataclass, field
from itertools import takewhile
from typing import TYPE_CHECKING

from dbat.consts import ZoneFlag
from dbat.entities.entity import Entity
from dbat.vnum import zone_vnum
lazy from dbat.systems.zone_reset import reset_zone
lazy from dbat.vnum import room_vnum

if TYPE_CHECKING:
    from dbat.entities.room import Room

__all__ = ["ResetCommand", "Zone"]


@dataclass(slots=True, eq=False)
class ResetCommand:
    """dbat/zones.hpp"""

    command: str = "\0"  # the letter: "M", "O"... (a NUL until set)
    if_flag: bool = False
    arg1: int = 0
    arg2: int = 0
    arg3: int = 0
    arg4: int = 0
    arg5: int = 0
    line: int = 0
    sarg1: str = ""
    sarg2: str = ""


@dataclass(slots=True, eq=False)
class Zone(Entity):
    """dbat/zones.hpp"""

    number: zone_vnum = zone_vnum(0)
    name: str = ""
    builders: str = ""
    lifespan: int = 0
    age: int = 0
    bot: int = 0
    top: int = 0
    reset_mode: int = 0
    min_level: int = 0
    max_level: int = 0
    zone_flags: ZoneFlag = field(default_factory=lambda: ZoneFlag(0))
    cmd: list[ResetCommand] = field(default_factory=lambda: [])
    room_vnums: set[room_vnum] = field(default_factory=lambda: set(), repr=False)  # kept by Room.move_to_zone()

    def rooms(self) -> Iterator[Room]:
        """The zone's rooms, in number order, from a snapshot: one deleted before its turn is passed over."""
        for v in sorted(self.room_vnums, key=lambda v: v.value):
            room = self.world.room(v)
            if room is not None:
                yield room

    # ---- the reset commands as the editors change them (they end with an 'S') ----

    @staticmethod
    def no_commands() -> list[ResetCommand]:
        """A command list with none in it: only the closing 'S'"""
        return [ResetCommand(command="S")]

    def commands(self) -> Iterator[ResetCommand]:
        """The commands before the closing 'S' (each checked as it's reached)."""
        return takewhile(lambda c: c.command != "S", self.cmd)

    def command_count(self) -> int:
        """The commands before the closing 'S'."""
        return sum(1 for _ in self.commands())

    def insert_command(self, command: ResetCommand, pos: int) -> None:
        """A copy of command (which may be in the list) put at pos."""
        if not self.cmd:
            self.cmd = Zone.no_commands()
        self.cmd.insert(pos, dataclasses.replace(command))

    def new_command(self, pos: int) -> bool:
        """A new, blank command ('N') put at pos; False if pos is past the end."""
        if pos < 0 or pos > self.command_count():
            return False
        self.insert_command(ResetCommand(command="N"), pos)
        return True

    def delete_command(self, pos: int) -> None:
        """The command at pos taken out, if there is one."""
        if 0 <= pos < self.command_count():
            del self.cmd[pos]

    def remove_room_commands(self, room: room_vnum) -> None:
        """Every command acting on room taken out (the editor puts its own in their place)."""
        subcmd = 0
        cmd_room = room_vnum(-2)
        while (c := self.cmd[subcmd].command) != "S":
            if c in "MOTV":
                cmd_room = room_vnum(self.cmd[subcmd].arg3)
            elif c in "DR":
                cmd_room = room_vnum(self.cmd[subcmd].arg1)
            if cmd_room == room:
                del self.cmd[subcmd]
            else:
                subcmd += 1

    def reset(self) -> None:
        """Runs the zone's reset commands, then resets its rooms (systems/zone_reset.py)."""
        reset_zone(self)
