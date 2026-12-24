"""What is kept of objects as documents (the migration's M2b): a player's rent file (what they carry and wear), what
a Save Room keeps (once a house's file), and what lies on a Structure's or Vehicle's tiles. The database keeps these
(dbat.database.state); dbat.export writes them as the files they were, and dbat.import_state reads those back.

Each is a list of object records (dbat.legacy.object_records), a document each: its prototype's number (none for an
object of its own), where it was kept (worn, by its place; or so many containers deep), its values by name for its
item type (dbat.item_values), its flags by name, its texts, and its affects, extra descriptions and spells as rows.
The game still makes and reads these as dbat.legacy's text: a document is what that text says. `objects_document()`
reads the text by the grammar the game writes it in and writes it back (`objects_text()`) to check: a file the game
wrote comes back byte for byte. One that came out otherwise (an older file of the C++'s, say) is kept as its text,
whole, until the game saves it again."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any, cast

from dbat.consts import NUM_OBJ_VAL_POSITIONS, Apply, ExtraFlag, ItemType, Rent, Size, WearFlag, WearSlot
from dbat.flags import flag_letters
from dbat.item_values import NamedValue, WrongValues, named_values, positional_values
from dbat.legacy.text import ascii_flags
from dbat.storage.content_json import ObjectAffectFile, SpellFile
from dbat.storage.structure_json import StructureFile
from dbat.storage.world_json import BadDocument, ExtraFile, FileModel, flag_names, member_named, name_of
from dbat.util.cint import int32

__all__ = [
    "KeptObjectFile",
    "KeptStructureDocument",
    "RentDocument",
    "SavedRoomDocument",
    "TileObjectsFile",
    "kept_structure",
    "kept_text",
    "objects_document",
    "objects_text",
    "rent_document",
    "rent_text",
    "saved_room_document",
    "structure_file",
    "tile_objects",
]


class KeptObjectFile(FileModel):
    """An object's record, as dbat.legacy.object_records writes it."""

    object: int | None  # its prototype's number; none for an object of its own
    worn: str | None = None  # where it was worn, a wear place's name (only what was worn itself, not what it held)
    inside: int = 0  # how many containers deep it was (0: carried, or worn, or in the room)
    values: dict[str, NamedValue] = {}  # by name, as dbat.item_values has them for its type; those left out are 0
    unnamed_values: dict[str, int] = {}  # by place ("8"): those at a place its type names nothing
    flags: list[str] = []  # its extra flags
    keywords: str
    short_description: str
    long_description: str
    action_description: str = ""
    type: str
    wear: list[str] = []
    weight: int = 0
    cost: int = 0
    rent: int = 0  # its cost per day
    generation: int | None = None
    unique_id: int | None = None
    size: str
    affects: list[ObjectAffectFile] = []
    extra_descriptions: list[ExtraFile] = []
    spells: list[SpellFile] = []


# ---- reading the records, by the grammar they're written in ----

_INT = r"-?\d+"
_NUMBER = re.compile(rf"({_INT})\n")
_VALUES = re.compile(rf"({_INT})((?: {_INT}){{8}}) (\S+) (\S+) (\S+) (\S+)((?: {_INT}){{8}})\n")
_TYPE = re.compile(rf"({_INT})((?: {_INT}){{4}}) ({_INT}) ({_INT}) ({_INT})\n")
_THREE = re.compile(rf"({_INT}) ({_INT}) ({_INT})\n")
_TWO = re.compile(rf"({_INT}) ({_INT})\n")


class _Lines:
    """The text's lines, each with its "\\n"; NotCanonical where it isn't as the game writes it."""

    def __init__(self, text: str) -> None:
        self.lines = text.splitlines(keepends=True)
        self.at = 0

    def done(self) -> bool:
        return self.at >= len(self.lines)

    def peek(self) -> str:
        return "" if self.done() else self.lines[self.at]

    def take(self, pattern: re.Pattern[str] | str) -> re.Match[str] | None:
        line = self.peek()
        if isinstance(pattern, str):
            if line != pattern:
                raise _NotCanonical
            self.at += 1
            return None
        m = pattern.fullmatch(line)
        if m is None:
            raise _NotCanonical
        self.at += 1
        return m

    def string(self) -> str:
        """Lines up to the one that ends with the "~" that ends the string (none before it)."""
        out = ""
        while not self.done():
            line = self.lines[self.at]
            self.at += 1
            if "~" in line:
                if not line.endswith("~\n") or "~" in line[:-2]:
                    raise _NotCanonical
                return out + line[:-2]
            out += line
        raise _NotCanonical


class _NotCanonical(Exception):
    """Text that isn't as the game writes it."""


def _ints(text: str) -> list[int]:
    return [int(n) for n in text.split()]


