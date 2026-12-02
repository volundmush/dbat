"""House and hcontrol. What they do is in dbat.db.house."""

from __future__ import annotations

from dbat.commands.base import Command
from dbat.consts import (
    ADMLVL_GRGOD,
    POS_RESTING,
)
from dbat.db.house import do_hcontrol, do_house


class CmdHouse(Command):
    names = ("house",)
    min_position = POS_RESTING

    def execute(self) -> None:
        do_house(self.g, self.ch, self.args)


class CmdHcontrol(Command):
    names = ("hcontrol",)
    min_admin = ADMLVL_GRGOD

    def execute(self) -> None:
        do_hcontrol(self.g, self.ch, self.args)
