"""The history of changes (PYTHON_PORT.md, "Admin mode"): what was changed through the admin panel or an editor, by
whom and when, with the document before and after, so it can be looked back on and undone.

The server keeps it in the database (database/changes.py, beside the accounts); a world without one, the tests', in
memory."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

__all__ = ["Action", "Change", "ChangeLog", "Kind", "MemoryChanges"]

type Kind = Literal[
    "zone",
    "room",
    "area",
    "prototype",
    "structure",
    "vehicle",
    "account",
    "mob",
    "object",
    "shop",
    "guild",
    "trigger",
    "help",
    "social",
    "assembly",
    "config",
    "text",
    "house",
    "live_object",
    "landing_site",
]  # (a prototype's key says which: "#SP2", "#VP2")
type Action = Literal["create", "change", "delete", "undo"]


@dataclass(frozen=True, slots=True)
class Change:
    id: int
    account: str  # who made it, by name
    time: int  # in seconds
    kind: Kind
    key: str  # which: a zone's number ("30"), a room or Area as written ("#R300", "#A2"), an account's name
    action: Action
    before: str | None  # the document as JSON; None: there was none (it was made)
    after: str | None  # None: there is none now (it was deleted)


class ChangeLog(Protocol):
    def record(
        self, account: str, time: int, kind: Kind, key: str, action: Action, before: str | None, after: str | None
    ) -> Change | None:
        """The change, kept; None, logged, if it couldn't be."""
        ...

    def find(self, id_: int) -> Change | None: ...

    def history(self, kind: Kind | None = None, key: str | None = None, limit: int = 100) -> list[Change]:
        """The newest changes first, of that kind and key if given."""
        ...


@dataclass(slots=True)
class MemoryChanges:
    kept: list[Change] = field(default_factory=lambda: [])

    def record(
        self, account: str, time: int, kind: Kind, key: str, action: Action, before: str | None, after: str | None
    ) -> Change | None:
        made = Change(len(self.kept) + 1, account, time, kind, key, action, before, after)
        self.kept.append(made)
        return made

    def find(self, id_: int) -> Change | None:
        return self.kept[id_ - 1] if 0 < id_ <= len(self.kept) else None

    def history(self, kind: Kind | None = None, key: str | None = None, limit: int = 100) -> list[Change]:
        found = [c for c in reversed(self.kept) if (kind is None or c.kind == kind) and (key is None or c.key == key)]
        return found[:limit]
