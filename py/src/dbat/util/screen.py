"""Colour by a character's preference, as libs/dbat/include/dbat/screen.hpp's macros: CCCYN(g, ch, C_NRM) and the
rest give the colour's escape when ch has colour on, and nothing otherwise."""

from __future__ import annotations

from dbat.consts import C_BRI, C_NRM, KBLU, KCYN, KGRN, KMAG, KNRM, KNUL, KRED, KWHT, KYEL, PrefFlag
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.structs import GameWorld

__all__ = [
    "CCBLU",
    "CCCYN",
    "CCGRN",
    "CCMAG",
    "CCNRM",
    "CCRED",
    "CCWHT",
    "CCYEL",
    "COLOR_LEV",
    "C_BRI",
    "C_NRM",
    "clr",
]


def _clrlevel(g: GameWorld, ch: Character) -> int:
    from dbat.entities.character_utils import char_is_npc

    return (1 if has_flag(ch, PrefFlag.COLOR) else 0) if not char_is_npc(ch) else 0


def COLOR_LEV(g: GameWorld, ch: Character) -> int:
    """The colour level of ch's output: 1 with colour on, else 0."""
    return _clrlevel(g, ch)


def clr(g: GameWorld, ch: Character, lvl: int) -> bool:
    return _clrlevel(g, ch) >= lvl


def CCNRM(g: GameWorld, ch: Character, lvl: int) -> str:
    return KNRM if clr(g, ch, lvl) else KNUL


def CCRED(g: GameWorld, ch: Character, lvl: int) -> str:
    return KRED if clr(g, ch, lvl) else KNUL


def CCGRN(g: GameWorld, ch: Character, lvl: int) -> str:
    return KGRN if clr(g, ch, lvl) else KNUL


def CCYEL(g: GameWorld, ch: Character, lvl: int) -> str:
    return KYEL if clr(g, ch, lvl) else KNUL


def CCBLU(g: GameWorld, ch: Character, lvl: int) -> str:
    return KBLU if clr(g, ch, lvl) else KNUL


def CCMAG(g: GameWorld, ch: Character, lvl: int) -> str:
    return KMAG if clr(g, ch, lvl) else KNUL


def CCCYN(g: GameWorld, ch: Character, lvl: int) -> str:
    return KCYN if clr(g, ch, lvl) else KNUL


def CCWHT(g: GameWorld, ch: Character, lvl: int) -> str:
    return KWHT if clr(g, ch, lvl) else KNUL
