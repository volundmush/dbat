"""Pilot and iwarp. What they do is in dbat.systems.vehicles."""

from __future__ import annotations

from dbat.commands.base import Command
from dbat.consts import (
    POS_RESTING,
    POS_SITTING,
)
from dbat.systems.vehicles import do_drive, do_warp


class CmdPilot(Command):
    names = ("pilot",)
    min_position = POS_SITTING

    def execute(self) -> None:
        do_drive(self.g, self.ch, self.args)


class CmdIwarp(Command):
    names = ("iwarp",)
    min_position = POS_RESTING

    def execute(self) -> None:
        do_warp(self.g, self.ch, self.args)
