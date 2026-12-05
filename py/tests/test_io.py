"""The file layers against io.jsonl: the reading rules (dbat.util.cscan), TextReader and LineCursor over sample files,
index files and player file paths; and the writer (dbat.storage.files), on a scratch directory."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from dbat.consts import READ_SIZE
from dbat.harness.legacy_api import player_path
from dbat.legacy.text import LineCursor, TextReader
from dbat.load_error import load_error
from dbat.storage.files import TextFile, open_text
from dbat.storage.files import append as append_file
from dbat.storage.files import replace as replace_file
from dbat.storage.paths import list_directory
from dbat.storage.world import read_index
from dbat.util.cscan import (
    _Cursor,  # pyright: ignore[reportPrivateUsage]
    ascii_flags,
    scan_float,
    scan_ints,
    scan_range,
    scanf,
)
from dbat.util.encoding import encode
from golden import Case, cases, fixture, text


class fields:
    """golden.cpp's run_fields() reads a line a field at a time, each with a value to keep if it isn't read: the
    cursor scanf() drives, with that interface."""

    def __init__(self, text: str) -> None:
        self._c = _Cursor(text)

    @property
    def count(self) -> int:
        return self._c.count

    @property
    def rest(self) -> str:
        return self._c.rest

    def number(self, n: int) -> int:
        v = self._c.number()
        return n if v is None else v

    number64 = number

    def word(self, w: str, width: int | None = None) -> str:
        v = self._c.word(width)
        return w if v is None else v

    def until(self, w: str, stops: str, width: int) -> str:
        v = self._c.until(stops, width)
        return w if v is None else v

    def literal(self, c: str) -> bool:
        return self._c.literal(c)


def run_fields(t: str, plan: str) -> tuple[list[Any], int, str]:
    """As golden.cpp's run_fields(): d int, l long long, s word, w word of up to 3, u until " ~" (up to 8), "." and a
    literal; each value, or None where it failed."""
    f = fields(t)
    out: list[Any] = []
    i = 0
    while i < len(plan):
        c = plan[i]
        before = f.count
        match c:
            case "d":
                v: Any = f.number(-999)
            case "l":
                v = f.number64(-999)
            case "s":
                v = fixture(f.word("?"))
            case "w":
                v = fixture(f.word("?", 3))
            case "u":
                v = fixture(f.until("?", " ~", 8))
            case ".":
                i += 1
                out.append(f.literal(plan[i]))
                i += 1
                continue
            case _:
                raise AssertionError(c)
        out.append(v if f.count > before else None)
        i += 1
    return out, f.count, fixture(f.rest)


def run_scanf(t: str, plan: str) -> tuple[list[Any], int, str]:
    """run_fields()'s plan as a scanf() format, read all at once: the same values, count and rest."""
    fmt = ""
    literals: list[int] = []  # where the literals' results go among the values
    i = 0
    n = 0
    while i < len(plan):
        c = plan[i]
        if c == ".":
            fmt += plan[i + 1]
            literals.append(n)
            n += 1
            i += 2
            continue
        fmt += {"d": "%d", "l": "%lld", "s": "%s", "w": "%3s", "u": " %8[^ ~]"}[c] + " "
        n += 1
        i += 1
    s = scanf(t, fmt)
    values = [fixture(v) if isinstance(v, str) else v for v in s]
    # a literal is no value: whether it matched is whether what follows could be read, which run_fields() records
    out: list[Any] = []
    k = 0
    for j in range(n):
        if j in literals:
            out.append(None)  # filled in below
        else:
            out.append(values[k])
            k += 1
    for j in literals:
        out[j] = _literal_matched(t, plan, j)
    return out, s.read, fixture(s.rest)


def _literal_matched(t: str, plan: str, j: int) -> bool:
    """Whether the j-th item of plan, a literal, matched: as run_fields() reads it."""
    return run_fields(t, plan)[0][j]


def _departs(case: Case) -> bool:
    """Whether the port reads this case's lines differently from the C++ on purpose: a line is whole, a "\\0" and its
    length (past READ_SIZE) not cutting it short (PYTHON_PORT.md §8.15, B14)."""
    if case.f not in ("lines", "peek_line_bytes", "cursor"):
        return False
    t = text(case.a[0])
    return "\0" in t or any(len(line) >= READ_SIZE - 1 for line in t.split("\n"))


