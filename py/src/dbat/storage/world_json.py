"""The zone files, world/zones/<number>.json: a zone, its rooms, and what each reset puts back in them. Every .json file
there is a zone, so there is no index (but index.mini lists the few a mini-mud loads). And the Areas' files,
world/areas/<number>.json (entities/areas.py), with world/areas/index.json holding the next Area's number. And the
prototypes of Structures and Vehicles, world/structure_prototypes/ and world/vehicle_prototypes/
(entities/structures.py), each kept as the Areas are.

The models below are the files' format. A field at its default isn't written; one the models don't know, or of the wrong
type, stops the load with where it is. Flags, directions, sectors, skills and places to wear things go by their names in
the code, in lowercase, and line ends are "\\n" (the game's own are "\\r\\n").

Importing this loads pydantic (a tenth of a second)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated, Any, ClassVar, Literal, cast

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, NonNegativeInt, ValidationError
from pydantic_core import from_json

from dbat.consts import (
    RUNTIME_ROOM_FLAGS,
    AdminLevel,
    Direction,
    ExitFlag,
    LogLevel,
    PlaceSpecial,
    RoomFlag,
    Sector,
    WearSlot,
    ZoneFlag,
)
from dbat.entities import Room, Zone
from dbat.entities.areas import Area, Coordinates, Shape, ShapeKind, TileOverride, is_map_mark
from dbat.entities.landing import LandingSite
from dbat.entities.location import GridKind, Location
from dbat.entities.resets import (
    AttachTrigger,
    DoorState,
    GiveObject,
    LoadMob,
    LoadObject,
    PutObject,
    RemoveObject,
    Reset,
    SetDoor,
    SetVariable,
    WearObject,
)
from dbat.entities.room import Exit
from dbat.entities.structures import Prototype
from dbat.flags import GameFlag
from dbat.game_enum import GameEnum
from dbat.legacy.load_rules import extra_description_ends_a_line, gravity_by_flags, gravity_by_vnum
from dbat.load_error import LoadError
from dbat.skills import Skill
from dbat.structs import ExtraDescription, GameWorld
from dbat.util.log import mudlog
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum, vnum, vnum_range, zone_vnum

__all__ = [
    "AreaFile",
    "BadDocument",
    "ExtraFile",
    "FileModel",
    "LandingSiteFile",
    "NamedPlaceFile",
    "NamedPlacesFile",
    "RoomDocument",
    "StructurePrototypeFile",
    "VehiclePrototypeFile",
    "ZoneFile",
    "ZoneSettings",
    "area_document",
    "area_dumps",
    "area_from_document",
    "area_loads",
    "dumps",
    "file_text",
    "fill_room",
    "fill_zone",
    "flag_names",
    "flags_named",
    "game_text",
    "index_dumps",
    "index_loads",
    "landing_site_document",
    "landing_site_from_file",
    "loads",
    "member_named",
    "name_of",
    "new_room_rules",
    "place_read",
    "place_value",
    "prototype_document",
    "prototype_dumps",
    "prototype_file_model",
    "prototype_from_document",
    "prototype_loads",
    "room_document",
    "zone_document",
]


# ---- the format --------------------------------------------------------------------------------------------------


class FileModel(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid", strict=True)


class MobFile(FileModel):
    do: Literal["load_mob"]
    mob: int
    limit: int = 1
    room_limit: int = 0
    miss: int = 0
    then: list[ResetFile] = []


class ObjectFile(FileModel):
    do: Literal["load_object"]
    obj: int
    limit: int = 1
    room_limit: int = 0
    miss: int = 0
    then: list[ResetFile] = []


class GiveFile(FileModel):
    do: Literal["give"]
    obj: int
    limit: int = 1
    miss: int = 0
    then: list[ResetFile] = []


class WearFile(FileModel):
    do: Literal["wear"]
    obj: int
    slot: str
    limit: int = 1
    miss: int = 0
    then: list[ResetFile] = []


class PutFile(FileModel):
    do: Literal["put"]
    obj: int
    limit: int = 1
    miss: int = 0
    then: list[ResetFile] = []


class RemoveFile(FileModel):
    do: Literal["remove_object"]
    obj: int


class DoorFile(FileModel):
    do: Literal["door"]
    way: str
    state: Literal["open", "closed", "locked"]


class TriggerFile(FileModel):
    do: Literal["trigger"]
    trigger: int


class VariableFile(FileModel):
    do: Literal["variable"]
    name: str
    value: str
    context: int = 0


type ResetFile = Annotated[
    MobFile | ObjectFile | GiveFile | WearFile | PutFile | RemoveFile | DoorFile | TriggerFile | VariableFile,
    Field(discriminator="do"),
]


class ExitFile(FileModel):
    to: int | str | None = None  # the room, or a tile as "#A2:59:399:2"; none: it leads nowhere
    description: str = ""
    keyword: str = ""
    door: bool = False
    pickproof: bool = False  # (these two are only a door's)
    secret: bool = False
    key: int | None = 0  # an object
    lock_dc: int = 0
    hide_dc: int = 0
    skill: str | None = None  # what moving that way takes, and how hard it is
    move_dc: int = 0
    save_type: int = 0  # what a failed move is saved by, how hard that is, and where one who fails goes
    save_dc: int = 0
    fail_room: int | str | None = 0
    total_fail_room: int | str | None = 0


class ExtraFile(FileModel):
    keyword: str
    description: str


class RoomFile(FileModel):
    number: int
    name: str
    description: str
    sector: str
    flags: list[str] = []
    exits: dict[str, ExitFile] = {}
    extra_descriptions: list[ExtraFile] = []
    triggers: list[int] = []
    resets: list[ResetFile] = []


class RoomDocument(RoomFile):
    """A room as the admin panel has it: its file's part, and its zone."""

    zone: int


