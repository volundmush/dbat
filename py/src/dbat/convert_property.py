"""Makes TEST Structures and Vehicles of the players' ships and houses (PYTHON_PORT.md, "Places"), beside the rooms they
are today. Nothing uses them yet: they stand nowhere, and the rooms, their objects and the ship and house objects stay
as they are, for the game to go on using.

    python -m dbat.convert_property DATA_DIR

What it makes:

- A prototype for each kind of capsule house (deploy's three: 18800, 18900 and 19100, from the first house of each,
  with its capsule, 4, 5 or 6, what pack sold it for, and a reset of the sink deploy put in its second room)
  and for each model of the ships it converts (from the model's first ship: "Saiyan Pod No. 1" for the Saiyan Pods).
  Each room is a tile at the coordinates its compass exits give (one that can't be placed so goes beyond the others),
  and what each room joins is joined the same: an exit to a room of the set leads to its tile ("#S:x:y:z"), any other
  to the room it leads to.
- A Vehicle for each player ship in play: each ship whose hatch lies in a house room, as the game puts it back where
  it stands at boot. Its hatch is the hatch's state, its fuel its controls', its controls tile where they lie.
- A Structure for each other house of etc/hcontrol: the rooms its records name, joined by their exits. It is entered
  where a room of it leads out, and that way out becomes its hatch.
- Who may use one: an owner only if its records are owned ("unowned" ones name the staff member who made them, not an
  owner), and as authorized, its records' guests and whoever holds its key in their rent file.
- What lies in its rooms, as the house files hold it, on its tiles: the hatch, the controls and ships left out.

A ship or house whose rooms differ from its model's or kind's first gets a special layout of its own. Each remembers
where it stood and the room each tile was made from. Left out, and counted: the records in zone 0 (the game's own
rooms, as the auction's), the capsule houses (no house deployed in play; deploy makes Structures of their
prototypes), the ships' rooms with a record and no ship in play.

Before anything is written, every tile is checked against its room (name, description, sector, flags, gravity, extra
descriptions, exits) and the objects on it against its room's, object by object, as read back from the files. It prints
counts only. The world and the players must be in the database (dbat.import_world, dbat.import_state) first; shut the
game down first: it writes the prototypes, Structures and Vehicles there."""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import io
import os
import re
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from dbat.boot import boot_world
from dbat.consts import (
    CONFIG_FILE,
    VAL_CONTROL_ENGINE,
    VAL_CONTROL_FUEL,
    VAL_CONTROL_FUEL_TICKS,
    VAL_HATCH_DEST,
    VAL_HATCH_OUTSIDE,
    VAL_VEHICLE_KEY,
    VAL_VEHICLE_ROOM,
    ContainerFlag,
    Direction,
    ExitFlag,
    HouseMode,
    ItemType,
    RoomFlag,
)
from dbat.convert_space import ConvertFailed, exit_fields, plain_exit
from dbat.entities import Object, Room
from dbat.entities.areas import Coordinates, Shape, ShapeKind, Tile, TileOverride
from dbat.entities.game_world import game_world_create
from dbat.entities.location import NOWHERE, GridKind, GridRef, Location
from dbat.entities.object import ObjectTemplate
from dbat.entities.resets import LoadObject, each_reset
from dbat.entities.structures import Hatch, Prototype, Structure
from dbat.legacy.hcontrol import House
from dbat.load_error import LoadError
from dbat.olc.limits import MAX_DUPLICATES
from dbat.registry import IdList
from dbat.storage.etc import load_config
from dbat.storage.players import load_index
from dbat.storage.save_rooms import load_saved_room, read_house_records
from dbat.storage.structures import instance_folder, load_structures, save_structure
from dbat.storage.world import NOT_IMPORTED, prototype_folder, save_prototype
from dbat.structs import GameWorld
from dbat.util.log import set_logfile
from dbat.vnum import obj_vnum, room_vnum
lazy from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database  # lazy: SQLAlchemy
lazy from dbat.database.world import SqlWorld
lazy from dbat.storage import kept_json, structure_json, world_json  # lazy: pydantic

__all__ = ["CAPSULES", "PropertyReport", "convert_property", "main"]

