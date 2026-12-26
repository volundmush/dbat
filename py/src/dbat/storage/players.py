"""The players: the player index, each player's file, aliases, script variables, introductions and sense memory,
and the lockout list, in the database (the migration's M2a: dbat.database.state, the documents of
dbat.storage.character_json); the *_file functions read the old files, as dbat.harness.files compares them with the
C++'s.

The game still makes and reads a player's file as dbat.legacy.pfile's text, and their other files as dbat.legacy's
aliases, script_vars, intros, senses and accounts read them: a document is what that text says, kept by name and
written back as it was. A player's documents are theirs by their name in lower case, as their files were; a player
with no document of a kind is one with no file of it.
"""

from __future__ import annotations

import copy
import os
from typing import cast

from dbat.consts import (
    INDEX_FILE,
    LIB_PLRFILES,
    MAX_AFFECT,
    AdminLevel,
    AffFlag,
    ConnectionState,
    LogLevel,
    PindexFlag,
    PlayerFlag,
    WearSlot,
)
from dbat.dg.scripts import ScriptData
from dbat.entities import Character, Object
from dbat.entities.affect import Affect
from dbat.entities.flags import has_flag
from dbat.legacy import accounts, aliases, intros, pfile, script_vars, senses
from dbat.legacy.text import TextReader
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.paths import PlayerFile, player_file, why_unreadable
from dbat.structs import GameWorld
from dbat.util.ctype import lower
from dbat.util.log import mud_log, mudlog
from dbat.vnum import raw_or_none
lazy from dbat.storage import character_json
lazy from dbat.storage.world import stored

__all__ = [
    "create_intros",
    "create_senses",
    "delete_aliases",
    "delete_player_files",
    "delete_variables",
    "intro_known",
    "intro_name",
    "intro_name_file",
    "introduced_name",
    "load_index",
    "load_player",
    "load_player_file",
    "locked_out",
    "locked_out_file",
    "lockout_names",
    "lockout_path",
    "read_aliases",
    "read_aliases_file",
    "read_variables",
    "read_variables_file",
    "remember_sensed",
    "save_index",
    "save_player",
    "save_variables",
    "sensed",
    "sensed_file",
    "write_aliases",
    "write_intro",
    "write_lockout",
]

_INDEX = f"{LIB_PLRFILES}{INDEX_FILE}"


def _key(name: str) -> str:
    """Whose a player's documents are: their name in lower case, as their files' names have it."""
    return lower(name)


# ---- the player index ------------------------------------------------------------------------------------------


def load_index(g: GameWorld) -> None:
    """The player index, into g.player_table."""
    document = _index_document(g)
    if document is None:
        g.top_of_p_table = -1
        mud_log("No player index file!  First new char will be IMP!")
        return
    g.player_table = [character_json.entry_of(e) for e in document.players]
    if not g.player_table:
        g.top_of_p_table = -1
        return
    g.top_idnum = max([g.top_idnum, *(p.id for p in g.player_table)])
    g.top_of_p_file = g.top_of_p_table = len(g.player_table) - 1


def _index_document(g: GameWorld) -> character_json.PlayerIndexDocument | None:
    found = g.world_store.all("player_index")
    return found[0] if found else None  # type: ignore[return-value]  (the one there is)


def save_index(g: GameWorld) -> None:
    document = character_json.index_document(g.player_table[: g.top_of_p_table + 1])
    stored(g, lambda: g.world_store.replace("player_index", [document]), f"SYSERR: Couldn't write {_INDEX}")


def delete_player_files(name: str, g: GameWorld | None = None) -> None:
    """Everything kept for the player called name: their documents, and their files still kept as files."""
    if g is not None:
        for kind in ("characters", "aliases", "variables", "intros", "senses", "rents"):  # (all with the first)
            stored(
                g, lambda kind=kind: g.world_store.delete(kind, _key(name)), f"SYSERR: Couldn't delete {name}'s {kind}"
            )
    for kind in dict.fromkeys(PlayerFile):  # (each kind once: rent and its old name were one file)
        path = player_file(kind, name)
        if path is not None and os.path.exists(path):
            os.remove(path)


