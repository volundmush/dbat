"""The zone files, world/zones/<number>.json: a zone, its rooms, and what each reset puts back in them. Every .json file
there is a zone, so there is no index (but index.mini lists the few a mini-mud loads).

The models below are the files' format. A field at its default isn't written; one the models don't know, or of the wrong
type, stops the load with where it is. Flags, directions, sectors, skills and places to wear things go by their names in
the code, in lowercase, and line ends are "\\n" (the game's own are "\\r\\n").

Importing this loads pydantic (a tenth of a second)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic_core import from_json

from dbat.consts import Direction, ExitFlag, RoomFlag, Sector, WearSlot, ZoneFlag
from dbat.entities import Room, Zone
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
from dbat.flags import GameFlag
from dbat.game_enum import GameEnum
from dbat.legacy.load_rules import extra_description_ends_a_line, gravity_by_flags, gravity_by_vnum
from dbat.load_error import LoadError
from dbat.skills import Skill
from dbat.structs import ExtraDescription, GameWorld
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum, vnum, zone_vnum

__all__ = ["ZoneFile", "dumps", "loads"]


# ---- the format --------------------------------------------------------------------------------------------------


class _Model(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid", strict=True)


class MobFile(_Model):
    do: Literal["load_mob"]
    mob: int
    limit: int = 1
    room_limit: int = 0
    miss: int = 0
    then: list[ResetFile] = []


class ObjectFile(_Model):
    do: Literal["load_object"]
    obj: int
    limit: int = 1
    room_limit: int = 0
    miss: int = 0
    then: list[ResetFile] = []


class GiveFile(_Model):
    do: Literal["give"]
    obj: int
    limit: int = 1
    miss: int = 0
    then: list[ResetFile] = []


class WearFile(_Model):
    do: Literal["wear"]
    obj: int
    slot: str
    limit: int = 1
    miss: int = 0
    then: list[ResetFile] = []


class PutFile(_Model):
    do: Literal["put"]
    obj: int
    limit: int = 1
    miss: int = 0
    then: list[ResetFile] = []


class RemoveFile(_Model):
    do: Literal["remove_object"]
    obj: int


class DoorFile(_Model):
    do: Literal["door"]
    way: str
    state: Literal["open", "closed", "locked"]


class TriggerFile(_Model):
    do: Literal["trigger"]
    trigger: int


class VariableFile(_Model):
    do: Literal["variable"]
    name: str
    value: str
    context: int = 0


type ResetFile = Annotated[
    MobFile | ObjectFile | GiveFile | WearFile | PutFile | RemoveFile | DoorFile | TriggerFile | VariableFile,
    Field(discriminator="do"),
]


class ExitFile(_Model):
    to: int | None = None  # the room; none: it leads nowhere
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
    fail_room: int | None = 0
    total_fail_room: int | None = 0


class ExtraFile(_Model):
    keyword: str
    description: str


class RoomFile(_Model):
    number: int
    name: str
    description: str
    sector: str
    flags: list[str] = []
    exits: dict[str, ExitFile] = {}
    extra_descriptions: list[ExtraFile] = []
    triggers: list[int] = []
    resets: list[ResetFile] = []


class ZoneFile(_Model):
    format: Literal[1]
    number: int
    name: str
    builders: str
    lowest: int  # its mobs, objects, shops, guilds and triggers have the numbers from here
    highest: int  # to here
    lifespan: int  # in minutes
    reset_mode: int  # 0 never, 1 while it has no players, 2 always
    flags: list[str] = []
    min_level: int = 0
    max_level: int = 0
    rooms: list[RoomFile] = []


# ---- reading -----------------------------------------------------------------------------------------------------


class _BadName(ValueError):
    """A name the game doesn't know."""


def _member[E: GameEnum](family: type[E], name: str, what: str) -> E:
    member = family.__members__.get(name.upper())
    if member is None or name != name.lower():
        raise _BadName(f"there is no {what} {name!r}")
    return member