class ZoneSettings(FileModel):
    """A zone's file without its rooms: the admin panel's document of a zone."""

    format: Literal[1]
    number: int
    name: str
    builders: str
    lowest: int | None = None  # its mobs, objects, shops, guilds and triggers have the numbers from here
    highest: int | None = None  # to here (neither, for a zone of no numbers: one that holds others)
    lifespan: int  # in minutes
    reset_mode: int  # 0 never, 1 while it has no players, 2 always
    flags: list[str] = []
    min_level: int = 0
    max_level: int = 0
    parent: int | None = None  # the zone it is in
    planet: str | None = None  # the planet it is, by key ("earth"): the zones in it are on that planet
    planet_name: str = ""  # the planet's name as players see it
    gravity: int | None = None  # its rooms' gravity where they have none of their own (else its parent's)
    orbit: int | str | None = None  # a planet's sky: launching goes there, its landing sites are landed on from there
    warp_point: int | str | None = None  # a planet's: where shipwarp takes a ship to it
    launch_from: int | str | None = None  # a planet's: the one place flyers may fly off it from, if there is one
    dragon_balls: bool | None = None  # whether the shadow dragons may scatter in it (none: as its parent says)


class ZoneFile(ZoneSettings):
    rooms: list[RoomFile] = []


class LandingSiteFile(FileModel):
    """A landing site (entities/landing.py): its place, and the name it is landed at by, or a ship's pad's code."""

    format: Literal[1]
    number: int
    name: str
    at: int | str  # a room's number, or a tile as "#A2:59:399:2"
    flyers: bool = True
    ships: bool = True
    pad: str | None = None  # a ship's landing pad: landed on by this code, and not listed by name


class NamedPlaceFile(FileModel):
    """A place the game sends someone to by its name (g.named_place()): "shimmer-namek", where shimmer's planet-namek
    leads. Each way there has its own, as they lead to different places on the same planet."""

    name: str
    at: int | str  # a room's number (whether or not there is one yet), or a tile as "#A2:59:399:2", or "#A2"


class NamedPlacesFile(FileModel):
    """world/named_places.json: every named place, by name."""

    format: Literal[1]
    places: list[NamedPlaceFile] = []


def _as_tuple(v: object) -> object:
    """(A list, as JSON's parsed elsewhere gives one: the admin panel's documents.)"""
    if isinstance(v, list):
        return tuple(cast("list[object]", v))
    return v


type Triple = Annotated[tuple[int, int, int], BeforeValidator(_as_tuple)]
# a Layout's wrap: how wide it is east to west and north to south where it wraps; 0, not that way
type Wrap = Annotated[tuple[NonNegativeInt, NonNegativeInt], BeforeValidator(_as_tuple)]


class ShapeFile(FileModel):
    kind: Literal["box", "round"] = "box"
    centre: Triple = (0, 0, 0)
    reach: dict[str, int] = {}  # north, east, south, west, up, down
    priority: int = 0
    sector: str
    name: str = ""
    description: str = ""
    flags: list[str] | None = None
    gravity: int | None = None
    display: str | None = None  # its tiles' mark on a map: one character, with its colour ("@GE")


class OverrideFile(FileModel):
    at: Triple
    sector: str | None = None
    name: str | None = None
    description: str | None = None
    flags: list[str] | None = None
    gravity: int | None = None
    extra_descriptions: list[ExtraFile] | None = None
    exits: dict[str, ExitFile | None] = {}  # null: blocked; to "#A:x:y:z": that tile of the Grid it's in
    # an Area's: what the zone's reset puts back here; a prototype's: what is put here when one is made
    resets: list[ResetFile] = []
    triggers: list[int] = []  # the tile's, as a room's are
    display: str | None = None  # its mark on a map, as a Shape's
    special: str | None = None  # its special procedure ("dump", "auction"), as a room's