# ---- a player's file ---------------------------------------------------------------------------------------------


def load_player(name: str, ch: Character) -> int:
    """Loads the player called name into ch: their place in the player index, or -1 if they couldn't be."""
    g = ch.world
    id_ = g.player_index(name)
    if id_ < 0:
        return -1
    path = player_file(PlayerFile.PLAYER, g.player_table[id_].name)
    if path is None:
        return -1
    document = g.world_store.get("characters", _key(g.player_table[id_].name))
    if document is None:
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, f"SYSERR: Couldn't open player file {path}")
        return -1
    return id_ if _load_text(ch, TextReader(path, character_json.pfile_text(document))) else -1


def load_player_file(name: str, ch: Character) -> int:
    """load_player() from the player's old file (plrfiles/<bucket>/<name>.plr)."""
    g = ch.world
    id_ = g.player_index(name)
    if id_ < 0:
        return -1
    path = player_file(PlayerFile.PLAYER, g.player_table[id_].name)
    if path is None:
        return -1
    try:
        reader = files.open_text(path)
    except LoadError:
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, f"SYSERR: Couldn't open player file {path}")
        return -1
    return id_ if _load_text(ch, reader) else -1


def _load_text(ch: Character, reader: TextReader) -> bool:
    pfile.reset(ch)
    try:
        pfile.loads(ch, reader)
    except LoadError as e:
        mudlog(ch.world, LogLevel.NORMAL, AdminLevel.GOD, True, f"SYSERR: {e.text()}")
        return False
    pfile.after_load(ch)
    return True


def save_player(ch: Character) -> None:
    """Writes the vital data of a player to the player file, and updates their entry in the player index."""
    g = ch.world
    if ch.is_npc() or ch.pfilepos < 0:
        return
    # If ch->desc is not null, then we need to update some session data before saving.
    d = ch.desc
    if d is not None:
        if d.host:
            ch.host = d.host
        # We only update the time.played and time.logon if the character is playing.
        if d.state == ConnectionState.PLAYING:
            ch.time.played = ch.time.played + (g.now() - ch.time.logon)
            ch.time.logon = g.now()

    path = player_file(PlayerFile.PLAYER, ch.display_name())
    if path is None:
        return

    if ch.trp < ch.rp:
        ch.trp = ch.rp
    if d is not None and d.account.user:
        ch.loguser = d.account.user  # (whose it is: kept when it is saved without a connection)
        d.save_account()

    # remove affects from eq and spells (from char_to_store)
    char_eq: list[tuple[WearSlot, Object]] = [
        (slot, ch.equipment.unequip(slot)) for slot in WearSlot if ch.equipment[slot] is not None
    ]
    tmp_aff: list[Affect] = [
        copy.copy(ch.affected[i]) if i < len(ch.affected) else Affect(bitvector=AffFlag.DONTUSE)  # type 0: none
        for i in range(MAX_AFFECT)
    ]

    if len(ch.affected) > MAX_AFFECT + 1:
        mud_log("SYSERR: WARNING: OUT OF STORE ROOM FOR AFFECTED TYPES!!!")

    # remove the affections so that the raw values are stored; otherwise the effects are doubled when the char logs
    # back in
    while ch.affected:
        ch.remove_affect(ch.affected[0])
    ch.reset_affected_abilities()

    document = character_json.character_document(_key(ch.display_name()), pfile.dumps(ch, tmp_aff))
    stored(g, lambda: g.world_store.save("characters", [document]), f"SYSERR: Couldn't write player file {path}")
    save_variables(ch)  # (after: they are the player's, who must be there first)

    # add spell and eq affections back in now
    for af in tmp_aff:
        if af.type:
            ch.add_affect(af)
    for slot, obj in char_eq:
        ch.equipment.equip(obj, slot)

    _update_index_entry(g, ch)


