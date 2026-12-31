"""The world in the database (the migration's M1): zones with their rooms, Areas, the Structures' and Vehicles'
prototypes, and the content (mobs, objects, shops, guilds, triggers), each kind's documents (dbat.storage.world_json and
content_json) as tables by dbat.database.documents. `SqlWorld` is what the game boots from and saves to, through
dbat.storage.world."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import BaseModel
from sqlalchemy import Column, Engine, Integer, Table, Text, delete, insert, select
from sqlalchemy.dialects.sqlite import insert as upsert

from dbat.database.documents import Ref, Spec, build, read_all, read_one, remove, replace_range, write, write_all
from dbat.database.state import STATE_KINDS
from dbat.database.tables import metadata
from dbat.storage.content_json import BuysFile as BuysFile_
from dbat.storage.content_json import (
    GuildFile,
    MobAffectFile,
    MobPrototypeFile,
    ObjectAffectFile,
    ObjectPrototypeFile,
    ShopFile,
    SpellFile,
    TriggerPrototypeFile,
)
from dbat.storage.etc_json import (
    ContextHelpDocument,
    ContextHelpFile,
    InvalidNameFile,
    InvalidNamesDocument,
    LevelClassFile,
    LevelsDocument,
)
from dbat.storage.game_json import (
    AssemblyDocument,
    ComponentFile,
    ConfigDocument,
    HelpDocument,
    SocialDocument,
    TextPageDocument,
)
from dbat.storage.world_json import (
    AreaFile,
    DoorFile,
    ExitFile,
    ExtraFile,
    GiveFile,
    LandingSiteFile,
    MobFile,
    NamedPlaceFile,
    ObjectFile,
    OverrideFile,
    PutFile,
    RemoveFile,
    RoomFile,
    ShapeFile,
    StructurePrototypeFile,
    TriggerFile,
    VariableFile,
    VehiclePrototypeFile,
    WearFile,
    ZoneFile,
)
from dbat.storage.world_store import WorldKind

__all__ = ["KINDS", "SqlWorld", "WorldKind", "counters", "metadata"]  # (metadata: the accounts' tables and these)

_PLACES = frozenset({"to", "fail_room", "total_fail_room"})
_TRIGGERS = {"triggers": Ref("triggers")}
_GONE_WITH_IT = Ref("objects", ondelete="CASCADE")
_CAPSULE = Ref("objects", ondelete="SET NULL")  # a prototype's capsule deleted: it is deployed from none


def _exits(table: str) -> Spec:
    return Spec(table, ExitFile, key=None, places=_PLACES)


def _extras(table: str) -> Spec:
    return Spec(table, ExtraFile, key=None)


def _resets(table: str) -> Spec:
    """A room's or an Area's tile's resets, in order, each with what follows from it."""
    return Spec(
        table,
        (MobFile, ObjectFile, GiveFile, WearFile, PutFile, RemoveFile, DoorFile, TriggerFile, VariableFile),
        key=None,
        recursive="then",
        refs={  # a reset whose mob, object or trigger is deleted goes, with what follows from it
            "mob": Ref("mobs", ondelete="CASCADE"),
            "obj": Ref("objects", ondelete="CASCADE"),
            "trigger": Ref("triggers", ondelete="CASCADE"),
        },
    )


def _layout(table: str, singular: str, model: type[BaseModel], refs: dict[str, Ref] | None = None) -> Spec:
    """An Area's or a prototype's: its shapes and overrides, with their resets."""
    override = f"{singular}_overrides"
    return Spec(
        table,
        model,
        singular=singular,
        refs=refs or {},
        fixed={"format": 1},
        children={
            "shapes": Spec(f"{singular}_shapes", ShapeFile, key=None),
            "overrides": Spec(
                override,
                OverrideFile,
                key=None,
                refs=_TRIGGERS,
                children={
                    "exits": _exits(f"{override[:-1]}_exits"),
                    "extra_descriptions": _extras(f"{override[:-1]}_extras"),
                    "resets": _resets(f"{override[:-1]}_resets"),
                },
            ),
        },
    )


