"""Running the scene files' setups, as libs/dbat/tests/scene_lang.cpp runs them (the format is in scene_lang.hpp; the
files are read by dbat.harness.scenes).

Values are Python's own: integers, decimals, strings, True and False, None (nullptr and std::nullopt), the game's
objects, enum members, lists, records, and the game's ranges, which a for walks by their own rules (a snapshot,
skipping whoever has gone). What a function gives back is as scene_lang's to_value() makes it: a vnum is its number.

A call goes to the scene file's own helpers first (dbat.harness.scene_parts), then the shared ones: scene_kit's, then
the game's own functions by their C++ names (dbat.harness.scene_bindings). Arguments are converted as the C++'s
from_value() converts them, by what the function's parameters are annotated with. A game function that isn't ported
raises NotImplementedError, which makes the case pending.
"""

from __future__ import annotations

import dataclasses
import inspect
import types
import typing
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

from dbat.commands.base import Match
from dbat.consts import AdminLevel, EyeColor, FightPreference, HairColor, HairLength, HairStyle, SkinColor, Song
from dbat.flags import GameFlag
from dbat.game_enum import GameEnum
from dbat.harness.scenes import (
    Assign,
    Binary,
    Break,
    Call,
    Continue,
    Eval,
    Expr,
    For,
    If,
    Let,
    ListOf,
    Literal,
    Name,
    Record,
    SceneError,
    SetLocal,
    Statement,
    Unary,
)
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill, Spell, ability_by_id
from dbat.util.cint import cdiv, cmod
from dbat.vnum import vnum

__all__ = ["Frame", "Ranged", "RecordValue", "call", "convert", "run_setup"]


@dataclass(slots=True)
class RecordValue:
    """A record, {.name = "case", .type = ITEM_CONTAINER}: for a parameter that is a struct, each field set as a
    field is set."""

    fields: list[tuple[str, Any]]


class Ranged:
    """One of the game's ranges, as a value: walked by its own rules when a for walks it (and once only)."""

    __slots__ = ("items",)

    def __init__(self, items: Iterator[Any]) -> None:
        self.items = items


@dataclass(slots=True)
class Frame:
    """A setup's run: the world, the roles and the locals."""

    g: Any
    att: Any
    victim: Any
    part: str  # the scene file's part, for its own helpers
    locals: dict[str, Any] = field(default_factory=dict[str, Any])
    where: str = ""


# ---- values ---------------------------------------------------------------------------------------------------------


def _describe(v: Any) -> str:
    if v is None:
        return "nothing"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return repr(v)
    if isinstance(v, (int, float)):
        return str(v)
    return type(v).__name__


def to_value(v: Any) -> Any:
    """What a function gave, as a scene sees it: a vnum is its number, a range a Ranged."""
    if isinstance(v, vnum):
        return v.value
    if isinstance(v, GameEnum) and not isinstance(v, (Skill, Spell)):
        return v.id
    if isinstance(v, Iterator):
        it: Iterator[Any] = v  # pyright: ignore[reportUnknownVariableType]
        return Ranged(it)
    return v


def _integer(v: Any) -> int | None:
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, int) and not isinstance(v, GameFlag):
        return v
    return None


def _number(v: Any) -> float | None:
    if isinstance(v, float):
        return v
    i = _integer(v)
    return float(i) if i is not None else None


def truth(v: Any, where: str) -> bool:
    """As C reads a condition: null and zero are false."""
    if v is None:
        return False
    n = _number(v)
    if n is not None:
        return n != 0
    if isinstance(v, (str, list, RecordValue, Ranged, GameFlag)):
        raise SceneError(f"{where}: {_describe(v)} is neither true nor false")
    return True  # one of the game's objects: a pointer that isn't null


def _equal(a: Any, b: Any, where: str) -> bool:
    """A thing of the game and nothing compare as a pointer and null do."""
    pointer_like = (a is None or _is_object(a)) and (b is None or _is_object(b))
    if pointer_like:
        return a is b
    ia, ib = _integer(a), _integer(b)
    if ia is not None and ib is not None:
        return ia == ib
    na, nb = _number(a), _number(b)
    if na is not None and nb is not None:
        return na == nb
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    if isinstance(a, GameFlag) and isinstance(b, GameFlag) and type(a) is type(b):
        return a is b
    raise SceneError(f"{where}: can't compare {_describe(a)} and {_describe(b)}")