def _update_index_entry(g: GameWorld, ch: Character) -> None:
    """ch's entry in the player index, as they are now: saved if it changed."""
    id_ = g.player_index(ch.display_name())
    if id_ < 0:
        return
    p = g.player_table[id_]
    changed = False
    for field, value in (("level", ch.total_level()), ("admlevel", ch.admlevel), ("last", ch.time.logon),
                         ("played", ch.lastpl)):  # fmt: skip
        if getattr(p, field) != value:
            changed = True
            setattr(p, field, value)
    old_flags = p.flags
    p.flags = p.flags.with_flag(PindexFlag.DELETED, has_flag(ch, PlayerFlag.DELETED))
    p.flags = p.flags.with_flag(PindexFlag.NODELETE, has_flag(ch, PlayerFlag.NODELETE) or has_flag(ch, PlayerFlag.CRYO))
    p.flags = p.flags.with_flag(
        PindexFlag.NOWIZLIST, has_flag(ch, PlayerFlag.FROZEN) or has_flag(ch, PlayerFlag.NOWIZLIST)
    )
    if p.flags != old_flags or changed:
        save_index(g)


# ---- aliases and script variables ---------------------------------------------------------------------------------


def write_aliases(ch: Character) -> None:
    g = ch.world
    name = ch.display_name()
    if player_file(PlayerFile.ALIAS, name) is None:
        return
    held = ch.aliases()
    if not held:
        stored(g, lambda: g.world_store.delete("aliases", _key(name)), f"SYSERR: Couldn't delete {name}'s aliases")
        return
    document = character_json.aliases_document(_key(name), held)
    stored(g, lambda: g.world_store.save("aliases", [document]), f"SYSERR: Couldn't write {name}'s aliases")


def read_aliases(ch: Character) -> None:
    if player_file(PlayerFile.ALIAS, ch.display_name()) is None:
        return
    document = ch.world.world_store.get("aliases", _key(ch.display_name()))
    held = ch.aliases()
    if document is not None and held is not None:
        held[:] = character_json.aliases_of(document)  # type: ignore[arg-type]


def read_aliases_file(ch: Character) -> None:
    """read_aliases() from the player's old file (plralias/<bucket>/<name>.alias)."""
    path = player_file(PlayerFile.ALIAS, ch.display_name())
    if path is None:
        return
    try:
        text = files.read(path)
    except OSError:
        if os.path.exists(path):
            mud_log(f"SYSERR: Couldn't open alias file '{path}' for {ch.display_name()}: {why_unreadable(path)}")
        return
    loaded = aliases.loads(text)
    held = ch.aliases()
    if held is not None:
        held[:] = loaded


def delete_aliases(name: str, g: GameWorld) -> None:
    if player_file(PlayerFile.ALIAS, name) is not None:
        stored(g, lambda: g.world_store.delete("aliases", _key(name)), f"SYSERR: Couldn't delete {name}'s aliases")


def read_variables(ch: Character) -> None:
    """Loads a character's saved variables."""
    if ch.script is not None:  # from inside the game, the vars aren't removed: don't make them again
        return
    ch.script = ScriptData()  # the script, which holds the vars, comes first: later calls to "remote" need one
    document = None
    if player_file(PlayerFile.VARIABLES, ch.display_name()) is not None:
        document = ch.world.world_store.get("variables", _key(ch.display_name()))
    if document is None:
        mud_log(f"{ch.display_name()} had no variable file")
        return
    for v in cast("character_json.VariablesDocument", document).variables:
        ch.script.global_vars.set(v.name, v.value, v.context)


def read_variables_file(ch: Character) -> None:
    """read_variables() from the player's old file (plrvars/<bucket>/<name>.mem)."""
    if ch.script is not None:
        return
    ch.script = ScriptData()
    path = player_file(PlayerFile.VARIABLES, ch.display_name())
    try:
        if path is None:
            raise LoadError("", 0, "")
        reader = files.open_text(path)
    except LoadError:
        mud_log(f"{ch.display_name()} had no variable file")
        return
    for name, value, context in script_vars.loads(reader):
        ch.script.global_vars.set(name, value, context)


