"""Changing the world from the admin panel (PYTHON_PORT.md, "Admin mode"): a zone's, room's, Area's or prototype's
document put, made or deleted, and a change undone. Each is run by a pass (net/admin.py asks it), goes through what the
telnet editors use (put_room, delete_room, create_zone, put_area; put_prototype, which has no editor), is saved to its
file at once, and is recorded in the history (storage/history.py).

A change is refused while the thing is open in a telnet editor (as a second editor is), when the document has changed
since it was read (If-Match, the ETag it was read with), for a zone the account may not edit (net/staff.py), and for
what the editors would refuse (net/admin_rules.py). Each is logged to staff, as an editor's save is."""

from __future__ import annotations

import hashlib
from typing import Any, Literal, cast

from pydantic import BaseModel, ValidationError

from dbat.consts import AdminLevel, ConnectionState, LogLevel
from dbat.entities import Room, Zone
from dbat.entities import areas as area_edits
from dbat.entities.areas import Area, refresh_tiles, tile_triggers
from dbat.entities.location import GridKind
from dbat.entities.structures import Prototype, Structure, delete_prototype, put_prototype
from dbat.net import admin_rules, staff
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.olc.areaedit import AreaEditor
from dbat.olc.redit import RoomEditor, redit_save_internally
from dbat.olc.zedit import ZoneEditor
from dbat.storage import history
from dbat.storage.changes import Change
from dbat.storage.history import INSTANCE_KINDS, PROTOTYPE_KINDS, Key, Thing, thing_of
from dbat.storage.structure_json import StructureDocument, fill_structure
from dbat.storage.structures import make_structure, save_structure
from dbat.storage.world import delete_area_file, delete_prototype_file, save_area, save_prototype, save_zone
from dbat.storage.world_json import (
    AreaFile,
    BadDocument,
    RoomDocument,
    StructurePrototypeFile,
    ZoneSettings,
    area_from_document,
    fill_room,
    fill_zone,
    new_room_rules,
    prototype_file_model,
    prototype_from_document,
    zone_document,
)
from dbat.structs import GameWorld
from dbat.systems.maputils import update_space
from dbat.systems.structures import destroy_structure, settle_tiles
from dbat.util.log import mudlog
from dbat.vnum import room_vnum, zone_vnum
lazy from dbat.net import admin_kinds  # (which uses these)

__all__ = [
    "MODELS",
    "create_area",
    "create_instance",
    "create_prototype_document",
    "create_room",
    "create_zone",
    "delete_area",
    "delete_instance",
    "delete_prototype_document",
    "delete_room",
    "etag",
    "must_edit",
    "put_area",
    "put_instance",
    "put_prototype_document",
    "put_room",
    "put_zone",
    "record",
    "unchanged",
    "undo",
]

MODELS: dict[Thing, type[BaseModel]] = {
    "zone": ZoneSettings,
    "room": RoomDocument,
    "area": AreaFile,
    "structure_prototype": prototype_file_model(GridKind.STRUCTURE),
    "vehicle_prototype": prototype_file_model(GridKind.VEHICLE),
    "structure": StructureDocument,
    "vehicle": StructureDocument,
}


def etag(document: BaseModel) -> str:
    """What a document is now, for If-Match: a hash of its JSON."""
    return '"' + hashlib.sha256(document.model_dump_json().encode()).hexdigest()[:32] + '"'


# ---- the checks ----


def _zone_named(g: GameWorld, number: int | None) -> Zone | None:
    return g.zone(zone_vnum(number)) if number is not None and number >= 0 else None


def must_edit(account: Account, zone: Zone | None, number: int | None) -> None:
    """Refused unless the account may edit the zone (one there isn't, or none, only an Admin may)."""
    if zone is not None and staff.may_edit_zone(account, zone):
        return
    if zone is None and staff.level_of(account) >= staff.ANY_ZONE:
        return
    raise Refused("not_allowed", "You may not edit things of no zone." if number is None else
                  f"You may not edit zone {number}.")  # fmt: skip