class AreaFile(FileModel):
    format: Literal[1]
    number: int
    name: str
    zone: int | None = None
    description: str = ""
    tile_name: str = ""
    sector: str | None = None  # with one, every coordinate is a tile
    flags: list[str] = []
    destination: Triple = (0, 0, 0)
    wrap: Wrap = (0, 0)  # (its tiles from 0:0)
    shapes: list[ShapeFile] = []
    overrides: list[OverrideFile] = []
    old_rooms: dict[str, int] = {}  # "x:y:z": the room the tile was made from


class StructurePrototypeFile(FileModel):
    format: Literal[1]
    number: int
    name: str
    keywords: str = ""
    short_description: str = ""
    long_description: str = ""  # how it's shown where it stands
    outside_description: str = ""  # looked at
    description: str = ""
    tile_name: str = ""
    sector: str | None = None
    flags: list[str] = []
    destination: Triple = (0, 0, 0)  # where it's entered
    wrap: Wrap = (0, 0)  # (its tiles from 0:0)
    shapes: list[ShapeFile] = []
    overrides: list[OverrideFile] = []  # an exit to "#S:x:y:z": that tile of the Structure it's in
    capsule: int | None = None  # the capsule object deploy makes one from
    price: int = 0  # what pack sells one for


class VehiclePrototypeFile(StructurePrototypeFile):
    controls: Triple | None = None  # the tile it's driven from
    fuel: int = 0  # how much it holds
    speed: int = 0  # 1 (slowest) to 5: how long its pilot waits after a move; 0, not at all
    warps: bool = False  # whether it has an Instant Travel Warp Accelerator (shipwarp)


class AreaIndex(FileModel):
    next: int  # the next Area's (or prototype's) number: one is never used again


# ---- reading -----------------------------------------------------------------------------------------------------


class BadDocument(ValueError):
    """What a file or document holds that the game can't have: a name it doesn't know, a room twice..."""


def member_named[E: GameEnum](family: type[E], name: str, what: str) -> E:
    member = family.__members__.get(name.upper())
    if member is None or name != name.lower():
        raise BadDocument(f"there is no {what} {name!r}")
    return member


def flags_named[F: GameFlag](family: type[F], names: Iterable[str], what: str) -> F:
    out = family(0)
    for name in names:
        flag = family.__members__.get(name.upper())
        if flag is None or name != name.lower():
            raise BadDocument(f"there is no {what} {name!r}")
        out |= flag
    return out


def _vnum[V: vnum](family: type[V], n: int | None) -> V | None:
    return None if n is None else family(n)


def game_text(text: str) -> str:
    return text.replace("\n", "\r\n") if "\n" in text else text


def _reset(f: ResetFile) -> Reset:
    match f:
        case MobFile():
            return LoadMob(mob_vnum(f.mob), f.limit, f.room_limit, f.miss, _resets(f.then))
        case ObjectFile():
            return LoadObject(obj_vnum(f.obj), f.limit, f.room_limit, f.miss, _resets(f.then))
        case GiveFile():
            return GiveObject(obj_vnum(f.obj), f.limit, f.miss, _resets(f.then))
        case WearFile():
            slot = member_named(WearSlot, f.slot, "place to wear things called")
            return WearObject(obj_vnum(f.obj), slot, f.limit, f.miss, _resets(f.then))
        case PutFile():
            return PutObject(obj_vnum(f.obj), f.limit, f.miss, _resets(f.then))
        case RemoveFile():
            return RemoveObject(obj_vnum(f.obj))
        case DoorFile():
            return SetDoor(member_named(Direction, f.way, "direction"), DoorState[f.state.upper()])
        case TriggerFile():
            return AttachTrigger(trig_vnum(f.trigger))
        case VariableFile():
            return SetVariable(f.name, f.value, f.context)


def _resets(files: list[ResetFile]) -> list[Reset]:
    return [_reset(f) for f in files]


def _place(g: GameWorld, v: int | str | None, here: GridKind | None = None) -> Location:
    """A place as a file holds it: a room's number, or a tile as "#A2:59:399:2"; none, nowhere. In a prototype of kind
    `here`, also a tile of whichever one the exit is in, "#S:1:0:0"."""
    if not isinstance(v, str):
        return g.at(_vnum(room_vnum, v))
    where = g.place_named(v)
    if where is None or where.grid is None:
        raise BadDocument(f"{v!r} isn't a tile's place (a room is written as its number)")
    if where.grid.number is None and where.grid.kind is not here:
        mine = "" if here is None else f" (in this one, #{here.value}:x:y:z)"
        raise BadDocument(f"{v!r} has no number: only a Grid's exits lead to a tile of the one they're in{mine}")
    return where


