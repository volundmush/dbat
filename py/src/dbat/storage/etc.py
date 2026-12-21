"""The game's etc files, in the database: the config, the clock, the auction, the toplist, the bans and invalid
names, the disabled commands, the assemblies, the house control file and the mail (PORT_HISTORY.md §8.15; M1b and
M2c). The game still reads and writes each as its file's text (dbat.legacy), which storage/etc_json.py keeps as a
document by name."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import cast

from dbat.consts import (
    ASSEMBLIES_FILE,
    AUCTION_FILE,
    BAN_FILE,
    MAIL_FILE,
    TIME_FILE,
    XNAME_FILE,
)
from dbat.consts.config import DFLT_DIR
from dbat.entities import Object
from dbat.legacy import assemblies, auction, bans, config, disabled, hcontrol, mail, time_file, toplist
from dbat.legacy.text import TextReader
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.structs import GameWorld, House, TimeInfo
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum, room_vnum
lazy from dbat.commands.table import commands_table
lazy from dbat.entities.assemblies import assemblyAddComponent, assemblyCreate
lazy from dbat.storage import etc_json, game_json  # lazy: pydantic
lazy from dbat.storage.world import DATABASE, stored
lazy from dbat.storage.world_store import WorldKind
lazy from dbat.systems.config import load_default_config
lazy from dbat.value_semantics import assign

__all__ = [
    "HouseFile",
    "etc_reader",
    "load_assemblies",
    "load_assemblies_file",
    "load_auction",
    "load_bans",
    "load_config",
    "load_config_file",
    "load_disabled",
    "load_house_control",
    "load_invalid_names",
    "load_mail",
    "load_toplist",
    "read_time",
    "read_toplist_names",
    "save_assemblies",
    "save_auction",
    "save_bans",
    "save_config",
    "save_disabled",
    "save_house_control",
    "save_mail",
    "save_time",
    "save_toplist",
]


@dataclass(slots=True, eq=False)
class HouseFile:
    """dbat/house.hpp"""

    houses: list[House] = field(default_factory=lambda: [])
    missing: bool = False
    converted: bool = False


AUCTION_ROOM = room_vnum(80)


def load_config(g: GameWorld) -> None:
    """The defaults, then the database's configuration over them (cedit's options); the game stops if it can't be
    read."""
    load_default_config(g)
    found = g.world_store.all("config")
    if not found:
        mud_log("SYSERR: the database has no configuration: the defaults are used.")
        return
    try:
        install = game_json.config_from_document(g, found[0])
    except game_json.BadDocument as e:
        mud_log(f"SYSERR: {DATABASE}: the configuration: {e}")
        sys.exit(1)
    install.CONFFILE = g.config_info.CONFFILE
    assign(g.config_info, install)
    if not g.config_info.operation.DFLT_DIR:  # an empty DFLT_DIR line
        g.config_info.operation.DFLT_DIR = DFLT_DIR


def save_config(g: GameWorld) -> bool:
    """The configuration into the database; False, and logged, if it couldn't be."""
    document = game_json.config_document(g)
    return stored(g, lambda: g.world_store.replace("config", [document]), "SYSERR: Can't write the configuration.")


def load_config_file(g: GameWorld) -> None:
    """The defaults, then g.config_info.CONFFILE over them (or DFLT_DIR's, if it isn't where the game starts); the
    game stops if a setting can't be read (the import's, and the files driver's)."""
    load_default_config(g)
    try:
        reader = files.open_text(g.config_info.CONFFILE)
    except LoadError:
        try:
            reader = files.open_text(f"{DFLT_DIR}/{g.config_info.CONFFILE}")
        except LoadError:
            mud_log(f"SYSERR: Game Config File: {g.config_info.CONFFILE}: can't be opened")
            return
    try:
        config.loads(g, reader)
    except LoadError as e:
        mud_log(f"SYSERR: {e.text()}")
        sys.exit(1)
    if not g.config_info.operation.DFLT_DIR:  # an empty DFLT_DIR line
        g.config_info.operation.DFLT_DIR = DFLT_DIR


def _etc_text(g: GameWorld, kind: WorldKind) -> str | None:
    """The kind's file's text, from its document in the database; None if there's none."""
    found = g.world_store.all(kind)
    return None if not found else etc_json.ETC_FILES[kind][2](found[0])


def etc_reader(g: GameWorld, kind: WorldKind) -> TextReader:
    """The kind's file's text from the database, to read as the file; LoadError if there's none."""
    path = etc_json.ETC_FILES[kind][0]
    text = _etc_text(g, kind)
    if text is None:
        raise LoadError(path, 0, f"the database has no {path}")
    return TextReader(path, text)


def _save(g: GameWorld, kind: WorldKind, text: str) -> bool:
    """The kind's file's text into the database, as its document; False, and logged, if it couldn't be."""
    path, document, _ = etc_json.ETC_FILES[kind]
    made = document(text)
    return stored(g, lambda: g.world_store.replace(kind, [made]), f"SYSERR: Can't write {path}.")


def _remove(g: GameWorld, kind: WorldKind) -> bool:
    return stored(g, lambda: g.world_store.replace(kind, []), f"SYSERR: Can't remove {etc_json.ETC_FILES[kind][0]}.")


def read_time(g: GameWorld, beginning: int) -> int:
    """The clock, into g; returns the beginning of the game's time (beginning, if the database doesn't say)."""
    text = _etc_text(g, "time")
    if text is None:
        mud_log(f"SYSERR: Can't read from '{TIME_FILE}' time file.")
        return beginning
    return time_file.loads(g, text, beginning)


