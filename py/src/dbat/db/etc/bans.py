"""The banned sites, etc/badsites, as libs/dbat/src/db/etc/bans.cpp: "<no|new|select|all> <site> <date> <who banned
it>", any number of them, in the order they were banned. And the invalid names, misc/xnames: a name, or part of
one, a line."""

from __future__ import annotations

import os

from dbat.consts import (
    BAN_FILE,
    BANNED_SITE_LENGTH,
    MAX_INPUT_LENGTH,
    MAX_INVALID_NAMES,
    MAX_NAME_LENGTH,
    XNAME_FILE,
    AdminLevel,
    Ban,
    LogLevel,
)
from dbat.entities import Character
from dbat.entities.characters import desc_is_playing
from dbat.entities.game_world import game_now
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, ban_list_element
from dbat.util.args import take_arg
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import asctime_text, str_eq_nocase, until_nul

__all__ = [
    "Read_Invalid_List",
    "Valid_Name",
    "do_ban",
    "do_unban",
    "free_ban_list",
    "isbanned",
    "load_banned",
    "save_ban_list",
]


def load_banned(g: GameWorld) -> None:
    g.ban_list.clear()
    try:
        reader = text_reader.open(BAN_FILE)
    except load_error:
        if os.path.exists(BAN_FILE):
            mud_log("SYSERR: Unable to open banfile '{}': {}", BAN_FILE, why_unreadable(BAN_FILE))
        else:
            mud_log("   Ban file '{}' doesn't exist.", BAN_FILE)
        return
    # the whole file is one run of words, read four at a time until four can't be (quirk: line ends don't count)
    f = fields(reader.text)
    while True:
        before = f.count
        type_ = f.word("", 99)
        site = f.word("", BANNED_SITE_LENGTH)
        date = f.number(0)
        name = f.word("", 20)
        if f.count != before + 4:
            break
        node = ban_list_element(site=site, name=name, date=date)
        for kind in Ban:
            if type_ == kind.label:
                node.type = kind
        g.ban_list.insert(0, node)


def save_ban_list(g: GameWorld) -> None:
    out = text_writer(BAN_FILE)
    for n in reversed(g.ban_list):  # the list is newest first; the file, oldest
        out.write(f"{n.type.label} {n.site} {n.date:d} {n.name}\n")
    out.commit()


def Read_Invalid_List(g: GameWorld) -> None:
    """misc/xnames; load_error if it holds too many names."""
    try:
        reader = text_reader.open(XNAME_FILE)
    except load_error:
        mud_log("SYSERR: Unable to open '{}' for reading", XNAME_FILE)
        return
    g.invalid_list.clear()
    while (line := reader.line()) is not None:
        if len(g.invalid_list) >= MAX_INVALID_NAMES:
            raise reader.fail("too many invalid names; change MAX_INVALID_NAMES in ban.hpp")
        g.invalid_list.append(line)
    if len(g.invalid_list) >= MAX_INVALID_NAMES:  # quirk: a full list is too many, as the old reader found
        raise reader.fail("too many invalid names; change MAX_INVALID_NAMES in ban.hpp")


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
    ban_node.date = game_now(g)
    for kind in Ban:
        if str_eq_nocase(flag, kind.label):
            ban_node.type = kind
    g.ban_list.insert(0, ban_node)

    mudlog(g, LogLevel.NORMAL, max(AdminLevel.GOD, ch.invis_level), True, "{} has banned {} for {} players.",
           ch.display_name(), site, ban_node.type.label)  # fmt: skip
    ch.send("Site banned.\r\n")
    save_ban_list(g)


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
    save_ban_list(g)


def Valid_Name(g: GameWorld, newname: str) -> bool:
    """Whether newname may be a character's: not being made on another connection (a creating character's idnum is
    -1), with a vowel, and with nothing in the invalid list in it."""
    for dt in g.each_connection():
        ch = dt.character
        if ch is not None and ch.display_name() and str_eq_nocase(ch.display_name(), newname) and ch.idnum == -1:
            return desc_is_playing(dt)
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
