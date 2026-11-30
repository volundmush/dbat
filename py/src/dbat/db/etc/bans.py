"""The banned sites, etc/badsites, as libs/dbat/src/db/etc/bans.cpp: "<no|new|select|all> <site> <date> <who banned
it>", any number of them, in the order they were banned. And the invalid names, misc/xnames: a name, or part of
one, a line."""

from __future__ import annotations

import os

from dbat.consts import (
    ADMLVL_GOD,
    BAN_ALL,
    BAN_FILE,
    BAN_NEW,
    BAN_NOT,
    BANNED_SITE_LENGTH,
    LOG_NRM,
    MAX_INPUT_LENGTH,
    MAX_INVALID_NAMES,
    MAX_NAME_LENGTH,
    XNAME_FILE,
)
from dbat.entities import Character
from dbat.entities.accessors import char_get_invis_level
from dbat.entities.character_utils import char_get_name, send_to_char
from dbat.entities.characters import desc_is_playing
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_desc
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, ban_list_element
from dbat.util.args import take_arg
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import asctime_text, str_eq_nocase, until_nul

__all__ = [
    "BAN_TYPES",
    "Read_Invalid_List",
    "Valid_Name",
    "do_ban",
    "do_unban",
    "free_ban_list",
    "isbanned",
    "load_banned",
    "save_ban_list",
]

BAN_TYPES = ("no", "new", "select", "all", "ERROR")


def load_banned(g: GameWorld) -> None:
    g.ban_list = None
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
        for i in range(BAN_NOT, BAN_ALL + 1):
            if type_ == BAN_TYPES[i]:
                node.type = i
        node.next = g.ban_list
        g.ban_list = node


def save_ban_list(g: GameWorld) -> None:
    out = text_writer(BAN_FILE)
    nodes: list[ban_list_element] = []
    node = g.ban_list
    while node is not None:
        nodes.append(node)
        node = node.next
    for n in reversed(nodes):  # the list is newest first; the file, oldest
        out.write(f"{BAN_TYPES[n.type]} {n.site} {n.date:d} {n.name}\n")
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


def isbanned(g: GameWorld, hostname: str) -> int:
    """The strongest ban on a site that is part of hostname, or 0."""
    i = 0
    if not hostname:
        return 0
    host = hostname.lower()
    node = g.ban_list
    while node is not None:
        if node.site in host:  # if hostname is a substring
            i = max(i, node.type)
        node = node.next
    return i


_BAN_LIST_FORMAT = "{:<40.40}  {:<8.8}  {:<10.10}  {:<16.16}\r\n"


def do_ban(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    if not argument:
        if g.ban_list is None:
            send_to_char(g, ch, "No sites are banned.\r\n")
            return
        send_to_char(g, ch, _BAN_LIST_FORMAT, "Banned Site Name", "Ban Type", "Banned On", "Banned By")
        dashes = "---------------------------------"
        send_to_char(g, ch, _BAN_LIST_FORMAT, dashes, dashes, dashes, dashes)
        node = g.ban_list
        while node is not None:
            # quirk: nine characters of the date, as a ten-byte copy of it held
            timestr = asctime_text(node.date)[:9] if node.date else "Unknown"
            send_to_char(g, ch, _BAN_LIST_FORMAT, node.site, BAN_TYPES[node.type], timestr, node.name)
            node = node.next
        return

    flag, rest = take_arg(argument)
    site, rest = take_arg(rest)
    if not site or not flag:
        send_to_char(g, ch, "Usage: ban {all | select | new} site_name\r\n")
        return
    if not (str_eq_nocase(flag, "select") or str_eq_nocase(flag, "all") or str_eq_nocase(flag, "new")):
        send_to_char(g, ch, "Flag must be ALL, SELECT, or NEW.\r\n")
        return
    node = g.ban_list
    while node is not None:
        if str_eq_nocase(node.site, until_nul(site)):
            send_to_char(g, ch, "That site has already been banned -- unban it to change the ban type.\r\n")
            return
        node = node.next

    ban_node = ban_list_element()
    ban_node.site = until_nul(site)[:BANNED_SITE_LENGTH].lower()
    ban_node.name = until_nul(char_get_name(ch))[:MAX_NAME_LENGTH]
    ban_node.date = game_now(g)
    for i in range(BAN_NEW, BAN_ALL + 1):
        if str_eq_nocase(flag, BAN_TYPES[i]):
            ban_node.type = i
    ban_node.next = g.ban_list
    g.ban_list = ban_node

    mudlog(g, LOG_NRM, max(ADMLVL_GOD, char_get_invis_level(g, ch)), True, "{} has banned {} for {} players.",
           char_get_name(ch), site, BAN_TYPES[ban_node.type])  # fmt: skip
    send_to_char(g, ch, "Site banned.\r\n")
    save_ban_list(g)


def do_unban(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    site, _ = take_arg(argument)
    if not site:
        send_to_char(g, ch, "A site to unban might help.\r\n")
        return
    ban_node = g.ban_list
    while ban_node is not None and not str_eq_nocase(ban_node.site, until_nul(site)):
        ban_node = ban_node.next
    if ban_node is None:
        send_to_char(g, ch, "That site is not currently banned.\r\n")
        return
    # REMOVE_FROM_LIST
    if g.ban_list is ban_node:
        g.ban_list = ban_node.next
    else:
        before = g.ban_list
        while before is not None and before.next is not ban_node:
            before = before.next
        if before is not None:
            before.next = ban_node.next
    send_to_char(g, ch, "Site unbanned.\r\n")
    mudlog(g, LOG_NRM, max(ADMLVL_GOD, char_get_invis_level(g, ch)), True, "{} removed the {}-player ban on {}.",
           char_get_name(ch), BAN_TYPES[ban_node.type], ban_node.site)  # fmt: skip
    save_ban_list(g)


def Valid_Name(g: GameWorld, newname: str) -> bool:
    """Whether newname may be a character's: not being made on another connection (a creating character's idnum is
    -1), with a vowel, and with nothing in the invalid list in it."""
    for dt in each_desc(g):
        ch = dt.character
        if ch is not None and char_get_name(ch) and str_eq_nocase(char_get_name(ch), newname) and ch.idnum == -1:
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
    g.ban_list = None
