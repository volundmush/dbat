"""The text editor's commands, as libs/dbat/src/olc/improved-edit.cpp: a line typed into the editor that starts with
"/" is one ("/s" saves, "/a" aborts, "/h" lists the rest)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import CON_TRIGEDIT, PAGE_WIDTH, STRINGADD_ABORT, STRINGADD_ACTION, STRINGADD_OK, STRINGADD_SAVE
from dbat.io.reader import fields
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, descriptor_data
from dbat.util.args import skip_spaces, take_word
from dbat.util.ctype import is_alpha
from dbat.util.formatting import str_format
from dbat.util.stringutils import CAP, count_color_chars, parse_int, until_nul
lazy from dbat.dg.dg_olc import format_script

__all__ = ["improved_editor_execute", "send_editor_help"]


def send_editor_help(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "Instructions: /s to save, /h for more options.\r\n")


ALL_LINES = 999999  # the last line of a range given no end


def _scan_range(arg: str) -> tuple[int, int, int]:
    """Reads "<low>" or "<low> - <high>": (2, low, high), (1, low, _), or (0, _, _) when there is no number."""
    first = fields(arg)
    low = first.number(0)
    if first.count != 1:
        return 0, 0, 0
    rest = skip_spaces(first.rest)
    if rest.startswith("-"):
        second = fields(rest[1:])
        high = second.number(0)
        if second.count == 1:
            return 2, low, high
    return 1, low, 0


def _line_start(text: str, n: int) -> int:
    """Where line n (from 1) of text starts, or -1 if it has fewer lines. A text ending in a newline has one more,
    empty, line after it."""
    at = 0
    for _ in range(1, n):
        at = text.find("\n", at)
        if at == -1:
            return -1
        at += 1
    return at


def _plural(count: int) -> str:
    """ "s " for a count that isn't one, " " for one: "1 line deleted", "2 lines deleted" """
    return "s " if count != 1 else " "


def _flagged(args: str, letter: str) -> bool:
    """The letters right after the command ("/fi", "/ra"): does one of the first two match?"""
    j = 0
    while j < len(args) and j < 2 and is_alpha(args[j]):
        if args[j] == letter:
            return True
        j += 1
    return False


def _list_range(g: GameWorld, d: descriptor_data, args: str) -> tuple[int, int] | None:
    """/l and /n: the range to list, defaulting to everything. None (after saying why) if it is invalid."""
    low, high = 1, ALL_LINES
    if args:
        n, lo, hi = _scan_range(args)
        if n >= 1:
            low = lo
        if n == 2:
            high = hi
        elif n == 1:
            high = low
    if low < 1:
        write_to_output(g, d, "Line numbers must be greater than 0.\r\n")
        return None
    if high < low:
        write_to_output(g, d, "That range is invalid.\r\n")
        return None
    return low, high


class _nul_text:
    """format_text()'s copy of the text, written through a character at a time: a "\\0" planted in it ends a word,
    and some are left there (quirk), so what is read from a place is the text up to the next "\\0". Reading past the
    end gives "\\0", as the C++ string's terminator."""

    def __init__(self, text: str) -> None:
        self.chars = list(text)

    def __getitem__(self, i: int) -> str:
        return self.chars[i] if i < len(self.chars) else "\0"

    def __setitem__(self, i: int, c: str) -> None:
        if i < len(self.chars):
            self.chars[i] = c

    def from_(self, i: int) -> str:
        return until_nul("".join(self.chars[i:]))


def _one_of(chars: str, c: str) -> bool:
    return c != "\0" and c in chars


