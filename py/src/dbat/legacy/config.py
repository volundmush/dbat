"""The game's settings, etc/config, as libs/dbat/src/db/etc/config_file.cpp: a "tag = value" line each (what each
tag sets is cedit's config_load_option())."""

from __future__ import annotations

from dbat.legacy.text import TextReader
from dbat.structs import GameWorld
lazy from dbat.olc.cedit import config_load_option

__all__ = ["loads"]


def _split_option(line: str) -> tuple[str, str]:
    """ "tag = value": the tag is what is before the "=", its spaces taken out (quirk: "a b" is "ab"); the value is
    after it and the spaces and "="s that follow."""
    equals = line.find("=")
    if equals == -1:
        equals = len(line)
    return line[:equals].replace(" ", ""), line[equals:].lstrip("= ")


def loads(g: GameWorld, reader: TextReader) -> None:
    """The file's settings, over g.config_info; load_error if one can't be read."""
    for line in reader.lines():
        config_load_option(g, *_split_option(line), reader.tilde_string)
