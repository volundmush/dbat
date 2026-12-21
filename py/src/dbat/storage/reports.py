"""The logs players write to staff, in the database (M2c): bugs, typos, ideas, requests and customs, an entry a row
(storage/etc_json.py's ReportLogDocument). Each was a file the game appended to (misc/bugs and the rest); the file
command shows its last lines."""

from __future__ import annotations

from typing import cast

from dbat.legacy import text_pages
from dbat.legacy.text import TextReader
from dbat.structs import GameWorld
from dbat.util.encoding import encode
lazy from dbat.storage import etc_json  # lazy: pydantic
lazy from dbat.storage.world import stored

__all__ = ["add_report", "report_lines", "report_size"]


def _log(g: GameWorld, name: str) -> etc_json.ReportLogDocument | None:
    return cast("etc_json.ReportLogDocument | None", g.world_store.get("reports", name))


def report_size(g: GameWorld, name: str) -> int:
    """How long the log is, in bytes, as its file was."""
    log = _log(g, name)
    return 0 if log is None else sum(len(encode(e.entry)) for e in log.entries)


def add_report(g: GameWorld, name: str, entry: str) -> bool:
    """An entry at the end of the log; False, and logged, if it couldn't be added."""
    log = _log(g, name) or etc_json.ReportLogDocument(name=name)
    log.entries.append(etc_json.ReportEntryFile(entry=entry))
    return stored(g, lambda: g.world_store.save("reports", [log]), f"SYSERR: Can't add to {name}.")


def report_lines(g: GameWorld, name: str, wanted: int) -> str | None:
    """The log's last lines, up to wanted, as the file command shows them; None if there's no such log."""
    log = _log(g, name)
    if log is None:
        return None
    return text_pages.last_lines(TextReader(etc_json.REPORT_LOGS[name], etc_json.report_log_text(log)), wanted)
