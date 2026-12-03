"""Queueing output and sending it, as libs/dbat/src/net/output.cpp. Buffer sizes count characters (PYTHON_PORT.md §0,
"Characters, not bytes"); a socket takes the text as UTF-8, and what it took is counted back in characters."""

from __future__ import annotations

from dbat.consts import LARGE_BUFSIZE, MAX_SOCK_BUF, SMALL_BUFSIZE, ConnectionState, PrefFlag
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.io.files import encode
from dbat.net.colour import colourize
from dbat.structs import GameWorld, descriptor_data, output_buffer
from dbat.util.formatting import str_format

__all__ = ["process_output", "reset_output", "space", "write_to_descriptor", "write_to_output"]

text_overflow = "**OVERFLOW**\r\n"


def space(out: output_buffer) -> int:
    """What the buffer has room for: SMALL_BUFSIZE - 1 until a text doesn't fit, then LARGE_BUFSIZE - 1."""
    return (LARGE_BUFSIZE if out.large else SMALL_BUFSIZE) - 1 - len(out.text)


def _color_on(g: GameWorld, ch: Character) -> bool:
    """COLOR_ON(): a player with the color preference."""
    ps = ch.player_specials
    return ps is not None and PrefFlag.COLOR in ps.pref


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


def _chars_in(text: str, sent: int) -> int:
    """How many of text's characters the first sent bytes of its UTF-8 are (a character cut short counts as sent)."""
    total = 0
    for n, c in enumerate(text):
        if total >= sent:
            return n
        total += len(encode(c))
    return len(text)


def process_output(g: GameWorld, t: descriptor_data) -> int:
    """Send all of the output that we've accumulated for a player out to the player's descriptor: the output, the
    overflow notice if it overflowed, a blank line for a player who isn't in compact mode, and the prompt, after a
    \\r\\n if it interrupts the last prompt. (GARBAGE_SPACE in MAX_SOCK_BUF leaves room for what goes around the
    output.)"""
    from dbat.net.connection import close_socket
    from dbat.net.prompt import make_prompt

    # we may need this \\r\\n for later -- see below
    packet = "\r\n" + t.out.text

    # if we're in the overflow state, notify the user
    if space(t.out) == 0:
        packet += "**OVERFLOW**\r\n"

    # add the extra CRLF if the person isn't in compact mode
    ch = t.character
    if (
        t.connected == ConnectionState.PLAYING
        and ch is not None
        and not ch.is_npc()
        and not has_flag(ch, PrefFlag.COMPACT)
    ):
        packet += "\r\n"

    # add a prompt
    packet += make_prompt(g, t)
    if t.connected == ConnectionState.PLAYING:
        assert ch is not None
        choices = ch.player_specials.color_choices if ch.player_specials is not None else []
        packet = colourize(g, packet, _color_on(g, ch), choices, MAX_SOCK_BUF).text
    osb = packet[2:]  # the packet without the \\r\\n

    # now, send the output. If this is an 'interruption', use the prepended CRLF, otherwise send the straight output
    # sans CRLF.
    handle = t.sock if isinstance(t.sock, int) else -1
    if t.has_prompt:
        t.has_prompt = False
        result = write_to_descriptor(handle, packet)
        if result >= 2:
            result -= 2
    else:
        result = write_to_descriptor(handle, osb)

    if result < 0:  # Oops, fatal error. Bye!
        close_socket(g, t)
        return -1
    if result == 0:  # Socket buffer full. Try later.
        return 0

    # Handle snooping: prepend "% " and send to snooper.
    if t.snoop_by is not None:
        write_to_output(g, t.snoop_by, str_format(
            "\nvvvvvvvvvvvvv[Snoop]vvvvvvvvvvvvv\n{}\n^^^^^^^^^^^^^[Snoop]^^^^^^^^^^^^^\n", t.out.text))  # fmt: skip
    # The common case: all saved output was handed off to the kernel buffer.
    if result >= len(t.out.text):
        # back to an empty small buffer (a large one goes back to the pool)
        reset_output(g, t.out)
        # If the overflow message or prompt were partially written, save the rest, to go first next time. It fits:
        # the prompt is never near the small buffer's size.
        if result < len(osb):
            t.out.text = osb[result:]
    else:
        # Not all data in buffer sent. result < output buffersize.
        t.out.text = t.out.text[result:]
    return result


def write_to_descriptor(desc: int, txt: str) -> int:
    """Writes txt to the socket until all of it is with the system, or the socket is full: how many characters it
    took (>= 0), or -1 if there was an error, so that the player should be cut off."""
    from dbat.net import platform

    data = encode(txt)
    write_total = 0
    while write_total < len(data):
        sent = platform.send_some(desc, data[write_total:])
        if sent.status == platform.io_status.would_block:  # Temporary failure -- socket buffer full.
            break
        if sent.status != platform.io_status.done:
            # Fatal error. Disconnect the player.
            platform.report_error("SYSERR: Write to socket")
            return -1
        write_total += sent.bytes
    return _chars_in(txt, write_total)
