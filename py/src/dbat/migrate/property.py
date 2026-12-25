"""The migration's pods and capsule houses (M8b): each one in the old data made a Vehicle or a Structure of its
model's prototype, by who holds its key; and its keys, hatches and controls gone, wherever they are kept.

- **A pod in play** (a ship whose hatch lies in a house room, as the game puts it back where it stands at boot)
  becomes a Vehicle standing where the ship stood; **a capsule house** (deploy's rooms, 18800 to 19199, each house
  numbered by its first room, which is its key's number too) a Structure of its kind's prototype, standing where its
  door says the house stood, or nowhere if its door is lost (as for most: listed, for staff to place).
- **Who owns it:** of the players holding its key, the one who logged in last; the others, and the guests of its
  house records, are authorized. With no holder, a pod is unowned, and a house unused (no owner either way).
- **What lies inside** goes on its tiles, as it lay in its rooms; a pod's or house's with nothing stored inside (its
  hatch, its controls, its keys, and a house's furnishings, the objects its prototype's resets put in one, don't
  count) isn't made at all.
- **Keys, hatches and controls** (the pods' and capsule houses' keys, every hatch, controls and ship object) are taken
  out of the players' rent files and the Save Rooms; a key that also opens a door in the world is kept.
- **The rooms** stay in the world, as the spec leaves them; those made into one are no longer Save Rooms (what they
  kept is on its tiles), nor are deploy's rooms, and their resets no longer load hatches, controls, ships or keys. A
  player whose place was one of them is on its tile. The world's other ships (whose hatches its resets load) are as
  they were, until the grid is converted.

What it made, and what became of each, is in the report."""

from __future__ import annotations

import contextlib
import io
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from pydantic import BaseModel

from dbat.consts import (
    VAL_HATCH_KEY,
    VAL_HATCH_SPOT,
    VAL_VEHICLE_KEY,
    ItemType,
    RoomFlag,
)
from dbat.convert_property import (
    CAPSULES,
    POOL,
    Made,
    PropertyReport,
    RoomSet,
    boot_with_houses,
    capsule_prototypes,
    key_holders,
    make_from_rooms,
    model_prototype,
    ships_in_play,
)
from dbat.database.engine import open_database
from dbat.database.world import SqlWorld
from dbat.entities import Object
from dbat.entities.game_world import game_world_create
from dbat.entities.location import NOWHERE, GridKind
from dbat.entities.resets import GiveObject, LoadObject, PutObject, WearObject, each_reset, remove_resets
from dbat.entities.structures import Hatch, Prototype
from dbat.entities.zone import Zone
from dbat.legacy.hcontrol import House
from dbat.migrate.rules import room_number, state_place_slots
from dbat.storage import kept_json
from dbat.storage.save_rooms import load_saved_room
from dbat.storage.structures import save_structure
from dbat.storage.world import save_zone
from dbat.storage.world_store import WorldKind
from dbat.structs import GameWorld
from dbat.systems.room_layout import placed
from dbat.util.log import set_logfile
from dbat.vnum import obj_vnum, room_vnum

__all__ = ["Outcome", "Property", "convert_pods_and_houses"]

_DOOR = obj_vnum(18801)  # deploy's door, inside each capsule house: its spot is where the house stood
_RECORD = re.compile(r"^#(-?\d+)\s*$", re.M)


@dataclass(frozen=True)
class Outcome:
    """What became of one pod or capsule house."""

    what: str  # its model or kind, and its first room ("Saiyan Pod, room 46100")
    became: str  # "owned", "unowned" (a pod no one holds the key of), "unused" (a house so), or "deleted"
    made: str = ""  # what it became ("Vehicle #V3"), unless it was deleted
    standing: str = ""  # where it stands ("room 300", or "nowhere")
    owner: str | None = None  # the owner's name
    authorized: int = 0
    objects: int = 0  # what lies on its tiles


