"""The game's etc files: the config, the clock, the auction, the toplist, the bans and invalid names, the disabled
commands, the assemblies, the house control file and the mail (PYTHON_PORT.md §8.15)."""

from __future__ import annotations

import contextlib
import os
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field

from dbat.consts import (
    ASSEMBLIES_FILE,
    AUCTION_FILE,
    BAN_FILE,
    COPYOVER_FILE,
    DISABLED_FILE,
    HCONTROL_FILE,
    MAIL_FILE,
    TIME_FILE,
    XNAME_FILE,
)
from dbat.consts.config import DFLT_DIR
from dbat.entities import Object
from dbat.legacy import assemblies, auction, bans, config, copyover, disabled, hcontrol, mail, time_file, toplist
from dbat.legacy.copyover import Malformed as CopyoverMalformed
from dbat.legacy.copyover import Player as CopyoverPlayer
from dbat.legacy.copyover import Restrict as CopyoverRestrict
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.paths import PlayerFile, player_file, why_unreadable
from dbat.structs import GameWorld, House, TimeInfo
from dbat.util.log import mud_log
from dbat.vnum import room_vnum
lazy from dbat.commands.table import commands_table
lazy from dbat.systems.config import load_default_config

__all__ = [
    "CopyoverMalformed",
    "CopyoverPlayer",
    "CopyoverRestrict",
    "HouseFile",
    "delete_copyover",
    "load_assemblies",
    "load_auction",
    "load_bans",
    "load_config",
    "load_disabled",
    "load_house_control",
    "load_invalid_names",
    "load_mail",
    "load_toplist",
    "read_copyover",
    "read_time",
    "read_toplist_names",
    "save_assemblies",
    "save_auction",
    "save_bans",
    "save_disabled",
    "save_house_control",
    "save_mail",
    "save_time",
    "save_toplist",
    "write_copyover",
]


@dataclass(slots=True, eq=False)
class HouseFile:
    """dbat/house.hpp"""

    houses: list[House] = field(default_factory=lambda: [])
    missing: bool = False
    converted: bool = False


AUCTION_ROOM = room_vnum(80)


def load_config(g: GameWorld) -> None:
    """The defaults, then g.config_info.CONFFILE over them (or DFLT_DIR's, if it isn't where the game starts); the
    game stops if a setting can't be read."""
    load_default_config(g)
    try:
        reader = files.open_text(g.config_info.CONFFILE)
    except LoadError:
        try:
            reader = files.open_text(f"{DFLT_DIR}/{g.config_info.CONFFILE}")
        except LoadError:
            mud_log("SYSERR: Game Config File: {}: can't be opened", g.config_info.CONFFILE)
            return
    try:
        config.loads(g, reader)
    except LoadError as e:
        mud_log("SYSERR: {}", e.text())
        sys.exit(1)
    if not g.config_info.operation.DFLT_DIR:  # an empty DFLT_DIR line
        g.config_info.operation.DFLT_DIR = DFLT_DIR


def read_time(g: GameWorld, beginning: int) -> int:
    """etc/time, into g; returns the beginning of the game's time (beginning, if the file doesn't say)."""
    try:
        text = files.read(TIME_FILE)
    except OSError:
        mud_log("SYSERR: Can't read from '{}' time file.", TIME_FILE)
        return beginning
    return time_file.loads(g, text, beginning)


def save_time(g: GameWorld, when: TimeInfo) -> None:
    """The time in when, and the counters, to etc/time."""
    files.replace(TIME_FILE, time_file.dumps(g, when))


def save_auction(g: GameWorld) -> None:
    room = g.rooms.find(AUCTION_ROOM)
    objects = [] if room is None else [o for i in room.contents.ids() if (o := g.objects.find(i)) is not None]
    files.replace(AUCTION_FILE, auction.dumps(objects))


def load_auction(obj: Object) -> None:
    """obj's auction, if the file has one for it: its seller, bids and when it ends."""
    try:
        reader = files.open_text(AUCTION_FILE)
    except LoadError:
        mud_log("SYSERR: Can't read from '{}' auction file.", AUCTION_FILE)
        return
    auction.load_into(obj, reader)


def _toplist_path() -> str | None:
    return player_file(PlayerFile.INTRO, "toplist", quiet=True)


def load_toplist(g: GameWorld) -> None:
    path = _toplist_path()
    try:
        if path is None:
            raise LoadError("", 0, "")
        reader = files.open_text(path)
    except LoadError:
        mud_log("ERROR: Toplist file does not exist.")
        return
    g.TOPLOADED = 1
    toplist.loads(g, reader)


def save_toplist(g: GameWorld) -> None:
    path = _toplist_path()
    if path is None:
        return
    if not files.replace(path, toplist.dumps(g)):
        mud_log("ERROR: could not save Toplist File, {}.", path)


