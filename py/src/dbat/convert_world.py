"""Turns a world's old zone and room files (world/zon and world/wld) into the JSON the server loads, a file a zone
(world/zones/<number>.json, storage/world_json.py), once:

    python -m dbat.convert_world DATA_DIR

Every zone and room goes in, or none; and what was written is loaded and compared with the old files, field by field.
Shut the game down first.

The old files are left as they are, and the game no longer looks at them. To do it again, delete world/zones, which
also loses every change made to rooms and zones since."""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import io
import os
import shutil
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from dbat.consts import INDEX_FILE, MINDEX_FILE, ZON_PREFIX, ZONE_FILES, BootMode
from dbat.entities import Room, Zone
from dbat.entities.game_world import game_world_create
from dbat.entities.resets import each_reset
from dbat.legacy.reset_commands import give_commands
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.world import boot_index, load_zone_files, read_index
from dbat.structs import GameWorld
from dbat.util.log import mud_log, set_logfile
lazy from dbat.storage import world_json  # lazy: pydantic

__all__ = ["ConvertFailed", "ConvertReport", "convert_world", "differences", "main"]

_UNFINISHED = "world/zones.new/"  # where the files are until they have been checked


class ConvertFailed(Exception):
    """Why nothing was converted."""


@dataclass(slots=True)
class ConvertReport:
    zones: int = 0
    rooms: int = 0
    resets: int = 0
    problems: list[str] = field(default_factory=list[str])  # what the old files had that the game couldn't use


def read_old_world(g: GameWorld) -> None:
    """The old files' zones and rooms, and their triggers; the reset commands made into the rooms' resets. What can't be
    used is logged."""
    boot_index(g, BootMode.ZON)
    boot_index(g, BootMode.TRG)
    boot_index(g, BootMode.WLD)
    for zone in g.zones.all():
        give_commands(zone, zone.commands_read, mud_log)
        zone.commands_read = []


def _room_fields(room: Room) -> dict[str, object]:
    """Everything a file says of a room."""
    out: dict[str, object] = {"zone": room.zone and room.zone.number}
    for name in ("name", "description", "sector_type", "room_flags", "resets", "proto_script", "gravity", "timed"):
        out[name] = getattr(room, name)
    out["extra descriptions"] = [(x.keyword, x.description) for x in room.ex_description]
    for way, e in room.exits.items():
        out[f"exit {way.label}"] = tuple(getattr(e, f.name) for f in dataclasses.fields(e))
    return out


def _zone_fields(zone: Zone) -> dict[str, object]:
    names = ("name", "builders", "bot", "top", "lifespan", "reset_mode", "min_level", "max_level", "zone_flags")
    return {name: getattr(zone, name) for name in names}


def _compared(what: str, ours: dict[int, dict[str, object]], theirs: dict[int, dict[str, object]]) -> Iterator[str]:
    for number in sorted(ours.keys() | theirs.keys()):
        x, y = ours.get(number), theirs.get(number)
        if x is None or y is None:
            yield f"{what} #{number} is missing"
        elif x != y:
            fields = ", ".join(sorted(k for k in x.keys() | y.keys() if x.get(k) != y.get(k)))
            yield f"{what} #{number} differs ({fields})"


def differences(a: GameWorld, b: GameWorld) -> list[str]:
    """What isn't the same about two worlds' zones and rooms."""
    zones = ({z.number.value: _zone_fields(z) for z in g.zones.all()} for g in (a, b))
    rooms = ({r.number.value: _room_fields(r) for _, r in g.rooms.visit()} for g in (a, b))
    return [*_compared("zone", *zones), *_compared("room", *rooms)]


def _write(g: GameWorld) -> None:
    """Every zone's file, and the list of those a mini-mud loads, if there is one, in the unfinished folder."""
    os.mkdir(_UNFINISHED)
    for zone in g.zones.all():
        path = f"{_UNFINISHED}{zone.number}.json"
        if not files.replace(path, world_json.dumps(zone)):
            raise ConvertFailed(f"{path} can't be written")
    if os.path.exists(f"{ZON_PREFIX}{MINDEX_FILE}"):
        names = [f"{name.removesuffix('.zon')}.json\n" for name in read_index(f"{ZON_PREFIX}{MINDEX_FILE}")]
        if not files.replace(f"{_UNFINISHED}{MINDEX_FILE}", "".join(names) + "$\n"):
            raise ConvertFailed("the mini-mud's list of zones can't be written")


def _convert(report: ConvertReport) -> None:
    """In the data folder, with the log going to report.problems."""
    old = game_world_create()
    read_old_world(old)
    _write(old)
    new = game_world_create()
    boot_index(new, BootMode.TRG)
    load_zone_files(new, _UNFINISHED)
    wrong = differences(old, new)
    if wrong:
        shown = "; ".join(wrong[:5])
        raise ConvertFailed(f"{len(wrong)} things didn't come back as they are in the old files: {shown}")
    report.zones, report.rooms = len(new.zones), len(new.rooms)
    report.resets = sum(1 for _, room in new.rooms.visit() for _ in each_reset(room.resets))


def convert_world(data_dir: Path) -> ConvertReport:
    """ConvertFailed if it couldn't be, with nothing left behind."""
    if not (data_dir / ZON_PREFIX / INDEX_FILE).is_file():
        raise ConvertFailed(f"{data_dir} has no {ZON_PREFIX}{INDEX_FILE}: it isn't a data folder with an old world")
    if (data_dir / ZONE_FILES).exists():
        raise ConvertFailed(f"{data_dir / ZONE_FILES} is there already: this world has been converted")
    report = ConvertReport()
    log = io.StringIO()
    with contextlib.chdir(data_dir):
        shutil.rmtree(_UNFINISHED, ignore_errors=True)  # one that was cut short
        before = set_logfile(log)
        try:
            _convert(report)
            os.rename(_UNFINISHED, ZONE_FILES)
        except (LoadError, OSError) as e:
            raise ConvertFailed(str(e)) from e
        finally:
            set_logfile(before)
            shutil.rmtree(_UNFINISHED, ignore_errors=True)
    lines = (line.partition(" :: ")[2] for line in log.getvalue().splitlines())
    # (both loads tell of a missing trigger: once is enough)
    report.problems = list(dict.fromkeys(x.removeprefix("SYSERR: ") for x in lines if x.startswith("SYSERR")))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.convert_world", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    args = parser.parse_args(argv)
    try:
        report = convert_world(args.data_dir)
    except ConvertFailed as e:
        print(f"Nothing was converted: {e}.", file=sys.stderr)
        return 1
    print(f"{report.zones} zones converted, with {report.rooms} rooms and {report.resets} resets.")
    for problem in report.problems:
        print(f"In the old files, {problem}.")
    print(f"They are in {args.data_dir / ZONE_FILES}. The old files, in world/zon and world/wld, are as they were, and")
    print("the game no longer reads them: keep them somewhere safe until you're sure of the new ones.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
