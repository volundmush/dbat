"""Moving things about, as libs/dbat/src/entities/handler.cpp: so far only what saving a player reaches, and only to
refuse it: no player carries equipment until their objects load (P2i)."""

from __future__ import annotations

from dbat.structs import GameWorld, char_data, obj_data

__all__ = ["equip_char", "unequip_char"]


def unequip_char(g: GameWorld, ch: char_data, pos: int) -> obj_data:
    raise NotImplementedError("unequip_char(): equipment comes with the players' objects (P2i)")


def equip_char(g: GameWorld, ch: char_data, obj: obj_data, pos: int) -> None:
    raise NotImplementedError("equip_char(): equipment comes with the players' objects (P2i)")
