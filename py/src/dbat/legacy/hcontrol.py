"""The house control file, etc/hcontrol, as libs/dbat/src/db/etc/hcontrol.cpp: who owns each house, and how. The game
no longer reads it: dbat.import_world makes each record's room a Save Room (storage/save_rooms.py), and the migration
reads who owned them.

  # dbat hcontrol 2
  #<house room vnum>
  Atrium: <vnum of the room outside>
  Exit: <direction from the house to it>
  Built: <when>
  Mode: <mode of ownership>
  Owner: <id>
  Paid: <when it was last paid for>
  Bits: <HOUSE_ flags>
  BuiltBy: <id>
  Guests: <id> ...                  any number up to MAX_GUESTS, or none
  Spare: <6 numbers>                only if any isn't 0

(The C++ also converts the old binary dump of the records as it loads; none of today's data is in it, so here it
raises, but for an empty file, which converts to no houses.)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from dbat.consts import MAX_GUESTS, HouseFlag, HouseMode
from dbat.entities.location import NOWHERE, Location
from dbat.game_enum import member_or
from dbat.legacy.fields import TagField, dumps_tagged, number_field, read_tagged
from dbat.legacy.text import TextReader, scanf
from dbat.structs import GameWorld
from dbat.vnum import raw_or_none, room_vnum, vnum_or_none

__all__ = ["HEADER", "House", "dumps", "house_flags_from_number", "house_flags_number", "is_binary", "loads",
           "record_rooms"]  # fmt: skip

HEADER = "# dbat hcontrol 2"
_RECORD_SIZE = 200  # legacy_binary.hpp: the old file's records


@dataclass(slots=True, eq=False)
class House:
    """A house record, as dbat/house.hpp: read for the migration alone (the house system is gone: its rooms are Save
    Rooms)."""

    vnum: room_vnum | None = room_vnum(0)
    atrium: Location = NOWHERE
    exit_num: int = 0
    built_on: int = 0
    mode: HouseMode = HouseMode.PRIVATE
    owner: int = 0
    guests: list[int] = field(default_factory=lambda: [])  # up to MAX_GUESTS
    last_payment: int = 0
    bitvector: HouseFlag = field(default_factory=lambda: HouseFlag(0))
    builtby: int = 0
    spare2: int = 0
    spare3: int = 0
    spare4: int = 0
    spare5: int = 0
    spare6: int = 0
    spare7: int = 0


def house_flags_number(flags: HouseFlag) -> int:
    """The flags as the files save them, a long (all its bits, in words 0 and 1: a long is 32 bits on Windows)."""
    bits = flags.word(0) | flags.word(1) << 32
    return bits - (1 << 64) if bits >= 1 << 63 else bits


def _house_flags_words(n: int) -> list[int]:
    bits = n & 0xFFFFFFFFFFFFFFFF
    return [bits & 0xFFFFFFFF, bits >> 32]


def house_flags_from_number(n: int) -> HouseFlag:
    return HouseFlag.from_words(_house_flags_words(n))


def _read_guests(h: House, text: str) -> bool:
    h.guests.clear()
    s = scanf(text, "%lld " * (MAX_GUESTS + 1))  # one more than may be there, to know if there is
    if s.read > MAX_GUESTS:
        h.guests += s[:MAX_GUESTS]
        return False
    h.guests += s[: s.read]
    return s.rest.strip(" \t") == ""  # (after the spaces the conversion that failed passed over, as it was)


def _write_guests(h: House) -> str:
    return "".join(f" {guest:d}" for guest in h.guests)


_SPARES = ("spare2", "spare3", "spare4", "spare5", "spare6", "spare7")


def _read_spares(h: House, text: str) -> bool:
    s = scanf(text, "%lld " * len(_SPARES))
    if s.read != len(_SPARES):
        return False
    for name, n in zip(_SPARES, s, strict=True):
        setattr(h, name, n)
    return True


def _write_spares(h: House) -> str | None:
    if not any(getattr(h, name) for name in _SPARES):
        return None
    return "".join(f" {getattr(h, name):d}" for name in _SPARES)


def _atrium(g: GameWorld) -> TagField[House]:
    def number(there: Location) -> int:
        return raw_or_none(there.vnum)

    return number_field("Atrium", "atrium", lambda n: g.at(vnum_or_none(room_vnum, n)), number)  # -1 is none


# After the atrium
_FIELDS: tuple[TagField[House], ...] = (
    number_field("Exit", "exit_num"),
    number_field("Built", "built_on"),
    number_field("Mode", "mode", lambda n: member_or(HouseMode, n, HouseMode.PRIVATE, "a house"), lambda m: m.id),
    number_field("Owner", "owner"),
    number_field("Paid", "last_payment"),
    number_field("Bits", "bitvector", house_flags_from_number, house_flags_number),
    number_field("BuiltBy", "builtby"),
    TagField("Guests", _read_guests, _write_guests),
    TagField("Spare", _read_spares, _write_spares),
)


def is_binary(text: str) -> bool:
    """Whether text is the old binary dump of the records (legacy::is_binary()): no header, and a whole number of
    records long."""
    return not text.startswith(HEADER) and len(text.encode("utf-8", "surrogateescape")) % _RECORD_SIZE == 0


def loads(g: GameWorld, reader: TextReader) -> list[House]:
    """The houses the file holds, in its order; LoadError if it can't be read."""
    fields = (_atrium(g), *_FIELDS)
    houses: list[House] = []
    line = reader.raw_line()
    if line is None or not line.startswith(HEADER):
        raise reader.fail(f"expected '{HEADER}' to begin the file")
    for line in reader.lines():
        if line.startswith("#"):
            (n,) = scanf(line[1:], "%d")
            if n is None:
                raise reader.fail(f"expected a house's vnum after the '#', got '{line}'")
            houses.append(House(vnum=vnum_or_none(room_vnum, n), atrium=g.at(0)))
            continue
        if not houses:
            raise reader.fail(f"expected '#<vnum>' to begin a house, got '{line}'")
        if line.startswith("Bits:") and (n := scanf(line[5:], "%lld")[0]) is not None:  # logs the unnamed ones
            reader.flags(HouseFlag, _house_flags_words(n), f"house #{raw_or_none(houses[-1].vnum)}")
        field = read_tagged(houses[-1], fields, line)
        if field is None:
            raise reader.fail(f"house #{raw_or_none(houses[-1].vnum)}: '{line}' isn't one of its fields")
        if field is False:
            tag = line[: line.find(":")]
            raise reader.fail(f"house #{raw_or_none(houses[-1].vnum)}: can't read its {tag}: '{line}'")
    return houses


def dumps(g: GameWorld, houses: list[House]) -> str:
    """The file: the header, then each house's number and fields."""
    fields = (_atrium(g), *_FIELDS)
    return f"{HEADER}\n" + "".join(f"#{raw_or_none(h.vnum):d}\n" + dumps_tagged(h, fields) for h in houses)


def record_rooms(text: str) -> list[int]:
    """The room number of each record of the file's text, in its order (without reading the rest of them)."""
    return [n for line in text.splitlines() if line.startswith("#") and (n := scanf(line[1:], "%d")[0]) is not None]
