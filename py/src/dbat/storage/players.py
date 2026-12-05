"""The players' files: the player index, each player's file, aliases, script variables, introductions and sense
memory, and the accounts with their customs (PYTHON_PORT.md §8.15).

Each kind of file is kept for a player or account in its directory, by the first letter of the name (dbat.storage.
paths.player_file()); the formats are dbat.legacy's player_index, pfile, aliases, script_vars, intros, senses and
accounts.
"""

from __future__ import annotations

import contextlib
import copy
import os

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
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag
from dbat.legacy import accounts, aliases, intros, pfile, player_index, script_vars, senses
from dbat.load_error import load_error
from dbat.storage import files
from dbat.storage.paths import PlayerFile, player_file, why_unreadable
from dbat.structs import GameWorld, account, affected_type, descriptor_data, script_data
from dbat.util.log import mud_log, mudlog
from dbat.vnum import raw_or_none

__all__ = [
    "account_exists",
    "append_custom",
    "create_customs",
    "create_intros",
    "create_senses",
    "delete_account",
    "delete_aliases",
    "delete_player_files",
    "delete_variables",
    "intro_known",
    "intro_name",
    "introduced_name",
    "load_index",
    "load_player",
    "locked_out",
    "lockout_names",
    "lockout_path",
    "read_account",
    "read_aliases",
    "read_customs",
    "read_variables",
    "remember_sensed",
    "save_index",
    "save_player",
    "save_variables",
    "sensed",
    "write_account",
    "write_aliases",
    "write_intro",
    "write_lockout",
]

_INDEX = f"{LIB_PLRFILES}{INDEX_FILE}"


# ---- the player index ------------------------------------------------------------------------------------------


def load_index(g: GameWorld) -> None:
    """plrfiles/index, into g.player_table."""
    try:
        reader = files.open_text(_INDEX)
    except load_error:
        g.top_of_p_table = -1
        mud_log("No player index file!  First new char will be IMP!")
        return
    g.player_table = player_index.loads(reader)
    if not g.player_table:
        g.top_of_p_table = -1
        return
    g.top_idnum = max([g.top_idnum, *(p.id for p in g.player_table)])
    g.top_of_p_file = g.top_of_p_table = len(g.player_table) - 1


def save_index(g: GameWorld) -> None:
    files.replace(_INDEX, player_index.dumps(g.player_table[: g.top_of_p_table + 1]), True)


def delete_player_files(name: str) -> None:
    """Every file kept for the player called name."""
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
    try:
        reader = files.open_text(path)
    except load_error:
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, "SYSERR: Couldn't open player file {}", path)
        return -1
    pfile.reset(ch)
    try:
        pfile.loads(ch, reader)
    except load_error as e:
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, "SYSERR: {}", e.text())
        return -1
    pfile.after_load(ch)
    return id_


def save_player(ch: Character) -> None:
    """Writes the vital data of a player to the player file, and updates their entry in the player index."""
    g = ch.world
    if ch.is_npc() or ch.pfilepos < 0:
        return
    # If ch->desc is not null, then we need to update some session data before saving.
    d = ch.desc
    if d is not None:
        if d.host:
            host = ch.host
            if not host or host == d.host:  # quirk: sets what is there
                ch.host = d.host
        # We only update the time.played and time.logon if the character is playing.
        if d.connected == ConnectionState.PLAYING:
            ch.time.played = ch.time.played + (g.now() - ch.time.logon)
            ch.time.logon = g.now()

    path = player_file(PlayerFile.PLAYER, ch.display_name())
    if path is None:
        return

    if ch.trp < ch.rp:
        ch.trp = ch.rp
    if d is not None and d.acct.user:
        from dbat.net.accounts import save_account

        save_account(d)

    # remove affects from eq and spells (from char_to_store)
    char_eq: list[tuple[WearSlot, Object]] = [
        (slot, ch.equipment.unequip(slot)) for slot in WearSlot if ch.equipment[slot] is not None
    ]
    tmp_aff: list[affected_type] = [
        copy.copy(ch.affected[i]) if i < len(ch.affected) else affected_type(bitvector=AffFlag.DONTUSE)  # type 0: none
        for i in range(MAX_AFFECT)
    ]

    save_variables(ch)

    if len(ch.affected) > MAX_AFFECT + 1:
        mud_log("SYSERR: WARNING: OUT OF STORE ROOM FOR AFFECTED TYPES!!!")

    # remove the affections so that the raw values are stored; otherwise the effects are doubled when the char logs
    # back in
    while ch.affected:
        ch.remove_affect(ch.affected[0])
    ch.reset_affected_abilities()

    files.replace(path, pfile.dumps(ch, tmp_aff), True)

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
    path = player_file(PlayerFile.ALIAS, ch.display_name())
    if path is None:
        return
    held = ch.aliases()
    if not held:
        if os.path.exists(path):
            os.remove(path)
        return
    files.replace(path, aliases.dumps(held), True)


