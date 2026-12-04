"""Colour by a character's preference, as libs/dbat/include/dbat/screen.hpp's macros: CCCYN(g, ch, C_NRM) and the
rest give the colour's escape when ch has colour on, and nothing otherwise."""

from __future__ import annotations

from dbat.consts import C_BRI, C_NRM, KBLU, KCYN, KGRN, KMAG, KNRM, KNUL, KRED, KWHT, KYEL, PrefFlag
from dbat.entities import Character
from dbat.entities.flags import has_flag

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


def _clrlevel(ch: Character) -> int:

    return (1 if has_flag(ch, PrefFlag.COLOR) else 0) if not ch.is_npc() else 0


def COLOR_LEV(ch: Character) -> int:
    """The colour level of ch's output: 1 with colour on, else 0."""
    return _clrlevel(ch)


def clr(ch: Character, lvl: int) -> bool:
    return _clrlevel(ch) >= lvl


def CCNRM(ch: Character, lvl: int) -> str:
    return KNRM if clr(ch, lvl) else KNUL


def CCRED(ch: Character, lvl: int) -> str:
    return KRED if clr(ch, lvl) else KNUL


def CCGRN(ch: Character, lvl: int) -> str:
    return KGRN if clr(ch, lvl) else KNUL


def CCYEL(ch: Character, lvl: int) -> str:
    return KYEL if clr(ch, lvl) else KNUL


def CCBLU(ch: Character, lvl: int) -> str:
    return KBLU if clr(ch, lvl) else KNUL


def CCMAG(ch: Character, lvl: int) -> str:
    return KMAG if clr(ch, lvl) else KNUL


def CCCYN(ch: Character, lvl: int) -> str:
    return KCYN if clr(ch, lvl) else KNUL


def CCWHT(ch: Character, lvl: int) -> str:
    return KWHT if clr(ch, lvl) else KNUL
