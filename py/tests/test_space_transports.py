"""The galactic transports on space's tiles: the Falcon's controller, board and depart scripts (copies of triggers 3900,
3902 and 3903 in 39.trg, their rooms and objects the fixture's, without their comments, the announcements shortened)
rewritten as the migration rewrites them, space's rooms now tiles of a small Area, and played: the ship leaves on the
hour, flies its route's tiles and lands at its port; its window shows the tile it's on; boarding is refused in space
and allowed at a port; leaving it works at a port and is refused in flight."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import cast

import pytest
from pydantic import BaseModel

from dbat.consts import PASSES_PER_SEC, TRIG_NEW, AdminLevel, Direction, RoomFlag, ScriptType, Sector
from dbat.dg.interpreter import run
from dbat.dg.triggers import TriggerPrototype
from dbat.dg.uids import Uid
from dbat.entities import Character, Object
from dbat.entities.areas import Area, Coordinates, Shape, wake_tiles
from dbat.entities.location import GridKind, GridRef
from dbat.harness import th
from dbat.migrate.rewrite import rewrite
from dbat.storage.content_json import TriggerPrototypeFile, read_trigger
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum, room_vnum, trig_vnum, zone_vnum

C = Coordinates
SHIP, TICKET, WINDOW = 334, 322, 336  # (the fixture's vehicle, a thing, its window)
EARTH, NAMEK, HUB = 409, 11627, 16600  # the ports (in 39.trg 408, 11626 and 16300)
EARTH_ORBIT, NAMEK_ORBIT = 50, 54  # Low Orbits: rooms flagged SPACE, as in the game
INSIDE = 410  # the ship's first room, where you leave it (with 411, 412, 80 and 9; in 39.trg 3900 to 3904)
# space's rooms the controller names, in the order it names them: tiles 0:0:0 to 16:0:0 of Area 9 now
SPACE_ROOMS = (35780, 35751, 35687, 40475, 42899, 42923, 42956, 42975, 37686, 33286, 33336, 33365, 35385, 37385, 39014,
               40182, 33385)  # fmt: skip
MOVED = {n: f"{GridRef(GridKind.AREA, 9)}:{C(i, 0, 0)}" for i, n in enumerate(SPACE_ROOMS)}
ROUTE_1 = [MOVED[n] for n in (35780, 35751, 35687, 40475)]

_CONTROLLER = """\
if (!%falconlocation%)
  set falconlocation Earth
  global falconlocation
