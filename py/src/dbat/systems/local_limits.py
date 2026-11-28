"""Limits and gains, as libs/dbat/src/systems/local_limits.cpp: so far set_title() and run_autowiz(), which making a
player uses."""

from __future__ import annotations

from dbat.consts import ADMLVL_IMMORT, player_flag, room_flag
from dbat.entities.accessors import char_get_admlevel
from dbat.entities.character_utils import char_is_npc, char_plr_flagged, send_to_char
from dbat.entities.iterate import each_char, room_people
from dbat.entities.room_utils import room_flagged, room_get_timed, room_set_timed
from dbat.structs import GameWorld, char_data
from dbat.systems.fight import death_cry
from dbat.util.log import log_death_trap
from dbat.util.rng import rand_number

__all__ = [
    "run_autowiz",
    "set_title",
    "timed_dt",
]


def set_title(g: GameWorld, ch: char_data | None, title: str) -> None:
    """quirk: titles are disabled, and setting one only says so."""
    if ch is not None:
        send_to_char(
            g, ch, "Title is disabled for the time being while Iovan works on a brand new and fancier title system.\r\n"
        )


def run_autowiz(g: GameWorld) -> None:
    """Rewrites the wizlist and immlist with the autowiz program, if the config says to."""
    if g.config_info.autowiz.use_autowiz:
        raise NotImplementedError("running autowiz (an outside program) and rebooting the wizlists")


def timed_dt(g: GameWorld, ch: char_data | None) -> None:
    """With no ch, every room's death-trap timer counted down and each player in a timed death trap checked (BY
    -WELCOR); with ch, ch's room's timer started, or its people killed if it has run out."""
    from dbat.entities.extract import extract_char  # extract reaches the limits

    if ch is None:
        for rrnum in g.rooms.vnums():
            room_set_timed(g, rrnum, room_get_timed(g, rrnum) - (room_get_timed(g, rrnum) != -1))
        for vict in each_char(g):
            if char_is_npc(vict) or vict.in_room is None or not room_flagged(g, vict.in_room, room_flag.timed_dt):
                continue
            timed_dt(g, vict)
        return

    if room_get_timed(g, ch.in_room) < 0:
        room_set_timed(g, ch.in_room, rand_number(g, 2, 5))
        return

    if room_get_timed(g, ch.in_room) == 0:
        for vict in room_people(g, ch.in_room):
            if char_is_npc(vict) or char_get_admlevel(vict) >= ADMLVL_IMMORT:
                continue
            if char_plr_flagged(vict, player_flag.notdeadyet):  # the dead already: extract_char() just sets it
                continue
            log_death_trap(g, vict)
            death_cry(g, vict)
            extract_char(g, vict)
