"""House and hcontrol. What they do is in dbat.systems.houses."""

from __future__ import annotations

from dbat.commands.base import Command
from dbat.consts import AdminLevel, Position
from dbat.systems.houses import do_hcontrol, do_house


class CmdHouse(Command):
    names = ("house",)
    min_position = Position.RESTING

    def execute(self) -> None:
        do_house(self.ch, self.args)


class CmdHcontrol(Command):
    names = ("hcontrol",)
    min_admin = AdminLevel.GREATER_GOD

    def execute(self) -> None:
        do_hcontrol(self.ch, self.args)
