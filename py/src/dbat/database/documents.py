"""Documents as rows (the migration's M1): a document kind (a pydantic model of dbat.storage) is a table, each of its
fields a column, and what it holds in lists a table of its own, each row knowing its parent and its place in the list.
A `Spec` says how: which field is the document's key, which hold other documents, which name another document (a
foreign key) and which name a place.

- A number, text, true or false, or one of some names is a column; a Triple (x, y, z) is three.
- A place (a room's number, or a tile as "#A2:59:399:2") is a room column, a foreign key to rooms, and the Grid's
  kind, number and coordinates: never both (a CHECK).
- A list of documents, or a dict of them by name (a room's exits by direction), is a child table; so is a list of
  places, or of numbers naming documents (a room's triggers).
- Anything else nested (a list of flags, a dict of values by name) is a JSON column, by name, never by place.

A foreign key is checked when the transaction commits (deferred), so a save may write what names each other in any
order. Saving a document changes its row in place (its id stays: what names it is untouched) and writes its children
again; deleting one takes its children with it (ON DELETE CASCADE). A foreign key may hold another row's id while the
document names that row (Ref.as_id: a player's aliases name the player, and are kept by the player's id)."""

from __future__ import annotations

import json
import re
import sqlite3
import types
import typing
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from operator import itemgetter
from typing import Any, Literal, Union, cast, get_args, get_origin

from pydantic import BaseModel
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    Connection,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    Table,
    Text,
    bindparam,
    delete,
    func,
    select,
    update,
)
from sqlalchemy.exc import DBAPIError

from dbat.entities.location import GridKind

__all__ = ["Ref", "Spec", "build", "place_text", "read_all", "read_one", "remove", "replace_range", "write",
           "write_all"]  # fmt: skip


@dataclass(frozen=True, slots=True)
class Ref:
    """A foreign key: the table, and the column (unique) a number names its row by; and what becomes of a row naming
    one that is deleted (none: the delete is refused). A list's rows naming it are always taken out of the list.

    With `as_id`, the document names the row by its column (a player's name, an account's) but the table keeps the
    row's id, in the column as_id names (character_id): written, the name is looked up (in lower case, if `fold`),
    and read, the row's `shown` column (its column, if none) is the document's. A name naming no row is kept as none
    (refused, if the field may not be none: a player's aliases need the player)."""

    table: str
    column: str = "number"
    ondelete: Literal["CASCADE", "SET NULL"] | None = None
    as_id: str | None = None
    fold: bool = False
    shown: str | None = None


@dataclass(slots=True)
class Spec:
    """A document kind as a table. `model` is its document, or a union's members told apart by `tag` (a reset's "do").
    `key` names its row (unique). A child table has its parent's id and its place in the list (and, a dict's, the name
    it has there, in `name`)."""

    table: str
    model: type[BaseModel] | tuple[type[BaseModel], ...]
    key: str | None = "number"
    singular: str = ""  # what its children call it: "room" (room_id); its table's name without the s if not given
    children: dict[str, Spec] = field(default_factory=dict[str, "Spec"])  # list or dict fields of documents
    refs: dict[str, Ref] = field(default_factory=dict[str, Ref])  # number fields (or lists of them) naming a row
    places: frozenset[str] = frozenset()  # place fields (or lists of them)
    unique: frozenset[str] = frozenset()  # fields no two rows may share (but for none), beside the key
    fixed: dict[str, object] = field(default_factory=dict[str, object])  # fields not kept, and what they're read as
    tag: str = "do"  # what tells a union's members apart
    recursive: str | None = None  # a field holding more of these (a reset's "then"), kept in this table
    autoincrement: bool = False  # ids never given out again, though the row with the highest is deleted (players')
    # made by build()
    table_obj: Table | None = None
    parent: Spec | None = None
    named: str | None = None  # a dict's child: the column of the names
    blockable: bool = False  # a dict's child whose items may be none (an override's blocked exit)
    lists: dict[str, Spec] = field(default_factory=dict[str, "Spec"])  # lists of places, or of references
    is_list: bool = False  # a list of places, or of references: one value a row
    blank: dict[str, None] = field(default_factory=dict[str, None])  # its own columns, each none (a union's rows)
    plans: dict[type[BaseModel], tuple[_Field, ...]] = field(
        default_factory=dict[type[BaseModel], "tuple[_Field, ...]"]
    )

    @property
    def models(self) -> tuple[type[BaseModel], ...]:
        return self.model if isinstance(self.model, tuple) else (self.model,)

    @property
    def t(self) -> Table:
        assert self.table_obj is not None, self.table
        return self.table_obj

    @property
    def owner(self) -> str:
        """Its column of its parent's id."""
        assert self.parent is not None
        return _id_column(self.parent)


def _id_column(spec: Spec) -> str:
    """What its children call its id: "room_id"."""
    return f"{spec.singular or spec.table.removesuffix('s')}_id"


