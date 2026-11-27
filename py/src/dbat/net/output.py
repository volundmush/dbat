"""Queueing output, as libs/dbat/src/net/output.cpp: so far what fills a connection's output buffer. (Sending it, with
the prompt, is networking, P6.) Buffer sizes count characters (PYTHON_PORT.md §0, "Characters, not bytes")."""

from __future__ import annotations

from dbat.consts import LARGE_BUFSIZE, SMALL_BUFSIZE, pref_flag
from dbat.net.colour import colourize
from dbat.structs import GameWorld, char_data, descriptor_data, output_buffer

__all__ = ["reset_output", "space", "write_to_output"]

text_overflow = "**OVERFLOW**\r\n"


def space(out: output_buffer) -> int:
    """What the buffer has room for: SMALL_BUFSIZE - 1 until a text doesn't fit, then LARGE_BUFSIZE - 1."""
    return (LARGE_BUFSIZE if out.large else SMALL_BUFSIZE) - 1 - len(out.text)


def _color_on(g: GameWorld, ch: char_data) -> bool:
    """COLOR_ON(): a player with the color preference."""
    ps = ch.player_specials
    return ps is not None and ps.pref.test(pref_flag.color)


def write_to_output(g: GameWorld, t: descriptor_data, text: str) -> int:
    """text added to t's output, colour codes worked out for its character; the room left."""
    out = t.out
    if space(out) == 0:  # if we're in the overflow state already, ignore this new output
        return 0

    # as much as a whole output buffer holds, so one long text (help, lists) is never cut short here; the rest is
    # marked lost below
    pending = text[: LARGE_BUFSIZE - 1]
    wantsize = len(text)

    if t.character is not None:
        ch = t.character
        choices = ch.player_specials.color_choices if ch.player_specials is not None else []
        coloured = colourize(g, pending, _color_on(g, ch), choices, LARGE_BUFSIZE)
        pending = coloured.text
        wantsize = coloured.wanted
    # If exceeding the size of the buffer, truncate it for the overflow message
    if wantsize >= LARGE_BUFSIZE:
        pending = pending[: min(len(pending), LARGE_BUFSIZE - 1 - len(text_overflow))] + text_overflow
    size = len(pending)

    # If the text is too big to fit into even a large buffer, truncate the new text to make it fit. (This will switch
    # to the overflow state automatically because there will be no space left.)
    if size + len(out.text) + 1 > LARGE_BUFSIZE:
        size = LARGE_BUFSIZE - len(out.text) - 1
        pending = pending[:size]
        if t.character is not None:
            t.character.overf = True
        g.buf_overflows += 1

    # If the text just barely fits, then it's switched to a large buffer instead (unless it already is the large
    # buffer: then it fills it, and we are in the overflow state).
    if not (space(out) > size or (out.large and space(out) == size)):
        g.buf_switches += 1
        out.large = True
        # the most connections that have had a large buffer at once (each kept the one it got from a pool)
        g.buf_large_in_use += 1
        g.buf_largecount = max(g.buf_largecount, g.buf_large_in_use)
    out.text += pending
    return space(out)


def reset_output(g: GameWorld, out: output_buffer) -> None:
    if out.large:
        g.buf_large_in_use -= 1
    out.large = False
    out.text = ""
