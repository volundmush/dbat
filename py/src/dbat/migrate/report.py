"""The migration's report: what each step did and what stood in the way, as a text file beside the new database."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from dbat.migrate.areas import AreaMoved, RegionMoved
from dbat.migrate.finish import Finished
from dbat.migrate.pipeline import Migrated
from dbat.migrate.property import Property
from dbat.migrate.space import SpaceMoved
from dbat.migrate.zones import zones_text

__all__ = ["report_text", "summary"]


def _listed(title: str, lines: Iterable[str]) -> list[str]:
    shown = [f"  - {line}" for line in lines]
    return [f"{title}: {len(shown) or 'none'}", *shown, ""]


def summary(done: Migrated) -> str:
    """A line or two: what came of it, in counts."""
    if done.stopped:
        return f"Nothing was migrated: {done.stopped}."
    rooms = sum(z.rooms for z in done.zones)
    return (
        f"Migrated {len(done.zones)} zones, {rooms} rooms and {done.state.get('characters', 0)} players into "
        f"{done.new}; the boot found {len(done.check) or 'nothing'} wrong"
        + (
            f", and {len(done.players.not_loaded)} players couldn't be loaded"
            if done.players and done.players.not_loaded
            else ""
        )
        + "."
    )


def _pods_and_houses(h: Property) -> list[str]:
    tally = Counter((o.what.partition(", room")[0], o.became) for o in h.outcomes)
    lines = ["The pods and capsule houses: " + (", ".join(f"{n} {what} {became}" for (what, became), n in
                                                          sorted(tally.items())) or "none"), ""]  # fmt: skip
    shown = [
        f"{o.what}: {o.became}"
        + (f", {o.made} at {o.standing}" if o.made else "")
        + (f", owned by {o.owner}" if o.owner else "")
        + (f", {o.authorized} authorized" if o.authorized else "")
        + (f", {o.objects} objects" if o.made else "")
        for o in h.outcomes
    ]
    lines += _listed("Each one", shown)
    removed = [f"{n} {where}" for where, n in sorted(h.removed.items())]
    if h.not_removed:
        removed.append(f"{h.not_removed} left in rent files or Save Rooms kept as text")
    lines += _listed("Keys, hatches, controls and ship objects taken out", removed)
    lines += _listed("Keys kept, as they open a door in the world too", [f"#{k}" for k in h.keys_kept])
    lines += _listed("Players' places now a tile", h.players_moved)
    lines += [
        f"Rooms made into one, or deploy's: {h.save_rooms_ended} no longer Save Rooms, "
        f"{h.resets_removed} resets taken out",
        "",
    ]
    lines += _listed("What the game logged as wrong meanwhile", h.log)
    return lines


def _moved(m: AreaMoved, of: str) -> list[str]:
    """What became of the rooms made an Area, and of what named them."""
    lines = _listed(f"Exits out of {of}, on its tiles", m.exits_out)
    lines += _listed("Resets, on its tiles", m.resets)
    lines += _listed(f"Zones that held {of}'s rooms, deleted (left with nothing)", [f"#{n}" for n in m.zones_deleted])
    lines += _listed(f"Zones that held {of}'s rooms, kept", m.zones_kept)
    lines += _listed(f"Naming a room of {of}, rewritten (exits in, places, scripts)", m.rewritten.rewritten)
    lines += _listed(f"Naming a room of {of}, left as it was (it can't name a tile)", m.rewritten.left)
    lines += _listed("Players' places and buoys, and the shadow dragons', now a tile", m.players_moved)
    lines += _listed(f"A script's random room that can be one of {of}'s (gone)", m.random_rooms)
    lines += _listed("What the game logged as wrong meanwhile", m.log)
    return lines


def _space(m: SpaceMoved) -> list[str]:
    lines = [
        f"Space: Area #{m.area}, {m.tiles} tiles ({m.shapes} Shapes, {m.overrides} overrides), every one checked "
        f"against its room; {m.rooms_deleted} rooms deleted",
        "",
    ]
    lines += _listed("What the Rounds reshaped (names, descriptions and NEBULA follow them)", m.reshaped)
    return lines + _moved(m, "space")


def _region(m: RegionMoved) -> list[str]:
    lines = [
        f"{m.name}: Area #{m.area} of zone #{m.zone}, {m.tiles} tiles ({m.shapes} Shapes, {m.overrides} overrides), "
        f"every one checked against its room; {m.rooms_deleted} rooms deleted; {m.exits_in} exits in, rewritten; "
        f"{m.triggers} rooms' triggers on their tiles",
        "",
    ]
    lines += _listed("Exits fixed to the grid", m.fixed)
    lines += _listed("STAY_ZONE mobs its tiles reset (they may go anywhere in the Area, its zone)", m.stay_zone)
    return lines + _moved(m, m.name)


def _finished(f: Finished, marks: int) -> list[str]:
    lines = [f"The search's marks (BFS_MARK) taken off {marks} rooms", ""]
    lines += _listed("Empty zones, deleted (no rooms, Areas or zones in them)", f.zones_deleted)
    lines += [f"Players whose OLC zone was deleted, and who have none now: {f.olc_zones_cleared or 'none'}", ""]
    lines += [f"Rooms' resets run as before (as many, in a zone of the same lifespan and reset mode): "
              f"{f.resets_checked}", ""]  # fmt: skip
    lines += _listed("Resets not run as before (each stops the migration)", f.resets_wrong)
    return lines


def report_text(done: Migrated) -> str:
    lines = [f"dbat.migrate {done.old} {done.new}", "", summary(done), ""]
    lines += _listed("What the old files had that the game can't use", done.converted)
    if done.commoners:
        lines += [f"Commoners, as the game has always loaded them: {len(done.commoners)} mobs had a sensei it doesn't "
                  "know (" + ", ".join(f"#{n}" for n in done.commoners) + ")", ""]  # fmt: skip
    if done.imported is not None:
        lines += ["The import:", f"  planet flags: {done.imported.planets.text()}"]
        lines += [f"  landing: {done.imported.landing.text()}", f"  houses: {done.imported.save_rooms.text()}"]
        lines += [f"  named places: {done.imported.named_places} made from the old code's rooms", ""]
    if done.applied is not None:
        a = done.applied
        lines += [
            f"The spec: {a.zones_made} zones made, {a.parents_set} parents and {a.settings_set} zones' settings set, "
            f"{a.rooms_moved} rooms moved, {a.rooms_deleted} deleted",
            "",
        ]
        lines += _listed("Rooms moved", a.moved)
        lines += _listed("Script lines changed", a.scripts)
        lines += _listed("Wrong in the spec", a.problems)
    if done.settled is not None:
        lines += _listed("In a deleted room, now where mortals start", done.settled.to_start)
        lines += _listed("Kept in a deleted room", done.settled.blocked)
    if (r := done.rewritten) is not None:
        lines += _listed("Naming a deleted room (each stops the migration)", r.blocked)
        lines += _listed("Naming a room now a tile, rewritten", r.rewritten)
        lines += _listed("Naming a room now a tile, left as it was (it can't name a tile)", r.left)
        lines += [f"Rooms' triggers now their tiles' too: {r.triggers_moved or 'none'}", ""]
    if done.counts:
        lines += ["The world: " + ", ".join(f"{n} {kind.replace('_', ' ')}" for kind, n in done.counts.items()), ""]
    if done.state:
        lines += ["The state: " + ", ".join(f"{n} {kind.replace('_', ' ')}" for kind, n in done.state.items()), ""]
    if (o := done.owned) is not None:
        lines += [
            f"Whose the players are: {o.by_slots} by the account whose slots list them, {o.by_file} by their file "
            f"(listed by two accounts, or by none); {o.left_out} no account has, left out with what is theirs",
            "",
        ]
        if o.unowned:
            unowned = ", ".join(f"{n} {kind}" for kind, n in o.unowned.items())
            lines += [f"A player's, with no player, left out: {unowned}", ""]
        lines += _listed("Whose account can't be told (each stops the migration)", o.blocked)
    if done.accounts is not None:
        lines += [f"The accounts: {done.accounts.accounts}, with {done.accounts.customs} customs", ""]
        lines += _listed("Left out of the accounts", done.accounts.left_out)
    if (h := done.pods_and_houses) is not None:
        lines += _pods_and_houses(h)
    if done.regions:
        lines += ["Regions made Areas:", ""]
        for region in done.regions:
            lines += _region(region)
    if (m := done.space) is not None:
        lines += _space(m)
    if (z := done.rezoned) is not None:
        lines += zones_text(z)
    if (f := done.finished) is not None:
        lines += _finished(f, done.marks_cleared)
    if not done.stopped:
        lines += _listed("What the game's boot found wrong", done.check)
    if (p := done.players) is not None:
        lines += [
            f"The players, loaded as the login loads them: {p.loaded}, carrying {p.objects} objects of the "
            f"{p.records} their rent files hold",
            "",
        ]
        lines += _listed("Players the boot cleans out, as at every boot (deleted, or away too long)", p.cleaned)
        lines += _listed("In the player index with no player file", p.no_file)
        lines += _listed("A player file the player index doesn't name (no one can log in as them)", p.not_indexed)
        lines += _listed("Players whose file couldn't be read", p.not_loaded)
        lines += _listed("Players whose place is gone (they enter where mortals start)", p.at_start)
    if done.zones:
        lines.append("The zones:")
        for z in done.zones:
            parent = f", in #{z.parent}" if z.parent is not None else ""
            planet = f", the planet {z.planet!r}" if z.planet is not None else ""
            lines.append(f"  #{z.number} {z.name}{parent}{planet}: {z.rooms} rooms")
        lines.append("")
    return "\n".join(lines)
