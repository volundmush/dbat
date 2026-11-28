"""Fighting, as libs/dbat/src/systems/fight.cpp: so far update_pos() and stop_fighting(), which the script commands
need. The rest is P5."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import (
    NUM_OF_DIRS,
    POS_DEAD,
    POS_INCAP,
    POS_MORTALLYW,
    POS_SITTING,
    POS_STANDING,
    POS_STUNNED,
    aff_flag,
)
from dbat.entities.accessors import char_get_fighting, char_get_master
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_can_go,
    char_is_andsix,
    char_is_bardock,
    char_is_dabura,
    char_is_frieza,
    char_is_jinto,
    char_is_kabito,
    char_is_krane,
    char_is_kurzak,
    char_is_nail,
    char_is_piccolo,
    char_is_roshi,
    char_is_tapion,
    char_is_tsuna,
    getCurPL,
    incCurLFPercent,
    send_to_char,
)
from dbat.entities.room_utils import room_get_dir_option
from dbat.structs import GameWorld, char_data
from dbat.util.cint import nn

__all__ = [
    "death_cry",
    "group_bonus",
    "stop_fighting",
    "update_pos",
]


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


# The senseis whose group bonus each number is (2 up), as group_bonus() of type 2 tells them
_SENSEI_BONUSES: tuple[Callable[[char_data], bool], ...] = (
    char_is_roshi, char_is_krane, char_is_bardock, char_is_nail, char_is_kabito, char_is_andsix, char_is_tapion,
    char_is_frieza, char_is_tsuna, char_is_piccolo, char_is_kurzak, char_is_jinto, char_is_dabura,
)  # fmt: skip


def _sensei_bonus(ch: char_data) -> int:
    return next((n for n, is_ in enumerate(_SENSEI_BONUSES, 2) if is_(ch)), 0)


def group_bonus(g: GameWorld, ch: char_data, type_: int) -> int:
    """What being in a group gives ch: type 0 or 1, a follower's life force swelling at a comrade's death; type 2, the
    number of the leader's sensei's bonus (1 for none, 0 out of a group)."""
    from dbat.entities.iterate import char_followers

    if not char_aff_flagged(ch, aff_flag.group):
        return 0

    if ch.followers:
        for fol in char_followers(g, ch):
            if not char_aff_flagged(fol, aff_flag.group):
                continue
            if type_ in (0, 1):
                incCurLFPercent(g, fol, 0.25 if type_ == 0 else 0.4, True)
                send_to_char(g, fol, "@CIncensed by the death of your comrade your life force swells!@n")
                return 1
            if type_ == 2:
                bonus = _sensei_bonus(ch)
                if bonus:
                    return bonus
            return 0
        return 0
    master = char_get_master(g, ch)
    if master is not None:
        if not char_aff_flagged(master, aff_flag.group):
            return 0
        if type_ == 0:
            group_bonus(g, master, 0)
        elif type_ == 2:
            bonus = _sensei_bonus(master)
            if bonus:
                return bonus
        return 1
    return 0


def death_cry(g: GameWorld, ch: char_data) -> None:
    """The rooms around ch hear them die."""
    from dbat.net.messages import send_to_room

    for door in range(NUM_OF_DIRS):
        if char_can_go(g, ch, door):
            send_to_room(
                g,
                nn(room_get_dir_option(g, ch.in_room, door)).to_room,
                "Your blood freezes as you hear someone's death cry.\r\n",
            )
