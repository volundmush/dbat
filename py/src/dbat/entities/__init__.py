"""The game's entities: what has a vnum or an id (PYTHON_PORT.md §8.8). Each class lives in its own
module and is imported from here; the imports are lazy, so dbat.structs and the entities can name each
other."""

from __future__ import annotations

lazy from dbat.entities.character import Character
lazy from dbat.entities.guild import Guild
lazy from dbat.entities.object import Object
lazy from dbat.entities.room import Room
lazy from dbat.entities.shop import Shop
lazy from dbat.entities.zone import Zone

__all__ = ["Character", "Guild", "Object", "Room", "Shop", "Zone"]
