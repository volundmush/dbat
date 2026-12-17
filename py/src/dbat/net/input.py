"""The lines typed, whatever link they came by (PORT_HISTORY.md §8.17, §8.23): each cleaned to printable ASCII within an
input line's length, the history's shortcuts worked out, and queued to be run."""

from __future__ import annotations

from dbat.consts import MAX_INPUT_LENGTH, MAX_QUEUED_INPUT, AdminLevel, ConnectionState, LogLevel
from dbat.util.args import skip_spaces
from dbat.util.log import mudlog
lazy from dbat.net.session import GameSession

__all__ = ["clean_line", "substitute", "take_line", "typing_password"]

_PASSWORD_STATES = frozenset(
    {
        ConnectionState.PASSWORD,
        ConnectionState.NEW_PASSWORD,
        ConnectionState.CONFIRM_PASSWORD,
        ConnectionState.CHANGE_PASSWORD_OLD,
        ConnectionState.CHANGE_PASSWORD_NEW,
        ConnectionState.CHANGE_PASSWORD_VERIFY,
    }
)


def typing_password(t: GameSession) -> bool:
    """Whether the next line t types is a password, which no one is to see."""
    return t.state in _PASSWORD_STATES and t.text_editor is None


def clean_line(raw: str) -> tuple[str, bool]:
    """The line in raw: backspace and DEL rub out, only printable ASCII is kept, and each $ is doubled, all within
    MAX_INPUT_LENGTH - 1 (a NUL byte, like any other unprintable one, is dropped); and whether it was cut, something
    printable left over ("Line too long")."""
    text: list[str] = []
    room = MAX_INPUT_LENGTH - 1
    i = 0
    while room > 1 and i < len(raw):  # (more than 1: room for a $ doubled)
        c = raw[i]
        if c in ("\b", "\x7f"):
            if text:
                room += len(text.pop())  # rubbing out a $ takes its double too
        elif " " <= c <= "~":
            text.append("$$" if c == "$" else c)
            room -= 2 if c == "$" else 1
        i += 1
    return "".join(text), any(" " <= c <= "~" for c in raw[i:])


def substitute(orig: str, typed: str) -> str | None:
    """'^old^new', the csh-esque syntax: orig with old changed to new, within an input line's length; None if typed has
    no second '^' or orig has no old."""
    second = typed.find("^", 1)
    if second == -1:
        return None
    old = typed[1:second]
    at = orig.find(old)
    if at == -1:
        return None
    room = MAX_INPUT_LENGTH - 1
    changed = orig[:at]
    changed += typed[second + 1 :][: room - len(changed)]
    if at + len(old) < len(orig):
        changed += orig[at + len(old) :][: room - len(changed)]
    return changed


def take_line(t: GameSession, line: str, cut: bool) -> bool:
    """What a typed line does before it is queued: '!' repeats the last command, '!text' the latest that starts with
    text, '^old^new' the last with old changed to new, and '--' cancels what is queued. False if the session is to be
    closed. A password is only queued: it has no shortcuts, and isn't kept in the history or shown to a snooper."""
    if typing_password(t):
        if t.snoop_by is not None:
            t.snoop_by.send("% (a password)\r\n")
        return _queue(t, line)
    if cut:
        shown = line.replace("@", "@@")  # as it was typed, not as colour codes
        if not t.send_now(f"Line too long.  Truncated to:\r\n{shown}\r\n"):
            return False
    if t.snoop_by is not None:
        t.snoop_by.send(f"% {line}\r\n")
    queue = True
    if line == "!":
        line = t.history.last
    elif line.startswith("!"):
        found = t.history.recall(skip_spaces(line[1:]))
        if found is not None:
            line = found
            t.send(f"{line}\r\n")
    elif line.startswith("^"):
        changed = substitute(t.history.last, line)
        if changed is None:
            t.send("Invalid substitution.\r\n")
            queue = False
        else:
            line = t.history.last = changed
    else:
        t.history.record(line)
    if line == "--":  # (Jamdog, 9th May 2007)
        t.send("All queued commands cancelled.\r\n")
        t.commands.clear()  # only the commands: what's to be sent stays
        queue = False
    return _queue(t, line) if queue else True


def _queue(t: GameSession, line: str) -> bool:
    """False if t has too many lines waiting."""
    # commands run at most one a pulse; a client sending far faster is flooding
    if t.commands.typed >= MAX_QUEUED_INPUT:
        t.send_now("\r\nToo many commands waiting to run; disconnecting.\r\n")
        text = f"Input flood from [{t.host}]: more than {MAX_QUEUED_INPUT} commands queued; disconnecting."
        mudlog(t.world, LogLevel.COMPLETE, AdminLevel.GOD, True, text)
        return False
    t.commands.put(line, False)
    return True
