"""Disabled commands, disabled.cmds, as libs/dbat/src/db/disabled.cpp: "<command> <subcmd> <level> <who disabled
it>" a line, up to END, newest first."""

from __future__ import annotations

from dbat.commands.table import CommandTable
from dbat.consts import END_MARKER
from dbat.legacy.text import TextReader, scanf
from dbat.structs import disabled_data
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.stringutils import str_eq_nocase

__all__ = ["dumps", "loads"]


def loads(reader: TextReader, commands: CommandTable) -> tuple[list[disabled_data], list[str]]:
    """The disabled commands, in the file's order (newest first), and the lines of those the game doesn't have (logged,
    and kept to be saved again). A line short of a field is logged and passed over."""
    disabled: list[disabled_data] = []
    unknown: list[str] = []
    for line in reader.lines():
        if str_eq_nocase(line, END_MARKER):
            break
        s = scanf(line, "%s %d %d %s")
        if s.read != 4:
            mud_log("WARNING: load_disabled(): Skipping a malformed line - '{}'!", line)
            continue
        name, subcmd, level, by = s
        entry = next((e for e in commands.commands() if str_eq_nocase(e.name, name)), None)
        if entry is None:  # a command the game no longer has: kept as it is
            mud_log("WARNING: load_disabled(): Keeping unknown disabled command - '{}'!", name)
            unknown.append(line)
        else:
            disabled.append(disabled_data(command=entry, disabled_by=by, level=level, subcmd=subcmd))
    return disabled, unknown


def dumps(disabled: list[disabled_data], unknown: list[str]) -> str:
    """The file: the disabled commands, newest first, then the lines of those the game doesn't have, as they were."""
    lines = [f"{nn(p.command).name} {p.subcmd:d} {p.level:d} {p.disabled_by}\n" for p in disabled]
    return "".join(lines) + "".join(f"{u}\n" for u in unknown) + f"{END_MARKER}\n"
