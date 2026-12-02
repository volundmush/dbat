"""The commands that are still functions (K1 of PYTHON_PORT.md §8.10): a Command class for each, made from the old
table (dbat.commands.command.CMD_INFO), which calls the function with its old cmd number and subcmd. Each stage that
turns commands into real classes takes theirs out of here: a name a real class claims is skipped."""

from __future__ import annotations

from functools import cache
from typing import TYPE_CHECKING, ClassVar

from dbat.commands.base import Command, Match, Name
from dbat.consts import SCMD_QUIT, SCMD_SHUTDOWN

if TYPE_CHECKING:
    from dbat.structs import command_info

__all__ = ["LegacyCommand", "class_of", "disable_key", "fill", "name_of", "old_subcmd"]

# The priorities that keep every abbreviation picking what the old table's order picked (K0), for the commands that
# are still functions: by family, in tens, the cardinal directions and nomusic nudged up 5 within theirs. Names not
# here are 0. A command that becomes a class takes its priority with it.
# fmt: off
PRIORITY: dict[str, int] = {
    "north": 105, "east": 105, "south": 105, "west": 105, "up": 105, "down": 105,
    "northwest": 100, "nw": 100, "northeast": 100, "ne": 100, "southeast": 100, "se": 100, "southwest": 100, "sw":
    100, "inside": 100, "outside": 100,
    "cancel": 30, "radar": 30, "refuel": 30,
    "combine": 20, "compare": 20, "gain": 20, "genkidama": 20, "group": 20, "hindex": 20, "snet": 20, "teach": 20,
    "tell": 20, "wield": 20, "wiznet": 20, ";": 20, "zanzoken": 20, "zen": 20,
    "nomusic": 15,
    "absorb": 10, "at": 10, "aedit": 10, "afk": 10, "attack": 10, "auction": 10, "autogold": 10, "autoloot": 10,
    "autosplit": 10, "bakuhatsuha": 10, "break": 10, "brief": 10, "build": 10, "buildwalk": 10, "carry": 10,
    "carve": 10, "cedit": 10, "close": 10, "clsolc": 10, "compact": 10, "create": 10, "date": 10, "fill": 10,
    "gedit": 10, "glist": 10, "goto": 10, "grab": 10, "headbutt": 10, "heal": 10, "health": 10, "hedit": 10, "hide":
    10, "hints": 10, "hold": 10, "holylight": 10, "hsedit": 10, "ihealth": 10, "instant": 10, "instruct": 10,
    "light": 10, "links": 10, "lkeep": 10, "lock": 10, "majinize": 10, "masenko": 10, "medit": 10, "meditate": 10,
    "mlist": 10, "nocompress": 10, "noeq": 10, "nolin": 10, "noooc": 10, "nogive": 10, "nograts": 10, "nohassle":
    10, "nomail": 10, "nonewbie": 10, "noparry": 10, "norepeat": 10, "noshout": 10, "nosummon": 10, "notell": 10,
    "nowiz": 10, "open": 10, "olc": 10, "olist": 10, "oedit": 10, "pack": 10, "pick": 10, "poofin": 10, "poofout":
    10, "pose": 10, "pour": 10, "program": 10, "recall": 10, "recharge": 10, "renzokou": 10, "redit": 10, "rlist":
    10, "roomflags": 10, "say": 10, "'": 10, "sell": 10, "sedit": 10, "slam": 10, "slist": 10, "slowns": 10,
    "sneak": 10, "spiral": 10, "stand": 10, "teleport": 10, "test": 10, "title": 10, "trackthru": 10, "train": 10,
    "tribeam": 10, "trigedit": 10, "tsuihidan": 10, "unlock": 10, "uptime": 10, "value": 10, "vieworder": 10,
    "whohide": 10, "zedit": 10, "zlist": 10, "tlist": 10, "masound": 10, "mforce": 10, "mremember": 10,
}
# fmt: on

