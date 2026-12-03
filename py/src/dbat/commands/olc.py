"""The OLC commands: the editors, the lists, and the rest. What they do is in dbat.olc."""

from __future__ import annotations

from dbat.commands.base import Command, Name
from dbat.consts import (
    AdminLevel,
    ConnectionState,
    Position,
)
from dbat.olc.genolc import do_show_save_list
from dbat.olc.oasis import (
    do_assedit,
    do_astat,
    do_helpcheck,
    do_hindex,
    do_iedit,
    do_oasis_aedit,
    do_oasis_cedit,
    do_oasis_gedit,
    do_oasis_hedit,
    do_oasis_hsedit,
    do_oasis_medit,
    do_oasis_oedit,
    do_oasis_redit,
    do_oasis_sedit,
    do_oasis_trigedit,
    do_oasis_zedit,
    do_tedit,
)
from dbat.olc.oasis_copy import do_dig, do_rcopy
from dbat.olc.oasis_list import (
    do_oasis_links,
    do_oasis_list,
    do_oasis_zlist,
    list_guilds_in,
    list_mobiles,
    list_objects,
    list_rooms,
    list_shops,
    list_triggers,
)


class OasisCommand(Command):
    """An OLC command. Each does its own work in edit(); this only keeps a mob, or someone not playing, from starting
    one."""

    priority = 10

    def execute(self) -> None:
        # No screwing around as a mobile.
        if self.ch.is_npc() or self.ch.desc is None:
            return
        # Prevent forcing people in OLC to edit other stuff: 'force' hands the line to the command interpreter whatever
        # the victim's state, and someone in OLC has their input go to nanny() instead. -- Welcor 09/03 (thanks to Mark
        # Garringer for the bug report)
        if self.ch.desc.connected != ConnectionState.PLAYING:
            return
        self.edit()

    def edit(self) -> None:
        raise NotImplementedError


class CmdAedit(OasisCommand):
    names = (Name("aedit", "aed"),)
    min_admin = AdminLevel.BUILDER

    def edit(self) -> None:
        do_oasis_aedit(self.g, self.ch, self.args)


class CmdCedit(OasisCommand):
    names = ("cedit",)
    min_admin = AdminLevel.IMPLEMENTOR

    def edit(self) -> None:
        do_oasis_cedit(self.g, self.ch, self.args)


class CmdGedit(OasisCommand):
    names = ("gedit",)
    min_admin = AdminLevel.BUILDER

    def edit(self) -> None:
        do_oasis_gedit(self.g, self.ch, self.args)


class CmdGlist(OasisCommand):
    names = ("glist",)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.BUILDER

    def edit(self) -> None:
        do_oasis_list(self.g, self.ch, self.args, list_guilds_in)


class CmdHedit(OasisCommand):
    names = ("hedit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_hedit(self.g, self.ch, self.args)


class CmdHsedit(OasisCommand):
    names = ("hsedit",)
    min_admin = AdminLevel.BUILDER

    def edit(self) -> None:
        do_oasis_hsedit(self.g, self.ch, self.args)


class CmdLinks(OasisCommand):
    names = (Name("links", "lin"),)
    min_admin = AdminLevel.BUILDER

    def edit(self) -> None:
        do_oasis_links(self.g, self.ch, self.args)


class CmdMedit(OasisCommand):
    names = ("medit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_medit(self.g, self.ch, self.args)


class CmdMlist(OasisCommand):
    names = ("mlist",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_list(self.g, self.ch, self.args, list_mobiles)


class CmdOlist(OasisCommand):
    names = ("olist",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_list(self.g, self.ch, self.args, list_objects)


class CmdOedit(OasisCommand):
    names = ("oedit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_oedit(self.g, self.ch, self.args)


class CmdProgram(OasisCommand):
    names = (Name("program", "progra"),)

    def edit(self) -> None:
        do_oasis_redit(self.g, self.ch, self.args)


class CmdRedit(OasisCommand):
    names = ("redit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_redit(self.g, self.ch, self.args)


class CmdRlist(OasisCommand):
    names = ("rlist",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_list(self.g, self.ch, self.args, list_rooms)


class CmdSedit(OasisCommand):
    names = ("sedit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_sedit(self.g, self.ch, self.args)


class CmdSlist(OasisCommand):
    names = ("slist",)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_list(self.g, self.ch, self.args, list_shops)


class CmdTrigedit(OasisCommand):
    names = ("trigedit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_trigedit(self.g, self.ch, self.args)


class CmdZedit(OasisCommand):
    names = ("zedit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_zedit(self.g, self.ch, self.args)


class CmdZlist(OasisCommand):
    names = ("zlist",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_zlist(self.g, self.ch, self.args)


class CmdTlist(OasisCommand):
    names = ("tlist",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_list(self.g, self.ch, self.args, list_triggers)


class CmdIedit(Command):
    names = (Name("iedit", "ie"),)
    min_admin = AdminLevel.IMPLEMENTOR

    def execute(self) -> None:
        do_iedit(self.g, self.ch, self.args)


class CmdAssedit(Command):
    names = (Name("assedit", "assed"),)
    min_position = Position.STANDING
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        do_assedit(self.g, self.ch, self.args)


class CmdTedit(Command):
    names = ("tedit",)
    min_admin = AdminLevel.GREATER_GOD

    def execute(self) -> None:
        do_tedit(self.g, self.ch, self.args)


class CmdAstat(Command):
    names = (Name("astat", "ast"),)
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        do_astat(self.g, self.ch, self.args)


class CmdHindex(Command):
    names = (Name("hindex", "hind"),)
    priority = 20

    def execute(self) -> None:
        do_hindex(self.g, self.ch, self.args)


class CmdHelpcheck(Command):
    names = (Name("helpcheck", "helpch"),)

    def execute(self) -> None:
        do_helpcheck(self.g, self.ch, self.args)


class CmdOlc(Command):
    names = ("olc",)
    priority = 10
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        do_show_save_list(self.g, self.ch, self.args)


class CmdTunnel(Command):
    names = (Name("tunnel", "tunne"),)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        do_dig(self.g, self.ch, self.args)


class CmdRcopy(Command):
    names = ("rcopy", Name("rclone", "rclon"))
    min_admin = AdminLevel.BUILDER

    def execute(self) -> None:
        do_rcopy(self.g, self.ch, self.args)
