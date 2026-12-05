"""The pages the game reads whole, as libs/dbat/src/db/text/textfiles.cpp: the motd, the news, the greetings and the
rest, each held as a string on GameWorld (and read again by "reload", which comes with the commands, P5).

A page is read as fgets() into a READ_SIZE buffer read it: each line, in pieces if it is longer, loses its last
character, as though it were the line end, and gets "\\r\\n" (quirk: a line in pieces loses one in each piece). A page
longer than MAX_STRING_LENGTH isn't read.
"""

from __future__ import annotations

from dbat.consts import (
    BootMode,
)
from dbat.entities import Character
from dbat.storage.text import PAGES, load_levels, reload_page
from dbat.storage.world import index_boot
from dbat.structs import GameWorld
from dbat.util.args import take_arg
from dbat.util.stringutils import str_eq_nocase

__all__ = ["do_reboot", "reboot_wizlists"]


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
    index_boot(g, BootMode.HLP)


def do_reboot(ch: Character, argument: str) -> None:
    g = ch.world
    arg, _ = take_arg(argument)

    if str_eq_nocase(arg, "all") or arg[:1] == "*":
        if load_levels(g) < 0:
            ch.send("Cannot read level configurations\r\n")
        for keyword in _RELOAD_ALL_ORDER:
            all_says = _CANT_READ[keyword][1]
            if not reload_page(g, keyword) and all_says:
                ch.send("{}", all_says)
        _reload_help(g)
    elif str_eq_nocase(arg, "levels"):
        if load_levels(g) < 0:
            ch.send("Cannot read level configurations\r\n")
    elif str_eq_nocase(arg, "xhelp"):
        _reload_help(g)
    elif (page := next((p[0] for p in PAGES if str_eq_nocase(p[0], arg)), None)) is not None:
        if not reload_page(g, page):
            ch.send("{}", _CANT_READ[page][0])
    else:
        ch.send("Unknown reload option.\r\n")
        return

    ch.send(g.config_info.play.OK)


def reboot_wizlists(g: GameWorld) -> None:
    reload_page(g, "wizlist")
    reload_page(g, "immlist")
