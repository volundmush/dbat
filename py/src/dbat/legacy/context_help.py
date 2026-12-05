"""The context sensitive help for OLC, text/contexthelp, as libs/dbat/src/db/context_help.cpp: "#<context>" and its
text up to a "~", for each context that has one."""

from __future__ import annotations

from dbat.consts import ContextHelp
from dbat.legacy.text import TextReader, scanf
from dbat.structs import GameWorld

__all__ = ["loads"]


def loads(g: GameWorld, reader: TextReader) -> None:
    """The contexts' help, into g.context_help_list (left as it is for any the file has none for); load_error if a
    text runs to the end of the file."""
    for line in reader.lines():
        if not line.startswith("#"):
            continue
        (num,) = scanf(line[1:], "%d")
        if num is None or (num != 0 and ContextHelp.by_id(num) is None):
            continue
        text = reader.tilde_string("Context sensitive help")
        if text:  # an empty one is no help, as it was (it was a null, which showing it would crash on)
            g.context_help_list[num] = text
