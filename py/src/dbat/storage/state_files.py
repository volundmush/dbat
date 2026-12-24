"""The game's state as files (the migration's M2): read_state_files() reads a data folder's player files (the player
index, each player's file, aliases, script variables, introductions and sense memory, and the lockout list) and what
is kept of objects (rent files, house files: what Save Rooms keep now, and the Structures' and Vehicles'), and the
rest of etc (the clock, the mail, the boards and the rest: storage/etc_json.py), as the game before M2 wrote them, for
dbat.import_state to put in the database; write_state_files() writes the database's back out as those files, as
the game wrote them (dbat.export, and the harness before it compares them). The old etc/hcontrol isn't read here:
dbat.import_world makes its records' rooms Save Rooms."""

from __future__ import annotations

import os
from pathlib import Path
from typing import cast

from pydantic import BaseModel, ValidationError

from dbat.consts import BOARD_DIRECTORY, INDEX_FILE, LIB_HOUSE, LIB_PLRFILES, LIB_STRUCTURES, LIB_VEHICLES
from dbat.legacy import aliases, player_index, script_vars, senses
from dbat.load_error import LoadError
from dbat.storage import character_json as cj
from dbat.storage import etc_json, kept_json, structure_json, world_json
from dbat.storage.files import open_text, read, replace
from dbat.storage.paths import PlayerFile, player_file
from dbat.storage.players import lockout_path
from dbat.storage.world_store import WorldKind, WorldStore

__all__ = ["read_etc_files", "read_state_files", "write_etc_files", "write_state_files"]

_INDEX = f"{LIB_PLRFILES}{INDEX_FILE}"
# the files beside the introductions that aren't anyone's: the lockout list, and the toplist (etc's)
_NOT_INTROS = frozenset({lockout_path(), player_file(PlayerFile.INTRO, "toplist")})
_KINDS: dict[WorldKind, PlayerFile] = {
    "characters": PlayerFile.PLAYER,
    "aliases": PlayerFile.ALIAS,
    "variables": PlayerFile.VARIABLES,
    "intros": PlayerFile.INTRO,
    "senses": PlayerFile.SENSE,
    "rents": PlayerFile.RENT,
}
_STRUCTURES: dict[WorldKind, str] = {"structures": LIB_STRUCTURES, "vehicles": LIB_VEHICLES}


def _owned(data: Path, kind: PlayerFile) -> list[tuple[str, Path]]:
    """Each player's file of the kind in a data folder (in its buckets), by the name it has: whose it is."""
    out: list[tuple[str, Path]] = []
    top = data / kind.directory
    for bucket in sorted(p for p in top.iterdir() if p.is_dir()) if top.is_dir() else ():
        for path in sorted(bucket.iterdir()):
            if path.is_file() and path.suffix == f".{kind.suffix}" and not path.name.startswith("."):
                out.append((path.stem, path))
    return sorted(
        ((key, path) for key, path in out if str(path.relative_to(data)) not in _NOT_INTROS), key=lambda found: found[0]
    )  # (in their names' order, as the database gives them)


def _houses(data: Path) -> list[tuple[int, Path]]:
    top = data / LIB_HOUSE
    found = [(int(p.stem), p) for p in top.glob("*.house") if p.stem.lstrip("-").isdecimal()] if top.is_dir() else []
    return sorted(found)


def _numbered(data: Path, folder: str) -> list[tuple[int, Path]]:
    top = data / folder
    return sorted((int(p.stem), p) for p in top.glob("*.json") if p.stem.isdecimal()) if top.is_dir() else []


def _structure(path: Path, number: int) -> kept_json.KeptStructureDocument:
    try:
        f = structure_json.StructureFile.model_validate_json(read(str(path)))
    except ValidationError as e:
        raise LoadError(str(path), 0, str(e).splitlines()[0]) from None
    if f.number != number:
        raise LoadError(str(path), 0, f"holds #{f.number}: its name and its number must agree")
    return kept_json.kept_structure(f)


