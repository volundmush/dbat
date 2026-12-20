"""The players in the database (the migration's M2a), as tables made from their documents
(dbat.storage.character_json, dbat.database.documents): each player's file (with their skills, skill bonuses and
affects as rows), the player index in its order, and each player's aliases, script variables, introductions and sense
memory, and the lockout list.

They are the game's state, not its world: an import of the world (dbat.import_world) leaves them, and
dbat.import_state replaces them. They name one another and the world by what their files hold (names, numbers and
places as text), not by foreign keys: the files have entries without players, players without entries, places that
are no rooms now, and sense memory mixing players' ids with mobs' numbers. The migration (M8) converts them."""

from __future__ import annotations

from dbat.database.documents import Spec
from dbat.storage.character_json import (
    AffectFile,
    AliasesDocument,
    AliasFile,
    CharacterDocument,
    IntroFile,
    IntrosDocument,
    LockoutDocument,
    LockoutLine,
    PlayerEntryFile,
    PlayerIndexDocument,
    SensesDocument,
    SkillFile,
    VariableFile,
    VariablesDocument,
)
from dbat.storage.world_store import WorldKind

__all__ = ["STATE_KINDS"]

STATE_KINDS: dict[WorldKind, Spec] = {
    "characters": Spec(
        "characters",
        CharacterDocument,
        key="key",
        children={
            "skills": Spec("character_skills", SkillFile, key=None),
            "skill_bonuses": Spec("character_skill_bonuses", SkillFile, key=None),
            "affects": Spec("character_affects", AffectFile, key=None),
        },
    ),
    "player_index": Spec(
        "player_indexes",
        PlayerIndexDocument,
        key=None,
        singular="player_index",
        children={"players": Spec("player_index_entries", PlayerEntryFile, key=None)},
    ),  # one
    "aliases": Spec(
        "alias_lists", AliasesDocument, key="key", children={"aliases": Spec("aliases", AliasFile, key=None)}
    ),
    "variables": Spec(
        "variable_lists",
        VariablesDocument,
        key="key",
        children={"variables": Spec("player_variables", VariableFile, key=None)},
    ),
    "intros": Spec(
        "intro_lists", IntrosDocument, key="key", children={"introductions": Spec("introductions", IntroFile, key=None)}
    ),
    "senses": Spec("sense_lists", SensesDocument, key="key"),
    "lockout": Spec(
        "lockout_lists", LockoutDocument, key=None, children={"lines": Spec("lockout_lines", LockoutLine, key=None)}
    ),  # one
}
