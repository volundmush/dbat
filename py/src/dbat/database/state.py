"""The players in the database (the migration's M2a), and what is kept of objects (M2b: what players carry, what
lies in houses, and the Structures and Vehicles with what lies on their tiles), as tables made from their documents
(dbat.storage.character_json, dbat.database.documents): each player's file (with their skills, skill bonuses and
affects as rows), the player index in its order, and each player's aliases, script variables, introductions and sense
memory, and the lockout list.

They are the game's state, not its world: an import of the world (dbat.import_world) leaves them, and
dbat.import_state replaces them. They name one another and the world by what their files hold (names, numbers and
places as text), not by foreign keys: the files have entries without players, players without entries, places that
are no rooms now, and sense memory mixing players' ids with mobs' numbers. The migration (M8) converts them."""

from __future__ import annotations

from dbat.database.documents import Ref, Spec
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
from dbat.storage.content_json import ObjectAffectFile, SpellFile
from dbat.storage.kept_json import HouseDocument, KeptObjectFile, KeptStructureDocument, RentDocument, TileObjectsFile
from dbat.storage.world_json import ExtraFile
from dbat.storage.world_store import WorldKind

__all__ = ["STATE_KINDS"]


def _objects(table: str) -> Spec:
    """Object records, in their order, with their affects, extra descriptions and spells."""
    singular = table.removesuffix("s")
    return Spec(table, KeptObjectFile, key=None, children={
        "affects": Spec(f"{singular}_affects", ObjectAffectFile, key=None),
        "extra_descriptions": Spec(f"{singular}_extra_descriptions", ExtraFile, key=None),
        "spells": Spec(f"{singular}_spells", SpellFile, key=None),
    })  # fmt: skip


def _kept(table: str, prototypes: str) -> Spec:
    """Structures or Vehicles: of a prototype (one used can't be deleted), with what lies on their tiles."""
    singular = table.removesuffix("s")
    return Spec(table, KeptStructureDocument, refs={"prototype": Ref(prototypes)},
                children={"contents": Spec(f"{singular}_tiles", TileObjectsFile, key=None,
                                           children={"objects": _objects(f"{singular}_tile_objects")})})  # fmt: skip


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
    # what is kept (M2b): what players carry, what lies in houses, Structures and Vehicles
    "rents": Spec("rent_files", RentDocument, key="key", children={"objects": _objects("rented_objects")}),
    "houses": Spec("house_files", HouseDocument, key="room", children={"objects": _objects("house_objects")}),
    "structures": _kept("structures", "structure_prototypes"),
    "vehicles": _kept("vehicles", "vehicle_prototypes"),
    "lockout": Spec(
        "lockout_lists", LockoutDocument, key=None, children={"lines": Spec("lockout_lines", LockoutLine, key=None)}
    ),  # one
}