def read_state_files(data: Path) -> tuple[dict[WorldKind, list[BaseModel]], dict[WorldKind, int]]:
    """A data folder's player files and what it keeps of objects as documents, and the Structures' and Vehicles' next
    numbers; LoadError if one can't be read."""
    found: dict[WorldKind, list[BaseModel]] = {}
    following: dict[WorldKind, int] = {}
    index = data / _INDEX
    found["player_index"] = [cj.index_document(player_index.loads(open_text(str(index))))] if index.exists() else []
    found["characters"] = [cj.character_document(k, read(str(p))) for k, p in _owned(data, PlayerFile.PLAYER)]
    found["aliases"] = [cj.aliases_document(k, aliases.loads(read(str(p)))) for k, p in _owned(data, PlayerFile.ALIAS)]
    found["variables"] = [cj.variables_document(k, script_vars.loads(open_text(str(p))))
                          for k, p in _owned(data, PlayerFile.VARIABLES)]  # fmt: skip
    found["intros"] = [cj.intros_document(k, read(str(p))) for k, p in _owned(data, PlayerFile.INTRO)]
    found["senses"] = [
        cj.senses_document(k, senses.sensed(open_text(str(p)))) for k, p in _owned(data, PlayerFile.SENSE)
    ]
    lockout = data / (lockout_path() or "")
    found["lockout"] = [cj.lockout_document(read(str(lockout)))] if lockout.is_file() else []
    found["rents"] = [kept_json.rent_document(k, read(str(p))) for k, p in _owned(data, PlayerFile.RENT)]
    found["saved_rooms"] = [kept_json.saved_room_document(n, read(str(p))) for n, p in _houses(data)]
    for kind, folder in _STRUCTURES.items():
        found[kind] = [_structure(p, n) for n, p in _numbered(data, folder)]
        index = data / folder / "index.json"
        if index.is_file():
            following[kind] = world_json.index_loads(str(index), read(str(index)))
    found |= read_etc_files(data, state=True)
    return found, following


def _boards(data: Path) -> list[tuple[int, Path]]:
    top = data / BOARD_DIRECTORY
    return sorted((int(p.name), p) for p in top.iterdir() if p.is_file() and p.name.isdecimal()) if top.is_dir() else []


def read_etc_files(data: Path, *, state: bool) -> dict[WorldKind, list[BaseModel]]:
    """A data folder's etc files as documents (M2c): the game's (state: the clock, the toplist, the bans, the
    disabled commands, the mail, the auction, the boards and the logs players write to), or
    what it only reads (the level tables, the context help and the invalid names, the world's)."""
    found: dict[WorldKind, list[BaseModel]] = {}
    for kind, (path, document, _) in etc_json.ETC_FILES.items():
        if (kind in etc_json.WORLD_ETC) != state:
            at = data / path
            found[cast("WorldKind", kind)] = [document(read(str(at)))] if at.is_file() else []
    if state:
        found["boards"] = [etc_json.board_document(n, read(str(p)), int(p.stat().st_mtime)) for n, p in _boards(data)]
        found["reports"] = [
            _report_log(name, read(str(data / path)))
            for name, path in sorted(etc_json.REPORT_LOGS.items())
            if (data / path).is_file()
        ]  # (in the database's order: their names')
    return found


def _report_log(name: str, text: str) -> etc_json.ReportLogDocument:
    """A log's file as one entry, whole (its entries' bounds aren't the same in every log)."""
    return etc_json.ReportLogDocument(name=name, entries=[etc_json.ReportEntryFile(entry=text)] if text else [])