type _How = Literal["fixed", "recursive", "child", "list", "place", "triple", "plain"]


@dataclass(frozen=True, slots=True)
class _Field:
    """How a model's field is kept, worked out once."""

    name: str
    how: _How
    optional: bool


def _plan(spec: Spec, model: type[BaseModel]) -> tuple[_Field, ...]:
    found = spec.plans.get(model)
    if found is None:
        out: list[_Field] = []
        for name, info in model.model_fields.items():
            bare, optional = _without_none(info.annotation)
            how: _How
            if name in spec.fixed:
                how = "fixed"
            elif name == spec.recursive:
                how = "recursive"
            elif name in spec.children:
                how = "child"
            elif name in spec.lists:
                how = "list"
            elif name in spec.places:
                how = "place"
            elif _is_triple(bare):
                how = "triple"
            else:
                how = "plain"
            out.append(_Field(name, how, optional))
        found = spec.plans[model] = tuple(out)
    return found


_TILE = re.compile(r"#([A-Z])(\d*)(?::(-?\d+):(-?\d+):(-?\d+))?")
_SCALARS: dict[type, type[Integer | Text | Boolean | Float[float]]] = {
    int: Integer,
    str: Text,
    bool: Boolean,
    float: Float,
}


# ---- the fields' kinds ----


def _without_none(annotation: Any) -> tuple[Any, bool]:
    """The annotation without None, and whether None was one of what it may be."""
    if get_origin(annotation) in (Union, types.UnionType):
        args = [a for a in get_args(annotation) if a is not type(None)]
        optional = len(args) < len(get_args(annotation))
        return (args[0] if len(args) == 1 else Union[tuple(args)]), optional  # noqa: UP007 (made at run time)
    return annotation, False


def _plain(annotation: Any) -> Any:
    """The type under an alias or an Annotated (a Triple)."""
    while True:
        if isinstance(annotation, typing.TypeAliasType):
            annotation = annotation.__value__
        elif get_origin(annotation) is typing.Annotated:
            annotation = get_args(annotation)[0]
        else:
            return annotation


def _is_triple(annotation: Any) -> bool:
    plain = _plain(annotation)
    return get_origin(plain) is tuple and get_args(plain) == (int, int, int)


def _scalar(annotation: Any) -> type[Integer | Text | Boolean | Float[float]] | None:
    plain = _plain(annotation)
    if plain in _SCALARS:
        return _SCALARS[plain]
    if get_origin(plain) is Literal:
        return _SCALARS[type(get_args(plain)[0])]
    return None


def _fields(spec: Spec) -> dict[str, Any]:
    """Each field the spec's model has (all its members', for a union) and keeps, with its annotation."""
    out: dict[str, Any] = {}
    for model in spec.models:
        for name, info in model.model_fields.items():
            if name not in spec.fixed and name != spec.recursive:
                out.setdefault(name, info.annotation)
    return out


# ---- the tables ----


def _fk(ref: Ref, name: str, *, nullable: bool = True, cycle: bool = False) -> Column[Any]:
    # (deferred: a save writes what it names in the same transaction, in any order; a cycle's, made after the tables,
    # so that they can be sorted: a zone's places name rooms, which are its children)
    deferred = ForeignKey(
        f"{ref.table}.{ref.column}", ondelete=ref.ondelete, deferrable=True, initially="DEFERRED", use_alter=cycle
    )
    return Column(name, Integer, deferred, nullable=nullable, index=True)


def _id_fk(ref: Ref, *, nullable: bool, unique: bool) -> Column[Any]:
    """A Ref's as_id column: the row's id (deferred, as _fk's)."""
    assert ref.as_id is not None
    deferred = ForeignKey(f"{ref.table}.id", ondelete=ref.ondelete, deferrable=True, initially="DEFERRED")
    return Column(ref.as_id, Integer, deferred, nullable=nullable, unique=unique or None, index=True)


_IN_LIST = Ref("rooms", ondelete="CASCADE")  # a room deleted leaves a list of places
_LEADS_NOWHERE = Ref("rooms", ondelete="SET NULL")  # an exit to a room deleted leads nowhere


def _place_columns(table: str, prefix: str, nullable: bool, in_list: bool = False) -> list[Any]:
    p = f"{prefix}_"
    columns: list[Any] = [
        _fk(_IN_LIST if in_list else _LEADS_NOWHERE if nullable else Ref("rooms"), f"{p}room", cycle=table == "zones"),
        Column(f"{p}grid", Text),  # "area", "structure", "vehicle"
        Column(f"{p}grid_number", Integer),  # none: the one it's in (a prototype's own tiles)
        Column(f"{p}x", Integer),
        Column(f"{p}y", Integer),
        Column(f"{p}z", Integer),
        CheckConstraint(f"{p}room IS NULL OR {p}grid IS NULL", name=f"{table}_{prefix}_one_place"),
    ]
    if not nullable:
        somewhere = f"{p}room IS NOT NULL OR {p}grid IS NOT NULL"
        columns.append(CheckConstraint(somewhere, name=f"{table}_{prefix}_somewhere"))
    return columns