# deploy's capsule houses: (the first room, rooms each, what the kind is called, its capsule, what pack sold it for)
CAPSULES = (
    (18800, 4, "Small capsule house", 4, 65000),
    (18900, 5, "Deluxe capsule house", 5, 150000),
    (19100, 5, "Excel capsule house", 6, 1000000),
)
POOL = range(18800, 19200)  # deploy's rooms
_GAME_ZONE = 0  # the game's own rooms (the Void, the storage room, the auction's): their records keep their objects
_SINK = obj_vnum(18803)  # deploy's Large Steel Sink
_WARPING_SHIP = 18400  # the one ship with an Instant Travel Warp Accelerator (systems/vehicles.py, before Vehicles)
_COMPASS = (
    Direction.NORTH,
    Direction.EAST,
    Direction.SOUTH,
    Direction.WEST,
    Direction.UP,
    Direction.DOWN,
    Direction.NORTHWEST,
    Direction.NORTHEAST,
    Direction.SOUTHEAST,
    Direction.SOUTHWEST,
)


@dataclass(slots=True)
class PropertyReport:
    structure_prototypes: int = 0
    vehicle_prototypes: int = 0
    structures: int = 0
    vehicles: int = 0
    specials: int = 0
    tiles: int = 0
    objects: int = 0
    owned: int = 0
    authorized: int = 0  # players authorized, counted once for each one they may use
    exits_out: int = 0  # exits from a tile to a room (as the rooms had them)
    left_out: list[str] = field(default_factory=list[str])


@dataclass(slots=True)
class RoomSet:
    """Rooms that become one Grid."""

    rooms: dict[Coordinates, room_vnum]
    destination: Coordinates = field(default_factory=Coordinates)
    dropped: set[tuple[room_vnum, Direction]] = field(default_factory=lambda: set())  # ways out, now its hatch

    @property
    def where(self) -> dict[room_vnum, Coordinates]:
        return {n: at for at, n in self.rooms.items()}


# ---- placing rooms ----


def placed(g: GameWorld, start: room_vnum, members: set[room_vnum]) -> dict[Coordinates, room_vnum]:
    """The rooms at the coordinates their compass exits give, start at 0:0:0; one that can't be placed so (reached
    only another way, or its place taken) starts again beyond the others."""
    at: dict[room_vnum, Coordinates] = {}
    taken: dict[Coordinates, room_vnum] = {}

    def spread(first: room_vnum, c: Coordinates) -> None:
        at[first], taken[c] = c, first
        queue = [first]
        while queue:
            n = queue.pop(0)
            room = g.room(n)
            assert room is not None
            for way in _COMPASS:
                e = room.exits.get(way)
                to = e.to_room.vnum if e is not None else None
                step = at[n].step(way)
                if to is None or to not in members or to in at or step is None or step in taken:
                    continue
                at[to], taken[step] = step, to
                queue.append(to)

    spread(start, Coordinates())
    for n in sorted(members, key=lambda r: r.value):
        if n not in at:
            spread(n, Coordinates(max(c.x for c in taken) + 2, 0, 0))
    return {c: n for n, c in sorted(at.items(), key=lambda item: item[0].value)}


def _joined(g: GameWorld, start: room_vnum, belongs: set[room_vnum] | None = None) -> set[room_vnum]:
    """The rooms joined to start by their exits: those of its zone that are houses or ships (or, given, those)."""
    first = g.room(start)
    assert first is not None
    zone = first.zone
    found, todo = {start}, [start]
    while todo:
        room = g.room(todo.pop())
        assert room is not None
        for e in room.exits.values():
            n = e.to_room.vnum
            there = g.room(n) if n is not None else None
            if n is None or there is None or n in found:
                continue
            if belongs is not None:
                if n not in belongs:
                    continue
            elif there.zone is not zone or not there.room_flags & (RoomFlag.HOUSE | RoomFlag.SHIP) or n.value in POOL:
                continue
            found.add(n)
            todo.append(n)
    return found


# ---- layouts ----


def _flags(room: Room) -> RoomFlag:
    # (HCRSH set in play, when its objects change; a Structure keeps what lies on its tiles itself, not as Save Rooms)
    return room.room_flags & ~(RoomFlag.HOUSE_CRASH | RoomFlag.SAVE)


def _self(g: GameWorld, kind: GridKind, at: Coordinates) -> Location:
    return Location(g, None, GridRef(kind, None), at)


