"""The game's state as files (the migration's M2a): read_state_files() reads a data folder's player files (the player
index, each player's file, aliases, script variables, introductions and sense memory, and the lockout list), as the
game before M2 wrote them, for dbat.import_state to put in the database; write_state_files() writes the database's
back out as those files, as the game wrote them (dbat.export, and the harness before it compares them)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import cast

from pydantic import BaseModel

from dbat.consts import INDEX_FILE, LIB_PLRFILES
from dbat.legacy import aliases, player_index, script_vars, senses
from dbat.storage import character_json as cj
from dbat.storage.files import open_text, read, replace
from dbat.storage.paths import PlayerFile, player_file
from dbat.storage.players import lockout_path
from dbat.storage.world_store import WorldKind, WorldStore

__all__ = ["read_state_files", "write_state_files"]

_INDEX = f"{LIB_PLRFILES}{INDEX_FILE}"
# the files beside the introductions that aren't anyone's: the lockout list, and the toplist (etc's, a file still)
_NOT_INTROS = frozenset({lockout_path(), player_file(PlayerFile.INTRO, "toplist")})
_KINDS: dict[WorldKind, PlayerFile] = {
    "characters": PlayerFile.PLAYER,
    "aliases": PlayerFile.ALIAS,
    "variables": PlayerFile.VARIABLES,
    "intros": PlayerFile.INTRO,
    "senses": PlayerFile.SENSE,
}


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


def read_state_files(data: Path) -> dict[WorldKind, list[BaseModel]]:
    """A data folder's player files as documents; LoadError if one can't be read."""
    found: dict[WorldKind, list[BaseModel]] = {}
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
    return found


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
    lockout = cast("list[cj.LockoutDocument]", store.all("lockout"))
    path = data / (lockout_path() or "")
    if lockout:
        _write(path, cj.lockout_text(lockout[0]))
    elif path.is_file():
        os.remove(path)