def _owned(spec: Spec, parent: Spec) -> list[Any]:
    """A child's columns that say whose it is and where in its list."""
    spec.parent = parent
    return [
        Column(spec.owner, Integer, ForeignKey(f"{parent.table}.id", ondelete="CASCADE"), nullable=False, index=True),
        Column("position", Integer, nullable=False),
    ]


def build(metadata: MetaData, spec: Spec, parent: Spec | None = None) -> None:
    """The spec's table, and its children's, made in metadata."""
    columns: list[Any] = [Column("id", Integer, primary_key=True, autoincrement=True)]
    if parent is not None:
        columns += _owned(spec, parent)
    if spec.named is not None:
        columns.append(Column(spec.named, Text, nullable=False))
    if spec.blockable:
        columns.append(Column("blocked", Boolean, nullable=False))
    if spec.recursive is not None:
        columns.append(Column("parent_id", Integer, ForeignKey(f"{spec.table}.id", ondelete="CASCADE"), index=True))
    multi = len(spec.models) > 1
    if multi:
        columns.append(Column(spec.tag, Text, nullable=False))
    required: list[str] = []  # a blockable item's columns that only a blocked one is without
    for name, annotation in _fields(spec).items():
        if multi and name == spec.tag:
            continue
        bare, optional = _without_none(annotation)
        origin = get_origin(_plain(bare))
        nullable = optional or multi or spec.blockable
        if spec.blockable and not optional and name not in spec.children:
            if name in spec.places:
                required.append(f"({name}_room IS NOT NULL OR {name}_grid IS NOT NULL)")
            elif _is_triple(bare):
                required += [f"{name}_{axis} IS NOT NULL" for axis in "xyz"]
            else:
                required.append(f'"{name}" IS NOT NULL')
        if name in spec.children:
            child = spec.children[name]
            if optional:  # none, not an empty list: an override that doesn't change its tile's
                columns.append(Column(f"has_{name}", Boolean, nullable=False))
            if origin is dict:
                child.named = "name"
                child.blockable = _without_none(get_args(_plain(bare))[1])[1]
        elif name in spec.places and origin is list:
            spec.lists[name] = Spec(
                f"{_id_column(spec)[:-3]}_{name}", spec.models[0], key=None, places=frozenset({"place"})
            )
        elif name in spec.refs and origin is list:
            spec.lists[name] = Spec(
                f"{_id_column(spec)[:-3]}_{name}", spec.models[0], key=None, refs={"value": spec.refs[name]}
            )
        elif name in spec.places:
            columns += _place_columns(spec.table, name, nullable)
        elif name in spec.refs and spec.refs[name].as_id is not None:
            columns.append(_id_fk(spec.refs[name], nullable=nullable, unique=name == spec.key))
        elif name in spec.refs:
            columns.append(_fk(spec.refs[name], name, nullable=nullable))
        elif _is_triple(bare):
            columns += [Column(f"{name}_{axis}", Integer, nullable=nullable) for axis in "xyz"]
        elif (kind := _scalar(bare)) is not None:
            unique = name == spec.key or name in spec.unique
            columns.append(Column(name, kind, nullable=nullable, unique=unique or None, index=unique or None))
        else:
            columns.append(Column(name, JSON(none_as_null=True), nullable=nullable))
    if required:
        columns.append(CheckConstraint(f"blocked OR ({' AND '.join(required)})", name=f"{spec.table}_unless_blocked"))
    spec.table_obj = Table(spec.table, metadata, *columns, sqlite_autoincrement=spec.autoincrement)
    kept = {"id", "position", "blocked", "parent_id", spec.named, spec.owner if parent is not None else None}
    spec.blank = {c.name: None for c in spec.table_obj.columns if c.name not in kept}
    for child in spec.children.values():
        build(metadata, child, spec)
    for lst in spec.lists.values():
        lst.is_list = True
        columns = [Column("id", Integer, primary_key=True, autoincrement=True), *_owned(lst, spec)]
        if lst.places:
            columns += _place_columns(lst.table, "place", False, in_list=True)
        else:
            ref = lst.refs["value"]
            columns.append(_fk(Ref(ref.table, ref.column, "CASCADE"), "value", nullable=False))
        lst.table_obj = Table(lst.table, metadata, *columns)


# ---- places ----


