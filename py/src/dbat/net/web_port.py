"""What the server and its driver know of the web port: how it's to be served, and what the driver asks of it. They
are apart from net/web.py, which brings FastAPI and Weft and is imported only as the server boots."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from dbat.net.link import Link
lazy from dbat.structs import GameWorld

__all__ = ["GameClosed", "GameSide", "WebOptions", "WebPort", "WebPortError"]


class GameClosed(Exception):
    """The game is restarting or shutting down, and answers nothing."""


class WebPortError(Exception):
    """The web port can't be opened, and why."""


class GameSide(Protocol):
    """The web port's side of the driver: how what it serves reaches the game, whose world it never touches. All of it
    is called on the event loop."""

    def arrive(self, link: Link, host: str) -> None:
        """A client has come, to be admitted by the next pass."""
        ...

    async def ask[T](self, question: Callable[[GameWorld], T]) -> T:
        """What question returns, or raises, called in a later pass (or at once, while the game sleeps with no one
        connected). It is to be quick. GameClosed if the game is going."""
        ...

    async def work[T](self, work: Callable[[], T]) -> T:
        """What work returns, done on another thread: something slow that touches nothing of the game's."""
        ...


@dataclass(frozen=True)
class WebOptions:
    """The settings' word on the web port (dbat/settings.py)."""

    port: int = 4080
    ip: str = "127.0.0.1"  # the address it listens on (empty: every IPv4 address)
    tls_cert: str | None = None  # with tls_key: served as wss://
    tls_key: str | None = None
    trusted_proxies: str | None = "127.0.0.1"  # addresses or networks, with commas between (this machine: the Portal)


class WebPort(Protocol):
    """The driver's side of net/web.py's WebServer. (A dataclass looks up its fields' types as it is made, so a lazy
    import of WebServer for a field's type would be no use.)"""

    def loop_factory(self) -> asyncio.AbstractEventLoop:
        """The event loop it needs."""
        ...

    def bind(self) -> None:
        """Takes the port, which refuses clients until open(); WebPortError if it can't be had."""
        ...

    def open(self, game: GameSide) -> None:
        """Starts listening, for game; WebPortError if it can't. Called on the running event loop."""
        ...

    async def wait_sent(self) -> None:
        """Waits, not for long, for the clients whose links are closed to have had their last messages, and for the
        requests there to be answered."""
        ...

    async def close(self) -> None:
        """Stops, the last messages sent first."""
        ...
