"""A small terminal client for the web port, to try it by hand:

    python -m dbat.harness.play [--user NAME] [ws://127.0.0.1:4080/play]

With --user it logs in over the REST API, asks whom to play, and comes in with a play ticket, past the menus. If the
connection is lost then, or the server restarts, it takes the session up again once it can.

It shows colour as the player's preference has it, keeps the prompt at the end, and doesn't show a password as it is
typed. Ctrl-D (or Ctrl-C) hangs up."""

from __future__ import annotations

import asyncio
import contextlib
import getpass
import os
import shutil
import ssl
import sys
import termios
import threading
import time
from collections.abc import Generator
from dataclasses import dataclass
from typing import Any, TextIO

import httpx
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake, InvalidURI
from websockets.typing import Subprotocol

from dbat.net import protocol as p
from dbat.net.colour import CLEAR_SCREEN, colourize

__all__ = ["Screen", "main"]

DEFAULT_URL = "ws://127.0.0.1:4080/play"
QUIET = 0.05  # the seconds without a message after which the prompt is shown
PATIENCE = 120  # the seconds to go on trying to take a session up again
_ROOM = 1 << 30  # no limit on what a text may become


@dataclass(slots=True)
class _Dice:
    """What picks @x's random colours"""

    rng_seed: int = 1


class Screen:
    """What the messages look like on a terminal."""

    def __init__(self, out: TextIO) -> None:
        self.out = out
        self.colour = True
        self.prompt = ""
        self.prompted = False  # the prompt is the last thing on the screen
        self._dice = _Dice()

    def _write(self, text: str) -> None:
        self.out.write(colourize(self._dice, text, self.colour, {}, _ROOM).text)
        self.out.flush()

    def say(self, text: str) -> None:
        if self.prompted:
            self.entered()
            self._write("\n")
        self._write(text)

    def show_prompt(self) -> None:
        if self.prompt and not self.prompted:
            self._write(self.prompt)
            self.prompted = True

    def entered(self) -> None:
        """A line was typed after the prompt, so the cursor is on a new one."""
        self.prompted = False

    def show(self, message: p.ServerMessage) -> None:
        match message:
            case p.Text():
                self.say(message.text)
            case p.Prompt():
                self.prompt = message.text
                if self.prompted:  # the new one, on a line of its own
                    self.say("")
            case p.Display():
                self.colour = message.d.colour
            case p.Clear():
                self.entered()
                self.out.write(CLEAR_SCREEN)
                self.out.flush()
            case p.Error():
                self.say(f"[The server couldn't use that: {message.text}]\n")
            case p.Bye():
                self.say(f"@n\n{message.text or ''}\n[Closed by the server: {message.d.reason}]\n")
            case _:
                pass


@contextlib.contextmanager
def _terminal() -> Generator[int | None]:
    """The terminal typed at (None if it isn't one), put back as it was at the end"""
    if not sys.stdin.isatty():
        yield None
        return
    fd = sys.stdin.fileno()
    before = termios.tcgetattr(fd)
    try:
        yield fd
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, before)


def _show_typing(fd: int | None, shown: bool) -> None:
    """Whether the terminal shows what's typed (the line's end is shown either way)"""
    if fd is None:
        return
    mode = termios.tcgetattr(fd)
    if shown:
        mode[3] |= termios.ECHO
    else:
        mode[3] = mode[3] & ~termios.ECHO | termios.ECHONL
    termios.tcsetattr(fd, termios.TCSADRAIN, mode)


def _read_lines(loop: asyncio.AbstractEventLoop, lines: asyncio.Queue[str | None]) -> None:
    """(On a thread of its own) each line typed, then None. By descriptor: sys.stdin's lock, held in a read by a
    daemon thread, would spoil the interpreter's exit."""
    waiting = b""
    with contextlib.suppress(RuntimeError):  # the loop has ended
        while data := os.read(0, 4096):
            *whole, waiting = (waiting + data).split(b"\n")
            for line in whole:
                loop.call_soon_threadsafe(lines.put_nowait, line.decode("utf-8", "replace").rstrip("\r"))
        loop.call_soon_threadsafe(lines.put_nowait, None)


async def _type(ws: ClientConnection, screen: Screen, lines: asyncio.Queue[str | None]) -> bool:
    """Sends what's typed. False: that's the end of it"""
    while (line := await lines.get()) is not None:
        screen.entered()
        line = line.replace("\r", "")[: p.MAX_LINE]
        await ws.send(p.encode(p.Command(d=p.CommandData(line=line))))
    return False


@dataclass(slots=True)
class _Session:
    """What the server has said of the session"""

    resume: str | None = None
    last: int = 0  # the id of its last message
    over: bool = False  # it has had its bye, and can't be taken up again