@dataclass
class Property:
    """What the step did."""

    outcomes: list[Outcome] = field(default_factory=list[Outcome])
    removed: Counter[str] = field(default_factory=Counter[str])  # keys, hatches, controls and ships, by where
    not_removed: int = 0  # those in a rent file or Save Room kept as text, which aren't changed
    keys_kept: list[int] = field(default_factory=list[int])  # keys that open a door in the world too
    players_moved: list[str] = field(default_factory=list[str])  # a player's place, now a tile of one
    save_rooms_ended: int = 0  # rooms no longer Save Rooms
    resets_removed: int = 0  # their resets that put a hatch, controls, a ship or a key in them
    log: list[str] = field(default_factory=list[str])  # what the game logged as wrong meanwhile (SYSERR)
    tiles: dict[int, str] = field(default_factory=dict[int, str])  # each room made into a tile: that tile
    done_with: set[int] = field(default_factory=set[int])  # the rooms of those deleted, and deploy's
    gone: set[int] = field(default_factory=set[int])  # the objects taken out of play: keys, hatches, controls, ships


def _capsule_houses(g: GameWorld, records: dict[room_vnum, House], loaded: set[room_vnum]) -> list[Made]:
    """Each capsule house that keeps anything: its rooms, with what they keep put back, and where its door says it
    stood."""
    made: list[Made] = []
    for first, size, name, *_ in CAPSULES:
        for raw in range(first, first + 99, size):
            rooms = {room_vnum(n) for n in range(raw, raw + size) if g.room(room_vnum(n)) is not None}
            kept = [n for n in rooms if g.world_store.get("saved_rooms", n.value) is not None]
            if not kept or room_vnum(raw) not in rooms:
                continue
            for n in kept:
                if n not in loaded:
                    load_saved_room(g, n)
                    loaded.add(n)
            door = next((o for n in rooms for o in g.at(n.value).contents if o.item_number == _DOOR), None)
            spot = door.value[VAL_HATCH_SPOT] if door is not None else 0
            stood = g.at(spot) if spot > 0 and g.room(room_vnum(spot)) is not None else NOWHERE
            made.append(
                Made(
                    GridKind.STRUCTURE,
                    name,
                    RoomSet(placed(g, room_vnum(raw), rooms)),
                    stood=stood,
                    hatch=Hatch.CLOSED,
                    records=[records[n] for n in rooms if n in records],
                    key=raw,
                    hatch_object=door,
                )
            )
    return made


def _furnishings(p: Prototype) -> set[obj_vnum]:
    """What a prototype's resets put in one as it's made."""
    return {r.obj for o in p.overrides.values() for r, _ in each_reset(o.resets) if isinstance(r, LoadObject)}


def _left_out(g: GameWorld) -> tuple[frozenset[obj_vnum], list[int]]:
    """The objects that go: every hatch, controls and ship object, and the keys of the ships and capsule houses (but
    one that opens a door in the world); and those keys kept."""
    gone: set[obj_vnum] = set()
    keys: set[int] = {first + i for first, size, *_ in CAPSULES for i in range(0, 99, size)}
    for p in g.object_prototypes.all():
        if p.item_number is None:
            continue
        if p.type_flag in (ItemType.HATCH, ItemType.CONTROL, ItemType.VEHICLE):
            gone.add(p.item_number)
        if p.type_flag is ItemType.VEHICLE and p.value[VAL_VEHICLE_KEY] > 0:
            keys.add(p.value[VAL_VEHICLE_KEY])
        if p.type_flag is ItemType.HATCH and p.value[VAL_HATCH_KEY] > 0:
            keys.add(p.value[VAL_HATCH_KEY])
    doors = {e.key.value for room in g.rooms.all() for e in room.exits.values() if e.key is not None}
    real = {k for k in keys if (p := g.obj_proto(obj_vnum(k))) is not None and p.type_flag is ItemType.KEY}
    gone |= {obj_vnum(k) for k in real - doors}
    return frozenset(gone), sorted(real & doors)


