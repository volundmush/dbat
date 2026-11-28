"""What mobs do on their own, as libs/dbat/src/systems/mobact.cpp: so far remember(), which hurting someone needs. The
rest comes with P5h's last part."""

from __future__ import annotations

from dbat.consts import mob_flag, player_flag, pref_flag
from dbat.entities.accessors import char_get_idnum
from dbat.entities.character_utils import char_is_npc, char_mob_flagged, char_plr_flagged, char_prf_flagged
from dbat.structs import GameWorld, char_data

__all__ = ["remember"]


def remember(g: GameWorld, ch: char_data, victim: char_data) -> None:
    """make ch remember victim"""
    if not char_is_npc(ch) or char_is_npc(victim) or char_prf_flagged(g, victim, pref_flag.nohassle):
        return

    present = ch.mob_specials.memory.contains(char_get_idnum(victim))
    if not present and not char_mob_flagged(ch, mob_flag.spar) and not char_plr_flagged(victim, player_flag.spar):
        ch.mob_specials.memory.add(char_get_idnum(victim))
