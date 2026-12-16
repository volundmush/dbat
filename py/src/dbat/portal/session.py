"""One player's time at the Portal: logging in (login.py), then the game (game.py), whose messages the terminal shows,
and which has what they type. When the game goes away, for a restart or a crash, the player stays: the session is taken
up again (net/resume.py) as soon as the game is back, and the commands typed meanwhile are sent then."""

from __future__ import annotations

import asyncio
import random
import time
from collections import deque
from collections.abc import Coroutine
from typing import Any

from dbat.net import protocol as p
from dbat.portal.game import Away, Game, Play, Refusal
from dbat.portal.login import Gone, log_in
from dbat.portal.telnet import Terminal
from dbat.util.log import mud_log

__all__ = ["CLIENT", "MAX_HELD", "PlayerSession"]

CLIENT = "dbat.portal"
MAX_HELD = 20  # the commands that wait for the game to be back
RETRY = (1.0, 2.0)  # the seconds between tries: at random within these, so that not all players come at once
REMIND = 60.0  # the seconds between words to a player who waits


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
    def __init__(self, terminal: Terminal, game: Game, hold_time: float) -> None:
        self.terminal = terminal
        self.game = game
        self.hold_time = hold_time  # the seconds the player is kept while the game is away
        self._changed = asyncio.Event()  # the terminal has said more of itself
        terminal.on_change = self._changed.set
        self._start_over()

    def _start_over(self) -> None:
        """(For each login)"""
        self._again = False  # it ended, and the player is to log in again
        self._token: str | None = None  # what takes the session up again
        self._last = 0  # the id of the game's last message
        self._mode: p.InputMode = "menu"  # what the last line asked for was
        self._play: Play | None = None  # where lines typed go; None: they wait
        self._held: deque[str] = deque()
        self._may_wait = True
        # this connection's
        self._welcomed = False
        self._bye: p.Bye | None = None

    async def run(self) -> None:
        try:
            while True:
                try:
                    ticket = await log_in(self.terminal, self.game)
                except Away as e:
                    self.game.note_away(str(e))
                    await _first_of(self._wait_for_game(), self._pass_over_typing())
                    continue
                self._start_over()
                await _first_of(self._follow(ticket), self._type())
                if not self._again:
                    return
        except Gone:
            return

    # ---- with no session to take up ----

    async def _wait_for_game(self) -> None:
        """Until it answers. Gone, if it's away too long."""
        t = self.terminal
        t.say("\nThe game isn't running just now. Stay here, and you can log in as soon as it's back.\n")
        wait = _Wait(self.hold_time)
        while await wait.more(t):
            try:
                await self.game.greeting(t.host)
            except Away:
                continue
            except Refusal:
                pass
            return
        raise Gone("the game is away")

    async def _pass_over_typing(self) -> None:
        while await self.terminal.read_line() is not None:
            self.terminal.say("The game isn't back yet.\n")
        raise Gone("hung up")

    # ---- the game ----

    def _hello(self, ticket: str | None) -> p.HelloData:
        t = self.terminal
        self._changed.clear()
        return p.HelloData(
            client=CLIENT,
            every_prompt=True,
            ticket=ticket,
            resume=None if self._token is None else p.ResumeData(token=self._token, last=self._last),
            width=t.width,
            height=t.height,
            ttype=t.ttype,
            mtts=t.mtts,
        )

    async def _follow(self, ticket: str) -> None:
        """The session, over one connection after another, to its end."""
        t = self.terminal
        hello = self._hello(ticket)
        wait: _Wait | None = None  # while the game is away
        while True:
            self._welcomed, self._bye = False, None
            why = "the connection was lost"
            try:
                async with self.game.play(t.host, hello) as play:
                    await _first_of(self._listen(play), self._inform(play))
            except Away as e:
                why = str(e)
            finally:
                self._play = None
            if self._bye is not None and not self._bye.d.resume:
                # (a session that couldn't be taken up again: there's nothing for it but to log in)
                self._again = wait is not None and not self._welcomed
                if self._bye.d.reason in ("restart", "shutdown"):
                    t.say("\nThe game has closed. Please try again later.\n")
                return
            self.game.note_away(self._bye.d.reason if self._bye is not None else why)
            if self._token is None:  # it never began
                t.say("\nThe game has just gone away. You'll have to log in again.\n")
                self._again = True
                return
            if wait is None or self._welcomed:
                wait = _Wait(self.hold_time)
                self._may_wait = self._mode == "command"
                t.say("\nThe world shimmers... You are still connected, and will be back in it when it settles.\n")
            if not await wait.more(t):
                return
            hello = self._hello(None)

    async def _listen(self, play: Play) -> None:
        """Shows what the game says, to its bye"""
        t = self.terminal
        resuming = self._token is not None
        async for message in play.messages():
            self._last = message.id
            match message:
                case p.Bye():
                    self._bye = message
                    if message.text:
                        t.say(f"{message.text.rstrip('\n')}\n")
                    return
                case p.Error():
                    mud_log(f"Portal: the game couldn't use a message: {message.d.code}: {message.text}")
                    continue
                case p.Welcome():
                    self._welcomed = True
                    self._token = message.d.resume
                    self.game.note_there()
                case p.Input():
                    self._mode = message.d.mode
                    if self._play is None:
                        if resuming and self._mode != "command":  # they were commands for the game
                            self._held.clear()
                        await self._send_held(play)
                case _:
                    pass
            t.show(message)

    async def _inform(self, play: Play) -> None:
        """Tells the game what changes of the terminal"""
        t = self.terminal
        while True:
            await self._changed.wait()
            self._changed.clear()
            about = p.ClientInfoData(width=t.width, height=t.height, ttype=t.ttype, mtts=t.mtts)
            await play.send(p.ClientInfo(d=about))

    # ---- what's typed ----

    async def _send_held(self, play: Play) -> None:
        """What has waited, in order; then lines go as they're typed."""
        while self._held:
            if not await play.send(p.Command(d=p.CommandData(line=self._held[0]))):
                return
            self._held.popleft()
        self._play = play

    async def _type(self) -> None:
        """Sends what the player types, or has it wait, until they hang up. (A line the game was sent as it went isn't
        sent again: it may have been done.)"""
        while (line := await self.terminal.read_line()) is not None:
            line = line[: p.MAX_LINE]
            play = self._play
            if play is not None:
                if await play.send(p.Command(d=p.CommandData(line=line))):
                    continue
                if self._play is play:  # it has ended, which _follow() is about to see
                    self._play = None
                    self._may_wait = self._mode == "command"
            if not self._may_wait:
                self.terminal.say("The game isn't back yet.\n")
            elif len(self._held) >= MAX_HELD:
                self.terminal.say(f"Only {MAX_HELD} commands can wait for the game to be back: that one won't.\n")
            else:
                self._held.append(line)
        raise Gone("hung up")


class _Wait:
    """One player's wait for the game, up to hold_time seconds."""

    def __init__(self, hold_time: float) -> None:
        now = time.monotonic()
        self.until = now + hold_time
        self.remind = now + REMIND

    async def more(self, terminal: Terminal) -> bool:
        """Waits before another try: False, the player told, if it has been too long."""
        now = time.monotonic()
        if now >= self.until:
            terminal.say("\nThe game isn't coming back soon. Please try again later.\n")
            return False
        if now >= self.remind:
            self.remind = now + REMIND
            terminal.say("\nThe game isn't back yet. You are still connected.\n")
        await asyncio.sleep(min(random.uniform(*RETRY), self.until - now))
        return True
