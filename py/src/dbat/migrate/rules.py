"""What the migration's spec (dbat/migrate/spec.py) can say, and how it is applied to the old world's documents, as
dbat.import_world reads them (its planet flags already zones, its landing tables sites, its house records Save Rooms).

A zone is named by its number, or a planet's zone by its key (Planet("earth")): the import makes those, numbered after
the old zones. A room is named by its number, or a run of them by Rooms(first, last), both kept.

The spec is applied in this order: the new zones made, the parents set, the zones' settings set, the rooms moved, the
rooms deleted; the regions, then space, are made Areas last of all, in the new database (dbat/migrate/areas.py,
dbat/migrate/space.py), and the empty zones deleted (dbat/migrate/finish.py). A spec that names
what isn't there, or a zone in itself, is wrong, and nothing is migrated; and so is a world in which something still
names a deleted room (an exit, a zone's orbit, a landing site, a shop, a start room, a script:
dbat/migrate/rewrite.py finds them): each is listed, to be changed in the spec or the world first."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import cast

from pydantic import BaseModel, ValidationError

from dbat.consts import MAP_COLS, MAP_ROWS
from dbat.olc.cedit import CEDIT_OPTIONS, OptionType
from dbat.storage.character_json import PlayerIndexDocument
from dbat.storage.content_json import ShopFile, TriggerPrototypeFile
from dbat.storage.kept_json import SavedRoomDocument
from dbat.storage.world_json import (
    AreaFile,
    ExitFile,
    LandingSiteFile,
    NamedPlaceFile,
    OverrideFile,
    RoomFile,
    StructurePrototypeFile,
    ZoneFile,
    ZoneSettings,
)
from dbat.storage.world_store import WorldKind

__all__ = [
    "Applied",
    "NewZone",
    "PlaceSlot",
    "Planet",
    "RegionArea",
    "Rooms",
    "ScriptLine",
    "Settled",
    "SpaceArea",
    "Spec",
    "apply_spec",
    "place_slots",
    "room_number",
    "settle_state",
    "state_place_slots",
]


@dataclass(frozen=True)
class Planet:
    """A planet's zone, by its key ("earth")."""

    key: str


type ZoneRef = int | Planet


@dataclass(frozen=True)
class Rooms:
    """The rooms numbered first to last, both kept."""

    first: int
    last: int

    def __contains__(self, number: int) -> bool:
        return self.first <= number <= self.last


type RoomRef = int | Rooms


@dataclass(frozen=True)
class NewZone:
    """A zone the old world hadn't: one to hold others, or rooms moved to it. settings: any other of a zone's settings
    (world_json.ZoneSettings), by name."""

    number: int
    name: str
    parent: ZoneRef | None = None
    settings: Mapping[str, object] = field(default_factory=dict[str, object])


@dataclass(frozen=True)
class SpaceArea:
    """Space's rooms, as the old map places them (surface.map), made one Area of zone, its tiles taking their places
    wherever they're named (dbat/migrate/space.py). first: space's first room, which the old test of being in space
    compared with (%actor.room.vnum% >= 20000); size: the map's rows and columns."""

    zone: int
    first: int
    size: tuple[int, int] = (MAP_ROWS + 1, MAP_COLS + 1)


@dataclass(frozen=True)
class RegionArea:
    """A region's rooms made one Area of zone, exactly (dbat.convert_area), its tiles taking their places wherever
    they're named (dbat/migrate/areas.py). start: the room put at `at` (x, y), the rest laid out from it by their
    compass exits; wrap: the Area's, east to west and north to south (0: not that way); to_grid: the exits (room, way)
    that disagree with the layout, fixed to lead next door, as the grid has it."""

    name: str
    rooms: Rooms
    zone: int
    start: int
    at: tuple[int, int]
    wrap: tuple[int, int] = (0, 0)
    to_grid: Sequence[tuple[int, str]] = ()


@dataclass(frozen=True)
class ScriptLine:
    """A trigger's script line (from 1) changed: it must be `was` (its indentation aside), or the spec is out of date
    and the migration stops; it becomes `now`, indented as it was."""

    trigger: int
    line: int
    was: str
    now: str


@dataclass(frozen=True)
class Spec:
    zones: Sequence[NewZone] = ()  # the zones to make
    parents: Mapping[ZoneRef, ZoneRef | None] = field(default_factory=dict[ZoneRef, ZoneRef | None])  # zone: its parent
    settings: Mapping[ZoneRef, Mapping[str, object]] = field(
        default_factory=dict[ZoneRef, Mapping[str, object]]
    )  # zone: its settings to change, by name (world_json.ZoneSettings)
    moved: Mapping[RoomRef, ZoneRef] = field(default_factory=dict[RoomRef, ZoneRef])  # rooms: the zone they go to
    deleted: Sequence[RoomRef] = ()  # the rooms to delete
    scripts: Sequence[ScriptLine] = ()  # triggers' lines to change, before the rooms are made tiles
    areas: Sequence[RegionArea] = ()  # regions made Areas, after the rest (each in its own zone)
    space: SpaceArea | None = None  # space made an Area, after the rest


