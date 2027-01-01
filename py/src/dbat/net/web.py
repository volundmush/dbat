"""The web port (PORT_HISTORY.md §9.2, S4): a WebSocket at /play for clients that speak dbat.v1 (net/protocol.py), the
REST API under /api/v1 (net/rest.py), the admin page at /admin/ (web/admin/, a static page that uses the admin API), and
GET /health for whatever watches the server. It is a FastAPI application served by Weft inside the game's own event
loop, and the only way in: the Portal is a client of it. Nothing but the server's boot imports this module, and so
FastAPI or Weft.

A client's messages go into its MessageLink as they come, and what the link's outbox has is sent as it fills. Nothing
here touches the world: the driver admits the client and reads and flushes its link in the pass, like any other's.

The application is plain ASGI. Weft is known only to WebServer.loop_factory(), open() and close()."""

from __future__ import annotations

import asyncio
import json
import socket
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from weft.config import Config
from weft.loop import WeftEventLoop

from dbat.net.message_link import MessageLink
from dbat.net.protocol import MAX_MESSAGE, PROTOCOL, Bye, encode
from dbat.net.rest import API, OPENAPI, RestApi, plain_address
from dbat.net.web_port import GameSide, WebOptions, WebPortError
from dbat.util.log import mud_log

__all__ = ["ADMIN_PAGE", "GOODBYE_TIME", "MAX_ADMIN_BODY", "MAX_BODY", "STALL_TIME", "WebServer", "page_policy"]

STALL_TIME = 5.0  # the seconds one message may take to go before the client is cut off: it has stopped reading
MAX_BODY = 16 * 1024  # the bytes a request may send: far more than any the API takes...
MAX_ADMIN_BODY = 8 * 1024 * 1024  # ... but for the admin panel's, which may send a whole Area (Space's is 1.2 MB)
ADMIN_API = f"{API}/admin/"
ADMIN_PAGE = Path(__file__).parent.parent / "web" / "admin"
# The admin page runs only its own scripts, and json-editor styles what it draws
_PAGE_POLICY = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'"
GOODBYE_TIME = 2.0  # the seconds the last messages have to go out when the server closes


class _TooLarge(Exception):
    pass


async def _too_large(send: Send) -> None:
    body = json.dumps({"error": "too_large", "message": "The request is too large."}).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    await send({"type": "http.response.start", "status": 413, "headers": headers})
    await send({"type": "http.response.body", "body": body})


