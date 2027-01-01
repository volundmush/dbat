"""What the migration rewrites (M9): every place a document names that the migration moves or deletes. A room is moved
when it becomes a tile (a pod's or capsule house's room, made one of a Vehicle or Structure); deleted when the spec
deletes it.

- **Places** (exits, zones' orbits, warp points and launches, landing sites, named places, shops' rooms, a Structure's
  or Vehicle's standing): a moved room's become its tile, but for a Structure or Vehicle prototype's (each one made of
  it would lead to the same tile) and the exits of rooms done with (made tiles, or a deleted pod's). The
  configuration's rooms and an object's values (a portal's destination, a hatch's outside...) hold a room's number
  only: a moved room's are left, and listed, but for objects taken out of play (the old ships and houses).
- **Scripts:** a room a command names (at, teleport, goto, zoneecho, door, and load's for a mob, each in its m, o and w
  forms, and all but goto as the owner's own, %teleport%), or a `%findmob.N(...)%` or `%findobj.N(...)%`, becomes the
  tile; a comparison of where someone or something is with a room, `%actor.room.vnum% == N`, becomes one of the place,
  `%actor.place% == #V1:0:1:0`. A variable set to a room (`set route1s1 35780`) is set to the tile when all the script
  uses it as is a place (a command's room, or a find's) and it isn't global or remote; else it's listed, as is one
  the script never uses. A room computed (`%room.vnum% + 1`) isn't seen: it may break (as the spec's rules accept). A
  room trigger comparing its own number with a moved room, `%self.vnum% == N`, becomes `%self.place% == #V1:0:1:0`:
  true on that tile, as it was in the room, and false anywhere else, as it was. A place's number compared by order
  with a room's is listed; when the rooms moved are space's, the old test of being in space,
  `%actor.room.vnum% >= 20000` (or `< 20000`), becomes the SPACE flag's, `%actor.room.roomflag(SPACE)%` (or
  `!%actor.room.roomflag(SPACE)%`).
- **Anything naming a deleted room** stops the migration, listed by where it is (a trigger by its number and line), to
  be changed in the spec or the world first; but a comparison by order, which names a number more than a room: listed.
- **An exit's number as a command's room** (`ogoto %self.room.east(vnum)%`, a ship flying on) becomes the exit's place
  (`%self.room.east(room)%`) in every trigger, moved or not: the same room from a room, and from a tile (which has no
  number: -1) the tile it leads to. Listed.

A room's own triggers are its tile's when it is made one (dbat.convert_property puts them on its override): they're
counted.

- **The C++'s UIDs** (} and a bare number, or }C305 as the port wrote them before 2026-12-26) in a trigger's script or a
  player's saved variable become today's (#C305, #O1300005, #R300), each listed: } isn't read any more."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Set
from dataclasses import dataclass, field
from typing import cast

from pydantic import BaseModel

from dbat.consts import Direction, ItemType
from dbat.dg.uids import todays_uids
from dbat.item_values import ITEM_VALUES, ValueKind
from dbat.migrate.rules import PlaceSlot, place_slots, room_number
from dbat.storage.character_json import VariablesDocument
from dbat.storage.content_json import ObjectPrototypeFile, TriggerPrototypeFile
from dbat.storage.kept_json import KeptObjectFile, KeptStructureDocument, RentDocument, SavedRoomDocument
from dbat.storage.world_json import ZoneFile
from dbat.storage.world_store import WorldKind

__all__ = ["IN_SPACE", "NAMING", "SELF_COMPARED", "Rewritten", "rewrite", "room_words", "script_rooms"]

SELF_COMPARED = "a comparison of the room's own number"

# what can name a room, of the world's documents and the state's (but the players', dbat/migrate/rules.py's)
NAMING: tuple[WorldKind, ...] = (
    "zones", "areas", "structure_prototypes", "vehicle_prototypes", "landing_sites", "named_places", "shops", "config",
    "triggers", "objects", "rents", "saved_rooms", "structures", "vehicles",
)  # fmt: skip


@dataclass
class Rewritten:
    """What the rewriting did, and what it couldn't."""

    rewritten: list[str] = field(default_factory=list[str])  # each place or script line changed
    left: list[str] = field(default_factory=list[str])  # naming a moved room, and left: what holds it can't name a tile
    triggers_moved: int = 0  # the moved rooms' own triggers, on their tiles now
    blocked: list[str] = field(default_factory=list[str])  # naming a deleted room

    def __bool__(self) -> bool:
        return not self.blocked

    def add(self, other: Rewritten) -> None:
        self.rewritten += other.rewritten
        self.left += other.left
        self.blocked += other.blocked
        self.triggers_moved += other.triggers_moved


