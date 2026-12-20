"""The game's tables the admin panel edits, as documents: help entries, socials and assemblies (as hedit, aedit and
assedit edit them), the game's configuration (cedit's), its text pages (tedit's) and its houses (hsedit's). They are
still saved in their own files' forms (storage/text.py, storage/etc.py, etc/config, text/, etc/hcontrol); these are
what the panel reads and writes, and what the history keeps.

A help entry is known by its first keyword, a social by its command (storage/game_keys.py); an assembly by the object
it makes; a text page by tedit's name for it ("motd"); the configuration, which is one, as "game"; a house by its
room.

The configuration's document is made from cedit's options (olc/cedit.py's CEDIT_OPTIONS), a property for each by its
key in etc/config: a room as its number (-1: none, where it may be), the creation method by name, a message without its
line end."""

from __future__ import annotations

import copy
from typing import Any, cast

from pydantic import BaseModel, create_model

from dbat.consts import AssemblyType, CreationMethod, Direction, HouseFlag, HouseMode, Position
from dbat.olc.cedit import CEDIT_OPTIONS, ConfigOption, OptionType
from dbat.olc.tedit import TEDIT_FILES
from dbat.storage.world_json import (
    BadDocument,
    FileModel,
    file_text,
    flag_names,
    flags_named,
    member_named,
    name_of,
)
from dbat.structs import Assembly, Config, GameWorld, HelpEntry, House, SocialMessages
from dbat.util.args import take_quoted
from dbat.vnum import obj_vnum, raw_or_none, room_vnum

__all__ = [
    "CONFIG_KEY",
    "MESSAGES",
    "PAGES",
    "AssemblyDocument",
    "ComponentFile",
    "ConfigDocument",
    "HelpDocument",
    "HouseDocument",
    "SocialDocument",
    "TextDocument",
    "TextPageDocument",
    "assembly_document",
    "assembly_product",
    "assembly_type",
    "config_document",
    "config_from_document",
    "first_keyword",
    "help_document",
    "help_text",
    "house_document",
    "house_from_document",
    "social_document",
    "social_from_document",
    "text_document",
]

# A social's messages, by their fields' names (each None if it hasn't one)
MESSAGES = ("char_no_arg", "others_no_arg", "not_found", "char_auto", "others_auto", "char_found", "others_found",
            "vict_found", "char_body_found", "others_body_found", "vict_body_found", "char_obj_found",
            "others_obj_found")  # fmt: skip


class HelpDocument(FileModel):
    keywords: str  # its keywords line: words, or "words in quotes" as one; the first is what it's known by
    text: str = ""  # what follows that line
    min_level: int = 0


class SocialDocument(FileModel):
    command: str
    sort_as: str = ""
    hide: bool = False  # shown even to whom can't see who does it
    min_char_position: str = "dead"
    min_victim_position: str = "dead"
    min_level_char: int = 0
    char_no_arg: str | None = None
    others_no_arg: str | None = None
    not_found: str | None = None
    char_auto: str | None = None
    others_auto: str | None = None
    char_found: str | None = None
    others_found: str | None = None
    vict_found: str | None = None
    char_body_found: str | None = None
    others_body_found: str | None = None
    vict_body_found: str | None = None
    char_obj_found: str | None = None
    others_obj_found: str | None = None


class ComponentFile(FileModel):
    object: int
    extract: bool = True  # used up in the making
    in_the_room: bool = False  # in the room, not carried


class AssemblyDocument(FileModel):
    product: int  # the object made
    type: str = "make"
    components: list[ComponentFile] = []


# ---- help ----


def first_keyword(keywords: str) -> str:
    """The first of a keywords line's words (or of its "words in quotes")."""
    word, _ = take_quoted(keywords)
    return word


def help_document(entry: HelpEntry) -> HelpDocument:
    keywords, _, text = entry.entry.partition("\r\n")
    return HelpDocument(keywords=file_text(keywords), text=file_text(text), min_level=entry.min_level)


def help_text(document: HelpDocument) -> str:
    """The entry's text as the table holds it: its keywords line first, and "\r\n" line ends, the last line ended too
    (the file's level line, "#0", must start a line of its own)."""
    text = document.text.replace("\r\n", "\n").replace("\n", "\r\n")
    if text and not text.endswith("\r\n"):
        text += "\r\n"
    return f"{document.keywords.strip()}\r\n{text}"


# ---- socials ----


def social_document(s: SocialMessages) -> SocialDocument:
    messages = {name: None if getattr(s, name) is None else file_text(getattr(s, name)) for name in MESSAGES}
    return SocialDocument(command=s.command, sort_as=s.sort_as, hide=bool(s.hide),
                          min_char_position=name_of(s.min_char_position),
                          min_victim_position=name_of(s.min_victim_position), min_level_char=s.min_level_char,
                          **messages)  # fmt: skip


def social_from_document(document: SocialDocument) -> SocialMessages:
    """The social as the document has it; BadDocument if it can't be."""
    s = SocialMessages(
        command=document.command,
        sort_as=document.sort_as or document.command,
        hide=int(document.hide),
        min_level_char=document.min_level_char,
        min_char_position=member_named(Position, document.min_char_position, "position"),
        min_victim_position=member_named(Position, document.min_victim_position, "position"),
    )
    for name in MESSAGES:
        setattr(s, name, getattr(document, name) or None)  # (nothing is none, as aedit takes it)
    return s