def editing(g: GameWorld, kind: Thing, number: Key) -> str | None:
    """Who has it open in a telnet editor, if anyone: a room in redit (or its resets in zedit), a zone in zedit, an Area
    in areaedit; a kind of admin_kinds', as it says."""
    if kind in admin_kinds.kinds():
        return admin_kinds.kinds()[kind].editing(g, number)
    if isinstance(number, str):
        return None
    for d in g.each_connection():
        session = d.olc
        match kind:
            case "room":
                found = (isinstance(session, RoomEditor) and d.state == ConnectionState.REDIT
                         and session.vnum == room_vnum(number)) or (
                    isinstance(session, ZoneEditor) and session.room == room_vnum(number))  # fmt: skip
            case "zone":
                found = (
                    isinstance(session, ZoneEditor) and session.zone is not None and session.zone.number.value == number
                )
            case "area":
                found = isinstance(session, AreaEditor) and not session.new and session.area.number == number
            case _:
                found = False  # (no telnet editor has the prototypes, Structures or Vehicles)
        if found and d.character is not None:
            return d.character.name
    return None


def _not_open(g: GameWorld, kind: Thing, number: Key) -> None:
    who = editing(g, kind, number)
    if who is not None:
        raise Refused("being_edited", f"{who} has it open in an editor: try again once they're done.")


def unchanged(g: GameWorld, kind: Thing, number: Key, if_match: str | None) -> None:
    """Refused unless If-Match names the document as it is now ("*": whatever it is)."""
    if if_match is None:
        raise Refused(
            "if_match_needed", "Send the ETag it was read with as If-Match, so as not to undo another's change."
        )
    document = history.document_of(g, kind, number)
    tags = [tag.strip() for tag in if_match.split(",")]
    if document is None or ("*" not in tags and etag(document) not in tags):
        raise Refused("changed", "It has changed since it was read: read it again.")


def record(g: GameWorld, account: Account, kind: Thing, number: Key, before: str | None,
            action: Literal["undo"] | None = None) -> Change | None:  # fmt: skip
    """The change recorded in the history, and logged to staff (as the editors' "OLC: ... edits room 300")."""
    change = history.record(g, account.user, kind, number, before, action)
    if change is not None:
        mudlog(g, LogLevel.COMPLETE, AdminLevel.BUILDER, True,
               f"Admin panel: {account.user} ({change.action}) {kind} {change.key}.")  # fmt: skip
    return change


def _bad(e: BadDocument) -> Refused:
    return Refused("bad_document", str(e)[:1].upper() + str(e)[1:] + ".")


# ---- rooms ----


def _write_room(g: GameWorld, edited: Room, document: RoomDocument, zone: Zone, new: bool) -> Room:
    """The document put into a copy of the room (or a new one), and that into the world as redit puts one; saved."""
    now = history.document_of(g, "room", document.number)
    admin_rules.must_be_better(
        admin_rules.room_problems(g, cast("RoomDocument", now)) if now is not None else set(),
        admin_rules.room_problems(g, document),
    )
    try:
        triggers = fill_room(g, edited, document)
    except BadDocument as e:
        raise _bad(e) from None
    missing = [t.value for t in triggers if g.trigger_prototypes.find(t) is None]
    if missing:
        raise Refused("bad_document", f"There is no trigger {missing[0]}.")
    if new:
        new_room_rules(edited)
    vnum = edited.number
    live = g.room(vnum)
    was_in = live.zone if live is not None else None
    edited.script = None  # (the room's own, which stays with it)
    edited.proto_script = []
    resets = edited.resets
    redit_save_internally(edited, vnum, zone, triggers)
    room = g.room(vnum)
    assert room is not None
    room.resets = resets  # (put_room() leaves them to zedit)
    save_zone(g, zone)
    if was_in is not None and was_in is not zone:
        save_zone(g, was_in)
    update_space(g)
    return room


def _room(g: GameWorld, number: int) -> Room:
    room = g.room(room_vnum(number)) if number >= 0 else None
    if room is None:
        raise Refused("no_such_room", f"There is no room {number}.")
    return room


def _room_zone(g: GameWorld, account: Account, document: RoomDocument) -> Zone:
    zone = _zone_named(g, document.zone)
    if zone is None:
        raise Refused("bad_document", f"There is no zone {document.zone}.")
    must_edit(account, zone, document.zone)
    return zone


def put_room(
    g: GameWorld, account: Account, number: int, document: RoomDocument, if_match: str | None
) -> Change | None:
    room = _room(g, number)
    must_edit(account, room.zone, room.zone.number.value if room.zone else None)
    if document.number != number:
        raise Refused("bad_document", "A room's number can't be changed: make a new one, and delete this.")
    zone = _room_zone(g, account, document)
    _not_open(g, "room", number)
    unchanged(g, "room", number, if_match)
    before = history.snapshot(g, "room", number)
    _write_room(g, room.copy(), document, zone, new=False)
    return record(g, account, "room", number, before)


