"""The menus a session goes through when it isn't playing (PORT_HISTORY.md §8.17): the login and account menus
(login.py), character creation's (chargen.py), the editors' and the equipment order's. Each state has a Menu: what
runs a line typed in it, the prompt shown on entering it, and whether context help is answered first."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import ConnectionState
lazy from dbat.net.session import GameSession

__all__ = ["Menu", "find_menu", "menu", "register_menu"]

type Parse = Callable[[GameSession, str], None]
type Prompt = Callable[[GameSession], None]


@dataclass(frozen=True, slots=True)
class Menu:
    parse: Parse
    prompt: Prompt | None = None
    help: bool = False  # context help ("?" and the like) is answered before parse sees the line, as the editors' is


_MENUS: dict[ConnectionState, Menu] = {}


def register_menu(state: ConnectionState, parse: Parse, prompt: Prompt | None = None, help: bool = False) -> None:
    assert state not in _MENUS, f"{state} has a menu already"
    _MENUS[state] = Menu(parse, prompt, help)


def menu[F: Parse](*states: ConnectionState, prompt: Prompt | None = None, help: bool = False) -> Callable[[F], F]:
    """The function decorated runs the lines typed in each of states."""

    def register(parse: F) -> F:
        for state in states:
            register_menu(state, parse, prompt, help)
        return parse

    return register


_loaded = False


def find_menu(state: ConnectionState) -> Menu | None:
    """The state's menu, if it has one (playing, say, hasn't)."""
    global _loaded
    if not _loaded:  # the modules register their menus as they're imported
        for module in ("dbat.net.login", "dbat.net.chargen"):
            importlib.import_module(module)
        _loaded = True
    return _MENUS.get(state)
