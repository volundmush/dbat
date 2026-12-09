"""Expressions and templates (PYTHON_PORT.md §8.9): compiled once from a script's text, as
libs/dbat/src/dg/expr.cpp, and evaluated, as dg_eval.cpp.

The two parts follow in that order."""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as dc_field  # var_ref has a field called field
from enum import Enum
from typing import TYPE_CHECKING

from dbat.util.ctype import is_alpha, is_digit, is_space
from dbat.util.formatting import str_format
from dbat.util.stringutils import parse_int

__all__ = [
    "Expression",
    "Template",
    "VariableRef",
    "apply_operator",
    "case_matches",
    "compile_expression",
    "compile_template",
    "evaluate",
    "evaluate_text",
    "is_true",
    "matching_quote",
    "max_expression_depth",
]


max_expression_depth = 200  # how deeply an expression's operators and brackets may nest


@dataclass(slots=True)
class Link:
    """One link of a chain, %name.a.b%: the subfield text read so far, as written, and the field the following
    lookup reads if this one gives something."""

    subfield_so_far: str = ""
    next_field: str = ""


@dataclass(slots=True)
class VariableRef:
    """A %variable%, with its field and the field's (subfield) if there are any: %name.field(subfield)%.

    A chain, %name.a.b.c%, is looked up a link at a time: name.a, and if that gives something, the result is worked
    out as an expression into the local variable tmpvr (quirk), and the next link looks at tmpvr.b, and so on. A
    link that gives nothing leaves the variable and the field as they were (quirk). Each link also passes the
    subfield text read so far, unsubstituted (quirk)."""

    name: str = ""
    field: str = ""  # "" for a plain %name%
    chain: list[Link] = dc_field(default_factory=list[Link])
    subfield: Template = dc_field(default_factory=lambda: Template())  # every subfield, run together (quirk)


@dataclass(slots=True)
class Template:
    """Text with %variables% in it: each piece is text copied as it is ("%%" already one "%"), or a variable."""

    pieces: list[str | VariableRef] = dc_field(default_factory=list[str | VariableRef])


class ExpressionKind(Enum):
    text = 0
    group = 1
    op = 2


@dataclass(slots=True)
class Expression:
    """lhs op rhs, a bracketed expression, or text."""

    what: ExpressionKind = ExpressionKind.text
    op: str = ""  # for op: one of || && == != <= >= < > /= - + / * !
    text: Template = dc_field(default_factory=Template)  # for text
    operands: list[Expression] = dc_field(default_factory=list["Expression"])  # a group's one, or an op's two


class _TemplateReader:
    """Reads a template the way the old substitution scanned it. The scan cut its copy of the text into names and
    fields by writing a NUL at each ".", "(" and ")" it passed and at the "%" closing each variable; cut marks those
    places, and a name or field is the text from its start to the next of them."""

    def __init__(self, text: str) -> None:
        self.s = text
        self.cut = [False] * (len(text) + 1)
        self.pending: list[tuple[int, int, int | None]] = []  # (start, which variable, a link's next field or None)
        self.paren_count = 0  # quirk: not reset between variables, so an unclosed "(" carries into the next
        self.refs = 0

    def read(self) -> Template:
        t = Template()
        s = self.s
        literal: list[str] = []
        p = 0
        while p < len(s):
            while p < len(s) and s[p] != "%":
                literal.append(s[p])
                p += 1
            if p >= len(s):
                break
            p += 1  # past the "%"
            if p < len(s) and s[p] == "%":
                literal.append(s[p])
                p += 1
                continue
            if p >= len(s):
                break  # a lone "%" at the end is dropped
            if literal:
                t.pieces.append("".join(literal))
            literal = []
            ref, p = self.read_variable(p)
            t.pieces.append(ref)
        if literal:
            t.pieces.append("".join(literal))

        # the names and fields could only be read once every cut is known
        refs = [piece for piece in t.pieces if isinstance(piece, VariableRef)]
        for start, ref, which in self.pending:
            if which is None:
                refs[ref].field = self.text_from(start)
            else:
                refs[ref].chain[which].next_field = self.text_from(start)
        return t

    def text_from(self, start: int) -> str:
        end = start
        while end < len(self.s) and not self.cut[end]:
            end += 1
        return self.s[start:end]

    def read_variable(self, p: int) -> tuple[VariableRef, int]:
        """The variable starting at s[p], after its "%", and where it ends: past its closing "%"."""
        s = self.s
        r = VariableRef()
        subfield: list[str] = []
        ref = self.refs
        self.refs += 1
        start = p
        while p < len(s) and s[p] != "%" and s[p] != ".":
            p += 1
        r.name = s[start:p]
        field_at = p
        if p < len(s) and s[p] == ".":
            self.cut[p] = True
            p += 1
            dots = 0
            field_at = p
            while p < len(s) and (s[p] != "%" or self.paren_count > 0 or dots):
                if dots > 0:  # the character after a "." starts the next link, and is not looked at (quirk)
                    self.pending.append((p, ref, len(r.chain)))
                    r.chain.append(Link("".join(subfield), ""))
                    dots = 0
                elif s[p] == "(":
                    self.cut[p] = True
                    self.paren_count += 1
                elif s[p] == ")":
                    self.cut[p] = True
                    self.paren_count -= 1
                elif self.paren_count > 0:
                    subfield.append(s[p])
                elif s[p] == ".":
                    self.cut[p] = True
                    dots += 1
                p += 1
        self.pending.append((field_at, ref, None))
        if p < len(s):
            self.cut[p] = True
        p += 1  # past the closing "%", or the end of an unclosed variable
        if subfield:
            r.subfield = _TemplateReader("".join(subfield)).read()
        return r, p


