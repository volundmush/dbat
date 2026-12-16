"""A dbat.v1 client over a WebSocket, for the live check and the tests: blocking, on whatever thread makes it. (Not over
TLS: the library's threaded client hangs there now and then. harness/play.py's is the asyncio one.)"""

from __future__ import annotations

import time
from collections.abc import Callable

from websockets.exceptions import ConnectionClosed
from websockets.sync.client import ClientConnection, connect
from websockets.typing import Subprotocol

from dbat.net import protocol as p

__all__ = ["WebClient"]


class WebClient:
    def __init__(self, port: int, *, forwarded: str = "", ticket: str | None = None, resume: str | None = None) -> None:
        self.ws: ClientConnection = connect(
            f"ws://127.0.0.1:{port}/play",
            subprotocols=[Subprotocol("dbat.v2"), Subprotocol(p.PROTOCOL)],  # (a later one, which it passes over)
            additional_headers={"X-Forwarded-For": forwarded} if forwarded else None,
            proxy=None,
            legacy=True,
        )
        self.had: list[p.ServerMessage] = []
        self.code: int | None = None  # what it was closed with
        taken_up = p.ResumeData(token=resume, last=0) if resume is not None else None
        self.put(p.Hello(d=p.HelloData(ticket=ticket, resume=taken_up)))

    def put(self, message: p.ClientMessage) -> None:
        self.ws.send(p.encode(message))

    def read(self, until: Callable[[p.ServerMessage], bool], wait: float = 5.0) -> list[p.ServerMessage]:
        """The messages that come, up to the one wanted (or the WebSocket's closing)"""
        end = time.monotonic() + wait
        got: list[p.ServerMessage] = []
        while (left := end - time.monotonic()) > 0:
            try:
                message = p.decode_server(self.ws.recv(timeout=left))
            except TimeoutError:
                break
            except ConnectionClosed as e:
                self.code = e.rcvd.code if e.rcvd is not None else 1006
                break
            got.append(message)
            if until(message):
                break
        self.had += got
        return got

    def text(self, until: str, wait: float = 5.0) -> str:
        """The text that comes, which must have until in it"""
        got = self.read(lambda m: isinstance(m, p.Text) and until in m.text, wait)
        said = "".join(m.text for m in got if isinstance(m, p.Text))
        assert until in said, f"no {until!r} in {said!r}"
        return said

    def say(self, line: str, until: str = "") -> str:
        self.put(p.Command(d=p.CommandData(line=line)))
        return self.text(until)

    def log_in(self, account: str = "Probe") -> None:
        self.text("Enter Username")
        for line in (account, "Pa55word1", "1", "", "1"):
            self.say(line)
            time.sleep(0.3)

    def token(self) -> str:
        """What takes its session up again"""
        if not self.had:
            self.read(lambda m: isinstance(m, p.Welcome))
        welcome = self.had[0]
        assert isinstance(welcome, p.Welcome) and welcome.d.resume is not None
        return welcome.d.resume

    def bye(self, wait: float = 5.0) -> p.Bye:
        """Its bye, after which the WebSocket must close"""
        got = self.read(lambda m: isinstance(m, p.Bye), wait)
        assert got and isinstance(got[-1], p.Bye), f"no bye, but {got[-1:]}"
        assert self.read(lambda _: True) == []
        return got[-1]
