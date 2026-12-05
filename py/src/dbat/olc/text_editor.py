"""The text editor, as libs/dbat/src/olc/modify.cpp's string_add() (PYTHON_PORT.md §8.16): a connection writing a text
(a room's description, a board post, a letter) has a TextEditor, which takes every line typed until "@", "/s" or "/a".
Lines are added to the text, and lines starting with "/" are the editor's commands (dbat.olc.improved_edit).

Whoever opens it says what happens when it closes: done(action) is called with how (STRINGADD_SAVE or _ABORT), the
text by then saved into the target, or, if the editor restores, put back as it was on an abort."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import PlayerFlag, StringAdd
from dbat.entities.flags import set_flag
from dbat.net.output import write_to_output
from dbat.olc.improved_edit import run_command
from dbat.structs import descriptor_data
from dbat.util.asserts import nn
from dbat.util.stringutils import delete_doubledollar

__all__ = ["TextEditor", "TextSlot", "smash_tilde"]


@dataclass(frozen=True, slots=True, eq=False)
class TextSlot:
    """The string the text editor writes into (the C++'s std::string *): owner's attribute attr."""

    owner: object
    attr: str

    def get(self) -> str:
        return getattr(self.owner, self.attr)

    def set(self, text: str) -> None:
        setattr(self.owner, self.attr, text)

    def is_(self, owner: object, attr: str) -> bool:
        """Is this slot owner's attr (the pointers compared)?"""
        return self.owner is owner and self.attr == attr


def smash_tilde(s: str) -> str:
    """Every ~ in s made a space: the world files end their texts with one"""
    return s.replace("~", " ")


class TextEditor:
    """A connection's text being written: what it is written into, how long it may be, and what is done at the end."""

    __slots__ = ("before", "d", "done", "limit", "restores", "target", "text")

    def __init__(self, d: descriptor_data, target: TextSlot, limit: int, restores: bool,
                 done: Callable[[StringAdd], None] | None) -> None:  # fmt: skip
        self.d = d
        self.target = target
        self.limit = limit
        self.text = target.get()  # what has been written: at first, what is there now
        self.before = target.get()  # put back on an abort, if the editor restores
        self.restores = restores
        self.done = done

    @classmethod
    def open(cls, d: descriptor_data, target: TextSlot, limit: int, *, restores: bool,
             done: Callable[[StringAdd], None] | None = None, writing: bool = True) -> TextEditor:  # fmt: skip
        """The editor started on d, writing into target, as a player who is writing (unless writing is False). With no
        done, the OLC session's text_done() is told (until every editor passes its own)."""
        if writing and d.character is not None and not d.character.is_npc():
            set_flag(d.character, PlayerFlag.WRITING, True)
        editor = cls(d, target, limit, restores, done)
        d.text_editor = editor
        return editor

    def send(self, text: str) -> None:
        write_to_output(self.d, text)

    def add_line(self, typed: str) -> None:
        """A line typed into the editor: text to add, an editor command, or "@" alone to end it"""
        line = smash_tilde(delete_doubledollar(typed)).replace("#", " ")  # a world file's records start with one

        action = StringAdd.SAVE if line == "@" else run_command(self, line)
        if action == StringAdd.ACTION:
            return

        if action != StringAdd.OK:
            pass  # nothing to add
        elif not self.text:
            if len(line) + 3 > self.limit:  # \r\n\0
                nn(self.d.character).send("String too long - Truncated.\r\n")
                self.text = line[: self.limit - 3] + "\r\n"
            else:
                self.text = line
        elif len(line) + len(self.text) + 3 > self.limit:  # \r\n\0
            nn(self.d.character).send("String too long.  Last line skipped.\r\n")
            action = StringAdd.ACTION  # No appending \r\n\0, but still let them save.
        else:
            self.text += line

        if action in (StringAdd.SAVE, StringAdd.ABORT):
            self.close(action)
        elif action != StringAdd.ACTION and len(self.text) + 3 <= self.limit:  # 3 = \r\n\0
            self.text += "\r\n"

    def close(self, action: StringAdd) -> None:
        """The text saved into the target (or, on an abort, put back if this editor restores), and the opener told."""
        d = self.d
        if action == StringAdd.ABORT:
            if self.restores:
                self.target.set(self.before)  # what was there before
                d.text_editor = None
        else:
            if not self.text:
                self.text = "Nothing.\r\n"
            self.target.set(self.text)  # the opener may read it from there
        if self.done is not None:
            self.done(action)
        else:
            from dbat.olc.session import olc_session

            if isinstance(d.olc, olc_session):
                d.olc.text_done(d, action)
        if d.text_editor is self:
            d.text_editor = None
        if d.character is not None and not d.character.is_npc():
            set_flag(d.character, PlayerFlag.MAILING, False)
            set_flag(d.character, PlayerFlag.WRITING, False)