_OPERATORS = ("||", "&&", "==", "!=", "<=", ">=", "<", ">", "/=", "-", "+", "/", "*", "!")


def _is_alnum(c: str) -> bool:
    return is_alpha(c) or is_digit(c)


def matching_quote(text: str, at: int) -> int:
    """Where the quote starting at text[at] ends: its closing quote, or the last character if it has none; a
    backslash escapes the character after it."""
    p = at + 1
    while p < len(text) and text[p] != '"':
        if text[p] == "\\":
            p += 1
        p += 1
    return p if p < len(text) else len(text) - 1


def _matching_paren(text: str, at: int) -> int:
    """Where the bracket at text[at] closes: its ")", or the last character if it never does."""
    p = at + 1
    depth = 1
    while p < len(text) and depth:
        if text[p] == "(":
            depth += 1
        elif text[p] == ")":
            depth -= 1
        elif text[p] == '"':
            p = matching_quote(text, p)
        p += 1
    return p - 1


def _next_token(text: str, p: int) -> int:
    """Where the part of an expression starting at text[p] ends: a bracketed or quoted part, a run of letters,
    digits and spaces, or one character."""
    if text[p] == "(":
        return _matching_paren(text, p) + 1
    if text[p] == '"':
        return matching_quote(text, p) + 1
    if _is_alnum(text[p]):
        p += 1
        while p < len(text) and (_is_alnum(text[p]) or is_space(text[p])):
            p += 1
        return p
    return p + 1


def _compile(text: str, depth_left: int) -> Expression:
    e = Expression()
    i = 0
    while i < len(text) and is_space(text[i]):
        i += 1
    text = text[i:]
    if depth_left <= 0:
        return e  # never read: the evaluator stops before it

    # the operators by priority, outside brackets and quotes; the first found splits the text in two
    for op in _OPERATORS:
        p = 0
        while p < len(text):
            if text.startswith(op, p):
                e.what = ExpressionKind.op
                e.op = op
                e.operands.append(_compile(text[:p], depth_left - 1))
                e.operands.append(_compile(text[p + len(op) :], depth_left - 1))
                return e
            p = _next_token(text, p)

    if text.startswith("("):  # anything after the closing bracket is ignored (quirk)
        close = _matching_paren(text, 0)
        e.what = ExpressionKind.group
        # quirk: without a ")" the last character is dropped as though it were one
        e.operands.append(_compile(text[1:close] if close else "", depth_left - 1))
        return e

    e.what = ExpressionKind.text
    e.text = compile_template(text)
    return e


def compile_template(text: str) -> Template:
    """text, as written, compiled into a template."""
    return _TemplateReader(text).read()


def compile_expression(text: str, max_depth: int) -> Expression:
    """text, as written, compiled into an expression. Deeper than max_depth, what is left is empty text: running it
    hits the evaluator's own limit, which logs it."""
    return _compile(text, max_depth)


if TYPE_CHECKING:
    from dbat.dg.scripts import ScriptData
    from dbat.dg.triggers import Trigger, owner_ptr
    from dbat.structs import GameWorld


MAX_EVAL_DEPTH = max_expression_depth


def _is_num(arg: str) -> bool:
    """Whether arg is a number: digits, after a sign if it has one. (bugfixed - would have returned true on
    num="------")"""
    if arg.startswith(("+", "-")):
        arg = arg[1:]
    elif not arg:
        return False
    return all(is_digit(c) for c in arg)