def save_time(g: GameWorld, when: TimeInfo) -> None:
    """The time in when, and the counters."""
    _save(g, "time", time_file.dumps(g, when))


def save_auction(g: GameWorld) -> None:
    room = g.rooms.find(AUCTION_ROOM)
    objects = [] if room is None else [o for i in room.contents.ids() if (o := g.objects.find(i)) is not None]
    _save(g, "auction", auction.dumps(objects))


def load_auction(obj: Object) -> None:
    """obj's auction, if the database has one for it: its seller, bids and when it ends."""
    try:
        reader = etc_reader(obj.world, "auction")
    except LoadError:
        mud_log(f"SYSERR: Can't read from '{AUCTION_FILE}' auction file.")
        return
    auction.load_into(obj, reader)


def load_toplist(g: GameWorld) -> None:
    try:
        reader = etc_reader(g, "toplist")
    except LoadError:
        mud_log("ERROR: Toplist file does not exist.")
        return
    g.TOPLOADED = 1
    toplist.loads(g, reader)


def save_toplist(g: GameWorld) -> None:
    if not _save(g, "toplist", toplist.dumps(g)):
        mud_log(f"ERROR: could not save Toplist File, {etc_json.TOPLIST_FILE}.")


def load_bans(g: GameWorld) -> None:
    g.ban_list.clear()
    text = _etc_text(g, "bans")
    if text is None:
        mud_log(f"   Ban file '{BAN_FILE}' doesn't exist.")
        return
    g.ban_list[:] = bans.loads(text)


def save_bans(g: GameWorld) -> None:
    _save(g, "bans", bans.dumps(g.ban_list))


def load_invalid_names(g: GameWorld) -> None:
    """The invalid names, into g; LoadError if there are too many."""
    try:
        reader = etc_reader(g, "invalid_names")
    except LoadError:
        mud_log(f"SYSERR: Unable to open '{XNAME_FILE}' for reading")
        return
    g.invalid_list.clear()
    g.invalid_list[:] = bans.invalid_names(reader)


def load_disabled(g: GameWorld) -> None:
    g.disabled.clear()
    g.disabled_unknown.clear()
    try:
        reader = etc_reader(g, "disabled")
    except LoadError:
        return  # none.. no disabled commands.
    g.disabled[:], g.disabled_unknown[:] = disabled.loads(reader, commands_table())  # (read before g.commands is)


def save_disabled(g: GameWorld) -> None:
    if not g.disabled and not g.disabled_unknown:  # none, if no commands are disabled
        _remove(g, "disabled")
        return
    _save(g, "disabled", disabled.dumps(g.disabled, g.disabled_unknown))


def load_assemblies(g: GameWorld) -> None:
    """The assemblies, from the database (after the objects: a component's must be there)."""
    for d in cast("list[game_json.AssemblyDocument]", g.world_store.all("assemblies")):
        product = game_json.assembly_product(d)
        if not assemblyCreate(g, product, game_json.assembly_type(d)):
            continue
        for c in d.components:
            assemblyAddComponent(g, product, obj_vnum(c.object), c.extract, c.in_the_room)


def save_assemblies(g: GameWorld) -> bool:
    documents = [game_json.assembly_document(a) for a in g.assemblies]
    return stored(g, lambda: g.world_store.replace("assemblies", documents), "SYSERR: Can't write the assemblies.")


def load_assemblies_file(g: GameWorld) -> None:
    """The import's."""
    try:
        reader = files.open_text(ASSEMBLIES_FILE)
    except LoadError:
        mud_log(f"SYSERR: assemblyBootAssemblies(): Couldn't open file '{ASSEMBLIES_FILE}' for reading.")
        return
    assemblies.loads(g, reader)


def load_house_control(g: GameWorld) -> HouseFile:
    """The houses the house control file holds (missing, if the database has none); LoadError if it can't be
    read."""
    got = HouseFile()
    try:
        reader = etc_reader(g, "house_control")
    except LoadError:
        got.missing = True
        return got
    if hcontrol.is_binary(reader.text):
        if reader.text:
            raise NotImplementedError("the old binary house control file: convert it with the C++ server first")
        got.converted = True
        return got
    got.houses = hcontrol.loads(g, reader)
    return got


def save_house_control(g: GameWorld) -> None:
    """Saves the house control information."""
    _save(g, "house_control", hcontrol.dumps(g, g.houses))


def save_mail(g: GameWorld) -> bool:
    return _save(g, "mail", mail.dumps(g.mail))


def load_mail(g: GameWorld) -> bool:
    """Reads every letter waiting, at boot; False if the mail is damaged (mail is then disabled)."""
    try:
        reader = etc_reader(g, "mail")
    except LoadError:
        mud_log("   Mail file non-existent... creating new file.")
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
            mud_log(f"SYSERR: {e.text()}")
            mud_log("SYSERR: Error booting mail system -- Mail file corrupt!")
            mud_log("SYSERR: Mail disabled!")
            return False

    mud_log(f"   {len(files.encode(text))} bytes read.")
    if converted:
        if not save_mail(g):
            mud_log(f"SYSERR: Mail disabled! Unable to write mail file '{MAIL_FILE}'.")
            return False
        mud_log(f"Converted {MAIL_FILE} from the old binary format ({len(g.mail)} letters).")
    mud_log(f"   Mail file read -- {len(g.mail)} messages.")
    return True


def read_toplist_names(g: GameWorld) -> list[str] | None:
    """The toplist's names, by place, as the toplist command shows them; None if there's no toplist."""
    try:
        return toplist.names(etc_reader(g, "toplist"))
    except LoadError:
        return None
