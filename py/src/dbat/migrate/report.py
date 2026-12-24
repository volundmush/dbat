"""The migration's report: what each step did and what stood in the way, as a text file beside the new database."""

from __future__ import annotations

from collections.abc import Iterable

from dbat.migrate.pipeline import Migrated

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
        f"Migrated {len(done.zones)} zones and {rooms} rooms into {done.new}; "
        f"the boot found {len(done.check) or 'nothing'} wrong."
    )


def report_text(done: Migrated) -> str:
    lines = [f"dbat.migrate {done.old} {done.new}", "", summary(done), ""]
    lines += _listed("What the old files had that the game can't use", done.converted)
    if done.imported is not None:
        lines += ["The import:", f"  planet flags: {done.imported.planets.text()}"]
        lines += [f"  landing: {done.imported.landing.text()}", f"  houses: {done.imported.save_rooms.text()}", ""]
    if done.applied is not None:
        a = done.applied
        lines += [
            f"The spec: {a.zones_made} zones made, {a.parents_set} parents and {a.settings_set} zones' settings set, "
            f"{a.rooms_moved} rooms moved, {a.rooms_deleted} deleted",
            "",
        ]
        lines += _listed("Wrong in the spec", a.problems)
        lines += _listed("Leading to a deleted room", a.blocked)
    if done.counts:
        lines += ["The world: " + ", ".join(f"{n} {kind.replace('_', ' ')}" for kind, n in done.counts.items()), ""]
    if not done.stopped:
        lines += _listed("What the game's boot found wrong", done.check)
    if done.zones:
        lines.append("The zones:")
        for z in done.zones:
            parent = f", in #{z.parent}" if z.parent is not None else ""
            planet = f", the planet {z.planet!r}" if z.planet is not None else ""
            lines.append(f"  #{z.number} {z.name}{parent}{planet}: {z.rooms} rooms")
        lines.append("")
    return "\n".join(lines)
