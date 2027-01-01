"""The migration's zone layout step (dbat/migrate/layout.py says what the layout is and where it puts everything): after
the regions and space are Areas, before the last steps (dbat/migrate/finish.py).

- **The zones made** are the layout's and its leftovers', in place of every old zone, each room moved with its row kept
  (what names a room is untouched: room numbers stay). A zone's settings are the layout's; where it says nothing, the
  old zone's most of its rooms came from (or its Areas', for a zone of none; or its planet's old zone): its builders,
  flags, levels, gravity, dragon balls, numbers (if no zone made before took them) and reset timing. A planet's zone
  takes the old planet zone's planet, name, orbit, warp point and launch place.
- **Rewritten:** every Area's zone, every parent (the nesting), and every player's OLC zone cleared (the numbers mean
  nothing now).
- **What the move changes, listed** (study): the rooms whose resets now run on another timing (which the last steps
  don't stop for: the layout said so), the rooms whose planet changes, every zoneecho (who hears it, before and after;
  a trigger's message echoed into several old zones that now reach one zone more than once: "heard N times there"),
  and the zones that grew around a STAY_ZONE mob's reset (it may roam further).

study() works it all out from the documents without changing them, for dbat/migrate/zones_try.py too; rezone() writes
it to the new database."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from pydantic import BaseModel

from dbat.database.engine import open_database
from dbat.database.world import SqlWorld
from dbat.migrate.layout import Layout, LayoutZone, Planned, layout_zones, place_groups, plan
from dbat.migrate.rewrite import room_words
from dbat.net.colour import uncoloured
from dbat.storage.content_json import MobPrototypeFile, TriggerPrototypeFile
from dbat.storage.world_json import AreaFile, MobFile, RoomFile, ZoneFile
from dbat.storage.world_store import WorldKind
from dbat.systems.zone_tree import place_of

__all__ = ["Rezoned", "rezone", "study", "zones_text"]

_STAY_ZONE = "stay_zone"
_NO_TIMING = (30, 0)  # a zone with nothing to take it from: as the spec's new zones


@dataclass(slots=True)
class Rezoned:
    """What the layout did, or would do."""

    planned: Planned = field(default_factory=Planned)
    zones: list[ZoneFile] = field(default_factory=list[ZoneFile])  # the zones made, rooms and all
    area_zone: dict[int, int] = field(default_factory=dict[int, int])  # Area: its zone now
    replaced: int = 0  # old zones replaced
    olc_zones_cleared: int = 0
    retimed: dict[int, str] = field(default_factory=dict[int, str])  # room: how its resets' timing changed
    planets: list[str] = field(default_factory=list[str])  # each zone's rooms whose planet changed
    echoes: list[str] = field(default_factory=list[str])  # each zoneecho: who hears it, before and after
    repeated: list[str] = field(default_factory=list[str])  # a message now heard more than once in one zone
    stay_zone: list[str] = field(default_factory=list[str])  # the zones grown around STAY_ZONE mobs' resets
    split: list[str] = field(default_factory=list[str])  # each place in separate groups: where each group went

    def __bool__(self) -> bool:
        return bool(self.planned)


def _planet(zone: ZoneFile | None, by_number: Mapping[int, ZoneFile]) -> str | None:
    seen: set[int] = set()
    while zone is not None and zone.number not in seen:
        if zone.planet:
            return zone.planet
        seen.add(zone.number)
        zone = by_number.get(zone.parent) if zone.parent is not None else None
    return None


def _source(counts: Counter[int]) -> int | None:
    """The old zone most of it came from (the lowest-numbered of equals)."""
    if not counts:
        return None
    most = max(counts.values())
    return min(n for n, c in counts.items() if c == most)


def _made(lz: LayoutZone, parent: int | None, rooms: list[RoomFile], source: ZoneFile | None,
          planet_zone: ZoneFile | None, taken: list[tuple[int, int]]) -> ZoneFile:  # fmt: skip
    """A zone of the layout's, as the module says."""
    base = source or planet_zone
    lifespan, mode = (base.lifespan, base.reset_mode) if base is not None else _NO_TIMING
    numbers: tuple[int, int] | None = lz.numbers
    if numbers is None and source is not None and source.lowest is not None and source.highest is not None:
        span = (source.lowest, source.highest)
        if not any(span[0] <= b and a <= span[1] for a, b in taken):
            numbers = span
    if numbers is not None:
        taken.append(numbers)
    doc: dict[str, object] = {
        "format": 1,
        "number": lz.number,
        "name": lz.name,
        "builders": lz.builders if lz.builders is not None else (base.builders if base is not None else ""),
        "lowest": numbers[0] if numbers is not None else None,
        "highest": numbers[1] if numbers is not None else None,
        "lifespan": lz.lifespan if lz.lifespan is not None else lifespan,
        "reset_mode": lz.reset_mode if lz.reset_mode is not None else mode,
        "flags": lz.flags if lz.flags is not None else (list(base.flags) if base is not None else []),
        "min_level": lz.min_level if lz.min_level is not None else (base.min_level if base is not None else 0),
        "max_level": lz.max_level if lz.max_level is not None else (base.max_level if base is not None else 0),
        "parent": parent,
        "gravity": lz.gravity if lz.gravity is not None else (source.gravity if source is not None else None),
        "dragon_balls": source.dragon_balls if source is not None else None,
        "rooms": rooms,
    }
    if lz.planet is not None and planet_zone is not None:
        doc |= {
            "planet": planet_zone.planet,
            "planet_name": planet_zone.planet_name,
            "orbit": planet_zone.orbit,
            "warp_point": planet_zone.warp_point,
            "launch_from": planet_zone.launch_from,
            "gravity": lz.gravity if lz.gravity is not None else planet_zone.gravity,
            "dragon_balls": planet_zone.dragon_balls,
        }
    return ZoneFile.model_validate(doc)


