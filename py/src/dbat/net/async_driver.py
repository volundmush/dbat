"""The asyncio driver of the main loop (PYTHON_PORT.md §9.2, S1): game_loop.cpp's passes, in
its order, PASSES_PER_SEC a second, on an asyncio event loop, so that what Step 2 adds (a web server, WebSocket
clients, a database) can share the loop with the game. The game's side of each pass is loop/game_loop.py's GameLoop,
and the timing loop/clock.py's PulseClock.

asyncio only says when a socket is ready. Its callback flags the session (or the listener) and pauses that reader;
the tick then reads, accepts and writes synchronously, and arms the reader again.
So no byte is read outside a pass, a client with unread input never makes the loop spin, and the sockets stay plain
descriptors: a copyover's exec hands them across with nothing left in an asyncio buffer.

A client with no socket of the game's (a MessageLink, net/message_link.py) is handed to arrive() by whatever serves it,
and is read and flushed in the pass like any other."""

from __future__ import annotations

import asyncio
import contextlib
import signal
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import cast

from dbat.loop.clock import PulseClock
from dbat.loop.jobs import JobsAtOnce, ThreadJobs
from dbat.net import platform
from dbat.net.connection import accept_waiting, admit
from dbat.net.link import FlushResult, Link, ReadResult
from dbat.net.telnet_link import TelnetLink
from dbat.net.transport import SocketTransport, WatchedSocketTransport
from dbat.net.web_port import GameClosed, WebPort
from dbat.structs import GameWorld
from dbat.util.log import mud_log
lazy from dbat.loop.game_loop import GameLoop
lazy from dbat.net.copyover import dismiss_for_copyover, finish_copyover
lazy from dbat.net.resume import note_resume_rooms, start_resume_clock
lazy from dbat.systems.rent import save_changed_players

__all__ = ["AsyncDriver", "LoopFactory"]

type LoopFactory = Callable[[], asyncio.AbstractEventLoop]

_ANSWER_TIME = 0.01  # the seconds of a pass questions may take (the first is answered however long it takes)
_SHUTDOWN_SIGNALS = (signal.SIGHUP, signal.SIGINT, signal.SIGTERM)