def _is_object(v: Any) -> bool:
    return not isinstance(v, (int, float, str, list, RecordValue, Ranged, GameFlag))


def as_list(v: Any) -> list[Any]:
    if v is None:
        return []
    if isinstance(v, list):
        return v  # pyright: ignore[reportUnknownVariableType]
    if isinstance(v, Ranged):
        return list(v.items)
    raise SceneError(f"a list {{...}} was wanted, not {_describe(v)}")


# ---- converting arguments, by the parameter's annotation -------------------------------------------------------------

_ANNOTATIONS: dict[Callable[..., Any], tuple[bool, list[Any]]] = {}


def _namespace(fn: Callable[..., Any]) -> dict[str, Any]:
    """Where the function's annotations are read: its module, and what its module imported only for the checker."""
    import dbat.structs as structs
    import dbat.vnum as vnums
    from dbat import consts
    from dbat.dg import triggers as dg_db_scripts

    ns: dict[str, Any] = {}
    for m in (consts, structs, vnums, typing, types):
        ns.update(vars(m))
    ns["owner_ptr"] = dg_db_scripts.owner_ptr
    ns["Iterator"] = Iterator
    ns["Iterable"] = Iterable
    ns["Callable"] = Callable
    ns.update(getattr(fn, "__globals__", {}))
    return ns


def _parameters(fn: Callable[..., Any]) -> tuple[bool, list[Any]]:
    """Whether fn takes the GameWorld first (which the scene doesn't write), and its other parameters' annotations
    (Any where it has none)."""
    found = _ANNOTATIONS.get(fn)
    if found is not None:
        return found
    sig = inspect.signature(fn)
    ns = _namespace(fn)
    out: list[Any] = []
    for p in sig.parameters.values():
        a = p.annotation
        if a is inspect.Parameter.empty:
            out.append(Any)
            continue
        if isinstance(a, str):
            try:
                a = eval(a, ns)
            except NameError:
                a = Any
        out.append(a)
    from dbat.structs import GameWorld

    takes_world = bool(out) and out[0] is GameWorld
    result = (takes_world, out[1:] if takes_world else out)
    _ANNOTATIONS[fn] = result
    return result


def _skillish(options: list[Any]) -> bool:
    return any(isinstance(o, typing.TypeAliasType) or o in (Skill, Spell) for o in options)


def _is_family(a: Any) -> bool:
    return isinstance(a, type) and issubclass(a, GameEnum)


class _NoSuchSkill(Exception):
    """A scene's number for a skill (the C++'s int) that no skill has: the call it's for is left out (the old store
    kept such a number, and nothing read it)."""


_KEEP_UNKNOWN = (HairLength, HairColor, HairStyle, SkinColor, EyeColor, Song, FightPreference)


def _unknown(family: type[GameEnum], n: int) -> GameEnum:
    """A stand-in for a number no member has, for the scenes that show how the C++ treated one (nothing in the game
    can make one now): it is none of the family's members, and its words are the old tables' "\\n"."""
    m = object.__new__(family)
    m._name_, m._value_, m.id, m.label = "UNKNOWN", n, n, "\n"
    if isinstance(m, HairLength):
        m.feature = "\n"
    return m