def _new_zones(layout: Layout, planned: Planned, old: Sequence[ZoneFile]) -> list[ZoneFile]:
    by_number = {z.number: z for z in old}
    planets = {z.planet: z for z in old if z.planet}
    rooms = {r.number: r for z in old for r in z.rooms}
    in_zone: dict[int, list[int]] = {}
    for n, zn in sorted(planned.zone_of.items()):
        in_zone.setdefault(zn, []).append(n)
    from_areas: dict[int, Counter[int]] = {}
    old_area_zone = planned.old_area_zone
    for a, zn in planned.area_zone.items():
        if (was := old_area_zone.get(a)) is not None:
            from_areas.setdefault(zn, Counter())[was] += 1
    made: list[ZoneFile] = []
    taken: list[tuple[int, int]] = []
    wanted = [(lz, p.number if p is not None else None) for lz, p in layout_zones(layout)]
    wanted += [(lz, planned.leftover_parent.get(lz.number)) for lz in planned.leftovers]
    for lz, parent in wanted:
        mine = in_zone.get(lz.number, [])
        counts = Counter(planned.old_zone[n] for n in mine) or from_areas.get(lz.number, Counter())
        source = by_number.get(s) if (s := _source(counts)) is not None else None
        planet_zone = planets.get(lz.planet) if lz.planet is not None else None
        made.append(_made(lz, parent, [rooms[n] for n in mine], source, planet_zone, taken))
    return made


def _timing(z: ZoneFile | None) -> tuple[int, int]:
    return (z.lifespan, z.reset_mode) if z is not None else (0, 0)