def _layout(g: GameWorld, kind: GridKind, s: RoomSet) -> Prototype:
    """The rooms' Layout: a Shape for each room with its look, an override with its extra descriptions and whichever
    of its exits the tiles don't work out."""
    p = Prototype(g, kind=kind, destination=s.destination)
    rooms = {at: nn_room(g, n) for at, n in s.rooms.items()}
    first = rooms[s.destination]
    p.tile_name, p.description, p.sector, p.flags = "", "", first.sector_type, _flags(first)
    p.shapes = [
        Shape(
            ShapeKind.BOX,
            centre=at,
            sector=room.sector_type,
            name=room.name,
            description=room.description,
            flags=_flags(room),
            gravity=room.gravity or None,
        )
        for at, room in rooms.items()
    ]
    where = s.where
    for at, room in rooms.items():
        o = TileOverride()
        if room.ex_description:
            o.extra_descriptions = [dataclasses.replace(x) for x in room.ex_description]
        ways = _expected_ways(room, at, where, s.dropped)
        for way in Direction:
            worked_out = p.way(at, way)
            if way not in ways:
                if worked_out is not None:
                    o.exits[way] = None  # blocked
            else:
                want = ways[way]
                if isinstance(want, room_vnum) and where.get(want) == worked_out:
                    continue  # (the tile next door, as worked out)
                e = room.exits[way]
                to = e.to_room.vnum
                there = _self(g, kind, where[to]) if to is not None and to in where else e.to_room
                o.exits[way] = dataclasses.replace(e, to_room=there)
        if o.exits or o.extra_descriptions:
            p.overrides[at] = o
    return p


def nn_room(g: GameWorld, n: room_vnum) -> Room:
    room = g.room(n)
    if room is None:
        raise ConvertFailed(f"there is no room {n.value}")
    return room


def _expected_ways(
    room: Room, at: Coordinates, where: dict[room_vnum, Coordinates], dropped: set[tuple[room_vnum, Direction]]
) -> dict[Direction, object]:
    """The room's exits as its tile should have them: the room next door (its number), or the exit (its fields)."""
    out: dict[Direction, object] = {}
    for way, e in room.exits.items():
        if (room.number, way) in dropped:
            continue
        to = e.to_room.vnum
        if to is not None and to in where and where[to] == at.step(way) and plain_exit(e):
            out[way] = to
        else:
            out[way] = exit_fields(e)
    return out


def _check(layout: Prototype, g: GameWorld, s: RoomSet) -> list[str]:
    """Where a tile isn't as its room is."""
    wrong: list[str] = []
    where = s.where
    for at, n in s.rooms.items():
        room = nn_room(g, n)
        look = layout.look(at)
        if look is None:
            wrong.append(f"room {n.value} has no tile")
            continue
        want = (room.sector_type, room.name, room.description, _flags(room), room.gravity or 0)
        if (look.sector, look.name, look.description, look.flags, look.gravity or 0) != want:
            wrong.append(f"room {n.value}'s tile looks different")
        extras = [(x.keyword, x.description) for x in look.extra_descriptions]
        if extras != [(x.keyword, x.description) for x in room.ex_description]:
            wrong.append(f"room {n.value}'s tile's extra descriptions differ")
        got: dict[Direction, object] = {}
        for way, out in layout.ways(at).items():
            if isinstance(out, Coordinates):
                got[way] = s.rooms.get(out)
            elif out.to_room.grid is not None and out.to_room.grid.number is None and out.to_room.at in s.rooms:
                got[way] = exit_fields(dataclasses.replace(out, to_room=g.at(s.rooms[out.to_room.at])))
            else:
                got[way] = exit_fields(out)
        if got != _expected_ways(room, at, where, s.dropped):
            wrong.append(f"room {n.value}'s tile's exits differ")
    return wrong


def _comparable(p: Prototype) -> dict[str, object]:
    """What makes two layouts the same (not what it's called, nor its fuel, nor its resets)."""
    kept = ("description", "tile_name", "sector", "flags", "destination", "shapes", "overrides", "controls")
    out = {k: v for k, v in world_json.prototype_document(p).model_dump().items() if k in kept}
    # (nor what its resets put in one as it's made: one made from rooms has what lay in them)
    overrides = [
        {k: v for k, v in o.items() if k != "resets"} for o in cast("list[dict[str, object]]", out["overrides"])
    ]
    out["overrides"] = [o for o in overrides if any(v not in (None, {}) for k, v in o.items() if k != "at")]
    return out


# ---- what it is called ----


def _plain(text: str) -> str:
    return re.sub(r"@.", "", text).strip()


