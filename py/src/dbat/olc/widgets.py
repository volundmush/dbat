"""The questions several editors ask the same way (PORT_HISTORY.md §8.16): a menu of flags to toggle by number, and a
menu to choose one of by number, each laid out in columns by list_columns(). Each takes its texts, so every
editor's output stays as it was."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from dbat.consts import RUNTIME_ROOM_FLAGS, ContextHelp, RoomFlag
from dbat.olc.editor import Editor
from dbat.util.stringutils import parse_int

__all__ = ["ChoiceMenu", "FlagMenu", "list_columns"]


def list_columns(e: Editor, names: Sequence[str | None], count: int, first: int, gap: str, columns: int) -> None:
    """A numbered menu of names, `columns` to a line: "@g%2d@n) %-20.20s" then gap after each name. Numbering starts at
    first; a name of None isn't offered (its number is skipped)."""
    shown = 0
    for i in range(min(count, len(names))):
        if (name := names[i]) is None:
            continue
        shown += 1
        e.send(f"@g{i + first:>2}@n) {name:<20.20}{gap}{'\r\n' if not shown % columns else ''}")


def room_flag_names() -> list[str | None]:
    """The room flags a FlagMenu offers: all but those only the game sets in play (RUNTIME_ROOM_FLAGS), by number."""
    return [None if (f := RoomFlag.from_bit(i)) is not None and f in RUNTIME_ROOM_FLAGS else name
            for i, name in enumerate(RoomFlag.labels())]  # fmt: skip


@dataclass(slots=True)
class FlagMenu:
    """Flags listed in columns, a number toggling one (toggle(n), n from 1), until 0 (then()); a number off the list
    gets `invalid` and the menu again."""

    editor: Editor
    names: Sequence[str | None]  # None: a number not offered
    count: int
    columns: int
    footer: Callable[[], str]  # after the list: the flags set, and the prompt
    toggle: Callable[[int], None]
    then: Callable[[], None]
    invalid: str | None  # None: every number but 0 goes to toggle, which says what it makes of one off the list
    help: ContextHelp | None = None
    gap: str = ""
    clears: bool = True

    def show(self) -> None:
        e = self.editor
        if self.clears:
            e.clear_screen()
        list_columns(e, self.names, self.count, 1, self.gap, self.columns)
        e.send(self.footer())
        e.ask(self.answer, help=self.help)

    def answer(self, line: str) -> None:
        n = parse_int(line)
        if self.invalid is not None and (n < 0 or n > self.count):
            self.editor.send(self.invalid)
            self.show()
        elif n == 0:
            self.then()
        else:
            self.toggle(n)
            self.show()


@dataclass(slots=True)
class ChoiceMenu:
    """One of a list, chosen by number: choose(n) takes it and says whether it would (then then()); one it won't
    gets `invalid` and the menu again."""

    editor: Editor
    names: Sequence[str]
    count: int
    columns: int
    prompt: str
    choose: Callable[[int], bool]
    then: Callable[[], None]
    invalid: str
    help: ContextHelp | None = None
    first: int = 0
    gap: str = ""

    def show(self) -> None:
        e = self.editor
        e.clear_screen()
        list_columns(e, self.names, self.count, self.first, self.gap, self.columns)
        e.send(self.prompt)
        e.ask(self.answer, help=self.help)

    def answer(self, line: str) -> None:
        if self.choose(parse_int(line)):
            self.then()
        else:
            self.editor.send(self.invalid)
            self.show()
