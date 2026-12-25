"""The migration's rehearsal (python -m dbat.migrate --rehearse): the new database played, as dbat.harness.live plays
the fixture. Its world and state are written out as their files (dbat.export's), into a folder of their own beside
the database, with the old folder's accounts (user/) and surface map; dbat.harness.live puts those in a database of its
own, as the import does, and runs the real server and Portal on it, logging in, playing, through a copyover, a reboot
and a crash. The database and the old folder are only read; the folder is removed afterwards, unless TH_KEEP is set
(as dbat.harness.live keeps its own then)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from dbat.database.engine import open_database
from dbat.database.world import SqlWorld
from dbat.storage.state_files import write_state_files
from dbat.storage.world_files import write_world_files

__all__ = ["Rehearsed", "rehearse"]

_KEPT = ("user", "surface.map")  # what the old folder has that the database doesn't: the accounts' files, the map
_TIMEOUT = 3600  # seconds: the real data's world is booted five times


@dataclass(frozen=True)
class Rehearsed:
    ok: bool
    said: str  # what dbat.harness.live printed


def rehearse(old: Path, database: Path, web_port: int = 4567) -> Rehearsed:
    """The database at database (migrated from the old data folder old) played, as the module says."""
    if not (old / "surface.map").is_file():
        return Rehearsed(False, f"{old} has no surface.map, without which the server doesn't start")
    top = Path(tempfile.mkdtemp(prefix="dbat-rehearse.", dir=database.parent))
    try:
        data = top / "data"
        data.mkdir()
        for name in _KEPT:
            if (old / name).is_dir():
                shutil.copytree(old / name, data / name, symlinks=False)
            elif (old / name).is_file():
                shutil.copyfile(old / name, data / name)
        copy = top / "rehearsed.sqlite3"  # (a copy: opening a database may write beside it)
        shutil.copyfile(database, copy)
        store = SqlWorld(open_database(str(copy)))
        try:
            write_world_files(store, data)
            write_state_files(store, data)
        finally:
            store.close()
        run = subprocess.run(
            [sys.executable, "-m", "dbat.harness.live", "--world", str(data), str(web_port)],
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
            check=False,
        )
        return Rehearsed(run.returncode == 0, (run.stdout + run.stderr).strip())
    except OSError as e:
        return Rehearsed(False, f"the database couldn't be written out as files: {e}")
    except subprocess.TimeoutExpired:
        return Rehearsed(False, f"dbat.harness.live didn't finish in {_TIMEOUT // 60} minutes")
    finally:
        if not os.environ.get("TH_KEEP"):
            shutil.rmtree(top, ignore_errors=True)
