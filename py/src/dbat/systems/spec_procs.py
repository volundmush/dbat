"""Special procedures, as libs/dbat/src/systems/spec_procs.cpp (and mail.cpp's postmaster, shop.cpp's shop_keeper
and guild.cpp's guild).

Only their names so far: the boot assigns them to rooms, mobs and objects (spec_assign), which the state dump and
the game's checks can see, and what they do comes with the commands (P5). Each stub refuses to run.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dbat.structs import GameWorld, char_data

__all__ = [
    "SPECIAL",
    "auction",
    "augmenter",
    "bank",
    "dump",
    "gravity",
    "guild",
    "healtank",
    "pet_shops",
    "postmaster",
    "shop_keeper",
]

# SPECIAL(name): bool name(GameWorld *g, char_data *ch, void *me, int cmd, std::string_view argument)
type SPECIAL = Callable[[GameWorld, char_data, object, int, str], bool]


def _not_ported(name: str) -> SPECIAL:
    def special(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
        raise NotImplementedError(f"the special procedure {name} is ported with the commands (P5)")

    special.__name__ = special.__qualname__ = name
    return special


dump = _not_ported("dump")
pet_shops = _not_ported("pet_shops")
auction = _not_ported("auction")
healtank = _not_ported("healtank")
augmenter = _not_ported("augmenter")
gravity = _not_ported("gravity")
bank = _not_ported("bank")
postmaster = _not_ported("postmaster")
shop_keeper = _not_ported("shop_keeper")  # shop.cpp
guild = _not_ported("guild")  # guild.cpp
