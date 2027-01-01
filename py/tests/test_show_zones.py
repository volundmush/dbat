"""`game zones` (commands/wizard/info.py, systems/zone_tree.py): the tree of zones, a zone's own subtree, and what a
zone holds (where it is, its zones, its Areas, its rooms by place)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from dbat.consts import AdminLevel
from dbat.entities import Character
from dbat.entities.areas import Area
from dbat.harness import th
from dbat.net.colour import uncoloured
from dbat.structs import GameWorld
from dbat.systems.zone_tree import number_runs, place_of, tree
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, zone_vnum


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def _staff(g: GameWorld) -> Character:
    return th.th_player(g, "Surveyor", AdminLevel.IMPLEMENTOR)


def _typed(ch: Character, line: str) -> str:
    th.th_take_output(ch)
    th.th_type(ch, line)
    return uncoloured(th.th_output(ch))


def test_a_room_names_its_place_before_its_colon() -> None:
    assert place_of("@RB@rl@Roo@rd @yDunes@D: @WPath Through the Dunes@n") == "Blood Dunes"
    assert place_of("Heaven's Gate Dojo: Second Floor Hallway") == "Heaven's Gate Dojo"
    assert place_of("A Quiet Street") is None and place_of(": nothing before") is None
    assert number_runs([720, 700, 701, 702, 705, 706]) == "700-702, 705-706, 720"


def test_the_tree_puts_each_zone_under_its_parent_in_number_order(world: GameWorld) -> None:
    g = world
    nn(g.zone(zone_vnum(4))).parent = zone_vnum(3)
    order = [(depth, z.number.value) for depth, z in tree(g)]
    assert order[:3] == [(0, 0), (0, 3), (1, 4)]
    assert (0, 5) in order and (1, 6) in order and order.index((1, 6)) == order.index((0, 5)) + 1
    shown = _typed(_staff(g), "game zones")
    assert shown.startswith(f"Zones ({len(g.zones)}), each under the zone it is in:")
    assert "\n     4 Fixture Elsewhere" in shown  # (indented under 3)
    assert "   5 Earth [planet earth]" in shown and "1 zone" in shown


def test_a_loop_of_parents_is_still_shown(world: GameWorld) -> None:
    g = world
    nn(g.zone(zone_vnum(3))).parent = zone_vnum(4)
    nn(g.zone(zone_vnum(4))).parent = zone_vnum(3)
    numbers = [z.number.value for _, z in tree(g)]
    assert sorted(numbers) == sorted(z.number.value for z in g.zones.all())


def test_a_zone_shows_where_it_is_its_zones_areas_and_rooms_by_place(world: GameWorld) -> None:
    g = world
    nn(g.zone(zone_vnum(4))).parent = zone_vnum(3)
    for n in (300, 301, 302, 310):
        nn(g.room(room_vnum(n))).name = f"@GThe Dojo@n: Hall {n}"
    g.areas[2] = Area(g, number=2, name="The Yard", zone_number=zone_vnum(3))
    ch = _staff(g)
    shown = _typed(ch, "game zones 3")
    assert "Rooms:    69" in shown and "Areas:     1" in shown  # (the summary, as before)
    assert "Zones in it (1):" in shown and "4 Fixture Elsewhere" in shown
    assert "Areas (1):" in shown and "#2    The Yard" in shown and "0 Shapes, 0 overrides" in shown
    assert "Rooms (69), by place:\r\n  The Dojo (4): 300-302, 310\r\n  (no place) (65):" in shown
    assert "In: 3 Fixture Town" in _typed(ch, "game zones 4")
    subtree = _typed(ch, "game zones 3 tree")
    assert subtree.splitlines()[0].startswith("   3 Fixture Town") and "     4 Fixture Elsewhere" in subtree
    assert "Earth" not in subtree


def test_here_a_bad_number_and_a_word(world: GameWorld) -> None:
    ch = _staff(world)
    assert _typed(ch, "game zones .").startswith(f"{nn(ch.location.zone).number.value:>3} ")
    assert _typed(ch, "game zones 77") == "That is not a valid zone.\r\n"
    assert _typed(ch, "game zones abc").startswith("Zones (")