def _unnumbered(text: str) -> str:
    """Without its number: "Saiyan Pod ( o) No. 1" is the model's."""
    return re.sub(r"\s*(?:@.)*No\.\s*(?:@.)*\d+", "", text)


def _sentence(text: str) -> str:
    """As an object's long description is shown: with a full stop."""
    text = text.rstrip()
    return text if not text or _plain(text)[-1:] in ".!?" else text + "."


def _named_as(p: Prototype, obj: ObjectTemplate | None, name: str) -> None:
    p.name = _plain(name)
    if obj is None:
        p.keywords = " ".join(w for w in re.split(r"[^a-z0-9]+", p.name.lower()) if w)
        p.short_description = p.name
        p.long_description = f"{p.name} stands here."
        return
    p.keywords = " ".join(w for w in obj.name.split() if not w.isdecimal())
    p.short_description = _unnumbered(obj.short_description)
    p.long_description = _sentence(_unnumbered(obj.description))
    p.outside_description = obj.ex_description[0].description if obj.ex_description else ""


# ---- the conversion ----


@dataclass(slots=True)
class Made:
    """One to be made: its rooms, and what it takes from them."""

    kind: GridKind
    model: str
    rooms: RoomSet
    stood: Location = NOWHERE
    hatch: Hatch = Hatch.CLOSED
    records: list[House] = field(default_factory=lambda: [])
    key: int | None = None
    controls: Object | None = None
    hatch_object: Object | None = None
    first: ObjectTemplate | None = None  # the model's first ship's object (prototype)
    ship: ObjectTemplate | None = None  # the ship's own object (or its prototype, if it isn't put back)


def _hatch_of(obj: Object) -> Hatch:
    flags = obj.container_flags()
    return (
        Hatch.LOCKED if ContainerFlag.LOCKED in flags else Hatch.CLOSED if ContainerFlag.CLOSED in flags else Hatch.OPEN
    )


def boot_with_houses(g: GameWorld) -> list[House]:
    """The world, the players and the house records (the old etc/hcontrol), and what their rooms keep, as the house
    system loaded them (a record whose owner or room is gone, or whose room has one already, passed over)."""
    g.config_info.CONFFILE = CONFIG_FILE
    load_config(g)
    boot_world(g)
    load_index(g)
    load_structures(g, GridKind.STRUCTURE)
    load_structures(g, GridKind.VEHICLE)
    kept: list[House] = []
    for h in read_house_records(g).houses:
        if g.player_name(h.owner) is None or g.room(h.vnum) is None or any(k.vnum == h.vnum for k in kept):
            continue
        kept.append(h)
        load_saved_room(g, h.vnum)
    return kept


def _in_zone(g: GameWorld, n: room_vnum, zone: int) -> bool:
    """Whether room n is there and its number is in zone's (not its zone: the import moves rooms on another planet)."""
    held = g.zone_holding(n) if g.room(n) is not None else None
    return held is not None and held.number.value == zone


def ships_in_play(g: GameWorld, records: dict[room_vnum, House]) -> list[Made]:
    """Each ship in play: put back where it stands by its hatch, lying in a house room."""
    made: list[Made] = []
    models: dict[str, ObjectTemplate] = {}
    for proto in sorted(
        (p for p in g.object_prototypes.all() if p.type_flag is ItemType.VEHICLE and p.item_number is not None),
        key=lambda p: p.item_number.value if p.item_number is not None else 0,
    ):
        models.setdefault(_plain(_unnumbered(proto.short_description)), proto)  # (each model's first)
    seen: set[int] = set()
    hatches = sorted(
        (o for n in records for o in g.at(n.value).contents if o.type_flag is ItemType.HATCH),
        key=lambda o: o.value[VAL_HATCH_DEST],
    )
    for hatch in hatches:
        proto = g.obj_proto(obj_vnum(hatch.value[VAL_HATCH_DEST])) if hatch.value[VAL_HATCH_DEST] > 0 else None
        if proto is None or proto.type_flag is not ItemType.VEHICLE or hatch.value[VAL_HATCH_DEST] in seen:
            continue  # (a capsule house's door, say)
        seen.add(hatch.value[VAL_HATCH_DEST])
        ship = g.vehicle(
            obj_vnum(hatch.value[VAL_HATCH_DEST])
        )  # (put back where it stands, if its hatch's number is a ship's)
        inside = room_vnum((ship or proto).value[VAL_VEHICLE_ROOM])
        if g.room(inside) is None or inside.value in POOL:
            continue
        members = _joined(g, inside)
        s = RoomSet(placed(g, inside, members))
        controls = next(
            (
                o
                for n in s.rooms.values()
                for o in g.at(n.value).contents
                if o.type_flag is ItemType.CONTROL and o.value[VAL_HATCH_DEST] == hatch.value[VAL_HATCH_DEST]
            ),
            None,
        )
        model = _plain(_unnumbered(proto.short_description))
        made.append(
            Made(
                GridKind.VEHICLE,
                model,
                s,
                stood=ship.location if ship is not None else g.at(hatch.value[VAL_HATCH_OUTSIDE]),
                hatch=_hatch_of(hatch),
                records=[records[n] for n in s.rooms.values() if n in records],
                key=(ship or proto).value[VAL_VEHICLE_KEY] or None,
                controls=controls,
                hatch_object=hatch,
                first=models.get(model),
                ship=ship or proto,
            )
        )
    return made