def convert(v: Any, a: Any, where: str) -> Any:
    """v as a parameter annotated a wants it, as scene_lang's from_value() makes it."""
    if a is Any or a is object:
        return v
    if isinstance(a, typing.TypeAliasType):  # Ability
        a = a.__value__
    if a in (Skill, Spell) or a == Skill | Spell:
        if isinstance(v, (Skill, Spell)):
            return v
        i = _integer(v)
        if i is None:
            raise SceneError(f"{where}: a skill was wanted, not {_describe(v)}")
        found = a.by_id(i) if a in (Skill, Spell) else ability_by_id(i)
        if found is None:
            raise _NoSuchSkill
        return found
    if isinstance(a, type) and issubclass(a, (GameEnum, AdminLevel)):
        if isinstance(v, a):
            return v
        i = _integer(v)
        member = a.by_id(i) if i is not None else None
        if member is None and i is not None and a in _KEEP_UNKNOWN:
            return _unknown(a, i)
        if member is None:
            raise SceneError(f"{where}: a {a.__name__} was wanted, not {_describe(v)}")
        return member
    if a in (Race, Sensei):
        if isinstance(v, a):
            return v
        i = _integer(v)  # a number the scene worked out (RACE_ICER + 1, say)
        found = a.by_id(i) if i is not None else None
        if found is None:
            raise SceneError(f"{where}: a {a.__name__} was wanted, not {_describe(v)}")
        return found
    origin = typing.get_origin(a)
    if origin in (types.UnionType, typing.Union):
        options = [x for x in typing.get_args(a) if x is not type(None)]
        if v is None and len(options) != len(typing.get_args(a)):
            return None
        if (
            _integer(v) == 0 and len(options) != len(typing.get_args(a)) and _skillish(options)
        ):  # the C++'s 0 for no skill
            return None
        if len(options) != len(typing.get_args(a)) and len(options) == 1 and _is_family(options[0]):
            i = _integer(v)  # a number no member has is the C++'s for none
            if i is not None and options[0].by_id(i) is None:
                return _unknown(options[0], i) if i > 0 and options[0] in _KEEP_UNKNOWN else None
        if (
            _integer(v) == 0 and len(options) != len(typing.get_args(a)) and Match in options
        ):  # the C++'s 0 for no command
            return None
        if len(options) == 1:
            return convert(v, options[0], where)
        for opt in options:  # the first that takes it as it is
            if isinstance(opt, type) and isinstance(v, opt):
                return v
        return convert(v, options[0], where)
    if a is bool:
        return truth(v, where) if not isinstance(v, bool) else v
    if a is int:
        if isinstance(v, GameFlag):
            return v.bit
        if isinstance(v, (Race, Sensei, GameEnum)):  # a number the C++ took (a mimicked race, say): the id
            return v.id
        i = _integer(v)
        if i is None:
            if isinstance(v, float):
                return int(v)
            raise SceneError(f"{where}: an integer was wanted, not {_describe(v)}")
        return i
    if a is float:
        n = _number(v)
        if n is None:
            raise SceneError(f"{where}: a number was wanted, not {_describe(v)}")
        return n
    if a is str:
        if not isinstance(v, str):
            raise SceneError(f"{where}: a string was wanted, not {_describe(v)}")
        return v
    if isinstance(a, type) and issubclass(a, vnum):
        if isinstance(v, a):
            return v
        i = _integer(v)
        if i is None:
            raise SceneError(f"{where}: a vnum was wanted, not {_describe(v)}")
        return a(i)
    if isinstance(a, type) and issubclass(a, GameFlag):  # one flag, or a list of them together
        flags = [v] if not isinstance(v, list) else as_list(v)
        for x in flags:
            if not isinstance(x, a):
                raise SceneError(f"{where}: a {a.__name__} was wanted, not {_describe(x)}")
        return a.combine(flags)
    if origin is list or a is list:
        item = typing.get_args(a)[0] if typing.get_args(a) else Any
        items = [convert(x, item, where) for x in as_list(v)]
        # a list that needs nothing converted is passed as itself, as the C++ passes a pointer to it (a slot)
        if isinstance(v, list):
            original: list[Any] = v  # pyright: ignore[reportUnknownVariableType]
            if all(x is y for x, y in zip(items, original, strict=True)):
                return original
        return items
    if origin is tuple:
        args = typing.get_args(a)
        items = as_list(v)
        if len(items) != len(args):
            raise SceneError(f"{where}: a pair {{a, b}} was wanted, not a list of {len(items)}")
        return tuple(convert(x, t, where) for x, t in zip(items, args, strict=True))
    if isinstance(a, type) and dataclasses.is_dataclass(a) and (isinstance(v, RecordValue) or v is None or v == []):
        out = a()
        apply_record(out, v, where)
        return out
    return v


def apply_record(obj: Any, record: Any, where: str) -> None:
    """Sets obj's fields from a record; {} and nothing leave every field as it is, as T{} does."""
    if record is None or record == []:
        return
    if not isinstance(record, RecordValue):
        raise SceneError(f"{where}: a record {{.field = ...}} was wanted, not {_describe(record)}")
    for name, v in record.fields:
        set_field(obj, name, v, where)


