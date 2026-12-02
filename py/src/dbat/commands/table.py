"""The command table (PYTHON_PORT.md §8.10): every command's names, in the order a typed word is matched against them,
then the socials. Made at boot and remade whole when aedit saves the socials; never changed in place.

A word picks the first entry whose name starts with it and whose level and admin level the character reaches.
The commands come sorted by priority (highest first), then by name; the socials follow, in their file's order."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING

from dbat.commands.base import Command, Entry, Match
from dbat.consts import ADMLVL_NONE

if TYPE_CHECKING:
    from dbat.entities import Character
    from dbat.structs import social_messg

__all__ = ["CommandTable", "Entry"]


class CommandTable:
    """The commands and the socials, in matching order."""

    __slots__ = ("_by_name", "entries", "legacy_index")

    def __init__(
        self,
        commands: Iterable[type[Command]],
        socials: Sequence[social_messg] = (),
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
                Entry(s.command, s.sort_as, social, s.min_char_position, s.min_level_char, ADMLVL_NONE, s)
                for s in socials
            ]
        self.entries: tuple[Entry, ...] = tuple(entries)
        self._by_name: dict[str, Entry] = {}
        for e in self.entries:
            self._by_name.setdefault(e.name, e)
        # each name's place in g.complete_cmd_info, for the commands that still take a number (K2 removes it)
        self.legacy_index: dict[str, int] = {}

    def find(self, ch: Character, word: str) -> Match | None:
        """The command the word names for ch, or None."""
        for e in self.entries:
            if e.name.startswith(word) and e.can_use(ch):
                return Match(e, word)
        return None

    def named(self, name: str) -> Entry | None:
        """The entry of exactly that name (a command's before a social's)."""
        return self._by_name.get(name)
