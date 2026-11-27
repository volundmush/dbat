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


def shop_keeper(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    """(shop.cpp) A shopkeeper's commands: buying, selling, valuing, listing, appraising, and stealing. Ported as far
    as telling whether the command is one of them; the shopping itself comes with the commands (P5)."""
    from dbat.entities.character_utils import char_is_awake
    from dbat.structs import char_data as _char_data

    keeper = me
    assert isinstance(keeper, _char_data)
    shop = next((s for s in g.shops.all() if s.keeper == keeper.nr), None)
    if shop is None:
        return False
    if shop.func is not None and shop.func(g, ch, me, cmd, argument):  # type: ignore[operator] (secondary function)
        return True
    if keeper is ch:
        if cmd:
            shop.lastsort = 0  # Safety in case "drop all"
        return False
    if ch.in_room not in shop.in_room:  # ok_shop_room()
        return False
    if not char_is_awake(keeper):
        return False
    if g.complete_cmd_info[cmd].command in ("steal", "buy", "sell", "value", "list", "appraise"):
        raise NotImplementedError("shopping (shopping_buy() and the rest): P5")
    return False


def guild(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    """(guild.cpp) A guildmaster's commands: practice, gain, forget, study, grand. Ported as far as telling whether the
    command is one of them; the training itself comes with the commands (P5)."""
    from dbat.entities.character_utils import char_is_awake
    from dbat.structs import char_data as _char_data

    keeper = me
    assert isinstance(keeper, _char_data)
    guild_nr = next((gd for gd in g.guilds.all() if gd.gm == keeper.nr), None)
    if guild_nr is None:
        return False
    if guild_nr.func is not None and guild_nr.func(g, ch, me, cmd, argument):  # type: ignore[operator]
        return True  # the mob's own special
    # Is the GM able to train?
    if not char_is_awake(keeper):
        return False
    if g.complete_cmd_info[cmd].command not in ("practice", "gain", "forget", "study", "grand"):
        return False
    raise NotImplementedError("training at a guild (is_guild_ok(), handle_practice() and the rest): P5")