def _format_text(
    g: GameWorld, text: str, indent: bool, d: descriptor_data, maxlen: int, low: int, high: int
) -> str | None:
    """Re-formats the lines low to high of text, wrapping it at PAGE_WIDTH, capitalising its sentences and (with
    indent) indenting it, keeping the text to maxlen. None, after saying why, if there aren't low lines."""
    if not text:
        return None

    formatted: list[str] = []
    copy = _nul_text(text)
    at = 0

    # the lines before low, as they are; quirk: an empty one is passed over, and the line after it written twice
    i = 0
    while i < low - 1:
        rest = copy.from_(at)
        first = len(rest) - len(rest.lstrip("\n"))
        newline = rest.find("\n")
        if first == len(rest) or newline == -1:
            write_to_output(g, d, "There aren't that many lines!\r\n")
            return None
        rest = rest[first:]
        nl = rest.find("\n")
        formatted.append((rest if nl == -1 else rest[:nl]) + "\n")
        at += newline + 1
        i += 1

    line_chars = color_chars = 0
    pass_line = False
    cap_next, cap_next_next = True, False
    start = 0
    if indent:
        formatted.append("   ")
        line_chars = 3

    while copy[at] != "\0" and i < high:
        while _one_of("\n\r\f\t\v ", copy[at]):
            if copy[at] == "\n" and not pass_line:
                i += 1
                if i - 1 >= high:
                    pass_line = True
                    break
            at += 1

        if copy[at] != "\0":
            start = at
            while copy[at] != "\0" and not _one_of("\n\r\f\t\v .?!", copy[at]):
                if copy[at] == "@":
                    color_chars += 1 if copy[at + 1] == "@" else 2
                    at += 1
                at += 1

            if cap_next_next:
                cap_next_next = False
                cap_next = True

            # if we stopped on a sentence, move off its end
            while _one_of(".!?", copy[at]):
                cap_next_next = True
                at += 1

            # At the end of the last line, with a delimiter last, at is on the newline after it: pass over the
            # newlines, so no extra blank line is added. (Welcor 04/04)
            if _one_of("\n\r", copy[at]):
                copy[at] = "\0"  # ends the word, and is left there
                at += 1
                if copy[at] == "\n":
                    i += 1
                    if i - 1 >= high:
                        pass_line = True
                while _one_of("\n\r", copy[at]) and not pass_line:
                    at += 1
                    if copy[at] == "\n":
                        i += 1
                        if i - 1 >= high:
                            pass_line = True
                temp = copy[at]
            else:
                temp = copy[at]
                copy[at] = "\0"

            if (line_chars + len(copy.from_(start)) + 1 - color_chars) % (1 << 64) > PAGE_WIDTH:  # in size_t
                formatted.append("\r\n")
                line_chars = 0
                color_chars = count_color_chars(copy.from_(start))

            word = copy.from_(start)
            if not cap_next:
                if line_chars > 0:
                    formatted.append(" ")
                    line_chars += 1
            else:
                cap_next = False
                word = CAP(word)

            line_chars += len(word)
            formatted.append(word)
            copy[at] = temp

        if cap_next_next and copy[at] != "\0":
            if line_chars + 3 - color_chars > PAGE_WIDTH:
                formatted.append("\r\n")
                line_chars = 0
                color_chars = count_color_chars(copy.from_(start))
            elif copy[at] in "\"'":
                formatted.append(copy[at] + " ")
                at += 1
                line_chars += 1
            else:
                formatted.append(" ")
                line_chars += 2

    if copy[at] != "\0":
        formatted.append("\r\n")
    formatted.append(copy.from_(at))
    if copy[at] == "\0":
        formatted.append("\r\n")

    out = "".join(formatted)
    if len(out) >= maxlen:
        out = out[: maxlen - 1]
    return out


def _replace_str(text: str, pattern: str, replacement: str, all_: bool, max_size: int) -> tuple[str, int]:
    """Replaces the first (or, with all, every) pattern in text. The text and how many were replaced, or -1 (text
    unchanged) if the result wouldn't fit in max_size."""
    out: list[str] = []
    from_ = count = 0
    while (match := text.find(pattern, from_)) != -1:
        out.append(text[from_:match] + replacement)
        from_ = match + len(pattern)
        count += 1
        if not all_:
            break
    if count == 0:
        return text, 0
    out.append(text[from_:])
    joined = "".join(out)
    if len(joined) >= max_size:
        return text, -1
    return joined, count


# ---- the commands, each given what follows its letter ----


def _editor_help(g: GameWorld, d: descriptor_data, args: str) -> None:
    write_to_output(
        g,
        d,
        "Editor command formats: /<letter>\r\n\r\n/a         -  aborts editor\r\n/c         -  clears buffer\r\n/d#        -  deletes a line #\r\n/e# <text> -  changes the line at # with <text>\r\n/f         -  formats text\r\n/fi        -  indented formatting of text\r\n/fi#       -  indented formatting on a specific line\r\n/fi #-#    -  indented formating on specific lines\r\n/h         -  list text editor commands\r\n/i# <text> -  inserts <text> before line #\r\n/l         -  lists buffer\r\n/n         -  lists buffer with line numbers\r\n/r 'a' 'b' -  replace 1st occurance of text <a> in buffer with text <b>\r\n/ra 'a' 'b'-  replace all occurances of text <a> within buffer with text <b>\r\n              usage: /r[a] 'pattern' 'replacement'\r\n/s         -  saves text\r\n",
    )


