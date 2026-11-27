"""Disabled commands, disabled.cmds, as libs/dbat/src/db/disabled.cpp: so far loading them."""

from __future__ import annotations

from dbat.commands.command import CMD_INFO
from dbat.consts import DISABLED_FILE, END_MARKER
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.structs import GameWorld, command_info, disabled_data
from dbat.util.log import mud_log
from dbat.util.stringutils import str_eq_nocase

__all__ = ["check_disabled", "load_disabled"]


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
