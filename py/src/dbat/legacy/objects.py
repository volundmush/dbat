"""The object files, world/obj/<zone>.obj, as libs/dbat/src/db/world/objects.cpp: one record per object prototype.
A record has no end marker: it runs to the next "#<vnum>", or the "$" that ends the file.
Only dbat.convert_content reads them now: the game's own are the content files (storage/content_json.py).

  #<vnum>
  <aliases>~
  <short description>~
  <long description>~
  <action description>~
  <type> <extra flags x4> <wear flags x4> <affect flags x4>
  <value 0> ... <value 15>                         up to 16 of them; the rest are 0
  <weight> <cost> <rent> [<level>]
  then any of, in any order:
  E                                                an extra description
  <keywords>~
  <description>~
  A                                                an affect, up to MAX_OBJ_AFFECT of them
  <location> <modifier> [<specific>]
  S                                                a spellbook's spell
  <spell> <pages>
  T <trigger vnum>
  Z                                                its size
  <size>
"""

from __future__ import annotations

from dbat.consts import (
    MAX_OBJ_AFFECT,
    NUM_OBJ_VAL_POSITIONS,
    SPELLBOOK_SIZE,
    VAL_DRINKCON_CAPACITY,
    VAL_DRINKCON_HOWFULL,
    VAL_WAND_CHARGES,
    VAL_WAND_MAXCHARGES,
    AffFlag,
    Apply,
    ExtraFlag,
    ItemType,
    Size,
    WearFlag,
)
from dbat.entities import ObjectTemplate
from dbat.entities.affect import affect_checked_specific
from dbat.entities.objects import clear_object
from dbat.game_enum import member_or
from dbat.legacy.load_rules import (
    article_in_lowercase,
    drink_container_weight,
    object_charm_cleared,
    portal_and_hatch_dcs,
    portal_timer,
    suntzu_weapon_types,
)
from dbat.legacy.text import TextReader, ascii_flags, scanf
from dbat.legacy.triggers import read_trigger_line
from dbat.structs import ExtraDescription, GameWorld
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP
from dbat.vnum import obj_vnum, raw_or_none

__all__ = ["check_object", "loads"]


# The checks of what an object's values mean, logged but loaded all the same. Checking a spell number needs the
# spells' table (mag_assign_spells(), P2g), so until then those checks aren't made: they only log.


def _check_object_level(obj: ObjectTemplate, val: int) -> bool:
    if obj.value[val] >= 0:
        return False
    mud_log(
        f"SYSERR: Object #{raw_or_none(obj.item_number)} ({obj.short_description}) has out of range level "
        f"#{obj.value[val]}."
    )
    return True


def check_object(obj: ObjectTemplate) -> None:
    vnum = raw_or_none(obj.item_number)
    if obj.weight < 0:
        mud_log(f"SYSERR: Object #{vnum} ({obj.short_description}) has negative weight ({obj.weight}).")
    if obj.cost_per_day < 0:
        mud_log(f"SYSERR: Object #{vnum} ({obj.short_description}) has negative cost/day ({obj.cost_per_day}).")
    t = obj.type_flag
    if t in (ItemType.DRINK_CONTAINER, ItemType.FOUNTAIN):
        if obj.value[VAL_DRINKCON_CAPACITY] > 0 and obj.value[VAL_DRINKCON_HOWFULL] > obj.value[VAL_DRINKCON_CAPACITY]:
            mud_log(
                f"SYSERR: Object #{vnum} ({obj.short_description}) contains ({obj.value[VAL_DRINKCON_HOWFULL]}) more "
                "than maximum "
                f"({obj.value[VAL_DRINKCON_CAPACITY]})."
            )
    elif t in (ItemType.SCROLL, ItemType.SENSU):
        _check_object_level(obj, 0)
    elif t in (ItemType.WAND, ItemType.STAFF):
        _check_object_level(obj, 0)
        if obj.value[VAL_WAND_CHARGES] > obj.value[VAL_WAND_MAXCHARGES]:
            mud_log(
                f"SYSERR: Object #{vnum} ({obj.short_description}) has more charges ({obj.value[VAL_WAND_CHARGES]}) "
                "than maximum "
                f"({obj.value[VAL_WAND_MAXCHARGES]})."
            )


def _read_after(
    reader: TextReader, vnum: obj_vnum, field: str, before: list[int], least: int, expected: str
) -> list[int]:
    """The line after an A, S or Z: as many numbers as before has, at least `least` of them; any not read are as
    before has them."""
    line = reader.line()
    if line is None:
        raise reader.fail(f"object #{vnum.value:d}: the file ends after its '{field}', where {expected} was expected")
    s = scanf(line, "%d " * len(before))
    if s.read < least:
        raise reader.fail(f"object #{vnum.value:d}: after its '{field}', expected {expected}, got '{line}'")
    return [s.get(i, b) for i, b in enumerate(before)]