def _flags[F: GameFlag](family: type[F], names: Iterable[str], what: str) -> F:
    out = family(0)
    for name in names:
        flag = family.__members__.get(name.upper())
        if flag is None or name != name.lower():
            raise _BadName(f"there is no {what} {name!r}")
        out |= flag
    return out


def _vnum[V: vnum](family: type[V], n: int | None) -> V | None:
    return None if n is None else family(n)


def _text(text: str) -> str:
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
            slot = _member(WearSlot, f.slot, "place to wear things called")
            return WearObject(obj_vnum(f.obj), slot, f.limit, f.miss, _resets(f.then))
        case PutFile():
            return PutObject(obj_vnum(f.obj), f.limit, f.miss, _resets(f.then))
        case RemoveFile():
            return RemoveObject(obj_vnum(f.obj))
        case DoorFile():
            return SetDoor(_member(Direction, f.way, "direction"), DoorState[f.state.upper()])
        case TriggerFile():
            return AttachTrigger(trig_vnum(f.trigger))
        case VariableFile():
            return SetVariable(f.name, f.value, f.context)


def _resets(files: list[ResetFile]) -> list[Reset]:
    return [_reset(f) for f in files]


def _exit(g: GameWorld, f: ExitFile) -> Exit:
    door = ExitFlag(0)
    if f.door:
        door = ExitFlag.ISDOOR
        if f.pickproof:
            door |= ExitFlag.PICKPROOF
        if f.secret:
            door |= ExitFlag.SECRET
    return Exit(
        general_description=_text(f.description),
        keyword=f.keyword,
        exit_info=door,
        key=_vnum(obj_vnum, f.key),
        to_room=g.at(_vnum(room_vnum, f.to)),
        dclock=f.lock_dc,
        dchide=f.hide_dc,
        dcskill=None if f.skill is None else _member(Skill, f.skill, "skill"),
        dcmove=f.move_dc,
        failsavetype=f.save_type,
        dcfailsave=f.save_dc,
        failroom=g.at(_vnum(room_vnum, f.fail_room)),
        totalfailroom=g.at(_vnum(room_vnum, f.total_fail_room)),
    )


def _read_room(g: GameWorld, zone: Zone, f: RoomFile) -> None:
    vnum = room_vnum(f.number)
    other = g.room(vnum)
    if other is not None:
        where = "twice" if other.zone is zone else f"in zone {other.zone.number if other.zone else '?'} too"
        raise _BadName(f"it is {where}")
    room = g.rooms.emplace(vnum)
    room.number = vnum
    room.name = f.name
    room.description = _text(f.description)
    room.sector_type = _member(Sector, f.sector, "sector")
    room.room_flags = _flags(RoomFlag, f.flags, "room flag")
    room.exits = {_member(Direction, way, "direction"): _exit(g, e) for way, e in f.exits.items()}
    room.timed = -1
    gravity_by_flags(room)
    gravity_by_vnum(room, vnum)
    for x in f.extra_descriptions:
        extra = ExtraDescription(x.keyword, _text(x.description))
        extra_description_ends_a_line(extra)
        room.ex_description.append(extra)
    room.resets = _resets(f.resets)
    room.move_to_zone(zone)
    for n in f.triggers:
        trigger = g.trigger_prototypes.find(trig_vnum(n))
        if trigger is None:
            room.log_missing_prototype_trigger(trig_vnum(n))
            continue
        room.proto_script.append(trig_vnum(n))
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


def loads(g: GameWorld, path: str, text: str) -> Zone:
    """A zone file's zone, put into g.zones, and its rooms, into g.rooms; LoadError if it can't be read."""
    try:
        f = ZoneFile.model_validate_json(text)
    except ValidationError as e:
        raise LoadError(path, 0, _problem(text, e)) from None
    number = zone_vnum(f.number)
    if g.zone(number) is not None:
        raise LoadError(path, 0, f"zone #{number} is defined twice")
    if f.lowest > f.highest:
        raise LoadError(path, 0, f"its lowest number ({f.lowest}) is above its highest ({f.highest})")
    zone = g.zones.emplace(number)
    zone.number = number
    zone.name, zone.builders = f.name, f.builders
    zone.bot, zone.top = f.lowest, f.highest
    zone.lifespan, zone.reset_mode = f.lifespan, f.reset_mode
    zone.min_level, zone.max_level = f.min_level, f.max_level
    try:
        zone.zone_flags = _flags(ZoneFlag, f.flags, "zone flag")
    except _BadName as e:
        raise LoadError(path, 0, str(e)) from None
    for room in f.rooms:
        try:
            _read_room(g, zone, room)
        except _BadName as e:
            raise LoadError(path, 0, f"room #{room.number}: {e}") from None
    return zone