def _make_room(g: GameWorld, account: Account, document: RoomDocument) -> None:
    if document.number < 0:
        raise Refused("bad_document", "A room's number can't be below 0.")
    if g.room(room_vnum(document.number)) is not None:
        raise Refused("exists", f"There is a room {document.number} already.")
    zone = _room_zone(g, account, document)
    _not_open(g, "room", document.number)
    _write_room(g, Room(g), document, zone, new=True)


def create_room(g: GameWorld, account: Account, document: RoomDocument) -> Change | None:
    _make_room(g, account, document)
    return record(g, account, "room", document.number, None)


def _remove_room(g: GameWorld, account: Account, number: int) -> None:
    room = _room(g, number)
    zone = room.zone
    must_edit(account, zone, zone.number.value if zone else None)
    _not_open(g, "room", number)
    here = g.at(number)
    others = {r.zone for r in g.rooms.all() if r is not room and any(e.to_room == here for e in r.exits.values())}
    if not g.delete_room(room.number):
        raise Refused("cannot_delete", "That room can't be deleted: it is the Void, or where mortals start.")
    for z in {zone, *others}:
        if z is not None:
            save_zone(g, z)
    update_space(g)


def delete_room(g: GameWorld, account: Account, number: int, if_match: str | None) -> Change | None:
    _room(g, number)
    unchanged(g, "room", number, if_match)
    before = history.snapshot(g, "room", number)
    _remove_room(g, account, number)
    return record(g, account, "room", number, before)


# ---- zones ----


def _zone(g: GameWorld, number: int) -> Zone:
    zone = _zone_named(g, number)
    if zone is None:
        raise Refused("no_such_zone", f"There is no zone {number}.")
    return zone


def _write_zone(g: GameWorld, account: Account, number: int, document: ZoneSettings) -> None:
    zone = _zone(g, number)
    must_edit(account, zone, number)
    if document.number != number:
        raise Refused("bad_document", "A zone's number can't be changed.")
    _not_open(g, "zone", number)
    admin_rules.zone_refusal(g, account, document)
    admin_rules.must_be_better(
        admin_rules.zone_problems(g, zone_document(zone)), admin_rules.zone_problems(g, document)
    )
    try:
        fill_zone(zone, document)
    except BadDocument as e:
        raise _bad(e) from None
    save_zone(g, zone)


def put_zone(
    g: GameWorld, account: Account, number: int, document: ZoneSettings, if_match: str | None
) -> Change | None:
    _zone(g, number)
    unchanged(g, "zone", number, if_match)
    before = history.snapshot(g, "zone", number)
    _write_zone(g, account, number, document)
    return record(g, account, "zone", number, before)


def create_zone(g: GameWorld, account: Account, document: ZoneSettings) -> Change | None:
    """A new zone, as "zedit new" makes one (with its first room), with the document's settings. An Implementor's."""
    if staff.level_of(account) < staff.MAKES_ZONES:
        raise Refused("not_allowed", "Only an Implementor may make a zone.")
    if _zone_named(g, document.number) is not None:
        raise Refused("exists", f"There is a zone {document.number} already.")
    admin_rules.must_be_better(set(), admin_rules.zone_problems(g, document))
    try:
        fill_zone(Zone(g), document)  # (only to see that it can be)
    except BadDocument as e:
        raise _bad(e) from None
    if document.lowest is None or document.highest is None:  # a zone of no numbers, and no rooms: one to hold others
        made = g.zones.emplace(zone_vnum(document.number))
        fill_zone(made, document)
        save_zone(g, made)
        return record(g, account, "zone", document.number, None)
    first = room_vnum(document.lowest)
    had_first = g.room(first) is not None
    made = g.create_zone(zone_vnum(document.number), first, room_vnum(document.highest))
    if isinstance(made, str):
        raise Refused("bad_document", made.strip())
    fill_zone(made, document)
    save_zone(g, made)
    if not had_first and g.room(first) is not None:
        record(g, account, "room", first.value, None)
    return record(g, account, "zone", document.number, None)


# ---- Areas ----


def _area(g: GameWorld, number: int) -> Area:
    area = g.areas.get(number)
    if area is None:
        raise Refused("no_such_area", f"There is no Area {number}.")
    return area


