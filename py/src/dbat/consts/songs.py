"""The songs of mystic music."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["Song"]


class Song(GameEnum):
    """A song of mystic music. A member is `NAME = id, label`."""

    SAFETY = 1, "Safety"
    SHIELDING = 2, "Shielding"
    SHADOW_STITCH = 3, "Shadow Stitch"
    TELEPORT_EARTH = 4, "Teleportation"
    TELEPORT_KONACK = 5, "Teleportation"
    TELEPORT_ARLIA = 6, "Teleportation"
    TELEPORT_NAMEK = 7, "Teleportation"
    TELEPORT_VEGETA = 8, "Teleportation"
    TELEPORT_FRIGID = 9, "Teleportation"
    TELEPORT_AETHER = 10, "Teleportation"
    TELEPORT_KANASSA = 11, "Teleportation"
