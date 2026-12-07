"""The synchronous driver of the main loop (game_loop.cpp's game_loop(), its sockets and time): one poll a pulse,
PASSES_PER_SEC pulses a second ([DECIDED] for Step 1, PYTHON_PORT.md), sleeping when nobody is connected. The game's
side of each pass is loop/game_loop.py's GameLoop, and the timing loop/clock.py's PulseClock; this is the poll around
them, in the C++'s order: the poll, new clients, hung-up ones, input, commands, output, the pass's end, the pulses, the
signals."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from dbat.loop.clock import PulseClock
from dbat.net import platform
from dbat.net.connection import accept_waiting
from dbat.net.input import ReadResult
from dbat.net.output import FlushResult
from dbat.util.log import mud_log
lazy from dbat.loop.game_loop import GameLoop

__all__ = ["PollDriver"]


@dataclass(slots=True, eq=False)
class PollDriver:
    """Runs loop until the game shuts down, or a signal asks it to (heard)."""

    loop: GameLoop
    heard: platform.signal_flags
    clock: PulseClock = field(default_factory=lambda: PulseClock(time.monotonic()))

    def _listener(self) -> int:
        g = self.loop.g
        return g.listener if isinstance(g.listener, int) else platform.no_handle

    def _sleep_alone(self) -> None:
        """Nobody is connected: sleep until a client or a signal comes."""
        alone = platform.poll_set()
        alone.add(self._listener(), False)
        platform.drain_wakeup()
        alone.add(platform.wakeup_handle(), False)  # a signal, which the C++'s poll() woke for
        mud_log("No connections.  Going to sleep.")
        outcome = alone.wait(-1)
        if outcome == "interrupted" or (outcome == "ready" and alone.at(1).readable):
            platform.drain_wakeup()
            mud_log("Waking up to process signal.")
        elif outcome == "failed":
            platform.report_error("SYSERR: poll coma")
        else:
            mud_log("New connection.  Waking up.")
        self.clock.restart(time.monotonic())

    def _poll(self, polled: platform.poll_set) -> bool:
        """Polls (without blocking) for new clients, input, output and hangups, each session told what its transport
        is ready for; False if the poll failed."""
        g = self.loop.g
        polled.clear()
        polled.add(self._listener(), False)
        sessions = list(g.each_connection())
        for d in sessions:
            handle = d.transport.handle
            polled.add(handle if handle is not None else platform.no_handle, True)
        while (waited := polled.wait(0)) != "ready":
            if waited == "failed":  # a signal arriving here is no reason to stop
                platform.report_error("SYSERR: poll")
                return False
        for i, d in enumerate(sessions, 1):
            d.ready = polled.at(i)
        return True

    def run(self) -> None:
        loop, heard = self.loop, self.heard
        g = loop.g
        polled = platform.poll_set()  # [0] is the listener, then one per session, in list order

        # The Main Loop. The Big Cheese. The Top Dog. The Head Honcho. The..
        while not g.circle_shutdown:
            # SIGHUP/SIGINT/SIGTERM: leave the loop so the server's shut_down() saves everyone and closes down properly
            if heard.shutdown:
                mud_log("Received signal {:d} (SIGHUP, SIGINT or SIGTERM).  Shutting down...", heard.shutdown)
                g.circle_shutdown = 1
                break

            if not g.descriptors.size():
                self._sleep_alone()
                if heard.shutdown:
                    continue

            # Sleep until the next pulse is due (through any signals), counting those missed
            delay, missed = self.clock.next(time.monotonic())
            if delay > 0:
                time.sleep(delay)

            if not self._poll(polled):
                return

            # New clients waiting are accepted (and polled from the next pulse on)
            if polled.at(0).readable:
                accept_waiting(g)

            # Kick out sockets in an error state, and hung-up ones with nothing left to read
            for d in g.each_connection():
                r = d.ready
                if isinstance(r, platform.readiness) and (r.failed or (r.hung_up and not r.readable)):
                    d.ready = platform.readiness()
                    d.close()

            # Process descriptors with input pending
            for d in g.each_connection():
                r = d.ready
                if isinstance(r, platform.readiness) and r.readable and d.read() is ReadResult.LOST:
                    d.close()

            loop.run_commands()

            # Send queued output out to the operating system (ultimately to user).
            for d in g.each_connection():
                r = d.ready
                if d.output.text and isinstance(r, platform.readiness) and r.writable:
                    if d.flush() is FlushResult.LOST:
                        mud_log("ERROR: Tried to send output to dead socket!")
                    else:
                        d.has_prompt = True

            loop.finish_sessions()
            # As many pulses as are due: one, or more to make up for time lost asleep or in a long pass
            loop.pulses(PulseClock.owed(missed))
            loop.handle_signals(heard)
            loop.finish_pass()  # for deadlock protection
