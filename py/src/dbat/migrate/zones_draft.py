"""A first draft of the zone layout, drawn from a migrated database, to edit and try (dbat/migrate/zones_try.py).

    python -m dbat.migrate.zones_draft DATABASE [--out FILE]

DATABASE is one `python -m dbat.migrate OLD NEW --no-layout` made (read, never written). The draft (zones_draft.toml
beside the database; copy it to dbat/migrate/zones.toml when it's right) has:

- **a zone for each planet** (its old zone's name and key), numbered by thousands, at the top;
- **a zone for each place of PLACE_ROOMS rooms or more** (a room's place: its name before its first colon), under its
  rooms' planet (or at the top), named after it, taking its rooms by place and by connection, numbered by tens after
  its planet's. A place whose rooms come in separate groups (joined among themselves by exits: three Gero's Labs)
  gets a zone for each old zone its groups are mostly in, each picking its groups by a room (`{ place, room }`) and
  saying in comments which rooms and old zones they are; a group in a zone of fewer than PLACE_ROOMS rooms is left to
  connection, said so;
- **every Area** named in the zone that would have it;
- **as comments:** under each zone, the smaller places whose rooms would go to it (by connection), and at the end the
  old zones whose rooms would be left over, with how many."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import cast

from pydantic import BaseModel

from dbat.database.engine import DatabaseError, open_database
from dbat.database.world import SqlWorld
from dbat.migrate.layout import Layout, LayoutZone, PlacePick, place_groups, plan, planet_of
from dbat.net.colour import uncoloured
from dbat.storage.world_json import AreaFile, ZoneFile
from dbat.storage.world_store import WorldKind
from dbat.systems.zone_tree import place_of

__all__ = ["PLACE_ROOMS", "draft", "draft_text", "main"]

PLACE_ROOMS = 5  # a place of fewer rooms gets no zone of its own in the draft
_TOP, _CHILD = 1000, 10  # the numbering: planets by thousands, the zones in them by tens


def draft(documents: Mapping[WorldKind, list[BaseModel]]) -> Layout:
    """The draft layout of the documents' world, as the module says (the comments are draft_text's)."""
    zones = cast("list[ZoneFile]", documents.get("zones", []))
    by_number = {z.number: z for z in zones}
    rooms_of_place: dict[str, list[str | None]] = {}
    spelled: dict[str, str] = {}
    for z in zones:
        planet = planet_of(z, by_number)
        for r in z.rooms:
            if (place := place_of(r.name)) is not None:
                rooms_of_place.setdefault(place.lower(), []).append(planet)
                spelled.setdefault(place.lower(), place)
    groups = place_groups(zones)
    old_zone = {r.number: z.number for z in zones for r in z.rooms}
    room_planet = {r.number: planet_of(z, by_number) for z in zones for r in z.rooms}
    planets = sorted((z for z in zones if z.planet), key=lambda z: z.number)
    tops: dict[str | None, LayoutZone] = {}
    layout = Layout()
    for i, z in enumerate(planets, 1):
        tops[z.planet] = LayoutZone(number=i * _TOP, name=z.name, planet=z.planet)
        layout.zone.append(tops[z.planet])
    top_level: list[LayoutZone] = []
    for key in sorted(rooms_of_place, key=lambda k: (-len(rooms_of_place[k]), k)):
        if len(rooms_of_place[key]) < PLACE_ROOMS:
            continue
        by_old: dict[int, list[list[int]]] = {}  # the place's groups, by the old zone each is mostly in
        for group in groups[key]:
            most = Counter(old_zone[n] for n in group).most_common(1)[0][0]
            by_old.setdefault(most, []).append(group)
        if len(by_old) == 1:
            planet = Counter(rooms_of_place[key]).most_common(1)[0][0]
            made = LayoutZone(number=0, name=spelled[key], places=[spelled[key]], grows=True)
            (tops[planet].zone if planet in tops else top_level).append(made)
            continue
        kept = sorted(by_old.values(), key=lambda gs: (-sum(map(len, gs)), gs[0][0]))
        kept = [gs for gs in kept if sum(map(len, gs)) >= PLACE_ROOMS]
        for i, gs in enumerate(kept):
            planet = Counter(room_planet[n] for g in gs for n in g).most_common(1)[0][0]
            name = spelled[key] if i == 0 else f"{spelled[key]} ({i + 1})"
            picks: list[str | PlacePick] = [PlacePick(place=spelled[key], room=g[0]) for g in gs]
            made = LayoutZone(number=0, name=name, places=picks, grows=True)
            (tops[planet].zone if planet in tops else top_level).append(made)
    for top in layout.zone:
        for j, child in enumerate(top.zone, 1):
            child.number = top.number + j * _CHILD
    start = (len(planets) + 1) * _TOP
    for j, z in enumerate(top_level):
        z.number = start + j * _CHILD
    layout.zone += top_level
    planned = plan(layout, documents)
    named = {z.number: z for top in layout.zone for z in (top, *top.zone)}
    for a in cast("list[AreaFile]", documents.get("areas", [])):
        if (zn := planned.area_zone.get(a.number)) in named:
            named[zn].areas.append(a.name)
    return layout


def _place_toml(p: str | PlacePick) -> str:
    return json.dumps(p) if isinstance(p, str) else f"{{ place = {json.dumps(p.place)}, room = {p.room} }}"


def _toml_zone(z: LayoutZone, indent: str, notes: Sequence[str]) -> list[str]:
    head = "[[zone.zone]]" if indent else "[[zone]]"
    lines = [f"{indent}{head}", f"{indent}number = {z.number}", f"{indent}name = {json.dumps(z.name)}"]
    if z.planet:
        lines.append(f"{indent}planet = {json.dumps(z.planet)}")
    if z.places:
        lines.append(f"{indent}places = [{', '.join(_place_toml(p) for p in z.places)}]")
    if z.grows:
        lines.append(f"{indent}connected = true")
    if z.rooms:
        lines.append(f"{indent}rooms = [{', '.join(json.dumps(n) for n in z.rooms)}]")
    if z.areas:
        lines.append(f"{indent}areas = [{', '.join(json.dumps(a) for a in z.areas)}]")
    lines += [f"{indent}# {note}" for note in notes]
    return [*lines, ""]


def draft_text(layout: Layout, documents: Mapping[WorldKind, list[BaseModel]], database: str) -> str:
    """The draft as TOML, with the module's comments."""
    planned = plan(layout, documents)
    zones = cast("list[ZoneFile]", documents.get("zones", []))
    small: dict[int, Counter[str]] = {}
    for z in zones:
        for r in z.rooms:
            place = place_of(r.name)
            if place is not None and planned.how.get(r.number) != "place":
                small.setdefault(planned.zone_of[r.number], Counter())[place] += 1
    out = [
        f"# A draft of the zone layout, drawn from {database} by python -m dbat.migrate.zones_draft.",
        "# Edit it, try it (python -m dbat.migrate.zones_try DATABASE FILE), and copy it to dbat/migrate/zones.toml.",
        "",
        f"leftovers = {layout.leftovers}",
        "",
    ]

    groups = place_groups(zones)
    old_zone = {r.number: z.number for z in zones for r in z.rooms}
    names = {z.number: uncoloured(z.name) for z in zones}
    picked = {p.room for top in layout.zone for z in (top, *top.zone) for p in z.places if isinstance(p, PlacePick)}

    def described(group: list[int]) -> str:
        olds = sorted(Counter(old_zone[n] for n in group))
        return (f"rooms {group[0]}-{group[-1]} ({len(group)}), old zone{'s' if len(olds) > 1 else ''} "
                + ", ".join(f"{n} ({names[n]})" for n in olds))  # fmt: skip

    def notes(z: LayoutZone) -> list[str]:
        out: list[str] = []
        for p in z.places:
            if isinstance(p, PlacePick):
                group = next(g for g in groups[p.place.lower()] if p.room in g)
                out.append(f"{p.place!r}, the group of room {p.room}: {described(group)}")
                others = [g for g in groups[p.place.lower()] if not any(q in g for q in picked)]
                if others and p is z.places[0] and z.name == p.place:
                    out += [f"  (a group of it no zone here picks, left to connection: {described(g)})" for g in others]
        there = small.get(z.number)
        if there:
            shown = ", ".join(f"{p} ({n})" for p, n in sorted(there.items(), key=lambda kv: (-kv[1], kv[0])))
            out.append(f"smaller places its rooms would take by connection: {shown}")
        return out

    for top in layout.zone:
        out += _toml_zone(top, "", notes(top))
        for child in top.zone:
            out += _toml_zone(child, "  ", notes(child))
    left = Counter(planned.old_zone[n] for n, how in planned.how.items() if how == "leftover")
    by_number = {z.number: z for z in zones}
    if left:
        out.append('# Left over, as the draft stands (each old zone\'s rooms would be a zone "Unsorted: <its name>"):')
        out += [f"#   old zone {n} ({uncoloured(by_number[n].name)}): {c} rooms" for n, c in sorted(left.items())]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m dbat.migrate.zones_draft", description=(__doc__ or "").split(",")[0]
    )
    parser.add_argument("database", type=Path, help="a database migrated without a layout (--no-layout)")
    parser.add_argument("--out", type=Path, help="where the draft goes (zones_draft.toml beside the database)")
    args = parser.parse_args(argv)
    if not args.database.is_file():
        print(f"There is no database {args.database}.", file=sys.stderr)
        return 1
    try:
        engine = open_database(str(args.database.resolve()))
    except DatabaseError as e:
        print(f"{e}.", file=sys.stderr)
        return 1
    try:
        store = SqlWorld(engine)
        kinds: tuple[WorldKind, ...] = ("zones", "areas")
        documents: dict[WorldKind, list[BaseModel]] = {kind: store.all(kind) for kind in kinds}
    finally:
        engine.dispose()
    layout = draft(documents)
    out = args.out or args.database.with_name("zones_draft.toml")
    out.write_text(draft_text(layout, documents, args.database.name), encoding="utf-8")
    count = sum(1 + len(z.zone) for z in layout.zone)
    print(f"{count} zones drafted: {out}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
