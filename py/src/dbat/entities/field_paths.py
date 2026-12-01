"""An entity's field named by a path, for the tables that name fields rather than call code for each (the pfile tags,
the wizard `set` command, the training and RP tables): "gold", "real_abils.str", "genome[0]".

Reading and writing go through getattr and setattr, so a property's getter and setter run as they would for
`ch.gold = v`: whatever a setter does (telling clients of the change, later) happens here too.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

__all__ = ["get_path", "getter", "set_path", "setter"]


def get_path(entity: object, path: str) -> Any:
    """The entity's field at path."""
    obj: Any = entity
    for part in path.split("."):
        name, _, index = part.partition("[")
        obj = getattr(obj, name)
        if index:
            obj = obj[int(index[:-1])]
    return obj


def set_path(entity: object, path: str, v: object) -> None:
    """The entity's field at path made v."""
    *outer, last = path.split(".")
    obj: Any = get_path(entity, ".".join(outer)) if outer else entity
    name, _, index = last.partition("[")
    if index:
        getattr(obj, name)[int(index[:-1])] = v
    else:
        setattr(obj, name, v)


def getter(path: str) -> Callable[[Any], Any]:
    """A function reading the field at path of the entity it's given."""
    return lambda entity: get_path(entity, path)


def setter(path: str) -> Callable[[Any, Any], None]:
    """A function writing the field at path of the entity it's given."""
    return lambda entity, v: set_path(entity, path, v)
