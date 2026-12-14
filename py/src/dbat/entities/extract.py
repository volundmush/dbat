"""Taking things out of the game, as libs/dbat/src/entities/extract.cpp: objects, and characters as far as a mob
just loaded needs. The relations a character can have in play (followers, grapples, drags, carrying, fights, a
player's descriptor) raise until the systems that make them are ported (P5, P6)."""

from __future__ import annotations

from dbat.consts import MobFlag, PlayerFlag
from dbat.dg.scripts import free_extracted
from dbat.entities.flags import has_flag, set_flag
from dbat.structs import GameWorld
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum

__all__ = ["finish_extractions"]


def free_extracted_objects(g: GameWorld, vnum: obj_vnum | None) -> None:
    """Releases the objects extracted (of vnum, or all of them)."""
    now = [o for o in g.extracted_objects if o is not None and (vnum is None or o.item_number == vnum)]
    g.extracted_objects = [
        o for o in g.extracted_objects if o is not None and not (vnum is None or o.item_number == vnum)
    ]
    for obj in now:
        obj.free()


def finish_extractions(g: GameWorld) -> None:
    free_extracted(g)
    _finish_character_extractions(g)
    free_extracted_objects(g, None)


def _finish_character_extractions(g: GameWorld) -> None:
    if g.extractions_pending < 0:
        mud_log(f"SYSERR: Negative ({g.extractions_pending}) extractions pending.")

    for _, vict in list(g.characters.visit()):
        if not g.extractions_pending:
            break
        if has_flag(vict, MobFlag.NOTDEADYET):
            set_flag(vict, MobFlag.NOTDEADYET, False)
        elif has_flag(vict, PlayerFlag.NOTDEADYET):
            set_flag(vict, PlayerFlag.NOTDEADYET, False)
        else:
            continue
        g.combat_ledgers.pop(vict.id, None)
        vict.unlink_from_affect_list()
        vict.extract_final()  # which frees it, unregistering it
        g.extractions_pending -= 1

    if g.extractions_pending > 0:
        mud_log(f"SYSERR: Couldn't find {g.extractions_pending} extractions as counted.")
    g.extractions_pending = 0