# ---- scripts ---------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ScriptRoom:
    """A room a script's line names: where it is in the line, what names it, and how it's written for a tile (None:
    it can't be)."""

    line: int  # from 1
    start: int
    end: int
    number: int
    what: str  # "wteleport's room", "a comparison of where actor is"...
    as_tile: Callable[[str], str] | None
    in_space: bool = False  # the old test of being in space by number: rewritten whether or not the room is moved
    blocks: bool = True  # (a comparison by order with a deleted room is listed: it names a number, not that room)


_ROOM_WORD = re.compile(r"(?:#R)?(\d+)")
_VARIABLE_WORD = re.compile(r"%(\w+)%")
_WORD = re.compile(r"\S+")
_DOOR_FIELDS = ("description", "flags", "key", "name", "room", "purge")  # (dg_door_fields: a field is its prefix)
# the commands naming a room, by what follows the m, o or w (or what's between the %s): which of their words it is
_ROOM_AT = {"at": 0, "teleport": 1, "goto": 0, "zoneecho": 0, "door": 0, "load": 2}
_FIND = re.compile(r"%find(?:mob|obj)\.(?:#R)?(\d+)\(")
_FIND_VARIABLE = re.compile(r"%find(?:mob|obj)\.%(\w+)%\(")
_PATH = r"%([A-Za-z_][\w.]*)\.vnum%"
_COMPARED = re.compile(rf"{_PATH}(\s*(?:==|!=)\s*)(?:#R)?(\d+)\b|(?<![\w#])(\d+)(\s*(?:==|!=)\s*){_PATH}")
_ORDERED = re.compile(rf"{_PATH}\s*(<=|>=|<|>)\s*(?:#R)?(\d+)\b|(?<![\w#])(\d+)\s*(<=|>=|<|>)\s*{_PATH}")
_REVERSED = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}
_SET = re.compile(r"\s*(?:set|eval)\s+(\w+)\s+((?:#R)?(\d+))\s*$", re.IGNORECASE)
_USE = re.compile(r"%(\w+)[%.]")
_SHARED = re.compile(r"\s*(?:global|remote)\s+(.*)$", re.IGNORECASE)
IN_SPACE = "the old test of being in space"


def _command(word: str) -> str | None:
    """What a script command naming a room does ("teleport"), from its name ("wteleport", or "%teleport%" for the
    owner's own)."""
    w = word.lower()
    if (m := _VARIABLE_WORD.fullmatch(w)) is not None:
        return m[1] if m[1] in _ROOM_AT and m[1] != "goto" else None  # (there is no %goto%)
    if w[:1] in ("m", "o", "w") and w[1:] in _ROOM_AT and w != "wgoto":
        return w[1:]
    return None


def _door_field(word: str) -> str | None:
    w = word.lower()
    return next((f for f in _DOOR_FIELDS if w and f.startswith(w)), None)


