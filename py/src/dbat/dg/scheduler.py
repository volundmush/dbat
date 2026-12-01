"""Timed events (libs/dbat/src/dg/dg_event.cpp), which the script engine uses for wait: g.scheduler holds them by the
pulse each is due, and runs those due as the pulses come. An event's function returns how many pulses on to run it
again, or 0 to be done.

The order is the C++'s: earliest due first, and of those due at the same pulse, the one scheduled last first (its
queue put a new event before those with the same key). The C++ kept ten lists, by the pulse due modulo ten, and each
pulse ran only its own list's due events; as every pulse is run, and the scripts harness jumps to the earliest due,
that is the same as one heap.
"""

from __future__ import annotations

import heapq
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.util.log import mud_log

if TYPE_CHECKING:
    from dbat.structs import GameWorld

__all__ = ["Event", "EventFunction", "Scheduler"]

type EventFunction = Callable[[GameWorld, object], int]


@dataclass(slots=True, eq=False)
class Event:
    """A function to run at a pulse, with what it is given."""

    func: EventFunction
    data: object
    due: int = 0
    queued: bool = False  # in the queue: not yet run (or run, and queued again), nor cancelled
    ticket: int = 0  # its entry in the heap; an older entry of it is stale


@dataclass(slots=True)
class Scheduler:
    _heap: list[tuple[int, int, Event]] = field(default_factory=lambda: [])  # (due, -ticket, event)
    _tickets: int = 0
    _queued: int = 0

    def clear(self) -> None:
        """No events at all (as the game starts)."""
        self._heap.clear()
        self._queued = 0

    def schedule(self, g: GameWorld, func: EventFunction, data: object, when: int) -> Event:
        """An event to run func(g, data) when pulses from now (at least one)."""
        ev = Event(func, data)
        self._enqueue(ev, g.pulse + max(when, 1))
        return ev

    def cancel(self, ev: Event | None) -> None:
        """ev taken out of the queue (logged, as the C++ did, if there is none, or it isn't queued)."""
        if ev is None:
            mud_log("SYSERR:  Attempted to cancel a NULL event")
            return
        if not ev.queued:
            mud_log("SYSERR:  Attempted to cancel a non-NULL unqueued event, freeing anyway")
            return
        ev.queued = False  # its entry is left in the heap, stale
        self._queued -= 1

    def time_left(self, g: GameWorld, ev: Event) -> int:
        """Pulses until ev, which is queued, is due."""
        assert ev.queued
        return ev.due - g.pulse

    def empty(self) -> bool:
        return self._queued == 0

    def next_due(self) -> int | None:
        """The pulse the earliest event is due at, None if there's none."""
        self._drop_stale()
        return self._heap[0][0] if self._heap else None

    def process(self, g: GameWorld) -> None:
        """Runs the events due by this pulse, queueing again those that ask to be."""
        while (due := self.next_due()) is not None and due <= g.pulse:
            _, _, ev = heapq.heappop(self._heap)
            ev.queued = False  # so what it runs can tell it isn't queued
            self._queued -= 1
            again = ev.func(g, ev.data)
            if again > 0:
                self._enqueue(ev, g.pulse + again)

    def _enqueue(self, ev: Event, due: int) -> None:
        self._tickets += 1
        ev.due, ev.ticket, ev.queued = due, self._tickets, True
        self._queued += 1
        heapq.heappush(self._heap, (due, -self._tickets, ev))

    def _drop_stale(self) -> None:
        heap = self._heap
        while heap and (not heap[0][2].queued or heap[0][2].ticket != -heap[0][1]):
            heapq.heappop(heap)
