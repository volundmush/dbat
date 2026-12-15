"""What a game session says and hears through (PYTHON_PORT.md §8.23): its link to its client. The session
(net/session.py) has the game's side, its state, menus, commands and character, and gives its link the game's text with
the colour codes in it; a link has the client's, how text is shown and how what's typed comes.

TelnetLink (net/telnet_link.py) is a telnet client's: text made ANSI, the prompt put after it, and bytes cut into
lines, over a Transport (net/transport.py). MessageLink (net/message_link.py) is any other's: dbat.v1's messages."""

from __future__ import annotations

from collections.abc import Mapping
from enum import Enum, auto
from typing import Literal, Protocol

from dbat.consts import PrefFlag
lazy from dbat.net.session import GameSession

__all__ = ["FlushResult", "LeaveReason", "Link", "ReadResult", "colours_of", "copy_to_snooper"]

# Why a session is closed, for a client that is told (dbat.v1's bye)
type LeaveReason = Literal["quit", "refused", "flood", "slow", "shutdown", "restart"]


class FlushResult(Enum):
    SENT = auto()  # some or all of it was sent
    FULL = auto()  # the client took nothing: it's full, so the rest waits
    LOST = auto()  # the client is gone, and the session was closed


class ReadResult(Enum):
    LINES = auto()  # whole lines came, and were queued
    WAITING = auto()  # nothing whole yet
    LOST = auto()  # the session is to be closed: its client is gone, or it flooded


class Link(Protocol):
    """A link is given its session by each call that needs it: one is made, for a client that has come, before there
    is a session (and may be refused one)."""

    @property
    def handle(self) -> int | None:
        """The socket's descriptor, for the drivers and copyover; None if it has none of its own."""
        ...

    @property
    def pending(self) -> bool:
        """Whether there's anything queued to be sent."""
        ...

    def send(self, t: GameSession, text: str) -> int:
        """Queues the game's text: the room left (nothing is queued once it overflowed, and has none)."""
        ...

    def clear_screen(self, t: GameSession) -> None:
        """Clears the client's screen, in turn with what's queued."""
        ...

    def send_now(self, t: GameSession, text: str) -> bool:
        """Sends text past what's queued: False if the client is gone."""
        ...

    def flush(self, t: GameSession) -> FlushResult:
        """Sends what's queued, with the prompt; closes the session if its client is gone."""
        ...

    def send_rest(self, t: GameSession) -> None:
        """Sends what's queued as it is, with no prompt: the game is about to leave this process."""
        ...

    def read(self, t: GameSession) -> ReadResult:
        """Takes what the client has sent, and queues each line typed."""
        ...

    def refuse(self, why: str) -> None:
        """Tells a client that isn't to have a session why (if there's anything to say), and closes."""
        ...

    def close(self, t: GameSession, reason: LeaveReason) -> None:
        """Closes: nothing more is sent or comes, and what's queued is thrown away."""
        ...


def colours_of(t: GameSession) -> tuple[bool, Mapping[int, str]]:
    """Whether t's character wants colour, and the colours they chose for the @[num] codes."""
    ps = t.character.player_specials if t.character is not None else None
    return (False, {}) if ps is None else (PrefFlag.COLOR in ps.pref, ps.color_choices)


def copy_to_snooper(t: GameSession, said: str) -> None:
    """What the game said to t, for whoever is snooping it: with its colour codes, for their own link to show."""
    if t.snoop_by is not None:
        t.snoop_by.send(f"\nvvvvvvvvvvvvv[Snoop]vvvvvvvvvvvvv\n{said}\n^^^^^^^^^^^^^[Snoop]^^^^^^^^^^^^^\n")