def _limiting_bodies(app: ASGIApp) -> ASGIApp:
    """app, refusing a request body over MAX_BODY but to the admin API (the server's own limit is MAX_ADMIN_BODY)."""

    async def limited(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or str(scope["path"]).startswith(ADMIN_API):
            await app(scope, receive, send)
            return
        length = dict(scope["headers"]).get(b"content-length", b"")
        if length.isdigit() and int(length) > MAX_BODY:
            await _too_large(send)
            return
        seen, started = 0, False

        async def counted() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > MAX_BODY:
                    raise _TooLarge
            return message

        async def noted(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await app(scope, counted, noted)
        except _TooLarge:
            if not started:
                await _too_large(send)

    return limited


def page_policy(app: ASGIApp) -> ASGIApp:
    """app (the admin page's files), its answers sent with the page's security policy."""

    async def with_policy(scope: Scope, receive: Receive, send: Send) -> None:
        # Weft's pathsend (sending a file itself) stops after 64 KB, so the files are sent as bodies
        offered = cast("dict[str, Any]", scope.get("extensions") or {})
        extensions = {k: v for k, v in offered.items() if k != "http.response.pathsend"}
        scope = {**scope, "extensions": extensions}

        async def sending(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = [*message.get("headers", []), (b"content-security-policy", _PAGE_POLICY.encode()),
                           (b"x-content-type-options", b"nosniff"), (b"cache-control", b"no-cache")]  # fmt: skip
                message = {**message, "headers": headers}
            await send(message)

        await app(scope, receive, sending)

    return with_policy


def _report(problem: BaseException) -> None:
    """What Weft is told to do with an exception the application lets out"""
    mud_log(f"SYSERR: The web server: {type(problem).__name__}: {problem}")


async def _receive(ws: WebSocket, link: MessageLink) -> None:
    """Hands the link each message, until the client is gone."""
    while True:
        message = await ws.receive()
        if message["type"] == "websocket.disconnect":
            return
        text: str | None = message.get("text")
        link.receive(text if text is not None else message.get("bytes") or b"")


async def _send(ws: WebSocket, link: MessageLink, filled: asyncio.Event) -> None:
    """Sends what the link has for the client as it comes, up to its bye. TimeoutError if the client stops reading."""
    while True:
        await filled.wait()
        filled.clear()
        for message in link.drain():
            async with asyncio.timeout(STALL_TIME):
                await ws.send_text(encode(message))
                if isinstance(message, Bye):
                    await ws.close(1000, message.d.reason)
                    return


@dataclass(slots=True, eq=False)
class WebServer:
    """The web port, open() to close(), both called on the event loop loop_factory() makes."""

    options: WebOptions
    port: int = 0  # the port it listens on, once open
    _game: GameSide | None = None  # the driver, while the port is open
    _listener: socket.socket | None = None
    # the clients there, and the requests being answered
    _clients: set[asyncio.Task[None]] = field(default_factory=lambda: set[asyncio.Task[None]]())

    @staticmethod
    def loop_factory() -> asyncio.AbstractEventLoop:
        return WeftEventLoop()

    def bind(self) -> None:
        """Takes the port, which refuses clients until open(). WebPortError if it can't be had."""
        options = self.options
        listener = socket.socket(socket.AF_INET6 if ":" in options.ip else socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if ":" in options.ip:
                listener.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, options.ip != "::")
            listener.bind((options.ip, options.port))
        except OSError as e:
            listener.close()
            raise self._unopened(e) from e
        self._listener = listener

    def _unopened(self, why: Exception) -> WebPortError:
        return WebPortError(f"The web port {self.options.port} can't be opened: {why}")

    def open(self, game: GameSide) -> None:
        """Listens, for game. WebPortError if it can't."""
        if self._listener is None:
            self.bind()
        options, listener = self.options, self._listener
        assert listener is not None
        loop = asyncio.get_running_loop()
        assert isinstance(loop, WeftEventLoop)
        try:
            listener.listen(socket.SOMAXCONN)
            listener.setblocking(False)
            app = self._noting_requests(_limiting_bodies(self._application(game)))
            config = Config(
                app=app,
                ws_max_message=MAX_MESSAGE,
                max_body=MAX_ADMIN_BODY,
                forwarded_allow_ips=options.trusted_proxies,
                tls_certs=[options.tls_cert] if options.tls_cert else [],
                tls_keys=[options.tls_key] if options.tls_key else [],
                scheme="https" if options.tls_cert else "http",
            )
            how = cast("dict[str, Any]", config.serve_options())  # pyright: ignore[reportUnknownMemberType]
            how |= {"protocol": "asgi", "state": None, "report": _report, "exclusive": True}
            loop.worker.serve(listener.fileno(), app, loop, how)
        except (OSError, ValueError, RuntimeError) as e:
            listener.close()
            self._listener = None
            raise self._unopened(e) from e
        self._game = game
        self.port = listener.getsockname()[1]
        where = f"[{options.ip}]" if ":" in options.ip else options.ip or "0.0.0.0"
        mud_log(f"Web clients are served at {'wss' if options.tls_cert else 'ws'}://{where}:{self.port}/play.")

    async def wait_sent(self) -> None:
        """Waits for the clients there to be sent what their links still have, and go, and for the requests to be
        answered: up to GOODBYE_TIME."""
        if self._clients:
            await asyncio.wait(self._clients, timeout=GOODBYE_TIME)

    async def close(self) -> None:
        """Stops taking clients, and stops once those there have been sent what their links still have."""
        if self._listener is None:
            return
        self._game = None
        until = time.monotonic() + GOODBYE_TIME
        await self.wait_sent()
        loop = asyncio.get_running_loop()
        assert isinstance(loop, WeftEventLoop)
        loop.worker.shutdown()
        while loop.worker.connections() and time.monotonic() < until:
            await asyncio.sleep(0.02)
        self._listener.close()
        self._listener = None

    # ---- the application ----

    def _noting_requests(self, app: ASGIApp) -> ASGIApp:
        """app, with each request in _clients until it's answered, for wait_sent()."""

        async def noting(scope: Scope, receive: Receive, send: Send) -> None:
            me = asyncio.current_task()
            if scope["type"] != "http" or me is None:
                await app(scope, receive, send)
                return
            self._clients.add(me)
            try:
                await app(scope, receive, send)
            finally:
                self._clients.discard(me)

        return noting

    def _application(self, game: GameSide) -> FastAPI:
        app = FastAPI(title="Dragonball Advent Truth", docs_url=None, redoc_url=None, openapi_url=OPENAPI)
        RestApi(game).add_to(app)
        app.add_api_route("/health", self._health)
        app.add_api_websocket_route("/play", self._play)
        app.mount("/admin", page_policy(StaticFiles(directory=ADMIN_PAGE, html=True)), name="admin")
        return app

    async def _health(self) -> dict[str, str]:
        return {"status": "ok"}

    async def _play(self, ws: WebSocket) -> None:
        game = self._game
        if game is None or PROTOCOL not in ws.scope["subprotocols"]:
            await ws.close(1002)  # before it's accepted: the client gets HTTP's 403
            return
        me = asyncio.current_task()
        assert me is not None
        self._clients.add(me)
        link = MessageLink()
        try:
            await ws.accept(subprotocol=PROTOCOL)
            filled = asyncio.Event()
            link.on_outbox = filled.set
            game.arrive(link, plain_address(ws.client.host if ws.client is not None else ""))
            await self._serve(ws, link, filled)
        finally:
            link.hang_up()
            self._clients.discard(me)

    async def _serve(self, ws: WebSocket, link: MessageLink, filled: asyncio.Event) -> None:
        """Both ways at once, until either ends: the client is gone, or has had its bye, or doesn't read."""
        ways = [asyncio.create_task(_receive(ws, link)), asyncio.create_task(_send(ws, link, filled))]
        try:
            await asyncio.wait(ways, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for way in ways:
                way.cancel()
            ended = await asyncio.gather(*ways, return_exceptions=True)
        for problem in ended:
            # (Starlette says RuntimeError of a message sent to a client already gone)
            if isinstance(problem, Exception) and not isinstance(
                problem, (TimeoutError, WebSocketDisconnect, RuntimeError, OSError)
            ):
                raise problem
