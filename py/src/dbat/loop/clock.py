"""The pulse clock (game_loop.cpp's timing): when the next pulse is due, and how many are owed after a pass that ran
long or a sleep. It knows no sockets and sleeps itself never: the driver (net/poll_driver.py, or an asyncio one) gives
it the time and waits as long as it says, so any driver keeps the C++'s rhythm."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import OPT_USEC, PASSES_PER_SEC
from dbat.util.log import mud_log

__all__ = ["PULSE_TIME", "PulseClock"]

PULSE_TIME = OPT_USEC / 1_000_000  # one pass of the game loop, in seconds
MOST_OWED = 30 * PASSES_PER_SEC  # more pulses than 30 seconds' are not made up


@dataclass(slots=True)
class PulseClock:
    due_at: float  # when the last pulse was due, by the driver's monotonic clock

    def restart(self, now: float) -> None:
        """After a sleep with no connections: time starts again from now, owing nothing."""
        self.due_at = now

    def next(self, now: float) -> tuple[float, int]:
        """How long to wait for the next pulse (from now; 0 or less: none), and how many pulses were missed since the
        last, whole ones only (what's left of a pulse carries over)."""
        process_time = max(now - self.due_at, 0.0)
        missed = int(process_time // PULSE_TIME)
        process_time %= PULSE_TIME
        self.due_at = now - process_time + PULSE_TIME
        return self.due_at - now, missed

    @staticmethod
    def owed(missed: int) -> int:
        """The pulses to run now: this one and those missed, at least one and at most 30 seconds' worth."""
        pulses = missed + 1
        if pulses <= 0:
            mud_log("SYSERR: **BAD** MISSED_PULSES NONPOSITIVE ({:d}), TIME GOING BACKWARDS!!", pulses)
            pulses = 1
        if pulses > MOST_OWED:
            mud_log("SYSERR: Missed {:d} seconds worth of pulses.", pulses // PASSES_PER_SEC)
            pulses = MOST_OWED
        return pulses
