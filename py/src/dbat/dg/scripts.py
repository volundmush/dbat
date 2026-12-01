"""Scripts' bookkeeping, as libs/dbat/src/dg/dg_handler.cpp: so far what loading and extracting use."""

from __future__ import annotations

import os

from dbat.consts import SCRIPT_VARS_FILE
from dbat.db.fileop import player_path
from dbat.dg.scheduler import event_cancel
from dbat.entities import Character, MobTemplate, Object, ObjectTemplate, Room
from dbat.structs import GameWorld, Trigger, script_data
from dbat.util.log import mud_log

__all__ = [
    "copy_proto_script",
    "delete_saved",
    "dg_ensure_script",
    "extract_script",
    "extract_trigger",
    "free_extracted",
]


def dg_ensure_script(slot: script_data | None) -> script_data:
    """The script in slot, made if there isn't one (the C++ takes the slot's address; here, assign what this gives
    back: room.script = dg_ensure_script(room.script))."""
    return slot if slot is not None else script_data()


def copy_proto_script(source: MobTemplate | ObjectTemplate | Room, dest: MobTemplate | ObjectTemplate | Room) -> None:
    """source and dest are of the same kind: dest gets a copy of source's proto_script."""
    dest.proto_script = list(source.proto_script)


def extract_trigger(g: GameWorld, trig: Trigger) -> None:
    """trig taken out of the game: freed now, or, if a script is running (it may be this trigger), once none is."""
    if trig.wait_event is not None:
        event_cancel(g, trig.wait_event)
        trig.wait_event = None
    assert trig.index is not None
    trig.index.number -= 1
    g.triggers.remove(trig.id, trig)
    # A running script may be this trigger, or be about to read it, so it can't go yet.
    if g.script_depth > 0:
        trig.extracted = True
        g.extracted_triggers.append(trig)
        return
    # free_trigger(): its memory, which Python frees itself


def free_extracted(g: GameWorld) -> None:
    """Frees the triggers extract_trigger() left, once no script can be using them."""
    if g.script_depth > 0:
        return
    g.extracted_triggers = []


def extract_script(g: GameWorld, thing: Character | Object | Room) -> None:
    """Removes all triggers from a mob, object or room."""
    sc = thing.script
    if sc is None:
        return
    thing.script = None
    triggers = list(sc.triggers)
    for at, trig in enumerate(triggers):
        trig.removed_next = triggers[at + 1] if at + 1 < len(triggers) else None
    for trig in triggers:
        trig.owner_gone = True
        extract_trigger(g, trig)
    sc.triggers.clear()


def delete_saved(charname: str) -> None:
    """A player's script variables file, removed."""
    path = player_path(SCRIPT_VARS_FILE, charname)
    if path is None:
        return
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        mud_log("SYSERR: deleting variable file {}: {}", path, e.strerror or "")