def _retimed(planned: Planned, old: Sequence[ZoneFile], new: Sequence[ZoneFile], areas: Sequence[AreaFile]
             ) -> dict[int, str]:  # fmt: skip
    """Each room with resets (or the tile made of it) whose zone's timing changed: how."""
    was = {z.number: z for z in old}
    now = {z.number: z for z in new}
    out: dict[int, str] = {}
    for z in old:
        for r in z.rooms:
            if r.resets and _timing(z) != _timing(now.get(planned.zone_of[r.number])):
                after = now[planned.zone_of[r.number]]
                out[r.number] = (
                    f"room {r.number}'s resets ran every {z.lifespan} minutes, reset mode {z.reset_mode}; "
                    f"zone {after.number}'s run every {after.lifespan}, mode {after.reset_mode}"
                )
    for a in areas:
        before = was.get(a.zone) if a.zone is not None else None
        after = now.get(planned.area_zone.get(a.number, -1))
        if _timing(before) == _timing(after) or after is None:
            continue
        for o in a.overrides:
            at = f"{o.at[0]}:{o.at[1]}:{o.at[2]}"
            if o.resets and (room := a.old_rooms.get(at)) is not None:
                out[room] = (f"Area {a.number}'s tile {at} (room {room}): its resets ran every {_timing(before)[0]} "
                             f"minutes, mode {_timing(before)[1]}; zone {after.number}'s run every {after.lifespan}, "
                             f"mode {after.reset_mode}")  # fmt: skip
    return out


def _planets(planned: Planned, old: Sequence[ZoneFile], new: Sequence[ZoneFile]) -> list[str]:
    was, now = {z.number: z for z in old}, {z.number: z for z in new}
    changed: dict[tuple[int, str | None, str | None], list[int]] = {}
    for n, zn in planned.zone_of.items():
        before, after = _planet(was.get(planned.old_zone[n]), was), _planet(now.get(zn), now)
        if before != after:
            changed.setdefault((zn, before, after), []).append(n)
    order = sorted(changed.items(), key=lambda kv: (kv[0][0], str(kv[0][1])))
    return [
        f"zone {zn} ({uncoloured(now[zn].name)}): {len(rooms)} rooms were on {before or 'no planet'}, "
        f"now {after or 'none'}"
        for (zn, before, after), rooms in order
    ]


def _zone_of_place(word: str, planned: Planned, areas_by: Mapping[int, int], old_areas: Mapping[int, int]
                   ) -> tuple[int | None, int | None] | None:  # fmt: skip
    """The zone a zoneecho's room is in, before and after; None if the word names no room or tile (it's computed)."""
    w = word.removeprefix("#R")
    if w.isdigit():
        n = int(w)
        return planned.old_zone.get(n), planned.zone_of.get(n)
    if word.startswith("#A") and (head := word[2:].split(":")[0]).isdigit():
        return old_areas.get(int(head)), areas_by.get(int(head))
    return None


def _echoes(planned: Planned, old: Sequence[ZoneFile], new: Sequence[ZoneFile],
            triggers: Sequence[TriggerPrototypeFile], areas: Sequence[AreaFile], done: Rezoned) -> None:  # fmt: skip
    was, now = {z.number: z for z in old}, {z.number: z for z in new}
    old_rooms = Counter(planned.old_zone.values())
    new_rooms = Counter(planned.zone_of.values())
    old_areas = {a.number: a.zone for a in areas if a.zone is not None}

    def shown(zn: int | None, zones: Mapping[int, ZoneFile], rooms: Counter[int]) -> str:
        return (
            f"zone {zn} ({uncoloured(zones[zn].name)}, {rooms[zn]} rooms)" if zn is not None and zn in zones else "none"
        )

    for t in triggers:
        heard: dict[str, dict[int, set[int | None]]] = {}  # message: new zone: the old zones its lines echoed into
        for i, line in enumerate(t.script.split("\n"), 1):
            for start, word, what, _ in room_words(line):
                if "zoneecho" not in what:
                    continue
                message = uncoloured(line[start + len(word) :].strip())[:60]
                where = f"trigger {t.number} ({uncoloured(t.name)}), line {i}: {word} {message!r}"
                zones = _zone_of_place(word, planned, planned.area_zone, old_areas)
                if zones is None:
                    done.echoes.append(f"{where}: where it runs")
                    continue
                before, after = zones
                done.echoes.append(f"{where}: {shown(before, was, old_rooms)} -> {shown(after, now, new_rooms)}")
                if after is not None:
                    heard.setdefault(message, {}).setdefault(after, set()).add(before)
        for message, by_zone in heard.items():
            for zn, olds in sorted(by_zone.items()):
                if len(olds) > 1:
                    each = ", ".join(str(o) for o in sorted(o for o in olds if o is not None))
                    done.repeated.append(
                        f"trigger {t.number} ({uncoloured(t.name)}): {message!r}, heard {len(olds)} times in zone {zn} "
                        f"({uncoloured(now[zn].name)}), once from each of zones {each}"
                    )


