"""The toplist, as libs/dbat/src/db/etc/toplist.cpp, and its updating (db/fileop.cpp's topWrite())."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import AdminLevel
from dbat.entities import Character
from dbat.structs import GameWorld
from dbat.util.formatting import str_format
from dbat.util.stringutils import str_eq_nocase
lazy from dbat.storage.etc import save_toplist

__all__ = ["topWrite"]


# The toplist's sections, five places each, in the order g.topname and g.toppoint hold them: the label, the value, and
# whether it's listed by the account's name rather than the character's
_SECTIONS: tuple[tuple[str, Callable[[GameWorld, Character], int], bool], ...] = (
    ("powerlevel", lambda g, ch: ch.effective_maximum_power_level(), False),
    ("ki", lambda g, ch: ch.maximum_ki(), False),
    ("stamina", lambda g, ch: ch.maximum_stamina(), False),
    ("zenni", lambda g, ch: ch.bank_gold + ch.gold, False),
    ("RPP", lambda g, ch: ch.trp, True),
)

_PLACES = 5 * len(_SECTIONS)


def _set_place(g: GameWorld, x: int, points: int, name: str) -> None:
    g.toppoint[x] = points
    g.topname[x] = name


def topWrite(ch: Character) -> None:
    """Puts ch on the toplist where they now belong, moving those below down a place, and saves it if anything
    changed."""
    g = ch.world
    if ch.admlevel >= AdminLevel.IMMORTAL or ch.is_npc():
        return
    if not g.TOPLOADED:
        return
    if ch.desc is None:
        return

    # The places as they are right now, and an empty one past the end: someone listed twice in the last section can
    # read one place past it as they move up (quirk), which was memory past the list's end
    positions = [*g.topname[:_PLACES], ""]
    points = [*g.toppoint[:_PLACES], 0]

    write_em = False
    for section, (label, value, by_account) in enumerate(_SECTIONS):
        name = ch.account_name() if by_account else ch.display_name()
        start = section * 5
        finish = start + 5
        location = -1
        placed = progress = False

        for x in range(start, finish):
            if not placed:
                if not str_eq_nocase(g.topname[x], name):  # Name doesn't match
                    if value(g, ch) > g.toppoint[x]:
                        _set_place(g, x, value(g, ch), name)
                        placed = True
                        write_em = True
                        location = x
                else:  # This is their spot already
                    placed = True
                    location = finish
            elif location < finish:  # They have placed: the rest move down
                if not str_eq_nocase(positions[location], name):  # This isn't their old spot
                    _set_place(g, x, points[location], positions[location])
                    location += 1
                else:  # This IS their old spot
                    progress = True
                    location += 1
                    _set_place(g, x, points[location], positions[location])
                    location += 1

        if progress:
            g.send_to_all(
                str_format("@D[@GToplist@W: @C{} @Whas moved up in rank in the {} section.@D]\r\n", name, label)
            )
        elif placed and location != finish:
            g.send_to_all(str_format("@D[@GToplist@W: @C{} @Whas placed in the {} section.@D]\r\n", name, label))

    if write_em:
        save_toplist(g)