def load_bans(g: GameWorld) -> None:
    g.ban_list.clear()
    try:
        text = files.read(BAN_FILE)
    except OSError:
        if os.path.exists(BAN_FILE):
            mud_log("SYSERR: Unable to open banfile '{}': {}", BAN_FILE, why_unreadable(BAN_FILE))
        else:
            mud_log("   Ban file '{}' doesn't exist.", BAN_FILE)
        return
    g.ban_list[:] = bans.loads(text)


def save_bans(g: GameWorld) -> None:
    files.replace(BAN_FILE, bans.dumps(g.ban_list))


def load_invalid_names(g: GameWorld) -> None:
    """misc/xnames, into g; LoadError if it holds too many names."""
    try:
        reader = files.open_text(XNAME_FILE)
    except LoadError:
        mud_log("SYSERR: Unable to open '{}' for reading", XNAME_FILE)
        return
    g.invalid_list.clear()
    g.invalid_list[:] = bans.invalid_names(reader)


def load_disabled(g: GameWorld) -> None:
    g.disabled.clear()
    g.disabled_unknown.clear()
    try:
        reader = files.open_text(DISABLED_FILE)
    except LoadError:
        return  # No disabled file.. no disabled commands.
    g.disabled[:], g.disabled_unknown[:] = disabled.loads(reader, commands_table())  # (read before g.commands is)


def save_disabled(g: GameWorld) -> None:
    if not g.disabled and not g.disabled_unknown:  # delete file if no commands are disabled
        with contextlib.suppress(OSError):
            os.remove(DISABLED_FILE)
        return
    files.replace(DISABLED_FILE, disabled.dumps(g.disabled, g.disabled_unknown))


def load_assemblies(g: GameWorld) -> None:
    try:
        reader = files.open_text(ASSEMBLIES_FILE)
    except LoadError:
        mud_log("SYSERR: assemblyBootAssemblies(): Couldn't open file '{}' for reading.", ASSEMBLIES_FILE)
        return
    assemblies.loads(g, reader)


def save_assemblies(g: GameWorld) -> None:
    files.replace(ASSEMBLIES_FILE, assemblies.dumps(g))


def load_house_control() -> HouseFile:
    """The houses etc/hcontrol holds (missing, if there's no such file); LoadError if it can't be read."""
    got = HouseFile()
    try:
        reader = files.open_text(HCONTROL_FILE)
    except LoadError:
        got.missing = True
        return got
    if hcontrol.is_binary(reader.text):
        if reader.text:
            raise NotImplementedError("the old binary house control file: convert it with the C++ server first")
        got.converted = True
        return got
    got.houses = hcontrol.loads(reader)
    return got


def save_house_control(g: GameWorld) -> None:
    """Saves the house control information, keeping what it held before as etc/hcontrol.bak."""
    files.replace(HCONTROL_FILE, hcontrol.dumps(g.houses), True)


def save_mail(g: GameWorld, backup: bool = False) -> bool:
    return files.replace(MAIL_FILE, mail.dumps(g.mail), backup)


def load_mail(g: GameWorld) -> bool:
    """Reads every letter waiting, at boot; False if the file is corrupt (mail is then disabled)."""
    try:
        reader = files.open_text(MAIL_FILE)
    except LoadError:
        mud_log("   Mail file non-existant... creating new file.")
        save_mail(g)
        return True

    text = reader.text
    converted = False
    if mail.is_binary(text):
        if text:
            raise NotImplementedError("the old binary mail file: convert it with the C++ server first")
        g.mail = []
        converted = True
    else:
        try:
            g.mail = mail.loads(reader)
        except LoadError as e:
            mud_log("SYSERR: {}", e.text())
            mud_log("SYSERR: Error booting mail system -- Mail file corrupt!")
            mud_log("SYSERR: Mail disabled!")
            return False

    mud_log("   {:d} bytes read.", len(files.encode(text)))
    if converted:
        if not save_mail(g, True):
            mud_log("SYSERR: Mail disabled! Unable to write mail file '{}'.", MAIL_FILE)
            return False
        mud_log("Converted {} from the old binary format ({:d} letters); the old file is kept as {}.bak", MAIL_FILE,
                len(g.mail), MAIL_FILE)  # fmt: skip
    mud_log("   Mail file read -- {:d} messages.", len(g.mail))
    return True


def read_toplist_names() -> list[str] | None:
    """The toplist's names, by place, as the toplist command shows them; None if there's no file."""
    path = _toplist_path()
    try:
        return toplist.names(files.open_text(path if path is not None else ""))
    except LoadError:
        return None


def read_copyover() -> Iterator[CopyoverPlayer | CopyoverMalformed | CopyoverRestrict]:
    """Who to bring back after a copyover, read from its file, which is then deleted (in case the recovery crashes);
    LoadError if it can't be read."""
    reader = files.open_text(COPYOVER_FILE)
    delete_copyover()
    return copyover.loads(reader)


def write_copyover(players: list[CopyoverPlayer], restrict: int) -> bool:
    return files.replace(COPYOVER_FILE, copyover.dumps(players, restrict))


def delete_copyover() -> None:
    with contextlib.suppress(OSError):
        os.remove(COPYOVER_FILE)
