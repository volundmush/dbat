"""Where the world's documents are kept (the migration's M1), and the game's state (M2): GameWorld.world_store, the
database's
(dbat.database.world.SqlWorld). What the game asks of it, here without the database, so that making a GameWorld
imports neither SQLAlchemy nor pydantic."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal, Protocol

lazy from pydantic import BaseModel

__all__ = ["WorldKind", "WorldStore"]

type WorldKind = Literal[
    "zones",
    "areas",
    "landing_sites",
    "named_places",
    "structure_prototypes",
    "vehicle_prototypes",
    "triggers",
    "mobs",
    "objects",
    "shops",
    "guilds",
    "help",
    "socials",
    "assemblies",
    "config",
    "text_pages",
    "levels",
    "context_help",
    "invalid_names",
    # the game's state (dbat.database.state), which an import of the world leaves
    "characters",
    "player_index",
    "aliases",
    "variables",
    "intros",
    "senses",
    "lockout",
    "rents",
    "saved_rooms",
    "structures",
    "vehicles",
    "time",
    "toplist",
    "bans",
    "disabled",
    "mail",
    "auction",
    "boards",
    "reports",
]


class WorldStore(Protocol):
    def close(self, forked: bool = False) -> None:
        """Its connections closed (a game's, when it stops); forked, in a forked process, left to its parent."""
        ...

    def all(self, kind: WorldKind) -> list[BaseModel]:
        """Every document of the kind, in number order."""
        ...

    def get(self, kind: WorldKind, key: int | str) -> BaseModel | None:
        """The document of the kind with that key (a number, or a player's name in lower case), or None."""
        ...

    def save(self, kind: WorldKind, documents: Sequence[BaseModel]) -> None:
        """Each document written, in place of the one with its number."""
        ...

    def save_range(self, kind: WorldKind, low: int, high: int, documents: Sequence[BaseModel]) -> None:
        """The documents numbered from low to high made these (a zone's content, saved whole)."""
        ...

    def replace(self, kind: WorldKind, documents: Sequence[BaseModel]) -> None:
        """The kind's documents made these, whole (a table saved whole: help, socials, assemblies, the
        configuration)."""
        ...

    def delete(self, kind: WorldKind, number: int | str) -> None: ...

    def counter(self, kind: WorldKind) -> int | None:
        """The next number of the kind, if one has been kept."""
        ...

    def set_counter(self, kind: WorldKind, following: int) -> None: ...

    def replace_all(self, documents: Mapping[WorldKind, Sequence[BaseModel]], following: Mapping[WorldKind, int]
                    ) -> None:  # fmt: skip
        """The whole world made these documents and next numbers, in one go (an import)."""
        ...

    def replace_state(self, documents: Mapping[WorldKind, Sequence[BaseModel]],
                      following: Mapping[WorldKind, int] | None = None) -> None:  # fmt: skip
        """The game's whole state made these documents and next numbers (the Structures' and Vehicles'), in one go (an
        import)."""
        ...
