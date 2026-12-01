"""dbat.dg.expressions and dbat.dg.program against dg.jsonl: each script's lines, errors and tree, serialised as
golden.cpp serialises them."""

from __future__ import annotations

from typing import Any

import pytest

from dbat.dg.expressions import Expression, ExpressionKind, Template, VariableRef
from dbat.dg.program import (
    BreakNode,
    CommandNode,
    IfNode,
    SwitchNode,
    WhileNode,
    block,
    keyword_name,
    lex,
)
from golden import Case, cases, fixture, text


def tpl(t: Template) -> list[Any]:
    return [fixture(p) if isinstance(p, str) else var(p) for p in t.pieces]


def var(r: VariableRef) -> dict[str, Any]:
    return {
        "v": fixture(r.name),
        "f": fixture(r.field),
        "c": [[fixture(c.subfield_so_far), fixture(c.next_field)] for c in r.chain],
        "s": tpl(r.subfield),
    }


def expr(e: Expression) -> dict[str, Any]:
    if e.what is ExpressionKind.text:
        return {"k": "text", "t": tpl(e.text)}
    if e.what is ExpressionKind.group:
        return {"k": "group", "o": [expr(x) for x in e.operands]}
    return {"k": "op", "op": e.op, "o": [expr(x) for x in e.operands]}


def blk(b: block) -> list[Any]:
    out: list[Any] = []
    for n in b:
        match n:
            case CommandNode():
                out.append({"n": "cmd", "l": n.line, "t": tpl(n.command)})
            case IfNode():
                branches = [
                    {"l": x.line, "tests": x.tests, "c": expr(x.condition), "b": blk(x.body)} for x in n.branches
                ]
                out.append({"n": "if", "br": branches, "end": n.end})
            case WhileNode():
                out.append({"n": "while", "l": n.line, "c": expr(n.condition), "b": blk(n.body), "done": n.done})
            case SwitchNode():
                labels = [[x.line, x.is_default, fixture(x.value), x.at] for x in n.labels]
                body = blk(n.body)
                out.append(
                    {"n": "switch", "l": n.line, "c": expr(n.subject), "b": body, "labels": labels, "done": n.done}
                )
            case BreakNode():
                out.append({"n": "break", "l": n.line})
    return out


@pytest.mark.parametrize("case", list(cases("dg")), ids=lambda c: c.where)
def test_lex(case: Case) -> None:
    p = lex(text(case.a[0]), text(case.a[1]))
    lines = [
        [x.number, fixture(x.text), x.indent, x.kw.value, x.arg, fixture(x.argument()), keyword_name(x.kw)]
        for x in p.lines
    ]
    assert lines == case.extra["lines"]
    assert [[e.line, fixture(e.message)] for e in p.errors] == case.extra["errors"]
    assert blk(p.body) == case.r
    assert fixture(p.script()) == case.extra["script"]