# A class's key, when it isn't the first of its names in the old table
_KEYS = {"i": "inventory", "'": "say", ":": "emote", ";": "wiznet", "qui": "quit", "shutdow": "shutdown",
         "rclone": "rcopy", "prompt": "display", "cls": "clear", "take": "get", "gtell": "gsay", "wizlist": "immlist",
         "speak": "languages", "stone": "spit"}  # fmt: skip


class LegacyCommand(Command):
    """A command that is still a function: runs it as the old table did, with the row of the name it was matched
    by (its function and subcmd), and the Match as its cmd."""

    rows: ClassVar[dict[str, command_info]] = {}

    def execute(self) -> None:
        row = self.rows[self.name]
        row.command_pointer(self.g, self.ch, self.args, self.match, row.subcmd)  # type: ignore[misc]


def name_of(cmd: Match | None) -> str:
    """The name a command function was picked by; "RESERVED", the old table's first row, when code ran it."""
    return cmd.name if cmd else "RESERVED"


@cache
def _old_row(name: str) -> command_info | None:
    from dbat.commands.command import CMD_INFO

    return next((r for r in CMD_INFO[1:-1] if r.command == name), None)


def disable_key(name: str) -> tuple[object, int]:
    """What disabling a command by this name turns off: every name whose old row had the same function and subcmd
    (so disabling grab turns off hold, and quit not qui). The socials have none of their own."""
    row = _old_row(name)
    return (row.command_pointer, row.subcmd) if row is not None else (None, -1)


def old_subcmd(name: str) -> int:
    """The subcmd column disabled.cmds writes for a command."""
    row = _old_row(name)
    return row.subcmd if row is not None else 0


@cache
def class_of(function: str, subcmd: int) -> type[Command] | None:
    """The class a command function became, for the callers that still name the function (acmd("do_help")): the
    one with the name of the old row that had that function and subcmd."""
    from dbat.commands.base import all_commands
    from dbat.commands.command import CMD_INFO

    row = next(
        (r for r in CMD_INFO[1:-1] if getattr(r.command_pointer, "__name__", "") == function and r.subcmd == subcmd),
        None,
    )
    if row is None:
        return None
    return next((cls for cls in all_commands() if any(n.text == row.command for n in cls.name_list())), None)


def _class_name(key: str) -> str:
    return "Cmd" + key.capitalize()


def fill(registry: list[type[Command]]) -> None:
    """Makes a LegacyCommand for every row of the old table whose name no real class claims."""
    from dbat.commands.command import CMD_INFO

    claimed = {n.text for cls in registry for n in cls.name_list()}
    groups: dict[tuple[object, ...], list[command_info]] = {}
    for row in CMD_INFO[1:-1]:  # not RESERVED or the end marker
        if row.command in claimed:
            continue
        fn = row.command_pointer
        # one class per function and subcmd, except do_not_here's commands, and where the limits differ
        group: tuple[object, ...] = (fn, row.subcmd, row.minimum_position, row.minimum_level, row.minimum_admlevel)
        if getattr(fn, "__name__", "") == "do_not_here":
            group += (row.command,)
        if row.command == "qui":
            group = (fn, SCMD_QUIT, row.minimum_position, row.minimum_level, row.minimum_admlevel)
        elif row.command == "shutdow":
            group = (fn, SCMD_SHUTDOWN, row.minimum_position, row.minimum_level, row.minimum_admlevel)
        groups.setdefault(group, []).append(row)
    for rows in groups.values():
        names = [r.command for r in rows]
        key = _KEYS.get(names[0], names[0])
        ordered = [next(r for r in rows if r.command == key), *(r for r in rows if r.command != key)]
        priorities = {PRIORITY.get(r.command, 0) for r in ordered}
        assert len(priorities) == 1, names
        first = ordered[0]
        type(
            _class_name(key),
            (LegacyCommand,),
            {
                "__module__": __name__,
                "names": tuple(Name(r.command, r.sort_as if r.sort_as != r.command else "") for r in ordered),
                "priority": priorities.pop(),
                "min_position": first.minimum_position,
                "min_level": first.minimum_level,
                "min_admin": first.minimum_admlevel,
                "rows": {r.command: r for r in ordered},
            },
        )