end
set firstplanetname Earth
set firstplanetport 409
set firstplanetorbit 50
set secondplanetname Namek
set secondplanetport 11627
set secondplanetorbit 54
set thirdplanetname SpaceHub
set thirdplanetport 16600
set thirdplanetorbit 33385
set room1 410
set room2 411
set room3 412
set room4 80
set room5 9
set shipname Falcon
set route1s1 35780
set route1s2 35751
set route1s3 35687
set route1s4 40475
set route2s1 42899
set route2s2 42923
set route2s3 42956
set route2s4 42975
set route3s1 37686
set route3s2 33286
set route3s3 33336
set route3s4 33365
set route4s1 35385
set route4s2 37385
set route4s3 39014
set route4s4 40182
if ({leg1})
  if (%self.room.vnum% == %firstplanetport%)
    set falconlocation %firstplanetname%
    global falconlocation
    %echo% Speakers buzz:  "Public Transport ship %self.shortdesc% is preparing to depart for %secondplanetname%."
    wait 30s
    %echo% Speakers buzz:  "Public Transport ship %self.shortdesc% departing for %secondplanetname% in ten seconds."
    wait 10s
    %echo% %self.shortdesc%'s engines blaze into life as it blasts into low orbit.
    %at% %room1% %echo% The %shipname% lurches as it takes off, on its way to %secondplanetname%.
    %at% %room2% %echo% The %shipname% lurches as it takes off, on its way to %secondplanetname%.
    %at% %room3% %echo% The %shipname% lurches as it takes off, on its way to %secondplanetname%.
    %at% %room4% %echo% The %shipname% lurches as it takes off, on its way to %secondplanetname%.
    %at% %room5% %echo% The %shipname% lurches as it takes off, on its way to %secondplanetname%.
    ogoto %firstplanetorbit%
    set falconlocation Departing from %firstplanetname%
    global falconlocation
    wait 10s
    %echo% %self.shortdesc%'s engines flare as it bursts into space.
    ogoto %route1s1%
    wait 1
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    set falconlocation In transit to %secondplanetname%
    global falconlocation
    wait 20s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %route1s2%
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 20s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %route1s3%
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 30s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %route1s4%
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 30s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %secondplanetorbit%
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    set falconlocation Landing on %secondplanetname%
    global falconlocation
    wait 5s
    %echo% %self.shortdesc% breaks orbit and begins descending to the planet.
    wait 10s
    %echo% %self.shortdesc% descends into the atmosphere of planet %secondplanetname%.
    %at% %room1% %echo% The %shipname% lurches as it lands on %secondplanetname%.
    %at% %room2% %echo% The %shipname% lurches as it lands on %secondplanetname%.
    %at% %room3% %echo% The %shipname% lurches as it lands on %secondplanetname%.
    %at% %room4% %echo% The %shipname% lurches as it lands on %secondplanetname%.
    %at% %room5% %echo% The %shipname% lurches as it lands on %secondplanetname%.
    ogoto %secondplanetport%
    wait 1
    set falconlocation %secondplanetname%
    global falconlocation
    %echo% %self.shortdesc% descends through the atmosphere and lands.
  end
end
if ({leg2})
  if (%self.room.vnum% == %secondplanetport%)
    set falconlocation %secondplanetname%
    global falconlocation
    %echo% Speakers buzz:  "Public Transport ship %self.shortdesc% is preparing to depart for %thirdplanetname%."
    wait 30s
    %echo% Speakers buzz:  "Public Transport ship %self.shortdesc% departing for %thirdplanetname% in ten seconds."
    wait 10s
    %echo% %self.shortdesc%'s engines blaze into life as it blasts into low orbit.
    %at% %room1% %echo% The %shipname% lurches as it takes off on its way to %thirdplanetname%.
    %at% %room2% %echo% The %shipname% lurches as it takes off on its way to %thirdplanetname%.
    %at% %room3% %echo% The %shipname% lurches as it takes off on its way to %thirdplanetname%.
    %at% %room4% %echo% The %shipname% lurches as it takes off on its way to %thirdplanetname%.
    %at% %room5% %echo% The %shipname% lurches as it takes off on its way to %thirdplanetname%.
    ogoto %secondplanetorbit%
    set falconlocation Departing from %secondplanetname%
    global falconlocation
    wait 1
    %echo% %shipname% enters orbit from the surface below.
    wait 10s
    %echo% %self.shortdesc%'s engines flare as it bursts into space.
    ogoto %route1s1%
    wait 1
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 20s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %route2s2%
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 20s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %route2s3%
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 30s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %route2s4%
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 30s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %thirdplanetorbit%
    set falconlocation Landing on %thirdplanetname%
    global falconlocation
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 5s
    %echo% %self.shortdesc% breaks orbit and begins descending to the planet.
    wait 10s
    %echo% %self.shortdesc% descends into the atmosphere of planet %thirdplanetname%.
    %at% %room1% %echo% The %shipname% lurches as it lands on %thirdplanetname%.
    %at% %room2% %echo% The %shipname% lurches as it lands on %thirdplanetname%.
    %at% %room3% %echo% The %shipname% lurches as it lands on %thirdplanetname%.
    %at% %room4% %echo% The %shipname% lurches as it lands on %thirdplanetname%.
    %at% %room5% %echo% The %shipname% lurches as it lands on %thirdplanetname%.
    ogoto %thirdplanetport%
    wait 1
    set falconlocation %thirdplanetname%
    global falconlocation
    %echo% %self.shortdesc% descends through the atmosphere and lands.
  end