def _houses(g: GameWorld, records: dict[room_vnum, House], taken: set[room_vnum]) -> list[Made]:
    """Each other house: the rooms of its records joined by their exits, entered where one leads out."""
    made: list[Made] = []
    left = sorted((n for n in records if n not in taken), key=lambda n: n.value)
    done: set[room_vnum] = set()
    for n in left:
        if n in done:
            continue
        members = _joined(g, n, set(left))
        done |= members
        outs = [
            (m, way, e)
            for m in sorted(members, key=lambda r: r.value)
            for way, e in nn_room(g, m).exits.items()
            if e.to_room.exists() and e.to_room.grid is None and e.to_room.vnum not in members
        ]
        entrance, stood, hatch, dropped = n, NOWHERE, Hatch.CLOSED, set[tuple[room_vnum, Direction]]()
        if outs:
            entrance, way, e = outs[0]
            stood, dropped = e.to_room, {(entrance, way)}
            if ExitFlag.ISDOOR not in e.exit_info:  # (a door is closed, or locked, by its zone's resets, not saved)
                hatch = Hatch.OPEN
        s = RoomSet(placed(g, entrance, members), dropped=dropped)
        name = nn_room(g, min(members, key=lambda r: r.value)).name.split(" - ")[0]
        made.append(
            Made(GridKind.STRUCTURE, _plain(name), s, stood=stood, hatch=hatch, records=[records[m] for m in members])
        )
    return made


def key_holders(g: GameWorld, keys: set[int]) -> dict[int, set[int]]:
    """By key, the players holding one in their rent file."""
    out: dict[int, set[int]] = {k: set() for k in keys}
    for p in g.player_table:
        kept = g.world_store.get("rents", p.name.lower()) if p.name else None
        if kept is None:
            continue
        text = kept_json.rent_text(cast("kept_json.RentDocument", kept))
        held = {int(v) for v in re.findall(r"^#(\d+)\s*$", text, re.M)}
        for k in held & keys:
            out[k].add(p.id)
    return out


def _signature(g: GameWorld, ids: Iterable[int] | IdList) -> list[object]:
    """Objects, each with what it holds, as compared."""
    objects = g.objects_in(ids) if isinstance(ids, IdList) else (o for i in ids if (o := g.objects.find(i)) is not None)
    return sorted(
        (
            (
                o.item_number.value if o.item_number else -1,
                o.short_description,
                repr(o.value),
                _signature(g, o.contains),
            )
            for o in objects
        ),
        key=repr,
    )


def model_prototype(g: GameWorld, m: Made, report: PropertyReport) -> Prototype:
    """The model's prototype, from its first ship's rooms (or this one's, if that has none)."""
    shelf = g.prototypes(m.kind)
    s = m.rooms
    if m.first is not None and g.room(room_vnum(m.first.value[VAL_VEHICLE_ROOM])) is not None:
        start = room_vnum(m.first.value[VAL_VEHICLE_ROOM])
        s = RoomSet(placed(g, start, _joined(g, start)))
    p = _layout(g, m.kind, s)
    p.number = shelf.next
    _named_as(p, m.first, m.model)
    if m.controls is not None:
        at = controls_at(g, m)
        if at is not None and p.has_tile(at):  # (the first ship's rooms laid out as this one's)
            p.controls = at
        proto = g.obj_proto(m.controls.item_number) if m.controls.item_number is not None else None
        p.fuel = max(m.controls.value[VAL_CONTROL_FUEL], proto.value[VAL_CONTROL_FUEL] if proto is not None else 0)
        p.speed = m.controls.value[VAL_CONTROL_ENGINE] if 0 <= m.controls.value[VAL_CONTROL_ENGINE] <= 5 else 0
    if m.kind is GridKind.VEHICLE and m.first is not None and m.first.item_number is not None:
        p.warps = m.first.item_number == obj_vnum(_WARPING_SHIP)  # (as the game told its ships apart)
    _write_prototype(g, p, s, report)
    return p


