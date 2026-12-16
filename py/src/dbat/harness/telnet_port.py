"""A telnet port for a driver in this process, as the game has none of its own (the Portal has): clients over real
sockets, each with a TelnetLink, for the tests and the pacing check."""

from __future__ import annotations

import contextlib
import socket
import threading
import time

from dbat.harness.telnet_link import TelnetLink
from dbat.harness.transport import SocketTransport
from dbat.net.async_driver import AsyncDriver

__all__ = ["TelnetPort"]


class TelnetPort:
    """Listens from the start; its clients are the driver's once it runs, after serve()."""

    def __init__(self) -> None:
        self._listener = socket.create_server(("127.0.0.1", 0))
        self.port: int = self._listener.getsockname()[1]

    def serve(self, driver: AsyncDriver) -> None:
        threading.Thread(target=self._accept, args=(driver,), daemon=True).start()

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._listener.shutdown(socket.SHUT_RDWR)  # which ends the accept() waiting on it
        self._listener.close()

    def _accept(self, driver: AsyncDriver) -> None:
        while True:
            try:
                client, (host, _) = self._listener.accept()
            except OSError:  # it is closed
                return
            client.setblocking(False)
            while (events := driver._events) is None:  # pyright: ignore[reportPrivateUsage]
                time.sleep(0.01)
            try:
                events.call_soon_threadsafe(driver.arrive, TelnetLink(SocketTransport(client.detach())), host)
            except RuntimeError:  # the driver has just ended
                return