end
if ({leg3})
  if (%self.room.vnum% == %thirdplanetport%)
    set falconlocation %thirdplanetname%
    global falconlocation
    %echo% Speakers buzz:  "Public Transport ship %self.shortdesc% is preparing to depart for %firstplanetname%."
    wait 30s
    %echo% Speakers buzz:  "Public Transport ship %self.shortdesc% departing for %firstplanetname% in ten seconds."
    wait 10s
    %echo% %self.shortdesc%'s engines blaze into life as it blasts into low orbit.
    %at% %room1% %echo% The %shipname% lurches as it takes off on its way to %firstplanetname%.
    %at% %room2% %echo% The %shipname% lurches as it takes off on its way to %firstplanetname%.
    %at% %room3% %echo% The %shipname% lurches as it takes off on its way to %firstplanetname%.
    %at% %room4% %echo% The %shipname% lurches as it takes off on its way to %firstplanetname%.
    %at% %room5% %echo% The %shipname% lurches as it takes off on its way to %firstplanetname%.
    ogoto %thirdplanetorbit%
    set falconlocation Departing from %fourthplanetname%
    global falconlocation
    wait 10s
    %echo% %self.shortdesc%'s engines flare as it bursts into space.
    ogoto %route4s1%
    wait 1
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    set falconlocation In transit to %firstplanetname%
    global falconlocation
    wait 30s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %route4s2%
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 30s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %route4s3%
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting
    wait 30s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %route4s4%
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 30s
    %echo% %self.shortdesc%'s engines flare as it suddenly bursts to top speed, leaving the area.
    ogoto %firstplanetorbit%
    set falconlocation Landing on %firstplanetname%
    global falconlocation
    %echo% %self.shortdesc% slows down briefly as it enters the area, adjusting course.
    wait 5s
    %echo% %self.shortdesc% breaks orbit and begins descending to the planet.
    wait 10s
    %echo% %self.shortdesc% descends into the atmosphere of planet %firstplanetname%.
    %at% %room1% %echo% The %shipname% lurches as it lands on %firstplanetname%.
    %at% %room2% %echo% The %shipname% lurches as it lands on %firstplanetname%.
    %at% %room3% %echo% The %shipname% lurches as it lands on %firstplanetname%.
    %at% %room4% %echo% The %shipname% lurches as it lands on %firstplanetname%.
    %at% %room5% %echo% The %shipname% lurches as it lands on %firstplanetname%.
    ogoto %firstplanetport%
    wait 1
    set falconlocation %firstplanetname%
    global falconlocation
    %echo% %self.shortdesc% descends through the atmosphere and lands.
  end
end
"""


def _hours(first: int) -> str:
    """A leg's hours, every third from the first, as the script tests them."""
    return " || ".join(f"%time.hour% == {(first + 3 * k) % 24}" for k in range(8))


CONTROLLER = _CONTROLLER.format(leg1=_hours(0), leg2=_hours(2), leg3=_hours(4))
BOARD = """\
if (%self.vnum% == 334)
  set shipname Falcon
  set shipinside 410
  if (%self.room.vnum% >= 20000)
    set failure while the ship is in space!
  else
    set failure Pass
  end
  if (!%actor.inventory(322)%)
    set failure without a ticket!
  end
end
if (%failure% == Pass)
  %echoaround% %actor% @R%actor.name% holds a ticket to a scanner on the %shipname%@R, then boards.@n
  %send% %actor% @RYou hold your ticket to a scanner on the %shipname%@R, then board.@n
  %teleport% %actor% %shipinside%
  wait 1
  %force% %actor% look
  %echoaround% %actor% @R%actor.name% boards the %shipname%@R.@n
  %purge% %actor.inventory(322)%
else
  %echoaround% %actor% @R%actor.name% tries to board the %shipname% but is rejected with an error beep.@n
  %send% %actor% @RYou cannot board the %shipname%@R %failure%!@n
end
"""
DEPART = """\
if (%self.vnum% == 410)
  if (%findobj.409(334)%)
    set departroom 409
  elseif (%findobj.11627(334)%)
    set departroom 11627
  elseif (%findobj.16600(334)%)
set departroom 16600
  else
    set departroom fail
  end
  set shipname Falcon
end
if (%departroom% != fail)
  %echoaround% %actor% %actor.name% departs from the %shipname%.
  %teleport% %actor% %departroom%
  wait 1
  %force% %actor% look
  wait 1
  %send% %actor% You depart the %shipname%.
  %echoaround% %actor% %actor.name% departs from the %shipname% and arrives here.
else
  %send% %actor% You cannot depart the %shipname% while in flight!  Are you crazy!?
  %echoaround% %actor.name% The hatch refuses to open for %actor.name%.
end
"""


