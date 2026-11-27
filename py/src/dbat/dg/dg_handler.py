"""Scripts' bookkeeping, as libs/dbat/src/dg/dg_handler.cpp: so far what loading uses."""

from __future__ import annotations

from dbat.structs import char_data, obj_data, room_data, script_data

__all__ = ["copy_proto_script", "dg_ensure_script"]


def dg_ensure_script(slot: script_data | None) -> script_data:
    """The script in slot, made if there isn't one (the C++ takes the slot's address; here, assign what this gives
    back: room.script = dg_ensure_script(room.script))."""
    return slot if slot is not None else script_data()


def copy_proto_script(source: char_data | obj_data | room_data, dest: char_data | obj_data | room_data) -> None:
    """source and dest are of the same kind: dest gets a copy of source's proto_script."""
    dest.proto_script = list(source.proto_script)