def _write_prototype(g: GameWorld, p: Prototype, s: RoomSet, report: PropertyReport) -> None:
    text = world_json.prototype_dumps(p)
    again = world_json.prototype_loads(game_world_create(), p.kind, f"{prototype_folder(p.kind)}{p.number}.json", text)
    again.world = g
    if wrong := _check(again, g, s):
        raise ConvertFailed(f"{p.key}: {len(wrong)} tiles didn't come back as their rooms are: {'; '.join(wrong[:5])}")
    shelf = g.prototypes(p.kind)
    shelf[p.number] = p
    shelf.next = p.number + 1
    if not save_prototype(g, p):
        raise ConvertFailed(f"{prototype_folder(p.kind)}{p.number}.json can't be written")
    if p.kind is GridKind.VEHICLE:
        report.vehicle_prototypes += 1
    else:
        report.structure_prototypes += 1


def old_owners(g: GameWorld, m: Made, holders: dict[int, set[int]]) -> tuple[int | None, set[int]]:
    """Who owns one and who may use it, as this test copy has it: the owner of its records, if they're owned, and as
    authorized, its records' guests and whoever holds its key."""
    owners = [h.owner for h in m.records if h.mode is not HouseMode.UNOWNED and g.player_name(h.owner) is not None]
    authorized = {i for h in m.records for i in h.guests if g.player_name(i) is not None}
    if m.key is not None:
        authorized |= holders.get(m.key, set())
    return (owners[0] if owners else None), authorized


def make_from_rooms(
    g: GameWorld,
    m: Made,
    prototype: Prototype,
    owners: tuple[int | None, set[int]],
    report: PropertyReport,
    *,
    left_out: frozenset[obj_vnum] = frozenset(),
) -> Structure:
    """The Structure or Vehicle, written and read back, its tiles and objects checked: owners, its owner and those
    authorized; what lies in its rooms on its tiles, but its controls, its hatch and the objects left_out."""
    shelf = g.instances(m.kind)
    s = Structure(g, kind=m.kind, number=shelf.next, prototype=prototype.number)
    own = _layout(g, m.kind, m.rooms)
    own.controls = controls_at(g, m)
    _named_as(own, m.first, m.model)
    own.fuel, own.speed, own.number = prototype.fuel, prototype.speed, prototype.number
    own.warps = prototype.warps
    if _comparable(own) != _comparable(prototype):
        s.special = own
        report.specials += 1
    s.owner, s.authorized = owners[0], set(owners[1])
    if s.owner is not None:
        s.authorized.discard(s.owner)
    if m.controls is not None:
        s.fuel, s.burned = max(m.controls.value[VAL_CONTROL_FUEL], 0), max(m.controls.value[VAL_CONTROL_FUEL_TICKS], 0)
    if m.ship is not None:  # (its number, or the name its player gave it)
        long = _sentence(m.ship.description)
        s.own_keywords = m.ship.name if m.ship.name != prototype.keywords else None
        s.own_short = m.ship.short_description if m.ship.short_description != prototype.short_description else None
        s.own_long = long if long != prototype.long_description else None
    s.stood, s.old_rooms = m.stood, dict(m.rooms.rooms)
    s.hatch = m.hatch
    shelf[s.number] = s
    shelf.next = s.number + 1
    skipped = {o.id for o in (m.controls, m.hatch_object) if o is not None}
    wanted: dict[Coordinates, list[object]] = {}
    for at, n in m.rooms.rooms.items():
        moving = [
            o
            for o in g.at(n.value).contents
            if o.id not in skipped and o.type_flag is not ItemType.VEHICLE and o.item_number not in left_out
        ]
        wanted[at] = _signature(g, [o.id for o in moving])
        tile = s.tile(at)
        assert tile is not None
        for o in moving:
            o.leave()
            o.put_at(tile.location)
            report.objects += 1
    path = f"{instance_folder(m.kind)}{s.number}.json"
    text = structure_json.structure_dumps(s)
    for tile in list(s.tiles.values()):  # (read back from what was written, in its place)
        for o in list(g.objects_in(tile.contents)):
            o.extract()
    del shelf[s.number]
    again = structure_json.structure_loads(g, m.kind, path, text)
    wrong = [f"{at}: its objects differ" for at in wanted if _signature(g, nn_tile(again, at).contents) != wanted[at]]
    wrong += _check(nn_layout(again), g, m.rooms)
    if wrong:
        raise ConvertFailed(
            f"{again.label}: {len(wrong)} tiles didn't come back as their rooms are: {'; '.join(wrong[:5])}"
        )
    again.contents_changed = False
    if not save_structure(g, again):
        raise ConvertFailed(f"{path} can't be written")
    if m.kind is GridKind.VEHICLE:
        report.vehicles += 1
    else:
        report.structures += 1
    report.tiles += len(m.rooms.rooms)
    report.owned += again.owner is not None
    report.authorized += len(again.authorized)
    report.exits_out += sum(
        1
        for o in nn_layout(again).overrides.values()
        for e in o.exits.values()
        if e is not None and e.to_room.grid is None
    )
    return again


