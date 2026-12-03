"""Reading input and queueing typed lines, as libs/dbat/src/net/input.cpp. What a socket sends is kept a character
for each byte (as Latin-1 reads it), so the C++'s byte limits hold; a typed line keeps only printable ASCII."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import HISTORY_SIZE, MAX_INPUT_LENGTH, MAX_QUEUED_INPUT, MAX_RAW_INPUT_LENGTH, AdminLevel, LogLevel
from dbat.net.output import write_to_descriptor, write_to_output
from dbat.structs import GameWorld, descriptor_data, txt_line, txt_q
from dbat.util.args import skip_spaces
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import is_abbrev

__all__ = ["flush_input_queue", "get_from_q", "perform_subst", "process_input", "write_to_q"]


def write_to_q(txt: str, queue: txt_q, aliased: bool) -> None:
    queue.lines.append(txt_line(text=txt, aliased=aliased))
    if not aliased:
        queue.typed += 1


def get_from_q(queue: txt_q) -> txt_line | None:
    if not queue.lines:
        return None
    line = queue.lines.pop(0)
    if not line.aliased:
        queue.typed -= 1
    if len(line.text) > MAX_INPUT_LENGTH - 1:  # lines are queued at most this long
        line.text = line.text[: MAX_INPUT_LENGTH - 1]
    return line


def flush_input_queue(d: descriptor_data) -> None:
    """Throw away the commands a descriptor has typed but not yet run."""
    d.input.lines.clear()
    d.input.typed = 0


def _isnewl(c: str) -> bool:
    return c in "\r\n"


def _find_newline(raw: str, start: int) -> int | None:
    """Where the next newline in raw is, from start on; none if there is none before a NUL byte (quirk: the C string
    the input was ended there)."""
    for i in range(start, len(raw)):
        if raw[i] == "\0":
            return None
        if _isnewl(raw[i]):
            return i
    return None


def _read_available(t: descriptor_data) -> tuple[str, int]:
    """Reads what has come for t onto its raw input, until there's a newline: ("line", where the first is), ("waiting",
    0) or ("lost", 0). Returns after the first read with nothing in it, so a client that sends no newline never holds
    the game up."""
    from dbat.net import platform

    # quirk: what is kept of an unfinished line ends at a NUL byte in it, as the C string it was
    nul = t.raw_input.find("\0")
    if nul != -1:
        t.raw_input = t.raw_input[:nul]
    while True:
        space_left = MAX_RAW_INPUT_LENGTH - 1 - len(t.raw_input)
        if space_left == 0:
            mud_log("WARNING: process_input: about to close connection: input overflow")
            return "lost", 0
        start = len(t.raw_input)
        got = platform.receive_some(t.sock if isinstance(t.sock, int) else platform.no_handle, space_left)
        if got.status == platform.io_status.would_block:  # Just blocking, no problems.
            return "waiting", 0
        if got.status != platform.io_status.done:  # Error, disconnect them.
            return "lost", 0
        t.raw_input += got.data.decode("latin-1")
        # only what just came is searched
        found = _find_newline(t.raw_input, start)
        if found is not None:
            return "line", found


def _clean_line(raw: str) -> tuple[str, bool]:
    """The line in raw: backspace and DEL rub out, only printable ASCII is kept, and each $ is doubled, all within
    MAX_INPUT_LENGTH - 1; and whether it was cut ("Line too long")."""
    text: list[str] = []
    space_left = MAX_INPUT_LENGTH - 1
    i = 0
    # The '> 1' reserves room for a '$ => $$' expansion.
    while space_left > 1 and i < len(raw):
        c = raw[i]
        if c in ("\b", "\x7f"):  # handle backspacing or delete key
            if text:
                dollar = text[-1] == "$"  # rubbing out a $ takes its double too
                text.pop()
                if dollar:
                    text.pop()
                    space_left += 2
                else:
                    space_left += 1
        elif " " <= c <= "~":  # isascii() && isprint()
            text.append(c)
            if c == "$":  # if it's a $, double it
                text.append("$")
                space_left -= 2
            else:
                space_left -= 1
        i += 1
    # quirk: only a $ doubled into the last of the room counts as too long; any other long line is just cut
    return "".join(text), space_left == 0 and i < len(raw)


def perform_subst(g: GameWorld, t: descriptor_data, orig: str, subst: str) -> str | None:
    """perform substitution for the '^..^' csh-esque syntax: orig with subst's "^old^new" done, or None (and said) if
    it couldn't be."""
    # the text to replace runs from after the first '^' to the second
    second = subst.find("^", 1)
    if second == -1:
        write_to_output(g, t, "Invalid substitution.\r\n")
        return None
    first = subst[1:second]
    # now, see if the contents of the first string appear in the original
    at = orig.find(first)
    if at == -1:
        write_to_output(g, t, "Invalid substitution.\r\n")
        return None
    # everything in the original up to it, the replacement, then the rest of the original, within the line's length
    room = MAX_INPUT_LENGTH - 1
    changed = orig[:at]
    changed += subst[second + 1 :][: room - len(changed)]
    if at + len(first) < len(orig):
        changed += orig[at + len(first) :][: room - len(changed)]
    return changed