def place_columns(prefix: str, v: int | str | None) -> dict[str, Any]:
    """A place's columns, from what a file holds; ValueError if it isn't a place."""
    p = f"{prefix}_"
    row: dict[str, Any] = {f"{p}{c}": None for c in ("room", "grid", "grid_number", "x", "y", "z")}
    if isinstance(v, int):
        row[f"{p}room"] = v
    elif isinstance(v, str):
        m = _TILE.fullmatch(v)
        kinds = {k.value: k for k in GridKind}
        if m is None or m[1] not in kinds:
            raise ValueError(f"{v!r} isn't a place")
        row[f"{p}grid"] = kinds[m[1]].name.lower()
        row[f"{p}grid_number"] = int(m[2]) if m[2] else None
        if m[3] is not None:
            row[f"{p}x"], row[f"{p}y"], row[f"{p}z"] = int(m[3]), int(m[4]), int(m[5])
        if place_text(row, prefix) != v:
            raise ValueError(f"{v!r} wouldn't be read back as it is")
    return row


def place_text(row: Mapping[str, Any], prefix: str) -> int | str | None:
    """A place's columns as a file holds it: a room's number, a tile as "#A2:59:399:2", or None."""
    p = f"{prefix}_"
    if row[f"{p}room"] is not None:
        return cast("int", row[f"{p}room"])
    if row[f"{p}grid"] is None:
        return None
    kind = GridKind[cast("str", row[f"{p}grid"]).upper()].value
    number = row[f"{p}grid_number"]
    text = f"#{kind}{'' if number is None else number}"
    if row[f"{p}x"] is not None:
        text += f":{row[f'{p}x']}:{row[f'{p}y']}:{row[f'{p}z']}"
    return text


# ---- writing ----


@dataclass(frozen=True, slots=True)
class _RowPlan:
    """A model's fields as its row's columns, sorted by how, worked out once."""

    plain: tuple[str, ...]
    places: tuple[str, ...]
    triples: tuple[str, ...]
    optional_children: tuple[str, ...]


_ROW_PLANS: dict[tuple[int, type[BaseModel]], _RowPlan] = {}


def _row_plan(spec: Spec, model: type[BaseModel]) -> _RowPlan:
    key = (id(spec), model)
    found = _ROW_PLANS.get(key)
    if found is None:
        fields = _plan(spec, model)
        found = _ROW_PLANS[key] = _RowPlan(
            tuple(f.name for f in fields if f.how == "plain"),
            tuple(f.name for f in fields if f.how == "place"),
            tuple(f.name for f in fields if f.how == "triple"),
            tuple(f.name for f in fields if f.how == "child" and f.optional),
        )
    return found


def _row(spec: Spec, doc: BaseModel) -> dict[str, Any]:
    """The columns of a document's own row (not its children's): those of every member of a union, the others none."""
    plan = _row_plan(spec, type(doc))
    held = doc.__dict__  # (pydantic keeps its fields there: faster than getattr, 40,000 rooms' exits at a time)
    row: dict[str, Any] = spec.blank | {name: held[name] for name in plan.plain}
    for name in plan.places:
        row |= place_columns(name, held[name])
    for name in plan.triples:
        x, y, z = held[name] or (None, None, None)
        row[f"{name}_x"], row[f"{name}_y"], row[f"{name}_z"] = x, y, z
    for name in plan.optional_children:
        row[f"has_{name}"] = held[name] is not None
    return row


def _items(held: object) -> Iterable[tuple[str | None, BaseModel | None]]:
    if isinstance(held, dict):
        return cast("dict[str, BaseModel | None]", held).items()
    return ((None, x) for x in cast("list[BaseModel]", held))


_CHUNK = 10_000  # numbers in one IN (...): SQLite takes at most 32,766 values a statement


def _chunks[T](xs: Sequence[T]) -> Iterable[Sequence[T]]:
    return (xs[i : i + _CHUNK] for i in range(0, len(xs), _CHUNK))


def _by_id(spec: Spec) -> dict[str, Ref]:
    """The spec's fields kept as another row's id (Ref.as_id)."""
    return {name: ref for name, ref in spec.refs.items() if ref.as_id is not None}


def _target(spec: Spec, ref: Ref) -> Table:
    return spec.t.metadata.tables[ref.table]


def _folded(ref: Ref, v: object) -> object:
    return v.lower() if ref.fold and isinstance(v, str) else v


def _ids_of(connection: Connection, spec: Spec, ref: Ref, names: Iterable[object]) -> dict[object, int]:
    """The ids of the rows of ref's table these name (folded, if it folds)."""
    target = _target(spec, ref)
    column = target.c[ref.column]
    wanted = sorted({_folded(ref, v) for v in names if v is not None}, key=str)
    found: dict[object, int] = {}
    for part in _chunks(wanted):
        found.update(connection.execute(select(column, target.c.id).where(column.in_(part))).tuples().all())
    return found


def _named_as_ids(connection: Connection, spec: Spec, rows: Sequence[dict[str, Any]]) -> None:
    """Each field naming a row by its id (Ref.as_id) made that id, in its column: none if no row is named so."""
    for name, ref in _by_id(spec).items():
        assert ref.as_id is not None
        ids = _ids_of(connection, spec, ref, (r[name] for r in rows))
        for r in rows:
            v = r.pop(name)
            r[ref.as_id] = None if v is None else ids.get(_folded(ref, v))