# Script arithmetic is plain Python's: numbers of any size, floor division (PYTHON_PORT.md §8.4).
def _div(a: int, b: int) -> int:
    """A script's a / b: floor division, and 0 for a divisor of 0 (a script can't raise)."""
    return a // b if b else 0


def _operand(text: str) -> str:
    """An operand, without the spaces at either end."""
    i, j = 0, len(text)
    while i < j and is_space(text[i]):
        i += 1
    while j > i and is_space(text[j - 1]):
        j -= 1
    return text[i:j]


def _bool(b: bool) -> str:
    return "1" if b else "0"


def _compare_texts(a: str, b: str) -> int:
    """How two texts compare ignoring (ASCII) case, as strcasecmp() found it: the difference of the first lowered
    characters that differ, the end of either reading as a "\\0"; 0 for the same."""
    from itertools import zip_longest

    from dbat.util.ctype import lower

    for ca, cb in zip_longest(lower(a), lower(b), fillvalue="\0"):
        if ca != cb:
            return ord(ca) - ord(cb)
    return 0


def apply_operator(op: str, lhs_text: str, rhs_text: str) -> str:
    """lhs op rhs: a number, or 0 or 1."""
    from dbat.dg.registry import contains_nocase

    lhs, rhs = _operand(lhs_text), _operand(rhs_text)
    nums = _is_num(lhs) and _is_num(rhs)
    if op == "||":
        return "0" if (not lhs or lhs[0] == "0") and (not rhs or rhs[0] == "0") else "1"
    if op == "&&":
        return "0" if not lhs or lhs[0] == "0" or not rhs or rhs[0] == "0" else "1"
    if op == "==":
        return _bool(parse_int(lhs) == parse_int(rhs)) if nums else _bool(not _compare_texts(lhs, rhs))
    if op == "!=":
        # quirk: two texts give the comparison itself, so -1 when lhs sorts first
        return _bool(parse_int(lhs) != parse_int(rhs)) if nums else str_format("{:d}", _compare_texts(lhs, rhs))
    if op == "<=":
        return _bool(parse_int(lhs) <= parse_int(rhs)) if nums else _bool(_compare_texts(lhs, rhs) <= 0)
    if op == ">=":
        return _bool(parse_int(lhs) >= parse_int(rhs)) if nums else _bool(_compare_texts(lhs, rhs) >= 0)
    if op == "<":
        return _bool(parse_int(lhs) < parse_int(rhs)) if nums else _bool(_compare_texts(lhs, rhs) < 0)
    if op == ">":
        return _bool(parse_int(lhs) > parse_int(rhs)) if nums else _bool(_compare_texts(lhs, rhs) > 0)
    if op == "/=":
        return _bool(contains_nocase(lhs, rhs))
    if op == "*":
        return str(parse_int(lhs) * parse_int(rhs))
    if op == "/":
        return str(_div(parse_int(lhs), parse_int(rhs)))
    if op == "+":
        return str(parse_int(lhs) + parse_int(rhs))
    if op == "-":
        return str(parse_int(lhs) - parse_int(rhs))
    if op == "!":
        return _bool(not parse_int(rhs)) if _is_num(rhs) else _bool(not rhs)
    return ""


def evaluate(g: GameWorld, e: Expression, go: owner_ptr, sc: ScriptData | None, trig: Trigger | None) -> str:
    """Works out e: an operator's two sides in order, then the operator."""
    from dbat.dg.diagnostics import script_log
    from dbat.dg.variables import render

    # each operator or bracket goes one deeper; real scripts reach about 40, and the stack is finite
    if g.dg_eval_depth >= MAX_EVAL_DEPTH:
        script_log(g, "Trigger VNum {:d} has an expression nested too deeply.",
                   trig.vnum().value if trig is not None else -1)  # fmt: skip
        return ""
    g.dg_eval_depth += 1
    try:
        if e.what == ExpressionKind.op:
            lhs = evaluate(g, e.operands[0], go, sc, trig)
            rhs = evaluate(g, e.operands[1], go, sc, trig)
            return apply_operator(e.op, lhs, rhs)
        if e.what == ExpressionKind.group:
            return evaluate(g, e.operands[0], go, sc, trig)
        return render(g, e.text, go, sc, trig)
    finally:
        g.dg_eval_depth -= 1


def evaluate_text(g: GameWorld, text: str, go: owner_ptr, sc: ScriptData | None, trig: Trigger | None) -> str:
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
    return is_true(apply_operator("==", subject, value))