async def _listen(ws: ClientConnection, screen: Screen, fd: int | None, session: _Session) -> bool:
    """Shows what comes, up to the closing. True"""
    while True:
        try:
            async with asyncio.timeout(QUIET):
                data = await ws.recv()
        except TimeoutError:
            screen.show_prompt()
            try:
                data = await ws.recv()
            except ConnectionClosed:
                return True
        except ConnectionClosed:
            return True
        message = p.decode_server(data)
        session.last = message.id
        if isinstance(message, p.Welcome):
            session.resume = message.d.resume
        elif isinstance(message, p.Bye):
            session.over = not message.d.resume
        if isinstance(message, p.Input):
            _show_typing(fd, not message.d.secret)
        screen.show(message)


class _NoTicket(Exception):
    """Why there is none to be had"""


def _ticket(url: str, user: str) -> str:
    """A play ticket from the API beside url's WebSocket, for the account user and whichever character is chosen."""

    def ask(method: str, path: str, body: dict[str, Any] | None = None, token: str = "none") -> Any:
        answer = api.request(method, path, json=body, headers={"Authorization": f"Bearer {token}"})
        if answer.is_error:
            try:
                why = str(answer.json()["message"])
            except ValueError, KeyError, TypeError:
                why = f"{answer.status_code} {answer.reason_phrase}"
            raise _NoTicket(why)
        return answer.json()

    base = httpx.URL(url).copy_with(scheme="https" if url.startswith("wss:") else "http", path="/api/v1")
    try:
        with httpx.Client(base_url=base, trust_env=False) as api:
            login = {"name": user, "password": getpass.getpass("Password: ")}
            token = ask("POST", "/auth/login", login)["access_token"]
            characters = {str(c["slot"]): c for c in ask("GET", "/accounts/me/characters", token=token) if c["id"]}
            for slot, c in characters.items():
                about = ", locked out" if c["locked_out"] else ", in the game" if c["in_game"] else ""
                print(f"{slot}) {c['name']}, level {c['level']}{about}")
            chosen = characters.get(input("Play which (Return for the account's menu)? ").strip())
            ticket = ask("POST", "/sessions", {"character": chosen["id"] if chosen else None}, token)
            return str(ticket["ticket"])
    except httpx.HTTPError as e:
        raise _NoTicket(str(e)) from e


async def _connected(url: str, hello: p.HelloData, screen: Screen, fd: int | None, session: _Session,
                     lines: asyncio.Queue[str | None]) -> bool:  # fmt: skip
    """One connection, to its end: whether it was the server's or the network's doing"""
    tls = ssl.create_default_context() if url.startswith("wss:") else None
    async with connect(url, subprotocols=[Subprotocol(p.PROTOCOL)], ssl=tls, proxy=None) as ws:
        await ws.send(p.encode(p.Hello(d=hello)))
        listening = asyncio.create_task(_listen(ws, screen, fd, session))
        typing = asyncio.create_task(_type(ws, screen, lines))
        done, going = await asyncio.wait((listening, typing), return_when=asyncio.FIRST_COMPLETED)
        for way in going:
            way.cancel()
        await asyncio.gather(*going, return_exceptions=True)
        if listening in done:
            return listening.result()
        try:
            return typing.result()
        except ConnectionClosed:
            return True


async def _play(url: str, fd: int | None, ticket: str | None) -> int:
    screen, session = Screen(sys.stdout), _Session()
    lines: asyncio.Queue[str | None] = asyncio.Queue()
    threading.Thread(target=_read_lines, args=(asyncio.get_running_loop(), lines), daemon=True).start()
    size = shutil.get_terminal_size()
    give_up = None
    try:
        while True:
            resume = p.ResumeData(token=session.resume, last=session.last) if session.resume is not None else None
            hello = p.HelloData(
                client="dbat.harness.play",
                width=size.columns or None,
                height=size.lines or None,
                ticket=ticket if resume is None else None,
                resume=resume,
            )
            before = session.resume
            try:
                if not await _connected(url, hello, screen, fd, session, lines):
                    return 0
            except (OSError, InvalidHandshake, InvalidURI) as e:
                if give_up is None or time.monotonic() > give_up:
                    print(f"Can't connect to {url}: {e}", file=sys.stderr)
                    return 1
            if session.over or session.resume is None:
                return 0
            if give_up is None or session.resume != before:  # it had been there until now
                give_up = time.monotonic() + PATIENCE
                screen.say("@n\n[The connection is lost. Trying to take the session up again...]\n")
            await asyncio.sleep(1)
    finally:
        screen.say("@n")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    user = None
    if args[:1] == ["--user"] and len(args) > 1:
        user = args[1]
        del args[:2]
    if len(args) > 1 or (args[:1] and args[0].startswith("-")):
        print(__doc__)
        return 2
    url = args[0] if args else DEFAULT_URL
    with _terminal() as fd, contextlib.suppress(KeyboardInterrupt, EOFError):
        try:
            ticket = _ticket(url, user) if user is not None else None
        except _NoTicket as e:
            print(f"Can't log in: {e}", file=sys.stderr)
            return 1
        return asyncio.run(_play(url, fd, ticket))
    return 0


if __name__ == "__main__":
    sys.exit(main())