def _exit(g: GameWorld, f: ExitFile, here: GridKind | None = None) -> Exit:
    door = ExitFlag(0)
    if f.door:
        door = ExitFlag.ISDOOR
        if f.pickproof:
            door |= ExitFlag.PICKPROOF
        if f.secret:
            door |= ExitFlag.SECRET
    return Exit(
        general_description=game_text(f.description),
        keyword=f.keyword,
        exit_info=door,
        key=_vnum(obj_vnum, f.key),
        to_room=_place(g, f.to, here),
        dclock=f.lock_dc,
        dchide=f.hide_dc,
        dcskill=None if f.skill is None else member_named(Skill, f.skill, "skill"),
        dcmove=f.move_dc,
        failsavetype=f.save_type,
        dcfailsave=f.save_dc,
        failroom=_place(g, f.fail_room, here),
        totalfailroom=_place(g, f.total_fail_room, here),
    )


def fill_room(g: GameWorld, room: Room, f: RoomFile) -> list[trig_vnum]:
    """What the file or document says of the room put into it (whatever else it has is kept), and the triggers it
    names; BadDocument if it can't be. Its zone and triggers are the caller's to give it."""
    room.number = room_vnum(f.number)
    room.name = f.name
    room.description = game_text(f.description)
    room.sector_type = member_named(Sector, f.sector, "sector")
    room.room_flags = _room_flags(f.flags)
    room.exits = {member_named(Direction, way, "direction"): _exit(g, e) for way, e in f.exits.items()}
    room.ex_description = []
    for x in f.extra_descriptions:
        extra = ExtraDescription(x.keyword, game_text(x.description))
        extra_description_ends_a_line(extra)
        room.ex_description.append(extra)
    room.resets = _resets(f.resets)
    return [trig_vnum(n) for n in f.triggers]


def new_room_rules(room: Room) -> None:
    """What a room read from its file has that its file doesn't say (the old load's rules)."""
    room.timed = -1
    gravity_by_flags(room)
    gravity_by_vnum(room, room.number)


def _read_room(g: GameWorld, zone: Zone, f: RoomFile) -> None:
    vnum = room_vnum(f.number)
    other = g.room(vnum)
    if other is not None:
        where = "twice" if other.zone is zone else f"in zone {other.zone.number if other.zone else '?'} too"
        raise BadDocument(f"it is {where}")
    room = g.rooms.emplace(vnum)
    triggers = fill_room(g, room, f)
    new_room_rules(room)
    room.move_to_zone(zone)
    for n in triggers:
        trigger = g.trigger_prototypes.find(n)
        if trigger is None:
            room.log_missing_prototype_trigger(n)
            continue
        room.proto_script.append(n)
        room.take_prototype_trigger(trigger)


def _problem(text: str, error: ValidationError) -> str:
    """The first thing wrong with a file, and where: a room by its number, if it has one."""
    first = error.errors(include_url=False)[0]
    where: list[str] = [str(x) for x in first["loc"]]
    if where[:1] == ["rooms"] and len(where) > 1:
        room: dict[str, Any] = from_json(text)["rooms"][int(where[1])]
        number = str(room["number"]) if "number" in room else "?"
        where[:2] = [f"room #{number}"]
    return f"{', '.join(where)}: {first['msg']}" if where else first["msg"]


def fill_zone(zone: Zone, f: ZoneSettings) -> None:
    """A zone's file's or document's settings put into it; BadDocument if they can't be (nothing is changed then)."""
    flags = flags_named(ZoneFlag, f.flags, "zone flag")
    if (f.lowest is None) != (f.highest is None):
        raise BadDocument("it has a lowest number without a highest, or a highest without a lowest")
    if f.lowest is not None and f.highest is not None and f.lowest > f.highest:
        raise BadDocument(f"its lowest number ({f.lowest}) is above its highest ({f.highest})")
    if f.parent == f.number:
        raise BadDocument("it can't be in itself")
    if f.planet is not None and not f.planet:
        raise BadDocument("a planet needs a key")
    places = tuple(_place(zone.world, v) for v in (f.orbit, f.warp_point, f.launch_from))
    zone.number = zone_vnum(f.number)
    zone.name, zone.builders = f.name, f.builders
    zone.numbers = vnum_range(f.lowest, f.highest) if f.lowest is not None and f.highest is not None else None
    zone.parent = zone_vnum(f.parent) if f.parent is not None else None
    zone.planet, zone.planet_name, zone.gravity = f.planet, f.planet_name, f.gravity
    zone.orbit, zone.warp_point, zone.launch_from = places
    zone.dragon_balls = f.dragon_balls
    zone.lifespan, zone.reset_mode = f.lifespan, f.reset_mode
    zone.min_level, zone.max_level = f.min_level, f.max_level
    zone.zone_flags = flags