def _stored(g: GameWorld, m: Made, gone: frozenset[obj_vnum], furnishings: set[obj_vnum]) -> list[Object]:
    """What lies in its rooms that counts as stored there."""
    skipped = {o.id for o in (m.controls, m.hatch_object) if o is not None}
    return [
        o
        for n in m.rooms.rooms.values()
        for o in g.at(n.value).contents
        if o.id not in skipped
        and o.type_flag is not ItemType.VEHICLE
        and o.item_number not in gone
        and o.item_number not in furnishings
    ]


def _owners(g: GameWorld, m: Made, holders: dict[int, set[int]]) -> tuple[int | None, set[int]]:
    """Of those holding its key, the one who logged in last owns it; the others, and its records' guests, may use it."""
    last = {p.id: p.last for p in g.player_table}
    held: set[int] = holders.get(m.key, set()) if m.key is not None else set()
    owner = max(held, key=lambda i: (last.get(i, 0), -i)) if held else None
    authorized = (held | {i for h in m.records for i in h.guests if g.player_name(i) is not None}) - {owner}
    return owner, authorized


def _shown(where: object) -> str:
    n = room_number(cast("int | str | None", getattr(where, "shown", None)))
    return f"room {n}" if n is not None and n >= 0 else "nowhere"


def _make_all(g: GameWorld, done: Property) -> tuple[dict[int, str], frozenset[obj_vnum]]:
    """Every pod in play and capsule house made, or not: by each of their rooms' numbers (and deploy's), the tile it
    is now ("" if none: a deleted one's); and the objects that go."""
    kept = boot_with_houses(g)
    records = {h.vnum: h for h in kept if isinstance(h.vnum, room_vnum)}
    loaded = set(records)
    pods = ships_in_play(g, records)
    report = PropertyReport()
    capsules = capsule_prototypes(g, report)
    houses = _capsule_houses(g, records, loaded)
    gone, done.keys_kept = _left_out(g)
    holders = key_holders(g, {m.key for m in pods + houses if m.key is not None})
    models: dict[str, Prototype] = {}
    tiles: dict[int, str] = {}
    for m in pods + houses:
        first = min(n.value for n in m.rooms.rooms.values())
        what = f"{m.model}, room {first}"
        if m.kind is GridKind.VEHICLE:
            prototype = models.get(m.model)
            if prototype is None:
                prototype = models[m.model] = model_prototype(g, m, report)
        else:
            prototype = capsules.get(max(c[0] for c in CAPSULES if c[0] <= first))
            if prototype is None:
                done.log.append(f"{what}: its kind has no prototype (its first house's rooms aren't there)")
                continue
        if not _stored(g, m, gone, _furnishings(prototype)):
            done.outcomes.append(Outcome(what, "deleted"))
            continue
        owner, authorized = _owners(g, m, holders)
        s = make_from_rooms(g, m, prototype, (owner, authorized), report, left_out=gone)
        if m.stood.exists():
            s.place_at(m.stood)
            if not save_structure(g, s):
                done.log.append(f"{s.label} couldn't be saved where it stands")
        became = "owned" if owner is not None else "unowned" if m.kind is GridKind.VEHICLE else "unused"
        objects = sum(len(list(g.objects_in(t.contents))) for t in s.tiles.values())
        done.outcomes.append(
            Outcome(
                what,
                became,
                s.label,
                _shown(s.standing),
                g.player_name(owner) if owner else None,
                len(s.authorized),
                objects,
            )
        )
        for at, n in m.rooms.rooms.items():
            tile = s.tile(at)
            if tile is not None:
                tiles[n.value] = str(tile.location)
    for m in houses + pods:  # (a deleted one's rooms are done with too)
        tiles.update({n.value: tiles.get(n.value, "") for n in m.rooms.rooms.values()})
    tiles.update({n: tiles.get(n, "") for n in POOL if g.room(room_vnum(n)) is not None})
    return tiles, gone


def _without(records: list[kept_json.KeptObjectFile], gone: frozenset[obj_vnum]) -> list[kept_json.KeptObjectFile]:
    # (none of them holds anything: a key, a hatch, controls and a ship object are no containers)
    return [r for r in records if r.object is None or obj_vnum(r.object) not in gone]


