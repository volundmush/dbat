"""Whose each player is, as their files go into the database (dbat.migrate, dbat.import_state): a player is the account
whose character slots list them, as the account menu shows. The player file's own User line says only who was
connected when it was saved last ("NOUSER" for a save without a connection: a lost link, a copyover), so it is asked
only when the slots don't settle it: by one of two accounts listing the player, or by none listing them. A player no
account has is left out, with what is theirs (the migration's), or kept with none; and what is a player's (aliases,
variables, introductions, sense memory, a rent file) without the player is left out: it can't name them."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, cast

from dbat.util.stringutils import CAP

if TYPE_CHECKING:
    from pydantic import BaseModel

    from dbat.net.accounts import Account
    from dbat.storage.world_store import WorldKind

__all__ = ["PLAYERS_OWN", "Owned", "own_players"]

# what is a player's, named by the player's key
PLAYERS_OWN: tuple[WorldKind, ...] = ("aliases", "variables", "intros", "senses", "rents")


@dataclass
class Owned:
    """Whose the players are."""

    by_slots: int = 0  # the one account listing them
    by_file: int = 0  # of two accounts listing them, or of none, the one their file names
    left_out: int = 0  # no account has them: left out, with what is theirs (or kept, with none)
    unowned: dict[str, int] = field(default_factory=dict[str, int])  # what is a player's, left out, by kind
    blocked: list[str] = field(default_factory=list[str])  # listed by accounts, none of them the one the file names


def _key(doc: BaseModel) -> str:
    return cast("str", getattr(doc, "key"))  # noqa: B009 (the documents are made at run time)


def own_players(
    documents: dict[WorldKind, list[BaseModel]], accounts: Sequence[Account], *, leave_out: bool = True
) -> Owned:
    """Each player's document given their account's name (as the database keeps it), the players no account has
    taken out of documents (or, not leave_out, given none), and what is a player's without the player."""
    owned = Owned()
    named = {a.user.lower(): CAP(a.user) for a in accounts}
    listing: dict[str, set[str]] = {}
    for a in accounts:
        for slot in a.slots:
            if slot and slot.lower() != "empty":
                listing.setdefault(slot.lower(), set()).add(a.user.lower())
    kept: list[BaseModel] = []
    for doc in documents.get("characters", []):
        listed = listing.get(_key(doc), set())
        said = cast("str | None", getattr(doc, "account", None))
        said = said.lower() if said else None
        if len(listed) == 1:
            account = next(iter(listed))
            owned.by_slots += 1
        elif (listed and said in listed) or (not listed and said in named):
            account = said
            owned.by_file += 1
        elif listed:
            owned.blocked.append(f"the player {_key(doc)} is in the slots of {len(listed)} accounts, and their file "
                                 f"names none of them")  # fmt: skip
            continue
        else:
            owned.left_out += 1
            if not leave_out:
                setattr(doc, "account", None)  # noqa: B010
                kept.append(doc)
            continue
        setattr(doc, "account", named[account])  # noqa: B010
        kept.append(doc)
    if "characters" in documents:
        documents["characters"] = kept
    players = {_key(doc) for doc in kept}
    for kind in PLAYERS_OWN:
        docs = documents.get(kind, [])
        theirs = [doc for doc in docs if _key(doc) in players]
        if len(theirs) != len(docs):
            owned.unowned[kind] = len(docs) - len(theirs)
            documents[kind] = theirs
    return owned
