"""Socials as commands, as libs/dbat/src/commands/act.social.cpp: so far building the command list."""

from __future__ import annotations

import copy

from dbat.commands.command import CMD_INFO, acmd
from dbat.consts import ADMLVL_NONE
from dbat.structs import GameWorld, command_info
from dbat.util.ctype import lower
from dbat.util.log import mud_log

__all__ = ["create_command_list"]


def create_command_list(g: GameWorld) -> None:
    """The commands and the socials sorted into one list, complete_cmd_info, each social's act_nr its place there."""
    # re check the sort on the socials, ignoring case (stable, as glibc's qsort() sorted them)
    socials = g.soc_mess_list[: g.top_of_socialt + 1]
    socials.sort(key=lambda s: lower(s.sort_as))
    g.soc_mess_list[: g.top_of_socialt + 1] = socials

    cmds = [copy.copy(c) for c in CMD_INFO[:-1]]  # all but the end marker
    k = len(cmds)
    for j in range(g.top_of_socialt + 1):
        s = g.soc_mess_list[j]
        s.act_nr = k
        cmds.append(
            command_info(
                command=s.command,
                sort_as=s.sort_as,
                minimum_position=s.min_char_position,
                command_pointer=acmd("do_action"),
                minimum_level=s.min_level_char,
                minimum_admlevel=ADMLVL_NONE,
                subcmd=0,
            )
        )
        k += 1
    cmds.append(command_info(command="\n", sort_as="zzzzzzz"))
    g.complete_cmd_info = cmds
    mud_log("Command info rebuilt, {:d} total commands.", k)
