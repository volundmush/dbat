"""Taking a command's argument apart a word at a time, as libs/dbat/src/util/args.cpp: words are separated by
whitespace and come back lowercased. Each take_*() returns its word and the rest of args (the C++ takes the word off
the front of a string_view it's given)."""

from __future__ import annotations

from dbat.util.ctype import is_space, lower
from dbat.util.stringutils import str_eq_nocase

__all__ = ["is_fill_word", "is_reserved_word", "skip_spaces", "take_arg", "take_quoted", "take_word"]

_FILL = ("in", "into", "from", "with", "the", "on", "at", "to")
_RESERVED = ("a", "an", "self", "me", "all", "room", "someone", "something")


def skip_spaces(args: str) -> str:
    """args without its leading whitespace."""
    i = 0
    while i < len(args) and is_space(args[i]):
        i += 1
    return args[i:]


def is_fill_word(word: str) -> bool:
    """True for the filler words take_arg() passes over, in any case."""
    return any(str_eq_nocase(word, f) for f in _FILL)


def is_reserved_word(word: str) -> bool:
    """True for the words a name can't be, since commands read them as something else ("all", "self", "room"...), in
    any case."""
    return any(str_eq_nocase(word, r) for r in _RESERVED)


def take_word(args: str) -> tuple[str, str]:
    """The next word, filler words included, as any_one_arg() did; and what's left."""
    args = skip_spaces(args)
    i = 0
    while i < len(args) and not is_space(args[i]):
        i += 1
    return lower(args[:i]), args[i:]


def take_arg(args: str) -> tuple[str, str]:
    """The next word, passing over filler words ("the", "in", "at" and the like), as one_argument() did; and what's
    left."""
    word, args = take_word(args)
    while is_fill_word(word):
        word, args = take_word(args)
    return word, args


def take_quoted(args: str) -> tuple[str, str]:
    """The next word, or the words between double quotes as one, as one_word() did; and what's left."""
    args = skip_spaces(args)
    if args.startswith('"'):
        end = args.find('"', 1)
        if end == -1:
            return lower(args[1:]), ""
        return lower(args[1:end]), args[end + 1 :]
    i = 0
    while i < len(args) and not is_space(args[i]):
        i += 1
    return lower(args[:i]), args[i:]
