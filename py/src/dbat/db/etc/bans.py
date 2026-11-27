"""The banned sites, etc/badsites, as libs/dbat/src/db/etc/bans.cpp: "<no|new|select|all> <site> <date> <who banned
it>", any number of them, in the order they were banned. And the invalid names, misc/xnames: a name, or part of
one, a line."""

from __future__ import annotations

import os

from dbat.consts import BAN_ALL, BAN_FILE, BAN_NOT, BANNED_SITE_LENGTH, MAX_INVALID_NAMES, XNAME_FILE
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, ban_list_element
from dbat.util.log import mud_log

__all__ = ["BAN_TYPES", "Read_Invalid_List", "load_banned", "save_ban_list"]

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
