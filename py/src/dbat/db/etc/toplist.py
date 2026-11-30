"""The toplist, as libs/dbat/src/db/etc/toplist.cpp, and its updating (db/fileop.cpp's topWrite())."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import INTRO_FILE
from dbat.entities import Character
from dbat.entities.accessors import char_get_admlevel, char_get_bank_gold, char_get_gold, char_get_trp
from dbat.entities.character_utils import char_get_name, char_get_user, char_is_npc, getEffMaxPL, getMaxKI, getMaxST
from dbat.io.load_error import load_error
from dbat.io.paths import player_file
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.net.messages import send_to_all
from dbat.structs import GameWorld
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import str_eq_nocase

__all__ = ["save_toplist", "topLoad", "topWrite"]


def topLoad(g: GameWorld) -> None:
    """25 places, a line each; any the file is short of are empty. A line whose points can't be read keeps them as
    they were."""
    path = player_file(INTRO_FILE, "toplist")
    try:
        if path is None:
            raise load_error("", 0, "")
        file = text_reader.open(path)
    except load_error:
        mud_log("ERROR: Toplist file does not exist.")
        return
    g.TOPLOADED = 1
    x = 0
    while x < 25:
        line = file.line()
        if line is None:
            break
        f = fields(line)
        name = f.word("", 49)
        points = f.number64(0)
        if f.count == 2:
            g.toppoint[x] = points
        g.topname[x] = name
        x += 1
    while x < 25:
        g.topname[x] = ""
        x += 1


def save_toplist(g: GameWorld) -> None:
    path = player_file(INTRO_FILE, "toplist")
    if path is None:
        return
    out = text_writer(path)
    for x in range(25):
        out.print("{} {:d}\n", g.topname[x], g.toppoint[x])
    if not out.commit():
        mud_log("ERROR: could not save Toplist File, {}.", path)


# The toplist's sections, five places each, in the order g.topname and g.toppoint hold them: the label, the value, and
# whether it's listed by the account's name rather than the character's
_SECTIONS: tuple[tuple[str, Callable[[GameWorld, Character], int], bool], ...] = (
    ("powerlevel", lambda g, ch: getEffMaxPL(g, ch), False),
    ("ki", lambda g, ch: getMaxKI(g, ch), False),
    ("stamina", lambda g, ch: getMaxST(g, ch), False),
    ("zenni", lambda g, ch: char_get_bank_gold(ch) + char_get_gold(ch), False),
    ("RPP", lambda g, ch: char_get_trp(ch), True),
)
_PLACES = 5 * len(_SECTIONS)


def _set_place(g: GameWorld, x: int, points: int, name: str) -> None:
    g.toppoint[x] = points
    g.topname[x] = name


def topWrite(g: GameWorld, ch: Character) -> None:
    """Puts ch on the toplist where they now belong, moving those below down a place, and saves it if anything
    changed."""
    if char_get_admlevel(ch) > 0 or char_is_npc(ch):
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
        name = char_get_user(ch) if by_account else char_get_name(ch)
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
            send_to_all(
                g, str_format("@D[@GToplist@W: @C{} @Whas moved up in rank in the {} section.@D]\r\n", name, label)
            )
        elif placed and location != finish:
            send_to_all(g, str_format("@D[@GToplist@W: @C{} @Whas placed in the {} section.@D]\r\n", name, label))

    if write_em:
        save_toplist(g)
