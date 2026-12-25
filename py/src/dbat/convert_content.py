"""Turns a world's old mob, object, shop, guild and trigger files (world/mob, obj, shp, gld and trg) into the JSON the
server loads, a file a zone of each kind (world/mobs/<zone>.json and the rest, storage/content_json.py), once:

    python -m dbat.convert_content DATA_DIR

Its zones must be converted first (python -m dbat.convert_world), since a zone's range says which file holds what.
Every record goes in, or none; and what was written is loaded and compared with the old files, field by field. Shut the
game down first.

The old files are left as they are, and the game no longer looks at them. To do it again, delete the five folders,
which also loses every change made to mobs, objects, shops, guilds and triggers since."""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import io
import os
import re
import shutil
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from dbat.consts import INDEX_FILE, MOB_PREFIX, ZONE_FILES, BootMode
from dbat.dg.program import Program
from dbat.entities.game_world import game_world_create
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.world import boot_index, content_folder, load_content_files, load_zone_files
from dbat.structs import GameWorld
from dbat.util.log import mud_log, set_logfile
lazy from dbat.storage import content_json  # lazy: pydantic

__all__ = ["ConvertFailed", "ConvertReport", "convert_content", "differences", "main", "read_old_content"]

_UNFINISHED = "world/content.new/"  # where the files are until they have been checked, a folder a kind

# what isn't the files': the world, the count of copies, the special procedure, a mob's memory; and what each load rolls
_NOT_COMPARED = frozenset({"world", "number", "func", "memory", "height", "weight", "real_abils", "aff_abils"})


class ConvertFailed(Exception):
    """Why nothing was converted."""


@dataclass(slots=True)
class ConvertReport:
    counts: dict[str, int] = field(default_factory=dict[str, int])  # by kind
    problems: list[str] = field(default_factory=list[str])  # what the old files had that the game couldn't use
    commoners: list[int] = field(default_factory=list[int])  # mobs whose sensei the game doesn't know: Commoners


# a mob whose sensei the game doesn't know, which it has always loaded as a Commoner, and which is saved as one
_COMMONER = re.compile(r"Invalid class -?\d+ for mob #(\d+)")


def read_old_content(g: GameWorld) -> None:
    """The old files' triggers, the zones (as JSON), and the old files' mobs, objects, shops and guilds, as the game
    loaded them. What can't be used is logged."""
    boot_index(g, BootMode.TRG)
    load_zone_files(g)
    for mode in (BootMode.MOB, BootMode.OBJ, BootMode.SHP, BootMode.GLD):
        boot_index(g, mode)


def _as_text(text: str) -> str:
    """Text as a file holds it and reads it back: what was never text is "�"."""
    return text if text.isascii() else text.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def _plain(v: object) -> object:
    """Everything a file says of a record, to compare."""
    if isinstance(v, Program):
        return [(ln.number, _as_text(ln.text)) for ln in v.lines]
    if isinstance(v, str):
        return _as_text(v)
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        return {f.name: _plain(getattr(v, f.name)) for f in dataclasses.fields(v) if f.name not in _NOT_COMPARED}
    if isinstance(v, list):
        return [_plain(x) for x in cast(list[object], v)]
    if isinstance(v, set):
        return sorted(str(x) for x in cast(set[object], v))
    return v


def _records(g: GameWorld) -> Iterator[tuple[str, object]]:
    yield from ((f"mob #{v}", p) for v, p in g.mob_prototypes.visit())
    yield from ((f"object #{v}", p) for v, p in g.object_prototypes.visit())
    yield from ((f"shop #{v}", p) for v, p in g.shops.visit())
    yield from ((f"guild #{v}", p) for v, p in g.guilds.visit())
    yield from ((f"trigger #{v}", p) for v, p in g.trigger_prototypes.visit())


def differences(a: GameWorld, b: GameWorld) -> list[str]:
    """What isn't the same about two worlds' mobs, objects, shops, guilds and triggers (text that was never text taken
    as written)."""
    ours = {k: _plain(r) for k, r in _records(a)}
    theirs = {k: _plain(r) for k, r in _records(b)}
    out: list[str] = []
    for key in sorted(ours.keys() | theirs.keys()):
        x, y = ours.get(key), theirs.get(key)
        if x is None or y is None:
            out.append(f"{key} is missing")
        elif x != y:
            assert isinstance(x, dict) and isinstance(y, dict)
            x, y = cast(dict[str, object], x), cast(dict[str, object], y)
            names = ", ".join(sorted(k for k in x.keys() | y.keys() if x.get(k) != y.get(k)))
            out.append(f"{key} differs ({names})")
    return out


def _not_text(g: GameWorld) -> list[str]:
    """The records with text that was never text, which is written as "�"."""

    def raw(v: object) -> bool:
        if isinstance(v, str):
            return _as_text(v) != v
        if isinstance(v, Program):
            return any(_as_text(ln.text) != ln.text for ln in v.lines)
        if dataclasses.is_dataclass(v) and not isinstance(v, type):
            return any(raw(getattr(v, f.name)) for f in dataclasses.fields(v) if f.name not in _NOT_COMPARED)
        if isinstance(v, list):
            return any(raw(x) for x in cast(list[object], v))
        return False

    return [f"{key}'s text has bytes that were never text, written as �" for key, r in _records(g) if raw(r)]


