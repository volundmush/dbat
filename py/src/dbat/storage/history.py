"""The world's side of the history of changes (storage/changes.py): each zone's, room's and Area's document as JSON, as
the admin panel has it (storage/world_json.py), and a change to one recorded with what it was before and is after.

The admin panel records its changes here, and so do the telnet editors (redit, zedit, areaedit) when they save, so that
the history has both while both exist. Who made one is an account's name."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from dbat.vnum import room_vnum, zone_vnum

if TYPE_CHECKING:
    from pydantic import BaseModel

    from dbat.entities import Character
    from dbat.storage.changes import Action, Change
    from dbat.structs import GameWorld
lazy from dbat.storage import world_json  # lazy: pydantic

__all__ = ["Thing", "document_of", "key_of", "record", "snapshot", "who"]

type Thing = Literal["zone", "room", "area"]


def who(ch: Character) -> str:
    """Whom a change a character makes is recorded as: its account's name, else its own."""
    return ch.desc.account.user if ch.desc is not None and ch.desc.account.user else ch.name


def key_of(kind: Thing, number: int) -> str:
    """How a change names it: "30" (a zone), "#R300", "#A2"."""
    match kind:
        case "room":
            return f"#R{number}"
        case "area":
            return f"#A{number}"
        case "zone":
            return str(number)


def document_of(g: GameWorld, kind: Thing, number: int) -> BaseModel | None:
    """Its document now; None if there's no such thing."""
    match kind:
        case "room":
            room = g.room(room_vnum(number)) if number >= 0 else None
            return None if room is None else world_json.room_document(room)
        case "area":
            area = g.areas.get(number)
            return None if area is None else world_json.area_document(area)
        case "zone":
            zone = g.zone(zone_vnum(number)) if number >= 0 else None
            return None if zone is None else world_json.zone_document(zone)


def snapshot(g: GameWorld, kind: Thing, number: int) -> str | None:
    """Its document now as JSON, as a change keeps it; None if there's no such thing."""
    document = document_of(g, kind, number)
    return None if document is None else document.model_dump_json()


def record(
    g: GameWorld, who: str, kind: Thing, number: int, before: str | None, action: Action | None = None
) -> Change | None:
    """The change to it since its snapshot `before`, recorded as who's: made, changed or deleted, unless another action
    is given (an undo). None if nothing changed, or it couldn't be recorded (logged)."""
    after = snapshot(g, kind, number)
    if before == after:
        return None
    if action is None:
        action = "create" if before is None else "delete" if after is None else "change"
    return g.changes.record(who, g.now(), kind, key_of(kind, number), action, before, after)
