"""What the drivers that compare transcripts share (PYTHON_PORT.md §8.1, P5): running a case in a forked process, as
the C++ drivers do; reading a C++ transcript; and tallying how the cases compare.

A C++ transcript is cases, each `######## WHAT | OUTCOME` and then what the case wrote: OUTCOME is its exit status
(0, or 3 for a failed world audit), or minus the signal that ended it (-11 for a crash). A Python case is the same,
or pending (it reached code not yet ported), or a crash of the port's own.
"""

from __future__ import annotations

import io
import os
import re
import sys
import traceback
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

__all__ = ["CaseExit", "Tally", "fork_case", "read_transcripts"]


class CaseExit(Exception):
    """th_exit(status) in a case: it ends there, with what it wrote so far."""

    def __init__(self, status: int) -> None:
        super().__init__(status)
        self.status = status


@dataclass(slots=True)
class Outcome:
    status: str  # "ok", "pending: why", or "crash: why"
    code: int  # the exit status, as the C++ transcript has it
    text: str


class _Into(io.TextIOBase):
    """A text stream that appends what is written to a list."""

    def __init__(self, out: list[str]) -> None:
        super().__init__()
        self._out = out

    def write(self, s: str) -> int:
        self._out.append(s)
        return len(s)


def fork_case(play: Callable[[list[str]], None]) -> Outcome:
    """Runs play(out) in a forked process; what it appends to out is what the case wrote."""
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r)
        out: list[str] = []
        code = 0
        # what the case prints goes in its record, as the C++ driver points stdout and stderr at the case's report
        sys.stdout = sys.stderr = _Into(out)
        try:
            play(out)
            status = "ok"
        except CaseExit as e:
            status, code = "ok", e.status
        except NotImplementedError as e:
            status = f"pending: {e}"
        except BaseException:
            status = "crash: " + traceback.format_exc(limit=12).replace("\n", "\n  ")
        with os.fdopen(w, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
            f.write(f"{status}\0{code}\0{''.join(out)}")
        os._exit(0)
    os.close(w)
    with os.fdopen(r, encoding="utf-8", errors="surrogateescape", newline="") as f:
        data = f.read()
    os.waitpid(pid, 0)
    status, _, rest = data.partition("\0")
    code, _, text = rest.partition("\0")
    return Outcome(status or "crash: no report", int(code or 0), text)


_CASE = re.compile(r"^######## (.*) \| (-?\d+)\n", re.M)


def read_transcripts(paths: Iterable[str]) -> dict[str, tuple[int, str]]:
    """The cases of the C++ transcripts (one, or a sharded run's parts): what -> (outcome, record)."""
    cases: dict[str, tuple[int, str]] = {}
    for path in paths:
        with open(path, encoding="latin-1", newline="") as fh:  # one character per byte, as the C++ wrote it
            text = fh.read()
        heads = list(_CASE.finditer(text))
        for i, m in enumerate(heads):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
            cases[m[1]] = (int(m[2]), text[m.end() : end])
    return cases


@dataclass(slots=True)
class Tally:
    """How the cases compared."""

    same: int = 0
    pending: int = 0
    differ: int = 0
    known: int = 0  # the C++ baseline's crashes, which Python can't reproduce
    missing: int = 0  # cases the C++ transcript doesn't have
    reasons: dict[str, int] = field(default_factory=dict[str, int])
    crashes: dict[str, list[Any]] = field(default_factory=dict[str, list[Any]])  # error -> [count, an example]
    report: list[str] = field(default_factory=list[str])
    max_reported: int = field(default_factory=lambda: int(os.environ.get("DBAT_MAX_REPORTED", "50")))  # per shard

    def add(self, what: str, ours: Outcome, theirs: tuple[int, str] | None) -> None:
        if ours.status.startswith("pending"):
            self.pending += 1
            self.reasons[ours.status] = self.reasons.get(ours.status, 0) + 1
            return
        if theirs is None:
            self.missing += 1
            self._note(f"{what}: not in the C++ transcript")
            return
        code, text = theirs
        if code < 0:  # the C++ crashed here
            self.known += 1
            return
        if ours.status == "ok" and ours.code == code and ours.text == text:
            self.same += 1
            return
        self.differ += 1
        if ours.status != "ok":
            lines = [x.strip() for x in ours.status.splitlines() if x.strip()]
            key = lines[-1] if lines else ours.status
            entry = self.crashes.setdefault(key, [0, what, ours.status])
            entry[0] += 1
            return
        if ours.code != code:
            self._note(f"{what}: outcome {ours.code}, the C++'s {code}")
        a, b = text.splitlines(), ours.text.splitlines()
        i = next((k for k, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b)))
        self._note(f"{what}: differs at line {i + 1}")
        self._note(f"  C++:    {a[i] if i < len(a) else '(none)'!r}")
        self._note(f"  Python: {b[i] if i < len(b) else '(none)'!r}")
        if i < len(a) and a[i].startswith("rng "):  # the RNG ended elsewhere: where did the text first part?
            j = next((k for k, (x, y) in enumerate(zip(a, b, strict=False)) if k > i and x != y), None)
            if j is not None:
                self._note(f"  then at line {j + 1}, C++:    {a[j]!r}")
                self._note(f"  then at line {j + 1}, Python: {b[j]!r}")

    def _note(self, line: str) -> None:
        if len(self.report) < self.max_reported:
            self.report.append(line)

    def merge(self, other: Tally) -> None:
        self.same += other.same
        self.pending += other.pending
        self.differ += other.differ
        self.known += other.known
        self.missing += other.missing
        for k, v in other.reasons.items():
            self.reasons[k] = self.reasons.get(k, 0) + v
        for k, (n, what, status) in other.crashes.items():
            entry = self.crashes.setdefault(k, [0, what, status])
            entry[0] += n
        for line in other.report:
            self._note(line)

    def summary(self, top: int = 25) -> list[str]:
        lines = list(self.report)
        for why, (n, what, status) in sorted(self.crashes.items(), key=lambda x: -x[1][0]):
            lines.append(f"{n} crashed: {why}")
            lines.append(f"  e.g. {what}")
            lines.append("  " + status.replace("\n", "\n  "))
        lines.append(f"{self.same} the same, {self.pending} pending, {self.differ} different, {self.known} known "
                     f"(C++ crashes), {self.missing} not in the transcript")  # fmt: skip
        for why, n in sorted(self.reasons.items(), key=lambda x: -x[1])[:top]:
            lines.append(f"  {n} {why}")
        return lines

    def ok(self) -> bool:
        return self.differ == 0 and self.missing == 0