def _clean_kept(g: GameWorld, done: Property, gone: frozenset[obj_vnum]) -> None:
    """The keys, hatches, controls and ships taken out of the rent files and the Save Rooms."""
    store = g.world_store
    for kind in cast("Iterable[WorldKind]", ("rents", "saved_rooms")):
        changed: list[BaseModel] = []
        for doc in store.all(kind):
            kept = cast("kept_json.RentDocument | kept_json.SavedRoomDocument", doc)
            if kept.text is not None:
                done.not_removed += sum(1 for v in _RECORD.findall(kept.text) if obj_vnum(int(v)) in gone)
                continue
            left = _without(kept.objects, gone)
            if len(left) != len(kept.objects):
                done.removed["from the rent files" if kind == "rents" else "from the Save Rooms"] += len(
                    kept.objects
                ) - len(left)
                kept.objects = left
                changed.append(kept)
        if changed:
            store.save(kind, changed)


def _end_rooms(g: GameWorld, done: Property, rooms: set[int], gone: frozenset[obj_vnum]) -> None:
    """The rooms made into one (and deploy's) no longer Save Rooms, what they kept (on the tiles now, or deleted with
    its pod or house) gone, and their resets no longer putting hatches, controls, ships or keys in them (which would
    bring the old ship objects back beside the Vehicles)."""
    store = g.world_store
    for n in sorted(rooms):
        if store.get("saved_rooms", n) is not None:
            store.delete("saved_rooms", n)
    zones: dict[int, Zone] = {}
    for n in sorted(rooms):
        room = g.room(room_vnum(n))
        if room is None or room.zone is None:
            continue
        if RoomFlag.SAVE in room.room_flags:
            room.room_flags &= ~RoomFlag.SAVE
            done.save_rooms_ended += 1
            zones[room.zone.number.value] = room.zone
        before = sum(1 for _ in each_reset(room.resets))
        if remove_resets(room.resets, lambda r: isinstance(r, LoadObject | GiveObject | PutObject | WearObject)
                         and r.obj in gone):  # fmt: skip
            done.resets_removed += before - sum(1 for _ in each_reset(room.resets))
            zones[room.zone.number.value] = room.zone
    for zone in zones.values():
        if not save_zone(g, zone):
            done.log.append(f"zone #{zone.number.value} couldn't be saved")


def _move_players(g: GameWorld, done: Property, tiles: dict[int, str]) -> None:
    """A player's place in a room made into a tile, that tile (in a deleted one's room: as it was, a room)."""
    store = g.world_store
    documents: dict[WorldKind, list[BaseModel]] = {"characters": store.all("characters")}
    changed: dict[int, BaseModel] = {}
    for character in documents["characters"]:
        for slot in state_place_slots({"characters": [character]}):
            n = room_number(slot.get())
            if n is not None and tiles.get(n):
                slot.set(tiles[n])
                done.players_moved.append(f"{slot.where}, room {n}, is {tiles[n]}")
                changed[id(character)] = character
    if changed:
        store.save("characters", list(changed.values()))


def convert_pods_and_houses(work: Path, database: Path) -> Property:
    """The pods and capsule houses of the old data in work, in its new database, made Vehicles and Structures."""
    from dbat.migrate.pipeline import syserrs

    done = Property()
    log = io.StringIO()
    engine = open_database(str(database))
    before = set_logfile(log)
    try:
        with contextlib.chdir(work):
            g = game_world_create()
            g.world_store = SqlWorld(engine)
            tiles, gone = _make_all(g, done)
            _end_rooms(g, done, set(tiles), gone)
            _clean_kept(g, done, gone)
            _move_players(g, done, tiles)
            done.tiles = {n: t for n, t in sorted(tiles.items()) if t}
            done.done_with = {n for n, t in tiles.items() if not t}
            done.gone = {v.value for v in gone}
    finally:
        set_logfile(before)
        engine.dispose()
    done.log += syserrs(log.getvalue())
    return done