def room_words(line: str) -> Iterator[tuple[int, str, str, bool]]:
    """The words of a command's line naming a room: where each starts, the word, what it is, and whether a tile can be
    named there (a tile has no doors of a room's)."""
    stripped = line.lstrip()
    words = [(m.start() + len(line) - len(stripped), m.group()) for m in _WORD.finditer(stripped)]
    if not words or (does := _command(words[0][1])) is None:
        return
    args = words[1:]
    at = [_ROOM_AT[does]]
    if does == "load" and not (args and "mob".startswith(args[0][1].lower()) and args[0][1]):
        return  # (an object is loaded onto someone or into something, not into a room)
    if does == "door" and len(args) > 3 and _door_field(args[2][1]) == "room":
        at.append(3)
    for i in at:
        if i < len(args):
            what = f"{words[0][1]}'s room" if i == at[0] else f"{words[0][1]}'s room to lead to"
            yield args[i][0], args[i][1], what, not (does == "door" and i == 0)


def _commanded(n: int, line: str) -> Iterator[ScriptRoom]:
    for start, word, what, can in room_words(line):
        if (m := _ROOM_WORD.fullmatch(word)) is not None:
            yield ScriptRoom(n, start, start + len(word), int(m[1]), what, (lambda tile: tile) if can else None)


def _compared(n: int, line: str, room_trigger: bool) -> Iterator[ScriptRoom]:
    for m in _COMPARED.finditer(line):
        path, between, number = (m[1], m[2], m[3]) if m[1] is not None else (m[6], m[5], m[4])
        if path.endswith(".room"):
            who = path.removesuffix(".room")

            def as_tile(tile: str, who: str = who, between: str = between, first: bool = m[1] is not None) -> str:
                return f"%{who}.place%{between}{tile}" if first else f"{tile}{between}%{who}.place%"

            yield ScriptRoom(n, m.start(), m.end(), int(number), f"a comparison of where {who} is", as_tile)
        elif path == "self" and room_trigger:

            def as_place(tile: str, between: str = between, first: bool = m[1] is not None) -> str:
                return f"%self.place%{between}{tile}" if first else f"{tile}{between}%self.place%"

            yield ScriptRoom(n, m.start(), m.end(), int(number), SELF_COMPARED, as_place)


def _ordered(n: int, line: str, room_trigger: bool, space_from: int | None) -> Iterator[ScriptRoom]:
    """A place's number compared by order with a room's: the old test of being in space (>= space's first room, or
    < it) becomes the SPACE flag's; any other is listed."""
    for m in _ORDERED.finditer(line):
        path, op, number = (m[1], m[2], m[3]) if m[1] is not None else (m[6], _REVERSED[m[5]], m[4])
        room = path if path.endswith(".room") else "self" if path == "self" and room_trigger else None
        if room is None:
            continue  # (a mob's or an object's own number)
        if space_from is not None and int(number) == space_from and op in (">=", "<"):
            flag = f"%{room}.roomflag(SPACE)%" if op == ">=" else f"!%{room}.roomflag(SPACE)%"
            yield ScriptRoom(n, m.start(), m.end(), int(number), IN_SPACE, lambda _, f=flag: f, in_space=True)
        else:
            who = f"where {room.removesuffix('.room')} is" if room != "self" else "the room's own number"
            yield ScriptRoom(n, m.start(), m.end(), int(number), f"a comparison by order of {who}", None, blocks=False)


def _variables(lines: list[str]) -> dict[str, bool | None]:
    """The variables a script uses as a place (a command's room, or a find's), each with whether that is all it's
    used as (else it isn't set to a tile); and those it never uses, and doesn't share, as None."""
    places: dict[str, int] = {}
    uses: dict[str, int] = {}
    shared: set[str] = set()
    for line in lines:
        for _, word, _, _ in room_words(line):
            if (m := _VARIABLE_WORD.fullmatch(word)) is not None:
                places[m[1]] = places.get(m[1], 0) + 1
        for m in _FIND_VARIABLE.finditer(line):
            places[m[1]] = places.get(m[1], 0) + 1
        for m in _USE.finditer(line):
            uses[m[1]] = uses.get(m[1], 0) + 1
        if (m := _SHARED.match(line)) is not None:
            shared.update(_WORD.findall(m[1]))  # (another trigger may use it as anything)
    found: dict[str, bool | None] = {n: c == uses.get(n, 0) and n not in shared for n, c in places.items()}
    for line in lines:
        if (m := _SET.match(line)) is not None and m[1] not in uses and m[1] not in shared:
            found[m[1]] = None
    return found


