"""The OLC's editors (PYTHON_PORT.md §8.16): an editor holds the connection it edits for, and keeps what the next line
typed goes to as a handler, asked for with ask(), with the context help for that question beside it:

    def main_choice(self, line: str) -> None:
        if line[:1] == "1":
            self.ask(self.set_name, "Enter action name: ")

So an editor has no numbered states: each question is the method that takes its answer. The text editor works the
same way: edit_text() opens it, and calls back when it closes. The connection holds its editor (d.olc), and nanny()
gives it every line typed in an editor's state (parse())."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import AdminLevel, ConnectionState, ContextHelp, LogLevel, PlayerFlag, PrefFlag, StringAdd, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.olc.text_editor import TextEditor, TextSlot
from dbat.structs import GameWorld
from dbat.systems.shop import npc_msg_format_problem
from dbat.util.asserts import nn
from dbat.util.formatting import Formattable, str_format
from dbat.util.log import mudlog
from dbat.vnum import raw_or_none, zone_vnum
lazy from dbat.net.session import GameSession

__all__ = ["Answer", "Editor", "clear_screen", "minus_without_digit", "text_or_undefined", "wiznet_text", "yes_or_no"]

type Answer = Callable[[str], None]  # what takes the next line typed


def clear_screen(d: GameSession) -> None:
    """The builder's screen cleared, if they asked for that (only player characters use OLC anyway)."""
    if has_flag(nn(d.character), PrefFlag.CLS):
        write_to_output(d, "\x1b[H\x1b[J")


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

    def send(self, fmt: str, *args: Formattable) -> None:
        """Text to the builder, formatted as str_format() formats it if there are args."""
        write_to_output(self.d, str_format(fmt, *args) if args else fmt)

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

    def npc_message(self, message: str, text: str, allow_int: bool) -> str:
        """A builder's shopkeeper or guildmaster message, "%s " put before it if it doesn't start with a code; or,
        saying why it won't do, the old one."""
        wanted = text if text.startswith("%") else str_format("%s {}", text)
        problem = npc_msg_format_problem(wanted, allow_int)
        if problem is not None:
            price = ", may then use one %d for the price" if allow_int else ""
            self.send(
                "Invalid message: {}. It starts with %s, the customer's name (added if you leave it off){}, "
                "and can have no other % codes.\r\n",
                problem,
                price,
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
            text = "SYSERR: {}: Player already had olc structure."
            mudlog(self.world, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, text, who)
        if isinstance(d.olc, Editor):
            d.olc.release()
        d.olc = self

    def open(self, state: ConnectionState) -> None:
        """The editor is open: the connection goes into its state, the room sees the builder start, and the builder is
        writing."""
        self.d.connected = state
        act("$n starts using OLC.", True, self.d.character, None, None, act_target(act_to.room))
        set_flag(self.ch, PlayerFlag.WRITING, True)

    def leave(self) -> None:
        """The builder leaves the editor, back to playing, and the editor goes."""
        d = self.d
        if d.character is not None:
            set_flag(d.character, PlayerFlag.WRITING, False)
            act("$n stops using OLC.", True, d.character, None, None, act_target(act_to.room))
            self.log_leave()
            d.connected = ConnectionState.PLAYING
        d.olc = None
        self.release()

    def log_leave(self) -> None:
        """Logs the builder leaving ("OLC: ... stops editing ...")."""
        raise NotImplementedError

    def log_stops_editing(self, zone: zone_vnum | None) -> None:
        """The "OLC: ... stops editing zone ..." line most editors log when the builder leaves them"""
        ch = self.ch
        text = "OLC: {} stops editing zone {:d} allowed zone {:d}"
        mudlog(self.world, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, text, ch.display_name(), raw_or_none(zone),
               raw_or_none(ch.olc_zone))  # fmt: skip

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
