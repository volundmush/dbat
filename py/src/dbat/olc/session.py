"""The editors' sessions, as libs/dbat/src/olc/session.cpp (dbat/olc/session.hpp): what a connection in one of the
OLC states is editing (d.olc), and how that editor answers a line; nanny()'s way into them, and what opening and
leaving an editor share."""

from __future__ import annotations

from dbat.consts import ADMLVL_IMMORT, CON_PLAYING, LOG_BRF, PlayerFlag, act_to
from dbat.entities.accessors import char_get_olc_zone
from dbat.entities.character_utils import char_get_name
from dbat.entities.flags import set_flag
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, descriptor_data, zone_vnum
from dbat.util.asserts import nn
from dbat.util.log import mudlog
from dbat.vnum import raw_or_none

__all__ = ["begin_editing", "leave_olc", "log_stops_editing", "minus_without_digit", "olc_parse", "olc_session",
           "open_session", "yes_or_no"]  # fmt: skip


class olc_session:
    """An editor's session. Each editor is a session of its own kind, in its file."""

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        """A line typed at the editor, its leading spaces gone. The editor may end the session."""
        raise NotImplementedError

    def text_done(self, g: GameWorld, d: descriptor_data, action: int) -> None:
        """The text editor this editor opened has been closed: action is STRINGADD_SAVE or STRINGADD_ABORT."""

    def help_context(self, d: descriptor_data) -> int | None:
        """The context help (a CONTEXT_* number) for what the editor is asking now, or None."""
        return None

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        """Logs the builder leaving the editor ("OLC: ... stops editing ...")."""
        raise NotImplementedError

    def release(self, g: GameWorld) -> None:
        """The session is going (the C++'s destructor): what it holds is freed."""


def open_session(g: GameWorld, d: descriptor_data, session: olc_session, who: str) -> None:
    """Gives d its session for an editor about to open; one it still has is freed, and logged as `who` noticing it
    unless who is empty."""
    if d.olc is not None and who:
        mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "SYSERR: {}: Player already had olc structure.", who)
    if isinstance(d.olc, olc_session):
        d.olc.release(g)
    d.olc = session


def begin_editing(g: GameWorld, d: descriptor_data, state: int) -> None:
    """The editor is open: d goes into its state, the room sees the builder start, and the builder is writing."""
    d.connected = state
    act(g, "$n starts using OLC.", True, d.character, None, None, act_target(act_to.room))
    set_flag(nn(d.character), PlayerFlag.WRITING, True)


def leave_olc(g: GameWorld, d: descriptor_data) -> None:
    """The builder leaves the editor, back to playing, and the session goes."""
    session = d.olc
    if session is None:
        return
    assert isinstance(session, olc_session)
    if d.character is not None:
        set_flag(d.character, PlayerFlag.WRITING, False)
        act(g, "$n stops using OLC.", True, d.character, None, None, act_target(act_to.room))
        session.log_leaving(g, d)
        d.connected = CON_PLAYING
    d.olc = None
    session.release(g)


def log_stops_editing(g: GameWorld, d: descriptor_data, zone: zone_vnum | None) -> None:
    """The "OLC: ... stops editing zone ..." line most editors log when the builder leaves them"""
    ch = nn(d.character)
    mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "OLC: {} stops editing zone {:d} allowed zone {:d}", char_get_name(ch),
           raw_or_none(zone), raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip


def olc_parse(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """nanny()'s handler for every editor's state: hands the line to the connection's session."""
    if isinstance(d.olc, olc_session):
        d.olc.parse(g, d, arg)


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
