"""The zones as a tree, and what a zone holds, for `game zones` (commands/wizard/info.py) and the zone layout's tools
(dbat/migrate): each zone under the zone it is in, in number order (one whose parent isn't there, or that is in a loop
of parents, at the top); a zone's rooms grouped by their place, the part of a room's name before its first colon
("Heaven's Gate Dojo: Second Floor Hallway"), colour codes aside."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator
from typing import TYPE_CHECKING

from dbat.net.colour import uncoloured
from dbat.util.stringutils import pad_coloured

if TYPE_CHECKING:
    from dbat.entities.zone import Zone
    from dbat.structs import GameWorld

__all__ = ["NO_PLACE", "number_runs", "place_of", "places_of", "tree", "tree_text", "zone_contents"]

NO_PLACE = "(no place)"  # the rooms whose names name none


def place_of(name: str) -> str | None:
    """The place a room's name names: what comes before its first colon, colour codes aside; None if it names none."""
    plain = uncoloured(name)
    place, colon, _ = plain.partition(":")
    return place.strip() or None if colon else None


def number_runs(numbers: Iterable[int]) -> str:
    """The numbers as runs: "700-712, 720"."""
    runs: list[list[int]] = []
    for n in sorted(set(numbers)):
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ", ".join(f"{a}-{b}" if a != b else f"{a}" for a, b in runs)


def tree(g: GameWorld, root: Zone | None = None) -> Iterator[tuple[int, Zone]]:
    """Each zone with how deep it is (0: at the top), each under its parent, in number order; root: its own subtree."""
    zones = sorted(g.zones.all(), key=lambda z: z.number.value)
    children: dict[int, list[Zone]] = {}
    for z in zones:
        if z.parent is not None and z.parent != z.number and g.zone(z.parent) is not None:
            children.setdefault(z.parent.value, []).append(z)
    seen: set[int] = set()

    def walk(zone: Zone, depth: int) -> Iterator[tuple[int, Zone]]:
        if zone.number.value in seen:
            return
        seen.add(zone.number.value)
        yield depth, zone
        for child in children.get(zone.number.value, []):
            yield from walk(child, depth + 1)

    if root is not None:
        yield from walk(root, 0)
        return
    for z in zones:
        if z.parent is None or z.parent == z.number or g.zone(z.parent) is None:
            yield from walk(z, 0)
    for z in zones:  # (a loop of parents: no zone in it is under one at the top)
        yield from walk(z, 0)


def _areas(g: GameWorld, zone: Zone) -> list[int]:
    return sorted(n for n, a in g.areas.items() if a.zone_number == zone.number)


def _counts(g: GameWorld, zone: Zone) -> str:
    rooms, areas, zones = len(zone.room_vnums), len(_areas(g, zone)), sum(1 for _ in zone.children())
    parts = [f"{rooms} room{'s' if rooms != 1 else ''}"] if rooms else []
    parts += [f"{areas} Area{'s' if areas != 1 else ''}"] if areas else []
    parts += [f"{zones} zone{'s' if zones != 1 else ''}"] if zones else []
    return ", ".join(parts) or "empty"


def tree_text(g: GameWorld, root: Zone | None = None) -> str:
    """The tree as `game zones` shows it: a line a zone, indented under its parent, with what it holds."""
    lines: list[str] = []
    for depth, zone in tree(g, root):
        indent = "  " * depth
        planet = f" @y[planet {zone.planet}]@n" if zone.planet else ""
        name = pad_coloured(zone.name + planet, max(10, 44 - len(indent)))
        lines.append(f"{indent}@g{zone.number.value:>4}@n {name} {_counts(g, zone)}\r\n")
    return "".join(lines)


def places_of(g: GameWorld, zone: Zone) -> list[tuple[str, list[int]]]:
    """The zone's rooms by place, the most rooms first (then by name), the rooms that name none last."""
    by_place: dict[str, list[int]] = {}
    for n in zone.room_vnums:
        room = g.room(n)
        place = place_of(room.name) if room is not None else None
        by_place.setdefault(place or NO_PLACE, []).append(n.value)
    counts = Counter({p: len(ns) for p, ns in by_place.items()})
    order = sorted(counts, key=lambda p: (p == NO_PLACE, -counts[p], p.lower()))
    return [(p, sorted(by_place[p])) for p in order]


def zone_contents(g: GameWorld, zone: Zone) -> str:
    """What the zone holds, after its summary in `game zones <n>`: where it is, its zones, its Areas, its rooms by
    place."""
    text = ""
    chain = [z for z in zone.ancestry()][1:]
    if chain:
        text += "In: " + " > ".join(f"{z.number.value} {z.name}@n" for z in reversed(chain)) + "\r\n"
    children = sorted(zone.children(), key=lambda z: z.number.value)
    if children:
        text += f"Zones in it ({len(children)}):\r\n"
        text += "".join(f"  @g{z.number.value:>4}@n {pad_coloured(z.name, 40)} {_counts(g, z)}\r\n" for z in children)
    areas = _areas(g, zone)
    if areas:
        text += f"Areas ({len(areas)}):\r\n"
        for n in areas:
            a = g.areas[n]
            text += f"  @g#{n:<4}@n {pad_coloured(a.name, 40)} {len(a.shapes)} Shapes, {len(a.overrides)} overrides\r\n"
    places = places_of(g, zone)
    if places:
        text += f"Rooms ({len(zone.room_vnums)}), by place:\r\n"
        for place, numbers in places:
            text += f"  {place} ({len(numbers)}): {number_runs(numbers)}\r\n"
    return text
