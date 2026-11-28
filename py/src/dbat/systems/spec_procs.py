"""Special procedures, as libs/dbat/src/systems/spec_procs.cpp (and mail.cpp's postmaster, shop.cpp's shop_keeper
and guild.cpp's guild).

Only their names so far: the boot assigns them to rooms, mobs and objects (spec_assign), which the state dump and
the game's checks can see, and what they do comes with the commands (P5). Each stub refuses to run.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dbat.consts import act_to, admin_flag
from dbat.entities.accessors import char_get_gold, char_set_gold
from dbat.entities.character_utils import char_adm_flagged, char_can_see, char_get_level, char_is_awake, char_is_npc
from dbat.net.messages import act, act_target
from dbat.util.cint import cdiv, int32
from dbat.util.rng import rand_number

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
    "npc_steal",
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
    """(shop.cpp) A shopkeeper's commands: buying, selling, valuing, listing, appraising, and stealing (systems.shop
    does them)."""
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
    from dbat.systems.shop import shop_command  # shop assigns this as the keepers' procedure

    return shop_command(g, ch, keeper, shop, cmd, argument)


def guild(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    """(guild.cpp) A guildmaster's commands: practice, gain, forget, study, grand (systems.guild does them)."""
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
    from dbat.systems.guild import guild_command  # guild assigns this as the masters' procedure

    return guild_command(g, ch, keeper, guild_nr, cmd, argument)


def npc_steal(g: GameWorld, ch: char_data, victim: char_data) -> None:
    if char_is_npc(victim):
        return
    if char_is_npc(ch):
        return
    if char_adm_flagged(victim, admin_flag.nosteal):
        return
    if not char_can_see(g, ch, victim):
        return

    if char_is_awake(victim) and rand_number(g, 0, char_get_level(ch)) == 0:
        act(g, "You discover that $n has $s hands in your wallet.", False, ch, None, victim, act_target(act_to.vict))
        act(g, "$n tries to steal zenni from $N.", True, ch, None, victim, act_target(act_to.notvict))
    else:
        # Steal some gold coins
        gold = int32(cdiv(int32(char_get_gold(victim) * rand_number(g, 1, 10)), 100))
        if gold > 0:
            char_set_gold(ch, char_get_gold(ch) + gold)
            char_set_gold(victim, char_get_gold(victim) - gold)
