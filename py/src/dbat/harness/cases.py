"""What the drivers that compare transcripts share (PORT_HISTORY.md §8.1): running a case in a forked process, as the
C++ drivers do; reading and writing transcripts; and tallying how the cases compare.

A transcript is cases, each `######## WHAT | OUTCOME` and then what the case wrote: OUTCOME is its exit status (0, or 3
for a failed world audit). The reference (py/tests/reference, Python's own since the port was done) can also hold -1,
an exception of Python's (the record is its last line), and -2, a case that reached unported code (the record is why).
The C++'s old transcripts can hold minus the signal that ended a case (-11 for a crash): those count as known.
Reference files are zstd-compressed (.txt.zst); plain .txt files are read as they are.
"""

from __future__ import annotations

import io
import os
import re
import sys
import traceback
from collections.abc import Callable, Iterable
from compression import zstd
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

__all__ = [
    "REFERENCE",
    "CaseExit",
    "Outcome",
    "Tally",
    "as_record",
    "fork_case",
    "read_transcripts",
    "write_transcript",
]

REFERENCE = Path(__file__).resolve().parents[3] / "tests" / "reference"  # py/tests/reference
PYTHON_CRASH = -1
PENDING = -2

# Set by a driver recording a new reference: each Tally then keeps every case's record, in order
recording = False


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


def _read_text(path: str | Path) -> str:
    data = Path(path).read_bytes()
    if str(path).endswith(".zst"):
        data = zstd.decompress(data)
    return data.decode("latin-1")  # one character per byte, as the C++ wrote it


def read_transcripts(paths: Iterable[str | Path]) -> dict[str, tuple[int, str]]:
    """The cases of the transcripts (one, or a sharded run's parts): what -> (outcome, record)."""
    cases: dict[str, tuple[int, str]] = {}
    for path in paths:
        text = _read_text(path)
        heads = list(_CASE.finditer(text))
        for i, m in enumerate(heads):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
            cases[m[1]] = (int(m[2]), text[m.end() : end])
    return cases


def write_transcript(path: str | Path, cases: Iterable[tuple[str, int, str]]) -> None:
    """Writes the cases, (what, outcome, record) in order, as a transcript: compressed if path ends in .zst, the same
    bytes for the same cases every time."""
    data = "".join(f"######## {what} | {code:d}\n{text}" for what, code, text in cases).encode("latin-1")
    if str(path).endswith(".zst"):
        options: dict[int, int] = {
            zstd.CompressionParameter.compression_level: 19,
            zstd.CompressionParameter.window_log: 27,
            zstd.CompressionParameter.enable_long_distance_matching: 1,
        }
        data = zstd.compress(data, options=options)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(data)


def _latin1(text: str) -> str:
    """text as a transcript can hold it: anything past one byte as a backslash escape."""
    return text.encode("latin-1", "backslashreplace").decode("latin-1")


def as_record(o: Outcome) -> tuple[int, str]:
    """How a case's outcome is written in the reference: its exit status and what it wrote; an exception's last line
    (not the traceback, whose line numbers change with every edit); or why it is pending."""
    if o.status == "ok":
        return o.code, o.text
    if o.status.startswith("pending"):
        return PENDING, _latin1(o.status) + "\n"
    lines = [x.strip() for x in o.status.splitlines() if x.strip()]
    return PYTHON_CRASH, _latin1(lines[-1] if lines else o.status) + "\n"


@dataclass(slots=True)
class Tally:
    """How the cases compared."""

    same: int = 0
    pending: int = 0
    differ: int = 0
    known: int = 0  # the C++ baseline's crashes, which Python can't reproduce
    missing: int = 0  # cases the transcript doesn't have
    gone: int = 0  # cases the transcript has that didn't run
    reasons: dict[str, int] = field(default_factory=dict[str, int])
    crashes: dict[str, list[Any]] = field(default_factory=dict[str, list[Any]])  # error -> [count, an example]
    report: list[str] = field(default_factory=list[str])
    max_reported: int = field(default_factory=lambda: int(os.environ.get("DBAT_MAX_REPORTED", "50")))  # per shard
    # with recording on, every case's (what, outcome, record), in the order they ran
    record: list[tuple[str, int, str]] | None = field(default_factory=lambda: [] if recording else None)

    def add(self, what: str, ours: Outcome, theirs: tuple[int, str] | None) -> None:
        mine = as_record(ours)
        if self.record is not None:
            self.record.append((what, *mine))
        if theirs is not None and mine == theirs:  # a pending case or an exception the reference expects too
            self.same += 1
            return
        if ours.status.startswith("pending"):
            self.pending += 1
            self.reasons[ours.status] = self.reasons.get(ours.status, 0) + 1
            return
        if theirs is None:
            self.missing += 1
            self._note(f"{what}: not in the transcript (a new case: record it)")
            return
        code, text = theirs
        if code < PENDING:  # the C++ crashed here (its old transcripts)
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
            self._note(f"{what}: outcome {ours.code}, expected {code}")
        a, b = text.splitlines(), ours.text.splitlines()
        i = next((k for k, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b)))
        self._note(f"{what}: differs at line {i + 1}")
        self._note(f"  expected: {a[i] if i < len(a) else '(none)'!r}")
        self._note(f"  now:      {b[i] if i < len(b) else '(none)'!r}")
        if i < len(a) and a[i].startswith("rng "):  # the RNG ended elsewhere: where did the text first part?
            j = next((k for k, (x, y) in enumerate(zip(a, b, strict=False)) if k > i and x != y), None)
            if j is not None:
                self._note(f"  then at line {j + 1}, expected: {a[j]!r}")
                self._note(f"  then at line {j + 1}, now:      {b[j]!r}")

    def note_gone(self, theirs: dict[str, tuple[int, str]]) -> None:
        """The transcript's cases left in theirs (each driver pops the cases it runs) didn't run."""
        for what in theirs:
            self.gone += 1
            self._note(f"{what}: in the transcript, but it didn't run")

    def _note(self, line: str) -> None:
        if len(self.report) < self.max_reported:
            self.report.append(line)

    def merge(self, other: Tally) -> None:
        self.same += other.same
        self.pending += other.pending
        self.differ += other.differ
        self.known += other.known
        self.missing += other.missing
        self.gone += other.gone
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
                     f"(C++ crashes), {self.missing} not in the transcript, {self.gone} gone")  # fmt: skip
        for why, n in sorted(self.reasons.items(), key=lambda x: -x[1])[:top]:
            lines.append(f"  {n} {why}")
        return lines

    def ok(self, pending_allowed: bool = True) -> bool:
        """No case differs, is new or is gone; and, unless pending_allowed, none is pending. Against Python's own
        reference a pending case it has as pending too is the same, so one counted pending once ran: what it checked
        is no longer checked (as when the game loses a function a scene calls). Against an old C++ transcript pending
        is only what isn't ported yet."""
        return self.differ == 0 and self.missing == 0 and self.gone == 0 and (pending_allowed or self.pending == 0)