def _write_area(g: GameWorld, account: Account, document: AreaFile) -> None:
    """The document put into the world as the Area of its number (made, if there's none), as areaedit puts one, and
    saved."""
    must_edit(account, _zone_named(g, document.zone), document.zone)
    now = history.document_of(g, "area", document.number)
    admin_rules.must_be_better(
        admin_rules.area_problems(g, cast("AreaFile", now)) if now is not None else set(),
        admin_rules.area_problems(g, document),
    )
    try:
        edited = area_from_document(g, document)
    except BadDocument as e:
        raise _bad(e) from None
    live = area_edits.put_area(g, edited)
    save_area(g, live)


def put_area(g: GameWorld, account: Account, number: int, document: AreaFile, if_match: str | None) -> Change | None:
    area = _area(g, number)
    must_edit(account, area.zone, area.zone_number.value if area.zone_number else None)
    if document.number != number:
        raise Refused("bad_document", "An Area's number can't be changed.")
    _not_open(g, "area", number)
    unchanged(g, "area", number, if_match)
    before = history.snapshot(g, "area", number)
    _write_area(g, account, document)
    return record(g, account, "area", number, before)


def create_area(g: GameWorld, account: Account, document: AreaFile) -> tuple[int, Change | None]:
    """A new Area: its number is the next one, whatever the document says."""
    number = g.next_area
    must_edit(account, _zone_named(g, document.zone), document.zone)
    made = document.model_copy(update={"number": number})
    try:
        area_from_document(g, made)  # (before the number is used up)
    except BadDocument as e:
        raise _bad(e) from None
    g.next_area += 1
    _write_area(g, account, made)
    return number, record(g, account, "area", number, None)


def _remove_area(g: GameWorld, account: Account, number: int) -> None:
    area = _area(g, number)
    must_edit(account, area.zone, area.zone_number.value if area.zone_number else None)
    _not_open(g, "area", number)
    changed = area_edits.delete_area(g, number)
    assert changed is not None
    rooms, areas = changed
    delete_area_file(g, number)
    for zone in {room.zone for room in rooms}:
        if zone is not None:
            save_zone(g, zone)
    for other in areas:
        save_area(g, other)


def delete_area(g: GameWorld, account: Account, number: int, if_match: str | None) -> Change | None:
    _area(g, number)
    unchanged(g, "area", number, if_match)
    before = history.snapshot(g, "area", number)
    _remove_area(g, account, number)
    return record(g, account, "area", number, before)


# ---- prototypes ----


def _thing(kind: GridKind) -> Thing:
    return "vehicle_prototype" if kind is GridKind.VEHICLE else "structure_prototype"


def _must_edit_prototypes(account: Account) -> None:
    """Prototypes belong to no zone: only those who may edit every zone may edit them."""
    if staff.level_of(account) < staff.ANY_ZONE:
        level = staff.ANY_ZONE.label
        raise Refused(
            "not_allowed", f"Prototypes belong to no zone: only staff of level {level} or above may edit them."
        )


def _prototype(g: GameWorld, kind: GridKind, number: int) -> Prototype:
    p = g.prototypes(kind).get(number)
    if p is None:
        raise Refused("no_such_prototype", f"There is no {g.prototypes(kind).label} {number}.")
    return p


def _write_prototype(g: GameWorld, kind: GridKind, document: StructurePrototypeFile) -> None:
    """The document put into the world as the prototype of its kind and number (made, if there's none), and saved."""
    now = history.document_of(g, _thing(kind), document.number)
    admin_rules.must_be_better(
        admin_rules.prototype_problems(g, kind, cast("StructurePrototypeFile", now)) if now is not None else set(),
        admin_rules.prototype_problems(g, kind, document),
    )
    try:
        edited = prototype_from_document(g, kind, document)
    except BadDocument as e:
        raise _bad(e) from None
    old = g.prototypes(kind).get(document.number)
    before = tile_triggers(old) if old is not None else {}
    live = put_prototype(g, edited)
    save_prototype(g, live)
    for made in g.instances(kind).values():  # (who stood on a tile it no longer has; tiles whose triggers changed)
        if made.layout is live:
            settle_tiles(g, made)
            refresh_tiles(made, before)


def _as_kind(kind: GridKind, document: StructurePrototypeFile) -> StructurePrototypeFile:
    """Refused if it is the other kind's document (a structure prototype's has no controls or fuel)."""
    if not isinstance(document, prototype_file_model(kind)):
        raise Refused("bad_document", f"That isn't a {'vehicle' if kind is GridKind.VEHICLE else 'structure'} "
                      "prototype's document.")  # fmt: skip
    return document


