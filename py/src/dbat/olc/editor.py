"""The OLC's editors (PORT_HISTORY.md §8.16): an editor holds the connection it edits for, and keeps what the next line
typed goes to as a handler, asked for with ask(), with the context help for that question beside it:

    def main_choice(self, line: str) -> None:
        if line[:1] == "1":
            self.ask(self.set_name, "Enter action name: ")

So an editor has no numbered states: each question is the method that takes its answer. The text editor works the
same way: edit_text() opens it, and calls back when it closes. The connection holds its editor (d.olc), and d.parse()
gives it every line typed in an editor's state (parse())."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import AdminLevel, ConnectionState, ContextHelp, LogLevel, PlayerFlag, PrefFlag, StringAdd
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.location import NOWHERE, Location
from dbat.net.messages import act
from dbat.olc.text_editor import TextEditor, TextSlot
from dbat.structs import GameWorld
from dbat.systems.shop import npc_msg_format_problem
from dbat.util.asserts import nn
from dbat.util.log import mudlog
from dbat.vnum import raw_or_none, zone_vnum
lazy from dbat.net.session import GameSession
lazy from dbat.storage import history

__all__ = ["Answer", "Editor", "clear_screen", "minus_without_digit", "text_or_undefined", "wiznet_text", "yes_or_no"]

type Answer = Callable[[str], None]  # what takes the next line typed


def clear_screen(d: GameSession) -> None:
    """The builder's screen cleared, if they asked for that (only player characters use OLC anyway)."""
    if has_flag(nn(d.character), PrefFlag.CLS):
        d.clear_screen()


def text_or_undefined(text: str) -> str:
    """A text the builder left empty, as the files keep it"""
    return text if text else "undefined"


def wiznet_text(line: str) -> str:
    """What the main menu's "z" key sends to wiznet: the line, without the "z " (or "Z ") it starts with"""
    return line[2:] if line[:2] in ("z ", "Z ") else line


def yes_or_no(line: str) -> bool | None:
    """An answer to a yes-or-no question ("Do you wish to save your changes?"): y or n in either case, or neither"""
    c = line[:1]
    if c in ("y", "Y"):
        return True
    if c in ("n", "N"):
        return False
    return None


def minus_without_digit(line: str) -> bool:
    """What sedit's and gedit's number fields refuse ("Field must be numerical"): a minus sign with no digit after it.
    Anything else is read as atoi() reads it."""
    return line.startswith("-") and not (len(line) > 1 and "0" <= line[1] <= "9")


class Editor:
    """An editor, for one connection: asks questions and takes their answers. A subclass logs its builder leaving
    (log_leave()), and frees what it holds when it goes (release())."""

    def __init__(self, d: GameSession) -> None:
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

    def who(self) -> str:
        """Whom a change it saves is recorded as (storage/history.py)."""
        return history.who(self.ch)

    def send(self, text: str) -> None:
        """Text to the builder."""
        self.d.send(text)

    def clear_screen(self) -> None:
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

    def read_room(self, line: str) -> Location | None:
        """The place typed, NOWHERE for -1 (or any negative number); or None, having asked again, if it isn't there."""
        word = line.strip()
        there = NOWHERE if word[:1] == "-" and word[1:].isdigit() else self.world.find_location(word)
        if there is None:
            self.send("That room does not exist, try again : ")
        return there

    def npc_message(self, message: str, text: str, allow_int: bool) -> str:
        """A builder's shopkeeper or guildmaster message, "%s " put before it if it doesn't start with a code; or,
        saying why it won't do, the old one."""
        wanted = text if text.startswith("%") else f"%s {text}"
        problem = npc_msg_format_problem(wanted, allow_int)
        if problem is not None:
            price = ", may then use one %d for the price" if allow_int else ""
            self.send(
                f"Invalid message: {problem}. It starts with %s, the customer's name (added if you leave it "
                f"off){price}, "
                "and can have no other % codes.\r\n"
            )
            return message
        return wanted

    def edit_text(self, slot: TextSlot, limit: int, done: Callable[[StringAdd], None],
                  help: ContextHelp | None = None, writing: bool = True) -> None:  # fmt: skip
        """The text editor opened on slot, up to limit; done is told how it was closed. (writing: the builder is
        flagged as writing while it is open.)"""
        TextEditor.open(self.d, slot, limit, restores=True, done=done, writing=writing)
        self._answer = None
        self._help = help

    def attach(self, who: str = "") -> None:
        """The editor made the connection's, as it is about to open: one it still has is freed, and logged as `who`
        noticing it unless who is empty."""
        d = self.d
        if d.olc is not None and who:
            text = f"SYSERR: {who}: Player already had olc structure."
            mudlog(self.world, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, text)
        if isinstance(d.olc, Editor):
            d.olc.release()
        d.olc = self

    def open(self, state: ConnectionState) -> None:
        """The editor is open: the connection goes into its state, the room sees the builder start, and the builder is
        writing."""
        self.d.state = state
        act("$n starts using OLC.", self.d.character)
        set_flag(self.ch, PlayerFlag.WRITING, True)

    def leave(self) -> None:
        """The builder leaves the editor, back to playing, and the editor goes."""
        d = self.d
        if d.character is not None:
            set_flag(d.character, PlayerFlag.WRITING, False)
            act("$n stops using OLC.", d.character)
            self.log_leave()
            d.state = ConnectionState.PLAYING
        d.olc = None
        self.release()

    def log_leave(self) -> None:
        """Logs the builder leaving ("OLC: ... stops editing ...")."""
        raise NotImplementedError

    def log_stops_editing(self, zone: zone_vnum | None) -> None:
        """The "OLC: ... stops editing zone ..." line most editors log when the builder leaves them"""
        ch = self.ch
        text = (
            f"OLC: {ch.display_name()} stops editing zone {raw_or_none(zone)} allowed zone {raw_or_none(ch.olc_zone)}"
        )
        mudlog(self.world, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, text)

    def log_starts_editing(self, what: str, level: LogLevel = LogLevel.BRIEF) -> None:
        """The "OLC: ... starts editing mob 305." line a prototype's editor logs: it belongs to no zone."""
        mudlog(self.world, level, AdminLevel.IMMORTAL, True,
               f"OLC: {self.ch.display_name()} starts editing {what}.")  # fmt: skip

    def log_stops_editing_prototype(self, what: str) -> None:
        """The "OLC: ... stops editing mob 305." line a prototype's editor logs when the builder leaves it."""
        mudlog(self.world, LogLevel.BRIEF, AdminLevel.IMMORTAL, True,
               f"OLC: {self.ch.display_name()} stops editing {what}.")  # fmt: skip

    def release(self) -> None:
        """The editor is going: what it holds is freed."""

    def parse(self, line: str) -> None:
        """A line typed at the editor, its leading spaces gone: the answer to what it asked."""
        if self._answer is not None:
            self._answer(line)

    @property
    def context_help(self) -> ContextHelp | None:
        """The context help for what the editor is asking now, or None."""
        return self._help
