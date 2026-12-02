"""The mobs' script commands: mecho, mload, mforce and the rest. What they do is in dbat.dg.commands."""

from __future__ import annotations

from dbat.commands.base import Command, Name
from dbat.consts import (
    POS_SITTING,
    POS_STANDING,
)
from dbat.dg.commands.acting import do_mdamage, do_mforce, do_mforget, do_mheal, do_mkill, do_mremember
from dbat.dg.commands.loading import do_mjunk, do_mload, do_mpurge, do_mtransform
from dbat.dg.commands.messages import do_masound, do_mecho, do_mechoaround, do_mrecho, do_msend, do_mzoneecho
from dbat.dg.commands.moving import do_mat, do_mfollow, do_mgoto, do_mteleport
from dbat.dg.commands.world import do_mdoor


class MobCommand(Command):
    """A command only mobs (and their scripts) have; each checks for one itself."""

    min_level = -1


class CmdMdamage(MobCommand):
    names = ("mdamage",)

    def execute(self) -> None:
        do_mdamage(self.g, self.ch, self.args)


class CmdMforce(MobCommand):
    names = ("mforce",)
    priority = 10

    def execute(self) -> None:
        do_mforce(self.g, self.ch, self.args)


class CmdMforget(MobCommand):
    names = ("mforget",)

    def execute(self) -> None:
        do_mforget(self.g, self.ch, self.args)


class CmdMheal(MobCommand):
    names = (Name("mheal", "mhea"),)
    min_position = POS_SITTING

    def execute(self) -> None:
        do_mheal(self.g, self.ch, self.args)


class CmdMkill(MobCommand):
    names = ("mkill",)
    min_position = POS_STANDING

    def execute(self) -> None:
        do_mkill(self.g, self.ch, self.args)


class CmdMremember(MobCommand):
    names = ("mremember",)
    priority = 10

    def execute(self) -> None:
        do_mremember(self.g, self.ch, self.args)


class CmdMjunk(MobCommand):
    names = ("mjunk",)
    min_position = POS_SITTING

    def execute(self) -> None:
        do_mjunk(self.g, self.ch, self.args)


class CmdMload(MobCommand):
    names = ("mload",)

    def execute(self) -> None:
        do_mload(self.g, self.ch, self.args)


class CmdMpurge(MobCommand):
    names = ("mpurge",)

    def execute(self) -> None:
        do_mpurge(self.g, self.ch, self.args)


class CmdMtransform(MobCommand):
    names = ("mtransform",)

    def execute(self) -> None:
        do_mtransform(self.g, self.ch, self.args)


class CmdMasound(MobCommand):
    names = ("masound",)
    priority = 10

    def execute(self) -> None:
        do_masound(self.g, self.ch, self.args)


class CmdMecho(MobCommand):
    names = ("mecho",)

    def execute(self) -> None:
        do_mecho(self.g, self.ch, self.args)


class CmdMechoaround(MobCommand):
    names = ("mechoaround",)

    def execute(self) -> None:
        do_mechoaround(self.g, self.ch, self.args)


class CmdMrecho(MobCommand):
    names = ("mrecho",)

    def execute(self) -> None:
        do_mrecho(self.g, self.ch, self.args)


class CmdMsend(MobCommand):
    names = ("msend",)

    def execute(self) -> None:
        do_msend(self.g, self.ch, self.args)


class CmdMzoneecho(MobCommand):
    names = ("mzoneecho",)

    def execute(self) -> None:
        do_mzoneecho(self.g, self.ch, self.args)


class CmdMat(MobCommand):
    names = ("mat",)

    def execute(self) -> None:
        do_mat(self.g, self.ch, self.args)


class CmdMfollow(MobCommand):
    names = ("mfollow",)

    def execute(self) -> None:
        do_mfollow(self.g, self.ch, self.args)


class CmdMgoto(MobCommand):
    names = ("mgoto",)

    def execute(self) -> None:
        do_mgoto(self.g, self.ch, self.args)


class CmdMteleport(MobCommand):
    names = ("mteleport",)

    def execute(self) -> None:
        do_mteleport(self.g, self.ch, self.args)


class CmdMdoor(MobCommand):
    names = ("mdoor",)

    def execute(self) -> None:
        do_mdoor(self.g, self.ch, self.args)