def loads(g: GameWorld, path: str, text: str) -> Zone:
    """A zone file's zone, put into g.zones, and its rooms, into g.rooms; LoadError if it can't be read."""
    try:
        f = ZoneFile.model_validate_json(text)
    except ValidationError as e:
        raise LoadError(path, 0, _problem(text, e)) from None
    return zone_from_file(g, path, f)


def zone_from_file(g: GameWorld, path: str, f: ZoneFile) -> Zone:
    """A zone's file's (or the database's) zone, put into g.zones, and its rooms, into g.rooms; LoadError, at path,
    if it can't be."""
    number = zone_vnum(f.number)
    if g.zone(number) is not None:
        raise LoadError(path, 0, f"zone #{number} is defined twice")
    if f.lowest is not None and f.highest is not None and f.lowest > f.highest:
        raise LoadError(path, 0, f"its lowest number ({f.lowest}) is above its highest ({f.highest})")
    zone = g.zones.emplace(number)
    try:
        fill_zone(zone, f)
    except BadDocument as e:
        raise LoadError(path, 0, str(e)) from None
    for room in f.rooms:
        try:
            _read_room(g, zone, room)
        except BadDocument as e:
            raise LoadError(path, 0, f"room #{room.number}: {e}") from None
    return zone


def _at(t: Triple) -> Coordinates:
    return Coordinates(*t)


def _old_at(text: str) -> Coordinates:
    words = text.split(":")
    if len(words) != 3 or not all(w.lstrip("-").isdecimal() for w in words):
        raise BadDocument(f"{text!r} isn't a tile's coordinates (x:y:z)")
    return Coordinates(*map(int, words))


def map_mark(text: str) -> str:
    """A tile's mark on a map, as its file has it; BadDocument if it isn't one character (with its colour)."""
    if not is_map_mark(text):
        raise BadDocument(f"{text!r} isn't a mark on a map: one character, with its colour (@GE)")
    return text


def _shape(f: ShapeFile) -> Shape:
    return Shape(
        kind=ShapeKind(f.kind),
        centre=_at(f.centre),
        reach={member_named(Direction, way, "direction"): n for way, n in f.reach.items()},
        priority=f.priority,
        sector=member_named(Sector, f.sector, "sector"),
        name=f.name,
        description=game_text(f.description),
        flags=None if f.flags is None else _room_flags(f.flags),
        gravity=f.gravity,
        display=None if f.display is None else map_mark(f.display),
    )


def _override(g: GameWorld, f: OverrideFile, here: GridKind | None = None) -> TileOverride:
    extras = None
    if f.extra_descriptions is not None:
        extras = [ExtraDescription(x.keyword, game_text(x.description)) for x in f.extra_descriptions]
    return TileOverride(
        sector=None if f.sector is None else member_named(Sector, f.sector, "sector"),
        name=f.name,
        description=None if f.description is None else game_text(f.description),
        flags=None if f.flags is None else _room_flags(f.flags),
        gravity=f.gravity,
        extra_descriptions=extras,
        exits={
            member_named(Direction, way, "direction"): None if e is None else _exit(g, e, here)
            for way, e in f.exits.items()
        },
        resets=_tile_resets(f.resets),
        triggers=[trig_vnum(n) for n in f.triggers],
        display=None if f.display is None else map_mark(f.display),
        special=None if f.special is None else member_named(PlaceSpecial, f.special, "special procedure"),
    )


def _tile_resets(files: list[ResetFile]) -> list[Reset]:
    """An Area's or a prototype's tile's resets: those of a room."""
    return _resets(files)


def area_loads(g: GameWorld, path: str, text: str) -> Area:
    """An Area's file's Area, put into g.areas; LoadError if it can't be read."""
    try:
        f = AreaFile.model_validate_json(text)
    except ValidationError as e:
        raise LoadError(path, 0, _problem(text, e)) from None
    return area_from_file(g, path, f)


def area_from_file(g: GameWorld, path: str, f: AreaFile) -> Area:
    """An Area's file's (or the database's) Area, put into g.areas; LoadError, at path, if it can't be."""
    if f.number in g.areas:
        raise LoadError(path, 0, f"Area #{f.number} is defined twice")
    try:
        area = area_from_document(g, f)
    except BadDocument as e:
        raise LoadError(path, 0, str(e)) from None
    g.areas[area.number] = area
    return area


def area_from_document(g: GameWorld, f: AreaFile) -> Area:
    """The Area a file or document holds, not yet in the world; BadDocument if it can't be."""
    area = Area(g, number=f.number, zone_number=_vnum(zone_vnum, f.zone))
    _fill_layout(g, area, f, GridKind.AREA)
    area.old_rooms = {_old_at(at): room_vnum(n) for at, n in f.old_rooms.items()}
    return area


