"""The script commands for immortals, as libs/dbat/src/dg/dg_wizcmd.cpp: so far add_trigger(), which loading uses."""

from __future__ import annotations

from dbat.structs import GameWorld, script_data, trig_data

__all__ = ["add_trigger"]


def add_trigger(g: GameWorld, sc: script_data, t: trig_data, loc: int) -> None:
    """Adds t to sc's triggers at place loc: 0 is first, and a negative place (or one past the end) is last. Gives t
    an id if it has none, and registers it."""
    i = sc.trig_list
    n = loc
    while i is not None and i.next is not None and n != 0:
        n -= 1
        i = i.next
    if not loc:
        t.next = sc.trig_list
        sc.trig_list = t
    elif i is None:
        sc.trig_list = t
    else:
        t.next = i.next
        i.next = t
    sc.types |= t.trigger_type
    if not t.id:
        g.max_trig_id += 1
        t.id = g.max_trig_id
    g.triggers.add(t.id, t)
