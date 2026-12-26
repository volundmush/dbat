"""The players in the database (the migration's M2a), and what is kept of objects (M2b: what players carry, what
lies in Save Rooms, and the Structures and Vehicles with what lies on their tiles), as tables made from their documents
(dbat.storage.character_json, dbat.database.documents): each player's file (with their skills, skill bonuses and
affects as rows), the player index in its order, and each player's aliases, script variables, introductions and sense
memory, and the lockout list. And the rest of etc (M2c): the clock, the toplist, the bans, the disabled commands,
the mail, the auction, the bulletin boards and the logs players write to.

They are the game's state, not its world: an import of the world (dbat.import_world) leaves them, and
dbat.import_state replaces them. A player is their account's (a foreign key to it, by its id: deleted with it), and a
player's aliases, variables, introductions, sense memory and what they carry are the player's (by the player's id:
deleted with them), though the documents name them (Ref.as_id); neither id is given out twice. The rest name one
another and the world by what their files hold (names, numbers and places as text), not by foreign keys: the player
index has entries without players, places may be no rooms now, and sense memory mixes players' ids with mobs'
numbers."""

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
from dbat.storage.etc_json import (
    AuctionDocument,
    AuctionLotFile,
    BanFile,
    BansDocument,
    BoardDocument,
    BoardMessageFile,
    BoardReaderFile,
    DisabledCommandFile,
    DisabledDocument,
    LetterFile,
    MailDocument,
    ReportEntryFile,
    ReportLogDocument,
    TimeDocument,
    ToplistDocument,
    ToplistPlaceFile,
)
from dbat.storage.kept_json import (
    KeptObjectFile,
    KeptStructureDocument,
    RentDocument,
    SavedRoomDocument,
    TileObjectsFile,
)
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


# a player's: their aliases, variables, introductions, sense memory and what they carry
_PLAYER = Ref("characters", "key", "CASCADE", as_id="character_id")

STATE_KINDS: dict[WorldKind, Spec] = {
    "characters": Spec(
        "characters",
        CharacterDocument,
        key="key",
        refs={"account": Ref("accounts", "key", "CASCADE", as_id="account_id", fold=True, shown="name")},
        autoincrement=True,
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
        "alias_lists",
        AliasesDocument,
        key="key",
        refs={"key": _PLAYER},
        children={"aliases": Spec("aliases", AliasFile, key=None)},
    ),
    "variables": Spec(
        "variable_lists",
        VariablesDocument,
        key="key",
        refs={"key": _PLAYER},
        children={"variables": Spec("player_variables", VariableFile, key=None)},
    ),
    "intros": Spec(
        "intro_lists",
        IntrosDocument,
        key="key",
        refs={"key": _PLAYER},
        children={"introductions": Spec("introductions", IntroFile, key=None)},
    ),
    "senses": Spec("sense_lists", SensesDocument, key="key", refs={"key": _PLAYER}),
    # what is kept (M2b): what players carry, what lies in Save Rooms, Structures and Vehicles
    "rents": Spec("rent_files", RentDocument, key="key", refs={"key": _PLAYER},
                  children={"objects": _objects("rented_objects")}),
    "saved_rooms": Spec("saved_rooms", SavedRoomDocument, key="room",
                        children={"objects": _objects("saved_room_objects")}),
    "structures": _kept("structures", "structure_prototypes"),
    "vehicles": _kept("vehicles", "vehicle_prototypes"),
    "lockout": Spec(
        "lockout_lists", LockoutDocument, key=None, children={"lines": Spec("lockout_lines", LockoutLine, key=None)}
    ),  # one
    # the rest of etc (M2c), one of each but the boards and the logs
    "time": Spec("game_clocks", TimeDocument, key=None),
    "toplist": Spec("toplists", ToplistDocument, key=None,
                    children={"places": Spec("toplist_places", ToplistPlaceFile, key=None)}),
    "bans": Spec("ban_lists", BansDocument, key=None, children={"bans": Spec("bans", BanFile, key=None)}),
    "disabled": Spec("disabled_lists", DisabledDocument, key=None,
                     children={"commands": Spec("disabled_commands", DisabledCommandFile, key=None)}),
    "mail": Spec("mailboxes", MailDocument, key=None, children={"letters": Spec("letters", LetterFile, key=None)}),
    "auction": Spec("auctions", AuctionDocument, key=None,
                    children={"lots": Spec("auction_lots", AuctionLotFile, key=None)}),
    "boards": Spec("boards", BoardDocument, key="board", children={
        "messages": Spec("board_messages", BoardMessageFile, key=None),
        "readers": Spec("board_readers", BoardReaderFile, key=None),
    }),
    "reports": Spec("report_logs", ReportLogDocument, key="name",
                    children={"entries": Spec("report_entries", ReportEntryFile, key=None)}),
}  # fmt: skip