def _fill_layout(
    g: GameWorld, layout: Area | Prototype, f: AreaFile | StructurePrototypeFile, here: GridKind | None = None
) -> None:
    """What an Area's or a prototype's file says of its Layout put into it."""
    layout.name = f.name
    layout.description = game_text(f.description)
    layout.tile_name = f.tile_name
    layout.sector = None if f.sector is None else member_named(Sector, f.sector, "sector")
    layout.flags = _room_flags(f.flags)
    layout.wrap = f.wrap
    layout.destination = _within_wrap(layout, _at(f.destination), "its destination")
    layout.shapes = [_shape(s) for s in f.shapes]
    for o in f.overrides:
        at = _within_wrap(layout, _at(o.at), "the tile")
        if at in layout.overrides:
            raise BadDocument(f"the tile at {at} is overridden twice")
        override = layout.overrides[at] = _override(g, o, here)
        what = f"Area #{f.number}" if here in (None, GridKind.AREA) else f"{g.prototypes(here).label} #{f.number}"
        for n in [n for n in override.triggers if g.trigger_prototypes.find(n) is None]:
            override.triggers.remove(n)  # (as a room's is)
            mudlog(
                g,
                LogLevel.BRIEF,
                AdminLevel.BUILDER,
                True,
                f"SYSERR: dg_read_trigger: Trigger vnum #{n} asked for but non-existent! ({what}'s tile {at})",
            )


def _within_wrap(layout: Area | Prototype, at: Coordinates, what: str) -> Coordinates:
    """Coordinates of a Layout that wraps, which has its tiles from 0:0; BadDocument if they lie beyond."""
    if layout.normal(at) != at:
        width, height = layout.wrap
        raise BadDocument(f"{what} at {at} lies beyond where it wraps (its tiles from 0:0, {width} by {height})")
    return at


def prototype_file_model(kind: GridKind) -> type[StructurePrototypeFile]:
    return VehiclePrototypeFile if kind is GridKind.VEHICLE else StructurePrototypeFile


def prototype_from_document(g: GameWorld, kind: GridKind, f: StructurePrototypeFile) -> Prototype:
    """The prototype of that kind a file or document holds, not yet in the world; BadDocument if it can't be."""
    p = Prototype(g, kind=kind, number=f.number)
    _fill_layout(g, p, f, kind)
    p.keywords = f.keywords
    p.short_description = f.short_description
    p.long_description = game_text(f.long_description)
    p.outside_description = game_text(f.outside_description)
    p.capsule = None if f.capsule is None else obj_vnum(f.capsule)
    p.price = f.price
    if isinstance(f, VehiclePrototypeFile):
        p.controls = None if f.controls is None else _within_wrap(p, _at(f.controls), "its controls")
        p.fuel = f.fuel
        p.speed = f.speed
        p.warps = f.warps
    return p


def prototype_loads(g: GameWorld, kind: GridKind, path: str, text: str) -> Prototype:
    """A prototype's file's prototype, put into the world; LoadError if it can't be read."""
    try:
        f = prototype_file_model(kind).model_validate_json(text)
    except ValidationError as e:
        raise LoadError(path, 0, _problem(text, e)) from None
    return prototype_from_file(g, kind, path, f)


def prototype_from_file(g: GameWorld, kind: GridKind, path: str, f: StructurePrototypeFile) -> Prototype:
    """A prototype's file's (or the database's) prototype, put into the world; LoadError, at path, if it can't be."""
    shelf = g.prototypes(kind)
    if f.number in shelf:
        raise LoadError(path, 0, f"{shelf.label} #{f.number} is defined twice")
    try:
        p = prototype_from_document(g, kind, f)
    except BadDocument as e:
        raise LoadError(path, 0, str(e)) from None
    shelf[p.number] = p
    return p


def index_loads(path: str, text: str) -> int:
    """The next Area's number, from the index; LoadError if it can't be read."""
    try:
        return AreaIndex.model_validate_json(text).next
    except ValidationError as e:
        raise LoadError(path, 0, _problem(text, e)) from None


# ---- writing -----------------------------------------------------------------------------------------------------


def name_of(member: GameEnum) -> str:
    return member.name.lower()


def _room_flags(names: Iterable[str]) -> RoomFlag:
    """A room's, Shape's or override's flags, as named; those only the game sets in play dropped (a stale BFS_MARK)."""
    return flags_named(RoomFlag, names, "room flag") & ~RUNTIME_ROOM_FLAGS


def flag_names(flags: GameFlag) -> list[str]:
    """In the order of their bits."""
    return [m.name.lower() for m in flags if m.name is not None]


def _number(v: vnum | None) -> int | None:
    return None if v is None else v.value


def _place_value(where: Location) -> int | str | None:
    """A place as a file holds it (see _place())."""
    return str(where) if where.grid is not None else _number(where.vnum)


def place_value(where: Location) -> int | str | None:
    """A place as the world's files hold it: a room's number (None for nowhere), or a tile as "#A2:59:399:2"."""
    return _place_value(where)


