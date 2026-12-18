"""The extra descriptions submenu of redit and oedit, as libs/dbat/src/olc/extra_desc.cpp: one description of a list
at a time, its keywords and text, and on to the next. It edits the list of the owning editor's copy of the room or
object."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import MAX_MESSAGE_LENGTH, ContextHelp
from dbat.olc.editor import Editor, text_or_undefined
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.text_editor import TextSlot, smash_tilde
from dbat.structs import ExtraDescription
from dbat.util.stringutils import parse_int
lazy from dbat.net.session import GameSession

__all__ = ["ExtraDescStyle", "ExtraDescs"]


@dataclass(frozen=True, slots=True)
class ExtraDescStyle:
    """How one editor's submenu reads and behaves: each had its own"""

    show: Callable[[GameSession, ExtraDescription, bool], None]
    keyword_prompt: str
    description_prompt: str
    says_unfinished: bool  # going on from an unfinished description says why it can't, rather than nothing
    others_leave: bool  # a number not on the menu leaves it, as 0 does, rather than showing it again
    contexts: tuple[ContextHelp | None, ContextHelp | None, ContextHelp | None]  # the context help for each mode


class ExtraDescs:
    """The submenu: opened on a list, it asks its owner's questions until the builder leaves it, then calls then()."""

    def __init__(self, owner: Editor, how: ExtraDescStyle) -> None:
        self.owner = owner
        self.how = how
        self.list: list[ExtraDescription] = []
        self.editing = ExtraDescription()
        self.then: Callable[[], None] = lambda: None

    def open(self, descs: list[ExtraDescription], then: Callable[[], None]) -> None:
        """Opens the submenu on the first description of the list, making one if there is none."""
        self.list = descs
        self.then = then
        if not descs:
            descs.append(ExtraDescription())
        self.editing = descs[0]
        self.menu()

    def following(self) -> ExtraDescription | None:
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
                        following = ExtraDescription()
                        self.list.append(following)
                    self.editing = following
                elif self.how.says_unfinished:
                    e.send("You can't edit the next extra description without completing this one.\r\n")
                self.menu()
            case _ if self.how.others_leave:  # as 0 does
                if not self.finished():
                    self.list[:] = [x for x in self.list if x is not self.editing]
                self.then()
            case _:
                self.menu()

    def set_keyword(self, line: str) -> None:
        self.editing.keyword = text_or_undefined(smash_tilde(line))
        self.menu()
