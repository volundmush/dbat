"""Who may do what in the admin panel (PYTHON_PORT.md, "Admin mode"): an account's superuser_level, and the zones it may
edit. Only the panel goes by these; in the game, a character's own admin level is what counts, as it always was.

An account's level is set at the first boot that finds it unset: the highest admin level among its characters. After
that it is only changed in the panel, by an Implementor."""

from __future__ import annotations

import json

from dbat.consts import AdminLevel, PindexFlag
from dbat.entities import Zone
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.storage.changes import Change
from dbat.structs import GameWorld
from dbat.systems.search import is_name

__all__ = ["ANY_ZONE", "STAFF", "editable_zones", "fill_superuser_levels", "level_of", "may_edit_zone", "set_level"]

STAFF = AdminLevel.BUILDER  # the least that may use the panel
ANY_ZONE = AdminLevel.GREATER_GOD  # may edit every zone, as in the game (Character.can_edit_zone)
SETS_LEVELS = AdminLevel.IMPLEMENTOR
MAKES_ZONES = AdminLevel.IMPLEMENTOR  # as zedit new


def level_of(account: Account) -> AdminLevel:
    return account.superuser_level if account.superuser_level is not None else AdminLevel.MORTAL


def characters_of(account: Account) -> list[str]:
    """The names in its slots."""
    return [name for name in account.slots if name and name.lower() != "empty"]


def _highest_character(g: GameWorld, account: Account) -> AdminLevel:
    levels = [AdminLevel.MORTAL]
    for name in characters_of(account):
        at = g.player_index(name)
        if at >= 0 and PindexFlag.DELETED not in g.player_table[at].flags:
            levels.append(g.player_table[at].admlevel)
    return max(levels)


def fill_superuser_levels(g: GameWorld) -> int:
    """Each account whose level isn't set yet given its characters' highest; how many were (after the player index is
    loaded)."""
    unset = g.accounts.without_superuser_level()
    for account in unset:
        g.accounts.set_superuser_level(account, _highest_character(g, account))
    return len(unset)


def may_edit_zone(account: Account, zone: Zone) -> bool:
    """An Admin or higher may edit any zone; a Builder or higher one that names any of its characters as a builder.
    (Unlike in the game, a character's assigned zone isn't asked: it is in the player's file, not the index.)"""
    level = level_of(account)
    if level >= ANY_ZONE:
        return True
    return level >= STAFF and any(is_name(name, zone.builders) for name in characters_of(account))


def editable_zones(g: GameWorld, account: Account) -> list[Zone]:
    return [zone for zone in g.zones.all() if may_edit_zone(account, zone)]


def must_be_staff(account: Account) -> None:
    if level_of(account) < STAFF:
        raise Refused("not_staff", "Only staff may use the admin panel.")


def set_level(g: GameWorld, by: Account, name: str, level: int) -> tuple[Account, Change | None]:
    """name's account given that level, by an Implementor, and recorded; refused if it may not be, or there's none."""
    if level_of(by) < SETS_LEVELS:
        raise Refused("not_allowed", "Only an Implementor may change an account's level.")
    try:
        wanted = AdminLevel(level)
    except ValueError:
        raise Refused("bad_level", f"There is no level {level}.") from None
    if wanted > level_of(by):
        raise Refused("not_allowed", "No one may give a level higher than their own.")
    account = g.accounts.find(name)
    if account is None:
        raise Refused("no_such_account", "There is no account by that name.")
    before = account.superuser_level
    g.accounts.set_superuser_level(account, wanted)
    change = g.changes.record(
        by.user,
        g.now(),
        "account",
        account.user,
        "change",
        json.dumps({"superuser_level": None if before is None else int(before)}),
        json.dumps({"superuser_level": int(wanted)}),
    )
    return account, change
