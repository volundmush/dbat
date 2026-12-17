#!/usr/bin/env python3
"""One-off (PORT_HISTORY.md §8.6): moves the code from race and sensei ints to the dbat.races / dbat.senseis classes.

    py/.venv/bin/python tools/races_codemod.py FILE...

By name only (the names are unique): RACE_X -> Race.X, CLASS_X -> Sensei.X; char_is_saiyan(ch) -> ch.race is
Race.SAIYAN; char_get_race(ch) -> ch.race; race_name(r) -> r.name and the other free functions to attributes and
methods; pc_race_types[r] -> r.pc_name and the other name tables; .chclass -> .sensei. What is left (ints mixed with
races) pyright then lists, for a hand.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cdiv_to_floordiv import prec  # noqa: E402
from unwrap_calls import needs_parens  # noqa: E402

RACES = ["HUMAN", "SAIYAN", "ICER", "KONATSU", "NAMEK", "MUTANT", "KANASSAN", "HALFBREED", "BIO", "ANDROID",
         "DEMON", "MAJIN", "KAI", "TRUFFLE", "HOSHIJIN", "ANIMAL", "SAIBA", "SERPENT", "OGRE", "YARDRATIAN", "ARLIAN",
         "DRAGON", "MECHANICAL", "SPIRIT"]  # fmt: skip
SENSEIS = ["ROSHI", "PICCOLO", "KRANE", "NAIL", "BARDOCK", "GINYU", "FRIEZA", "TAPION", "ANDSIX", "DABURA", "KABITO",
           "JINTO", "TSUNA", "KURZAK", "ASSASSIN", "BLACKGUARD", "DRAGON_DISCIPLE", "DUELIST", "DWARVEN_DEFENDER",
           "ELDRITCH_KNIGHT", "HIEROPHANT", "HORIZON_WALKER", "LOREMASTER", "MYSTIC_THEURGE", "SHADOWDANCER",
           "THAUMATURGIST", "NPC_EXPERT", "NPC_ADEPT", "NPC_COMMONER", "NPC_ARISTOCRAT", "NPC_WARRIOR"]  # fmt: skip
RACE_TESTS = {"human": "HUMAN", "saiyan": "SAIYAN", "icer": "ICER", "konatsu": "KONATSU", "android": "ANDROID",
              "majin": "MAJIN", "truffle": "TRUFFLE", "hoshijin": "HOSHIJIN", "serpent": "SERPENT",
              "animal": "ANIMAL", "halfbreed": "HALFBREED", "namek": "NAMEK", "dragon": "DRAGON", "bio": "BIO",
              "demon": "DEMON", "kai": "KAI", "kanassan": "KANASSAN", "arlian": "ARLIAN", "mutant": "MUTANT",
              "saiba": "SAIBA", "ogre": "OGRE", "yardratian": "YARDRATIAN", "mechanical": "MECHANICAL"}  # fmt: skip
SENSEI_TESTS = {"andsix": "ANDSIX", "bardock": "BARDOCK", "dabura": "DABURA", "ginyu": "GINYU", "jinto": "JINTO",
                "kabito": "KABITO", "krane": "KRANE", "kurzak": "KURZAK", "nail": "NAIL", "piccolo": "PICCOLO",
                "roshi": "ROSHI", "frieza": "FRIEZA", "tapion": "TAPION", "tsuna": "TSUNA"}  # fmt: skip
# function -> (template over the arguments' texts, the result's shape for parentheses: "attr" or "call")
ATTRS = {"race_name": "name", "race_is_playable": "playable", "race_can_be_mimiced": "mimicable",
         "race_can_transform": "can_transform", "race_can_revert": "can_revert",
         "race_has_noisy_transformations": "noisy_transformations", "race_get_size": "size",
         "race_rpp_cost": "rpp_cost", "sensei_name": "name", "sensei_exists": "exists", "sensei_is_pc_ok": "pc_ok",
         "_sensei_abbr": "short"}  # fmt: skip
CH_METHODS = {"race_soft_cap_table": "soft_caps", "race_soft_cap_type": "soft_cap_type",
              "race_trans_table": "trans_table", "_race_max_transform_tier": "max_transform_tier",
              "_race_form_names": "form_names"}  # fmt: skip
TABLES = {"pc_race_types": "pc_name", "race_names": "lower_name", "race_abbrevs": "abbrev",
          "pc_class_types": "pc_name", "class_names": "lower_name", "class_abbrevs": "abbrev"}  # fmt: skip


class Edits:
    def __init__(self, source: str) -> None:
        self.source = source
        self.lines = source.splitlines(keepends=True)
        self.offsets = [0]
        for line in self.lines:
            self.offsets.append(self.offsets[-1] + len(line))
        self.edits: list[tuple[int, int, str]] = []

    def pos(self, lineno: int, col: int) -> int:
        return self.offsets[lineno - 1] + len(self.lines[lineno - 1].encode()[:col].decode())

    def text(self, node: ast.AST) -> str:
        return ast.get_source_segment(self.source, node) or ""

    def replace(self, node: ast.AST, text: str) -> None:
        assert node.end_lineno is not None and node.end_col_offset is not None  # type: ignore[attr-defined]
        a = self.pos(node.lineno, node.col_offset)  # type: ignore[attr-defined]
        b = self.pos(node.end_lineno, node.end_col_offset)  # type: ignore[attr-defined]
        self.edits.append((a, b, text))

    def apply(self) -> str:
        out = self.source
        for a, b, text in sorted(self.edits, reverse=True):
            out = out[:a] + text + out[b:]
        return out


def _base(e: Edits, node: ast.expr) -> str:
    """node's text as the object of an attribute access: in parentheses unless it binds as tightly."""
    t = e.text(node)
    return t if prec(node) >= 15 else f"({t})"