def _key_column(spec: Spec) -> tuple[Any, Any]:
    """What the spec's key is in SQL, and what it is read from (its table, or its table joined to the one it names)."""
    assert spec.key is not None
    ref = _by_id(spec).get(spec.key)
    if ref is None:
        return spec.t.c[spec.key], spec.t
    target = _target(spec, ref)
    return target.c[ref.column], spec.t.join(target, target.c.id == spec.t.c[cast("str", ref.as_id)])


def _ids_by_key(connection: Connection, spec: Spec, keys: Sequence[object]) -> dict[object, int]:
    """The ids of the rows there already with these keys."""
    column, source = _key_column(spec)
    found: dict[object, int] = {}
    for part in _chunks(keys):
        query = select(column, spec.t.c.id).select_from(source).where(column.in_(part))
        found.update(connection.execute(query).tuples().all())
    return found


def _owned_by(connection: Connection, table: Table, owner: str, owners: Sequence[int]) -> set[int]:
    """The ids of the rows of table that these rows own."""
    found: set[int] = set()
    for part in _chunks(owners):
        found.update(connection.execute(select(table.c.id).where(table.c[owner].in_(part))).scalars().all())
    return found


def _delete_ids(connection: Connection, table: Table, ids: Iterable[int]) -> None:
    for part in _chunks(sorted(ids)):
        connection.execute(delete(table).where(table.c.id.in_(part)))


def _raw_insert(connection: Connection, table: Table, rows: Sequence[Mapping[str, Any]]) -> None:
    """Rows, each with the same columns, inserted in one go through the driver itself (SQLAlchemy's work for each row
    is most of the time, for a zone's thousands of exits), with its JSON columns as JSON text."""
    names = list(rows[0])
    get = itemgetter(*names)
    values: list[tuple[Any, ...]] = [get(row) if len(names) > 1 else (get(row),) for row in rows]
    if json_at := [i for i, name in enumerate(names) if isinstance(table.c[name].type, JSON)]:
        values = [
            tuple(json.dumps(v) if i in json_at and v is not None else v for i, v in enumerate(row)) for row in values
        ]
    columns = ", ".join(f'"{name}"' for name in names)
    marks = ", ".join("?" for _ in names)
    raw = cast("sqlite3.Connection", connection.connection.driver_connection)
    statement = f'INSERT INTO "{table.name}" ({columns}) VALUES ({marks})'
    try:
        raw.executemany(statement, values)
    except sqlite3.Error as e:  # as SQLAlchemy's own would be: an IntegrityError for a constraint (one zone a planet)
        raise DBAPIError.instance(statement, None, e, sqlite3.Error, hide_parameters=True) from e


def _insert(connection: Connection, table: Table, rows: list[dict[str, Any]]) -> list[int]:
    """New rows, numbered on from the highest id, in one go: their ids, in order. (RETURNING would do it a row at a
    time, as SQLite doesn't promise its order. Inside the save's transaction: another program writing meanwhile makes
    the insert, and the save, fail.)"""
    if not rows:
        return []
    first = (connection.execute(select(func.max(table.c.id))).scalar() or 0) + 1
    if table.kwargs.get("sqlite_autoincrement"):  # (past the highest there has been: SQLite keeps it)
        raw = cast("sqlite3.Connection", connection.connection.driver_connection)
        kept = raw.execute("SELECT seq FROM sqlite_sequence WHERE name = ?", (table.name,)).fetchone()
        first = max(first, (kept[0] if kept else 0) + 1)
    ids = list(range(first, first + len(rows)))
    for row, id_ in zip(rows, ids, strict=True):
        row["id"] = id_
    _raw_insert(connection, table, rows)
    return ids


def _put(connection: Connection, spec: Spec, rows: list[dict[str, Any]], fresh: bool) -> tuple[list[int], list[int]]:
    """The rows written: those with the key of one there already (unless fresh: none has) in its place, the same row
    changed, so that nothing naming it notices; the others made. Their ids, in order, and those of the changed."""
    key = spec.key
    keys = [r[key] for r in rows] if key is not None else []
    there = {} if fresh or key is None else _ids_by_key(connection, spec, keys)
    by_id = _by_id(spec)
    if by_id:
        _named_as_ids(connection, spec, rows)
    new = [r for r, k in zip(rows, keys, strict=True) if k not in there] if key is not None and there else rows
    made_ids = iter(_insert(connection, spec.t, new))
    if key is None or not there:
        return list(made_ids), []
    unchanged = {key, by_id[key].as_id} if key in by_id else {key}  # (the key, or the id it is kept as)
    columns = [c for c in rows[0] if c not in unchanged]
    if columns:  # (a row of its key alone, a player's introductions, has nothing to change: only what it holds)
        changing = (
            update(spec.t).where(spec.t.c.id == bindparam("_id")).values({c: bindparam(f"_{c}") for c in columns})
        )
        changes = [
            {"_id": there[k], **{f"_{c}": r[c] for c in columns}} for r, k in zip(rows, keys, strict=True) if k in there
        ]
        connection.execute(changing, changes)
    ids = [there[k] if k in there else next(made_ids) for k in keys]
    return ids, list(there.values())