def _text(kind: WorldKind, document: BaseModel) -> str:
    match kind:
        case "characters":
            return cj.pfile_text(document)
        case "aliases":
            return aliases.dumps(cj.aliases_of(cast("cj.AliasesDocument", document)))
        case "variables":
            return cj.variables_text(cast("cj.VariablesDocument", document))
        case "intros":
            return cj.intros_text(cast("cj.IntrosDocument", document))
        case "rents":
            return kept_json.rent_text(cast("kept_json.RentDocument", document))
        case _:
            return cj.senses_text(cast("cj.SensesDocument", document))


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not replace(str(path), text, False):
        raise OSError(f"{path} can't be written")


def write_state_files(store: WorldStore, data: Path) -> None:
    """The database's players written to a data folder as their files, each kind's directory holding those alone (a
    file of a player or list that's gone is removed); OSError if one can't be written."""
    index = cast("list[cj.PlayerIndexDocument]", store.all("player_index"))
    if index:
        _write(data / _INDEX, player_index.dumps([cj.entry_of(e) for e in index[0].players]))
    elif (data / _INDEX).exists():
        os.remove(data / _INDEX)
    for kind, file_kind in _KINDS.items():
        written: set[Path] = set()
        for document in store.all(kind):
            path = data / cast("str", player_file(file_kind, cast("str", getattr(document, "key"))))  # noqa: B009
            _write(path, _text(kind, document))
            written.add(path)
        for _, path in _owned(data, file_kind):
            if path not in written:
                os.remove(path)
    _write_kept(store, data)
    write_etc_files(store, data, state=True)
    lockout = cast("list[cj.LockoutDocument]", store.all("lockout"))
    path = data / (lockout_path() or "")
    if lockout:
        _write(path, cj.lockout_text(lockout[0]))
    elif path.is_file():
        os.remove(path)


def _write_kept(store: WorldStore, data: Path) -> None:
    """What each Save Room keeps (house/<vnum>.house, as a house's file was) and the Structures' and Vehicles' (with
    their kind's index), each folder holding those alone."""
    written: set[Path] = set()
    for document in cast("list[kept_json.SavedRoomDocument]", store.all("saved_rooms")):
        path = data / LIB_HOUSE / f"{document.room:d}.house"
        _write(path, kept_json.kept_text(document))
        written.add(path)
    for _, path in _houses(data):
        if path not in written:
            os.remove(path)
    for kind, folder in _STRUCTURES.items():
        written = set()
        for document in cast("list[kept_json.KeptStructureDocument]", store.all(kind)):
            path = data / folder / f"{document.number:d}.json"
            text = kept_json.structure_file(document).model_dump_json(indent=2, exclude_defaults=True) + "\n"
            _write(path, text)
            written.add(path)
        for _, path in _numbered(data, folder):
            if path not in written:
                os.remove(path)
        following = store.counter(kind)
        if following is not None:
            _write(data / folder / "index.json", world_json.index_dumps(following))


def write_etc_files(store: WorldStore, data: Path, *, state: bool) -> None:
    """The database's etc files written to a data folder (the game's, or the world's: read_etc_files()), a file of
    a kind the database has none of removed; each board's file has the time it was saved as its own."""
    for kind, (path, _, text) in etc_json.ETC_FILES.items():
        if (kind in etc_json.WORLD_ETC) == state:
            continue
        found = store.all(cast("WorldKind", kind))
        if found:
            _write(data / path, text(found[0]))
        elif (data / path).is_file():
            os.remove(data / path)
    if not state:
        return
    written: set[Path] = set()
    for board in cast("list[etc_json.BoardDocument]", store.all("boards")):
        path = data / BOARD_DIRECTORY / f"{board.board:d}"
        _write(path, etc_json.board_text(board))
        os.utime(path, (board.saved_at, board.saved_at))
        written.add(path)
    for _, path in _boards(data):
        if path not in written:
            os.remove(path)
    logs = {cast("etc_json.ReportLogDocument", d).name: d for d in store.all("reports")}
    for name, path in etc_json.REPORT_LOGS.items():
        if name in logs:
            _write(data / path, etc_json.report_log_text(cast("etc_json.ReportLogDocument", logs[name])))
        elif (data / path).is_file():
            os.remove(data / path)
