"""What the server and its driver know of the web port: how it's to be served, and what the driver asks of it. They
are apart from net/web.py, which brings FastAPI and Weft and is imported only for a server that has a web port."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from dbat.net.link import Link

__all__ = ["WebOptions", "WebPort"]


@dataclass(frozen=True)
class WebOptions:
    """The settings' word on the web port (dbat/settings.py)."""

    port: int
    ip: str = "127.0.0.1"  # the address it listens on (empty: every IPv4 address)
    tls_cert: str | None = None  # with tls_key: served as wss://
    tls_key: str | None = None
    trusted_proxies: str | None = None  # addresses or networks, with commas between


class WebPort(Protocol):
    """The driver's side of net/web.py's WebServer. (A dataclass looks up its fields' types as it is made, so a lazy
    import of WebServer for a field's type would be no use.)"""

    def loop_factory(self) -> asyncio.AbstractEventLoop:
        """The event loop it needs."""
        ...

    def open(self, arrive: Callable[[Link, str], None]) -> bool:
        """Starts listening, each client handed to arrive, with its address. Called on the running event loop."""
        ...

    async def wait_sent(self) -> None:
        """Waits, not for long, for the clients whose links are closed to have had their last messages."""
        ...

    async def close(self) -> None:
        """Stops, the last messages sent first."""
        ...
