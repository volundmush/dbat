"""Object records, as libs/dbat/src/db/players/object_records.cpp, shared by rent files
(plrobjs/<bucket>/<name>.new) and house files (house/<vnum>.house):

  #<vnum>                            -1 for an object of its own, with no prototype
  <locate> <values 0-7> <4 flags words> <values 8-15>
  XAP
  <keywords>~
  <short description>~
  <long description>~
  <action description>~
  <type> <4 wear flags> <weight> <cost> <cost per day>
  G / U / Z / A / E / S, each followed by its line(s)

The lines are read by get_line()'s rules, a line left as it was at the end of the file, and a few of the readers'
numbers last from one record to the next (quirk): a values line cut short keeps the rest of the record before's.
"""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum

from dbat.consts import (
    MAX_BAG_ROWS,
    MAX_OBJ_AFFECT,
    SPELLBOOK_SIZE,
    Apply,
    ItemType,
    Size,
    WearSlot,
)
from dbat.entities import Character, Object
from dbat.entities.affect import affect_checked_specific
from dbat.entities.objects import create_obj, obj_get_vnum, read_object
from dbat.entities.relocate import (
    obj_to_room,
)
from dbat.game_enum import member_or
from dbat.io.reader import ascii_flags, fields, line_cursor
from dbat.io.writer import text_writer
from dbat.olc.genolc import flag_letters
from dbat.structs import GameWorld, extra_descr_data, obj_affected_type
from dbat.util.cint import int32
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum, raw_or_none, room_vnum

__all__ = ["bag_rows", "read_object_records", "record_kind", "write_object_record"]


class record_kind(Enum):
    """The readers' differences, kept as they were."""

    rent = 0
    house = 1


