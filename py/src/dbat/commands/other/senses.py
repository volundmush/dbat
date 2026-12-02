"""Sense, radar and detect. What they do is in dbat.systems.graph."""

from __future__ import annotations

from dbat.commands.base import Command, Name
from dbat.consts import (
    POS_RESTING,
    POS_STANDING,
)
from dbat.systems.graph import do_radar, do_sradar, do_track


class CmdSense(Command):
    names = ("sense",)
    min_position = POS_RESTING

    def execute(self) -> None:
        do_track(self.g, self.ch, self.args)


class CmdRadar(Command):
    names = (Name("radar", "rada"),)
    priority = 30
    min_position = POS_RESTING

    def execute(self) -> None:
        do_sradar(self.g, self.ch, self.args)


class CmdDetect(Command):
    names = (Name("detect", "detec"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        do_radar(self.g, self.ch, self.args)
