"""Disabled commands, disabled.cmds, as libs/dbat/src/db/disabled.cpp: "<command> <subcmd> <level> <who disabled
it>" a line, up to END; the list is newest first."""

from __future__ import annotations

from dbat.commands.table import CommandTable
from dbat.consts import END_MARKER
from dbat.legacy.text import TextReader, scanf
from dbat.structs import disabled_data
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.stringutils import str_eq_nocase

__all__ = ["dumps", "loads"]


def loads(reader: TextReader, commands: CommandTable) -> list[disabled_data]:
    """The disabled commands, newest first; a command the game doesn't have is logged and left out."""
    disabled: list[disabled_data] = []
    # quirk: a line short of its name or who disabled it keeps the one before's, as sscanf() left them
    name = by = ""
    for line in reader.lines():
        if str_eq_nocase(line, END_MARKER):
            break
        p = disabled_data()
        s = scanf(line, "%s %d %d %s")
        name, p.subcmd, by = s.get(0, name), s.get(1, p.subcmd), s.get(3, by)
        if s.read >= 3:
            p.level = s[2]
        entry = next((e for e in commands.commands() if str_eq_nocase(e.name, name)), None)
        if entry is None:  # command does not exist?
            mud_log("WARNING: load_disabled(): Skipping unknown disabled command - '{}'!", name)
        else:  # add new disabled command
            p.disabled_by = by
            p.command = entry
            disabled.insert(0, p)
    return disabled


def dumps(disabled: list[disabled_data]) -> str:
    lines = [f"{nn(p.command).name} {p.subcmd:d} {p.level:d} {p.disabled_by}\n" for p in disabled]
    return "".join(lines) + f"{END_MARKER}\n"
