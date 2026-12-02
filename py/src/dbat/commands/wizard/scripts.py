"""The builders' trigger commands: attach, detach, vdelete, tstat and tcheck. What they do is in dbat.dg.wizard."""

from __future__ import annotations

from dbat.commands.base import Command
from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_IMMORT,
)
from dbat.dg.wizard import do_attach, do_detach, do_tcheck, do_tstat, do_vdelete


class CmdAttach(Command):
    names = ("attach",)
    min_admin = ADMLVL_BUILDER

    def execute(self) -> None:
        do_attach(self.g, self.ch, self.args)


class CmdDetach(Command):
    names = ("detach",)
    min_admin = ADMLVL_BUILDER

    def execute(self) -> None:
        do_detach(self.g, self.ch, self.args)


class CmdVdelete(Command):
    names = ("vdelete",)
    min_admin = ADMLVL_BUILDER

    def execute(self) -> None:
        do_vdelete(self.g, self.ch, self.args)


class CmdTstat(Command):
    names = ("tstat",)
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        do_tstat(self.g, self.ch, self.args)


class CmdTcheck(Command):
    names = ("tcheck",)
    min_admin = ADMLVL_BUILDER

    def execute(self) -> None:
        do_tcheck(self.g, self.ch, self.args)
