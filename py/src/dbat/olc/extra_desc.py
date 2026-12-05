"""The extra descriptions submenu of redit and oedit, as libs/dbat/src/olc/extra_desc.cpp: one description of a list
at a time, its keywords and text, and on to the next. It edits the list of the owning editor's copy of the room or
object."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import MAX_MESSAGE_LENGTH, ContextHelp
from dbat.net.output import write_to_output
from dbat.olc.editor import Editor
from dbat.olc.genolc import text_or_undefined
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.text_editor import TextEditor, TextSlot, smash_tilde
from dbat.structs import descriptor_data, extra_descr_data
from dbat.util.stringutils import parse_int

__all__ = ["ExtraDescs", "extra_desc_editor", "extra_desc_style"]

_MENU, _KEYWORD, _DESCRIPTION = 0, 1, 2


@dataclass(frozen=True, slots=True)
class extra_desc_style:
    """How one editor's submenu reads and behaves: each had its own"""

    show: Callable[[descriptor_data, extra_descr_data, bool], None]
    keyword_prompt: str
    description_prompt: str
    says_unfinished: bool  # going on from an unfinished description says why it can't, rather than nothing
    others_leave: bool  # a number not on the menu leaves it, as 0 does, rather than showing it again
    contexts: tuple[ContextHelp, ContextHelp, ContextHelp]  # the context help while asking for each mode


class extra_desc_editor:
    def __init__(self, how: extra_desc_style) -> None:
        self.how = how
        self.list: list[extra_descr_data] = []
        self.editing = extra_descr_data()
        self.asking = _MENU

    def open(self, d: descriptor_data, descs: list[extra_descr_data]) -> None:
        """Opens the submenu on the first description of the list, making one if there is none."""
        self.list = descs
        if not descs:
            descs.append(extra_descr_data())
        self.editing = descs[0]
        self._menu(d)

    def _next(self) -> extra_descr_data | None:
        i = next(i for i, e in enumerate(self.list) if e is self.editing)
        return self.list[i + 1] if i + 1 < len(self.list) else None

    def _menu(self, d: descriptor_data) -> None:
        self.how.show(d, self.editing, self._next() is not None)
        self.asking = _MENU

    def _finished(self) -> bool:
        return bool(self.editing.keyword) and bool(self.editing.description)

    def text_done(self, d: descriptor_data) -> None:
        """The text editor writing the description has closed."""
        self._menu(d)

    def help_context(self) -> ContextHelp:
        return self.how.contexts[self.asking]

    def parse(self, d: descriptor_data, line: str) -> bool:
        """A line typed at the submenu; False when the builder leaves it, for the owner's menu."""
        if self.asking == _KEYWORD:
            self.editing.keyword = text_or_undefined(smash_tilde(line))
            self._menu(d)
            return True

        n = parse_int(line)
        if n == 0:
            if not self._finished():  # unfinished: drop it
                self.list[:] = [e for e in self.list if e is not self.editing]
            return False
        if n == 1:
            self.asking = _KEYWORD
            write_to_output(d, self.how.keyword_prompt)
            return True
        if n == 2:
            self.asking = _DESCRIPTION
            send_editor_help(d)
            write_to_output(d, self.how.description_prompt)
            if self.editing.description:
                write_to_output(d, self.editing.description)
            TextEditor.open(d, TextSlot(self.editing, "description"), MAX_MESSAGE_LENGTH, restores=True)
            return True
        if n == 3:
            if self._finished():
                following = self._next()
                if following is None:
                    following = extra_descr_data()
                    self.list.append(following)
                self.editing = following
            elif self.how.says_unfinished:
                write_to_output(d, "You can't edit the next extra description without completing this one.\r\n")
            self._menu(d)
            return True
        if self.how.others_leave:  # quirk: and an unfinished description stays
            return False
        self._menu(d)
        return True


class ExtraDescs:
    """The submenu for an Editor (the old extra_desc_editor serves the editors not yet Editors): opened on a list, it
    asks its owner's questions until the builder leaves it, then calls then()."""

    def __init__(self, owner: Editor, how: extra_desc_style) -> None:
        self.owner = owner
        self.how = how
        self.list: list[extra_descr_data] = []
        self.editing = extra_descr_data()
        self.then: Callable[[], None] = lambda: None

    def open(self, descs: list[extra_descr_data], then: Callable[[], None]) -> None:
        """Opens the submenu on the first description of the list, making one if there is none."""
        self.list = descs
        self.then = then
        if not descs:
            descs.append(extra_descr_data())
        self.editing = descs[0]
        self.menu()

    def following(self) -> extra_descr_data | None:
        i = next(i for i, e in enumerate(self.list) if e is self.editing)
        return self.list[i + 1] if i + 1 < len(self.list) else None

    def finished(self) -> bool:
        return bool(self.editing.keyword) and bool(self.editing.description)

    def menu(self) -> None:
        self.how.show(self.owner.d, self.editing, self.following() is not None)
        self.owner.ask(self.choice, help=self.how.contexts[0])

    def choice(self, line: str) -> None:
        e = self.owner
        match parse_int(line):
            case 0:
                if not self.finished():  # unfinished: drop it
                    self.list[:] = [x for x in self.list if x is not self.editing]
                self.then()
            case 1:
                e.ask(self.set_keyword, self.how.keyword_prompt, self.how.contexts[1])
            case 2:
                send_editor_help(e.d)
                e.send(self.how.description_prompt)
                if self.editing.description:
                    e.send(self.editing.description)
                e.edit_text(TextSlot(self.editing, "description"), MAX_MESSAGE_LENGTH, lambda _: self.menu(),
                            self.how.contexts[2])  # fmt: skip
            case 3:
                if self.finished():
                    following = self.following()
                    if following is None:
                        following = extra_descr_data()
                        self.list.append(following)
                    self.editing = following
                elif self.how.says_unfinished:
                    e.send("You can't edit the next extra description without completing this one.\r\n")
                self.menu()
            case _ if self.how.others_leave:  # quirk: and an unfinished description stays
                self.then()
            case _:
                self.menu()

    def set_keyword(self, line: str) -> None:
        self.editing.keyword = text_or_undefined(smash_tilde(line))
        self.menu()
