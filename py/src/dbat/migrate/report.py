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
        f"Migrated {len(done.zones)} zones, {rooms} rooms and {done.state.get('characters', 0)} players into "
        f"{done.new}; the boot found {len(done.check) or 'nothing'} wrong"
        + (
            f", and {len(done.players.not_loaded)} players couldn't be loaded"
            if done.players and done.players.not_loaded
            else ""
        )
        + "."
    )


def report_text(done: Migrated) -> str:
    lines = [f"dbat.migrate {done.old} {done.new}", "", summary(done), ""]
    lines += _listed("What the old files had that the game can't use", done.converted)
    if done.commoners:
        lines += [f"Commoners, as the game has always loaded them: {len(done.commoners)} mobs had a sensei it doesn't "
                  "know (" + ", ".join(f"#{n}" for n in done.commoners) + ")", ""]  # fmt: skip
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
    if done.settled is not None:
        lines += _listed("In a deleted room, now where mortals start", done.settled.to_start)
        lines += _listed("Kept in a deleted room", done.settled.blocked)
    if done.counts:
        lines += ["The world: " + ", ".join(f"{n} {kind.replace('_', ' ')}" for kind, n in done.counts.items()), ""]
    if done.state:
        lines += ["The state: " + ", ".join(f"{n} {kind.replace('_', ' ')}" for kind, n in done.state.items()), ""]
    if done.accounts is not None:
        lines += [f"The accounts: {done.accounts.accounts}, with {done.accounts.customs} customs", ""]
        lines += _listed("Left out of the accounts", done.accounts.left_out)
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