def read_object_records(
    g: GameWorld, in_: line_cursor, kind: record_kind, loaded: Callable[[Object, int], None]
) -> None:
    """Reads object records from the line in_.line on, to the end of the file, calling loaded(obj, where it was) for
    each object made; load_error if a record is broken partway through."""
    file_kind = "rent" if kind == record_kind.rent else "house"
    t = [0] * 30  # a damaged line leaves some of these unread
    f = [""] * 4

    while not in_.eof:
        if not in_.line.startswith("#"):
            in_.next()
            continue
        nf = fields(in_.line[1:])
        nr = nf.number(0)
        if nf.count != 1:
            in_.next()  # skip it, or the loop never moves on
            continue
        temp: Object | None
        if nr == -1:  # then it is unique
            temp = create_obj(g)
            temp.item_number = None
            if kind == record_kind.rent:
                temp.size = Size.MEDIUM
        elif nr < 0 or nr >= 999999 or (temp := read_object(g, obj_vnum(nr))) is None:
            in_.next()
            continue

        in_.next()
        values = fields(in_.line)
        read = True
        for i in range(9):
            if not read:
                break
            t[i] = values.number(t[i])
            read = values.count == i + 1
        for i in range(4):
            if not read:
                break
            f[i] = values.word(f[i])
            read = values.count == 9 + i + 1
        for i in range(13, 21):
            if not read:
                break
            t[i] = values.number(t[i])
            read = values.count == i + 1
        locate = t[0]
        for i in range(8):
            temp.value[i] = t[i + 1]
        for i in range(4):  # quirk: a house file's fourth flags word is its third again
            word = f[2 if kind == record_kind.house and i == 3 else i]
            temp.extra_flags = temp.extra_flags.with_word(i, ascii_flags(word, 0, "asciiflag_conv"))
        for i in range(8, 16):
            temp.value[i] = t[i + 5]
        if kind == record_kind.house:
            temp.posted_to = None
            temp.posttype = 0

        in_.next()
        if in_.line == "XAP":  # then this is a Xap Obj, requires special care
            text = [in_.string(f"{file_kind} object #{nr}") for _ in range(4)]
            temp.name = text[0] or "undefined"
            temp.short_description = text[1] or "undefined"
            temp.description = text[2] or "undefined"
            temp.action_description = text[3]

            all_ = in_.next()
            numbers = fields(in_.line)
            for i in range(8):
                if not all_:
                    break
                t[i] = numbers.number(t[i])
                all_ = numbers.count == i + 1
            if not all_:
                raise in_.fail(f"{file_kind} object #{nr}: expected its type, wear flags, weight and costs")
            temp.type_flag = member_or(ItemType, t[0], temp.type_flag, f"{file_kind} object #{nr}")
            for i in range(4):
                temp.wear_flags = temp.wear_flags.with_word(i, t[i + 1])
            temp.weight = t[5]
            temp.cost = t[6]
            if kind == record_kind.house:  # quirk: a rented object's cost per day is its prototype's
                temp.cost_per_day = t[7]

            for j in range(MAX_OBJ_AFFECT):  # we're clearing these for good luck
                temp.affected[j] = obj_affected_type(location=Apply.NONE, specific=0, modifier=0)
            temp.ex_description.clear()

            in_.next()
            # quirk: affects and spellbook pages share one count
            j = 0
            done = False
            while not done and not in_.eof:
                letter = in_.line[0] if in_.line else "\0"
                if letter == "E":
                    keyword = in_.string(f"{file_kind} object #{nr}'s extra description")
                    words = in_.string(f"{file_kind} object #{nr}'s extra description")
                    # quirk: the order turns round
                    temp.ex_description.insert(0, extra_descr_data(keyword=keyword, description=words))
                    in_.next()
                elif letter == "A":
                    if j >= MAX_OBJ_AFFECT:
                        mud_log("SYSERR: Too many object affectations in loading {} file", file_kind)
                    in_.next()
                    a = fields(in_.line)
                    for k in range(3):  # each read only if the one before was
                        t[k] = a.number(t[k])
                        if a.count != k + 1:
                            break
                    if j < MAX_OBJ_AFFECT:
                        apply = member_or(Apply, t[0], Apply.NONE, f"{file_kind} object #{nr}")
                        temp.affected[j].location = apply
                        temp.affected[j].modifier = t[1]
                        temp.affected[j].specific = affect_checked_specific(apply, t[2])
                        j += 1
                    in_.next()
                elif letter == "G":
                    in_.next()
                    gf = fields(in_.line)
                    generation = gf.number64(0)
                    if gf.count == 1:
                        temp.generation = generation
                    in_.next()
                elif letter == "U":
                    in_.next()
                    uid = fields(in_.line).number64(temp.unique_id)
                    # -1 is an object not yet given one; no real one is negative.
                    if uid < -1:
                        mud_log(
                            "SYSERR: Object #{:d} has unique id {:d}, which can't be; giving it a new one.",
                            raw_or_none(obj_get_vnum(g, temp)),
                            uid,
                        )
                        uid = -1
                    temp.unique_id = uid
                    in_.next()
                elif letter == "S":
                    if j >= SPELLBOOK_SIZE:
                        mud_log("SYSERR: Too many spells in spellbook loading rent file")
                    in_.next()
                    sf = fields(in_.line)
                    for k in range(2):  # each read only if the one before was
                        t[k] = sf.number(t[k])
                        if sf.count != k + 1:
                            break
                    # quirk: a rented spellbook's pages aren't read; a house's are, as many as the spellbook holds
                    # (past them, the old reader wrote past its end)
                    if kind == record_kind.house and j < SPELLBOOK_SIZE:
                        book = temp.make_spellbook()
                        book[j].spellname = t[0]
                        book[j].pages = t[1]
                    j += 1
                    in_.next()
                elif letter == "Z":
                    in_.next()
                    temp.size = member_or(Size, fields(in_.line).number(temp.size.id), temp.size, "an object's record")
                    in_.next()
                else:  # '#', '$' or anything else ends the object
                    done = True
        loaded(temp, locate)


