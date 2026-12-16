"""One player's time at the Portal: logging in (login.py), then the game (game.py), whose messages the terminal shows,
and which has what they type."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Any

from dbat.net import protocol as p
from dbat.portal.game import Away, Game, Play
from dbat.portal.login import Gone, log_in
from dbat.portal.telnet import Terminal
from dbat.util.log import mud_log

__all__ = ["CLIENT", "PlayerSession"]

CLIENT = "dbat.portal"


async def _first_of(*ways: Coroutine[Any, Any, None]) -> None:
    """Runs all of ways until one of them ends, then stops the rest; what any of them raised is raised."""
    tasks = [asyncio.ensure_future(way) for way in ways]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        ended = await asyncio.gather(*tasks, return_exceptions=True)
    for problem in ended:
        if isinstance(problem, Exception):
            raise problem


class PlayerSession:
    def __init__(self, terminal: Terminal, game: Game) -> None:
        self.terminal = terminal
        self.game = game
        self.bye: p.Bye | None = None  # the game's, once it has said it
        self._changed = asyncio.Event()  # the terminal has said more of itself
        terminal.on_change = self._changed.set

    async def run(self) -> None:
        t = self.terminal
        try:
            ticket = await log_in(t, self.game)
            await self._play(ticket)
        except Gone:
            return
        except Away as e:
            mud_log(f"Portal: the game server can't be reached: {e}")
            t.say("\nThe game isn't running just now. Please try again in a few minutes.\n")
            return
        if self.bye is None:
            t.say("\nThe connection to the game has been lost. Please connect again.\n")

    async def _play(self, ticket: str) -> None:
        t = self.terminal
        self._changed.clear()
        hello = p.HelloData(
            client=CLIENT,
            every_prompt=True,
            ticket=ticket,
            width=t.width,
            height=t.height,
            ttype=t.ttype,
            mtts=t.mtts,
        )
        async with self.game.play(t.host, hello) as play:
            await _first_of(self._listen(play), self._type(play), self._inform(play))

    async def _listen(self, play: Play) -> None:
        """Shows what the game says, to its bye"""
        async for message in play.messages():
            match message:
                case p.Bye():
                    self.bye = message
                    if message.text:
                        self.terminal.say(f"{message.text.rstrip('\n')}\n")
                    return
                case p.Error():
                    mud_log(f"Portal: the game couldn't use a message: {message.d.code}: {message.text}")
                case _:
                    self.terminal.show(message)

    async def _type(self, play: Play) -> None:
        """Sends what the player types, until they hang up"""
        while (line := await self.terminal.read_line()) is not None:
            if not await play.send(p.Command(d=p.CommandData(line=line[: p.MAX_LINE]))):
                await asyncio.Event().wait()  # (what came before the end is still being shown)
        raise Gone("hung up")

    async def _inform(self, play: Play) -> None:
        """Tells the game what changes of the terminal"""
        t = self.terminal
        while True:
            await self._changed.wait()
            self._changed.clear()
            await play.send(
                p.ClientInfo(d=p.ClientInfoData(width=t.width, height=t.height, ttype=t.ttype, mtts=t.mtts))
            )