def _handle_typed(g: GameWorld, t: descriptor_data, tmp: str, cut: bool) -> bool:
    """What a typed line does before it is queued: '!' repeats the last command, '!text' the latest that starts with
    text, '^old^new' the last with old changed to new, and '--' cancels what is queued. False if the connection is to
    be closed."""
    handle = t.sock if isinstance(t.sock, int) else -1
    if cut:
        buffer = str_format("Line too long.  Truncated to:\r\n{}\r\n", tmp)
        if write_to_descriptor(handle, buffer) < 0:
            return False
    if t.snoop_by is not None:
        write_to_output(g, t.snoop_by, str_format("% {}\r\n", tmp))
    failed_subst = False

    if tmp == "!":  # Redo last command.
        tmp = t.last_input
    elif tmp.startswith("!"):
        commandln = skip_spaces(tmp[1:])
        starting_pos = t.history_pos
        cnt = HISTORY_SIZE - 1 if t.history_pos == 0 else t.history_pos - 1
        while cnt != starting_pos:
            if t.history[cnt] and is_abbrev(commandln, t.history[cnt]):
                tmp = t.history[cnt]
                t.last_input = tmp
                write_to_output(g, t, str_format("{}\r\n", tmp))
                break
            if cnt == 0:  # At top, loop to bottom.
                cnt = HISTORY_SIZE
            cnt -= 1
    elif tmp.startswith("^"):
        changed = perform_subst(g, t, t.last_input, tmp)
        if changed is None:
            failed_subst = True
        else:
            tmp = changed
            t.last_input = tmp
    else:
        t.last_input = tmp
        t.history[t.history_pos] = tmp  # Replace the old line.
        t.history_pos += 1
        if t.history_pos >= HISTORY_SIZE:  # Wrap to top.
            t.history_pos = 0
    # the '--' command flushes the queue - Jamdog - 9th May 2007
    if tmp == "--":
        write_to_output(g, t, "All queued commands cancelled.\r\n")
        flush_input_queue(t)  # only the commands: pending output stays
        failed_subst = True  # and don't queue the -- itself
    if not failed_subst:
        # commands run at most one per pulse; a client sending far faster is flooding
        if t.input.typed >= MAX_QUEUED_INPUT:
            write_to_descriptor(handle, "\r\nToo many commands waiting to run; disconnecting.\r\n")
            mudlog(g, LogLevel.COMPLETE, AdminLevel.GOD, True, "Input flood from [{}]: more than {:d} commands queued; disconnecting.",
                   t.host, MAX_QUEUED_INPUT)  # fmt: skip
            return False
        write_to_q(tmp, t.input, False)
    return True


def process_input(g: GameWorld, t: descriptor_data) -> int:
    """Reads what t has sent, and queues each whole line in it: 1 if there were any, 0 if not yet, -1 if t is to be
    closed. What follows the last newline waits for the next."""
    outcome, newline = _read_available(t)
    if outcome == "waiting":
        return 0
    if outcome == "lost":
        return -1

    raw = t.raw_input
    begin = 0
    line_end: int | None = newline
    while line_end is not None:
        text, cut = _clean_line(raw[begin:line_end])
        if not _handle_typed(g, t, text, cut):
            return -1
        # past this line's newlines: \\r\\n, \\n\\r, or blank lines, which are skipped
        begin = line_end
        while begin < len(raw) and _isnewl(raw[begin]):
            begin += 1
        line_end = _find_newline(raw, begin)

    # the rest waits for its newline (quirk: up to any NUL byte in it)
    nul = raw.find("\0", begin)
    t.raw_input = raw[begin:] if nul == -1 else raw[begin:nul]
    return 1