def read_aliases(ch: Character) -> None:
    path = player_file(PlayerFile.ALIAS, ch.display_name())
    if path is None:
        return
    try:
        text = files.read(path)
    except OSError:
        if os.path.exists(path):
            mud_log("SYSERR: Couldn't open alias file '{}' for {}: {}", path, ch.display_name(), why_unreadable(path))
        return
    loaded = aliases.loads(text)
    held = ch.aliases()
    if held is not None:
        held[:] = loaded


def delete_aliases(name: str) -> None:
    path = player_file(PlayerFile.ALIAS, name)
    if path is not None:
        with contextlib.suppress(OSError):
            os.remove(path)


def read_variables(ch: Character) -> None:
    """Loads a character's saved variables."""
    if ch.script is not None:  # from inside the game, the vars aren't removed: don't make them again
        return
    ch.script = script_data()  # the script, which holds the vars, comes first: later calls to "remote" need one
    path = player_file(PlayerFile.VARIABLES, ch.display_name())
    try:
        if path is None:
            raise load_error("", 0, "")
        reader = files.open_text(path)
    except load_error:
        mud_log("{} had no variable file", ch.display_name())
        return
    for name, value, context in script_vars.loads(reader):
        ch.script.global_vars.set(name, value, context)


def save_variables(ch: Character) -> None:
    """Saves a character's variables out to disk."""
    g = ch.world
    if ch.script is None or ch.is_npc():  # no script, and so no variables, while the player is logging in
        return
    path = player_file(PlayerFile.VARIABLES, ch.display_name())
    if path is None:
        return
    variables = ch.script.global_vars
    if variables.empty():
        if os.path.exists(path):
            os.remove(path)
        return
    if not files.replace(path, script_vars.dumps(variables), True):
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, "SYSERR: Could not write player variable file {}.", path)


# ---- introductions and sense memory -------------------------------------------------------------------------------


def create_intros(ch: Character) -> None:
    path = player_file(PlayerFile.INTRO, ch.display_name())
    if path is None:
        return
    if not files.replace(path, intros.NEW_FILE, True):
        mud_log("ERROR: could not save user, {}, to filename, {}.", ch.display_name(), path)


def intro_known(ch: Character, vict: Character | None) -> int:
    """Whether ch knows vict by name (1, and always for an NPC), doesn't (0), or has no introductions file (2)."""
    if vict is None:
        return 0
    if ch.is_npc() or vict.is_npc():
        return 1
    path = player_file(PlayerFile.INTRO, ch.display_name())
    if path is None:
        create_intros(ch)
        return 2
    try:
        reader = files.open_text(path)
    except load_error:
        return 2
    if vict is ch:
        return 0
    return 1 if intros.knows(reader, vict.display_name()) else 0


def write_intro(ch: Character, vict: Character, name: str) -> None:
    """vict added to ch's introductions as name, in place of any naming of vict there already."""
    path = player_file(PlayerFile.INTRO, ch.display_name())
    if path is None:
        create_intros(ch)
        return
    try:
        reader = files.open_text(path)
    except load_error:
        return
    if not files.replace(path, intros.dumps(intros.entries(reader), vict.display_name(), name), True):
        mud_log("ERROR: could not save intro file, {}, to filename, {}.", ch.display_name(), path)


def introduced_name(ch: Character, vict: Character) -> str | None:
    """What ch's introductions call vict, or None (if none do, or ch has no file)."""
    path = player_file(PlayerFile.INTRO, ch.display_name())
    if path is None:
        return None
    try:
        reader = files.open_text(path)
    except load_error:
        return None
    return intros.called(reader, vict.display_name())


def intro_name(ch: Character, called: str) -> str:
    """For transfering money or doing things with an offline player: whose name ch knows by called, or "NOTHING"."""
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


def locked_out(name: str) -> bool:
    """Whether name is in the lockout file (characters locked out for rule violations)."""
    path = player_file(PlayerFile.INTRO, "lockout")
    if path is None:
        return False
    try:
        text = files.read(path)
    except OSError:
        return False
    return accounts.locked_out(text, name)


def create_senses(ch: Character) -> None:
    path = player_file(PlayerFile.SENSE, ch.display_name())
    if path is None:
        return
    if not files.replace(path, "0\n", True):
        mud_log("ERROR: could not save sense memory of, {}, to filename, {}.", ch.display_name(), path)