def save_variables(ch: Character) -> None:
    """Saves a character's variables."""
    g = ch.world
    if ch.script is None or ch.is_npc():  # no script, and so no variables, while the player is logging in
        return
    name = ch.display_name()
    path = player_file(PlayerFile.VARIABLES, name)
    if path is None:
        return
    variables = ch.script.global_vars
    if variables.empty():
        stored(g, lambda: g.world_store.delete("variables", _key(name)), f"SYSERR: Couldn't delete {path}.")
        return
    rows = [(v.name, v.value, v.context) for v in variables if not v.name.startswith("-")]
    document = character_json.variables_document(_key(name), rows)
    if not stored(g, lambda: g.world_store.save("variables", [document]), f"SYSERR: Couldn't save {path}"):
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, f"SYSERR: Could not write player variable file {path}.")


def delete_variables(name: str, g: GameWorld) -> None:
    """The saved script variables of the player called name."""
    if player_file(PlayerFile.VARIABLES, name) is not None:
        stored(g, lambda: g.world_store.delete("variables", _key(name)), f"SYSERR: deleting {name}'s variables")


# ---- introductions and sense memory -------------------------------------------------------------------------------


def _intros_text(ch: Character) -> tuple[str, str] | None:
    """ch's introductions, as their file had them, with the file's name; None if they have none."""
    path = player_file(PlayerFile.INTRO, ch.display_name())
    document = None if path is None else ch.world.world_store.get("intros", _key(ch.display_name()))
    return None if path is None or document is None else (path, character_json.intros_text(document))  # type: ignore[arg-type]


def _save_intros(ch: Character, text: str, failed: str) -> None:
    g = ch.world
    document = character_json.intros_document(_key(ch.display_name()), text)
    stored(g, lambda: g.world_store.save("intros", [document]), failed)


def create_intros(ch: Character) -> None:
    if player_file(PlayerFile.INTRO, ch.display_name()) is not None:
        _save_intros(ch, intros.NEW_FILE, f"ERROR: could not save user, {ch.display_name()}, to the database.")


def intro_known(ch: Character, vict: Character | None) -> int:
    """Whether ch knows vict by name (1, and always for an NPC), doesn't (0), or has no introductions (2)."""
    if vict is None:
        return 0
    if ch.is_npc() or vict.is_npc():
        return 1
    if player_file(PlayerFile.INTRO, ch.display_name()) is None:
        create_intros(ch)
        return 2
    held = _intros_text(ch)
    if held is None:
        return 2
    if vict is ch:
        return 0
    return 1 if intros.knows(TextReader(*held), vict.display_name()) else 0


def write_intro(ch: Character, vict: Character, name: str) -> None:
    """vict added to ch's introductions as name, in place of any naming of vict there already."""
    if player_file(PlayerFile.INTRO, ch.display_name()) is None:
        create_intros(ch)
        return
    held = _intros_text(ch)
    if held is None:
        return
    text = intros.dumps(intros.entries(TextReader(*held)), vict.display_name(), name)
    _save_intros(ch, text, f"ERROR: could not save intro file, {ch.display_name()}, to the database.")


def introduced_name(ch: Character, vict: Character) -> str | None:
    """What ch's introductions call vict, or None (if none do, or ch has none)."""
    held = _intros_text(ch)
    return None if held is None else intros.called(TextReader(*held), vict.display_name())


def intro_name(ch: Character, called: str) -> str:
    """For transfering money or doing things with an offline player: whose name ch knows by called, or "NOTHING"."""
    if ch.is_npc():
        return "NOTHING"
    held = _intros_text(ch)
    return "NOTHING" if held is None else accounts.intro_name(held[1], called)


def intro_name_file(ch: Character, called: str) -> str:
    """intro_name() from the player's old file (intro/<bucket>/<name>.itr)."""
    if ch.is_npc():
        return "NOTHING"
    path = player_file(PlayerFile.INTRO, ch.display_name())
    if path is None:
        return "NOTHING"
    try:
        text = files.read(path)
    except OSError:
        return "NOTHING"
    return accounts.intro_name(text, called)