def controls_at(g: GameWorld, m: Made) -> Coordinates | None:
    """The tile its controls lie on."""
    if m.controls is None:
        return None
    return next((at for at, n in m.rooms.rooms.items() if m.controls in g.at(n.value).contents), None)


def nn_tile(s: Structure, at: Coordinates) -> Tile:
    tile = s.tile(at)
    assert tile is not None
    return tile


def nn_layout(s: Structure) -> Prototype:
    layout = s.layout
    assert layout is not None
    return layout


def _furnished(g: GameWorld, p: Prototype, at: Coordinates | None) -> None:
    """A capsule house's sink, as deploy put one in each new house's second room: a reset on its tile, run as one is
    made (any number of them)."""
    if at is None or g.obj_proto(_SINK) is None:
        return
    p.overrides.setdefault(at, TileOverride()).resets.append(LoadObject(_SINK, limit=MAX_DUPLICATES))


def _left_out(g: GameWorld, records: dict[room_vnum, House], made: list[Made]) -> Iterator[str]:
    converted = {n for m in made for n in m.rooms.rooms.values()}
    game = [n for n in records if _in_zone(g, n, _GAME_ZONE)]
    if game:
        yield f"{_count(len(game), 'house record')} in zone {_GAME_ZONE}, the game's own rooms"
    pool = [n for n in records if n.value in POOL]
    pool_objects = sum(len(list(g.at(n.value).contents)) for n in pool)
    doors = 0
    for first, size, *_ in CAPSULES:
        for raw in range(first, first + 99, size):
            kept = None if raw in {n.value for n in pool} else g.world_store.get("saved_rooms", raw)
            if kept is not None:
                text = kept_json.kept_text(cast("kept_json.SavedRoomDocument", kept))
                doors += bool(re.search(r"^#18801\s*$", text, re.M))
    yield (
        f"the capsule houses: none is deployed in play; {_count(len(pool), 'record')} in their rooms, with "
        f"{_count(pool_objects, 'object')}, and {_count(doors, 'house file')} with a door the game doesn't load"
    )
    ships = [n for n in records if n not in converted and n not in pool and not _in_zone(g, n, _GAME_ZONE)]
    ships = [n for n in ships if RoomFlag.SHIP in nn_room(g, n).room_flags]
    if ships:
        yield f"{_count(len(ships), 'ship room')} with a record and no ship in play"
    rooms = [nn_room(g, n) for n in sorted(converted, key=lambda r: r.value)]
    if reset := [r for r in rooms if r.resets]:
        count = sum(1 for r in reset for _ in each_reset(r.resets))
        yield f"{_count(count, 'reset')} in {_count(len(reset), 'room')}, as a tile can't have them yet"
    if triggered := [r for r in rooms if r.proto_script]:
        yield f"triggers in {_count(len(triggered), 'room')}, as a tile can't have them yet"


