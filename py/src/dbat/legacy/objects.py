"""The object files, world/obj/<zone>.obj, as libs/dbat/src/db/world/objects.cpp: one record per object prototype.
A record has no end marker: it runs to the next "#<vnum>", or the "$" that ends the file.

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
    AdminLevel,
    Apply,
    ItemType,
    LogLevel,
    Size,
)
from dbat.entities import ObjectTemplate, Zone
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
from dbat.olc.genolc import flag_letters, genolc_zone_bottom
from dbat.structs import GameWorld, extra_descr_data
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import CAP
from dbat.vnum import obj_vnum, raw_or_none

__all__ = ["dumps", "loads"]


# The checks of what an object's values mean, logged but loaded all the same. Checking a spell number needs the
# spells' table (mag_assign_spells(), P2g), so until then those checks aren't made: they only log.


def _check_object_level(obj: ObjectTemplate, val: int) -> bool:
    if obj.value[val] >= 0:
        return False
    mud_log("SYSERR: Object #{:d} ({}) has out of range level #{:d}.", raw_or_none(obj.item_number),
            obj.short_description, obj.value[val])  # fmt: skip
    return True


def _check_object(obj: ObjectTemplate) -> None:
    vnum = raw_or_none(obj.item_number)
    if obj.weight < 0:
        mud_log("SYSERR: Object #{:d} ({}) has negative weight ({:d}).", vnum, obj.short_description, obj.weight)
    if obj.cost_per_day < 0:
        mud_log("SYSERR: Object #{:d} ({}) has negative cost/day ({:d}).", vnum, obj.short_description,
                obj.cost_per_day)  # fmt: skip
    t = obj.type_flag
    if t in (ItemType.DRINK_CONTAINER, ItemType.FOUNTAIN):
        if obj.value[0] > 0 and obj.value[1] > obj.value[0]:
            mud_log("SYSERR: Object #{:d} ({}) contains ({:d}) more than maximum ({:d}).", vnum,
                    obj.short_description, obj.value[1], obj.value[0])  # fmt: skip
    elif t in (ItemType.SCROLL, ItemType.SENSU):
        _check_object_level(obj, 0)
    elif t in (ItemType.WAND, ItemType.STAFF):
        _check_object_level(obj, 0)
        if obj.value[2] > obj.value[1]:
            mud_log("SYSERR: Object #{:d} ({}) has more charges ({:d}) than maximum ({:d}).", vnum,
                    obj.short_description, obj.value[2], obj.value[1])  # fmt: skip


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
    for i in range(4):
        obj.extra_flags = obj.extra_flags.with_word(i, ascii_flags(flags[i], 0, "asciiflag_conv"))
        obj.wear_flags = obj.wear_flags.with_word(i, ascii_flags(flags[i + 4], 0, "asciiflag_conv"))
        obj.bitvector = obj.bitvector.with_word(i, ascii_flags(flags[i + 8], 0, "asciiflag_conv"))
    obj.type_flag = member_or(ItemType, type_, ItemType.UNDEFINED, f"object #{vnum.value:d}")

    # its values: as many as the line has, which may be none (quirk)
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

    specific = (
        obj.cost_per_day
    )  # quirk: an A line with no specific has the one before it, or the rent if there is none before
    slot = 0  # quirk: the affects and the spellbook's spells count together
    while True:
        before = reader.here()
        line = reader.line()
        if line is None:
            raise reader.fail(f"object #{vnum.value:d}: the file ends before the next '#<vnum>' or the '$'")
        match line[:1]:
            case "E":
                descr = extra_descr_data()
                descr.keyword = reader.tilde_string(what)
                descr.description = reader.tilde_string(what)
                obj.ex_description.insert(0, descr)  # push_front: newest first
            case "A":
                if slot >= MAX_OBJ_AFFECT:
                    raise reader.fail(f"object #{vnum.value:d} has more than {MAX_OBJ_AFFECT:d} affects")
                a = _read_after(reader, vnum, "A", [0, 0, specific], 2, "its location, modifier and specific")
                specific = a[2]
                apply = member_or(Apply, a[0], Apply.NONE, f"object #{vnum.value:d}")
                if apply in (Apply.UNUSED3, Apply.UNUSED4):
                    mud_log("Warning: object #{:d} ({}) uses deprecated saving throw applies", vnum,
                            obj.short_description)  # fmt: skip
                obj.set_affect(slot, apply, a[1], affect_checked_specific(apply, a[2]))
                slot += 1
            case "S":
                if slot >= SPELLBOOK_SIZE:
                    raise reader.fail(f"object #{vnum.value:d} has more than {SPELLBOOK_SIZE:d} spells and affects")
                spell, pages = _read_after(reader, vnum, "S", [0, 0], 2, "its spell and pages")
                obj.set_spell(slot, spell, pages)
                slot += 1
            case "T":
                read_trigger_line(line, obj)
            case "Z":
                (size,) = _read_after(reader, vnum, "Z", [0], 1, "its size")
                obj.size = member_or(Size, size, obj.size, f"object #{vnum.value:d}")
            case "$" | "#":  # the end of the object, and the start of what is next
                reader.go_back(before)
                object_charm_cleared(obj, vnum)
                _check_object(obj)
                return
            case _:
                raise reader.fail(
                    f"object #{vnum.value:d}: expected E, A, S, T or Z, or the next '#<vnum>' or the '$', got '{line}'"
                )


def loads(g: GameWorld, reader: TextReader) -> None:
    """An object file's prototypes, into g.object_prototypes; load_error if it can't be read."""
    for vnum in reader.records("obj"):
        _read_object(g, reader, obj_vnum(vnum))


def _object(obj: ObjectTemplate) -> str:
    g = obj.world
    out: list[str] = []
    action = obj.action_description.replace("\r", "")
    out.append(
        f"#{raw_or_none(obj.item_number):d}\n{obj.name or 'undefined'}~\n{obj.short_description or 'undefined'}~\n"
        f"{obj.description or 'undefined'}~\n{action}~\n"
    )
    flags = (
        [flag_letters(obj.extra_flags.word(i)) for i in range(4)]
        + [flag_letters(obj.wear_flags.word(i)) for i in range(4)]
        + [flag_letters(obj.bitvector.word(i)) for i in range(4)]
    )
    out.append(f"{obj.type_flag.id:d} {' '.join(flags)}\n")
    out.append(" ".join(f"{obj.value[i]:d}" for i in range(NUM_OBJ_VAL_POSITIONS)))
    out.append(f"\n{obj.weight:d} {obj.cost:d} {obj.cost_per_day:d} {obj.level:d}\n")
    out += [f"T {trigger.value:d}\n" for trigger in obj.proto_script]
    out.append(f"Z\n{obj.size.id:d}\n")
    for descr in obj.ex_description:
        if not descr.keyword or not descr.description:
            mudlog(g, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, "SYSERR: OLC: oedit_save_to_disk: Corrupt ex_desc!")
            continue
        out.append(f"E\n{descr.keyword}~\n{descr.description.replace(chr(13), '')}~\n")
    out += [f"A\n{af.location.id:d} {af.modifier:d} {af.specific:d}\n" for af in obj.affected if af.modifier]
    for spell in obj.spellbook:
        if spell.spellname == 0:
            break
        out.append(f"S\n{spell.spellname:d} {spell.pages:d}\n")
    return "".join(out)


def dumps(g: GameWorld, zone: Zone) -> str:
    """The zone's object file: every object prototype in its range."""
    out = [
        _object(obj)
        for vnum in g.object_prototypes.vnums_in(obj_vnum(genolc_zone_bottom(zone)), obj_vnum(zone.top))
        if (obj := g.object_prototypes.find(vnum)) is not None
    ]
    return "".join(out) + "$~\n"
