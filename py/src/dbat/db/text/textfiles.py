"""The pages the game reads whole, as libs/dbat/src/db/text/textfiles.cpp: the motd, the news, the greetings and the
rest, each held as a string on GameWorld (and read again by "reload", which comes with the commands, P5).

A page is read as fgets() into a READ_SIZE buffer read it: each line, in pieces if it is longer, loses its last
character, as though it were the line end, and gets "\\r\\n" (quirk: a line in pieces loses one in each piece). A page
longer than MAX_STRING_LENGTH isn't read.
"""

from __future__ import annotations

from dbat.consts import (
    BACKGROUND_FILE,
    CREDITS_FILE,
    GREETANSI_FILE,
    GREETINGS_FILE,
    HANDBOOK_FILE,
    HELP_PAGE_FILE,
    IHELP_PAGE_FILE,
    IMMLIST_FILE,
    IMOTD_FILE,
    INFO_FILE,
    MAX_STRING_LENGTH,
    MOTD_FILE,
    NEWS_FILE,
    POLICIES_FILE,
    WIZLIST_FILE,
)
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import chopped_piece, fgets_piece, text_reader
from dbat.structs import GameWorld
from dbat.util.log import mud_log
from dbat.util.stringutils import prune_crlf

__all__ = ["PAGES", "load_text_pages", "read_page", "reload_page"]

# (keyword, path, the GameWorld field, whether its blank lines at the end are pruned), in the order read at boot
PAGES = (
    ("news", NEWS_FILE, "news", False),
    ("credits", CREDITS_FILE, "credits", False),
    ("motd", MOTD_FILE, "motd", False),
    ("imotd", IMOTD_FILE, "imotd", False),
    ("help", HELP_PAGE_FILE, "help", False),
    ("info", INFO_FILE, "info", False),
    ("wizlist", WIZLIST_FILE, "wizlist", False),
    ("immlist", IMMLIST_FILE, "immlist", False),
    ("policy", POLICIES_FILE, "policies", False),
    ("handbook", HANDBOOK_FILE, "handbook", False),
    ("background", BACKGROUND_FILE, "background", False),
    ("ihelp", IHELP_PAGE_FILE, "ihelp", False),
    ("greetings", GREETINGS_FILE, "GREETINGS", True),
    ("greetansi", GREETANSI_FILE, "GREETANSI", True),
)


def read_page(path: str) -> str | None:
    """The page at path, or None if it can't be read or is too long, as logged."""
    try:
        reader = text_reader.open(path)
    except load_error:
        mud_log("SYSERR: reading {}: {}", path, why_unreadable(path))
        return None
    parts: list[str] = []
    size = 0
    rest = reader.text
    while rest:
        piece, rest = fgets_piece(rest)
        line = chopped_piece(piece)
        if size + len(line) + 3 > MAX_STRING_LENGTH:
            mud_log("SYSERR: {}: string too big ({:d} max)", path, MAX_STRING_LENGTH)
            return None
        parts.append(line + "\r\n")
        size += len(line) + 2
    return "".join(parts)


def reload_page(g: GameWorld, keyword: str) -> bool:
    """Reads the page again, leaving what it held if it can't; False if it couldn't."""
    _, path, field, prune = next(p for p in PAGES if p[0] == keyword)
    text = read_page(path)
    if text is None:
        return False
    setattr(g, field, prune_crlf(text) if prune else text)
    return True


def load_text_pages(g: GameWorld) -> None:
    for keyword, *_ in PAGES:
        reload_page(g, keyword)
