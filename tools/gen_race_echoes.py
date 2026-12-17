#!/usr/bin/env python3
"""One-off (PORT_HISTORY.md §8.6): moves the races' transformation texts from systems/races.py's chains into their
classes in dbat/races.py.

    py/.venv/bin/python tools/gen_race_echoes.py

Reads race_display_forms(), race_echo_transform() and race_echo_revert() (each `if race == Race.X:` branch a run of
send_to_char()/act() calls, by tier) and writes, at the end of each race's class, `forms_menu`, `transform_echoes`
and `revert_echoes`; the Legendary Saiyan's texts (the LSSJ branches) become Saiyan's `legendary_*` attributes. It
asserts each branch has the shape it expects, so anything else stops it.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "py" / "src" / "dbat"
ROW_END = "@R-@G {} BPL Req\r\n"


def races_of(test: ast.expr) -> list[str]:
    """The Race.X names a branch's test picks: `_sw1 == Race.X` or `_sw1 in (Race.X, Race.Y)`."""
    assert isinstance(test, ast.Compare) and len(test.ops) == 1, ast.dump(test)
    right = test.comparators[0]
    items = right.elts if isinstance(right, ast.Tuple) else [right]
    names = []
    for it in items:
        assert isinstance(it, ast.Attribute) and isinstance(it.value, ast.Name) and it.value.id == "Race"
        names.append(it.attr)
    return names


def chain(body: list[ast.stmt]) -> list[tuple[ast.expr | None, list[ast.stmt]]]:
    """An if/elif/else chain (the first If in body) as (test, body) pairs; None for the else."""
    node = next(s for s in body if isinstance(s, ast.If))
    out: list[tuple[ast.expr | None, list[ast.stmt]]] = []
    while True:
        out.append((node.test, node.body))
        if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
            node = node.orelse[0]
            continue
        if node.orelse:
            out.append((None, node.orelse))
        return out


def is_lssj(test: ast.expr) -> bool:
    return isinstance(test, ast.Call) and ast.unparse(test) == "has_flag(ch, PlayerFlag.LSSJ)"


def sends(body: list[ast.stmt]) -> list[tuple[str, int | None]]:
    """A run of send_to_char(g, ch, text[, _bpl_req(ch, tier)]) calls: (text, tier or None)."""
    out = []
    for s in body:
        assert isinstance(s, ast.Expr) and isinstance(s.value, ast.Call), ast.unparse(s)
        call = s.value
        assert ast.unparse(call.func) == "send_to_char", ast.unparse(s)
        text = call.args[2]
        assert isinstance(text, ast.Constant) and isinstance(text.value, str)
        tier = None
        if len(call.args) == 4:
            m = re.fullmatch(r"_bpl_req\(ch, (\d+)\)", ast.unparse(call.args[3]))
            assert m, ast.unparse(call.args[3])
            tier = int(m.group(1))
        else:
            assert len(call.args) == 3
        out.append((text.value, tier))
    return out


def menu(body: list[ast.stmt]) -> tuple[str, str, tuple[str, ...]]:
    """(header, divider, row labels) from a forms branch, checking the rows are the tiers in order."""
    lines = sends(body)
    (header, t0), (divider, t1), *rows, (end, t2) = lines
    assert t0 is None and t1 is None and t2 is None and end == divider
    labels = []
    for i, (text, tier) in enumerate(rows, 1):
        assert tier == i and text.endswith(ROW_END), (text, tier)
        labels.append(text[: -len(ROW_END)])
    return header, divider, tuple(labels)


def pair(body: list[ast.stmt]) -> tuple[str, str]:
    """(to the actor, to the room) from two act() calls (then a return, unless it follows an enclosing if/else)."""
    acts = body[:-1] if isinstance(body[-1], ast.Return) else body
    assert len(acts) == 2, ast.unparse(body)
    texts = []
    for s, whom in zip(acts, ("actor", "room"), strict=True):
        assert isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and ast.unparse(s.value.func) == "act"
        args = s.value.args
        assert [ast.unparse(a) for a in args[2:6]] == ["True", "ch", "None", "None"]
        assert ast.unparse(args[6]) == f"act_target(act_to.{whom})", ast.unparse(args[6])
        assert isinstance(args[1], ast.Constant)
        texts.append(args[1].value)
    return texts[0], texts[1]


def tiers_of(test: ast.expr) -> list[int]:
    """`_swN == k`, or `_swN == a or _swN == b ...`: the tiers."""
    parts = test.values if isinstance(test, ast.BoolOp) else [test]
    out = []
    for p in parts:
        assert isinstance(p, ast.Compare) and isinstance(p.comparators[0], ast.Constant), ast.unparse(p)
        out.append(p.comparators[0].value)
    return out