def _files() -> list[TriggerPrototypeFile]:
    return [
        TriggerPrototypeFile(number=3900, name="Falcon Ship Controller", attach="object", types=["random"], narg=100,
                             argument="swipe", script=CONTROLLER),
        TriggerPrototypeFile(number=3902, name="Falcon Board Script", attach="object", types=["global", "command"],
                             narg=100, argument="boardfalcon", script=BOARD),
        TriggerPrototypeFile(number=3903, name="Depart script", attach="room", types=["command"], narg=100,
                             argument="depart", script=DEPART),
    ]  # fmt: skip


def _rewritten() -> tuple[list[str], list[TriggerPrototypeFile]]:
    files = _files()
    done, _ = rewrite({"triggers": cast("list[BaseModel]", files)}, MOVED, set(), space_from=20000)
    assert not done.blocked
    return done.left, files


def test_the_rewriting_leaves_only_the_routes_never_flown() -> None:
    left, (controller, board, depart) = _rewritten()
    # the second leg flies route1s1 (not route2s1), and no leg flies route3: set and never used, they're left
    assert [re.sub(r"line \d+: ", "", s) for s in left] == [
        f"trigger 3900 (Falcon Ship Controller), the variable {name}, never used, is room {n}, now {MOVED[n]}"
        for name, n in (("route2s1", 42899), ("route3s1", 37686), ("route3s2", 33286), ("route3s3", 33336),
                        ("route3s4", 33365))]  # fmt: skip
    for n in set(SPACE_ROOMS) - {42899, 37686, 33286, 33336, 33365}:
        assert f" {n}\n" not in controller.script, n
    assert "set route1s1 #A9:0:0:0" in controller.script and f"set thirdplanetorbit {MOVED[33385]}" in controller.script
    assert "if (%self.room.roomflag(SPACE)%)" in board.script and "20000" not in board.script
    assert depart.script == DEPART  # (only the ports, which aren't space)


@pytest.fixture
def g() -> Iterator[GameWorld]:
    """The fixture with the Falcon (object 334, its controller and board triggers) at Earth's port, its inside's first
    room with the depart trigger and a window, and space: Area 9 (zone 4), 17 tiles of the Depths of Space."""
    world = th.th_boot_at(1_800_000_000)
    for f in _rewritten()[1]:
        proto = TriggerPrototype(vnum=trig_vnum(f.number), name=f.name, attach_type=ScriptType.OBJECT)
        read_trigger(proto, f)
        assert world.trigger_prototypes.insert(trig_vnum(f.number), proto) is not None
    for n in (EARTH_ORBIT, NAMEK_ORBIT):
        nn(world.rooms.find(room_vnum(n))).room_flags |= RoomFlag.SPACE
    depths = Shape(reach={Direction.EAST: 16}, sector=Sector.SPACE, flags=RoomFlag.SPACE, name="Depths of Space")
    area = Area(world, number=9, name="Space", zone_number=zone_vnum(4), shapes=[depths])
    world.areas[9] = area
    wake_tiles(area)
    ship = nn(world.read_object(obj_vnum(SHIP)))
    for n in (3900, 3902):
        ship.scripts.attach(nn(world.trigger_prototypes.find(trig_vnum(n))).spawn())
    ship.put_at(world.at(EARTH))
    inside = nn(world.rooms.find(room_vnum(INSIDE)))
    inside.scripts.attach(nn(world.trigger_prototypes.find(trig_vnum(3903))).spawn())
    window = nn(world.read_object(obj_vnum(WINDOW)))
    window.value[0] = SHIP
    window.put_at(world.at(INSIDE))
    yield world
    th.th_shutdown(world)


