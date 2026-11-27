"""Objects, as libs/dbat/src/entities/objects.cpp: so far what loading uses."""

from __future__ import annotations

from dbat.consts import SPELLBOOK_SIZE
from dbat.structs import obj_data, obj_spellbook_spell
from dbat.value_semantics import reset

__all__ = ["clear_object", "obj_make_sbinfo"]


def clear_object(obj: obj_data) -> None:
    """obj with each field's initial value, then of no prototype, nowhere and worn nowhere."""
    reset(obj)
    obj.item_number = None
    obj.in_room = None
    obj.worn_on = -1  # worn nowhere


def obj_make_sbinfo(obj: obj_data) -> list[obj_spellbook_spell]:
    """obj's spellbook, made if it has none (object_utils.cpp)."""
    if obj.sbinfo is None:
        obj.sbinfo = [obj_spellbook_spell() for _ in range(SPELLBOOK_SIZE)]
    return obj.sbinfo