def _record(lines: _Lines) -> KeptObjectFile:
    number = int(cast("re.Match[str]", lines.take(re.compile(rf"#({_INT})\n")))[1])
    v = cast("re.Match[str]", lines.take(_VALUES))
    locate = int(v[1])
    numbers = _ints(v[2]) + _ints(v[7])
    flags = ExtraFlag.from_words([ascii_flags(v[i], 0, "asciiflag_conv") for i in range(3, 7)])
    lines.take("XAP\n")
    texts = [lines.string() for _ in range(4)]
    t = cast("re.Match[str]", lines.take(_TYPE))
    item = ItemType.by_id(int(t[1]))
    if item is None:
        raise _NotCanonical
    named, unnamed = named_values(item, numbers)
    out: dict[str, object] = {
        "object": None if number == -1 else number,
        "worn": None,
        "inside": 0,
        "values": named,
        "unnamed_values": {str(at): n for at, n in unnamed.items()},
        "flags": flag_names(flags),
        "keywords": texts[0],
        "short_description": texts[1],
        "long_description": texts[2],
        "action_description": texts[3],
        "type": name_of(item),
        "wear": flag_names(WearFlag.from_words(_ints(t[2]))),
        "weight": int(t[3]),
        "cost": int(t[4]),
        "rent": int(t[5]),
    }
    if locate > 0:
        slot = WearSlot.by_id(locate - 1)
        if slot is None:
            raise _NotCanonical
        out["worn"] = name_of(slot)
    else:
        out["inside"] = -locate
    if lines.peek() == "G\n":
        lines.take("G\n")
        out["generation"] = int(cast("re.Match[str]", lines.take(_NUMBER))[1])
    if lines.peek() == "U\n":
        lines.take("U\n")
        out["unique_id"] = int(cast("re.Match[str]", lines.take(_NUMBER))[1])
    lines.take("Z\n")
    size = Size.by_id(int(cast("re.Match[str]", lines.take(_NUMBER))[1]))
    if size is None:
        raise _NotCanonical
    out["size"] = name_of(size)
    affects: list[ObjectAffectFile] = []
    while lines.peek() == "A\n":
        lines.take("A\n")
        a = cast("re.Match[str]", lines.take(_THREE))
        apply = Apply.by_id(int(a[1]))
        if apply is None:
            raise _NotCanonical
        affects.append(ObjectAffectFile(location=name_of(apply), modifier=int(a[2]), specific=int(a[3])))
    extras: list[ExtraFile] = []
    while lines.peek() == "E\n":
        lines.take("E\n")
        extras.append(ExtraFile(keyword=lines.string(), description=lines.string()))
    spells: list[SpellFile] = []
    while lines.peek() == "S\n":
        lines.take("S\n")
        s = cast("re.Match[str]", lines.take(_TWO))
        spells.append(SpellFile(spell=int(s[1]), pages=int(s[2])))
    return KeptObjectFile.model_validate(out | {"affects": affects, "extra_descriptions": extras, "spells": spells})


def _records(lines: _Lines) -> list[KeptObjectFile]:
    out: list[KeptObjectFile] = []
    while not lines.done():
        out.append(_record(lines))
    return out


def objects_document(text: str) -> list[KeptObjectFile] | None:
    """A file's object records, by the grammar the game writes them in; None if they aren't so (kept as text)."""
    try:
        found = _records(_Lines(text))
    except _NotCanonical, ValueError, BadDocument:
        return None
    return found if objects_text(found) == text else None


# ---- writing them ----


def _values(item: ItemType, record: KeptObjectFile) -> list[int]:
    if any(not at.isdigit() for at in record.unnamed_values):
        raise BadDocument("its unnamed values are by place: a number")
    try:
        return positional_values(item, record.values, {int(at): n for at, n in record.unnamed_values.items()})
    except WrongValues as e:
        raise BadDocument(str(e)) from None


def _record_text(r: KeptObjectFile) -> str:
    item = member_named(ItemType, r.type, "item type")
    value = _values(item, r)
    assert len(value) == NUM_OBJ_VAL_POSITIONS
    locate = member_named(WearSlot, r.worn, "wear place").id + 1 if r.worn is not None else -r.inside
    extra = ExtraFlag.from_names(r.flags).words()
    wear = WearFlag.from_names(r.wear).words()
    out = [
        f"#{-1 if r.object is None else r.object:d}\n",
        f"{locate:d} {' '.join(f'{n:d}' for n in value[:8])} {' '.join(flag_letters(w) for w in extra)} "
        f"{' '.join(f'{n:d}' for n in value[8:])}\n",
        f"XAP\n{r.keywords}~\n{r.short_description}~\n{r.long_description}~\n{r.action_description}~\n",
        f"{item.id:d} {' '.join(f'{int32(w):d}' for w in wear)} {r.weight:d} {r.cost:d} {r.rent:d}\n",
    ]
    if r.generation is not None:
        out.append(f"G\n{r.generation:d}\n")
    if r.unique_id is not None:
        out.append(f"U\n{r.unique_id:d}\n")
    out.append(f"Z\n{member_named(Size, r.size, 'size').id:d}\n")
    out += [f"A\n{member_named(Apply, a.location, 'apply').id:d} {a.modifier:d} {a.specific:d}\n" for a in r.affects]
    out += [f"E\n{e.keyword}~\n{e.description}~\n" for e in r.extra_descriptions]
    out += [f"S\n{s.spell:d} {s.pages:d}\n" for s in r.spells]
    return "".join(out)