def _sense_id(vict: Character) -> int:
    """What a sense file remembers vict by: a mob's vnum, a player's id."""
    return raw_or_none(vict.mob_vnum()) if vict.is_npc() else vict.id


def sensed(ch: Character, vict: Character | None) -> int:
    """Whether ch has sensed vict before (1) or not (0), or has no sense file (2)."""
    if vict is None:
        mud_log("Noone.")
        return 0
    path = player_file(PlayerFile.SENSE, ch.display_name())
    if path is None:
        create_senses(ch)
        return 2
    try:
        reader = files.open_text(path)
    except load_error:
        return 2
    if vict is ch:
        return 0
    return 1 if _sense_id(vict) in senses.sensed(reader) else 0


def remember_sensed(ch: Character, vict: Character) -> None:
    """ch's sense memory with vict in it, remembered last."""
    path = player_file(PlayerFile.SENSE, ch.display_name())
    if path is None:
        create_senses(ch)
        return
    try:
        reader = files.open_text(path)
    except load_error:
        return
    if not files.replace(path, senses.dumps(senses.remembered(reader), _sense_id(vict)), True):
        mud_log("ERROR: could not save sense memory file, {}, to filename, {}.", ch.display_name(), path)


# ---- accounts and their customs -----------------------------------------------------------------------------------


def account_exists(name: str) -> bool:
    """Whether there is an account file by that name."""
    path = player_file(PlayerFile.ACCOUNT, name)
    if path is None:
        return False
    try:
        files.read(path)
    except OSError:
        return False
    return True


def read_account(name: str, a: account) -> bool | None:
    """name's account file read over a: True; False if it can't be read; None if there can be none (no name)."""
    path = player_file(PlayerFile.ACCOUNT, name)
    if path is None:
        return None
    try:
        text = files.read(path)
    except OSError:
        return False
    accounts.loads(text, a)
    return True


def account_path(name: str) -> str | None:
    return player_file(PlayerFile.ACCOUNT, name)


def write_account(name: str, a: account) -> bool:
    """Writes a to name's account file; False, and logged, if it couldn't."""
    path = player_file(PlayerFile.ACCOUNT, name)
    if path is None:
        return False
    if not files.replace(path, accounts.dumps(a), True):
        mud_log("ERROR: could not save user, {}, to filename, {}.", name, path)
        return False
    return True


def delete_account(name: str) -> bool:
    """Removes name's account file; False if there can be none (no name)."""
    path = player_file(PlayerFile.ACCOUNT, name)
    if path is None:
        return False
    with contextlib.suppress(OSError):
        os.remove(path)
    return True


def create_customs(d: descriptor_data) -> None:
    """The customs file of d's account, if it hasn't one."""
    if d.acct.customfile:
        return
    path = player_file(PlayerFile.CUSTOMS, d.acct.user)
    if path is None:
        return
    d.acct.customfile = True
    if not files.replace(path, "@D--@RUser @GC@gustom@Gs@D--@n\n", True):
        mud_log("ERROR: could not create custom file.")


def append_custom(user: str, short_description: str) -> None:
    """short_description added to the customs file of the account called user, without the lines that repeat the one
    before (which go as it is rewritten)."""
    path = player_file(PlayerFile.CUSTOMS, user)
    if path is None:
        mud_log("ERROR: Custom unable to be saved to user file!")
        return
    try:
        reader: object = files.open_text(path)
    except load_error:
        reader = None
    files.replace(path, accounts.customs_with(reader, short_description), True)  # type: ignore[arg-type]


def read_customs(name: str, for_another: bool) -> str | None:
    """The customs of the account called name, as shown (or None, logged, if they can't be read)."""
    path = player_file(PlayerFile.CUSTOMS, name)
    if path is None:
        mud_log("ERROR: Custom unable to be read from user file!")
        return None
    try:
        reader = files.open_text(path)
    except load_error:
        mud_log("ERROR: Custom file unable to be read!")
        return None
    return accounts.customs(reader, for_another)


def lockout_path() -> str | None:
    return player_file(PlayerFile.INTRO, "lockout")


def lockout_names(at_least: int = 0) -> list[str] | None:
    """The names in the lockout file (see dbat.legacy.accounts.lockout_names()); None if there's no file."""
    try:
        return accounts.lockout_names(files.open_text(lockout_path() or ""), at_least)
    except load_error:
        return None


def write_lockout(names: list[str]) -> bool:
    path = lockout_path()
    return path is not None and files.replace(path, "".join(f"{n}\n" for n in names))


def delete_variables(name: str) -> None:
    """The saved script variables of the player called name."""
    path = player_file(PlayerFile.VARIABLES, name)
    if path is None:
        return
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        mud_log("SYSERR: deleting variable file {}: {}", path, e.strerror or "")