def _clear_text(g: GameWorld, d: descriptor_data, args: str) -> None:
    if d.edit_text:
        d.edit_text = ""
        write_to_output(g, d, "Current buffer cleared.\r\n")
    else:
        write_to_output(g, d, "Current buffer empty.\r\n")


def _format_lines(g: GameWorld, d: descriptor_data, args: str) -> None:
    if d.connected == CON_TRIGEDIT:  # a script is indented by its blocks instead
        write_to_output(g, d, str_format("Script {}formatted.\r\n", "" if format_script(g, d) else "not "))
        return
    indent = _flagged(args, "i")
    n, low, high = _scan_range(args[1:] if indent else args)
    if n == 0:
        low, high = 1, ALL_LINES
    elif n == 1:
        high = low
    elif high < low:
        write_to_output(g, d, "That range is invalid.\r\n")
        return
    formatted = _format_text(g, d.edit_text, indent, d, d.max_str, max(1, low), high)
    if formatted is not None:
        d.edit_text = formatted
        write_to_output(g, d, str_format("Text formatted with{} indent.\r\n", "" if indent else "out"))


_MISSING = ("Invalid format.\r\n", "Target string must be enclosed in single quotes.\r\n", "No replacement string.\r\n",
            "Replacement string must be enclosed in single quotes.\r\n")  # fmt: skip


def _replace_text(g: GameWorld, d: descriptor_data, args: str) -> None:
    all_ = _flagged(args, "a")
    # the runs between quotes, as strtok() found them: the second is the pattern, the fourth its replacement
    pieces = [p for p in args.split("'") if p]
    if len(pieces) < 4:
        write_to_output(g, d, _MISSING[len(pieces)])
        return
    if not d.edit_text:  # wb's fix for empty buffer replacement crashing
        return
    pattern, replacement = pieces[1], pieces[3]
    # in size_t: a replacement shorter than the pattern by more than the text's length wraps around (quirk)
    if (len(replacement) - len(pattern) + len(d.edit_text)) % (1 << 64) > d.max_str:
        write_to_output(g, d, "Not enough space left in buffer.\r\n")
        return
    d.edit_text, replaced = _replace_str(d.edit_text, pattern, replacement, all_, d.max_str)
    if replaced > 0:
        write_to_output(
            g,
            d,
            str_format(
                "Replaced {:d} occurance{}of '{}' with '{}'.\r\n", replaced, _plural(replaced), pattern, replacement
            ),
        )
    elif replaced == 0:
        write_to_output(g, d, str_format("String '{}' not found.\r\n", pattern))
    else:
        write_to_output(g, d, "ERROR: Replacement string causes buffer overflow, aborted replace.\r\n")


def _delete_lines(g: GameWorld, d: descriptor_data, args: str) -> None:
    n, low, high = _scan_range(args)
    if n == 0:
        write_to_output(g, d, "You must specify a line number or range to delete.\r\n")
        return
    if n == 1:
        high = low
    elif high < low:
        write_to_output(g, d, "That range is invalid.\r\n")
        return
    text = d.edit_text
    if not text:
        write_to_output(g, d, "Buffer is empty.\r\n")
        return
    if low <= 0:
        write_to_output(g, d, "Invalid, line numbers to delete must be higher than 0.\r\n")
        return
    start = _line_start(text, low)
    if start == -1:
        write_to_output(g, d, "Line(s) out of range; not deleting.\r\n")
        return
    # at walks to the start of line high, if there is one
    at = start
    count = 1
    i = low
    while at != -1 and i < high:
        at = text.find("\n", at)
        if at != -1:
            i += 1
            count += 1
            at += 1
    end = at if at == -1 else text.find("\n", at)
    if end != -1:
        d.edit_text = text[:start] + text[end + 1 :]
    else:
        count -= 1  # the range ran past the last line: delete to the end
        d.edit_text = text[:start]
    write_to_output(g, d, str_format("{:d} line{}deleted.\r\n", count, _plural(count)))


