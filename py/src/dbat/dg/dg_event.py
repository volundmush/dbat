"""The event queue, as libs/dbat/src/dg/dg_event.cpp: so far making it, empty. (Events, and the waits that use them,
come with the script engine, P4b.)"""

from __future__ import annotations

from dbat.structs import GameWorld, queue

__all__ = ["event_init", "queue_empty"]


def event_init(g: GameWorld) -> None:
    g.event_q = queue()


def queue_empty(g: GameWorld) -> bool:
    q = g.event_q
    return q is None or all(h is None for h in q.head)