def check(case: Case) -> None:
    a = case.a
    if _departs(case):
        pytest.skip("the port reads whole lines (PYTHON_PORT.md §8.15, B14)")
    match case.f:
        case "scan_ints":
            out = [-1] * a[1]
            assert scan_ints(text(a[0]), out) == case.r
            assert out == case.extra["out"]
        case "scan_range":
            assert scan_range(text(a[0]), -99, -99) == (case.r, case.extra["low"], case.extra["high"])
        case "fields":
            got, count, rest = run_fields(text(a[0]), a[1])
            assert got == case.r
            assert count == case.extra["count"]
            assert rest == case.extra["rest"]
            got, count, rest = run_scanf(text(a[0]), a[1])
            assert got == case.r
            assert count == case.extra["count"]
            assert rest == case.extra["rest"]
        case "scan_float":
            read, x = scan_float(text(a[0]), -99.0)
            assert read == case.r
            expected = case.extra["x"]
            if isinstance(expected, str):  # infinity and NaN, as words
                assert str(x) == expected
            else:
                assert x == expected
        case "ascii_flags":
            assert ascii_flags(text(a[0]), a[1], "golden") == case.r
        case "raw_lines":
            r = TextReader("f", text(a[0]))
            got: list[str] = []
            lines: list[int] = []
            while (raw := r.raw_line()) is not None:
                got.append(fixture(raw))
                lines.append(r.line_number)
            assert (got, lines) == (case.r, case.extra["lines"])
        case "lines":
            r = TextReader("f", text(a[0]))
            got, lines = list[str](), list[int]()
            while (line := r.line()) is not None:
                got.append(fixture(line))
                lines.append(r.line_number)
            assert (got, lines) == (case.r, case.extra["lines"])
        case "tilde_strings":
            r = TextReader("f", text(a[0]))
            got, error = list[str](), None
            while not r.at_end():
                try:
                    got.append(fixture(r.tilde_string("here")))
                except load_error as e:
                    error = fixture(e.text())
                    break
            assert (got, error, r.line_number) == (case.r, case.extra["error"], case.extra["line"])
        case "peek_line_bytes":
            r = TextReader("f", text(a[0]))
            c = r.peek_letter()
            line = r.line()
            b = r.bytes(3)
            want_c, want_line, want_b = case.r
            assert (ord(c) if c is not None else -1) == want_c
            assert (None if line is None else fixture(line)) == want_line
            assert (None if b is None else fixture(b)) == want_b
            assert (r.position, r.line_number) == (case.extra["pos"], case.extra["line"])
        case "cursor":
            cur = LineCursor(TextReader("f", text(a[0])))
            got, eofs = list[str](), list[bool]()
            for _ in range(10):
                ok = cur.next()
                got.append(fixture(cur.line) if ok else f"<fail:{fixture(cur.line)}>")
                eofs.append(cur.eof)
                if not ok:
                    break
            # the C++ left the last line in place on the failed read; the port clears it (PYTHON_PORT.md §8.15, B14)
            want = ["<fail:>" if r.startswith("<fail:") else r for r in case.r]
            assert (got, eofs) == (want, case.extra["eof"])
        case "fgets_pieces":
            pytest.skip("the port reads whole lines, not fgets() pieces (PYTHON_PORT.md §8.15, B14)")
        case "player_file":
            p = player_path(a[0], text(a[1]), quiet=True)
            assert (None if p is None else fixture(p)) == case.r
        case _:
            pytest.fail(f"no test for {case.f}")


@pytest.mark.parametrize("case", [c for c in cases("io") if c.f != "read_index"], ids=lambda c: c.where)
def test_io(case: Case) -> None:
    check(case)


@pytest.mark.parametrize("case", list(cases("io", "read_index")), ids=lambda c: c.where)
def test_read_index(case: Case, tmp_path: Path) -> None:
    path = tmp_path / "index"
    path.write_bytes(encode(text(case.a[0])))
    assert [fixture(e) for e in read_index(str(path))] == case.r


def test_open_missing(tmp_path: Path) -> None:
    with pytest.raises(load_error) as e:
        open_text(str(tmp_path / "nope"))
    assert e.value.text().endswith("nope: can't be opened")


def test_writer(tmp_path: Path) -> None:
    path = str(tmp_path / "f.txt")
    out = TextFile(path)
    out.print("#{:d}\r\n", 3001)
    out.write("café \udcff~\n")  # a stray byte, kept as its surrogate escape, goes back as that byte
    assert out.commit()
    assert Path(path).read_bytes() == b"#3001\r\ncaf\xc3\xa9 \xff~\n"
    assert open_text(path).text == out.text
    assert replace_file(path, "new\n", backup=True)
    assert Path(path + ".bak").read_bytes() == b"#3001\r\ncaf\xc3\xa9 \xff~\n"
    assert append_file(path, "more\n")
    assert Path(path).read_bytes() == b"new\nmore\n"
    assert not os.path.exists(path + ".tmp")
    assert not replace_file(str(tmp_path / "no" / "such" / "dir"), "x")
    assert list_directory(str(tmp_path)) == ["f.txt", "f.txt.bak"]
