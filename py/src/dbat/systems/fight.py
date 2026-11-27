"""Fighting, as libs/dbat/src/systems/fight.cpp: so far update_pos() and stop_fighting(), which the script commands
need. The rest is P5."""

from __future__ import annotations

from dbat.consts import POS_DEAD, POS_INCAP, POS_MORTALLYW, POS_SITTING, POS_STANDING, POS_STUNNED, aff_flag
from dbat.entities.accessors import char_get_fighting
from dbat.entities.character_utils import char_aff_flagged, getCurPL
from dbat.structs import GameWorld, char_data

__all__ = ["stop_fighting", "update_pos"]


def update_pos(g: GameWorld, victim: char_data) -> None:
    """victim's position as their PL has it: standing, stunned, incapacitated, mortally wounded or dead."""
    if char_aff_flagged(victim, aff_flag.knocked):
        return
    if getCurPL(g, victim) > 0 and victim.position > POS_STUNNED:
        return
    if victim.position == POS_SITTING and char_get_fighting(g, victim) is not None:
        return
    if getCurPL(g, victim) > 0:
        victim.position = POS_STANDING
    elif getCurPL(g, victim) <= -11:
        victim.position = POS_DEAD
    elif getCurPL(g, victim) <= -6:
        victim.position = POS_MORTALLYW
    elif getCurPL(g, victim) <= -3:
        victim.position = POS_INCAP
    else:
        victim.position = POS_STUNNED


def stop_fighting(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.character_utils import char_aff_set, char_is_npc

    if char_is_npc(ch):
        ch.combo = -1
        ch.combhits = 0
    g.combat_list.remove(ch.id, ch)
    ch.fighting_uid = 0
    if char_aff_flagged(ch, aff_flag.position):
        char_aff_set(ch, aff_flag.position, False)
    update_pos(g, ch)
