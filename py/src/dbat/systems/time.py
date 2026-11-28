"""The game's clock, as libs/dbat/src/systems/time.cpp: so far what booting and saving use."""

from __future__ import annotations

from dbat.consts import (
    SECS_PER_MUD_DAY,
    SECS_PER_MUD_HOUR,
    SECS_PER_MUD_MONTH,
    SECS_PER_MUD_YEAR,
    SECS_PER_REAL_DAY,
    SECS_PER_REAL_HOUR,
)
from dbat.entities.game_world import game_now
from dbat.structs import GameWorld, time_info_data
from dbat.util.cint import cdiv, cmod

__all__ = [
    "mud_time_passed",
    "mud_time_to_secs",
    "real_time_passed",
]


def mud_time_passed(t2: int, t1: int) -> time_info_data:
    """The game time from t1 to t2: hours, days, months and years. (The C++ returns a static it reuses; this a new
    one, which the caller copies in as the C++'s does.)"""
    secs = t2 - t1
    now = time_info_data()
    now.hours = cmod(cdiv(secs, SECS_PER_MUD_HOUR), 24)  # 0..23 hours
    secs -= SECS_PER_MUD_HOUR * now.hours
    now.day = cmod(cdiv(secs, SECS_PER_MUD_DAY), 30)  # 0..29 days
    secs -= SECS_PER_MUD_DAY * now.day
    now.month = cmod(cdiv(secs, SECS_PER_MUD_MONTH), 12)  # 0..11 months
    secs -= SECS_PER_MUD_MONTH * now.month
    now.year = cdiv(secs, SECS_PER_MUD_YEAR)  # 0..XX? years
    return now


def mud_time_to_secs(g: GameWorld, now: time_info_data) -> int:
    """The real second the game's time began, for now to be the time."""
    when = now.year * SECS_PER_MUD_YEAR
    when += now.month * SECS_PER_MUD_MONTH
    when += now.day * SECS_PER_MUD_DAY
    when += now.hours * SECS_PER_MUD_HOUR
    return game_now(g) - when


def real_time_passed(t2: int, t1: int) -> time_info_data:
    """The real hours and days from t1 to t2."""
    now = time_info_data()
    secs = t2 - t1
    now.hours = cmod(cdiv(secs, SECS_PER_REAL_HOUR), 24)
    secs -= SECS_PER_REAL_HOUR * now.hours
    now.day = cdiv(secs, SECS_PER_REAL_DAY)
    now.month = -1
    now.year = -1
    return now
