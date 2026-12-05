"""The game's text files: the help (saved here, booted through dbat.storage.world's index), the socials, the text
pages, the level tables and the OLC's context help (PYTHON_PORT.md §8.15)."""

from __future__ import annotations

import sys

from dbat.consts import (
    BACKGROUND_FILE,
    CONTEXT_HELP_FILE,
    CREDITS_FILE,
    GREETANSI_FILE,
    GREETINGS_FILE,
    HANDBOOK_FILE,
    HELP_FILE,
    HELP_PAGE_FILE,
    HLP_PREFIX,
    IHELP_PAGE_FILE,
    IMMLIST_FILE,
    IMOTD_FILE,
    INFO_FILE,
    LEVEL_CONFIG,
    MOTD_FILE,
    NEWS_FILE,
    POLICIES_FILE,
    SOCMESS_FILE,
    SOCMESS_FILE_NEW,
    WIZLIST_FILE,
    ContextHelp,
)
from dbat.legacy import context_help, help, levels, socials, text_pages
from dbat.load_error import load_error
from dbat.storage import files
from dbat.storage.paths import why_unreadable
from dbat.structs import GameWorld
from dbat.util.log import mud_log
from dbat.util.stringutils import prune_crlf

__all__ = [
    "NO_HELP",
    "PAGES",
    "load_context_help",
    "load_levels",
    "load_socials",
    "load_text_pages",
    "read_page",
    "reload_page",
    "save_help",
    "save_socials",
]

NO_HELP = "No help available (yet)!\r\n"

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


def save_help(g: GameWorld) -> bool:
    """The help table to text/help/help.hlp; False, and logged, if it couldn't be written."""
    return files.replace(f"{HLP_PREFIX}{HELP_FILE}", help.dumps(g))


def load_socials(g: GameWorld) -> None:
    """The socials (the new form, or the old if the config says), into g; load_error if they can't be read."""
    new_form = g.config_info.operation.use_new_socials
    socials.loads(g, files.open_text(SOCMESS_FILE_NEW if new_form else SOCMESS_FILE), new_form)


def save_socials(g: GameWorld) -> bool:
    return files.replace(SOCMESS_FILE_NEW, socials.dumps(g))


def read_page(path: str) -> str | None:
    """The page at path, or None if it can't be read or is too long, as logged."""
    try:
        text = files.read(path)
    except OSError:
        mud_log("SYSERR: reading {}: {}", path, why_unreadable(path))
        return None
    return text_pages.loads(text, path)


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


def load_levels(g: GameWorld) -> int:
    """etc/levels, into g; 0, or -1 if it couldn't be read (as logged)."""
    try:
        reader = files.open_text(LEVEL_CONFIG)
    except load_error:
        mud_log("SYSERR: Could not open level configuration file, error: {}!", why_unreadable(LEVEL_CONFIG))
        return -1
    return levels.loads(g, reader)


def load_context_help(g: GameWorld) -> None:
    """The OLC's context help, into g (no help for any context it hasn't); the game stops if the file is damaged."""
    g.context_help_list = [NO_HELP] * (len(ContextHelp) + 1)  # init to "no help" string
    try:
        reader = files.open_text(CONTEXT_HELP_FILE)
    except load_error:
        mud_log("No context help found : {}", why_unreadable(CONTEXT_HELP_FILE))
        return
    try:
        context_help.loads(g, reader)
    except load_error as e:
        mud_log("SYSERR: {}", e.text())
        sys.exit(1)