def _list_lines(g: GameWorld, d: descriptor_data, args: str) -> None:
    got = _list_range(g, d, args)
    if got is None:
        return
    low, high = got
    text = d.edit_text
    start = _line_start(text, low)
    if start == -1:
        write_to_output(g, d, "Line(s) out of range; no buffer listing.\r\n")
        return
    out = ""
    if high < ALL_LINES or low > 1:
        out = str_format("Current buffer range [{:d} - {:d}]:\r\n", low, high)
    end = start
    shown = 0
    i = low
    while end != -1 and i <= high:
        end = text.find("\n", end)
        if end != -1:
            i += 1
            shown += 1
            end += 1
    out += text[start:] if end == -1 else text[start:end]
    # This is kind of annoying...but some people like it.
    out += str_format("\r\n{:d} line{}shown.\r\n", shown, _plural(shown))
    write_to_output(g, d, out)


def _number_lines(g: GameWorld, d: descriptor_data, args: str) -> None:
    got = _list_range(g, d, args)
    if got is None:
        return
    low, high = got
    text = d.edit_text
    at = _line_start(text, low)
    if at == -1:
        write_to_output(g, d, "Line(s) out of range; no buffer listing.\r\n")
        return
    out: list[str] = []
    i = low
    while i <= high:
        end = text.find("\n", at)
        if end == -1:
            out.append(text[at:])  # a last line with no newline is shown without a number
            break
        out.append(str_format("{:>4d}: ", i))
        i += 1
        out.append(text[at : end + 1])
        at = end + 1
    write_to_output(g, d, "".join(out))


def _put_line(g: GameWorld, d: descriptor_data, args: str, insert: bool) -> None:
    """/i (insert) and /e (edit): a line number, then the line"""
    number, args = take_word(args)
    if not number:
        write_to_output(
            g,
            d,
            "You must specify a line number before which to insert text.\r\n"
            if insert
            else "You must specify a line number at which to change text.\r\n",
        )
        return
    line = parse_int(number)
    text = d.edit_text
    if not text:
        write_to_output(
            g, d, "Buffer is empty, nowhere to insert.\r\n" if insert else "Buffer is empty, nothing to change.\r\n"
        )
        return
    if line <= 0:
        write_to_output(g, d, "Line number must be higher than 0.\r\n")
        return
    at = _line_start(text, line)
    if at == -1:
        write_to_output(
            g,
            d,
            "Line number out of range; insert aborted.\r\n"
            if insert
            else "Line number out of range; change aborted.\r\n",
        )
        return
    out = text[:at] + skip_spaces(args) + "\r\n"  # the lines before, and the line
    if insert:
        if len(out) + (len(text) - at) + 2 > d.max_str:
            write_to_output(g, d, "Insert text pushes buffer over maximum size, insert aborted.\r\n")
            return
        out += text[at:]  # then the line it went before, and the rest
    else:
        end = text.find("\n", at)
        if end != -1:
            out += text[end + 1 :]  # the lines after the one replaced
        if len(out) > d.max_str:
            write_to_output(g, d, "Change causes new length to exceed buffer maximum size, aborted.\r\n")
            return
    d.edit_text = out
    write_to_output(g, d, "Line inserted.\r\n" if insert else "Line changed.\r\n")


def _insert_line(g: GameWorld, d: descriptor_data, args: str) -> None:
    _put_line(g, d, args, True)


def _edit_line(g: GameWorld, d: descriptor_data, args: str) -> None:
    _put_line(g, d, args, False)


# The editor's commands, by their letter: (needs text, refused "Current buffer empty." with nothing written; run)
_COMMANDS: dict[str, tuple[bool, Callable[[GameWorld, descriptor_data, str], None]]] = {
    "c": (False, _clear_text),
    "d": (False, _delete_lines),
    "e": (False, _edit_line),
    "f": (True, _format_lines),
    "i": (True, _insert_line),
    "h": (False, _editor_help),
    "l": (True, _list_lines),
    "n": (True, _number_lines),
    "r": (False, _replace_text),
}


def improved_editor_execute(g: GameWorld, d: descriptor_data, line: str) -> int:
    if not line.startswith("/"):
        return STRINGADD_OK
    letter = line[1] if len(line) > 1 else "\0"
    if letter == "a":
        return STRINGADD_ABORT
    if letter == "s":
        return STRINGADD_SAVE
    command = _COMMANDS.get(letter)
    if command is None:
        write_to_output(g, d, "Invalid option.\r\n")
    elif command[0] and not d.edit_text:
        write_to_output(g, d, "Current buffer empty.\r\n")
    else:
        command[1](g, d, line[min(2, len(line)) :])
    return STRINGADD_ACTION