@dataclass
class Applied:
    """What the spec did, and what was wrong."""

    zones_made: int = 0
    parents_set: int = 0
    settings_set: int = 0
    rooms_moved: int = 0
    rooms_deleted: int = 0
    moved: list[str] = field(default_factory=list[str])  # each room moved, and where to
    scripts: list[str] = field(default_factory=list[str])  # each script line changed
    problems: list[str] = field(default_factory=list[str])  # where the spec is wrong
    deleted: set[int] = field(default_factory=set[int])  # the rooms deleted

    def __bool__(self) -> bool:
        return not self.problems


# ---- the places the world's documents hold ----------------------------------------------------------------------


@dataclass(frozen=True)
class PlaceSlot:
    """Somewhere a document holds a place (a room's number, or a tile as "#A2:59:399:2"): what it is, for a report,
    and how to read and change it."""

    where: str
    get: Callable[[], int | str | None]
    set: Callable[[int | str | None], None]
    room: int | None = None  # the room holding it (an exit's), if a room does


def _attribute(where: str, model: BaseModel, name: str, room: int | None = None) -> PlaceSlot:
    return PlaceSlot(
        where, lambda: cast("int | str | None", getattr(model, name)), lambda v: setattr(model, name, v), room
    )


def _item(where: str, values: list[int | str], i: int) -> PlaceSlot:
    def put(v: int | str | None) -> None:
        assert v is not None
        values[i] = v

    return PlaceSlot(where, lambda: values[i], put)


_EXIT_PLACES = ("to", "fail_room", "total_fail_room")
_ZONE_PLACES = ("orbit", "warp_point", "launch_from")
_CONFIG_ROOMS = tuple(o.key for o in CEDIT_OPTIONS if o.type is OptionType.ROOM)


def _exits(what: str, exits: Mapping[str, ExitFile | None], room: int | None = None) -> Iterator[PlaceSlot]:
    for way, e in exits.items():
        if e is not None:
            for name in _EXIT_PLACES:
                yield _attribute(f"{what}'s exit {way} ({name.replace('_', ' ')})", e, name, room)


def _overrides(what: str, overrides: list[OverrideFile]) -> Iterator[PlaceSlot]:
    for o in overrides:
        yield from _exits(f"{what}, tile {o.at[0]}:{o.at[1]}:{o.at[2]}", o.exits)


def place_slots(documents: dict[WorldKind, list[BaseModel]]) -> Iterator[PlaceSlot]:
    """Every place the world's documents hold: the rooms' exits, the zones' orbits, warp points and launches, the
    Areas' and prototypes' tiles' exits, the landing sites, the named places, the shops' rooms and the start rooms."""
    for zone in cast("list[ZoneFile]", documents.get("zones", [])):
        for name in _ZONE_PLACES:
            yield _attribute(f"zone {zone.number}'s {name.replace('_', ' ')}", zone, name)
        for room in zone.rooms:
            yield from _exits(f"room {room.number}", room.exits, room.number)
    for area in cast("list[AreaFile]", documents.get("areas", [])):
        yield from _overrides(f"Area {area.number}", area.overrides)
    for kind in ("structure_prototypes", "vehicle_prototypes"):
        for proto in cast("list[StructurePrototypeFile]", documents.get(kind, [])):
            yield from _overrides(f"{kind.replace('_', ' ').removesuffix('s')} {proto.number}", proto.overrides)
    for site in cast("list[LandingSiteFile]", documents.get("landing_sites", [])):
        yield _attribute(f"landing site {site.number} ({site.name})", site, "at")
    for named in cast("list[NamedPlaceFile]", documents.get("named_places", [])):
        yield _attribute(f"the named place {named.name}", named, "at")
    for shop in cast("list[ShopFile]", documents.get("shops", [])):
        for i in range(len(shop.rooms)):
            yield _item(f"shop {shop.number}'s rooms", shop.rooms, i)
    for config in documents.get("config", []):
        for key in _CONFIG_ROOMS:
            yield _attribute(f"the configuration's {key}", config, key)


_PLAYER_PLACES = ("load_room", "hometown", "death_room", "buoy_1", "buoy_2", "buoy_3")


