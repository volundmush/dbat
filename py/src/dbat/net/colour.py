"""Colour codes, as libs/dbat/src/net/colour.cpp: "@R" and the rest made ANSI escapes, or taken out.

@n - normal
@d - black      @D - gray           @0 - background black
@b - blue       @B - bright blue    @1 - background blue
@g - green      @G - bright green   @2 - background green
@c - cyan       @C - bright cyan    @3 - background cyan
@r - red        @R - bright red     @4 - background red
@m - magenta    @M - bright magenta @5 - background magenta
@y - yellow     @Y - bright yellow  @6 - background yellow
@w - white      @W - bright white   @7 - background white
@x - random
@l - blink      @o - bold           @u - underline
@e - reverse video                  @@ - a single @
@[num] - the player's colour choice num ([] required)
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Final, NamedTuple

from dbat.consts.colors import COLOR_NORMAL, NUM_COLOR
from dbat.util.ctype import is_digit
from dbat.util.rng import HasRng, rand_number

__all__ = ["CLEAR_SCREEN", "Colourized", "colourize", "finish_codes", "resolve_choices", "uncoloured"]

# The only ANSI in the port (tests/test_no_ansi.py): the game's text has colour codes, and this makes them escapes.
ANSISTART: Final = "\x1b["
ANSISEPSTR: Final = ";"
ANSIENDSTR: Final = "m"
AA_NORMAL: Final = "0"
AA_BOLD: Final = "1"
AA_UNDERLINE: Final = "4"
AA_BLINK: Final = "5"
AA_REVERSE: Final = "7"
AF_BLACK: Final = "30"
AF_RED: Final = "31"
AF_GREEN: Final = "32"
AF_YELLOW: Final = "33"
AF_BLUE: Final = "34"
AF_MAGENTA: Final = "35"
AF_CYAN: Final = "36"
AF_WHITE: Final = "37"
AB_BLACK: Final = "40"
AB_RED: Final = "41"
AB_GREEN: Final = "42"
AB_YELLOW: Final = "43"
AB_BLUE: Final = "44"
AB_MAGENTA: Final = "45"
AB_CYAN: Final = "46"
AB_WHITE: Final = "47"
CLEAR_SCREEN: Final = ANSISTART + "H" + ANSISTART + "J"  # the cursor home, and all below it erased

# The @[num] colours of a player who hasn't chosen their own, as the insides of escapes
DEFAULT_CHOICES: Final = (
    "0",
    "0;36",
    "0;32",
    "0;33",
    "0;31",
    "0;32",
    "0;33",
    "1;33",
    "1;33",
    "1;33",
    "0;33",
    "0;36",
    "0;32",
    "0;31",
    "0;36",
    "0;37",
    "",
)

# Each code and what it becomes: a replacement starting with a digit is the inside of an ANSI escape
_CODES: dict[str, str] = {
    "@": "@",
    "d": AA_NORMAL + ANSISEPSTR + AF_BLACK,
    "b": AA_NORMAL + ANSISEPSTR + AF_BLUE,
    "g": AA_NORMAL + ANSISEPSTR + AF_GREEN,
    "c": AA_NORMAL + ANSISEPSTR + AF_CYAN,
    "r": AA_NORMAL + ANSISEPSTR + AF_RED,
    "m": AA_NORMAL + ANSISEPSTR + AF_MAGENTA,
    "y": AA_NORMAL + ANSISEPSTR + AF_YELLOW,
    "w": AA_NORMAL + ANSISEPSTR + AF_WHITE,
    "D": AA_BOLD + ANSISEPSTR + AF_BLACK,
    "B": AA_BOLD + ANSISEPSTR + AF_BLUE,
    "G": AA_BOLD + ANSISEPSTR + AF_GREEN,
    "C": AA_BOLD + ANSISEPSTR + AF_CYAN,
    "R": AA_BOLD + ANSISEPSTR + AF_RED,
    "M": AA_BOLD + ANSISEPSTR + AF_MAGENTA,
    "Y": AA_BOLD + ANSISEPSTR + AF_YELLOW,
    "W": AA_BOLD + ANSISEPSTR + AF_WHITE,
    "0": AB_BLACK,
    "1": AB_BLUE,
    "2": AB_GREEN,
    "3": AB_CYAN,
    "4": AB_RED,
    "5": AB_MAGENTA,
    "6": AB_YELLOW,
    "7": AB_WHITE,
    "l": AA_BLINK,
    "u": AA_UNDERLINE,
    "o": AA_BOLD,
    "e": AA_REVERSE,
}

# What @x picks from
_RANDOM_COLORS = "bgcrmywBGCRMWY"


class Colourized(NamedTuple):
    """colourize()'s text, and how long it would have been with room for all of it."""

    text: str
    wanted: int


def _choice(choices: Mapping[int, str], i: int) -> str:
    """A player's colour choice i, or the default."""
    chosen = choices.get(i)
    return chosen if chosen else DEFAULT_CHOICES[i]


