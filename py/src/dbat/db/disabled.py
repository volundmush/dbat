"""Disabled commands, disabled.cmds, as libs/dbat/src/db/disabled.cpp: so far loading them."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import contextlib
import os

from dbat.commands.command import CMD_INFO
from dbat.consts import ADMLVL_IMMORT, DISABLED_FILE, END_MARKER, LOG_BRF
from dbat.entities import Character
from dbat.entities.accessors import char_get_admlevel
from dbat.entities.character_utils import char_get_level, char_get_name, char_is_npc, send_to_char
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, command_info, disabled_data
from dbat.util.args import skip_spaces
from dbat.util.asserts import nn
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import str_eq_nocase

__all__ = ["check_disabled", "do_disable", "load_disabled"]


def load_disabled(g: GameWorld) -> None:
    """Each line is "<command> <subcmd> <level> <who disabled it>", up to END; the list is newest first."""
    g.disabled_first = None  # (the C++ frees any it held)
    try:
        reader = text_reader.open(DISABLED_FILE)
    except load_error:
        return  # No disabled file.. no disabled commands.
    # quirk: a line short of its name or who disabled it keeps the one before's, as sscanf() left them
    name = by = ""
    while (line := reader.line()) is not None:
        if str_eq_nocase(line, END_MARKER):
            break
        p = disabled_data()
        f = fields(line)
        name = f.word(name)
        p.subcmd = f.number(p.subcmd)
        level = f.number(0)
        if f.count == 3:
            p.level = level
        by = f.word(by)
        i = 0
        while CMD_INFO[i].command != "\n" and not str_eq_nocase(CMD_INFO[i].command, name):
            i += 1
        if CMD_INFO[i].command == "\n":  # command does not exist?
            mud_log("WARNING: load_disabled(): Skipping unknown disabled command - '{}'!", name)
        else:  # add new disabled command
            p.disabled_by = by
            p.command = CMD_INFO[i]
            p.next = g.disabled_first
            g.disabled_first = p


def check_disabled(g: GameWorld, command: command_info) -> bool:
    """Whether command (its function and subcommand) is disabled."""
    p = g.disabled_first
    while p is not None:
        assert p.command is not None
        if p.command.command_pointer is command.command_pointer and p.command.subcmd == command.subcmd:
            return True
        p = p.next
    return False


def do_disable(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        send_to_char(g, ch, "Monsters can't disable commands, silly.\r\n")
        return

    text = skip_spaces(argument)
    if not text:  # Nothing specified. Show disabled commands.
        if g.disabled_first is None:  # Any disabled at all ?
            send_to_char(g, ch, "There are no disabled commands.\r\n")
        else:
            send_to_char(g, ch, "Commands that are currently disabled:\r\n\r\n Command       Disabled by     Level\r\n-----------   --------------  -------\r\n")  # fmt: skip
            p = g.disabled_first
            while p is not None:
                send_to_char(g, ch, " {:<12}   {:<12}    {:>3d}\r\n", nn(p.command).command, p.disabled_by, p.level)
                p = p.next
        return

    # command given - first check if it is one of the disabled commands
    p = g.disabled_first
    while p is not None and not nn(p.command).command.startswith(text):
        p = p.next

    if p is not None:  # this command is disabled
        # Was it disabled by a higher level imm?
        if char_get_admlevel(ch) < p.level:
            send_to_char(g, ch, "This command was disabled by a higher power.\r\n")
            return
        if g.disabled_first is p:  # REMOVE_FROM_LIST
            g.disabled_first = p.next
        else:
            before = g.disabled_first
            while before is not None and before.next is not p:
                before = before.next
            if before is not None:
                before.next = p.next
        send_to_char(g, ch, "Command '{}' enabled.\r\n", nn(p.command).command)
        mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "(GC) {} has enabled the command '{}'.", char_get_name(ch),
               nn(p.command).command)  # fmt: skip
        _save_disabled(g)  # save to disk
        return

    # not a disabled command, check if the command exists
    i = 0
    while CMD_INFO[i].command != "\n":
        if (
            CMD_INFO[i].command.startswith(text)
            and char_get_level(ch) >= CMD_INFO[i].minimum_level
            and char_get_admlevel(ch) >= CMD_INFO[i].minimum_admlevel
        ):
            break
        i += 1

    # Found?
    if CMD_INFO[i].command == "\n":
        send_to_char(g, ch, "You don't know of any such command.\r\n")
        return
    if CMD_INFO[i].command == "disable":
        send_to_char(g, ch, "You cannot disable the disable command.\r\n")
        return

    # Disable the command
    p = disabled_data()
    p.command = CMD_INFO[i]
    p.disabled_by = char_get_name(ch)  # save name of disabler
    p.level = char_get_admlevel(ch)  # save level of disabler
    p.subcmd = CMD_INFO[i].subcmd  # the subcommand if any
    p.next = g.disabled_first
    g.disabled_first = p  # add before the current first element
    send_to_char(g, ch, "Command '{}' disabled.\r\n", p.command.command)
    mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "(GC) {} has disabled the command '{}'.", char_get_name(ch),
           p.command.command)  # fmt: skip
    _save_disabled(g)  # save to disk


def _save_disabled(g: GameWorld) -> None:
    if g.disabled_first is None:
        # delete file if no commands are disabled
        with contextlib.suppress(OSError):
            os.remove(DISABLED_FILE)
        return
    out = text_writer(DISABLED_FILE)
    p = g.disabled_first
    while p is not None:
        out.print("{} {:d} {:d} {}\n", nn(p.command).command, p.subcmd, p.level, p.disabled_by)
        p = p.next
    out.print("{}\n", END_MARKER)
    out.commit()
