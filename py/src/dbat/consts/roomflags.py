"""The C++'s dbat/consts/roomflags.hpp: the flag families are dbat.flags.GameFlag classes (PORT_HISTORY.md §8.5)."""

from __future__ import annotations

from dbat.flags import GameFlag

__all__ = ["RUNTIME_ROOM_FLAGS", "RoomFlag"]


class RoomFlag(GameFlag):
    """dbat/consts/roomflags.hpp"""

    DARK = 0, "DARK", "Dark"
    DEATH = 1, "DEATH", "Death trap"
    NOMOB = 2, "NO_MOB", "MOBs not allowed"
    INDOORS = 3, "LIGHT", "Indoors"
    PEACEFUL = 4, "PEACEFUL", "Violence not allowed"
    SOUNDPROOF = 5, "SOUNDPROOF", "Shouts, gossip blocked"
    NOTRACK = 6, "NO_TRACK", "Track won't go through"
    NOINSTANT = 7, "NO_INSTANT", "IT not allowed"
    TUNNEL = 8, "TUNNEL", "room for only 1 pers"
    PRIVATE = 9, "PRIVATE", "Can't teleport in"
    GODROOM = 10, "GODROOM", "LVL_GOD+ only allowed"
    HOUSE = 11, "HOUSE", "Room is a house"
    HOUSE_CRASH = 12, "HCRSH", "(R) Save Room needs saving"
    ATRIUM = 13, "ATRIUM", "(R) Unused (was a house's door)"
    OLC = 14, "OLC", "(R) Modifyable/!compress"
    BFS_MARK = 15, "*", "(R) breath-first srch mrk"  # the C++'s search mark: never set now (RUNTIME_ROOM_FLAGS)
    VEHICLE = 16, "VEHICLE", "Requires a vehicle to pass"
    UNDERGROUND = 17, "UNDERGROUND", "Room is below ground"
    CURRENT = 18, "CURRENT", "Room move with random currents"
    TIMED_DT = 19, "TIMED_DT", "Room has a timed death trap"
    EARTH = 20, "EARTH", "Room is on Earth"
    VEGETA = 21, "VEGETA", "Room is on Vegeta"
    FRIGID = 22, "FRIGID", "Room is on Frigid"
    KONACK = 23, "KONACK", "Room is on Konack"
    NAMEK = 24, "NAMEK", "Room is on Namek"
    NEO = 25, "NEO", "Room is on Neo"
    AL = 26, "AL", "Room is on AL"
    SPACE = 27, "SPACE", "Room is on Space"
    HELL = 28, "Punishment Hell", "Room is Punishment Hell"
    REGEN = 29, "Regen", "Better regen"
    RHELL = 30, "Hell", "Room is HELLLLLLL"
    GRAVITYX10 = 31, "GravX10", "For rooms that have 10x grav"
    AETHER = 32, "Aether", "Room is on Aether"
    HBTC = 33, "HBTC", "Room is extra special training area"
    PAST = 34, "Past", "Inside the pendulum room"
    CBANK = 35, "CBANK", "This room is a clan bank"
    SHIP = 36, "SHIP", "This room is a private ship room"
    YARDRAT = 37, "YARDRAT", "This room is on planet Yardrat"
    KANASSA = 38, "KANASSA", "This room is on planet Kanassa"
    ARLIA = 39, "ARLIA", "This room is on planet Arlia"
    AURA = 40, "AURA", "This room has an aura around it"
    EORBIT = 41, "EARTHORB", "Earth Orbit"
    FORBIT = 42, "FRIGIDOR", "Frigid Orbit"
    KORBIT = 43, "KONACKOR", "Konack Orbit"
    NORBIT = 44, "NAMEKORB", "Namek Orbit"
    VORBIT = 45, "VEGETAOR", "Vegeta Orbit"
    AORBIT = 46, "AETHEROR", "Aether Orbit"
    YORBIT = 47, "YARDRAOR", "Yardrat Orbit"
    KANORB = 48, "KANASSOR", "Kanassa Orbit"
    ARLORB = 49, "ARLIAORB", "Arlia Orbit"
    NEBULA = 50, "NEBULA", "Nebulae"
    ASTERO = 51, "ASTEROID", "Asteroid"
    WORMHO = 52, "WORMHOLE", "Wormhole"
    STATION = 53, "SSTATION", "Space Station"
    STAR = 54, "ISSTAR", "Is a star"
    CERRIA = 55, "CERRIA", "This room is on planet Cerria"
    CORBIT = 56, "CERORBIT", "This room is in Cerria's Orbit"
    BEDROOM = 57, "BEDROOM", "+25% regen"
    WORKOUT = 58, "WORKOUT", "Workout Room"
    GARDEN1 = 59, "GARDEN", "8 plant garden"
    GARDEN2 = 60, "GREENHOUSE", "20 plant garden"
    FERTILE1 = 61, "FERTILE1", ""
    FERTILE2 = 62, "FERTILE2", ""
    FISHING = 63, "FISHING", ""
    FISHFRESH = 64, "FRESHWATFISH", ""
    CANREMODEL = 65, "CANREMODEL", ""
    SAVE = 66, "SAVE", "Its objects are kept"


# Flags the game's own machinery set in play, never a builder: dropped as a room or tile is read (from its file, the
# database or the old .wld), and not offered by the editors. BFS_MARK was the C++'s search's mark, left on and then
# saved by OLC; the search keeps where it has been itself now (systems/graph.py).
RUNTIME_ROOM_FLAGS = RoomFlag.BFS_MARK