def _read_object(g: GameWorld, reader: TextReader, vnum: obj_vnum) -> None:
    if g.object_prototypes.find(vnum) is not None:
        raise reader.fail(f"object #{vnum.value:d} is defined twice")
    obj = g.object_prototypes.emplace(vnum)
    clear_object(obj)
    obj.item_number = vnum
    obj.number = 0
    obj.func = None

    what = f"object #{vnum.value:d}"
    text = [reader.tilde_string(what) for _ in range(4)]  # aliases, short, long and action descriptions
    if not text[0]:
        raise reader.fail(f"object #{vnum.value:d} has no aliases")
    text[1] = article_in_lowercase(text[1])
    if text[2]:
        text[2] = CAP(text[2])
    obj.name, obj.short_description, obj.description, obj.action_description = text

    # its type and flags
    line = reader.line()
    s = scanf(line or "", "%d" + " %s" * 12)
    if line is None or s.read != 13:
        raise reader.fail(
            f"object #{vnum.value:d}: expected its type, 4 extra flags, 4 wear flags and 4 affect flags, "
            f"got '{line or ''}'"
        )
    type_, *flags = s
    words = [ascii_flags(word, 0, "asciiflag_conv") for word in flags]
    obj.extra_flags = reader.flags(ExtraFlag, words[0:4], what)
    obj.wear_flags = reader.flags(WearFlag, words[4:8], what)
    obj.bitvector = reader.flags(AffFlag, words[8:12], what)
    obj.type_flag = member_or(ItemType, type_, ItemType.UNDEFINED, f"object #{vnum.value:d}")

    # its values: as many as the line has (which may be none), the rest 0
    if (line := reader.line()) is None:
        raise reader.fail(f"object #{vnum.value:d}: the file ends before its values")
    s = scanf(line, "%d " * NUM_OBJ_VAL_POSITIONS)
    obj.value = [s.get(i, 0) for i in range(NUM_OBJ_VAL_POSITIONS)]
    portal_and_hatch_dcs(obj)
    suntzu_weapon_types(obj)

    # its weight, cost, rent and level, which may be left out
    line = reader.line()
    s = scanf(line or "", "%d %d %d %d")
    if line is None or s.read < 3:
        raise reader.fail(f"object #{vnum.value:d}: expected its weight, cost, rent and level")
    obj.weight, obj.cost, obj.cost_per_day, obj.level = (s.get(i, 0) for i in range(4))
    obj.size = Size.MEDIUM
    drink_container_weight(obj)
    portal_timer(obj)

    affects = spells = 0
    while True:
        before = reader.here()
        line = reader.line()
        if line is None:
            raise reader.fail(f"object #{vnum.value:d}: the file ends before the next '#<vnum>' or the '$'")
        match line[:1]:
            case "E":
                descr = ExtraDescription()
                descr.keyword = reader.tilde_string(what)
                descr.description = reader.tilde_string(what)
                obj.ex_description.append(descr)
            case "A":
                if affects >= MAX_OBJ_AFFECT:
                    raise reader.fail(f"object #{vnum.value:d} has more than {MAX_OBJ_AFFECT:d} affects")
                a = _read_after(reader, vnum, "A", [0, 0, 0], 2, "its location, modifier and specific")
                apply = member_or(Apply, a[0], Apply.NONE, f"object #{vnum.value:d}")
                if apply in (Apply.UNUSED3, Apply.UNUSED4):
                    mud_log(f"Warning: object #{vnum} ({obj.short_description}) uses deprecated saving throw applies")
                obj.set_affect(affects, apply, a[1], affect_checked_specific(apply, a[2]))
                affects += 1
            case "S":
                if spells >= SPELLBOOK_SIZE:
                    raise reader.fail(f"object #{vnum.value:d} has more than {SPELLBOOK_SIZE:d} spells")
                spell, pages = _read_after(reader, vnum, "S", [0, 0], 2, "its spell and pages")
                obj.set_spell(spells, spell, pages)
                spells += 1
            case "T":
                read_trigger_line(line, obj)
            case "Z":
                (size,) = _read_after(reader, vnum, "Z", [0], 1, "its size")
                obj.size = member_or(Size, size, obj.size, f"object #{vnum.value:d}")
            case "$" | "#":  # the end of the object, and the start of what is next
                reader.go_back(before)
                object_charm_cleared(obj, vnum)
                check_object(obj)
                return
            case _:
                raise reader.fail(
                    f"object #{vnum.value:d}: expected E, A, S, T or Z, or the next '#<vnum>' or the '$', got '{line}'"
                )


def loads(g: GameWorld, reader: TextReader) -> None:
    """An object file's prototypes, into g.object_prototypes; LoadError if it can't be read."""
    for vnum in reader.records("obj"):
        _read_object(g, reader, obj_vnum(vnum))
