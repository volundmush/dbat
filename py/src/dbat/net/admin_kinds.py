"""The kinds of thing the admin panel edits beyond the places (PYTHON_PORT.md, "Admin mode"): the world's content (mobs,
objects, shops, guilds, triggers) and the rest of what the telnet editors edit. Each is a PanelKind, registered here;
net/admin.py gives each its routes (a list, the schema, one by its number, put, make, delete), and the history and
its undo (net/admin_writes.py) take them from here.

A kind says what's its own: who may edit one, who has one open in a telnet editor, how a document is put into the
game (as its editor's save does, and saved to its file), how one is deleted, and what its list shows. What every kind
shares is below: a change is refused while the thing is open in an editor, when the document has changed since it was
read (If-Match), and for an account that may not edit it; and it's recorded in the history, and logged to staff."""

from __future__ import annotations

import importlib
from abc import ABC, abstractmethod
from typing import Any, ClassVar, cast

from pydantic import BaseModel

from dbat.net import admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.storage import history
from dbat.storage.changes import Change
from dbat.storage.history import Thing
from dbat.structs import GameWorld
from dbat.util.cint import INT32_MAX

__all__ = ["KINDS", "PanelKind", "create", "delete", "find", "kinds", "put", "register", "undo_to"]


class PanelKind[K: (int, str)](ABC):
    """A kind of thing the panel edits, each one known by its key K: its number (its document's "number"), or its name
    (a help entry's first keyword, a social's command)."""

    thing: ClassVar[Thing]  # in the history
    route: ClassVar[str]  # in the API's paths: /admin/<route>/<number>
    singular: ClassVar[str]  # in what's said: "There is no mob 300."
    model: ClassVar[type[BaseModel]]  # its document
    listed: ClassVar[type[BaseModel]]  # what its list shows of one
    key_type: ClassVar[type[int] | type[str]] = int  # K, for the API's paths

    def number_of(self, document: BaseModel) -> K:
        return cast("K", vars(document)["number"])
        return cast("K", document.number)

    def keeps_number(self, document: BaseModel, number: K) -> bool:
        """Whether the document is still of the one with this key (a document may not change it)."""
        return self.number_of(document) == number

    @abstractmethod
    def may_edit(self, g: GameWorld, account: Account, number: K) -> None:
        """Refused (not_allowed) unless the account may edit the one numbered so (or make it)."""

    def editing(self, g: GameWorld, number: K) -> str | None:
        """Who has it open in a telnet editor, if anyone."""
        return None

    @abstractmethod
    def write(self, g: GameWorld, account: Account, number: K, document: BaseModel, new: bool) -> None:
        """The document put into the game as the one with this key, as its editor's save puts it, and saved; Refused
        (bad_document) if it can't be, with nothing changed."""

    def remove(self, g: GameWorld, account: Account, number: K) -> None:
        """The one numbered so deleted, and saved; Refused if it can't be."""
        raise Refused("cannot_delete", f"{_a(self.singular).capitalize()} isn't deleted from the admin panel.")

    @abstractmethod
    def listing(self, g: GameWorld, account: Account, q: str | None, zone: int | None, limit: int) -> list[BaseModel]:
        """Its list: those that match q (in their number or names), in the zone if one is given, up to limit."""


KINDS: dict[Thing, PanelKind[Any]] = {}  # (as registered so far: kinds() has them all)
_MODULES = (
    "dbat.net.admin_content",
    "dbat.net.admin_game",
    "dbat.net.admin_landing",
)  # where the kinds are, each registering itself as it's imported


def kinds() -> dict[Thing, PanelKind[Any]]:
    """Every kind the panel edits, by its Thing."""
    for module in _MODULES:
        importlib.import_module(module)
    return KINDS


def register[P: PanelKind[Any]](kind: type[P]) -> type[P]:
    """A class decorator: the kind is one the panel edits."""
    made = kind()
    KINDS[made.thing] = made
    return kind


def _a(word: str) -> str:
    return ("an " if word[:1].lower() in "aeiou" else "a ") + word


def find[K: (int, str)](g: GameWorld, kind: PanelKind[K], number: K) -> BaseModel:
    """The document of the one numbered so; Refused (no_such_thing) if there's none."""
    document = history.document_of(g, kind.thing, number)
    if document is None:
        raise Refused("no_such_thing", f"There is no {kind.singular} {number}.")
    return document


def _not_open[K: (int, str)](g: GameWorld, kind: PanelKind[K], number: K) -> None:
    who = kind.editing(g, number)
    if who is not None:
        raise Refused("being_edited", f"{who} has it open in an editor: try again once they're done.")


def put[K: (int, str)](
    g: GameWorld, account: Account, kind: PanelKind[K], number: K, document: BaseModel, if_match: str | None
) -> Change | None:
    """The one numbered so changed to the document."""
    find(g, kind, number)
    kind.may_edit(g, account, number)
    _not_open(g, kind, number)
    admin_writes.unchanged(g, kind.thing, number, if_match)
    if not kind.keeps_number(document, number):
        raise Refused(
            "bad_document",
            f"{_a(kind.singular).capitalize()}'s number can't be changed: make a new one, and delete this.",
        )
    before = history.snapshot(g, kind.thing, number)
    kind.write(g, account, number, document, new=False)
    return admin_writes.record(g, account, kind.thing, number, before)


def create[K: (int, str)](g: GameWorld, account: Account, kind: PanelKind[K], document: BaseModel) -> Change | None:
    """A new one, numbered as its document says."""
    number = kind.number_of(document)
    if isinstance(number, int) and number < 0:
        raise Refused("bad_document", f"{_a(kind.singular).capitalize()}'s number can't be below 0.")
    if isinstance(number, int) and number > INT32_MAX:
        raise Refused("bad_document", f"{_a(kind.singular).capitalize()}'s number can't be above {INT32_MAX}.")
    if history.document_of(g, kind.thing, number) is not None:
        raise Refused("exists", f"There is {_a(kind.singular)} {number} already.")
    kind.may_edit(g, account, number)
    _not_open(g, kind, number)
    kind.write(g, account, number, document, new=True)
    return admin_writes.record(g, account, kind.thing, number, None)


def delete[K: (int, str)](
    g: GameWorld, account: Account, kind: PanelKind[K], number: K, if_match: str | None
) -> Change | None:
    find(g, kind, number)
    kind.may_edit(g, account, number)
    _not_open(g, kind, number)
    admin_writes.unchanged(g, kind.thing, number, if_match)
    before = history.snapshot(g, kind.thing, number)
    kind.remove(g, account, number)
    return admin_writes.record(g, account, kind.thing, number, before)


def undo_to[K: (int, str)](
    g: GameWorld, account: Account, kind: PanelKind[K], number: K, target: BaseModel | None
) -> None:
    """The one numbered so made as target says (made again if it was deleted), or deleted if target is None. (The
    history's undo records it.)"""
    kind.may_edit(g, account, number)
    _not_open(g, kind, number)
    exists = history.document_of(g, kind.thing, number) is not None
    if target is None:
        if exists:
            kind.remove(g, account, number)
        return
    kind.write(g, account, number, target, new=not exists)
