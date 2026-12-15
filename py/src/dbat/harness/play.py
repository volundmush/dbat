"""A small terminal client for the web port, to try it by hand:

    python -m dbat.harness.play [ws://127.0.0.1:4080/play]

It shows colour as the player's preference has it, keeps the prompt at the end, and doesn't show a password as it is
typed. Ctrl-D (or Ctrl-C) hangs up."""

from __future__ import annotations

import asyncio
import contextlib
import os
import shutil
import ssl
import sys
import termios
import threading
from collections.abc import Generator
from dataclasses import dataclass
from typing import TextIO

from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake, InvalidURI
from websockets.typing import Subprotocol

from dbat.net import protocol as p
from dbat.net.colour import CLEAR_SCREEN, colourize

__all__ = ["Screen", "main"]

DEFAULT_URL = "ws://127.0.0.1:4080/play"
QUIET = 0.05  # the seconds without a message after which the prompt is shown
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


async def _type(ws: ClientConnection, screen: Screen) -> None:
    lines: asyncio.Queue[str | None] = asyncio.Queue()
    threading.Thread(target=_read_lines, args=(asyncio.get_running_loop(), lines), daemon=True).start()
    while (line := await lines.get()) is not None:
        screen.entered()
        line = line.replace("\r", "")[: p.MAX_LINE]
        await ws.send(p.encode(p.Command(d=p.CommandData(line=line))))


async def _listen(ws: ClientConnection, screen: Screen, fd: int | None) -> None:
    """Shows what comes, up to the closing"""
    while True:
        try:
            async with asyncio.timeout(QUIET):
                data = await ws.recv()
        except TimeoutError:
            screen.show_prompt()
            data = await ws.recv()
        message = p.decode_server(data)
        if isinstance(message, p.Input):
            _show_typing(fd, not message.d.secret)
        screen.show(message)


async def _play(url: str, fd: int | None) -> int:
    screen = Screen(sys.stdout)
    tls = ssl.create_default_context() if url.startswith("wss:") else None
    size = shutil.get_terminal_size()
    try:
        async with connect(url, subprotocols=[Subprotocol(p.PROTOCOL)], ssl=tls, proxy=None) as ws:
            about = p.HelloData(client="dbat.harness.play", width=size.columns or None, height=size.lines or None)
            await ws.send(p.encode(p.Hello(d=about)))
            ways = [asyncio.create_task(_type(ws, screen)), asyncio.create_task(_listen(ws, screen, fd))]
            done, going = await asyncio.wait(ways, return_when=asyncio.FIRST_COMPLETED)
            for way in going:
                way.cancel()
            for way in done:
                with contextlib.suppress(ConnectionClosed):
                    way.result()
    except (OSError, InvalidHandshake, InvalidURI) as e:
        print(f"Can't connect to {url}: {e}", file=sys.stderr)
        return 1
    finally:
        screen.say("@n")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) > 1 or args[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 2
    with _terminal() as fd, contextlib.suppress(KeyboardInterrupt):
        return asyncio.run(_play(args[0] if args else DEFAULT_URL, fd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