def _field_types(cls: type) -> dict[str, Any]:
    """The types of cls's fields, its annotations read where cls is defined (and in dbat.structs and dbat.consts, for
    names a module imports only for the checker)."""
    import sys

    from dbat import consts, structs

    hints: dict[str, Any] = {}
    ns = {**vars(consts), **vars(structs), **vars(sys.modules[cls.__module__])}
    for f in dataclasses.fields(cls):
        t = f.type
        if isinstance(t, str):
            try:
                t = eval(t, dict(ns))
            except NameError:
                t = Any
        hints[f.name] = t
    return hints


_FIELD_TYPES: dict[type, dict[str, Any]] = {}


def set_field(obj: Any, name: str, v: Any, where: str) -> None:
    """obj.name = v, converted to the field's type; a dotted name is a path of fields (world.time_info.day)."""
    from dbat.entities.location import Location
    from dbat.structs import GameWorld
    from dbat.vnum import room_vnum

    root = obj
    *path, last = name.split(".")
    for step in path:
        obj = getattr(obj, step)
    cls: type = type(obj)  # pyright: ignore[reportUnknownVariableType]
    if not dataclasses.is_dataclass(cls):
        raise SceneError(f"{where}: {type(obj).__name__} has no fields")  # pyright: ignore[reportUnknownMemberType]
    hints = _FIELD_TYPES.get(cls)
    if hints is None:
        hints = _FIELD_TYPES[cls] = _field_types(cls)
    if last not in hints:
        raise SceneError(f"{where}: {cls.__name__} has no field {last}")
    if isinstance(getattr(obj, last), Location):  # a place: the scene gives its room's number
        assert isinstance(root, GameWorld)
        setattr(obj, last, root.at(convert(v, room_vnum | None, where)))
        return
    setattr(obj, last, convert(v, hints[last], where))


# ---- calls ------------------------------------------------------------------------------------------------------