_COMPARE = ast.Compare(left=ast.Constant(0), ops=[ast.Is()], comparators=[ast.Constant(0)])


def rewrite(source: str) -> tuple[str, set[str]]:
    tree = ast.parse(source)
    parents: dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    e = Edits(source)
    used: set[str] = set()
    inside: set[int] = set()  # nodes within a replaced node: left alone (their text is in the replacement)

    def mark(node: ast.AST) -> None:
        for n in ast.walk(node):
            inside.add(id(n))

    for node in ast.walk(tree):
        if id(node) in inside:
            continue
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            name, args = node.func.id, node.args
            text: str | None = None
            shape: ast.expr = ast.Name("x")
            if name.startswith("char_is_") and len(args) == 1:
                kind = name[len("char_is_") :]
                if kind in RACE_TESTS:
                    text, shape = f"{_base(e, args[0])}.race is Race.{RACE_TESTS[kind]}", _COMPARE
                    used.add("Race")
                elif kind in SENSEI_TESTS:
                    text, shape = f"{_base(e, args[0])}.sensei is Sensei.{SENSEI_TESTS[kind]}", _COMPARE
                    used.add("Sensei")
            elif name in ("char_get_race", "char_get_class") and len(args) == 1:
                text = f"{_base(e, args[0])}.{'race' if name == 'char_get_race' else 'sensei'}"
            elif name in ("char_set_race", "char_set_class") and len(args) == 2 and isinstance(parents.get(node), ast.Expr):
                stmt = parents[node]
                field = "race" if name == "char_set_race" else "sensei"
                e.replace(stmt, f"{_base(e, args[0])}.{field} = {e.text(args[1])}")
                mark(stmt)
                continue
            elif name in ATTRS and len(args) == 1:
                text = f"{_base(e, args[0])}.{ATTRS[name]}"
            elif name in CH_METHODS and len(args) == 1:
                b = _base(e, args[0])
                text = f"{b}.race.{CH_METHODS[name]}({e.text(args[0])})"
            elif name == "race_valid_sex" and len(args) == 2:
                text = f"{_base(e, args[0])}.allows_sex({e.text(args[1])})"
            elif name == "sensei_available_for_race" and len(args) == 2:
                text = f"{_base(e, args[0])}.available_for({e.text(args[1])})"
            if text is not None:
                if needs_parens(shape, node, parents.get(node)):
                    text = f"({text})"
                e.replace(node, text)
                mark(node)
        elif isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id in TABLES:
            if isinstance(node.ctx, ast.Load):
                e.replace(node, f"{_base(e, node.slice)}.{TABLES[node.value.id]}")
                mark(node)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id.startswith("RACE_") and node.id[5:] in RACES:
                e.replace(node, f"Race.{node.id[5:]}")
                used.add("Race")
            elif node.id.startswith("CLASS_") and node.id[6:] in SENSEIS:
                e.replace(node, f"Sensei.{node.id[6:]}")
                used.add("Sensei")
        elif isinstance(node, ast.Attribute) and node.attr == "chclass":
            e.replace(node, f"{e.text(node.value)}.sensei")
            mark(node.value)
    return e.apply(), used


def main(argv: list[str]) -> int:
    changed = 0
    for name in argv:
        p = Path(name)
        old = p.read_text(encoding="utf-8")
        new, used = rewrite(old)
        # the attribute rename may need another pass for nested uses (a.chclass inside a replaced call): repeat
        for _ in range(3):
            again, more = rewrite(new)
            used |= more
            if again == new:
                break
            new = again
        if new == old:
            continue
        lines = []
        if "Race" in used and "from dbat.races import Race" not in new and not name.endswith("dbat/races.py"):
            lines.append("from dbat.races import Race")
        if "Sensei" in used and "from dbat.senseis import Sensei" not in new and not name.endswith("dbat/senseis.py"):
            lines.append("from dbat.senseis import Sensei")
        if lines:
            new = new.replace("from __future__ import annotations\n", "from __future__ import annotations\n\n" + "\n".join(lines) + "\n", 1)
        ast.parse(new)
        p.write_text(new, encoding="utf-8")
        changed += 1
    print(f"{changed} files changed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
