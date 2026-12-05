"""The OLC's editors (PYTHON_PORT.md §8.16): an editor holds the connection it edits for, and keeps what the next line
typed goes to as a handler, asked for with ask(), with the context help for that question beside it:

    def main_choice(self, line: str) -> None:
        if line[:1] == "1":
            self.ask(self.set_name, "Enter action name: ")

So an editor has no numbered states: each question is the method that takes its answer. The text editor works the
same way: edit_text() opens it, and calls back when it closes. Until every editor is one, an Editor is also an
olc_session, the old interface nanny() and the openers use."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import ConnectionState, ContextHelp, StringAdd
from dbat.entities import Character
from dbat.net.output import write_to_output
from dbat.olc.session import begin_editing, leave_olc, minus_without_digit, olc_session
from dbat.olc.text_editor import TextEditor, TextSlot
from dbat.structs import GameWorld, descriptor_data
from dbat.util.asserts import nn
from dbat.util.formatting import Formattable, str_format

__all__ = ["Answer", "Editor"]

type Answer = Callable[[str], None]  # what takes the next line typed


class Editor(olc_session):
    """An editor, for one connection: asks questions and takes their answers. A subclass logs its builder leaving
    (log_leave()), and opens with open()."""

    def __init__(self, d: descriptor_data) -> None:
        self.d = d
        self._answer: Answer | None = None
        self._help: ContextHelp | None = None

    @property
    def world(self) -> GameWorld:
        return self.d.world

    @property
    def ch(self) -> Character:
        """The builder"""
        return nn(self.d.character)

    def send(self, fmt: str, *args: Formattable) -> None:
        """Text to the builder, formatted as str_format() formats it if there are args."""
        write_to_output(self.d, str_format(fmt, *args) if args else fmt)

    def clear_screen(self) -> None:
        from dbat.olc.oasis import clear_screen

        clear_screen(self.d)

    def ask(self, answer: Answer, prompt: str = "", help: ContextHelp | None = None) -> None:
        """The prompt sent, and the next line given to answer; help is the context help while it is asked."""
        if prompt:
            self.send(prompt)
        self._answer = answer
        self._help = help

    def ask_number(self, answer: Answer, prompt: str = "", help: ContextHelp | None = None) -> None:
        """As ask(), for a number: a minus sign with no digit after it is refused, and asked again."""

        def checked(line: str) -> None:
            if minus_without_digit(line):
                self.send("Field must be numerical, try again : ")
                return
            answer(line)

        self.ask(checked, prompt, help)

    def edit_text(self, slot: TextSlot, limit: int, done: Callable[[StringAdd], None],
                  help: ContextHelp | None = None, writing: bool = True) -> None:  # fmt: skip
        """The text editor opened on slot, up to limit; done is told how it was closed. (writing: the builder is
        flagged as writing while it is open.)"""
        TextEditor.open(self.d, slot, limit, restores=True, done=done, writing=writing)
        self._answer = None
        self._help = help

    def open(self, state: ConnectionState) -> None:
        """The editor is open: the connection goes into its state, and the room sees the builder start."""
        begin_editing(self.d, state)

    def leave(self) -> None:
        """The builder leaves the editor, back to playing."""
        leave_olc(self.d)

    def log_leave(self) -> None:
        """Logs the builder leaving ("OLC: ... stops editing ...")."""
        raise NotImplementedError

    # ---- the olc_session interface, until every editor is an Editor ----

    def parse(self, d: descriptor_data, line: str) -> None:
        if self._answer is not None:
            self._answer(line)

    def help_context(self, d: descriptor_data) -> ContextHelp | None:
        return self._help

    def log_leaving(self, d: descriptor_data) -> None:
        self.log_leave()
