"""Commands as classes (PYTHON_PORT.md §8.10): Command, the names it answers to, and the Match that says how it was
picked.

Each command is a subclass of Command with `names`, found when commands.load() imports every module of the
dbat.commands package; abstract bases (which have no names of their own) aren't registered. Once loaded, the
commands are a fixed tuple, and the table (dbat.commands.table) is made from them.

    class CmdQuit(Command):
        names = ("quit", "qui")
        def execute(self) -> None: ...

A command runs as an instance: self.ch typed it, self.name is the name it was matched by, self.typed what they
typed, self.args the rest of the line, and self.match the Match (None when code ran it with run())."""

from __future__ import annotations

import importlib
import pkgutil
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, TypeIs

from dbat.consts import AdminLevel, Position
lazy from dbat.commands import cmdargs

if TYPE_CHECKING:
    from dbat.commands.cmdargs import Rejected
    from dbat.consts import FindFlag
    from dbat.entities import Character, Object
    from dbat.structs import GameWorld
    from dbat.systems.search import search_target
    from dbat.util.formatting import Formattable

__all__ = ["Command", "Entry", "Match", "Name", "all_commands", "cmd_is", "load"]


@dataclass(frozen=True, slots=True)
class Name:
    """One name a command answers to, and where the commands listing sorts it (its sort_as, which also gives
    speedwalking its letters for the directions)."""

    text: str
    sort_as: str = ""

    def sort_key(self) -> str:
        return self.sort_as or self.text


@dataclass(frozen=True, slots=True)
class Entry:
    """One name in the command table. A command's entry takes its limits from its class; a social's are its own, and
    its data is the social."""

    name: str
    sort_as: str
    command: type[Command]
    min_position: Position
    min_level: int
    min_admin: AdminLevel
    data: object = None

    def can_use(self, ch: Character) -> bool:
        if self.data is None:
            return self.command.can_use(ch)
        return ch.total_level() >= self.min_level and ch.admlevel >= self.min_admin


@dataclass(frozen=True, slots=True)
class Match:
    """How a command was picked: the table entry (which name, of which command) and what was typed."""

    entry: Entry
    typed: str

    @property
    def command(self) -> type[Command]:
        return self.entry.command

    @property
    def name(self) -> str:
        return self.entry.name

    @property
    def data(self) -> object:
        return self.entry.data


_REGISTRY: list[type[Command]] = []


class _Loaded:
    commands: tuple[type[Command], ...] | None = None


class Command:
    """A command. Subclasses set the class attributes and write execute()."""

    names: ClassVar[tuple[str | Name, ...]] = ()  # the first is the key
    priority: ClassVar[int] = 0  # higher is tried first; ties go by name. Steps of 10, so there's room between
    min_position: ClassVar[Position] = Position.DEAD
    min_level: ClassVar[int] = 0  # -1: the mob (DG) commands, which check for a mob themselves
    min_admin: ClassVar[AdminLevel] = AdminLevel.MORTAL

    __slots__ = ("args", "ch", "g", "match", "name", "typed")

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if cls.__dict__.get("names"):
            if _Loaded.commands is not None:
                raise RuntimeError(f"{cls.__qualname__}: the commands are already loaded")
            _REGISTRY.append(cls)

    @classmethod
    def key(cls) -> str:
        return cls.name_list()[0].text

    @classmethod
    def name_list(cls) -> tuple[Name, ...]:
        return tuple(n if isinstance(n, Name) else Name(n) for n in cls.names)

    @classmethod
    def can_use(cls, ch: Character) -> bool:
        """Whether ch's level and admin level reach the command: matching passes over those that don't."""
        return ch.total_level() >= cls.min_level and ch.admlevel >= cls.min_admin

    @classmethod
    def can_see(cls, ch: Character) -> bool:
        """Whether the commands listings show it to ch."""
        return cls.can_use(ch)

    @classmethod
    def run(cls, ch: Character, args: str = "", match: Match | None = None) -> None:
        """Runs the command's body for ch, as code calls a command: no triggers, specials or checks first."""
        command = cls(ch, args, match)
        command.parse()
        command.execute()

    def __init__(self, ch: Character, args: str, match: Match | None = None) -> None:
        self.ch = ch
        self.g: GameWorld = ch.world
        self.args = args
        self.match = match
        self.name = match.name if match is not None else self.key()
        self.typed = match.typed if match is not None else ""

    def parse(self) -> None:
        """Breaks self.args up, before execute(); most commands do it themselves."""

    def send(self, text: str, *args: Formattable) -> None:
        self.ch.send(text, *args)

    # What the arguments name, or a Rejected to pass to reject(): dbat.commands.cmdargs, for self.ch

    def find_carried(self, word: search_target, why: str) -> Object | Rejected:
        return cmdargs.find_carried(self.g, self.ch, word, why)

    def find_in_room(self, word: search_target, why: str) -> Object | Rejected:
        return cmdargs.find_in_room(self.g, self.ch, word, why)

    def find_inside(self, word: search_target, container: Object, why: str) -> Object | Rejected:
        return cmdargs.find_inside(self.g, self.ch, word, container, why)

    def find_char(self, word: search_target, where: FindFlag, why: str) -> Character | Rejected:
        return cmdargs.find_char(self.g, self.ch, word, where, why)

    def find_player(self, word: search_target, where: FindFlag, why: str) -> Character | Rejected:
        return cmdargs.find_player(self.g, self.ch, word, where, why)

    def reject(self, p: object) -> TypeIs[Rejected]:
        """Whether p is a Rejected, having sent its message."""
        return cmdargs.reject(p, self.g, self.ch)

    def execute(self) -> None:
        raise NotImplementedError(f"{type(self).__qualname__} has no execute()")


def cmd_is(match: Match | None, name: str) -> bool:
    """Whether the command was picked by that name (the C++'s CMD_IS()); never, when code ran it without a match."""
    return bool(match) and match.name == name  # type: ignore[union-attr]


def load() -> tuple[type[Command], ...]:
    """Every command: imports each module of dbat.commands (they register their classes), and fixes the list. Done
    once."""
    if _Loaded.commands is not None:
        return _Loaded.commands
    import dbat.commands as package

    for info in pkgutil.walk_packages(package.__path__, package.__name__ + "."):
        importlib.import_module(info.name)
    seen: dict[str, type[Command]] = {}
    for cls in _REGISTRY:
        for n in cls.name_list():
            other = seen.setdefault(n.text, cls)
            if other is not cls:
                raise RuntimeError(f"the name {n.text!r} is claimed by {other.__qualname__} and {cls.__qualname__}")
    _Loaded.commands = tuple(_REGISTRY)
    return _Loaded.commands


def all_commands() -> tuple[type[Command], ...]:
    return load()
