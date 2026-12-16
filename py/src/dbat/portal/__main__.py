"""The Portal's process:

    python -m dbat.portal

Its settings are portal.toml's or DBAT_PORTAL_*'s (portal/settings.py). SIGTERM or SIGINT ends it, and its players'
connections with it; their characters stay in the game a while, as any do that lose their connection."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import signal
import ssl
import sys

import uvloop

from dbat.portal.game import Away, Game
from dbat.portal.session import PlayerSession
from dbat.portal.settings import PortalSettings
from dbat.portal.telnet import Listener, Terminal
from dbat.settings import SettingsError
from dbat.util.log import add_json_log, mud_log, route_standard_logging

__all__ = ["Portal", "main"]

BAD_SETTINGS = 2  # the exit code for settings it can't start with, which portal.sh doesn't try again
RETRY = 5.0  # the seconds between tries at a game server that isn't there at the start


class Portal:
    """Its game and its listener. open(), then close()."""

    def __init__(self, settings: PortalSettings) -> None:
        self.settings = settings
        self.game = Game(settings.server_url)
        self.listener = Listener(self._serve, settings.max_clients)
        self.port = self.tls_port = 0  # the ports it listens on, once open
        self._checking: asyncio.Task[None] | None = None

    async def _serve(self, terminal: Terminal) -> None:
        await PlayerSession(terminal, self.game, self.settings.hold_time).run()

    async def open(self) -> None:
        """Listens. OSError if it can't (or the certificate can't be read: ssl.SSLError is one)."""
        s = self.settings
        tls = None
        if s.tls_cert and s.tls_key:
            tls = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
            tls.load_cert_chain(s.tls_cert, s.tls_key)
        self.port = await self.listener.listen(s.port, s.bind_ip)
        mud_log(f"Portal: telnet players are served on port {self.port}, for the game at {s.server_url}.")
        if tls is not None:
            self.tls_port = await self.listener.listen(s.tls_port or 0, s.bind_ip, tls)
            mud_log(f"Portal: ... and over TLS on port {self.tls_port}.")
        self._checking = asyncio.create_task(self._check_game())

    async def _check_game(self) -> None:
        """Says in the log whether the game server is there, and takes the Portal's word for where players are."""
        told = False
        while True:
            try:
                believed = await self.game.believes_us()
                break
            except Away as e:
                if not told:
                    mud_log(f"WARNING: Portal: the game server doesn't answer yet: {e}")
                    told = True
            except Exception as e:
                mud_log(f"SYSERR: Portal: the game server's answer makes no sense: {type(e).__name__}: {e}")
                return
            await asyncio.sleep(RETRY)
        if believed:
            mud_log("Portal: the game server is there.")
        else:
            mud_log(
                "SYSERR: Portal: the game server doesn't believe where the Portal says its players are, so they all "
                "seem to come from one address, and it will soon turn them away. Put the Portal's address in the "
                "game server's trusted_proxies (dbat.toml), and restart it."
            )

    async def close(self) -> None:
        if self._checking is not None:
            self._checking.cancel()
        for terminal in self.listener.clients:
            terminal.say("\nThis connection is closing for maintenance. Please connect again in a minute.\n")
        await self.listener.close()
        await self.game.close()


async def _run(settings: PortalSettings) -> int:
    portal = Portal(settings)
    ended = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sig, ended.set)
    try:
        await portal.open()
    except OSError as e:
        mud_log(f"SYSERR: Portal: can't listen: {e}")
        await portal.close()
        return 1
    await ended.wait()
    mud_log("Portal: closing.")
    await portal.close()
    await asyncio.sleep(0.2)  # the last words go out
    return 0


def _set_up_log(settings: PortalSettings) -> None:
    """The log file, added to (stderr is pointed at it, so what is printed there goes in too). OSError if it can't be
    opened: the game's fallbacks (util/log.py's setup_log()) aren't for the Portal, as they are the game's own log."""
    if settings.log_file:
        fd = os.open(settings.log_file, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        sys.stderr.flush()
        os.dup2(fd, 2)
        os.close(fd)
    if settings.log_json:
        add_json_log(settings.log_json)
    route_standard_logging()
    # (httpx names each request, and so each account)
    for name, level in (("httpx", logging.WARNING), ("websockets", logging.WARNING), ("telnetlib3", logging.ERROR)):
        logging.getLogger(name).setLevel(level)


def main() -> int:
    if len(sys.argv) > 1:
        print(__doc__)
        return 2
    try:
        settings = PortalSettings.load()
        _set_up_log(settings)
    except (SettingsError, OSError) as e:
        print(f"The Portal can't start: {e}", file=sys.stderr)
        return BAD_SETTINGS
    with contextlib.suppress(KeyboardInterrupt):
        return asyncio.run(_run(settings), loop_factory=uvloop.new_event_loop)
    return 0


if __name__ == "__main__":
    sys.exit(main())
