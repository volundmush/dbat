"""The named places the import makes (dbat.import_world): each the C++'s code sent someone to by a room's number
(dbat/legacy/named_places.py) that the world's files don't name yet. One they name is left as it is."""

from __future__ import annotations

from typing import cast

lazy from pydantic import BaseModel

from dbat.legacy.named_places import NAMED_PLACES
from dbat.storage.world_store import WorldKind
lazy from dbat.storage.world_json import NamedPlaceFile

__all__ = ["named_places_from_tables"]


def named_places_from_tables(documents: dict[WorldKind, list[BaseModel]]) -> int:
    """The world's documents given each old named place they don't have (in place), in name order; how many."""
    places = cast("list[NamedPlaceFile]", documents.setdefault("named_places", []))
    named = {p.name for p in places}
    made = [NamedPlaceFile(name=name, at=room) for name, room in NAMED_PLACES.items() if name not in named]
    places += made
    places.sort(key=lambda p: p.name)
    return len(made)
