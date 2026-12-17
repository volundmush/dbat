"""The base of the game's entities (PORT_HISTORY.md §8.8): each knows the world it belongs to, so its methods needn't be
handed one."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dbat.structs import GameWorld

__all__ = ["Entity"]


@dataclass(slots=True, eq=False)
class Entity:
    """What every entity has: its world. The first field, with no default, so an entity is made as `Room(g)`;
    value_semantics.reset() leaves it alone and assign() shares it, as a copy belongs to the same world. Subclasses
    add their fields after it; a mixin beside it must have `__slots__ = ()` (slots allow one base with fields)."""

    world: GameWorld = field(repr=False)