def _ship(g: GameWorld) -> Object:
    return nn(g.vehicle(obj_vnum(SHIP)))


def _where(o: Object | Character) -> str:
    return str(Uid.of(nn(o.location.place))) if o.location.vnum is None else str(o.location.vnum.value)


def _player(g: GameWorld, at: int | str, ticket: bool = False) -> Character:
    ch = th.th_player(g, "Rider", AdminLevel.MORTAL)
    ch.leave()
    ch.put_at(g.at(at) if isinstance(at, int) else nn(g.find_location(at)))
    if ticket:
        ch.inventory.add(nn(g.read_object(obj_vnum(TICKET))))
    th.th_take_output(ch)
    return ch


def _fly(g: GameWorld, hour: int) -> list[str]:
    """The controller run at that hour, the game played until the ship is at a port again: where it was, in order."""
    ship = _ship(g)
    g.time_info.hours = hour
    trig = ship.scripts.triggers()[0]
    run(g, ship, trig, TRIG_NEW)
    places = [_where(ship)]
    for _ in range(300 * PASSES_PER_SEC):
        if trig.wait_event is None:
            break
        th.th_pulses(g, 1)
        if _where(ship) != places[-1]:
            places.append(_where(ship))
    return places


def test_the_ship_waits_for_its_hour(g: GameWorld) -> None:
    assert _fly(g, 1) == [str(EARTH)]


def test_the_ship_flies_its_route_on_the_hour_and_lands_at_namek(g: GameWorld) -> None:
    assert _fly(g, 0) == [str(EARTH), str(EARTH_ORBIT), *ROUTE_1, str(NAMEK_ORBIT), str(NAMEK)]


def test_its_window_shows_the_tile_its_on(g: GameWorld) -> None:
    ch = _player(g, INSIDE)
    _ship(g).leave()
    _ship(g).put_at(nn(g.find_location(ROUTE_1[1])))
    th.th_type(ch, "look out thing26")
    out = th.th_output(ch)
    assert "You look outside and see:" in out and "Depths of Space" in out


def test_boarding_is_refused_in_space_and_allowed_at_a_port(g: GameWorld) -> None:
    ship = _ship(g)
    for where in (ROUTE_1[0], EARTH_ORBIT):  # (a Low Orbit is in space too now)
        ship.leave()
        ship.put_at(nn(g.find_location(where)) if isinstance(where, str) else g.at(where))
        ch = _player(g, where, ticket=True)
        th.th_type(ch, "boardfalcon")
        assert "while the ship is in space" in th.th_output(ch) and _where(ch) == str(where)
        ch.extract()
    ship.leave()
    ship.put_at(g.at(EARTH))
    ch = _player(g, EARTH, ticket=True)
    th.th_type(ch, "boardfalcon")
    assert _where(ch) == str(INSIDE)
    th.th_pulses(g, 2 * PASSES_PER_SEC)
    assert not any(o.item_number == obj_vnum(TICKET) for o in ch.inventory)  # (its ticket taken)


def test_leaving_works_at_a_port_and_is_refused_in_flight(g: GameWorld) -> None:
    ch = _player(g, INSIDE)
    ship = _ship(g)
    ship.leave()
    ship.put_at(nn(g.find_location(ROUTE_1[2])))
    th.th_type(ch, "depart")
    assert "while in flight" in th.th_output(ch) and _where(ch) == str(INSIDE)
    ship.leave()
    ship.put_at(g.at(NAMEK))
    th.th_type(ch, "depart")
    assert _where(ch) == str(NAMEK)