def echoes(fn: ast.FunctionDef) -> tuple[dict[str, dict[int, tuple[str, str]]], dict[int, tuple[str, str]]]:
    """Per race, tier -> (actor, room); and the LSSJ variants by tier."""
    out: dict[str, dict[int, tuple[str, str]]] = {}
    lssj: dict[int, tuple[str, str]] = {}
    for test, body in chain(fn.body):
        assert test is not None
        by_tier: dict[int, tuple[str, str]] = {}
        for t, b in chain(body):
            if t is None:  # Human's `else: return`
                assert len(b) == 1 and isinstance(b[0], ast.Return)
                continue
            if isinstance(b[0], ast.If):  # the Legendary Saiyan's text first, then (in its else or after) the usual
                assert is_lssj(b[0].test)
                for k in tiers_of(t):
                    lssj[k] = pair(b[0].body)
                b = b[0].orelse + b[1:]
            texts = pair(b)
            for k in tiers_of(t):
                by_tier[k] = texts
        for r in races_of(test):
            out[r] = by_tier
    return out, lssj


def q(s: str) -> str:
    return repr(s)


def emit_pairs(d: dict[int, tuple[str, str]], indent: str) -> str:
    lines = ["{"]
    for k in sorted(d):
        a, r = d[k]
        lines.append(f"{indent}    {k}: (\n{indent}        {q(a)},\n{indent}        {q(r)},\n{indent}    ),")
    lines.append(f"{indent}}}")
    return "\n".join(lines)


def main() -> int:
    src = (ROOT / "systems" / "races.py").read_text()
    fns = {n.name: n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}

    menus: dict[str, tuple[str, str, tuple[str, ...]]] = {}
    legendary_menu = None
    for test, body in chain(fns["race_display_forms"].body):
        if test is None:
            continue
        (r,) = races_of(test)
        if isinstance(body[0], ast.If):
            assert r == "SAIYAN" and is_lssj(body[0].test) and len(body) == 1
            legendary_menu = menu(body[0].body)
            menus[r] = menu(body[0].orelse)
        else:
            menus[r] = menu(body)
    transform, lssj_t = echoes(fns["race_echo_transform"])
    revert, lssj_r = echoes(fns["race_echo_revert"])
    assert set(lssj_t) == {2} and set(lssj_r) == {2} and legendary_menu
    assert transform["SAIYAN"] is transform["HALFBREED"] and revert["SAIYAN"] is revert["HALFBREED"]

    sys.path.insert(0, str(ROOT.parent))
    from dbat.races import Race

    path = ROOT / "races.py"
    text = path.read_text()
    for r in sorted(set(menus) | set(transform) | set(revert)):
        cls = type(getattr(Race, r)).__name__
        ind = "    "
        add = []
        if r == "HALFBREED":
            add.append(f"{ind}transform_echoes = Saiyan.transform_echoes")
            add.append(f"{ind}revert_echoes = Saiyan.revert_echoes")
            add.append(f"{ind}legendary_transform = Saiyan.legendary_transform")
            add.append(f"{ind}legendary_revert = Saiyan.legendary_revert")
            add.append(f"{ind}transform_echo = Saiyan.transform_echo")
            add.append(f"{ind}revert_echo = Saiyan.revert_echo")
        else:
            if r in transform:
                add.append(f"{ind}transform_echoes = {emit_pairs(transform[r], ind)}")
            if r in revert:
                add.append(f"{ind}revert_echoes = {emit_pairs(revert[r], ind)}")
        if r in menus:
            h, d, rows = menus[r]
            add.append(f"{ind}forms_menu = FormsMenu(\n{ind}    {q(h)},\n{ind}    {q(d)},\n{ind}    ({', '.join(map(q, rows))},),\n{ind})")
        if r == "SAIYAN":
            h, d, rows = legendary_menu
            add.append(f"{ind}legendary_menu = FormsMenu(\n{ind}    {q(h)},\n{ind}    {q(d)},\n{ind}    ({', '.join(map(q, rows))},),\n{ind})")
            add.append(f"{ind}legendary_transform = ({q(lssj_t[2][0])}, {q(lssj_t[2][1])})")
            add.append(f"{ind}legendary_revert = ({q(lssj_r[2][0])}, {q(lssj_r[2][1])})")
            add.append(SAIYAN_METHODS)
        # the class ends at the next top-level statement
        m = re.search(rf"\nclass {cls}\(Race\):\n(?:(?:    .*|)\n)*?(?=\S)", text)
        assert m, cls
        body = m.group(0).rstrip("\n") + "\n\n" + "\n\n".join(add) + "\n\n\n"
        text = text[: m.start()] + body + text[m.end() :]
    path.write_text(text)
    print("races.py: the texts written")
    return 0


SAIYAN_METHODS = '''    def forms(self, ch: char_data) -> FormsMenu | None:
        return self.legendary_menu if _plr(ch, PlayerFlag.LSSJ) else self.forms_menu

    def transform_echo(self, ch: char_data, tier: int) -> tuple[str, str] | None:
        if tier == 2 and _plr(ch, PlayerFlag.LSSJ):
            return self.legendary_transform
        return self.transform_echoes.get(tier)

    def revert_echo(self, ch: char_data, tier: int) -> tuple[str, str] | None:
        if tier == 2 and _plr(ch, PlayerFlag.LSSJ):
            return self.legendary_revert
        return self.revert_echoes.get(tier)'''


if __name__ == "__main__":
    sys.exit(main())
