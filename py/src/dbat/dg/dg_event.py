"""The event queue, as libs/dbat/src/dg/dg_event.cpp (with its queue.c): events due at a pulse, which the script engine
uses for wait. An event's function returns how many pulses on to run again, or 0 to be done.

The queue is ten lists, by the key (the pulse due) modulo ten, each in key order; the head of the list for the current
pulse is what is due.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from dbat.structs import GameWorld, event, q_element, queue
from dbat.util.log import mud_log

__all__ = [
    "EVENTFUNC",
    "event_cancel",
    "event_create",
    "event_init",
    "event_process",
    "event_time",
    "queue_empty",
]

NUM_EVENT_QUEUES = 10
LONG_MAX = (1 << 63) - 1

# EVENTFUNC(name): long name(GameWorld *g, void *event_obj)
type EVENTFUNC = Callable[[GameWorld, object], int]


def event_init(g: GameWorld) -> None:
    """Initializes the event queue."""
    g.event_q = queue()


def queue_empty(g: GameWorld) -> bool:
    q = g.event_q
    return q is None or all(h is None for h in q.head)


def event_create(g: GameWorld, func: EVENTFUNC, event_obj: object, free_obj: Callable[[object], None] | None,
                 when: int) -> event:  # fmt: skip
    """Creates an event due when pulses from now (at least one) and returns it."""
    when = max(when, 1)  # make sure its in the future
    new_event = event(func=func, event_obj=event_obj, free_obj=free_obj)
    assert g.event_q is not None
    new_event.q_el = _queue_enq(g.event_q, new_event, when + g.pulse)
    return new_event


def event_cancel(g: GameWorld, ev: event | None) -> None:
    """Removes the event from the system."""
    if ev is None:
        mud_log("SYSERR:  Attempted to cancel a NULL event")
        return
    if ev.q_el is None:
        mud_log("SYSERR:  Attempted to cancel a non-NULL unqueued event, freeing anyway")
    else:
        assert g.event_q is not None
        _queue_deq(g.event_q, ev.q_el)
    if ev.event_obj is not None and ev.free_obj is not None:
        ev.free_obj(ev.event_obj)  # type: ignore[operator]


def event_process(g: GameWorld) -> None:
    """Processes any events whose time has come."""
    q = g.event_q
    assert q is not None
    while g.pulse >= _queue_key(g, q):
        the_event = _queue_head(g, q)
        if not isinstance(the_event, event):
            mud_log("SYSERR: Attempt to get a NULL event")
            return
        # Set the_event->q_el to NULL so that any functions called beneath event_process can tell if they're being
        # called beneath the actual event function.
        the_event.q_el = None
        # call event func, reenqueue event if retval > 0
        func = cast(EVENTFUNC, the_event.func)
        new_time = func(g, the_event.event_obj)
        if new_time > 0:
            the_event.q_el = _queue_enq(q, the_event, new_time + g.pulse)


def event_time(g: GameWorld, ev: event) -> int:
    """The time remaining before the event."""
    assert ev.q_el is not None
    return ev.q_el.key - g.pulse


def _queue_enq(q: queue, data: object, key: int) -> q_element:
    """Adds data into the priority queue q with key."""
    qe = q_element(data=data, key=key)
    bucket = key % NUM_EVENT_QUEUES  # which queue does this go in
    if q.head[bucket] is None:  # queue is empty
        q.head[bucket] = qe
        q.tail[bucket] = qe
        return qe
    i = q.tail[bucket]
    while i is not None:
        if i.key < key:  # found insertion point
            if i is q.tail[bucket]:
                q.tail[bucket] = qe
            else:
                assert i.next is not None
                qe.next = i.next
                i.next.prev = qe
            qe.prev = i
            i.next = qe
            break
        i = i.prev
    if i is None:  # insertion point is front of list
        qe.next = q.head[bucket]
        q.head[bucket] = qe
        assert qe.next is not None
        qe.next.prev = qe
    return qe


def _queue_deq(q: queue, qe: q_element) -> None:
    """Removes queue element qe from the priority queue q."""
    i = qe.key % NUM_EVENT_QUEUES
    if qe.prev is None:
        q.head[i] = qe.next
    else:
        qe.prev.next = qe.next
    if qe.next is None:
        q.tail[i] = qe.prev
    else:
        qe.next.prev = qe.prev


def _queue_head(g: GameWorld, q: queue) -> object | None:
    """Removes and returns the data of the first element of the queue for the current pulse."""
    i = g.pulse % NUM_EVENT_QUEUES
    head = q.head[i]
    if head is None:
        return None
    data = head.data
    _queue_deq(q, head)
    return data


def _queue_key(g: GameWorld, q: queue) -> int:
    """The key of the head element of the current pulse's queue; the largest long if it is empty."""
    head = q.head[g.pulse % NUM_EVENT_QUEUES]
    return head.key if head is not None else LONG_MAX
