"""TriggerPrototype and Trigger (PYTHON_PORT.md §8.9): spawn() makes an instance sharing the prototype's script, which
counts it; an instance's vnum is its prototype's; and trigedit's copy quirk (instances_of)."""

from __future__ import annotations

import io
import sys

from dbat.dg.program import lex
from dbat.dg.scripts import extract_trigger
from dbat.dg.triggers import Trigger, TriggerPrototype
from dbat.entities.game_world import game_world_create
from dbat.util.log import set_logfile
from dbat.vnum import trig_vnum


def _proto(vnum: int, name: str) -> TriggerPrototype:
    proto = TriggerPrototype(vnum=trig_vnum(vnum), name=name, trigger_type=4, narg=100, arglist="hello")
    proto.program = lex("say hi", "* Empty script")
    return proto


def test_spawn() -> None:
    proto = _proto(300, "greeter")
    trig = proto.spawn()
    assert isinstance(trig, Trigger) and trig.prototype is proto
    assert (trig.name, trig.trigger_type, trig.narg, trig.arglist) == ("greeter", 4, 100, "hello")
    assert trig.program is proto.program  # shared, never changed in place
    assert trig.vnum() == trig_vnum(300) and proto.number == 1
    assert trig.var_list is not proto.spawn().var_list and proto.number == 2


def test_extract_uncounts() -> None:
    g = game_world_create()
    proto = _proto(300, "greeter")
    g.trigger_prototypes.insert(proto.vnum, proto)
    trig = proto.spawn()
    trig.id = 1
    g.triggers.add(trig.id, trig)
    extract_trigger(g, trig)
    assert proto.number == 0 and g.triggers.find(1) is None


def test_unnamed() -> None:
    log = io.StringIO()
    set_logfile(log)
    try:
        proto = _proto(300, "")
        assert proto.spawn().name == "unnamed trigger"
    finally:
        set_logfile(sys.stderr)
    assert "Trigger with no name! (300)" in log.getvalue()


def test_trigedit_copy_quirk() -> None:
    # trigedit: trigger 301 edited from a copy of 300, then saved, spawns instances counted as 300's
    mine, other = _proto(301, "mine"), _proto(300, "other")
    draft = Trigger()
    draft.copy_from(other)
    assert draft.prototype is other
    mine.copy_from(draft)
    assert mine.instances_of is other and mine.counted_as() is other
    trig = mine.spawn()
    assert trig.prototype is other and trig.vnum() == trig_vnum(300)
    assert mine.number == 1 and other.number == 0  # counted up on the prototype spawned from (as the C++)
    # saved again from its own copy, it is itself once more
    draft2 = Trigger(prototype=mine, name="mine")
    mine.copy_from(draft2)
    assert mine.instances_of is None and mine.spawn().prototype is mine