def put_prototype_document(
    g: GameWorld, account: Account, kind: GridKind, number: int, document: StructurePrototypeFile, if_match: str | None
) -> Change | None:
    _must_edit_prototypes(account)
    _prototype(g, kind, number)
    if document.number != number:
        raise Refused("bad_document", "A prototype's number can't be changed.")
    thing = _thing(kind)
    unchanged(g, thing, number, if_match)
    before = history.snapshot(g, thing, number)
    _write_prototype(g, kind, _as_kind(kind, document))
    return record(g, account, thing, number, before)


def create_prototype_document(
    g: GameWorld, account: Account, kind: GridKind, document: StructurePrototypeFile
) -> tuple[int, Change | None]:
    """A new prototype of the kind: its number is the next one, whatever the document says."""
    _must_edit_prototypes(account)
    shelf = g.prototypes(kind)
    number = shelf.next
    made = _as_kind(kind, document).model_copy(update={"number": number})
    admin_rules.must_be_better(set(), admin_rules.prototype_problems(g, kind, made))
    try:
        prototype_from_document(g, kind, made)  # (before the number is used up)
    except BadDocument as e:
        raise _bad(e) from None
    shelf.next += 1
    _write_prototype(g, kind, made)
    return number, record(g, account, _thing(kind), number, None)


def _remove_prototype(g: GameWorld, account: Account, kind: GridKind, number: int) -> None:
    _must_edit_prototypes(account)
    _prototype(g, kind, number)
    made = sorted(s.number for s in g.instances(kind).values() if s.special is None and s.prototype == number)
    if made:
        which = ", ".join(f"#{kind.value}{n}" for n in made[:5]) + (", ..." if len(made) > 5 else "")
        raise Refused("in_use", f"{len(made)} made from it stand in the world ({which}): it can't be deleted.")
    delete_prototype(g, kind, number)
    delete_prototype_file(g, kind, number)  # (its index keeps the next number, which hasn't changed)


def delete_prototype_document(
    g: GameWorld, account: Account, kind: GridKind, number: int, if_match: str | None
) -> Change | None:
    _prototype(g, kind, number)
    thing = _thing(kind)
    unchanged(g, thing, number, if_match)
    before = history.snapshot(g, thing, number)
    _remove_prototype(g, account, kind, number)
    return record(g, account, thing, number, before)


# ---- Structures and Vehicles ----


def _instance_thing(kind: GridKind) -> Thing:
    return "vehicle" if kind is GridKind.VEHICLE else "structure"


def _instance(g: GameWorld, kind: GridKind, number: int) -> Structure:
    s = g.instances(kind).get(number)
    if s is None:
        raise Refused("no_such_structure", f"There is no {_instance_thing(kind)} {number}.")
    return s


def _write_instance(g: GameWorld, s: Structure, document: StructureDocument) -> None:
    before = tile_triggers(s)
    try:
        fill_structure(g, s, document)
    except BadDocument as e:
        raise _bad(e) from None
    settle_tiles(g, s)
    refresh_tiles(s, before)
    save_structure(g, s)


def put_instance(
    g: GameWorld, account: Account, kind: GridKind, number: int, document: StructureDocument, if_match: str | None
) -> Change | None:
    """A Structure's or Vehicle's owner, those authorized, where it stands, its prototype, hatch and fuel changed."""
    _must_edit_prototypes(account)
    s = _instance(g, kind, number)
    if document.number != number:
        raise Refused("bad_document", "Its number can't be changed.")
    thing = _instance_thing(kind)
    unchanged(g, thing, number, if_match)
    before = history.snapshot(g, thing, number)
    _write_instance(g, s, document)
    return record(g, account, thing, number, before)


def _make_instance(g: GameWorld, kind: GridKind, document: StructureDocument, number: int | None) -> Structure:
    """A new one as the document says (with the next number, or that one, put back by an undo)."""
    probe = Structure(g, kind=kind, number=-1)
    try:
        fill_structure(g, probe, document)  # (to see that it can be, before a number is used up)
    except BadDocument as e:
        raise _bad(e) from None
    made = make_structure(g, kind, document.prototype, probe.standing, number=number)
    if isinstance(made, str):
        raise Refused("exists", made)
    kept = {"number": made.number} | ({} if "fuel" in document.model_fields_set else {"fuel": made.fuel})  # (full)
    _write_instance(g, made, document.model_copy(update=kept))
    return made