def create_senses(ch: Character) -> None:
    g = ch.world
    if player_file(PlayerFile.SENSE, ch.display_name()) is None:
        return
    document = character_json.senses_document(_key(ch.display_name()), [0])
    failed = f"ERROR: could not save sense memory of, {ch.display_name()}, to the database."
    stored(g, lambda: g.world_store.save("senses", [document]), failed)


def _sense_id(vict: Character) -> int:
    """What a sense memory remembers vict by: a mob's vnum, a player's id."""
    return raw_or_none(vict.mob_vnum()) if vict.is_npc() else vict.id


def _sensed_ids(ch: Character) -> list[int] | None:
    document = ch.world.world_store.get("senses", _key(ch.display_name()))
    return None if document is None else list(document.sensed)  # type: ignore[attr-defined]


def sensed(ch: Character, vict: Character | None) -> int:
    """Whether ch has sensed vict before (1) or not (0), or has no sense memory (2)."""
    if vict is None:
        mud_log("Noone.")
        return 0
    if player_file(PlayerFile.SENSE, ch.display_name()) is None:
        create_senses(ch)
        return 2
    ids = _sensed_ids(ch)
    if ids is None:
        return 2
    if vict is ch:
        return 0
    return 1 if _sense_id(vict) in ids else 0


def sensed_file(ch: Character, vict: Character | None) -> int:
    """sensed() from the player's old file (sense/<bucket>/<name>.sen)."""
    if vict is None:
        mud_log("Noone.")
        return 0
    path = player_file(PlayerFile.SENSE, ch.display_name())
    if path is None:
        create_senses(ch)
        return 2
    try:
        reader = files.open_text(path)
    except LoadError:
        return 2
    if vict is ch:
        return 0
    return 1 if _sense_id(vict) in senses.sensed(reader) else 0


def remember_sensed(ch: Character, vict: Character) -> None:
    """ch's sense memory with vict in it, remembered last."""
    g = ch.world
    if player_file(PlayerFile.SENSE, ch.display_name()) is None:
        create_senses(ch)
        return
    ids = _sensed_ids(ch)
    if ids is None:
        return
    remembered = senses.sensed(TextReader("", senses.dumps(ids, _sense_id(vict))))
    document = character_json.senses_document(_key(ch.display_name()), remembered)
    failed = f"ERROR: could not save sense memory file, {ch.display_name()}, to the database."
    stored(g, lambda: g.world_store.save("senses", [document]), failed)


# ---- the lockout list ---------------------------------------------------------------------------------------------


def lockout_path() -> str | None:
    """Where the lockout list was kept, as a file (its messages name it so)."""
    return player_file(PlayerFile.INTRO, "lockout")


def _lockout_text(g: GameWorld) -> str | None:
    found = g.world_store.all("lockout")
    return character_json.lockout_text(found[0]) if found else None  # type: ignore[arg-type]


def locked_out(name: str, g: GameWorld) -> bool:
    """Whether name is in the lockout list (characters locked out for rule violations)."""
    text = _lockout_text(g)
    return text is not None and accounts.locked_out(text, name)


def locked_out_file(name: str) -> bool:
    """locked_out() from the old file (intro/K-O/lockout.itr)."""
    path = lockout_path()
    if path is None:
        return False
    try:
        text = files.read(path)
    except OSError:
        return False
    return accounts.locked_out(text, name)


def lockout_names(g: GameWorld) -> list[str] | None:
    """The names in the lockout list (see dbat.legacy.accounts.lockout_names()); None if there's no list."""
    text = _lockout_text(g)
    return None if text is None else accounts.lockout_names(TextReader(lockout_path() or "", text))


def write_lockout(g: GameWorld, names: list[str]) -> bool:
    document = character_json.lockout_document("".join(f"{n}\n" for n in names))
    return stored(g, lambda: g.world_store.replace("lockout", [document]), "SYSERR: Couldn't write the lockout list")
