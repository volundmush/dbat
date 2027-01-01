"""Trying a zone layout in seconds: what it would do to a migrated database, without the two-minute migration.

    python -m dbat.migrate.zones_try DATABASE [LAYOUT] [--out FILE]

DATABASE is one `python -m dbat.migrate OLD NEW --no-layout` made (the database is read, never written); LAYOUT is
dbat/migrate/zones.toml if not given. It writes the report's Zones and Scripts and mobs by zone sections to FILE
(zones_try.txt beside the database): the new tree, where every room went and how, the leftovers, the timings and
planets changed, the zoneechoes, and the zones grown around STAY_ZONE mobs. World content only, no players."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import BaseModel

from dbat.database.engine import DatabaseError, open_database
from dbat.database.world import SqlWorld
from dbat.migrate.layout import LAYOUT_FILE, LayoutError, read_layout
from dbat.migrate.zones import Rezoned, study, zones_text
from dbat.storage.world_store import WorldKind

__all__ = ["main", "try_layout"]


def try_layout(database: Path, layout_file: Path) -> Rezoned:
    """What the layout would do to the database's world (read, never written); LayoutError if it is wrong alone."""
    layout = read_layout(layout_file)
    engine = open_database(str(database))
    try:
        store = SqlWorld(engine)
        kinds: tuple[WorldKind, ...] = ("zones", "areas", "triggers", "mobs")
        documents: dict[WorldKind, list[BaseModel]] = {kind: store.all(kind) for kind in kinds}
    finally:
        engine.dispose()
    return study(layout, documents)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.migrate.zones_try", description=(__doc__ or "").split(":")[0])
    parser.add_argument("database", type=Path, help="a database migrated without a layout (--no-layout)")
    parser.add_argument(
        "layout", type=Path, nargs="?", default=LAYOUT_FILE, help="the layout (dbat/migrate/zones.toml)"
    )
    parser.add_argument("--out", type=Path, help="where it goes (zones_try.txt beside the database)")
    args = parser.parse_args(argv)
    if not args.database.is_file():
        print(f"There is no database {args.database}.", file=sys.stderr)
        return 1
    try:
        done = try_layout(args.database.resolve(), args.layout)
    except LayoutError as e:
        print("The layout is wrong:\n" + "\n".join(f"  {p}" for p in e.problems), file=sys.stderr)
        return 1
    except DatabaseError as e:
        print(f"{e}.", file=sys.stderr)
        return 1
    out = args.out or args.database.with_name("zones_try.txt")
    text = [
        f"The zone layout {args.layout.name}, tried on {args.database.name} (python -m dbat.migrate.zones_try).",
        "",
    ]
    out.write_text("\n".join(text + zones_text(done)) + "\n", encoding="utf-8")
    if done.planned.problems:
        print(f"The layout is wrong for the world ({len(done.planned.problems)} problems): {out}.")
        return 1
    print(f"{len(done.zones)} zones, {len(done.planned.leftovers)} of them leftovers: {out}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
