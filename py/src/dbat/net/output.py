"""Queueing output and sending it, as libs/dbat/src/net/output.cpp. Buffer sizes count characters (PYTHON_PORT.md §0,
"Characters, not bytes"); a socket takes the text as UTF-8, and what it took is counted back in characters."""

from __future__ import annotations

from enum import Enum, auto

from dbat.consts import LARGE_BUFSIZE, MAX_SOCK_BUF, ConnectionState, PrefFlag
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.net.colour import Colourized, colourize
from dbat.net.platform import IoStatus, report_error
from dbat.net.session import OVERFLOW
from dbat.util.asserts import nn
from dbat.util.encoding import encode
lazy from dbat.net.session import GameSession
lazy from dbat.net.transport import Transport

__all__ = ["FlushResult", "colour_for", "flush_output", "send_coloured_now", "send_now"]


class FlushResult(Enum):
    SENT = auto()  # some or all of it was sent
    FULL = auto()  # the transport took nothing: it's full, so the rest waits
    LOST = auto()  # the client is gone, and the session was closed


def _color_on(ch: Character) -> bool:
    """COLOR_ON(): a player with the color preference."""
    ps = ch.player_specials
    return ps is not None and PrefFlag.COLOR in ps.pref


def _colourized(t: GameSession, text: str, maxlen: int) -> Colourized:
    ch = nn(t.character)
    choices = ch.player_specials.color_choices if ch.player_specials is not None else {}
    return colourize(t.world, text, _color_on(ch), choices, maxlen)


def colour_for(t: GameSession, text: str) -> tuple[str, int]:
    """text to be queued for t, its colour codes worked out if it has a character (as much as a whole output buffer
    holds, so one long text, help or a list, is never cut short here), and how long all of it would have been."""
    if t.character is None:
        return text[: LARGE_BUFSIZE - 1], len(text)
    coloured = _colourized(t, text[: LARGE_BUFSIZE - 1], LARGE_BUFSIZE)
    return coloured.text, coloured.wanted


def _chars_in(text: str, sent: int) -> int:
    """How many of text's characters the first sent bytes of its UTF-8 are (a character cut short counts as sent)."""
    total = 0
    for n, c in enumerate(text):
        if total >= sent:
            return n
        total += len(encode(c))
    return len(text)


def _packet(t: GameSession) -> str:
    """What's queued for t, the overflow notice if it overflowed, a blank line for a player who isn't in compact mode,
    and the prompt; after a \\r\\n, sent only if it interrupts the last prompt. (GARBAGE_SPACE in MAX_SOCK_BUF
    leaves room for what goes around the output.)"""
    from dbat.net.prompt import make_prompt

    packet = "\r\n" + t.output.text
    if t.output.room() == 0:
        packet += OVERFLOW
    ch = t.character
    if t.state == ConnectionState.PLAYING and ch is not None and not ch.is_npc() and not has_flag(ch, PrefFlag.COMPACT):
        packet += "\r\n"
    packet += make_prompt(t)
    if t.state == ConnectionState.PLAYING:
        packet = _colourized(t, packet, MAX_SOCK_BUF).text
    return packet


def flush_output(t: GameSession) -> FlushResult:
    """Sends what's queued for t, with the prompt, as much as its transport takes; what it doesn't take goes first
    next time. A snooper is sent a copy of what the game said, in their own colours."""
    packet = _packet(t)
    unprompted = packet[2:]
    if t.has_prompt:  # it interrupts the last prompt
        t.has_prompt = False
        sent = send_now(t.transport, packet)
        if sent is not None:  # the "\r\n" isn't output (all or part of it sent, none of the output was)
            sent = max(0, sent - 2)
    else:
        sent = send_now(t.transport, unprompted)
    if sent is None:
        t.close()
        return FlushResult.LOST
    if sent == 0:
        return FlushResult.FULL

    if t.snoop_by is not None and t.output.said:
        said = "".join(t.output.said)
        t.snoop_by.send(f"\nvvvvvvvvvvvvv[Snoop]vvvvvvvvvvvvv\n{said}\n^^^^^^^^^^^^^[Snoop]^^^^^^^^^^^^^\n")
    t.output.said.clear()  # (what's still to be sent has been copied)
    if sent >= len(t.output.text):  # all the output was sent
        t.output.reset(t.world)
        # what's left of the overflow notice or prompt goes first next time (it fits: the prompt is never near the
        # small buffer's size)
        if sent < len(unprompted):
            t.output.text = unprompted[sent:]
    else:
        t.output.text = t.output.text[sent:]
    return FlushResult.SENT


def send_coloured_now(t: GameSession, text: str) -> bool:
    """GameSession.send_now(): text straight to t's transport, in colour if t's character has it on."""
    ch = t.character
    choices = ch.player_specials.color_choices if ch is not None and ch.player_specials is not None else {}
    coloured = colourize(t.world, text, ch is not None and _color_on(ch), choices, LARGE_BUFSIZE)
    return send_now(t.transport, coloured.text) is not None


def send_now(transport: Transport, text: str) -> int | None:
    """Sends text straight to the transport, past the output, until all of it is sent or the transport is full: how
    many characters it took, or None if the client is gone (the session is to be closed)."""
    data = encode(text)
    total = 0
    while total < len(data):
        sent = transport.send(data[total:])
        if sent.status == IoStatus.would_block:  # the system's buffer is full
            break
        if sent.status != IoStatus.done:
            report_error("SYSERR: Write to socket")
            return None
        total += sent.bytes
    return _chars_in(text, total)