def call(fn: Callable[..., Any], g: Any, args: list[Any], where: str) -> Any:
    """fn called with the scene's arguments, converted; its result as a scene sees it."""
    takes_world, params = _parameters(fn)
    sig = inspect.signature(fn)
    positional = [p for p in sig.parameters.values() if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    if takes_world:
        positional = positional[1:]
    variadic = any(p.kind == p.VAR_POSITIONAL for p in sig.parameters.values())
    required = sum(1 for p in positional if p.default is inspect.Parameter.empty)
    if len(args) < required or (len(args) > len(positional) and not variadic):
        raise SceneError(f"{where}: {getattr(fn, '__name__', fn)} takes {required} to {len(positional)} arguments, "
                         f"not {len(args)}")  # fmt: skip
    try:
        converted = [convert(v, params[i] if i < len(params) else Any, where) for i, v in enumerate(args)]
    except _NoSuchSkill:
        return to_value(None)
    result = fn(g, *converted) if takes_world else fn(*converted)
    return to_value(result)


# ---- the interpreter ----------------------------------------------------------------------------------------------


def _name(e: Name, f: Frame) -> Any:
    from dbat.harness import scene_bindings

    if e.name in f.locals:
        return f.locals[e.name]
    return scene_bindings.name_value(e.name, f)


def _binary(e: Binary, f: Frame) -> Any:
    op = e.op
    if op == "&&":
        return truth(eval_expr(e.left, f), f.where) and truth(eval_expr(e.right, f), f.where)
    if op == "||":
        return truth(eval_expr(e.left, f), f.where) or truth(eval_expr(e.right, f), f.where)
    lhs = eval_expr(e.left, f)
    rhs = eval_expr(e.right, f)
    if op in ("+", "-", "*", "/", "%"):  # arithmetic on a race or sensei is on the C++'s number for it (RACE_ICER + 1)
        lhs = lhs.id if isinstance(lhs, (Race, Sensei, Skill, Spell)) else lhs
        rhs = rhs.id if isinstance(rhs, (Race, Sensei, Skill, Spell)) else rhs
    if op == "|":

        def flags(v: Any) -> list[Any]:
            if isinstance(v, GameFlag):
                return [v]
            if isinstance(v, list):
                return list(v)  # pyright: ignore[reportUnknownArgumentType]
            raise SceneError(f"{f.where}: | joins flags, not {_describe(v)}")

        return flags(lhs) + flags(rhs)
    if op == "==":
        return _equal(lhs, rhs, f.where)
    if op == "!=":
        return not _equal(lhs, rhs, f.where)
    if op in ("<", "<=", ">", ">="):
        a, b = _number(lhs), _number(rhs)
        if a is None or b is None:
            raise SceneError(f"{f.where}: can't compare {_describe(lhs)} and {_describe(rhs)}")
        ia, ib = _integer(lhs), _integer(rhs)
        x: float = ia if ia is not None and ib is not None else a  # type: ignore[assignment]
        y: float = ib if ia is not None and ib is not None else b  # type: ignore[assignment]
        return {"<": x < y, "<=": x <= y, ">": x > y, ">=": x >= y}[op]
    ia, ib = _integer(lhs), _integer(rhs)
    if ia is not None and ib is not None:
        if op == "+":
            return ia + ib
        if op == "-":
            return ia - ib
        if op == "*":
            return ia * ib
        if op in ("/", "%"):
            if not ib:
                raise SceneError(f"{f.where}: division by zero")
            return cdiv(ia, ib) if op == "/" else cmod(ia, ib)
    a, b = _number(lhs), _number(rhs)
    if a is None or b is None or op == "%":
        raise SceneError(f"{f.where}: can't {op} {_describe(lhs)} and {_describe(rhs)}")
    return {"+": a + b, "-": a - b, "*": a * b}.get(op, a / b if b else float("inf") if a > 0 else float("-inf"))


def eval_expr(e: Expr, f: Frame) -> Any:
    from dbat.harness import scene_bindings

    if isinstance(e, Literal):
        return e.value
    if isinstance(e, Name):
        return _name(e, f)
    if isinstance(e, Call):
        args = [eval_expr(a, f) for a in e.args]
        return call(scene_bindings.function(e.function, f.part, f.where), f.g, args, f"{f.where}: {e.function}")
    if isinstance(e, Binary):
        return _binary(e, f)
    if isinstance(e, ListOf):
        return [eval_expr(a, f) for a in e.items]
    if isinstance(e, Record):
        return RecordValue([(n, eval_expr(x, f)) for n, x in e.fields])
    assert isinstance(e, Unary)
    v = eval_expr(e.operand, f)
    if e.op == "!":
        return not truth(v, f.where)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or isinstance(v, GameFlag):
        raise SceneError(f"{f.where}: can't negate {_describe(v)}")
    return -v


_NEXT, _BROKE, _CONTINUED = 0, 1, 2


def _run_block(block: Iterable[Statement], f: Frame) -> int:
    for st in block:
        if isinstance(st, Eval):
            eval_expr(st.expr, f)
        elif isinstance(st, (Let, SetLocal)):
            f.locals[st.name] = eval_expr(st.expr, f)
        elif isinstance(st, Assign):
            target = eval_expr(st.target, f)
            if target is None or not _is_object(target):
                raise SceneError(f"{f.where}:{st.line}: .{st.field} of {_describe(target)}")
            set_field(target, st.field, eval_expr(st.expr, f), f"{f.where}:{st.line}")
        elif isinstance(st, For):
            items = eval_expr(st.iterable, f)
            seq = items.items if isinstance(items, Ranged) else as_list(items)  # the game's range, by its rules
            for item in seq:
                f.locals[st.name] = to_value(item)
                if _run_block(st.body, f) == _BROKE:
                    break
        elif isinstance(st, If):
            chosen = None
            for cond, body in st.branches:
                if truth(eval_expr(cond, f), f.where):
                    chosen = body
                    break
            if chosen is None and st.orelse is not None:
                chosen = st.orelse
            if chosen is not None:
                flow = _run_block(chosen, f)
                if flow != _NEXT:
                    return flow
        elif isinstance(st, Break):
            return _BROKE
        else:
            assert isinstance(st, Continue)
            return _CONTINUED
    return _NEXT


def run_setup(setup: list[Statement], f: Frame) -> None:
    _run_block(setup, f)
