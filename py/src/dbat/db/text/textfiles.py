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
    DB_BOOT_HLP,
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
from dbat.db.text.levels import load_levels
from dbat.db.world.boot import index_boot
from dbat.entities import Character
from dbat.entities.character_utils import send_to_char
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import chopped_piece, fgets_piece, text_reader
from dbat.structs import GameWorld
from dbat.util.args import take_arg
from dbat.util.log import mud_log
from dbat.util.stringutils import prune_crlf, str_eq_nocase

__all__ = ["PAGES", "do_reboot", "load_text_pages", "read_page", "reboot_wizlists", "reload_page"]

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


# What "reload <keyword>" says if the page can't be read, and what "reload all" says (None for nothing, or for a page
# it doesn't read)
_CANT_READ = {
    "news": ("Cannot read news\r\n", "Cannot read news\r\n"),
    "credits": ("Cannot read credits\r\n", "Cannot read credits\r\n"),
    "motd": ("Cannot read motd\r\n", "Cannot read motd\r\n"),
    "imotd": ("Cannot read imotd\r\n", "Cannot read imotd\r\n"),
    "help": ("Cannot read help front page\r\n", "Cannot read help front page\r\n"),
    "info": ("Cannot read info\r\n", "Cannot read info file\r\n"),
    "wizlist": ("Cannot read wizlist\r\n", "Cannot read wizlist\r\n"),
    "immlist": ("Cannot read immlist\r\n", "Cannot read immlist\r\n"),
    "policy": ("Cannot read policy\r\n", "Cannot read policies\r\n"),
    "handbook": ("Cannot read handbook\r\n", "Cannot read handbook\r\n"),
    "background": ("Cannot read background\r\n", "Cannot read background\r\n"),
    "ihelp": ("Cannot read help front page\r\n", None),
    "greetings": ("Cannot read greetings.\r\n", ""),
    "greetansi": ("Cannot read greetings.\r\n", ""),
}

# the order "reload all" reads them in, after the levels
_RELOAD_ALL_ORDER = ("greetings", "greetansi", "wizlist", "immlist", "news", "credits", "motd", "imotd", "help", "info",
                     "policy", "handbook", "background")  # fmt: skip


def _reload_help(g: GameWorld) -> None:
    g.help_table.clear()
    index_boot(g, DB_BOOT_HLP)


def do_reboot(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if str_eq_nocase(arg, "all") or arg[:1] == "*":
        if load_levels(g) < 0:
            send_to_char(g, ch, "Cannot read level configurations\r\n")
        for keyword in _RELOAD_ALL_ORDER:
            all_says = _CANT_READ[keyword][1]
            if not reload_page(g, keyword) and all_says:
                send_to_char(g, ch, "{}", all_says)
        _reload_help(g)
    elif str_eq_nocase(arg, "levels"):
        if load_levels(g) < 0:
            send_to_char(g, ch, "Cannot read level configurations\r\n")
    elif str_eq_nocase(arg, "xhelp"):
        _reload_help(g)
    elif (page := next((p[0] for p in PAGES if str_eq_nocase(p[0], arg)), None)) is not None:
        if not reload_page(g, page):
            send_to_char(g, ch, "{}", _CANT_READ[page][0])
    else:
        send_to_char(g, ch, "Unknown reload option.\r\n")
        return

    send_to_char(g, ch, g.config_info.play.OK)


def reboot_wizlists(g: GameWorld) -> None:
    reload_page(g, "wizlist")
    reload_page(g, "immlist")