def _stay_zone(planned: Planned, old: Sequence[ZoneFile], new: Sequence[ZoneFile], mobs: Sequence[MobPrototypeFile],
               done: Rezoned) -> None:  # fmt: skip
    staying = {m.number for m in mobs if _STAY_ZONE in m.flags}
    old_rooms, new_rooms = Counter(planned.old_zone.values()), Counter(planned.zone_of.values())
    now = {z.number: z for z in new}
    grown: dict[int, list[int]] = {}
    for z in old:
        for r in z.rooms:
            for reset in r.resets:
                if isinstance(reset, MobFile) and reset.mob in staying:
                    zn = planned.zone_of[r.number]
                    if new_rooms[zn] > old_rooms[z.number]:
                        grown.setdefault(zn, []).append(old_rooms[z.number])
    done.stay_zone = [
        f"zone {zn} ({uncoloured(now[zn].name)}, {new_rooms[zn]} rooms): {len(was)} STAY_ZONE mob resets, from zones "
        f"of {min(was)}-{max(was)} rooms"
        for zn, was in sorted(grown.items())
    ]


def study(layout: Layout, documents: Mapping[WorldKind, list[BaseModel]]) -> Rezoned:
    """What the layout does to the documents, as the module says (they aren't changed)."""
    done = Rezoned(planned=plan(layout, documents))
    if not done.planned or not layout.zone:
        return done
    old = cast("list[ZoneFile]", documents.get("zones", []))
    areas = cast("list[AreaFile]", documents.get("areas", []))
    done.zones = _new_zones(layout, done.planned, old)
    done.area_zone = dict(done.planned.area_zone)
    done.replaced = len(old)
    done.retimed = _retimed(done.planned, old, done.zones, areas)
    done.planets = _planets(done.planned, old, done.zones)
    _echoes(done.planned, old, done.zones, cast("list[TriggerPrototypeFile]", documents.get("triggers", [])), areas,
            done)  # fmt: skip
    _stay_zone(done.planned, old, done.zones, cast("list[MobPrototypeFile]", documents.get("mobs", [])), done)
    done.split = _split(done.planned, old)
    return done


def _split(planned: Planned, old: Sequence[ZoneFile]) -> list[str]:
    """Each place whose rooms come in two groups or more of two rooms or more: where each group went (a
    { place, room } pick in the layout takes one)."""
    out: list[str] = []
    names = {r.number: r.name for z in old for r in z.rooms}
    for key, groups in sorted(place_groups(old).items()):
        big = [g for g in groups if len(g) > 1]
        if len(big) < 2:
            continue
        place = next((p for n in big[0] if (p := place_of(names[n])) is not None), key)
        went = "; ".join(
            f"rooms {g[0]}-{g[-1]} ({len(g)}) -> "
            + ", ".join(f"zone {zn}" for zn in sorted({planned.zone_of[n] for n in g}))
            for g in big[:8]
        )
        more = f"; and {len(big) - 8} more" if len(big) > 8 else ""
        out.append(f"{place}: {len(big)} groups: {went}{more}")
    return out


def _kinds(store: SqlWorld, kinds: Iterable[WorldKind]) -> dict[WorldKind, list[BaseModel]]:
    return {kind: store.all(kind) for kind in kinds}