@dataclass(slots=True, eq=False)
class AsyncDriver:
    """Runs loop on an asyncio event loop (loop_factory's, or the standard one) until the game shuts down, or a signal
    asks it to (heard). web, if there is to be a web port, is open for as long, on the event loop it wants."""

    loop: GameLoop
    heard: platform.SignalFlags
    loop_factory: LoopFactory | None = None
    web: WebPort | None = None
    clock: PulseClock = field(default_factory=lambda: PulseClock(time.monotonic()))
    _events: asyncio.AbstractEventLoop | None = None
    _jobs: ThreadJobs | None = None
    _wake: asyncio.Event | None = None  # set when a sleeping driver has something to wake for
    _turning_away: str = ""  # why a client that arrives now is refused, if it is
    _accept: bool = False  # the listener is ready (its reader paused until the next accept)
    _signalled: bool = False  # a signal came since the driver last went to sleep
    _arrivals: deque[tuple[Link, str]] = field(default_factory=lambda: deque[tuple[Link, str]]())  # yet to be admitted
    _questions: deque[tuple[Callable[[GameWorld], object], asyncio.Future[object]]] = field(
        default_factory=lambda: deque[tuple[Callable[[GameWorld], object], asyncio.Future[object]]]()
    )  # yet to be answered (ask())
    _watched: set[int] = field(default_factory=lambda: set())  # the sessions' descriptors the loop watches
    _ready: set[int] = field(default_factory=lambda: set())  # ... those that are readable (their readers paused)

    def run(self) -> None:
        try:
            factory = self.loop_factory if self.web is None else self.web.loop_factory
            asyncio.run(self._main(), loop_factory=factory)
        finally:
            # Closing the event loop put the signals back to their defaults; the shutdown after it wants the game's.
            platform.install_signals(self.heard)

    def arrive(self, link: Link, host: str) -> None:
        """A client has come by something other than the listener (a WebSocket): the next pass admits it. To be called
        on the event loop's thread."""
        if self._turning_away:
            link.refuse(self._turning_away)
            return
        self._arrivals.append((link, host))
        self._wake_up()

    async def ask[T](self, question: Callable[[GameWorld], T]) -> T:
        """(net/web_port.py's GameSide, as arrive() and work() are.)"""
        if self._turning_away:
            raise GameClosed(self._turning_away)
        answer: asyncio.Future[object] = self._loop.create_future()
        self._questions.append((question, answer))
        self._wake_up()
        return cast("T", await answer)

    async def work[T](self, work: Callable[[], T]) -> T:
        assert self._jobs is not None
        return await asyncio.wrap_future(self._jobs.submit(work))

    def _answer(self) -> None:
        """Answers the questions asked, for as long as a pass has for them."""
        until = time.monotonic() + _ANSWER_TIME
        for _ in range(len(self._questions)):
            question, answer = self._questions.popleft()
            if answer.done():  # whoever asked has gone
                continue
            try:
                result = question(self.loop.g)
            except Exception as problem:  # the asker's to deal with
                answer.set_exception(problem)
            else:
                answer.set_result(result)
            if time.monotonic() >= until:
                break
        if self._questions:
            self._wake_up()

    # ---- what the event loop is told ----

    @property
    def _loop(self) -> asyncio.AbstractEventLoop:
        assert self._events is not None
        return self._events

    def _listener(self) -> int | None:
        g = self.loop.g
        return g.listener if isinstance(g.listener, int) and g.listener != platform.no_handle else None

    def _arm_listener(self) -> None:
        listener = self._listener()
        if listener is not None:
            self._loop.add_reader(listener, self._listener_ready)

    def _listener_ready(self) -> None:
        listener = self._listener()
        if listener is not None:
            self._loop.remove_reader(listener)
        self._accept = True
        self._wake_up()

    def _arm(self, fd: int) -> None:
        self._loop.add_reader(fd, self._session_ready, fd)

    def _session_ready(self, fd: int) -> None:
        self._loop.remove_reader(fd)
        self._ready.add(fd)

    def _unwatch(self, fd: int) -> None:
        """A watched session's socket is about to close (after the loop has ended too, at the shutdown)."""
        self._watched.discard(fd)
        self._ready.discard(fd)
        if self._events is not None:
            self._events.remove_reader(fd)

    def _adopt(self) -> None:
        """Every session on a plain socket (new, or brought back by a copyover) is watched from now on."""
        for d in self.loop.g.each_connection():
            link = d.link
            if not isinstance(link, TelnetLink):
                continue
            t = link.transport
            if type(t) is SocketTransport:
                link.transport = WatchedSocketTransport(t.fd, self._unwatch)
                self._watched.add(t.fd)
                self._arm(t.fd)

    def _signal(self, sig: int) -> None:
        """What install_signals()' handlers do, and a sleeping driver woken."""
        heard = self.heard
        if sig == signal.SIGUSR1:
            heard.reread_wizlist = True
        elif sig == signal.SIGUSR2:
            heard.emergency_unban = True
        else:
            heard.shutdown = sig
        self._signalled = True
        self._wake_up()

    def _wake_up(self) -> None:
        if self._wake is not None:
            self._wake.set()

    # ---- the loop ----

    async def _main(self) -> None:
        loop, heard = self.loop, self.heard
        g = loop.g
        self._events = asyncio.get_running_loop()
        self._wake = asyncio.Event()
        self._jobs = g.jobs = ThreadJobs(lambda: None)
        for sig in (*_SHUTDOWN_SIGNALS, signal.SIGUSR1, signal.SIGUSR2):
            self._loop.add_signal_handler(sig, self._signal, sig)
        self._arm_listener()
        self._adopt()
        if self.web is not None:
            self.web.open(self)
        try:
            # The Main Loop. The Big Cheese. The Top Dog. The Head Honcho. The..
            while not g.circle_shutdown:
                # SIGHUP/SIGINT/SIGTERM: leave the loop so the server's shut_down() saves everyone and closes down
                if heard.shutdown:
                    mud_log(f"Received signal {heard.shutdown} (SIGHUP, SIGINT or SIGTERM).  Shutting down...")
                    g.circle_shutdown = 1
                    break

                if not g.descriptors.size():
                    await self._sleep_alone()
                    if heard.shutdown:
                        continue

                # Sleep until the next pulse is due, counting those missed
                delay, missed = self.clock.next(time.monotonic())
                if delay > 0:
                    await asyncio.sleep(delay)
                self._pass(missed)
                if g.copyover_due and not g.circle_shutdown:
                    await self._copyover()
            await self._say_goodbye()
        finally:
            self._jobs.close()
            g.jobs = JobsAtOnce()
            self._stop_watching()

    def _turn_away(self, why: str) -> None:
        """Refuses the clients not admitted yet and the questions not answered, and those that come from now on."""
        self._turning_away = why
        while self._questions:
            answer = self._questions.popleft()[1]
            if not answer.done():
                answer.set_exception(GameClosed(why))
        while self._arrivals:
            self._arrivals.popleft()[0].refuse(why)

    async def _copyover(self) -> None:
        """A copyover is due, and some clients can't come across: they're sent away, then it's done. It doesn't come
        back, unless a signal to shut down came meanwhile, or it was aborted: then the game goes on."""
        g = self.loop.g
        dismiss_for_copyover(g)
        self._turn_away("The game is restarting. Come back in a few seconds.")
        if self.web is not None:
            await self.web.wait_sent()
        if self.heard.shutdown:
            g.copyover_due = False
        else:
            finish_copyover(g)
        start_resume_clock(g)  # it didn't happen: those sent away may come back
        self._turning_away = ""

    async def _say_goodbye(self) -> None:
        """The game is shutting down: the clients that only this loop can reach are closed while it still runs, and told
        why. (Telnet's are closed after it, by the server's shut_down(). Everyone is saved first, as there.)"""
        g = self.loop.g
        remote = [d for d in g.each_connection() if d.link.handle is None]
        if remote:
            save_changed_players(g)
            note_resume_rooms(g)
        for d in remote:
            d.close("restart" if g.circle_reboot else "shutdown")
        self._turn_away("The game is shutting down.")
        if self.web is not None:
            await self.web.close()

    async def _sleep_alone(self) -> None:
        """Nobody is connected: sleep until a client or a signal comes. (Questions are answered in its sleep.)"""
        wake = self._wake
        assert wake is not None
        mud_log("No connections.  Going to sleep.")
        self._signalled = False
        while True:
            wake.clear()
            self._answer()
            if self._accept or self._arrivals or self._signalled:
                break
            await wake.wait()
        if self._signalled:
            mud_log("Waking up to process signal.")
        else:
            mud_log("New connection.  Waking up.")
        self.clock.restart(time.monotonic())

    def _pass(self, missed: int) -> None:
        """One pass, in the C++'s order: new clients, input, commands, output, the pass's end, the pulses, the
        signals."""
        loop = self.loop
        g = loop.g
        self._adopt()
        if self._jobs is not None:
            self._jobs.finish()
        self._answer()

        # A new client waiting is accepted (and read from the next pulse on)
        if self._accept:
            self._accept = False
            accept_waiting(g)
            self._adopt()
            self._arm_listener()
        while self._arrivals:
            admit(g, *self._arrivals.popleft())

        # Process descriptors with input pending (a hang-up or an error is readable, and its read is LOST). A link
        # with no descriptor has what came in itself, if anything did.
        for d in g.each_connection():
            fd = d.link.handle
            if fd is not None:
                if fd not in self._ready:
                    continue
                self._ready.discard(fd)
            if d.read() is ReadResult.LOST:
                d.close()
            elif fd is not None and fd in self._watched:
                self._arm(fd)

        loop.run_commands()

        # Send queued output out to the operating system (ultimately to user). A full socket takes nothing (FULL),
        # and what's left waits for the next pass.
        for d in g.each_connection():
            if d.link.pending:
                flushed = d.flush()
                if flushed is FlushResult.LOST:
                    mud_log("ERROR: Tried to send output to dead socket!")
                elif flushed is FlushResult.SENT:
                    d.has_prompt = True

        loop.finish_sessions()
        # As many pulses as are due: one, or more to make up for time lost asleep or in a long pass
        loop.pulses(PulseClock.owed(missed))
        loop.handle_signals(self.heard)
        loop.finish_pass()  # for deadlock protection

    def _stop_watching(self) -> None:
        """The loop is ending: it watches nothing more (the sockets stay open, for the shutdown to close)."""
        events = self._loop
        listener = self._listener()
        if listener is not None:
            events.remove_reader(listener)
        for fd in list(self._watched):
            events.remove_reader(fd)
        for sig in (*_SHUTDOWN_SIGNALS, signal.SIGUSR1, signal.SIGUSR2):
            with contextlib.suppress(ValueError, RuntimeError):
                events.remove_signal_handler(sig)
        self._events = None