def _write(
    connection: Connection, spec: Spec, docs: Sequence[BaseModel], owners: Sequence[dict[str, Any]], fresh: bool
) -> list[int]:
    """The documents written, each with its owner's columns, a table's rows in one go, then their children's, a table
    at a time; their ids, in order. A document with a key keeps its row (and a child with one, as a room, its row
    whichever document had it): what names it stays as it is. Its children without a key are written again, and
    those with one that it no longer has are deleted."""
    if not docs:
        return []
    rows = [_row(spec, doc) | owner for doc, owner in zip(docs, owners, strict=True)]
    if spec.blockable:
        for row in rows:
            row["blocked"] = False
    ids, changed = _put(connection, spec, rows, fresh)
    me = _id_column(spec)
    if changed:  # what they held is written again
        for child in (*spec.children.values(), *spec.lists.values()):
            if child.key is None:
                _delete_ids(connection, child.t, _owned_by(connection, child.t, me, changed))
    for name, child in spec.children.items():
        kids: list[BaseModel] = []
        kid_owners: list[dict[str, Any]] = []
        blocked: list[dict[str, Any]] = []
        for doc, id_ in zip(docs, ids, strict=True):
            held = getattr(doc, name, None)
            for i, (label, x) in enumerate(_items(held) if held is not None else ()):
                extra: dict[str, Any] = {me: id_, "position": i}
                if label is not None:
                    extra["name"] = label
                if x is None:
                    blocked.append(extra | {"blocked": True})
                else:
                    kids.append(x)
                    kid_owners.append(extra)
        if blocked:
            _raw_insert(connection, child.t, blocked)
        if child.key is None:
            _write(connection, child, kids, kid_owners, True)
        else:  # (a room may come from another zone's document)
            had: set[int] = _owned_by(connection, child.t, me, changed) if changed else set()
            kept = _write(connection, child, kids, kid_owners, fresh)
            _delete_ids(connection, child.t, had - set(kept))  # deleted: what named them is told
    for name, lst in spec.lists.items():
        list_rows = [
            {me: id_, "position": i, **(place_columns("place", v) if lst.places else {"value": v})}
            for doc, id_ in zip(docs, ids, strict=True)
            for i, v in enumerate(cast("list[Any]", getattr(doc, name, None) or []))
        ]
        if list_rows:
            _raw_insert(connection, lst.t, list_rows)
    if spec.recursive is not None:
        inner: list[BaseModel] = []
        inner_owners: list[dict[str, Any]] = []
        for doc, owner, id_ in zip(docs, owners, ids, strict=True):
            below = {k: v for k, v in owner.items() if k not in ("position", "name", "parent_id")}
            for i, x in enumerate(cast("list[BaseModel]", getattr(doc, spec.recursive, None) or [])):
                inner.append(x)
                inner_owners.append(below | {"position": i, "parent_id": id_})
        _write(connection, spec, inner, inner_owners, True)
    return ids


def _top(spec: Spec, docs: Sequence[BaseModel]) -> list[dict[str, Any]]:
    return [{"parent_id": None} if spec.recursive is not None else {} for _ in docs]


def write_all(connection: Connection, spec: Spec, docs: Sequence[BaseModel]) -> None:
    """New documents written, into tables that have none with their keys (an import's)."""
    _write(connection, spec, docs, _top(spec, docs), True)


def write(connection: Connection, spec: Spec, docs: Sequence[BaseModel]) -> None:
    """The documents written, each in place of the one with its key, if there is one."""
    _write(connection, spec, docs, _top(spec, docs), False)


def remove(connection: Connection, spec: Spec, key: object) -> None:
    """The document with that key gone, with its children, and what named it told (as its Ref says)."""
    assert spec.key is not None
    column, source = _key_column(spec)
    if source is spec.t:
        connection.execute(delete(spec.t).where(column == key))
    else:
        named = select(spec.t.c.id).select_from(source).where(column == key)
        connection.execute(delete(spec.t).where(spec.t.c.id.in_(named)))


def replace_range(connection: Connection, spec: Spec, low: int, high: int, docs: Sequence[BaseModel]) -> None:
    """The documents whose keys are from low to high made these: each written in place of the one with its key, and
    the others in the range deleted."""
    assert spec.key is not None and spec.key not in _by_id(spec)
    keep = [getattr(doc, spec.key) for doc in docs]
    column = spec.t.c[spec.key]
    gone = connection.execute(select(spec.t.c.id).where(column.between(low, high), column.not_in(keep))).scalars()
    _delete_ids(connection, spec.t, gone.all())
    write(connection, spec, docs)