def objects_text(records: Sequence[KeptObjectFile]) -> str:
    """The records as the game writes them."""
    return "".join(_record_text(r) for r in records)


# ---- a rent file, a Save Room's, a tile's ----


class RentDocument(FileModel):
    """A player's rent file: how and when their things were saved, and the records of them; or, if it isn't as the
    game writes it, its text."""

    key: str  # whose: the name in lower case
    rent_code: str | None = None  # how they were saved (a Rent's name)
    saved_at: int = 0
    cost: int = 0
    gold: int = 0
    bank_gold: int = 0
    items: int = 0  # (the header's count, always written 0)
    objects: list[KeptObjectFile] = []
    text: str | None = None  # the file as it was, if it isn't as the game writes it


_HEADER = re.compile(rf"({_INT}) ({_INT}) ({_INT}) ({_INT}) ({_INT}) ({_INT})\r\n")


def rent_document(key: str, text: str) -> RentDocument:
    header, _, rest = text.partition("\n")
    m = _HEADER.fullmatch(header + "\n")
    code = None if m is None else Rent.by_id(int(m[1]))
    found = None if m is None or code is None else objects_document(rest)
    if m is None or code is None or found is None:
        return RentDocument(key=key, text=text)
    document = RentDocument(key=key, rent_code=name_of(code), saved_at=int(m[2]), cost=int(m[3]), gold=int(m[4]),
                            bank_gold=int(m[5]), items=int(m[6]), objects=found)  # fmt: skip
    return document if rent_text(document) == text else RentDocument(key=key, text=text)


def rent_text(document: RentDocument) -> str:
    if document.text is not None:
        return document.text
    code = member_named(Rent, cast("str", document.rent_code), "rent code")
    return (
        f"{code.id:d} {document.saved_at:d} {document.cost:d} {document.gold:d} {document.bank_gold:d} "
        f"{document.items:d}\r\n{objects_text(document.objects)}"
    )


class SavedRoomDocument(FileModel):
    """A Save Room's: the records of what lies in it (as a house's file had them); or, if it isn't as the game writes
    it, its text."""

    room: int  # its number
    objects: list[KeptObjectFile] = []
    text: str | None = None


def saved_room_document(room: int, text: str) -> SavedRoomDocument:
    found = objects_document(text)
    return SavedRoomDocument(room=room, text=text) if found is None else SavedRoomDocument(room=room, objects=found)


def kept_text(document: SavedRoomDocument | TileObjectsFile) -> str:
    return document.text if document.text is not None else objects_text(document.objects)


class TileObjectsFile(FileModel):
    """What lies on one of a Structure's or Vehicle's tiles, as a Save Room's records."""

    tile: str  # "x:y:z"
    objects: list[KeptObjectFile] = []
    text: str | None = None


def tile_objects(tile: str, text: str) -> TileObjectsFile:
    found = objects_document(text)
    return TileObjectsFile(tile=tile, text=text) if found is None else TileObjectsFile(tile=tile, objects=found)


# ---- a Structure's or Vehicle's, in the database ----


class KeptStructureDocument(FileModel):
    """A Structure's (or Vehicle's) file (dbat.storage.structure_json.StructureFile) as the database keeps it: what
    lies on each tile as object records, not text."""

    number: int
    prototype: int
    standing: int | str | None = None  # a room's number, or a tile's place, as the file has it
    owner: int | None = None
    authorized: list[int] = []
    hatch: str = "closed"
    fuel: int = 0
    burned: int = 0
    keywords: str | None = None
    short_description: str | None = None
    long_description: str | None = None
    stood: int | str | None = None
    old_rooms: dict[str, int] = {}
    special: dict[str, Any] | None = None
    contents: list[TileObjectsFile] = []


def kept_structure(f: StructureFile) -> KeptStructureDocument:
    held = f.model_dump(exclude={"format", "contents"})
    return KeptStructureDocument.model_validate(
        held | {"contents": [tile_objects(at, text) for at, text in f.contents.items()]}
    )


def structure_file(document: KeptStructureDocument) -> StructureFile:
    held = document.model_dump(exclude={"contents"})
    return StructureFile.model_validate(
        held | {"format": 1, "contents": {t.tile: kept_text(t) for t in document.contents}}
    )