KINDS: dict[WorldKind, Spec] = {
    "triggers": Spec("triggers", TriggerPrototypeFile),
    "zones": Spec(
        "zones",
        ZoneFile,
        fixed={"format": 1},
        refs={"parent": Ref("zones", ondelete="SET NULL")},  # a zone deleted leaves those in it at the top
        unique=frozenset({"planet"}),  # one zone a planet
        places=frozenset({"orbit", "warp_point", "launch_from"}),  # a planet's (a room deleted: none)
        children={
            "rooms": Spec(
                "rooms",
                RoomFile,
                children={
                    "exits": _exits("room_exits"),
                    "extra_descriptions": _extras("room_extras"),
                    "resets": _resets("resets"),
                },
                refs=_TRIGGERS,
            ),
        },
    ),
    "areas": _layout("areas", "area", AreaFile, {"zone": Ref("zones")}),
    "landing_sites": Spec("landing_sites", LandingSiteFile, fixed={"format": 1}, places=frozenset({"at"})),
    # (its place as it's written, not a room's row: a room may be made after, as the drivers' scenes do)
    "named_places": Spec("named_places", NamedPlaceFile, key="name"),
    "structure_prototypes": _layout(
        "structure_prototypes", "structure_prototype", StructurePrototypeFile, {"capsule": _CAPSULE}
    ),
    "vehicle_prototypes": _layout(
        "vehicle_prototypes", "vehicle_prototype", VehiclePrototypeFile, {"capsule": _CAPSULE}
    ),
    "mobs": Spec(
        "mobs", MobPrototypeFile, children={"affects": Spec("mob_affects", MobAffectFile, key=None)}, refs=_TRIGGERS
    ),
    "objects": Spec(
        "objects",
        ObjectPrototypeFile,
        children={
            "extra_descriptions": _extras("object_extras"),
            "affects": Spec("object_affects", ObjectAffectFile, key=None),
            "spells": Spec("object_spells", SpellFile, key=None),
        },
        refs=_TRIGGERS,
    ),
    "shops": Spec(
        "shops",
        ShopFile,
        children={"buys": Spec("shop_buys", BuysFile_, key=None)},
        refs={"products": Ref("objects"), "keeper": Ref("mobs", ondelete="SET NULL")},
        places=frozenset({"rooms"}),
    ),
    "guilds": Spec("guilds", GuildFile, refs={"guildmaster": Ref("mobs", ondelete="SET NULL")}),
    # the game's tables, each saved whole: help and socials in their order (the help table's sorted at boot)
    "help": Spec("help_entries", HelpDocument, key=None, singular="help_entry"),
    "socials": Spec("socials", SocialDocument, key=None),
    "assemblies": Spec(
        "assemblies",
        AssemblyDocument,
        key="product",
        singular="assembly",
        children={  # a component whose object is deleted goes, as the boot would leave it out
            "components": Spec("assembly_components", ComponentFile, key=None, refs={"object": _GONE_WITH_IT})
        },
        refs={"product": Ref("objects", ondelete="CASCADE")},
    ),
    "config": Spec("config", ConfigDocument, key=None),  # one row: cedit's options
    "text_pages": Spec("text_pages", TextPageDocument, key="name"),
    # what the game only reads of etc (M2c), one of each
    "levels": Spec("level_tables", LevelsDocument, key=None,
                   children={"classes": Spec("level_classes", LevelClassFile, key=None)}),
    "context_help": Spec("context_help_lists", ContextHelpDocument, key=None,
                         children={"entries": Spec("context_help", ContextHelpFile, key=None)}),
    "invalid_names": Spec("invalid_name_lists", InvalidNamesDocument, key=None,
                          children={"names": Spec("invalid_names", InvalidNameFile, key=None)}),
}  # fmt: skip
_SPECS = KINDS | STATE_KINDS
for _spec in _SPECS.values():
    build(metadata, _spec)