def _set(n: int, line: str, variables: Mapping[str, bool | None]) -> Iterator[ScriptRoom]:
    if (m := _SET.match(line)) is None or m[1] not in variables:
        return
    if (can := variables[m[1]]) is None:  # (a number, or a room: either way nothing reads it; listed, not blocking)
        what = f"the variable {m[1]}, never used,"
        yield ScriptRoom(n, m.start(2), m.end(2), int(m[3]), what, None, blocks=False)
    else:
        what = f"the variable {m[1]}'s room" + ("" if can else " (used as more than a place)")
        yield ScriptRoom(n, m.start(2), m.end(2), int(m[3]), what, (lambda tile: tile) if can else None)


def script_rooms(script: str, attach: str, *, space_from: int | None = None) -> Iterator[ScriptRoom]:
    """Every room a trigger's script names, as the module says, line by line; attach: what the trigger is attached
    to ("room": its self is a room); space_from, space's first room, when the rooms moved are space's: a place's number
    compared by order with it is the old test of being in space."""
    lines = script.split("\n")
    variables = _variables(lines)
    for n, line in enumerate(lines, 1):
        yield from _commanded(n, line)
        yield from _set(n, line, variables)
        for m in _FIND.finditer(line):
            start = m.start(1) - (2 if line[m.start(1) - 2 : m.start(1)] == "#R" else 0)
            yield ScriptRoom(n, start, m.end(1), int(m[1]), "a find's room", lambda tile: tile)
        yield from _compared(n, line, attach == "room")
        yield from _ordered(n, line, attach == "room", space_from)


def _scripts(triggers: Iterable[TriggerPrototypeFile], moved: Mapping[int, str], deleted: Set[int],
             space_from: int | None, done: Rewritten) -> list[BaseModel]:  # fmt: skip
    changed: list[BaseModel] = []
    for trigger in triggers:
        lines = trigger.script.split("\n")
        found = script_rooms(trigger.script, trigger.attach, space_from=space_from)
        where = f"trigger {trigger.number} ({trigger.name}), line"
        for r in sorted(found, key=lambda r: (r.line, -r.start)):
            if r.in_space and r.as_tile is not None:
                line = lines[r.line - 1]
                new = r.as_tile("")
                lines[r.line - 1] = line[: r.start] + new + line[r.end :]
                done.rewritten.append(f"{where} {r.line}: {r.what}, by room {r.number}, is {new}")
            elif r.number in deleted and r.blocks:
                done.blocked.append(f"{where} {r.line}: {r.what} is room {r.number}, which is deleted")
            elif r.number in deleted:
                done.left.append(f"{where} {r.line}: {r.what} is room {r.number}, which is deleted")
            elif r.number in moved and r.as_tile is None:
                done.left.append(f"{where} {r.line}: {r.what} is room {r.number}, now {moved[r.number]}")
            elif r.number in moved and r.as_tile is not None:
                line = lines[r.line - 1]
                new = r.as_tile(moved[r.number])
                lines[r.line - 1] = line[: r.start] + new + line[r.end :]
                done.rewritten.append(f"{where} {r.line}: {r.what}, room {r.number}, is {moved[r.number]}")
        script = "\n".join(lines)
        if script != trigger.script:
            trigger.script = script
            changed.append(trigger)
    return changed