def place_read(g: GameWorld, v: int | str | None) -> Location:
    """A place as the world's files hold it (place_value()); BadDocument if it isn't one."""
    return _place(g, v)


def file_text(text: str) -> str:
    """Text as a file holds it. (A byte that was never text, kept as a lone surrogate, can't be in one.)"""
    if "\r" in text:
        text = text.replace("\r\n", "\n")
    return text if text.isascii() else text.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def _reset_file(r: Reset) -> ResetFile:
    match r:
        case LoadMob():
            return MobFile(do="load_mob", mob=r.mob.value, limit=r.limit, room_limit=r.room_limit, miss=r.miss,
                           then=_reset_files(r.then))  # fmt: skip
        case LoadObject():
            return ObjectFile(do="load_object", obj=r.obj.value, limit=r.limit, room_limit=r.room_limit, miss=r.miss,
                              then=_reset_files(r.then))  # fmt: skip
        case GiveObject():
            return GiveFile(do="give", obj=r.obj.value, limit=r.limit, miss=r.miss, then=_reset_files(r.then))
        case WearObject():
            return WearFile(do="wear", obj=r.obj.value, slot=name_of(r.slot), limit=r.limit, miss=r.miss,
                            then=_reset_files(r.then))  # fmt: skip
        case PutObject():
            return PutFile(do="put", obj=r.obj.value, limit=r.limit, miss=r.miss, then=_reset_files(r.then))
        case RemoveObject():
            return RemoveFile(do="remove_object", obj=r.obj.value)
        case SetDoor():
            state: Literal["open", "closed", "locked"] = (
                "open" if r.state is DoorState.OPEN else "closed" if r.state is DoorState.CLOSED else "locked"
            )
            return DoorFile(do="door", way=name_of(r.way), state=state)
        case AttachTrigger():
            return TriggerFile(do="trigger", trigger=r.trigger.value)
        case SetVariable():
            return VariableFile(do="variable", name=file_text(r.name), value=file_text(r.value), context=r.context)


def _reset_files(resets: list[Reset]) -> list[ResetFile]:
    return [_reset_file(r) for r in resets]


def _exit_file(e: Exit) -> ExitFile:
    door = ExitFlag.ISDOOR in e.exit_info  # (whether it's closed or locked is a reset's)
    return ExitFile(
        to=_place_value(e.to_room),
        description=file_text(e.general_description),
        keyword=file_text(e.keyword),
        door=door,
        pickproof=door and ExitFlag.PICKPROOF in e.exit_info,
        secret=door and ExitFlag.SECRET in e.exit_info,
        key=_number(e.key),
        lock_dc=e.dclock,
        hide_dc=e.dchide,
        skill=None if e.dcskill is None else name_of(e.dcskill),
        move_dc=e.dcmove,
        save_type=e.failsavetype,
        save_dc=e.dcfailsave,
        fail_room=_place_value(e.failroom),
        total_fail_room=_place_value(e.totalfailroom),
    )


def _room_file(room: Room) -> RoomFile:
    exits = ((way, room.exit(way)) for way in Direction)
    return RoomFile(
        number=room.number.value,
        name=file_text(room.name),
        description=file_text(room.description),
        sector=name_of(room.sector_type),
        flags=flag_names(room.room_flags),
        exits={name_of(way): _exit_file(e) for way, e in exits if e is not None},
        extra_descriptions=[
            ExtraFile(keyword=file_text(x.keyword), description=file_text(x.description)) for x in room.ex_description
        ],
        triggers=[t.value for t in room.proto_script],
        resets=_reset_files(room.resets),
    )


def room_document(room: Room) -> RoomDocument:
    """The room as its zone's file has it, with the zone's number."""
    f = _room_file(room)
    return RoomDocument(**dict(f), zone=room.zone.number.value if room.zone is not None else -1)


def zone_document(zone: Zone) -> ZoneSettings:
    """The zone's settings, as its file has them."""
    return ZoneSettings(
        format=1,
        number=zone.number.value,
        name=file_text(zone.name),
        builders=file_text(zone.builders),
        lowest=zone.numbers.bot if zone.numbers is not None else None,
        highest=zone.numbers.top if zone.numbers is not None else None,
        lifespan=zone.lifespan,
        reset_mode=zone.reset_mode,
        flags=flag_names(zone.zone_flags),
        min_level=zone.min_level,
        max_level=zone.max_level,
        parent=zone.parent.value if zone.parent is not None else None,
        planet=zone.planet,
        planet_name=zone.planet_name,
        gravity=zone.gravity,
        orbit=_place_value(zone.orbit),
        warp_point=_place_value(zone.warp_point),
        launch_from=_place_value(zone.launch_from),
        dragon_balls=zone.dragon_balls,
    )


def zone_file(zone: Zone) -> ZoneFile:
    """The zone's file: its settings, and its rooms in number order."""
    return ZoneFile(**dict(zone_document(zone)), rooms=[_room_file(room) for room in zone.rooms()])