# ---- reading ----


def _converter(column: Column[Any]) -> Callable[[Any], Any] | None:
    """What a column's value is made into when read straight from SQLite: 0 and 1 as booleans (JSON is kept as its
    text, put into the document's text as it is)."""
    if isinstance(column.type, Boolean):
        return lambda v: None if v is None else bool(v)
    return None


def _leaf(spec: Spec) -> bool:
    """A child table holding nothing itself (a room's exits): each parent's rows read as one JSON array."""
    return (
        spec.parent is not None
        and not _by_id(spec)
        and not spec.children
        and not spec.lists
        and spec.recursive is None
        and (len(spec.models) == 1)
    )


def _place_sql(prefix: str) -> str:
    """A place's columns as a file holds it, in SQL (place_text())."""
    room, grid, number, x, y, z = (f'"{prefix}_{c}"' for c in ("room", "grid", "grid_number", "x", "y", "z"))
    kinds = " ".join(f"WHEN '{k.name.lower()}' THEN '{k.value}'" for k in GridKind)
    return (
        f"CASE WHEN {room} IS NOT NULL THEN {room} WHEN {grid} IS NULL THEN NULL "
        f"ELSE '#' || CASE {grid} {kinds} END || COALESCE({number}, '') "
        f"|| CASE WHEN {x} IS NULL THEN '' ELSE ':' || {x} || ':' || {y} || ':' || {z} END END"
    )


def _leaf_sql(spec: Spec) -> str:
    """One of a leaf's rows as a JSON value, in SQL: its document as an object (with its name and whether it's
    blocked, a dict's), or a list's place or number."""
    if spec.is_list:
        return _place_sql("place") if spec.places else '"value"'
    pairs: list[str] = []
    for f in _plan(spec, spec.models[0]):
        c = f'"{f.name}"'
        match f.how:
            case "place":
                value = _place_sql(f.name)
            case "triple":
                axes = ", ".join(f'"{f.name}_{axis}"' for axis in "xyz")
                value = f'CASE WHEN "{f.name}_x" IS NULL THEN NULL ELSE json_array({axes}) END'
            case "fixed":
                value = f"json('{json.dumps(spec.fixed[f.name])}')"
            case _:
                column = spec.t.c[f.name]
                if isinstance(column.type, Boolean):
                    value = f"CASE WHEN {c} IS NULL THEN NULL WHEN {c} THEN json('true') ELSE json('false') END"
                elif isinstance(column.type, JSON):
                    value = f"json({c})"
                else:
                    value = c
        pairs.append(f"'{f.name}', {value}")
    document = f"json_object({', '.join(pairs)})"
    return f'CASE WHEN "blocked" THEN NULL ELSE {document} END' if spec.blockable else document


def _load(connection: Connection, spec: Spec, out: _Loaded, ids: Sequence[int] | None = None) -> None:
    """A table's rows (and its children's) by their parent's id, in their places; a leaf's, as each parent's JSON
    array. With ids, only the rows of those (the top table's) or theirs (a child's). (Read with SQLite's own cursor: a
    world's rows are many, and SQLAlchemy's row objects slow.)"""
    grouped: dict[int | None, list[Any]] = defaultdict(list)
    t = spec.t
    raw = cast("sqlite3.Connection", connection.connection.driver_connection)
    by = "id" if spec.parent is None else spec.owner
    where = "" if ids is None else f' WHERE "{by}" IN ({", ".join(str(int(i)) for i in ids)})'
    if _leaf(spec):
        group = (
            f'json_group_object("{spec.named}", {_leaf_sql(spec)} ORDER BY position, id)'
            if spec.named is not None
            else f"json_group_array({_leaf_sql(spec)} ORDER BY position, id)"
        )
        query = f'SELECT "{spec.owner}", {group} FROM "{t.name}"{where} GROUP BY "{spec.owner}"'
        texts: dict[int | None, Any] = {}
        for owner, text in raw.execute(query):
            texts[cast("int", owner)] = text
        out[spec.table] = texts  # pyright: ignore[reportArgumentType]  (a leaf's: each parent's JSON text)
        return
    as_ids = {cast("str", ref.as_id): (name, ref) for name, ref in _by_id(spec).items()}
    names = [as_ids[c.name][0] if c.name in as_ids else c.name for c in t.columns]
    converters = [(i, conv) for i, c in enumerate(t.columns) if (conv := _converter(c)) is not None]
    order = "position, id" if spec.parent is not None else "id"
    owner = names.index(spec.owner) if spec.parent is not None else None
    columns = ", ".join(_read_as(t, c.name, as_ids.get(c.name)) for c in t.columns)
    mine: list[int] = []
    for found in raw.execute(f'SELECT {columns} FROM "{t.name}"{where} ORDER BY {order}'):
        values = list(cast("tuple[Any, ...]", found))
        for i, conv in converters:
            values[i] = conv(values[i])
        row = dict(zip(names, values, strict=True))
        mine.append(row["id"])
        grouped[values[owner] if owner is not None else None].append(row)
    out[spec.table] = grouped
    below = None if ids is None else mine
    for child in spec.children.values():
        _load(connection, child, out, below)
    for lst in spec.lists.values():
        _load(connection, lst, out, below)