def rezone(database: Path, layout: Layout) -> Rezoned:
    """The layout applied to the new database, as the module says; nothing written if it can't be (what's wrong is in
    its planned.problems), or if the layout is empty."""
    store = SqlWorld(open_database(str(database)))
    try:
        documents = _kinds(store, ("zones", "areas", "triggers", "mobs"))
        done = study(layout, documents)
        if not done or not layout.zone:
            return done
        old = cast("list[ZoneFile]", documents["zones"])
        keep = {z.number for z in done.zones}
        if planets := [z.model_copy(update={"planet": None}) for z in old if z.planet]:
            store.save("zones", planets)  # (a planet is one zone's: the old ones let it go first)
        parents = {z.number: z.parent for z in done.zones}
        store.save("zones", [z.model_copy(update={"parent": None}) for z in done.zones])  # (every room moves at once)
        store.save("zones", [z.model_copy(update={"parent": parents[z.number]}) for z in done.zones])
        areas = cast("list[AreaFile]", documents["areas"])
        moved = [a.model_copy(update={"zone": done.area_zone[a.number]}) for a in areas if a.number in done.area_zone]
        if moved:
            store.save("areas", moved)
        for z in old:
            if z.number not in keep:
                store.delete("zones", z.number)
        changed: list[BaseModel] = []
        for player in store.all("characters"):
            if getattr(player, "olc_zone", None) is not None:
                setattr(player, "olc_zone", None)  # noqa: B010
                changed.append(player)
        if changed:
            store.save("characters", changed)
        done.olc_zones_cleared = len(changed)
    finally:
        store.close()
    return done


def _tree(zones: Sequence[ZoneFile], area_zone: Mapping[int, int]) -> list[str]:
    """The zones made, as `game zones` shows them: each under its parent, with what it holds."""
    areas = Counter(area_zone.values())
    children: dict[int | None, list[ZoneFile]] = {}
    for z in sorted(zones, key=lambda z: z.number):
        children.setdefault(z.parent, []).append(z)
    lines: list[str] = []

    def walk(z: ZoneFile, depth: int) -> None:
        held = [f"{len(z.rooms)} rooms"] if z.rooms else []
        held += [f"{areas[z.number]} Areas"] if areas[z.number] else []
        held += [f"{len(children.get(z.number, []))} zones"] if children.get(z.number) else []
        planet = f" [planet {z.planet}]" if z.planet else ""
        lines.append(f"  {'  ' * depth}{z.number:>5} {uncoloured(z.name)}{planet}: {', '.join(held) or 'empty'}")
        for child in children.get(z.number, []):
            walk(child, depth + 1)

    for top in children.get(None, []):
        walk(top, 0)
    return lines


def _listed(title: str, lines: Sequence[str]) -> list[str]:
    return [f"{title}: {len(lines) or 'none'}", *(f"  - {line}" for line in lines), ""]


def zones_text(done: Rezoned) -> list[str]:
    """The report's Zones section, and its Scripts and mobs by zone section."""
    p = done.planned
    if p.problems:
        return _listed("The zone layout: wrong (it stops the migration)", p.problems)
    if not done.zones:
        return ["The zone layout: none (the zones are as they were)", ""]
    how = Counter(p.how.values())
    lines = [
        f"The zone layout: {len(done.zones)} zones in place of {done.replaced}; rooms placed by hand "
        f"{how['hand']}, by place {how['place']}, by connection {how['connection']}, left over {how['leftover']}; "
        f"players' OLC zones cleared {done.olc_zones_cleared}",
        "",
        "The zones:",
        *_tree(done.zones, done.area_zone),
        "",
    ]
    rooms_in = Counter(p.zone_of.values())
    leftovers = [f"zone {z.number} ({uncoloured(z.name)}): {rooms_in[z.number]} rooms" for z in p.leftovers]
    lines += _listed("Zones of rooms left over (by old zone)", leftovers)
    lines += _listed(
        "Rooms whose resets run on another timing now (the layout's: not stopped)", list(done.retimed.values())
    )
    lines += _listed("Rooms whose planet changed", done.planets)
    lines += _listed("Places in separate groups (a { place, room } pick takes one group)", done.split)
    lines += ["Scripts and mobs by zone:", ""]
    lines += _listed("Messages now heard more than once in one zone (a ScriptLine in the spec can drop the repeats)",
                     done.repeated)  # fmt: skip
    lines += _listed("Each zoneecho: the zone that hears it, before -> after", done.echoes)
    lines += _listed("Zones grown around STAY_ZONE mobs' resets (they may roam further)", done.stay_zone)
    return lines
