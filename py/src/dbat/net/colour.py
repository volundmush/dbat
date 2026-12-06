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

from collections.abc import Mapping
from typing import NamedTuple

from dbat.consts.colors import COLOR_NORMAL, NUM_COLOR
from dbat.consts.other.act_informative import default_color_choices
from dbat.consts.other.screen import (
    AA_BLINK,
    AA_BOLD,
    AA_NORMAL,
    AA_REVERSE,
    AA_UNDERLINE,
    AB_BLACK,
    AB_BLUE,
    AB_CYAN,
    AB_GREEN,
    AB_MAGENTA,
    AB_RED,
    AB_WHITE,
    AB_YELLOW,
    AF_BLACK,
    AF_BLUE,
    AF_CYAN,
    AF_GREEN,
    AF_MAGENTA,
    AF_RED,
    AF_WHITE,
    AF_YELLOW,
    ANSIENDSTR,
    ANSISEPSTR,
    ANSISTART,
)
from dbat.util.ctype import is_digit
from dbat.util.rng import HasRng, rand_number
from dbat.util.stringutils import until_nul

__all__ = ["Colourized", "colourize"]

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
    return until_nul(chosen) if chosen else default_color_choices[i]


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