def state_place_slots(documents: dict[WorldKind, list[BaseModel]]) -> Iterator[PlaceSlot]:
    """Every place the players' documents hold: where each was, their hometown, where they died, their buoys, and
    the room of the ship they were in (the player index's)."""
    for character in documents.get("characters", []):
        key = cast("str", getattr(character, "key"))  # noqa: B009
        for name in _PLAYER_PLACES:
            yield _attribute(f"player {key}'s {name.replace('_', ' ')}", character, name)
    for index in cast("list[PlayerIndexDocument]", documents.get("player_index", [])):
        for entry in index.players:
            yield _attribute(f"player {entry.name.lower()}'s ship room", entry, "ship_room")


def room_number(v: int | str | None) -> int | None:
    """The room a place names (not a tile, or nothing)."""
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().lstrip("-").isdecimal():
        return int(v)
    return None


@dataclass
class Settled:
    """What became of the state's places."""

    to_start: list[str] = field(default_factory=list[str])  # places in a deleted room, now the mortal start room
    blocked: list[str] = field(default_factory=list[str])  # what is kept in a deleted room


def settle_state(applied: Applied, documents: dict[WorldKind, list[BaseModel]], start: int) -> Settled:
    """The state's documents, after the spec: a player's place in a deleted room becomes start (where mortals start),
    as it is written there; a Save Room's objects in a deleted room would be lost, so they block."""
    settled = Settled()
    if not applied.deleted:
        return settled
    for slot in state_place_slots(documents):
        v = slot.get()
        if room_number(v) in applied.deleted:
            slot.set(start if isinstance(v, int) else str(start))
            settled.to_start.append(f"{slot.where} was room {v}")
    for kept in cast("list[SavedRoomDocument]", documents.get("saved_rooms", [])):
        if kept.room in applied.deleted:
            settled.blocked.append(f"room {kept.room} is deleted, and it keeps objects (a Save Room's)")
    return settled


# ---- applying the spec -----------------------------------------------------------------------------------------


_NOT_SETTINGS = {"format", "number", "rooms"}


def _show(ref: ZoneRef | RoomRef) -> str:
    match ref:
        case Planet(key):
            return f"the planet {key!r}"
        case Rooms(first, last):
            return f"rooms {first} to {last}"
        case int():
            return f"#{ref}"


class _World:
    def __init__(self, documents: dict[WorldKind, list[BaseModel]], applied: Applied) -> None:
        self.zones = cast("list[ZoneFile]", documents.setdefault("zones", []))
        self.applied = applied

    def zone(self, ref: ZoneRef, what: str) -> ZoneFile | None:
        """The zone ref names, or None, with the problem noted."""
        for z in self.zones:
            if (z.planet == ref.key) if isinstance(ref, Planet) else (z.number == ref):
                return z
        self.applied.problems.append(f"{what}: there is no zone {_show(ref)}")
        return None

    def rooms(self, ref: RoomRef, what: str) -> list[tuple[ZoneFile, RoomFile]]:
        """The rooms ref names, with their zones, in number order; none, with the problem noted."""
        found = sorted(
            (
                (z, r)
                for z in self.zones
                for r in z.rooms
                if (r.number in ref if isinstance(ref, Rooms) else r.number == ref)
            ),
            key=lambda zr: zr[1].number,
        )
        if not found:
            self.applied.problems.append(
                f"{what}: there is no room {_show(ref)}"
                if isinstance(ref, int)
                else f"{what}: there are no {_show(ref)}"
            )
        return found

    def settings(self, zone: ZoneFile, settings: Mapping[str, object], what: str) -> bool:
        wrong = sorted(set(settings) - (set(ZoneSettings.model_fields) - _NOT_SETTINGS))
        if wrong:
            self.applied.problems.append(f"{what}: a zone has no setting {', '.join(wrong)}")
            return False
        try:
            changed = ZoneFile.model_validate(zone.model_dump() | dict(settings))
        except ValidationError as e:
            shown = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
            self.applied.problems.append(f"{what}: {shown}")
            return False
        for name in settings:
            setattr(zone, name, getattr(changed, name))
        return True

    def loops(self) -> list[int]:
        """The zones in themselves, through their parents."""
        by_number = {z.number: z for z in self.zones}
        looped: list[int] = []
        for z in self.zones:
            seen: set[int] = set()
            at: ZoneFile | None = z
            while at is not None and at.parent is not None:
                if at.number in seen:
                    looped.append(z.number)
                    break
                seen.add(at.number)
                at = by_number.get(at.parent)
        return looped


