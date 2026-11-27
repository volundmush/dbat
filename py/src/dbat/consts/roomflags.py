"""Generated from dbat/consts/roomflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["room_bits", "room_flag"]

room_bits: Final = name_table(
    (
        "DARK",
        "DEATH",
        "NO_MOB",
        "LIGHT",
        "PEACEFUL",
        "SOUNDPROOF",
        "NO_TRACK",
        "NO_INSTANT",
        "TUNNEL",
        "PRIVATE",
        "GODROOM",
        "HOUSE",
        "HCRSH",
        "ATRIUM",
        "OLC",
        "*",
        "VEHICLE",
        "UNDERGROUND",
        "CURRENT",
        "TIMED_DT",
        "EARTH",
        "VEGETA",
        "FRIGID",
        "KONACK",
        "NAMEK",
        "NEO",
        "AL",
        "SPACE",
        "Punishment Hell",
        "Regen",
        "Hell",
        "GravX10",
        "Aether",
        "HBTC",
        "Past",
        "CBANK",
        "SHIP",
        "YARDRAT",
        "KANASSA",
        "ARLIA",
        "AURA",
        "EARTHORB",
        "FRIGIDOR",
        "KONACKOR",
        "NAMEKORB",
        "VEGETAOR",
        "AETHEROR",
        "YARDRAOR",
        "KANASSOR",
        "ARLIAORB",
        "NEBULA",
        "ASTEROID",
        "WORMHOLE",
        "SSTATION",
        "ISSTAR",
        "CERRIA",
        "CERORBIT",
        "BEDROOM",
        "WORKOUT",
        "GARDEN",
        "GREENHOUSE",
        "FERTILE1",
        "FERTILE2",
        "FISHING",
        "FRESHWATFISH",
        "CANREMODEL",
    )
)


class room_flag(flag_family):
    dark = 0
    death = 1
    nomob = 2
    indoors = 3
    peaceful = 4
    soundproof = 5
    notrack = 6
    noinstant = 7
    tunnel = 8
    private_ = 9
    godroom = 10
    house = 11
    house_crash = 12
    atrium = 13
    olc = 14
    bfs_mark = 15
    vehicle = 16
    underground = 17
    current = 18
    timed_dt = 19
    earth = 20
    vegeta = 21
    frigid = 22
    konack = 23
    namek = 24
    neo = 25
    al = 26
    space = 27
    hell = 28
    regen = 29
    rhell = 30
    gravityx10 = 31
    aether = 32
    hbtc = 33
    past = 34
    cbank = 35
    ship = 36
    yardrat = 37
    kanassa = 38
    arlia = 39
    aura = 40
    eorbit = 41
    forbit = 42
    korbit = 43
    norbit = 44
    vorbit = 45
    aorbit = 46
    yorbit = 47
    kanorb = 48
    arlorb = 49
    nebula = 50
    astero = 51
    wormho = 52
    station = 53
    star = 54
    cerria = 55
    corbit = 56
    bedroom = 57
    workout = 58
    garden1 = 59
    garden2 = 60
    fertile1 = 61
    fertile2 = 62
    fishing = 63
    fishfresh = 64
    canremodel = 65
    count_ = 66


flag_traits(room_flag, room_bits)