def colourize(g: HasRng, txt: str, parse: bool, choices: Mapping[int, str], maxlen: int) -> Colourized:
    """txt with its colour codes made ANSI escapes (or taken out, unless parse), as much as fits in maxlen - 1, and
    how long it would have been with room for all of it."""
    if "@" not in txt:  # skip out if no colour codes
        return Colourized(txt, len(txt))

    out: list[str] = []
    size = 0  # the length of out's text
    at = 0
    n = len(txt)
    # Leave room for what was the terminating NUL: every step below writes at most one character, except a colour
    # substitution, which checks its own length.
    while at < n and size + 1 < maxlen:
        if txt[at] != "@":  # no colour code - just copy
            out.append(txt[at])
            size += 1
            at += 1
            continue

        at += 1
        code = txt[at] if at < n else "\0"
        if code == "x":  # a random colour
            code = _RANDOM_COLORS[rand_number(g, 0, 13)]
        if code == "\0":  # the text ended with "@" - just put it in
            out.append("@")
            size += 1
            continue

        if not parse:  # not parsing, just skip the code, unless it's @@
            if code == "@":
                out.append("@")
                size += 1
            if code == "[":  # a multi-character code
                at = _skip_digits(txt, at + 1)
            at += 1  # on to the next character
            continue

        replacement = ""
        if code == "[":  # the player's colour choice
            at += 1
            if at == n:
                break  # "@[" ending the text: nothing more
            digits = at
            while digits < n and is_digit(txt[digits]):
                digits += 1
            i = int(txt[at:digits]) if digits > at else 0  # its digits only
            if i < 0 or i >= NUM_COLOR:
                i = COLOR_NORMAL
            replacement = _choice(choices, i)
            at = _skip_digits(txt, at)
        elif code == "n":
            replacement = _choice(choices, COLOR_NORMAL)
        else:
            replacement = _CODES.get(code, "")
        if replacement and size + len(replacement) + len(ANSISTART) + 1 < maxlen:
            # only substitute if there's room for the whole code
            piece = ANSISTART + replacement + ANSIENDSTR if is_digit(replacement[0]) else replacement
            out.append(piece)
            size += len(piece)
        at += 1  # past the code, found or not (Welcor)

    return Colourized("".join(out), size + (n - min(at, n)))


def _skip_digits(txt: str, at: int) -> int:
    """The end of a @[num] code: past its digits, or at its last character if they end the text."""
    while at < len(txt) and is_digit(txt[at]):
        at += 1
    return at - 1 if at == len(txt) else at


# The plain codes for the insides of escapes
_PLAIN = {inside: f"@{code}" for code, inside in _CODES.items() if code != "@"} | {AA_NORMAL: "@n"}
# A code the text ends in the middle of: "@" or "@[num" at its end, where the "@"s before don't make it an "@@"
_UNFINISHED = re.compile(r"(?<!@)((?:@@)*@)(\[[0-9]*)?\Z")
# A code: "@[num]" (what ends its digits, "]" or not, is part of it), "@" and a character, or "@" ending the text
_A_CODE = re.compile(r"@(?:\[([0-9]*)(.?)|(.?))", re.DOTALL)


def uncoloured(txt: str) -> str:
    """txt with its colour codes taken out ("@@" kept as "@"), as colourize(parse=False) does, but rolling no dice for
    "@x": for reading names, not for showing them."""
    if "@" not in txt:
        return txt
    return _A_CODE.sub(lambda m: "@" if m[3] in ("@", "") else "", txt)  # ("@" ending the text is kept, as there)


def _as_codes(inside: str) -> str:
    """The plain codes that do what the inside of an escape does (what none does is left out)."""
    if inside in _PLAIN:
        return _PLAIN[inside]
    parts = inside.split(ANSISEPSTR)
    found = ""
    at = 0
    while at < len(parts):
        pair = _PLAIN.get(ANSISEPSTR.join(parts[at : at + 2])) if at + 1 < len(parts) else None
        found += pair if pair is not None else _PLAIN.get(parts[at], "")
        at += 1 if pair is None else 2
    return found


def finish_codes(txt: str) -> str:
    """txt with a code its end cuts short ("@" or "@[num") made the characters typed ("@@"), so it doesn't take what
    is put after it for the rest of the code."""
    return _UNFINISHED.sub(r"\1@\2", txt)


def resolve_choices(txt: str, choices: Mapping[int, str]) -> str:
    """txt with only plain colour codes, for a client that works them out itself: each @[num] made the codes the
    player's choice stands for (and @n, if they chose that), and a lone "@" at its end made "@@", so it doesn't take
    the next text's first character for its code."""
    if "@" not in txt:
        return txt

    def plain(m: re.Match[str]) -> str:
        if m[3] is None:  # @[num]
            if not m[1] and not m[2]:
                return ""  # "@[" ending the text
            i = int(m[1] or 0)
            return _as_codes(_choice(choices, i if i < NUM_COLOR else COLOR_NORMAL))
        if not m[3]:
            return "@@"
        if m[3] == "n" and choices.get(COLOR_NORMAL):
            return _as_codes(choices[COLOR_NORMAL])
        return m[0]

    return _A_CODE.sub(plain, txt)