def capsule_prototypes(g: GameWorld, report: PropertyReport) -> dict[int, Prototype]:
    """A prototype for each kind of capsule house (CAPSULES), of its first house's rooms, by that room's number."""
    made: dict[int, Prototype] = {}
    for first, size, name, capsule, price in CAPSULES:
        if g.room(room_vnum(first)) is None:
            continue
        s = RoomSet(
            placed(g, room_vnum(first), {room_vnum(n) for n in range(first, first + size) if g.room(room_vnum(n))})
        )
        p = _layout(g, GridKind.STRUCTURE, s)
        p.number = g.structure_prototypes.next
        house = g.obj_proto(obj_vnum(18802 if first == 18800 else first + 1))
        _named_as(p, house, name)
        p.name = name
        p.capsule, p.price = obj_vnum(capsule), price  # (deploy makes one from its capsule, pack sells it)
        _furnished(g, p, s.where.get(room_vnum(first + 1)))
        _write_prototype(g, p, s, report)
        made[first] = p
    return made


PLAYERS_NOT_IMPORTED = (
    "the database has no players: with the game shut down, run python -m dbat.import_state on the data folder "
    '(README.md, "Converting the world")'
)


def _count(n: int, what: str) -> str:
    return f"{n} {what}{'s' if n != 1 else ''}"


def _convert(report: PropertyReport) -> None:
    """In the data folder."""
    g = game_world_create()
    if not os.path.isfile(DATABASE_FILE):
        raise ConvertFailed(NOT_IMPORTED)
    engine = open_database(DATABASE_FILE)
    try:
        g.world_store = SqlWorld(engine)
        _convert_in(g, report)
    finally:
        engine.dispose()


def _convert_in(g: GameWorld, report: PropertyReport) -> None:
    if not g.world_store.all("player_index"):
        raise ConvertFailed(PLAYERS_NOT_IMPORTED)  # (whose the houses and pods are)
    kept = boot_with_houses(g)
    if any(s.old_rooms for kind in GridKind if kind is not GridKind.AREA for s in g.instances(kind).values()):
        raise ConvertFailed(
            "some were made from rooms already: to make them again, delete them and the prototypes they were made "
            "from in the admin panel"
        )
    records = {h.vnum: h for h in kept if isinstance(h.vnum, room_vnum)}
    candidates = {n: h for n, h in records.items() if not _in_zone(g, n, _GAME_ZONE) and n.value not in POOL}
    ships = ships_in_play(g, records)
    taken = {n for m in ships for n in m.rooms.rooms.values()}
    houses = _houses(g, {n: h for n, h in candidates.items() if RoomFlag.SHIP not in nn_room(g, n).room_flags}, taken)
    made = ships + houses
    capsule_prototypes(g, report)
    holders = key_holders(g, {m.key for m in made if m.key is not None})
    prototypes: dict[tuple[GridKind, str], Prototype] = {}
    for m in made:
        prototype = prototypes.get((m.kind, m.model))
        if prototype is None:
            prototype = prototypes[(m.kind, m.model)] = model_prototype(g, m, report)
        make_from_rooms(g, m, prototype, old_owners(g, m, holders), report)
    report.left_out = list(_left_out(g, records, made))


def convert_property(data_dir: Path) -> PropertyReport:
    """ConvertFailed if they couldn't be made, with nothing more written."""
    report = PropertyReport()
    with contextlib.chdir(data_dir):
        before = set_logfile(io.StringIO())
        try:
            _convert(report)
        except (LoadError, DatabaseError) as e:
            raise ConvertFailed(str(e)) from e
        finally:
            set_logfile(before)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.convert_property", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    args = parser.parse_args(argv)
    try:
        r = convert_property(args.data_dir)
    except ConvertFailed as e:
        print(f"Nothing more was made: {e}.", file=sys.stderr)
        return 1
    made = _count(r.structure_prototypes, "structure prototype"), _count(r.vehicle_prototypes, "vehicle prototype")
    print(f"Made {made[0]} and {made[1]},")
    made = _count(r.vehicles, "Vehicle"), _count(r.structures, "Structure")
    print(f"{made[0]} and {made[1]} ({r.specials} with a layout of their own):")
    print(
        f"{_count(r.tiles, 'tile')}, every one as its room is, with {_count(r.objects, 'object')}, each as in its room;"
    )
    print(
        f"{r.owned} owned, {_count(r.authorized, 'player')} authorized in all; {_count(r.exits_out, 'exit')} to rooms."
    )
    for what in r.left_out:
        print(f"Left out: {what}.")
    print(
        "They stand nowhere, and the rooms are as they were: the game still uses them. Staff can visit one: goto #S1."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
