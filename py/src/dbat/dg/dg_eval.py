"""Working out expressions, compiled by dbat.dg.expr, and conditions, as libs/dbat/src/dg/dg_eval.cpp."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.dg.expr import compile_expression, expression, kind, max_expression_depth
from dbat.io.reader import c_atoll
from dbat.util.cint import int64
from dbat.util.ctype import is_digit, is_space
from dbat.util.formatting import str_format
from dbat.util.stringutils import compare_nocase

if TYPE_CHECKING:
    from dbat.dg.dg_db_scripts import owner_ptr
    from dbat.structs import GameWorld, script_data, trig_data

__all__ = ["case_matches", "eval_expr", "eval_op", "evaluate", "is_true"]

MAX_EVAL_DEPTH = max_expression_depth


def _is_num(arg: str) -> bool:
    """Whether arg is a number: digits, after a sign if it has one. (bugfixed - would have returned true on
    num="------")"""
    if arg.startswith(("+", "-")):
        arg = arg[1:]
    elif not arg:
        return False
    return all(is_digit(c) for c in arg)


# Script arithmetic wraps around when it overflows, which is what the game's builds always did in practice. Dividing
# the smallest number by -1 wraps the same way, where the processor would trap and take the game down.
def _wrap_div(a: int, b: int) -> int:
    if not b:
        return 0
    if b == -1:
        return int64(-a)
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def _operand(text: str) -> str:
    """An operand: up to a '\\0', where the C string it was ended, without the spaces at either end."""
    text = text.split("\0", 1)[0]
    i, j = 0, len(text)
    while i < j and is_space(text[i]):
        i += 1
    while j > i and is_space(text[j - 1]):
        j -= 1
    return text[i:j]


def _bool(b: bool) -> str:
    return "1" if b else "0"


def eval_op(op: str, lhs_text: str, rhs_text: str) -> str:
    """lhs op rhs: a number, or 0 or 1."""
    from dbat.dg.dg_lookup import str_str

    lhs, rhs = _operand(lhs_text), _operand(rhs_text)
    nums = _is_num(lhs) and _is_num(rhs)
    if op == "||":
        return "0" if (not lhs or lhs[0] == "0") and (not rhs or rhs[0] == "0") else "1"
    if op == "&&":
        return "0" if not lhs or lhs[0] == "0" or not rhs or rhs[0] == "0" else "1"
    if op == "==":
        return _bool(c_atoll(lhs) == c_atoll(rhs)) if nums else _bool(not compare_nocase(lhs, rhs))
    if op == "!=":
        # quirk: two texts give the comparison itself, so -1 when lhs sorts first
        return _bool(c_atoll(lhs) != c_atoll(rhs)) if nums else str_format("{:d}", compare_nocase(lhs, rhs))
    if op == "<=":
        return _bool(c_atoll(lhs) <= c_atoll(rhs)) if nums else _bool(compare_nocase(lhs, rhs) <= 0)
    if op == ">=":
        return _bool(c_atoll(lhs) >= c_atoll(rhs)) if nums else _bool(compare_nocase(lhs, rhs) >= 0)
    if op == "<":
        return _bool(c_atoll(lhs) < c_atoll(rhs)) if nums else _bool(compare_nocase(lhs, rhs) < 0)
    if op == ">":
        return _bool(c_atoll(lhs) > c_atoll(rhs)) if nums else _bool(compare_nocase(lhs, rhs) > 0)
    if op == "/=":
        return _bool(str_str(lhs, rhs))
    if op == "*":
        return str(int64(c_atoll(lhs) * c_atoll(rhs)))
    if op == "/":
        return str(_wrap_div(c_atoll(lhs), c_atoll(rhs)))
    if op == "+":
        return str(int64(c_atoll(lhs) + c_atoll(rhs)))
    if op == "-":
        return str(int64(c_atoll(lhs) - c_atoll(rhs)))
    if op == "!":
        return _bool(not c_atoll(rhs)) if _is_num(rhs) else _bool(not rhs)
    return ""


def evaluate(g: GameWorld, e: expression, go: owner_ptr, sc: script_data | None, trig: trig_data | None) -> str:
    """Works out e: an operator's two sides in order, then the operator."""
    from dbat.dg.dg_scripts import trig_get_vnum
    from dbat.dg.dg_variables import render
    from dbat.dg.errors import script_log

    # each operator or bracket goes one deeper; real scripts reach about 40, and the stack is finite
    if g.dg_eval_depth >= MAX_EVAL_DEPTH:
        script_log(g, "Trigger VNum {:d} has an expression nested too deeply.",
                   trig_get_vnum(g, trig).value if trig is not None else -1)  # fmt: skip
        return ""
    g.dg_eval_depth += 1
    try:
        if e.what == kind.op:
            lhs = evaluate(g, e.operands[0], go, sc, trig)
            rhs = evaluate(g, e.operands[1], go, sc, trig)
            return eval_op(e.op, lhs, rhs)
        if e.what == kind.group:
            return evaluate(g, e.operands[0], go, sc, trig)
        return render(g, e.text, go, sc, trig)
    finally:
        g.dg_eval_depth -= 1


def eval_expr(g: GameWorld, text: str, go: owner_ptr, sc: script_data | None, trig: trig_data | None) -> str:
    """What text, read as an expression when the script runs, works out to."""
    return evaluate(g, compile_expression(text, MAX_EVAL_DEPTH), go, sc, trig)


def is_true(value: str) -> bool:
    """Whether a condition's value counts as true: anything but nothing or a leading 0."""
    i = 0
    while i < len(value) and is_space(value[i]):
        i += 1
    return i < len(value) and value[i] != "0"


def case_matches(subject: str, value: str) -> bool:
    """quirk: the value is compared as written, without substituting its variables."""
    return is_true(eval_op("==", subject, value))