def _uids(documents: Mapping[WorldKind, list[BaseModel]], done: Rewritten) -> dict[WorldKind, list[BaseModel]]:
    """The C++'s UIDs in triggers' scripts and players' saved variables made today's, as the module says."""
    changed: dict[WorldKind, list[BaseModel]] = {}
    for trigger in cast("list[TriggerPrototypeFile]", documents.get("triggers", [])):
        lines = trigger.script.split("\n")
        for n, line in enumerate(lines):
            lines[n], changes = todays_uids(line)
            done.rewritten += [f"trigger {trigger.number} ({trigger.name}), line {n + 1}: {c}" for c in changes]
        if (script := "\n".join(lines)) != trigger.script:
            trigger.script = script
            changed.setdefault("triggers", []).append(trigger)
    for doc in cast("list[VariablesDocument]", documents.get("variables", [])):
        for v in doc.variables:
            v.value, changes = todays_uids(v.value)
            done.rewritten += [f"{doc.key}'s variable {v.name}: {c}" for c in changes]
            if changes:
                changed.setdefault("variables", []).append(doc)  # (once: rewrite() drops the repeats)
    return changed


_EXIT_NUMBER = re.compile(rf"%([A-Za-z_][\w.]*\.(?:{'|'.join(d.label for d in Direction)}))\(vnum\)%", re.IGNORECASE)


def _exit_places(triggers: Iterable[TriggerPrototypeFile], done: Rewritten) -> list[BaseModel]:
    """A command's room that is an exit's number (`ogoto %self.room.east(vnum)%`) made the exit's place
    (`%self.room.east(room)%`): the same room from a room, and the tile from a tile, which has no number."""
    changed: list[BaseModel] = []
    for trigger in triggers:
        lines = trigger.script.split("\n")
        for n, line in enumerate(lines):
            for start, word, what, can in sorted(room_words(line), reverse=True):
                if can and (m := _EXIT_NUMBER.fullmatch(word)) is not None:
                    new = f"%{m[1]}(room)%"
                    line = line[:start] + new + line[start + len(word) :]
                    done.rewritten.append(f"trigger {trigger.number} ({trigger.name}), line {n + 1}: {what}, {new}")
            lines[n] = line
        if (script := "\n".join(lines)) != trigger.script:
            trigger.script = script
            changed.append(trigger)
    return changed


# ---- places and values -----------------------------------------------------------------------------------------


_NUMBERS_ONLY: frozenset[WorldKind] = frozenset({"config"})  # its rooms are numbers: no tile
_PROTOTYPES: frozenset[WorldKind] = frozenset({"structure_prototypes", "vehicle_prototypes"})  # (one for every one)


def _places(kind: WorldKind, slots: Iterable[PlaceSlot], moved: Mapping[int, str], deleted: Set[int],
            done_with: Set[int], done: Rewritten) -> bool:  # fmt: skip
    changed = False
    for slot in slots:
        v = slot.get()
        n = room_number(v)
        if n is None or ((slot.room in moved or slot.room in done_with) and n not in deleted):
            continue  # (a room made into a tile, or done with, keeps its exits as they were: the tile has them)
        if n in deleted:
            done.blocked.append(f"{slot.where} leads to room {v}, which is deleted")
        elif n in moved and kind in _NUMBERS_ONLY:
            done.left.append(f"{slot.where} is room {n}, now {moved[n]}: it holds a room's number only")
        elif n in moved and kind in _PROTOTYPES:
            done.left.append(f"{slot.where} is room {n}, now {moved[n]}: a prototype's can't lead to one tile")
        elif n in moved:
            slot.set(moved[n])
            done.rewritten.append(f"{slot.where}, room {n}, is {moved[n]}")
            changed = True
    return changed


def _value_places(item: str) -> list[str]:
    member = ItemType.__members__.get(item.upper())
    return [f.name for f in ITEM_VALUES[member] if f.kind is ValueKind.PLACE] if member is not None else []


def _values(what: str, objects: Iterable[ObjectPrototypeFile | KeptObjectFile], moved: Mapping[int, str],
            deleted: Set[int], gone: Set[int], done: Rewritten) -> None:  # fmt: skip
    for o in objects:
        if (o.object if isinstance(o, KeptObjectFile) else o.number) in gone:
            continue
        for name in _value_places(o.type):
            v = o.values.get(name)
            if not isinstance(v, int) or isinstance(v, bool):
                continue
            if isinstance(o, KeptObjectFile):
                shown = f"{what}: object {o.object if o.object is not None else '(of its own)'}'s {name}"
            else:
                shown = f"{what} {o.number}'s {name}"
            if v in deleted:
                done.blocked.append(f"{shown} is room {v}, which is deleted")
            elif v in moved:
                done.left.append(f"{shown} is room {v}, now {moved[v]}: a value holds a room's number only")


