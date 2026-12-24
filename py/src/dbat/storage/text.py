"""The game's texts: the help, the socials and the text pages, in the database (the migration's M1b), and read from
their old files by the import (the *_file functions); the level tables and the OLC's context help, still files
(PORT_HISTORY.md §8.15)."""

from __future__ import annotations

import sys
from typing import cast

from dbat.consts import (
    BACKGROUND_FILE,
    CONTEXT_HELP_FILE,
    CREDITS_FILE,
    GREETANSI_FILE,
    GREETINGS_FILE,
    HANDBOOK_FILE,
    HELP_PAGE_FILE,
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
from dbat.legacy import context_help, help, levels, news, socials, text_pages
from dbat.legacy.text import TextReader
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.paths import why_unreadable
from dbat.storage.world import DATABASE, stored
from dbat.structs import SIZEOF, GameWorld
from dbat.util.log import mud_log
from dbat.util.stringutils import prune_crlf
lazy from dbat.storage import game_json, world_json  # lazy: pydantic
lazy from dbat.storage.etc import etc_reader

__all__ = [
    "NO_HELP",
    "PAGES",
    "add_news",
    "last_lines",
    "load_context_help",
    "load_help",
    "load_levels",
    "load_socials",
    "load_socials_file",
    "load_text_pages",
    "news_entry",
    "news_list",
    "next_news_number",
    "page_keyword",
    "read_page",
    "reload_help",
    "reload_page",
    "save_help",
    "save_page",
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


def load_help(g: GameWorld) -> None:
    """The help table, from the database: each entry once for each of its keywords, sorted; LoadError if there's
    none."""
    g.help_table.clear()
    for d in cast("list[game_json.HelpDocument]", g.world_store.all("help")):
        help.add_entry(g, game_json.help_text(d), d.min_level)
    if not g.help_table:
        raise LoadError(DATABASE, 0, "there is no help")
    mud_log(f"   {len(g.help_table):d} entries, {SIZEOF['help_index_element'] * len(g.help_table):d} bytes.")
    help.sort(g)


def reload_help(g: GameWorld) -> None:
    """load_help(), stopping the game if it fails (after a save, or the reload command)."""
    try:
        load_help(g)
    except LoadError as e:
        mud_log(f"SYSERR: {e.text()}")
        sys.exit(1)


def save_help(g: GameWorld) -> bool:
    """The help table, each entry once, in its order; False, and logged, if it couldn't be written."""
    documents = [game_json.help_document(e) for e in g.help_table if not e.duplicate]
    return stored(g, lambda: g.world_store.replace("help", documents), "SYSERR: Can't write the help.")


def load_socials(g: GameWorld) -> None:
    """The socials, from the database, into g; LoadError if one can't be read."""
    documents = cast("list[game_json.SocialDocument]", g.world_store.all("socials"))
    g.top_of_socialt += len(documents)
    mud_log(f"Social table contains {g.top_of_socialt} socials.")
    try:
        g.soc_mess_list = [game_json.social_from_document(d) for d in documents]
    except world_json.BadDocument as e:
        raise LoadError(DATABASE, 0, f"a social: {e}") from None
    g.top_of_socialt = len(documents) - 1


def load_socials_file(g: GameWorld) -> None:
    """The socials from their file (the new form, or the old if the config says), into g; LoadError if they can't be
    read (the import's)."""
    new_form = g.config_info.operation.use_new_socials
    socials.loads(g, files.open_text(SOCMESS_FILE_NEW if new_form else SOCMESS_FILE), new_form)


def save_socials(g: GameWorld) -> bool:
    documents = [game_json.social_document(s) for s in g.soc_mess_list[: g.top_of_socialt + 1]]
    return stored(g, lambda: g.world_store.replace("socials", documents), "SYSERR: Can't write the socials.")


def read_page(path: str) -> str | None:
    """The page at path, or None if it can't be read or is too long, as logged (the import's)."""
    try:
        text = files.read(path)
    except OSError:
        mud_log(f"SYSERR: reading {path}: {why_unreadable(path)}")
        return None
    return text_pages.loads(text, path)


def _page_text(g: GameWorld, keyword: str) -> str | None:
    """A page's text as its file had it, from the database; None if it has none."""
    found = cast("list[game_json.TextPageDocument]", g.world_store.all("text_pages"))
    return next((p.text for p in found if p.name == keyword), None)


def page_keyword(field: str) -> str:
    """The page that the GameWorld field holds."""
    return next(p[0] for p in PAGES if p[2] == field)


def reload_page(g: GameWorld, keyword: str) -> bool:
    """Reads the page again from the database, leaving what it held if it can't; False if it couldn't."""
    _, path, field, prune = next(p for p in PAGES if p[0] == keyword)
    raw = _page_text(g, keyword)
    if raw is None:
        mud_log(f"SYSERR: reading {path}: the database has no {keyword} page")
        return False
    text = text_pages.loads(raw, path)
    if text is None:
        return False
    setattr(g, field, prune_crlf(text) if prune else text)
    return True


def load_text_pages(g: GameWorld) -> None:
    for keyword, *_ in PAGES:
        reload_page(g, keyword)


def save_page(g: GameWorld, keyword: str, text: str) -> bool:
    """A page's text, as its file would have it, into the database; False, and logged, if it couldn't be."""
    document = game_json.TextPageDocument(name=keyword, text=text)
    return stored(g, lambda: g.world_store.save("text_pages", [document]), f"SYSERR: Can't write the {keyword} page.")


def load_levels(g: GameWorld) -> int:
    """The level tables, into g; 0, or -1 if they couldn't be read (as logged)."""
    try:
        reader = etc_reader(g, "levels")
    except LoadError:
        mud_log(f"SYSERR: Could not open level configuration file, error: {why_unreadable(LEVEL_CONFIG)}!")
        return -1
    return levels.loads(g, reader)


def load_context_help(g: GameWorld) -> None:
    """The OLC's context help, into g (no help for any context it hasn't); a damaged file is logged, and the contexts
    after where it breaks have none."""
    g.context_help_list = [NO_HELP] * (len(ContextHelp) + 1)  # init to "no help" string
    try:
        reader = etc_reader(g, "context_help")
    except LoadError:
        mud_log(f"No context help found : {why_unreadable(CONTEXT_HELP_FILE)}")
        return
    try:
        context_help.loads(g, reader)
    except LoadError as e:
        mud_log(f"SYSERR: {e.text()}; the contexts after it have no help.")


def _news(g: GameWorld) -> TextReader:
    """The news as its file had it; LoadError if there's none."""
    raw = _page_text(g, "news")
    if raw is None:
        raise LoadError(NEWS_FILE, 0, "the database has no news")
    return TextReader(NEWS_FILE, raw)


def news_entry(g: GameWorld, lookup: int) -> str | None:
    """The news entry numbered lookup, as shown, or None if there's none; LoadError if there's no news."""
    return news.entry(_news(g), lookup)


def news_list(g: GameWorld) -> tuple[int, str]:
    """How many news entries there are, and their headings, as listed; LoadError if there's no news."""
    return news.headings(_news(g))


def next_news_number(g: GameWorld) -> int:
    """The number the next news entry takes (0 if the numbering is broken); LoadError if there's no news."""
    return news.next_number(_news(g))


def add_news(g: GameWorld, entry: str) -> bool:
    """An entry added at the end of the news (as its file had it); False, and logged, if it couldn't be."""
    return save_page(g, "news", (_page_text(g, "news") or "") + entry)


def last_lines(path: str, wanted: int) -> str | None:
    """The last lines of the file at path, up to wanted, as the file command shows them; None if it can't be read."""
    try:
        return text_pages.last_lines(files.open_text(path), wanted)
    except LoadError:
        return None
