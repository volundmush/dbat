"""Disabled commands, disabled.cmds, as libs/dbat/src/db/disabled.cpp: so far loading them."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.base import Entry
from dbat.consts import AdminLevel, LogLevel
from dbat.entities import Character
from dbat.structs import DisabledCommand, GameWorld
from dbat.util.args import skip_spaces
from dbat.util.asserts import nn
from dbat.util.log import mudlog
lazy from dbat.storage.etc import save_disabled

__all__ = ["check_disabled", "do_disable"]


def check_disabled(g: GameWorld, command: Entry) -> bool:
    """Whether the command is disabled, by whichever of its names. (A social never is.)"""
    return any(nn(p.command).command is command.command for p in g.disabled)


def do_disable(ch: Character, argument: str) -> None:
    g = ch.world
    if ch.is_npc():
        ch.send("Monsters can't disable commands, silly.\r\n")
        return

    text = skip_spaces(argument)
    if not text:  # Nothing specified. Show disabled commands.
        if not g.disabled:  # Any disabled at all ?
            ch.send("There are no disabled commands.\r\n")
        else:
            ch.send("Commands that are currently disabled:\r\n\r\n Command       Disabled by     Level\r\n-----------   --------------  -------\r\n")  # fmt: skip
            for p in g.disabled:
                ch.send(f" {nn(p.command).name:<12}   {p.disabled_by:<12}    {p.level:>3}\r\n")
        return

    # command given - first check if it is one of the disabled commands
    p = next((p for p in g.disabled if nn(p.command).name.startswith(text)), None)

    if p is not None:  # this command is disabled
        # Was it disabled by a higher level imm?
        if ch.admlevel < p.level:
            ch.send("This command was disabled by a higher power.\r\n")
            return
        g.disabled.remove(p)
        ch.send(f"Command '{nn(p.command).name}' enabled.\r\n")
        mudlog(
            g,
            LogLevel.BRIEF,
            AdminLevel.IMMORTAL,
            True,
            f"(GC) {ch.display_name()} has enabled the command '{nn(p.command).name}'.",
        )
        save_disabled(g)  # save to disk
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
    p = DisabledCommand()
    p.command = found.entry
    p.disabled_by = ch.display_name()  # save name of disabler
    p.level = ch.admlevel  # save level of disabler
    g.disabled.insert(0, p)
    ch.send(f"Command '{found.name}' disabled.\r\n")
    mudlog(
        g,
        LogLevel.BRIEF,
        AdminLevel.IMMORTAL,
        True,
        f"(GC) {ch.display_name()} has disabled the command '{found.name}'.",
    )
    save_disabled(g)  # save to disk