# ---- writing -----------------------------------------------------------------------------------------------------


def _name(member: GameEnum) -> str:
    return member.name.lower()


def _flag_names(flags: GameFlag) -> list[str]:
    """In the order of their bits."""
    return [m.name.lower() for m in flags if m.name is not None]


def _number(v: vnum | None) -> int | None:
    return None if v is None else v.value


def _plain(text: str) -> str:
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
            return WearFile(do="wear", obj=r.obj.value, slot=_name(r.slot), limit=r.limit, miss=r.miss,
                            then=_reset_files(r.then))  # fmt: skip
        case PutObject():
            return PutFile(do="put", obj=r.obj.value, limit=r.limit, miss=r.miss, then=_reset_files(r.then))
        case RemoveObject():
            return RemoveFile(do="remove_object", obj=r.obj.value)
        case SetDoor():
            state: Literal["open", "closed", "locked"] = (
                "open" if r.state is DoorState.OPEN else "closed" if r.state is DoorState.CLOSED else "locked"
            )
            return DoorFile(do="door", way=_name(r.way), state=state)
        case AttachTrigger():
            return TriggerFile(do="trigger", trigger=r.trigger.value)
        case SetVariable():
            return VariableFile(do="variable", name=_plain(r.name), value=_plain(r.value), context=r.context)


def _reset_files(resets: list[Reset]) -> list[ResetFile]:
    return [_reset_file(r) for r in resets]


def _exit_file(e: Exit) -> ExitFile:
    door = ExitFlag.ISDOOR in e.exit_info  # (whether it's closed or locked is a reset's)
    return ExitFile(
        to=_number(e.to_room.vnum),
        description=_plain(e.general_description),
        keyword=_plain(e.keyword),
        door=door,
        pickproof=door and ExitFlag.PICKPROOF in e.exit_info,
        secret=door and ExitFlag.SECRET in e.exit_info,
        key=_number(e.key),
        lock_dc=e.dclock,
        hide_dc=e.dchide,
        skill=None if e.dcskill is None else _name(e.dcskill),
        move_dc=e.dcmove,
        save_type=e.failsavetype,
        save_dc=e.dcfailsave,
        fail_room=_number(e.failroom.vnum),
        total_fail_room=_number(e.totalfailroom.vnum),
    )


def _room_file(room: Room) -> RoomFile:
    exits = ((way, room.exit(way)) for way in Direction)
    return RoomFile(
        number=room.number.value,
        name=_plain(room.name),
        description=_plain(room.description),
        sector=_name(room.sector_type),
        flags=_flag_names(room.room_flags),
        exits={_name(way): _exit_file(e) for way, e in exits if e is not None},
        extra_descriptions=[
            ExtraFile(keyword=_plain(x.keyword), description=_plain(x.description)) for x in room.ex_description
        ],
        triggers=[t.value for t in room.proto_script],
        resets=_reset_files(room.resets),
    )


def dumps(zone: Zone) -> str:
    """The zone's file: its settings, and its rooms in number order."""
    f = ZoneFile(
        format=1,
        number=zone.number.value,
        name=_plain(zone.name),
        builders=_plain(zone.builders),
        lowest=zone.bot,
        highest=zone.top,
        lifespan=zone.lifespan,
        reset_mode=zone.reset_mode,
        flags=_flag_names(zone.zone_flags),
        min_level=zone.min_level,
        max_level=zone.max_level,
        rooms=[_room_file(room) for room in zone.rooms()],
    )
    return f.model_dump_json(indent=2, exclude_defaults=True) + "\n"
