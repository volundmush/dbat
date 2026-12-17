"""nn_wrap.py FILE (run from py/: uv run python ../tools/nn_wrap.py FILE): wraps in nn(...) each argument pyright
says may be None where the function wants the thing itself ("Argument of type "X | None" cannot be assigned"). For a
draft port, where the C++ called a pure getter again after checking it, which pyright can't narrow; nn asserts, so a
None that really comes there shows as a crash in the drivers instead of hiding. (PORT_HISTORY.md P5, with cpp2py.py.)"""

from __future__ import annotations

import json
import re
import subprocess
import sys

STRING = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'')


def errors(path: str) -> list[tuple[int, int]]:
    res = subprocess.run(["pyright", "--outputjson", path], capture_output=True, text=True, check=False)
    out = []
    for d in json.loads(res.stdout)["generalDiagnostics"]:
        if "| None\" cannot be assigned to parameter" in d["message"] or "is not a known attribute of \"None\"" in d["message"]:
            out.append((d["range"]["start"]["line"], d["range"]["start"]["character"]))
    return sorted(set(out), reverse=True)


def end_of(expr: str, i: int) -> int:
    """Where the expression starting at i ends: at a top-level , or ) or the line's end."""
    depth = 0
    while i < len(expr):
        m = STRING.match(expr, i)
        if m:
            i = m.end()
            continue
        c = expr[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return i
            depth -= 1
        elif c == "," and depth == 0:
            return i
        i += 1
    return i


def main() -> None:
    path = sys.argv[1]
    lines = open(path).read().split("\n")
    for line, col in errors(path):
        text = lines[line]
        end = end_of(text, col)
        arg = text[col:end].rstrip()
        if not arg or arg.startswith("nn("):
            continue
        lines[line] = text[:col] + f"nn({arg})" + text[col + len(arg) :]
    out = "\n".join(lines)
    if "from dbat.util.cint import" in out and "nn" not in out.split("from dbat.util.cint import", 1)[1].split("\n", 1)[0]:
        out = out.replace("from dbat.util.cint import ", "from dbat.util.cint import nn, ", 1)
    elif "from dbat.util.cint import" not in out:
        out = out.replace("from __future__ import annotations\n", "from __future__ import annotations\n\nfrom dbat.util.cint import nn\n", 1)
    open(path, "w").write(out)


if __name__ == "__main__":
    main()
