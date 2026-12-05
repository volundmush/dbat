"""The banned sites, etc/badsites, as libs/dbat/src/db/etc/bans.cpp: "<no|new|select|all> <site> <date> <who banned
it>", any number of them, in the order they were banned. And the invalid names, misc/xnames: a name, or part of one,
a line."""

from __future__ import annotations

from dbat.consts import BANNED_SITE_LENGTH, MAX_INVALID_NAMES, Ban
from dbat.legacy.text import TextReader, scanf
from dbat.structs import ban_list_element

__all__ = ["dumps", "invalid_names", "loads"]

_BAN = f"%99s %{BANNED_SITE_LENGTH}s %d %20s"


def loads(text: str) -> list[ban_list_element]:
    """The bans, newest first."""
    # the whole file is one run of words, read four at a time until four can't be (quirk: line ends don't count)
    bans: list[ban_list_element] = []
    while (s := scanf(text, _BAN)).read == 4:
        kind, site, date, name = s
        node = ban_list_element(site=site, name=name, date=date)
        for k in Ban:
            if kind == k.label:
                node.type = k
        bans.insert(0, node)
        text = s.rest
    return bans


def dumps(bans: list[ban_list_element]) -> str:
    """The file: the bans, oldest first (the list is newest first)."""
    return "".join(f"{n.type.label} {n.site} {n.date:d} {n.name}\n" for n in reversed(bans))


def invalid_names(reader: TextReader) -> list[str]:
    """The names misc/xnames holds; load_error if it holds too many."""
    names: list[str] = []
    for line in reader.lines():
        if len(names) >= MAX_INVALID_NAMES:
            raise reader.fail("too many invalid names; change MAX_INVALID_NAMES in ban.hpp")
        names.append(line)
    if len(names) >= MAX_INVALID_NAMES:  # quirk: a full list is too many, as the old reader found
        raise reader.fail("too many invalid names; change MAX_INVALID_NAMES in ban.hpp")
    return names