def document_text(document: BaseModel) -> str:
    """A document as its file holds it."""
    return document.model_dump_json(indent=2, exclude_defaults=True) + "\n"


def dumps(zone: Zone) -> str:
    return document_text(zone_file(zone))


def _triple(at: Coordinates) -> Triple:
    return (at.x, at.y, at.z)


def _shape_file(s: Shape) -> ShapeFile:
    return ShapeFile(
        kind=s.kind.value,
        centre=_triple(s.centre),
        reach={name_of(way): s.reach[way] for way in Direction if s.reach.get(way)},
        priority=s.priority,
        sector=name_of(s.sector),
        name=file_text(s.name),
        description=file_text(s.description),
        flags=None if s.flags is None else flag_names(s.flags),
        gravity=s.gravity,
        display=s.display,
    )


def _override_file(at: Coordinates, o: TileOverride) -> OverrideFile:
    extras = None
    if o.extra_descriptions is not None:
        extras = [
            ExtraFile(keyword=file_text(x.keyword), description=file_text(x.description)) for x in o.extra_descriptions
        ]
    return OverrideFile(
        at=_triple(at),
        sector=None if o.sector is None else name_of(o.sector),
        name=None if o.name is None else file_text(o.name),
        description=None if o.description is None else file_text(o.description),
        flags=None if o.flags is None else flag_names(o.flags),
        gravity=o.gravity,
        extra_descriptions=extras,
        exits={
            name_of(way): None if (e := o.exits[way]) is None else _exit_file(e) for way in Direction if way in o.exits
        },
        resets=_reset_files(o.resets),
        triggers=[t.value for t in o.triggers],
        display=o.display,
        special=None if o.special is None else name_of(o.special),
    )


def _layout_fields(layout: Area | Prototype) -> dict[str, Any]:
    """An Area's or a prototype's Layout, as its file has it: its overrides in order of their coordinates."""
    return {
        "name": file_text(layout.name),
        "description": file_text(layout.description),
        "tile_name": file_text(layout.tile_name),
        "sector": None if layout.sector is None else name_of(layout.sector),
        "flags": flag_names(layout.flags),
        "destination": _triple(layout.destination),
        "wrap": layout.wrap,
        "shapes": [_shape_file(s) for s in layout.shapes],
        "overrides": [_override_file(at, layout.overrides[at]) for at in sorted(layout.overrides)],
    }


def area_document(area: Area) -> AreaFile:
    """The Area's file."""
    return AreaFile(
        format=1,
        number=area.number,
        zone=_number(area.zone_number),
        old_rooms={str(at): area.old_rooms[at].value for at in sorted(area.old_rooms)},
        **_layout_fields(area),
    )


def area_dumps(area: Area) -> str:
    return document_text(area_document(area))


def prototype_document(p: Prototype) -> StructurePrototypeFile:
    """The prototype's file: a VehiclePrototypeFile for a Vehicle's."""
    fields: dict[str, Any] = {
        "format": 1,
        "number": p.number,
        "keywords": p.keywords,
        "short_description": file_text(p.short_description),
        "long_description": file_text(p.long_description),
        "outside_description": file_text(p.outside_description),
        **_layout_fields(p),
        "capsule": None if p.capsule is None else p.capsule.value,
        "price": p.price,
    }
    if p.kind is GridKind.VEHICLE:
        controls = None if p.controls is None else _triple(p.controls)
        return VehiclePrototypeFile(controls=controls, fuel=p.fuel, speed=p.speed, warps=p.warps, **fields)
    return StructurePrototypeFile(**fields)


def prototype_dumps(p: Prototype) -> str:
    return document_text(prototype_document(p))


def index_dumps(next_number: int) -> str:
    return AreaIndex(next=next_number).model_dump_json(indent=2) + "\n"


# ---- landing sites ----


def landing_site_from_file(g: GameWorld, f: LandingSiteFile) -> LandingSite:
    """The site a document is; BadDocument if it can't be."""
    if not f.name.strip():
        raise BadDocument("a landing site needs a name")
    if f.pad is not None and not f.pad.strip():
        raise BadDocument("a pad's code can't be empty")
    if not (f.flyers or f.ships):
        raise BadDocument("a landing site is for flyers, ships or both")
    at = _place(g, f.at)
    if not at:
        raise BadDocument("a landing site needs a place")
    return LandingSite(f.number, f.name, at, f.flyers, f.ships, f.pad)


def landing_site_document(site: LandingSite) -> LandingSiteFile:
    return LandingSiteFile(
        format=1,
        number=site.number,
        name=file_text(site.name),
        at=cast("int | str", _place_value(site.at)),
        flyers=site.flyers,
        ships=site.ships,
        pad=site.pad,
    )