def _outside(g: GameWorld) -> list[str]:
    """The records in no zone's range, which no file would hold."""
    zones = list(g.zones.all())
    return [key for key, _ in _records(g) if not any(z.holds_number(int(key.rpartition("#")[2])) for z in zones)]


def _write(g: GameWorld) -> None:
    os.mkdir(_UNFINISHED)
    for kind in content_json.CONTENT_KINDS:
        folder = f"{_UNFINISHED}{kind}/"
        os.mkdir(folder)
        for zone in g.zones.all():
            path = f"{folder}{zone.number}.json"
            if not files.replace(path, content_json.content_dumps(g, kind, zone)):
                raise ConvertFailed(f"{path} can't be written")


def _convert(report: ConvertReport) -> None:
    """In the data folder, with the log going to report.problems."""
    old = game_world_create()
    read_old_content(old)
    outside = _outside(old)
    if outside:
        raise ConvertFailed(
            f"{len(outside)} are in no zone's range, so no file would hold them: {', '.join(outside[:5])}"
        )
    _write(old)
    new = game_world_create()
    load_content_files(new, "triggers", f"{_UNFINISHED}triggers/")
    load_zone_files(new)
    for kind in ("mobs", "objects", "shops", "guilds"):
        load_content_files(new, kind, f"{_UNFINISHED}{kind}/")
    wrong = differences(old, new)
    if wrong:
        shown = "; ".join(wrong[:5])
        raise ConvertFailed(f"{len(wrong)} things didn't come back as they are in the old files: {shown}")
    for problem in _not_text(old):
        mud_log(f"SYSERR: {problem}")
    report.counts = {
        "mobs": len(new.mob_prototypes),
        "objects": len(new.object_prototypes),
        "shops": len(new.shops),
        "guilds": len(new.guilds),
        "triggers": len(new.trigger_prototypes),
    }


def convert_content(data_dir: Path) -> ConvertReport:
    """ConvertFailed if it couldn't be, with nothing left behind."""
    if not (data_dir / MOB_PREFIX / INDEX_FILE).is_file():
        raise ConvertFailed(f"{data_dir} has no {MOB_PREFIX}{INDEX_FILE}: it isn't a data folder with the old files")
    if not (data_dir / ZONE_FILES).is_dir():
        raise ConvertFailed(
            f"{data_dir / ZONE_FILES} isn't there: convert the zones first (python -m dbat.convert_world)"
        )
    done = [content_folder(kind) for kind in content_json.CONTENT_KINDS if (data_dir / content_folder(kind)).exists()]
    if done:
        raise ConvertFailed(f"{data_dir / done[0]} is there already: this world's content has been converted")
    report = ConvertReport()
    log = io.StringIO()
    with contextlib.chdir(data_dir):
        shutil.rmtree(_UNFINISHED, ignore_errors=True)  # one that was cut short
        before = set_logfile(log)
        try:
            _convert(report)
            for kind in content_json.CONTENT_KINDS:
                os.rename(f"{_UNFINISHED}{kind}", content_folder(kind).rstrip("/"))
        except (LoadError, OSError) as e:
            for kind in content_json.CONTENT_KINDS:  # a rename that was done, undone
                shutil.rmtree(content_folder(kind), ignore_errors=True)
            raise ConvertFailed(str(e)) from e
        finally:
            set_logfile(before)
            shutil.rmtree(_UNFINISHED, ignore_errors=True)
    lines = (line.partition(" :: ")[2] for line in log.getvalue().splitlines())
    # (both loads tell of the same problems: once is enough)
    told = dict.fromkeys(x.removeprefix("SYSERR: ") for x in lines if x.startswith("SYSERR"))
    commoners = {line: _COMMONER.fullmatch(line) for line in told}
    report.problems = [line for line, commoner in commoners.items() if commoner is None]
    report.commoners = sorted(int(commoner[1]) for commoner in commoners.values() if commoner is not None)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.convert_content", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    args = parser.parse_args(argv)
    try:
        report = convert_content(args.data_dir)
    except ConvertFailed as e:
        print(f"Nothing was converted: {e}.", file=sys.stderr)
        return 1
    c = report.counts
    print(f"Converted {c['mobs']} mobs, {c['objects']} objects, {c['shops']} shops, {c['guilds']} guilds and "
          f"{c['triggers']} triggers.")  # fmt: skip
    if report.commoners:
        print(f"{len(report.commoners)} mobs had a sensei the game doesn't know, and are Commoners, as it loaded them.")
    for problem in report.problems:
        print(f"In the old files, {problem.rstrip('.')}.")
    print(
        f"They are in {args.data_dir / 'world'}/mobs, objects, shops, guilds and triggers. The old files, in world/mob,"
    )
    print("obj, shp, gld and trg, are as they were, and the game no longer reads them: keep them somewhere safe until")
    print("you're sure of the new ones.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