# ---- assemblies ----


def assembly_document(a: Assembly) -> AssemblyDocument:
    return AssemblyDocument(product=a.lVnum.value, type=name_of(a.uchAssemblyType),
                            components=[ComponentFile(object=c.lVnum.value, extract=c.bExtract, in_the_room=c.bInRoom)
                                        for c in a.components])  # fmt: skip


def assembly_type(document: AssemblyDocument) -> AssemblyType:
    return member_named(AssemblyType, document.type, "assembly type")


def assembly_product(document: AssemblyDocument) -> obj_vnum:
    return obj_vnum(document.product)


# ---- the configuration ----

CONFIG_KEY = "game"  # (the configuration is one)

_TYPES: dict[OptionType, type] = {
    OptionType.BOOL: bool, OptionType.INT: int, OptionType.ROOM: int, OptionType.METHOD: str, OptionType.PORT: int,
    OptionType.FLOAT: float, OptionType.MSG: str, OptionType.STR: str, OptionType.TEXT: str,
}  # fmt: skip


def _config_fields() -> dict[str, Any]:
    return {o.key: (_TYPES[o.type], ...) for o in CEDIT_OPTIONS}


ConfigDocument = cast("type[BaseModel]", create_model("ConfigDocument", __base__=FileModel, **_config_fields()))


def _option_value(g: GameWorld, o: ConfigOption, c: Config) -> object:
    match o.type:
        case OptionType.ROOM:
            return o.room_number(c)
        case OptionType.METHOD:
            return name_of(_method(cast("int", o.get(c))))
        case OptionType.MSG:
            return file_text(cast("str", o.get(c))).removesuffix("\n")
        case OptionType.TEXT | OptionType.STR:
            return file_text(cast("str", o.get(c)))
        case _:
            return o.get(c)


def _method(n: int) -> CreationMethod:
    method = CreationMethod.by_id(n)
    return method if method is not None else CreationMethod.METHOD_1


def config_document(g: GameWorld) -> BaseModel:
    c = g.config_info
    return ConfigDocument.model_validate({o.key: _option_value(g, o, c) for o in CEDIT_OPTIONS})


def config_from_document(g: GameWorld, document: BaseModel) -> Config:
    """A copy of the configuration as the document has it; BadDocument if it can't be."""
    c = copy.deepcopy(g.config_info)
    for o in CEDIT_OPTIONS:
        v: Any = getattr(document, o.key)
        match o.type:
            case OptionType.ROOM:
                o.set_room(g, c, v)
            case OptionType.METHOD:
                o.set(c, member_named(CreationMethod, v, "creation method").id)
            case OptionType.MSG:
                o.set(c, f"{v}\r\n")  # (as it's read)
            case OptionType.TEXT:  # (as typed: its file's "~" may follow on the same line)
                o.set(c, v.replace("\r\n", "\n").replace("\n", "\r\n"))
            case _:
                o.set(c, v)
    return c


# ---- the text pages ----

PAGES = {name: (attr, longest, path) for name, (attr, longest, path) in TEDIT_FILES.items() if attr != "news"}


class TextDocument(FileModel):
    text: str = ""


class TextPageDocument(FileModel):
    """A text page as the database keeps it: by its name (storage/text.py's PAGES), its file's text as it is."""

    name: str
    text: str = ""


def text_document(g: GameWorld, name: str) -> TextDocument | None:
    page = PAGES.get(name)
    return None if page is None else TextDocument(text=file_text(getattr(g, page[0]) or ""))


# ---- the houses ----


class HouseDocument(FileModel):
    """A house, by its room (as hsedit edits it). Its atrium is the room its direction leads to."""

    room: int
    owner: int = 0  # a player's id; 0: nobody
    direction: str | None = None  # of the exit to its atrium
    type: str = "private"
    built_on: int = 0  # a time, in seconds since 1970
    last_payment: int = 0
    guests: list[int] = []  # players' ids
    flags: list[str] = []


def house_document(house: House) -> HouseDocument:
    direction = Direction.by_id(house.exit_num)
    return HouseDocument(
        room=raw_or_none(house.vnum),
        owner=house.owner,
        direction=name_of(direction) if direction is not None else None,
        type=name_of(house.mode),
        built_on=house.built_on,
        last_payment=house.last_payment,
        guests=list(house.guests),
        flags=flag_names(house.bitvector),
    )


def house_from_document(g: GameWorld, document: HouseDocument, base: House) -> House:
    """A copy of base (what isn't in the document kept) as the document has it; BadDocument if it can't be. Its atrium
    is where its direction's exit leads (the Void, with none: as a new one in hsedit)."""
    house = copy.deepcopy(base)
    house.vnum = room_vnum(document.room)
    house.owner = document.owner
    if document.direction is None:
        house.exit_num, house.atrium = -1, g.at(0)
    else:
        direction = member_named(Direction, document.direction, "direction")
        exit_ = g.at(house.vnum).exit(direction)
        if exit_ is None or not exit_.to_room:
            raise BadDocument(f"there is no exit {document.direction} from room {document.room}")
        house.exit_num, house.atrium = direction.id, exit_.to_room
    house.mode = member_named(HouseMode, document.type, "house type")
    house.built_on, house.last_payment = document.built_on, document.last_payment
    house.guests = list(document.guests)
    house.bitvector = flags_named(HouseFlag, document.flags, "house flag")
    return house