def write_object_record(g: GameWorld, out: text_writer, obj: Object, locate: int) -> None:
    """Writes obj's record, where it is being kept at locate: a wear position + 1, 0 for carried or in the room, or
    -n for n containers deep."""
    flags = [flag_letters(obj.extra_flags.word(i)) for i in range(4)]
    out.print("#{:d}\n{:d}", raw_or_none(obj_get_vnum(g, obj)), locate)
    for i in range(8):
        out.print(" {:d}", obj.value[i])
    out.print(" {} {} {} {}", flags[0], flags[1], flags[2], flags[3])
    for i in range(8, 16):
        out.print(" {:d}", obj.value[i])
    out.write("\n")

    # every object saves its XAP data (an early return for most once sat here, but its condition was never true)
    action = obj.action_description.replace("\r", "")
    out.print(
        "XAP\n{}~\n{}~\n{}~\n{}~\n",
        obj.name or "undefined",
        obj.short_description or "undefined",
        obj.description or "undefined",
        action,
    )
    out.print(
        "{:d} {:d} {:d} {:d} {:d} {:d} {:d} {:d}\n",
        obj.type_flag.id,
        int32(obj.wear_flags.word(0)),  # as signed, as always
        int32(obj.wear_flags.word(1)),
        int32(obj.wear_flags.word(2)),
        int32(obj.wear_flags.word(3)),
        obj.weight,
        obj.cost,
        obj.cost_per_day,
    )

    if obj.generation:
        out.print("G\n{:d}\n", obj.generation)
    if obj.unique_id:
        out.print("U\n{:d}\n", obj.unique_id)
    out.print("Z\n{:d}\n", obj.size.id)

    for i in range(MAX_OBJ_AFFECT):
        a = obj.affected[i]
        if a.modifier:
            out.print("A\n{:d} {:d} {:d}\n", a.location.id, a.modifier, a.specific)

    for ex in obj.ex_description:
        if not ex.keyword or not ex.description:
            continue
        out.print("E\n{}~\n{}~\n", ex.keyword, ex.description.replace("\r", ""))

    if obj.sbinfo is not None:
        for spell in obj.sbinfo:
            if spell.spellname == 0:
                break
            out.print("S\n{:d} {:d}\n", spell.spellname, spell.pages)


class bag_rows:
    """Puts each object back where the file says it was, as it loads: worn by ch, carried by ch, or in room, and the
    objects that were in a container into it once the container itself has loaded (a container's record comes after
    what it holds)."""

    __slots__ = ("ch_", "g_", "room_", "rows_")

    def __init__(self, g: GameWorld, ch: Character | None, room: room_vnum | None) -> None:
        self.g_ = g
        self.ch_ = ch
        self.room_ = room
        self.rows_: list[list[Object]] = [[] for _ in range(MAX_BAG_ROWS)]  # each list in file order

    def put(self, obj: Object) -> None:
        if self.ch_ is not None:
            self.ch_.inventory.add(obj)
        else:
            obj_to_room(self.g_, obj, self.room_)

    def take(self, obj: Object) -> None:
        if self.ch_ is not None:
            obj.leave()
        else:
            obj.leave()

    def spill(self, row: int) -> None:
        """The objects of a row whose container has gone: back to the inventory, or the room."""
        for obj in self.rows_[row]:
            self.put(obj)
        self.rows_[row].clear()

    def fill(self, container: Object, row: int) -> None:
        container.contains.clear()  # should be empty - but who knows
        for obj in self.rows_[row]:
            container.inventory.add(obj)
        self.rows_[row].clear()

    def place(self, obj: Object, locate: int) -> None:
        """obj, already worn, carried or in the room as it loaded, at locate.

        If there are objects waiting a row or more deeper than obj, their container is gone, and they go back to the
        inventory or the room. If there are objects waiting just one row deeper, obj is their container: it is filled
        (taken out first, so that its weight is right when it goes back), or if it isn't a container, they spill
        out. An object inside a container (locate < 0) then waits in its own row, at the end, in the order the file
        has them."""
        rows = self.rows_
        if locate > 0 and self.ch_ is not None:  # worn, or carried if it couldn't be
            for j in range(MAX_BAG_ROWS - 1, 0, -1):
                if rows[j]:
                    self.spill(j)
            if rows[0]:
                if obj.type_flag == ItemType.CONTAINER:
                    slot = WearSlot.by_id(locate - 1)
                    if slot is not None and self.ch_.equipment[slot] is obj:  # off, filled and on again
                        obj = self.ch_.equipment.unequip(slot)
                        self.fill(obj, 0)
                        self.ch_.equipment.equip(obj, slot)
                    else:
                        self.fill(obj, 0)
                else:
                    self.spill(0)
            return
        if locate > 0:  # nothing is worn in a room; the old house reader read before its rows for this
            locate = 0

        j = MAX_BAG_ROWS - 1
        while j > -locate:
            if rows[j]:
                self.spill(j)
            j -= 1
        if j == -locate and rows[j]:
            if obj.type_flag == ItemType.CONTAINER:
                self.take(obj)
                self.fill(obj, j)
                self.put(obj)
            else:
                self.spill(j)
        if locate < 0 and locate >= -MAX_BAG_ROWS:
            self.take(obj)
            rows[-locate - 1].append(obj)