def _read_as(t: Table, column: str, named: tuple[str, Ref] | None) -> str:
    """A column in a SELECT: itself, or (another row's id, Ref.as_id) what names that row, as the field it is."""
    if named is None:
        return f'"{column}"'
    field_name, ref = named
    shown = ref.shown or ref.column
    return f'(SELECT "{shown}" FROM "{ref.table}" WHERE "id" = "{t.name}"."{column}") AS "{field_name}"'


def _model_of(spec: Spec, row: Mapping[str, Any]) -> type[BaseModel]:
    if len(spec.models) == 1:
        return spec.models[0]
    for model in spec.models:
        if row[spec.tag] in get_args(model.model_fields[spec.tag].annotation):
            return model
    raise ValueError(f"{spec.table}: there is no kind {row[spec.tag]!r}")


type _Loaded = dict[str, dict[int | None, list[Any]]]


def _json(column: Column[Any], v: object) -> str:
    """A column's value as JSON text."""
    if v is None:
        return "null"
    if isinstance(column.type, JSON):
        return cast("str", v)
    return json.dumps(v)


def _document(spec: Spec, row: Mapping[str, Any], rows: _Loaded, below: Mapping[int, list[dict[str, Any]]]) -> str:
    """A document as JSON text, its children's spliced in (a leaf's as SQLite made it): validated once, whole, by
    read_all() (a world's exits are many, and pydantic reads a whole document's JSON far faster than Python's)."""
    model = _model_of(spec, row)
    me = cast("int", row["id"])
    parts: list[str] = []
    for f in _plan(spec, model):
        name = f.name
        match f.how:
            case "fixed":
                v = json.dumps(spec.fixed[name])
            case "recursive":
                v = f"[{','.join(_document(spec, r, rows, below) for r in below.get(me, []))}]"
            case "child":
                child = spec.children[name]
                if f.optional and not row[f"has_{name}"]:
                    v = "null"
                elif _leaf(child):
                    v = cast("str | None", rows[child.table].get(me)) or ("{}" if child.named is not None else "[]")
                else:
                    held = rows[child.table].get(me, [])
                    documents = _documents(child, held, rows)
                    if child.named is not None:
                        named = zip(held_tops(child, held), documents, strict=True)
                        v = f"{{{','.join(f'{json.dumps(r[child.named])}:{d}' for r, d in named)}}}"
                    else:
                        v = f"[{','.join(documents)}]"
            case "list":
                v = cast("str | None", rows[spec.lists[name].table].get(me)) or "[]"
            case "place":
                v = json.dumps(place_text(row, name))
            case "triple":
                x = row[f"{name}_x"]
                v = "null" if x is None else f"[{x},{row[f'{name}_y']},{row[f'{name}_z']}]"
            case "plain":
                v = _json(spec.t.c[name], row[name]) if name in spec.t.c else json.dumps(row[name])
        parts.append(f'"{name}":{v}')
    return f"{{{','.join(parts)}}}"


def held_tops(spec: Spec, held: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """The rows of a list, without those inside its items (a reset's "then")."""
    return [r for r in held if spec.recursive is None or r["parent_id"] is None]


def _documents(spec: Spec, held: Sequence[dict[str, Any]], rows: _Loaded) -> list[str]:
    below: dict[int, list[dict[str, Any]]] = defaultdict(list)
    if spec.recursive is not None:
        for r in held:
            if r["parent_id"] is not None:
                below[cast("int", r["parent_id"])].append(r)
    return ["null" if r.get("blocked") else _document(spec, r, rows, below) for r in held_tops(spec, held)]


def read_one(connection: Connection, spec: Spec, key: object) -> BaseModel | None:
    """The document of the kind with that key, or None if there's none."""
    found = _ids_by_key(connection, spec, [key]).get(key)
    if found is None:
        return None
    rows: _Loaded = {}
    _load(connection, spec, rows, [found])
    return spec.models[0].model_validate_json(_documents(spec, rows[spec.table].get(None, []), rows)[0])


def read_all(connection: Connection, spec: Spec) -> list[BaseModel]:
    """Every document of the kind, in the order of their keys."""
    rows: _Loaded = {}
    _load(connection, spec, rows)
    top = rows[spec.table].get(None, [])
    if spec.key is not None:
        key = spec.key
        top = sorted(top, key=lambda r: cast("int", r[key]))
    model = spec.models[0]
    return [model.model_validate_json(text) for text in _documents(spec, top, rows)]
