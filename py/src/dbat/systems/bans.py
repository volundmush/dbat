"""The banned sites, etc/badsites, as libs/dbat/src/db/etc/bans.cpp: "<no|new|select|all> <site> <date> <who banned
it>", any number of them, in the order they were banned. And the invalid names, misc/xnames: a name, or part of
one, a line."""

from __future__ import annotations

from dbat.consts import (
    BANNED_SITE_LENGTH,
    MAX_INPUT_LENGTH,
    MAX_NAME_LENGTH,
    AdminLevel,
    Ban,
    LogLevel,
)
from dbat.entities import Character
from dbat.structs import GameWorld, ban_list_element
from dbat.util.args import take_arg
from dbat.util.log import mudlog
from dbat.util.stringutils import asctime_text, str_eq_nocase, until_nul
lazy from dbat.net.session import GameSession
lazy from dbat.storage.etc import save_bans

__all__ = ["Valid_Name", "do_ban", "do_unban", "free_ban_list", "isbanned"]


def isbanned(g: GameWorld, hostname: str) -> Ban:
    """The strongest ban on a site that is part of hostname."""
    i = Ban.NONE
    if not hostname:
        return i
    host = hostname.lower()
    for node in g.ban_list:
        if node.site in host:  # if hostname is a substring
            i = max(i, node.type)
    return i


_BAN_LIST_FORMAT = "{:<40.40}  {:<8.8}  {:<10.10}  {:<16.16}\r\n"


def do_ban(ch: Character, argument: str) -> None:
    g = ch.world
    if not argument:
        if not g.ban_list:
            ch.send("No sites are banned.\r\n")
            return
        ch.send(_BAN_LIST_FORMAT, "Banned Site Name", "Ban Type", "Banned On", "Banned By")
        dashes = "---------------------------------"
        ch.send(_BAN_LIST_FORMAT, dashes, dashes, dashes, dashes)
        for node in g.ban_list:
            # quirk: nine characters of the date, as a ten-byte copy of it held
            timestr = asctime_text(node.date)[:9] if node.date else "Unknown"
            ch.send(_BAN_LIST_FORMAT, node.site, node.type.label, timestr, node.name)
        return

    flag, rest = take_arg(argument)
    site, rest = take_arg(rest)
    if not site or not flag:
        ch.send("Usage: ban {all | select | new} site_name\r\n")
        return
    if not (str_eq_nocase(flag, "select") or str_eq_nocase(flag, "all") or str_eq_nocase(flag, "new")):
        ch.send("Flag must be ALL, SELECT, or NEW.\r\n")
        return
    if any(str_eq_nocase(node.site, until_nul(site)) for node in g.ban_list):
        ch.send("That site has already been banned -- unban it to change the ban type.\r\n")
        return

    ban_node = ban_list_element()
    ban_node.site = until_nul(site)[:BANNED_SITE_LENGTH].lower()
    ban_node.name = until_nul(ch.display_name())[:MAX_NAME_LENGTH]
    ban_node.date = g.now()
    for kind in Ban:
        if str_eq_nocase(flag, kind.label):
            ban_node.type = kind
    g.ban_list.insert(0, ban_node)

    mudlog(g, LogLevel.NORMAL, max(AdminLevel.GOD, ch.invis_level), True, "{} has banned {} for {} players.",
           ch.display_name(), site, ban_node.type.label)  # fmt: skip
    ch.send("Site banned.\r\n")
    save_bans(g)


def do_unban(ch: Character, argument: str) -> None:
    g = ch.world
    site, _ = take_arg(argument)
    if not site:
        ch.send("A site to unban might help.\r\n")
        return
    ban_node = next((node for node in g.ban_list if str_eq_nocase(node.site, until_nul(site))), None)
    if ban_node is None:
        ch.send("That site is not currently banned.\r\n")
        return
    g.ban_list.remove(ban_node)
    ch.send("Site unbanned.\r\n")
    mudlog(g, LogLevel.NORMAL, max(AdminLevel.GOD, ch.invis_level), True, "{} removed the {}-player ban on {}.",
           ch.display_name(), ban_node.type.label, ban_node.site)  # fmt: skip
    save_bans(g)


def Valid_Name(g: GameWorld, newname: str, asking: GameSession) -> bool:
    """Whether newname may be a character's (or an account's): not a new character's being made in another session
    (a player with no idnum yet), with a vowel, and with nothing in the invalid list in it."""
    for dt in g.each_connection():
        ch = dt.character
        if dt is asking or ch is None or ch.is_npc() or ch.idnum:
            continue
        if ch.display_name() and str_eq_nocase(ch.display_name(), newname):
            return False
    # invalid if it has no vowels
    if not any(c in "aeiouyAEIOUY" for c in newname):
        return False
    # return valid if list doesn't exist
    if not g.invalid_list:
        return True
    # Does the desired name, in lower case (and as long as an input line), contain a string in the invalid list?
    lower = newname[: MAX_INPUT_LENGTH - 1].lower()
    return not any(part in lower for part in g.invalid_list)


def free_ban_list(g: GameWorld) -> None:
    g.ban_list.clear()
