"""What the game's named tables' entries are known by, in the history and the admin panel (without pydantic, for the
telnet editors): a help entry by its first keyword, a social by its command. Where two share one (a few help entries
do), the later in the table is known as "ARMOR~2", and so on."""

from __future__ import annotations

from collections import Counter

from dbat.structs import GameWorld, HelpEntry, SocialMessages

__all__ = ["help_entries", "help_entry", "help_key", "social_key", "socials_keyed"]


def _keyed[T](items: list[tuple[str, T]]) -> dict[str, T]:
    """Each item by its name, a name's second and later ones by "name~2" and on."""
    seen: Counter[str] = Counter()
    out: dict[str, T] = {}
    for name, item in items:
        seen[name] += 1
        out[name if seen[name] == 1 else f"{name}~{seen[name]}"] = item
    return out


def help_entries(g: GameWorld) -> dict[str, HelpEntry]:
    """Each help entry by its key. (The table holds an entry once for each keyword; the first is the entry, which is
    what's saved.)"""
    return _keyed([(h.keywords, h) for h in g.help_table if not h.duplicate])


def help_entry(g: GameWorld, key: str) -> HelpEntry | None:
    return help_entries(g).get(key)


def help_key(g: GameWorld, found: HelpEntry | None = None, text: str | None = None) -> str | None:
    """The key of the entry that is `found`, or else whose text is `text`, if there is one."""
    return next((k for k, h in help_entries(g).items() if h is found or (text is not None and h.entry == text)), None)


def socials_keyed(g: GameWorld) -> dict[str, SocialMessages]:
    return _keyed([(s.command, s) for s in g.soc_mess_list[: g.top_of_socialt + 1]])


def social_key(g: GameWorld, found: SocialMessages) -> str | None:
    return next((k for k, s in socials_keyed(g).items() if s is found), None)
