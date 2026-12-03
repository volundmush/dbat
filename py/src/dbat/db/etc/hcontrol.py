"""The house control file, etc/hcontrol, as libs/dbat/src/db/etc/hcontrol.cpp: who owns each house, and how.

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

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import HCONTROL_FILE, MAX_GUESTS, HouseFlag, HouseMode
from dbat.game_enum import member_or
from dbat.io.files import encode
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.structs import GameWorld, house_control_file, house_control_rec
from dbat.vnum import raw_or_none, room_vnum, vnum_or_none

__all__ = ["House_save_control", "house_flags_from_number", "house_flags_number", "read_house_control"]

hcontrol_header = "# dbat hcontrol 2"
house_record_size = 200  # legacy_binary.hpp: the old file's records


def house_flags_number(flags: HouseFlag) -> int:
    """The flags as the files save them, a long (all its bits, in words 0 and 1: a long is 32 bits on Windows)."""
    bits = flags.word(0) | flags.word(1) << 32
    return bits - (1 << 64) if bits >= 1 << 63 else bits


def house_flags_from_number(n: int) -> HouseFlag:
    bits = n & 0xFFFFFFFFFFFFFFFF
    flags = HouseFlag(0)
    flags = flags.with_word(0, bits & 0xFFFFFFFF)
    flags = flags.with_word(1, bits >> 32)
    return flags


def _number(f: fields) -> int | None:
    """A long long, or None if there isn't one."""
    n = f.number64(0)
    return n if f.count else None


@dataclass(frozen=True, slots=True)
class _house_field:
    tag: str
    read: Callable[[house_control_rec, fields], bool]
    write: Callable[[house_control_rec, text_writer, str], None]


def _write_number(out: text_writer, tag: str, value: int) -> None:
    out.print("{}: {:d}\n", tag, value)


def _set(h: house_control_rec, name: str, f: fields, cast: Callable[[int], object]) -> bool:
    n = _number(f)
    if n is None:
        return False
    setattr(h, name, cast(n))
    return True


def _long(n: int) -> int:
    return n


def _read_bits(h: house_control_rec, f: fields) -> bool:
    n = _number(f)
    if n is None:
        return False
    h.bitvector = house_flags_from_number(n)
    return True


def _read_guests(h: house_control_rec, f: fields) -> bool:
    h.num_of_guests = 0
    while True:
        before = f.count
        id_ = f.number64(0)
        if f.count == before:
            break
        if h.num_of_guests >= MAX_GUESTS:
            return False
        h.guests[h.num_of_guests] = id_
        h.num_of_guests += 1
    return f.rest.strip(" \t") == ""


def _write_guests(h: house_control_rec, out: text_writer, tag: str) -> None:
    out.print("{}:", tag)
    for i in range(h.num_of_guests):
        out.print(" {:d}", h.guests[i])
    out.write("\n")


_SPARES = ("spare2", "spare3", "spare4", "spare5", "spare6", "spare7")


def _read_spares(h: house_control_rec, f: fields) -> bool:
    return all(_set(h, name, f, _long) for name in _SPARES)


def _write_spares(h: house_control_rec, out: text_writer, tag: str) -> None:
    if not any(getattr(h, name) for name in _SPARES):
        return
    out.print("{}:", tag)
    for name in _SPARES:
        out.print(" {:d}", getattr(h, name))
    out.write("\n")


house_fields = (
    _house_field(
        "Atrium",
        lambda h, f: _set(h, "atrium", f, lambda n: vnum_or_none(room_vnum, n)),  # -1 is none
        lambda h, o, t: _write_number(o, t, raw_or_none(h.atrium)),
    ),
    _house_field("Exit", lambda h, f: _set(h, "exit_num", f, _long), lambda h, o, t: _write_number(o, t, h.exit_num)),
    _house_field("Built", lambda h, f: _set(h, "built_on", f, _long), lambda h, o, t: _write_number(o, t, h.built_on)),
    _house_field(
        "Mode",
        lambda h, f: _set(h, "mode", f, lambda n: member_or(HouseMode, n, HouseMode.PRIVATE, "a house")),
        lambda h, o, t: _write_number(o, t, h.mode.id),
    ),
    _house_field("Owner", lambda h, f: _set(h, "owner", f, _long), lambda h, o, t: _write_number(o, t, h.owner)),
    _house_field(
        "Paid", lambda h, f: _set(h, "last_payment", f, _long), lambda h, o, t: _write_number(o, t, h.last_payment)
    ),
    _house_field("Bits", _read_bits, lambda h, o, t: _write_number(o, t, house_flags_number(h.bitvector))),
    _house_field("BuiltBy", lambda h, f: _set(h, "builtby", f, _long), lambda h, o, t: _write_number(o, t, h.builtby)),
    _house_field("Guests", _read_guests, _write_guests),
    _house_field("Spare", _read_spares, _write_spares),
)


def _read_hcontrol(in_: text_reader) -> list[house_control_rec]:
    houses: list[house_control_rec] = []
    line = in_.raw_line()
    if line is None or not line.startswith(hcontrol_header):
        raise in_.fail(f"expected '{hcontrol_header}' to begin the file")

    while (line := in_.line()) is not None:
        if line.startswith("#"):
            h = house_control_rec()
            f = fields(line[1:])
            h.vnum = f.number_vnum_or_none(room_vnum, h.vnum)
            if f.count != 1:
                raise in_.fail(f"expected a house's vnum after the '#', got '{line}'")
            houses.append(h)
            continue
        if not houses:
            raise in_.fail(f"expected '#<vnum>' to begin a house, got '{line}'")
        colon = line.find(":")
        tag = line[:colon] if colon != -1 else line
        field = next((hf for hf in house_fields if hf.tag == tag), None)
        if colon == -1 or field is None:
            raise in_.fail(f"house #{raw_or_none(houses[-1].vnum)}: '{line}' isn't one of its fields")
        if not field.read(houses[-1], fields(line[colon + 1 :])):
            raise in_.fail(f"house #{raw_or_none(houses[-1].vnum)}: can't read its {field.tag}: '{line}'")
    return houses


def read_house_control() -> house_control_file:
    """The houses etc/hcontrol holds (missing, if there's no such file); load_error if it can't be read."""
    got = house_control_file()
    try:
        file = text_reader.open(HCONTROL_FILE)
    except load_error:
        got.missing = True
        return got
    text = file.text
    if not text.startswith(hcontrol_header) and len(encode(text)) % house_record_size == 0:  # legacy::is_binary()
        if text:
            raise NotImplementedError("the old binary house control file: convert it with the C++ server first")
        got.converted = True
        return got
    got.houses = _read_hcontrol(file)
    return got


def House_save_control(g: GameWorld) -> None:
    """Saves the house control information, keeping what it held before as etc/hcontrol.bak."""
    out = text_writer(HCONTROL_FILE, True)
    out.print("{}\n", hcontrol_header)
    for i in range(g.num_of_houses):
        h = g.house_control[i]
        out.print("#{:d}\n", raw_or_none(h.vnum))
        for field in house_fields:
            field.write(h, out, field.tag)
    out.commit()
