"""Disabled commands, disabled.cmds, as libs/dbat/src/db/disabled.cpp: so far loading them."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import contextlib
import os

from dbat.commands.base import Entry, Match, all_commands
from dbat.commands.legacy import disable_key, old_subcmd
from dbat.commands.table import CommandTable
from dbat.consts import ADMLVL_IMMORT, DISABLED_FILE, END_MARKER, LOG_BRF
from dbat.entities import Character
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, disabled_data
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
    commands = CommandTable(all_commands())  # (read before g.commands is made, at boot: the commands are fixed)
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
        entry = next((e for e in commands.commands() if str_eq_nocase(e.name, name)), None)
        if entry is None:  # command does not exist?
            mud_log("WARNING: load_disabled(): Skipping unknown disabled command - '{}'!", name)
        else:  # add new disabled command
            p.disabled_by = by
            p.command = entry
            p.next = g.disabled_first
            g.disabled_first = p


def check_disabled(g: GameWorld, command: Entry) -> bool:
    """Whether the command, by that name, is disabled: by its own name or one that goes with it
    (dbat.commands.legacy.disable_key)."""
    key = disable_key(command.name) if command.data is None else None  # a social is never disabled
    p = g.disabled_first
    while p is not None:
        if key is not None and disable_key(nn(p.command).name) == key:
            return True
        p = p.next
    return False


def do_disable(g: GameWorld, ch: Character, argument: str, cmd: Match | None, subcmd: int) -> None:
    if ch.is_npc():
        ch.send("Monsters can't disable commands, silly.\r\n")
        return

    text = skip_spaces(argument)
    if not text:  # Nothing specified. Show disabled commands.
        if g.disabled_first is None:  # Any disabled at all ?
            ch.send("There are no disabled commands.\r\n")
        else:
            ch.send("Commands that are currently disabled:\r\n\r\n Command       Disabled by     Level\r\n-----------   --------------  -------\r\n")  # fmt: skip
            p = g.disabled_first
            while p is not None:
                ch.send(" {:<12}   {:<12}    {:>3d}\r\n", nn(p.command).name, p.disabled_by, p.level)
                p = p.next
        return

    # command given - first check if it is one of the disabled commands
    p = g.disabled_first
    while p is not None and not nn(p.command).name.startswith(text):
        p = p.next

    if p is not None:  # this command is disabled
        # Was it disabled by a higher level imm?
        if ch.admlevel < p.level:
            ch.send("This command was disabled by a higher power.\r\n")
            return
        if g.disabled_first is p:  # REMOVE_FROM_LIST
            g.disabled_first = p.next
        else:
            before = g.disabled_first
            while before is not None and before.next is not p:
                before = before.next
            if before is not None:
                before.next = p.next
        ch.send("Command '{}' enabled.\r\n", nn(p.command).name)
        mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "(GC) {} has enabled the command '{}'.", ch.display_name(),
               nn(p.command).name)  # fmt: skip
        _save_disabled(g)  # save to disk
        return

    # not a disabled command, check if the command exists
    found = g.commands.find(ch, text, socials=False)
    if found is None:
        ch.send("You don't know of any such command.\r\n")
        return
    if found.name == "disable":
        ch.send("You cannot disable the disable command.\r\n")
        return

    # Disable the command
    p = disabled_data()
    p.command = found.entry
    p.disabled_by = ch.display_name()  # save name of disabler
    p.level = ch.admlevel  # save level of disabler
    p.subcmd = old_subcmd(found.name)  # the subcommand if any
    p.next = g.disabled_first
    g.disabled_first = p  # add before the current first element
    ch.send("Command '{}' disabled.\r\n", found.name)
    mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "(GC) {} has disabled the command '{}'.", ch.display_name(),
           found.name)  # fmt: skip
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
        out.print("{} {:d} {:d} {}\n", nn(p.command).name, p.subcmd, p.level, p.disabled_by)
        p = p.next
    out.print("{}\n", END_MARKER)
    out.commit()
