"""Copying and building on the fly, as libs/dbat/src/olc/oasis_copy.cpp: so far buildwalk(), which moving reaches."""

from __future__ import annotations

from dbat.consts import ADMLVL_IMMORT, pref_flag
from dbat.entities.character_utils import char_get_admlevel, char_is_npc, char_prf_flagged
from dbat.structs import GameWorld, char_data

__all__ = ["buildwalk"]


def buildwalk(g: GameWorld, ch: char_data, dir_: int) -> bool:
    """A new room made that way, for an immortal walking with buildwalk on; whether one was."""
    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.buildwalk) and char_get_admlevel(ch) >= ADMLVL_IMMORT:
        raise NotImplementedError("building a room by walking (buildwalk(), redit): with OLC")
    return False
