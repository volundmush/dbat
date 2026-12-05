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
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import (
    obj_to_room,
)
from dbat.game_enum import member_or
from dbat.legacy.text import LineCursor, ascii_flags, scanf
from dbat.olc.genolc import flag_letters
from dbat.structs import GameWorld, extra_descr_data
from dbat.util.cint import int32
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum, raw_or_none, room_vnum

__all__ = ["bag_rows", "dumps", "loads", "record_kind"]


class record_kind(Enum):
    """The readers' differences, kept as they were."""

    rent = 0
    house = 1


class _carried:
    """What the reader keeps from one record to the next (quirk): a line cut short leaves the numbers and words it
    didn't reach as the record before had them, as the old reader's arrays did."""

    __slots__ = ("numbers", "words")

    def __init__(self) -> None:
        self.numbers = [0] * 30
        self.words = [""] * 4

    def update(self, values: list[object], into: range) -> None:
        """The numbers at into set from values, where they were read."""
        for i, v in zip(into, values, strict=False):
            if v is not None:
                self.numbers[i] = v  # type: ignore[assignment]


def loads(g: GameWorld, in_: LineCursor, kind: record_kind, loaded: Callable[[Object, int], None]) -> None:
    """Reads object records from the line in_.line on, to the end of the file, calling loaded(obj, where it was) for
    each object made; load_error if a record is broken partway through."""
    file_kind = "rent" if kind == record_kind.rent else "house"
    c = _carried()
    t = c.numbers

    while not in_.eof:
        if not in_.line.startswith("#"):
            in_.next()
            continue
        s = scanf(in_.line[1:], "%d")
        if s.read != 1:
            in_.next()  # skip it, or the loop never moves on
            continue
        nr = s[0]
        temp: Object | None
        if nr == -1:  # then it is unique
            temp = g.create_object()
            temp.item_number = None
            if kind == record_kind.rent:
                temp.size = Size.MEDIUM
        elif nr < 0 or nr >= 999999 or (temp := g.read_object(obj_vnum(nr))) is None:
            in_.next()
            continue

        # its place and values, four flags words and more values; each read only if the one before was
        in_.next()
        s = scanf(in_.line, "%d " * 9 + "%s " * 4 + "%d " * 8)
        c.update(list(s[:9]), range(0, 9))
        c.words = [w if w is not None else old for w, old in zip(s[9:13], c.words, strict=True)]
        c.update(list(s[13:]), range(13, 21))
        locate = t[0]
        for i in range(8):
            temp.value[i] = t[i + 1]
        for i in range(4):  # quirk: a house file's fourth flags word is its third again
            word = c.words[2 if kind == record_kind.house and i == 3 else i]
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

            more = in_.next()
            s = scanf(in_.line, "%d " * 8)
            if not more or s.read != 8:
                raise in_.fail(f"{file_kind} object #{nr}: expected its type, wear flags, weight and costs")
            c.update(list(s), range(0, 8))
            temp.type_flag = member_or(ItemType, t[0], temp.type_flag, f"{file_kind} object #{nr}")
            for i in range(4):
                temp.wear_flags = temp.wear_flags.with_word(i, t[i + 1])
            temp.weight = t[5]
            temp.cost = t[6]
            if kind == record_kind.house:  # quirk: a rented object's cost per day is its prototype's
                temp.cost_per_day = t[7]

            temp.affected.clear()  # (the record has them all)
            temp.ex_description.clear()

            in_.next()
            _read_extras(in_, temp, kind, file_kind, nr, c)
        loaded(temp, locate)


def _read_extras(in_: LineCursor, temp: Object, kind: record_kind, file_kind: str, nr: int, c: _carried) -> None:
    """The lines after an object's XAP numbers: G, U, Z, A, E and S, up to the next object."""
    t = c.numbers
    j = 0  # quirk: affects and spellbook pages share one count
    while not in_.eof:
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
            c.update(list(scanf(in_.line, "%d %d %d")), range(0, 3))  # each read only if the one before was
            if j < MAX_OBJ_AFFECT:
                apply = member_or(Apply, t[0], Apply.NONE, f"{file_kind} object #{nr}")
                temp.set_affect(j, apply, t[1], affect_checked_specific(apply, t[2]))
                j += 1
            in_.next()
        elif letter == "G":
            in_.next()
            s = scanf(in_.line, "%lld")
            if s.read == 1:
                temp.generation = s[0]
            in_.next()
        elif letter == "U":
            in_.next()
            uid = scanf(in_.line, "%lld").get(0, temp.unique_id)
            # -1 is an object not yet given one; no real one is negative.
            if uid < -1:
                mud_log("SYSERR: Object #{:d} has unique id {:d}, which can't be; giving it a new one.",
                        raw_or_none(obj_get_vnum(temp)), uid)  # fmt: skip
                uid = -1
            temp.unique_id = uid
            in_.next()
        elif letter == "S":
            if j >= SPELLBOOK_SIZE:
                mud_log("SYSERR: Too many spells in spellbook loading rent file")
            in_.next()
            c.update(list(scanf(in_.line, "%d %d")), range(0, 2))  # each read only if the one before was
            # quirk: a rented spellbook's pages aren't read; a house's are, as many as the spellbook holds (past
            # them, the old reader wrote past its end)
            if kind == record_kind.house and j < SPELLBOOK_SIZE:
                temp.set_spell(j, t[0], t[1])
            j += 1
            in_.next()
        elif letter == "Z":
            in_.next()
            temp.size = member_or(Size, scanf(in_.line, "%d").get(0, temp.size.id), temp.size, "an object's record")
            in_.next()
        else:  # '#', '$' or anything else ends the object
            return


def dumps(obj: Object, locate: int) -> str:
    """obj's record, where it is being kept at locate: a wear position + 1, 0 for carried or in the room, or -n for n
    containers deep."""
    flags = " ".join(flag_letters(obj.extra_flags.word(i)) for i in range(4))
    first = " ".join(f"{obj.value[i]:d}" for i in range(8))
    rest = " ".join(f"{obj.value[i]:d}" for i in range(8, 16))
    wear = " ".join(f"{int32(obj.wear_flags.word(i)):d}" for i in range(4))  # as signed, as always
    action = obj.action_description.replace("\r", "")
    # every object saves its XAP data (an early return for most once sat here, but its condition was never true)
    out = [
        f"#{raw_or_none(obj_get_vnum(obj)):d}\n{locate:d} {first} {flags} {rest}\n",
        f"XAP\n{obj.name or 'undefined'}~\n{obj.short_description or 'undefined'}~\n"
        f"{obj.description or 'undefined'}~\n{action}~\n",
        f"{obj.type_flag.id:d} {wear} {obj.weight:d} {obj.cost:d} {obj.cost_per_day:d}\n",
    ]
    if obj.generation:
        out.append(f"G\n{obj.generation:d}\n")
    if obj.unique_id:
        out.append(f"U\n{obj.unique_id:d}\n")
    out.append(f"Z\n{obj.size.id:d}\n")
    out += [f"A\n{a.location.id:d} {a.modifier:d} {a.specific:d}\n" for a in obj.affected if a.modifier]
    out += [
        f"E\n{ex.keyword}~\n{ex.description.replace(chr(13), '')}~\n"
        for ex in obj.ex_description
        if ex.keyword and ex.description
    ]
    for spell in obj.spellbook:
        if spell.spellname == 0:
            break
        out.append(f"S\n{spell.spellname:d} {spell.pages:d}\n")
    return "".join(out)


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
            obj_to_room(obj, self.room_)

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