def _kept_objects(documents: Mapping[WorldKind, list[BaseModel]]) -> Iterator[tuple[str, list[KeptObjectFile]]]:
    for doc in cast("list[RentDocument]", documents.get("rents", [])):
        yield f"player {doc.key}'s rent file", doc.objects
    for doc in cast("list[SavedRoomDocument]", documents.get("saved_rooms", [])):
        yield f"Save Room {doc.room}", doc.objects
    for kind in ("structures", "vehicles"):
        for s in cast("list[KeptStructureDocument]", documents.get(kind, [])):
            for t in s.contents:
                yield f"{kind.removesuffix('s')} {s.number}, tile {t.tile}", t.objects


def _standing(kind: WorldKind, documents: Mapping[WorldKind, list[BaseModel]]) -> Iterator[tuple[BaseModel, PlaceSlot]]:
    for s in cast("list[KeptStructureDocument]", documents.get(kind, [])):
        for name in ("standing", "stood"):
            yield (
                s,
                PlaceSlot(
                    f"{kind.removesuffix('s')} {s.number}'s {name}",
                    lambda s=s, name=name: cast("int | str | None", getattr(s, name)),
                    lambda v, s=s, name=name: setattr(s, name, v),
                ),
            )


def _room_triggers(documents: Mapping[WorldKind, list[BaseModel]], moved: Mapping[int, str], done: Rewritten) -> None:
    for zone in cast("list[ZoneFile]", documents.get("zones", [])):
        for room in zone.rooms:
            if room.number in moved and room.triggers:
                done.triggers_moved += len(room.triggers)


def rewrite(documents: Mapping[WorldKind, list[BaseModel]], moved: Mapping[int, str], deleted: Set[int], *,
            done_with: Set[int] = frozenset(), gone: Set[int] = frozenset(), space_from: int | None = None
            ) -> tuple[Rewritten, dict[WorldKind, list[BaseModel]]]:  # fmt: skip
    """The documents changed in place, as the module says: moved, each moved room's tile (as "#V1:0:1:0"); deleted,
    the rooms deleted; done_with, rooms whose exits are left as they are (a deleted pod's, deploy's); gone, objects
    taken out of play, whose values aren't looked at (the old ships' and houses'); space_from, space's first room when
    the rooms moved are space's (the old test of being in space compares with it). What was done, and the documents
    changed, by kind."""
    done = Rewritten()
    changed = _uids(documents, done)
    if exits := _exit_places(cast("list[TriggerPrototypeFile]", documents.get("triggers", [])), done):
        changed["triggers"] = changed.get("triggers", []) + exits
    for kind, docs in documents.items():
        if kind in ("structures", "vehicles"):
            for doc, slot in _standing(kind, documents):
                if _places(kind, [slot], moved, deleted, done_with, done):
                    changed.setdefault(kind, []).append(doc)
            continue
        for doc in docs:
            if _places(kind, place_slots({kind: [doc]}), moved, deleted, done_with, done):
                changed.setdefault(kind, []).append(doc)
    if triggers := _scripts(
        cast("list[TriggerPrototypeFile]", documents.get("triggers", [])), moved, deleted, space_from, done
    ):
        changed["triggers"] = changed.get("triggers", []) + triggers
    _values("object", cast("list[ObjectPrototypeFile]", documents.get("objects", [])), moved, deleted, gone, done)
    for what, objects in _kept_objects(documents):
        _values(what, objects, moved, deleted, gone, done)
    _room_triggers(documents, moved, done)
    for kind in changed:
        changed[kind] = list({id(d): d for d in changed[kind]}.values())
    return done, changed