def create_instance(
    g: GameWorld, account: Account, kind: GridKind, document: StructureDocument
) -> tuple[int, Change | None]:
    """A new Structure or Vehicle: its number is the next one, whatever the document says."""
    _must_edit_prototypes(account)
    made = _make_instance(g, kind, document, None)
    return made.number, record(g, account, _instance_thing(kind), made.number, None)


def delete_instance(g: GameWorld, account: Account, kind: GridKind, number: int, if_match: str | None) -> Change | None:
    """Destroys one: whoever is inside comes out, and what lies inside goes with it."""
    _must_edit_prototypes(account)
    s = _instance(g, kind, number)
    thing = _instance_thing(kind)
    unchanged(g, thing, number, if_match)
    before = history.snapshot(g, thing, number)
    destroy_structure(g, s)
    return record(g, account, thing, number, before)


# ---- undoing ----


def _same(kind: Thing, a: str | None, b: str | None) -> bool:
    if a is None or b is None:
        return a is b
    model = admin_kinds.kinds()[kind].model if kind in admin_kinds.kinds() else MODELS[kind]
    return model.model_validate_json(a) == model.model_validate_json(b)


def undo(g: GameWorld, account: Account, change_id: int) -> Change | None:
    """What the change did undone, as a change of its own, if the thing is still as it left it: what it made deleted,
    what it deleted made again, what it changed put back. The same rules as any change's apply."""
    change = g.changes.find(change_id)
    if change is None:
        raise Refused("no_such_change", f"There is no change {change_id}.")
    which = thing_of(change)
    if which is None:
        raise Refused("cannot_undo", "An account's level is changed back by setting it again.")
    kind, number = which
    now = history.snapshot(g, kind, number)
    model = admin_kinds.kinds()[kind].model if kind in admin_kinds.kinds() else MODELS[kind]
    try:
        if not _same(kind, now, change.after):
            raise Refused("changed_since", "It has changed since: undo the later changes first.")
        target = None if change.before is None else model.model_validate_json(change.before)
    except ValidationError:
        raise Refused("cannot_undo", "That change was recorded in a form the game no longer reads.") from None
    action: Literal["undo"] = "undo"
    if kind in admin_kinds.kinds():
        admin_kinds.undo_to(g, account, admin_kinds.kinds()[kind], cast("Any", number), target)
        return record(g, account, kind, number, now, action)
    if isinstance(number, str):
        raise Refused("cannot_undo", "That change can't be undone.")
    match kind, target:
        case "zone", None:
            raise Refused("cannot_undo", "Zones aren't deleted.")
        case "zone", ZoneSettings():
            _write_zone(g, account, number, target)
        case "room", None:
            _remove_room(g, account, number)
        case "room", RoomDocument() if now is None:
            _make_room(g, account, target)
        case "room", RoomDocument():
            room = _room(g, number)
            must_edit(account, room.zone, room.zone.number.value if room.zone else None)
            _not_open(g, "room", number)
            _write_room(g, room.copy(), target, _room_zone(g, account, target), new=False)
        case "area", None:
            _remove_area(g, account, number)
        case "area", AreaFile():
            if now is not None:
                area = _area(g, number)
                must_edit(account, area.zone, area.zone_number.value if area.zone_number else None)
            _not_open(g, "area", number)
            _write_area(g, account, target)
        case "structure_prototype" | "vehicle_prototype", None:
            _remove_prototype(g, account, PROTOTYPE_KINDS[kind], number)
        case "structure_prototype" | "vehicle_prototype", StructurePrototypeFile():
            _must_edit_prototypes(account)
            _write_prototype(g, PROTOTYPE_KINDS[kind], target)
        case "structure" | "vehicle", None:
            _must_edit_prototypes(account)
            destroy_structure(g, _instance(g, INSTANCE_KINDS[kind], number))
        case "structure" | "vehicle", StructureDocument() if now is None:  # (made again, empty: what lay in it is gone)
            _must_edit_prototypes(account)
            _make_instance(g, INSTANCE_KINDS[kind], target, number)
        case "structure" | "vehicle", StructureDocument():
            _must_edit_prototypes(account)
            _write_instance(g, _instance(g, INSTANCE_KINDS[kind], number), target)
        case _:
            raise Refused("cannot_undo", "That change can't be undone.")
    return record(g, account, kind, number, now, action)