counters = Table(  # the next number of a kind whose numbers are never used again (Areas, prototypes)
    "counters",
    metadata,
    Column("kind", Text, primary_key=True),
    Column("next", Integer, nullable=False),
)


class SqlWorld:
    """The world's documents in the database: each kind's read whole at boot, and each written as it's saved."""

    __slots__ = ("_engine",)

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def close(self, forked: bool = False) -> None:
        """Its connections closed (a game's, when it stops); forked, in a forked process, left to its parent."""
        self._engine.dispose(close=not forked)

    def all(self, kind: WorldKind) -> list[BaseModel]:
        """Every document of the kind, in number order."""
        with self._engine.begin() as connection:
            return read_all(connection, _SPECS[kind])

    def get(self, kind: WorldKind, key: int | str) -> BaseModel | None:
        """The document of the kind with that key (a number, or a player's name in lower case), or None."""
        with self._engine.begin() as connection:
            return read_one(connection, _SPECS[kind], key)

    def save(self, kind: WorldKind, documents: Sequence[BaseModel]) -> None:
        """Each document written, in place of the one with its number."""
        with self._engine.begin() as connection:
            write(connection, _SPECS[kind], documents)

    def save_range(self, kind: WorldKind, low: int, high: int, documents: Sequence[BaseModel]) -> None:
        """The documents numbered from low to high made these (a zone's content, saved whole)."""
        with self._engine.begin() as connection:
            replace_range(connection, _SPECS[kind], low, high, documents)

    def replace(self, kind: WorldKind, documents: Sequence[BaseModel]) -> None:
        """The kind's documents made these, whole (a table saved whole: help, socials, assemblies, the
        configuration)."""
        spec = _SPECS[kind]
        with self._engine.begin() as connection:
            connection.execute(delete(spec.t))
            write_all(connection, spec, documents)

    def delete(self, kind: WorldKind, number: int | str) -> None:
        with self._engine.begin() as connection:
            remove(connection, _SPECS[kind], number)

    def counter(self, kind: WorldKind) -> int | None:
        """The next number of the kind, if one has been kept."""
        with self._engine.begin() as connection:
            return connection.execute(select(counters.c.next).where(counters.c.kind == kind)).scalar()

    def set_counter(self, kind: WorldKind, following: int) -> None:
        with self._engine.begin() as connection:
            made = upsert(counters).values(kind=kind, next=following)
            connection.execute(made.on_conflict_do_update(index_elements=["kind"], set_={"next": following}))

    def replace_all(self, documents: Mapping[WorldKind, Sequence[BaseModel]], following: Mapping[WorldKind, int]
                    ) -> None:  # fmt: skip
        """The whole world made these documents and next numbers, in one go (an import)."""
        with self._engine.begin() as connection:
            for spec in KINDS.values():
                connection.execute(delete(spec.t))
            connection.execute(delete(counters).where(counters.c.kind.in_(list(KINDS))))
            for kind, docs in documents.items():
                write_all(connection, KINDS[kind], docs)
            if following:
                connection.execute(insert(counters), [{"kind": k, "next": n} for k, n in following.items()])

    def replace_state(self, documents: Mapping[WorldKind, Sequence[BaseModel]],
                      following: Mapping[WorldKind, int] | None = None) -> None:  # fmt: skip
        """The game's whole state made these documents and next numbers (the Structures' and Vehicles'), in one go (an
        import)."""
        with self._engine.begin() as connection:
            for spec in STATE_KINDS.values():
                connection.execute(delete(spec.t))
            connection.execute(delete(counters).where(counters.c.kind.in_(list(STATE_KINDS))))
            for kind, spec in STATE_KINDS.items():  # (in their order: the players before what is theirs)
                if kind in documents:
                    write_all(connection, spec, documents[kind])
            if following:
                connection.execute(insert(counters), [{"kind": k, "next": n} for k, n in following.items()])