def _check_regions(spec: Spec, world: _World, deleted: set[int]) -> None:
    """Each region's zone and rooms there, its start and fixes among them, no room in two regions or deleted."""
    from dbat.consts import Direction

    taken: dict[int, str] = {}
    for region in spec.areas:
        what = f"the region {region.name!r}"
        world.zone(region.zone, what)
        numbers = {r.number for _, r in world.rooms(region.rooms, what)}
        if numbers and region.start not in numbers:
            world.applied.problems.append(f"{what}: its start, room {region.start}, isn't one of its rooms")
        for n, way in region.to_grid:
            if n not in numbers:
                world.applied.problems.append(f"{what}: room {n}, whose exit is fixed, isn't one of its rooms")
            if not any(way.lower() in (d.label, d.abbr) for d in Direction):
                world.applied.problems.append(f"{what}: {way!r} isn't a way")
        for n in sorted(numbers):
            if n in deleted:
                world.applied.problems.append(f"{what}: room {n} is deleted too")
            elif n in taken:
                world.applied.problems.append(f"{what}: room {n} is in {taken[n]} too")
            else:
                taken[n] = what


def _change_scripts(spec: Spec, documents: dict[WorldKind, list[BaseModel]], applied: Applied) -> None:
    """Each ScriptLine's line changed, if it is as the rule says it was."""
    triggers = {t.number: t for t in cast("list[TriggerPrototypeFile]", documents.get("triggers", []))}
    for rule in spec.scripts:
        what = f"trigger {rule.trigger}'s line {rule.line}"
        trigger = triggers.get(rule.trigger)
        if trigger is None:
            applied.problems.append(f"{what}: there is no trigger {rule.trigger}")
            continue
        lines = trigger.script.split("\n")
        if not 1 <= rule.line <= len(lines):
            applied.problems.append(f"{what}: it has {len(lines)} lines")
            continue
        line = lines[rule.line - 1]
        if line.strip() != rule.was.strip():
            applied.problems.append(f"{what} isn't {rule.was.strip()!r} but {line.strip()!r}: the rule is out of date")
            continue
        lines[rule.line - 1] = line[: len(line) - len(line.lstrip())] + rule.now.strip()
        trigger.script = "\n".join(lines)
        applied.scripts.append(f"{what} ({trigger.name}): {rule.now.strip()}")


def apply_spec(spec: Spec, documents: dict[WorldKind, list[BaseModel]]) -> Applied:
    """The world's documents changed in place by spec, as the module says; what it did, and what was wrong."""
    applied = Applied()
    world = _World(documents, applied)
    for new in spec.zones:
        what = f"the new zone #{new.number}"
        if any(z.number == new.number for z in world.zones):
            applied.problems.append(f"{what}: there is a zone #{new.number} already")
            continue
        zone = ZoneFile.model_validate(
            {"format": 1, "number": new.number, "name": new.name, "builders": "", "lifespan": 30, "reset_mode": 0}
        )
        if world.settings(zone, new.settings, what):
            world.zones.append(zone)
            applied.zones_made += 1
            if new.parent is not None and (parent := world.zone(new.parent, what)) is not None:
                zone.parent = parent.number
    for ref, parent_ref in spec.parents.items():
        what = f"the parent of {_show(ref)}"
        zone = world.zone(ref, what)
        parent = world.zone(parent_ref, what) if parent_ref is not None else None
        if zone is not None and (parent is not None or parent_ref is None):
            zone.parent = parent.number if parent is not None else None
            applied.parents_set += 1
    for ref, settings in spec.settings.items():
        what = f"the settings of {_show(ref)}"
        if (zone := world.zone(ref, what)) is not None and world.settings(zone, settings, what):
            applied.settings_set += 1
    applied.problems += [f"zone #{n} is in itself, through its parents" for n in world.loops()]
    if spec.space is not None:
        world.zone(spec.space.zone, "space's Area")
    deleted = {r.number for ref in spec.deleted for _, r in world.rooms(ref, f"deleting {_show(ref)}")}
    applied.deleted = deleted
    _check_regions(spec, world, deleted)
    _change_scripts(spec, documents, applied)
    for ref, to in spec.moved.items():
        what = f"moving {_show(ref)}"
        target = world.zone(to, what)
        for zone, room in world.rooms(ref, what):
            if room.number in deleted:
                applied.problems.append(f"{what}: room {room.number} is deleted too")
            elif target is not None and zone is not target:
                zone.rooms.remove(room)
                target.rooms.append(room)
                applied.rooms_moved += 1
                applied.moved.append(f"room {room.number}, from zone #{zone.number} to #{target.number}")
        if target is not None:
            target.rooms.sort(key=lambda r: r.number)
    for zone in world.zones:
        kept = [r for r in zone.rooms if r.number not in deleted]
        applied.rooms_deleted += len(zone.rooms) - len(kept)
        zone.rooms = kept
    world.zones.sort(key=lambda z: z.number)
    return applied
