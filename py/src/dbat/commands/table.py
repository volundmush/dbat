"""The command table (PORT_HISTORY.md §8.10): every command's names, in the order a typed word is matched against them,
then the socials. Made at boot and remade whole when aedit saves the socials; never changed in place.

A word picks the first entry whose name starts with it and whose level and admin level the character reaches.
The commands come sorted by priority (highest first), then by name; the socials follow, in their file's order."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from functools import cache
from typing import TYPE_CHECKING

from dbat.commands.base import Command, Entry, Match, all_commands
from dbat.consts import AdminLevel

if TYPE_CHECKING:
    from dbat.entities import Character
    from dbat.structs import SocialMessages

__all__ = ["CommandTable", "Entry", "commands_table"]


class CommandTable:
    """The commands and the socials, in matching order."""

    __slots__ = ("_by_name", "entries", "listing")

    def __init__(
        self,
        commands: Iterable[type[Command]],
        socials: Sequence[SocialMessages] = (),
        social: type[Command] | None = None,
    ) -> None:
        entries = [
            Entry(n.text, n.sort_key(), cls, cls.min_position, cls.min_level, cls.min_admin)
            for cls in commands
            for n in cls.name_list()
        ]
        entries.sort(key=lambda e: (-e.command.priority, e.name))
        if social is not None:
            entries += [
                Entry(s.command, s.sort_as, social, s.min_char_position, s.min_level_char, AdminLevel.MORTAL, s)
                for s in socials
            ]
        self.entries: tuple[Entry, ...] = tuple(entries)
        self._by_name: dict[str, Entry] = {}
        for e in self.entries:
            self._by_name.setdefault(e.name, e)
        # the commands listing's order: by sort_as, ties in table order
        self.listing: tuple[Entry, ...] = tuple(sorted(self.entries, key=lambda e: e.sort_as))

    def find(self, ch: Character | None, word: str, *, socials: bool = True) -> Match | None:
        """The command the word names for ch, or None. Without ch, the first whose name starts with the word, whatever
        its limits."""
        for e in self.entries:
            if e.data is not None and not socials:
                break
            if e.name.startswith(word) and (ch is None or e.can_use(ch)):
                return Match(e, word)
        return None

    def match(self, name: str) -> Match | None:
        """A match for the entry of exactly that name, as code that runs a command by name makes one."""
        e = self._by_name.get(name)
        return Match(e, name) if e is not None else None

    def commands(self) -> Iterator[Entry]:
        """The commands' entries (not the socials'), in table order."""
        return (e for e in self.entries if e.data is None)

    def named(self, name: str) -> Entry | None:
        """The entry of exactly that name (a command's before a social's)."""
        return self._by_name.get(name)


@cache
def commands_table() -> CommandTable:
    """The commands alone, without the socials: for what doesn't have the game's table, or comes before it."""
    return CommandTable(all_commands())
