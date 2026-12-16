"""The game server, as the Portal reaches it: its REST API (net/rest.py) for logging players in, and its WebSocket
(net/web.py) for playing. Every request says which player's address it is for (X-Forwarded-For), which the server
takes the Portal's word for if its trusted_proxies setting names the Portal's address."""

from __future__ import annotations

import contextlib
from collections.abc import AsyncGenerator, AsyncIterator
from typing import Any, cast

import httpx
from pydantic import ValidationError
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake, InvalidMessage
from websockets.typing import Subprotocol

from dbat.net import protocol as p
from dbat.util.log import mud_log

__all__ = ["Away", "Game", "Play", "Refusal"]

ANSWER_TIME = 10.0  # the seconds the server has to answer
MAX_FROM_GAME = 4 << 20  # the longest message from it, in bytes: a full buffer of text, every character escaped
SOMEONE = "192.0.2.1"  # an address kept for examples, so no one's


class Away(Exception):
    """The game server can't be reached: it's restarting, say."""


class Refusal(Exception):
    """What the server won't do: which of its rules says so, for programs, and why, for people."""

    def __init__(self, code: str, text: str) -> None:
        super().__init__(text)
        self.code = code
        self.text = text


class Play:
    """A game session, over its WebSocket."""

    def __init__(self, ws: ClientConnection) -> None:
        self._ws = ws

    async def messages(self) -> AsyncIterator[p.ServerMessage]:
        """What the game says, to the connection's end."""
        with contextlib.suppress(ConnectionClosed):
            async for data in self._ws:
                try:
                    yield p.decode_server(data)
                except ValidationError as e:  # (a later server's, say)
                    mud_log(f"Portal: a message from the game passed over: {e.errors(include_input=False)[0]['msg']}")

    async def send(self, message: p.ClientMessage) -> bool:
        """False if the connection has ended."""
        try:
            await self._ws.send(p.encode(message))
        except ConnectionClosed:
            return False
        return True


class Game:
    def __init__(self, url: str) -> None:
        self.url = url
        self._away = False  # when last heard of
        self._api = httpx.AsyncClient(
            base_url=f"{url}/api/v1",
            trust_env=False,
            timeout=ANSWER_TIME,
            limits=httpx.Limits(max_connections=None, max_keepalive_connections=10),
        )

    def note_away(self, why: str) -> None:
        """A player has lost it. (The log has this once, however many do.)"""
        if not self._away:
            self._away = True
            mud_log(f"Portal: the game server is away ({why}): its players are kept until it's back.")

    def note_there(self) -> None:
        """A player has it."""
        if self._away:
            self._away = False
            mud_log("Portal: the game server is back.")

    async def close(self) -> None:
        await self._api.aclose()

    async def _ask(self, host: str, method: str, path: str, *, token: str | None = None, params: dict[str, str] | None =
                   None, body: dict[str, Any] | None = None) -> dict[str, Any]:  # fmt: skip
        headers = {"X-Forwarded-For": host}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        try:
            answer = await self._api.request(method, path, params=params, json=body, headers=headers)
            found: object = answer.json() if answer.content else {}
        except (httpx.HTTPError, ValueError) as e:  # (ValueError: something else answered)
            raise Away(f"{type(e).__name__}: {e}") from e
        if not isinstance(found, dict):
            raise Away(f"{path} answered with something else")
        told = cast("dict[str, Any]", found)
        if answer.is_success:
            self.note_there()
            return told
        if told.get("error") in (None, "closed"):
            raise Away(f"{path} answered {answer.status_code}")
        raise Refusal(str(told["error"]), str(told.get("message", "")))

    # ---- before the game ----

    async def believes_us(self) -> bool:
        """Whether the server takes the Portal's word for where a player is."""
        answer = await self._ask(SOMEONE, "GET", "/greeting")
        return answer["address"] == SOMEONE

    async def greeting(self, host: str) -> str:
        return str((await self._ask(host, "GET", "/greeting"))["text"])

    async def name_free(self, host: str, name: str) -> bool:
        """Whether a new account may be called name; False if one is."""
        return bool((await self._ask(host, "GET", "/accounts/available", params={"name": name[:100]}))["available"])

    async def register(self, host: str, name: str, email: str, password: str) -> None:
        await self._ask(host, "POST", "/accounts", body={"name": name, "email": email, "password": password})

    async def log_in(self, host: str, name: str, password: str) -> str:
        """A play ticket for the account's menu. (The refresh token that comes with logging in is ended at once: the
        Portal has no use for one.)"""
        tokens = await self._ask(host, "POST", "/auth/login", body={"name": name, "password": password[:200]})
        try:
            got = await self._ask(host, "POST", "/sessions", token=tokens["access_token"], body={"character": None})
        finally:
            with contextlib.suppress(Away, Refusal):
                await self._ask(host, "POST", "/auth/logout", body={"refresh_token": tokens["refresh_token"]})
        return str(got["ticket"])

    # ---- the game ----

    @contextlib.asynccontextmanager
    async def play(self, host: str, hello: p.HelloData) -> AsyncGenerator[Play]:
        """A session, opened with hello. (Whether it is let in, its first message says.)"""
        try:
            ws = await connect(
                f"ws{self.url.removeprefix('http')}/play",
                subprotocols=[Subprotocol(p.PROTOCOL)],
                additional_headers={"X-Forwarded-For": host},
                compression=None,
                max_size=MAX_FROM_GAME,
                open_timeout=ANSWER_TIME,
                close_timeout=2,
                proxy=None,
            )
        except (OSError, InvalidHandshake, InvalidMessage, TimeoutError, EOFError) as e:
            raise Away(f"{type(e).__name__}: {e}") from e
        async with ws:
            play = Play(ws)
            if not await play.send(p.Hello(d=hello)):
                raise Away("it hung up")
            yield play
