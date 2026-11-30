"""The interpreter, as libs/dbat/src/dg/run.cpp (and dbat/dg/run.hpp): runs a trigger's program by walking its tree,
with the blocks it is inside on the frame stack in trig.run. A wait keeps the frames, and the run carries on from them
when it is over."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from dbat.consts import MAX_SCRIPT_DEPTH, SCRIPT_ERROR_CODE, TRIG_NEW
from dbat.dg.dg_db_scripts import owner_ptr
from dbat.dg.dg_scripts import trig_get_vnum
from dbat.dg.program import (
    block,
    break_node,
    command_node,
    if_node,
    line,
    node,
    program,
    switch_node,
    while_node,
)
from dbat.entities import Character, Object
from dbat.structs import GameWorld, Trigger, script_data
from dbat.util.log import mud_log

__all__ = ["block_role", "frame", "run_result", "run_state", "script_driver", "trigger_ready"]

# For the references made with the C++'s run_trigger() patched to "return 1" (tools/py_ref.sh, tools/scripts_ref.sh):
# while set, every trigger runs as if its script were empty, and the engine is passed over. Test tooling only.
stubbed = False

PASSES_BEFORE_A_REST = 40  # loop passes in one go, before the run waits a pulse
MOST_PASSES = 5000  # loop passes in a whole run, before it is ended


class block_role(Enum):
    """What an open block is."""

    script = 0  # the script's own body
    branch = 1  # an if's branch
    loop = 2  # a while's body: at its end, the condition is tested again
    cases = 3  # a switch's body, entered at a label


@dataclass(slots=True)
class frame:
    role: block_role
    body: block
    next: int  # the body's next node to run
    of: node | None  # the if, while or switch; None for the script


@dataclass(slots=True)
class run_state:
    """Where a trigger instance's run is in its program: the blocks it is inside, innermost last, each with the next
    node to run in it."""

    prog: program | None = None  # what the frames point into, kept whatever happens to the trigger
    frames: list[frame] = field(default_factory=list[frame])  # none when not running
    passes: int = 0  # loop passes since the run started, for the 5,000 limit

    def running(self) -> bool:
        return bool(self.frames)

    def stop(self) -> None:
        self.frames = []
        self.prog = None

    def next_line(self) -> line | None:
        """The line the run carries on from: the next node's, or the line closing a block that has run to its end."""
        assert self.prog is not None or not self.frames
        for f in reversed(self.frames):
            assert self.prog is not None
            if f.next < len(f.body):
                return self.prog.lines[_first_line(f.body[f.next])]
            if f.of is not None:
                return self.prog.lines[_closing_line(f.of)]
        return None

    def opened_at(self, f: frame) -> line | None:
        """The line that opened f's block: the branch's own line, for an if's."""
        if f.of is None:
            return None
        assert self.prog is not None
        if isinstance(f.of, if_node):
            for b in f.of.branches:
                if b.body is f.body:
                    return self.prog.lines[b.line]
        return self.prog.lines[_first_line(f.of)]


def _run_of(trig: Trigger) -> run_state:
    if not isinstance(trig.run, run_state):
        trig.run = run_state()
    return trig.run


def _first_line(n: node) -> int:
    """The line a node starts at."""
    return n.branches[0].line if isinstance(n, if_node) else n.line


def _closing_line(n: node) -> int:
    """The line that closes the block a node opens."""
    if isinstance(n, if_node):
        return n.end
    if isinstance(n, (while_node, switch_node)):
        return n.done
    return n.line


@dataclass(slots=True)
class run_result:
    value: int = 0
    owner_gone: bool = False


class _outcome(Enum):
    end = 0  # the run is over
    pause = 1  # it keeps its place: it waits, or its owner was purged


class _runner:
    def __init__(self, g: GameWorld, go: owner_ptr, trig: Trigger, gone: list[bool]) -> None:
        self.g = g
        self.go = go
        self.sc: script_data | None = go.script
        self.trig = trig
        run = _run_of(trig)
        assert run.prog is not None
        self.prog: program = run.prog  # held, so that it outlasts the run whatever happens
        self.gone = gone  # [owner_gone], as the C++'s reference
        self.ret_val = 1
        self.passes = 0  # loop passes since this call began, or since a while last found its condition false

    def run(self) -> _outcome:
        frames = _run_of(self.trig).frames
        while not self.trig.extracted and frames:
            f = frames[-1]
            if f.next == len(f.body):
                o = self._close_block()
                if o is not None:
                    return o
                continue
            n = f.body[f.next]
            f.next += 1
            o = self._step(n)
            if o is not None:
                return o
        return _outcome.end

    def _line(self, at: int) -> line:
        return self.prog.lines[at]

    def _at(self, ln: int) -> None:
        from dbat.dg.errors import dg_ctx_set_line

        dg_ctx_set_line(self.g, self._line(ln))

    def _test(self, condition: object) -> bool:
        from dbat.dg.dg_eval import evaluate, is_true

        return is_true(evaluate(self.g, condition, self.go, self.sc, self.trig))  # type: ignore[arg-type]

    def _enter(self, role: block_role, body: block, nxt: int, of: node) -> None:
        _run_of(self.trig).frames.append(frame(role, body, nxt, of))

    def _close_block(self) -> _outcome | None:
        """The innermost block has run to its end."""
        from dbat.dg.dg_scripts import schedule_wait
        from dbat.dg.errors import script_log

        run = _run_of(self.trig)
        frames = run.frames
        f = frames[-1]
        if f.role == block_role.script:
            return _outcome.end
        if f.role in (block_role.branch, block_role.cases):
            assert f.of is not None
            self._at(_closing_line(f.of))
            frames.pop()
            return None
        w = f.of
        assert isinstance(w, while_node)
        depth = len(frames) - 1  # f may move while the condition runs
        self._at(w.done)
        if not self._test(w.condition):
            frames.pop()
            return None
        frames[depth].next = 0
        self.passes += 1
        run.passes += 1
        if self.passes == PASSES_BEFORE_A_REST:
            schedule_wait(self.g, self.go, self.trig, 1)
            return _outcome.pause
        if run.passes >= MOST_PASSES:
            script_log(self.g, "Trigger VNum {:d} has looped 5,000 times!!!", trig_get_vnum(self.g, self.trig))
            return _outcome.end
        return None

    def _step(self, n: node) -> _outcome | None:
        from dbat.dg.dg_eval import case_matches, evaluate
        from dbat.dg.dg_scripts import command_call, command_result, run_command
        from dbat.dg.dg_variables import render

        if isinstance(n, command_node):
            self._at(n.line)
            cmd = render(self.g, n.command, self.go, self.sc, self.trig)
            call = command_call(self.g, self.go, self.sc, self.trig, cmd, n.line, self)
            result = run_command(call)
            if result == command_result.halt:
                return _outcome.end
            if result == command_result.stop:
                return _outcome.pause
            return None
        if isinstance(n, break_node):
            frames = _run_of(self.trig).frames
            self._at(n.line)
            while True:
                role = frames.pop().role
                if role in (block_role.loop, block_role.cases):
                    return None
        if isinstance(n, if_node):
            for b in n.branches:
                self._at(b.line)
                if not b.tests or self._test(b.condition):
                    self._enter(block_role.branch, b.body, 0, n)
                    break
            return None
        if isinstance(n, while_node):
            self._at(n.line)
            if self._test(n.condition):
                self._enter(block_role.loop, n.body, 0, n)
            else:
                self.passes = 0  # quirk: only here, and not when a loop ends at its done
            return None
        assert isinstance(n, switch_node)
        self._at(n.line)
        subject = evaluate(self.g, n.subject, self.go, self.sc, self.trig)
        for lb in n.labels:
            if lb.is_default or case_matches(subject, lb.value):
                self._enter(block_role.cases, n.body, lb.at, n)
                break
        return None


def _run_trigger(g: GameWorld, go: owner_ptr, trig: Trigger, mode: int, gone: list[bool]) -> int:
    """Runs trig on go: from its first line (TRIG_NEW, as the dispatchers start it) or from where it waited
    (TRIG_RESTART). Gives the script's return value."""
    from dbat.dg.dg_handler import extract_script
    from dbat.dg.errors import script_log
    from dbat.entities.character_utils import char_get_mob_vnum, char_get_name
    from dbat.vnum import raw_or_none

    if stubbed:  # the patched C++ returns at its first instruction
        return 1
    sc = go.script
    if g.script_depth > MAX_SCRIPT_DEPTH:
        script_log(g, "Trigger {:d} recursed beyond maximum allowed depth.", trig_get_vnum(g, trig))
        if isinstance(go, Character):
            script_log(g, "It was attached to {} [{:d}]", char_get_name(go), raw_or_none(char_get_mob_vnum(g, go)))
        elif isinstance(go, Object):
            script_log(g, "It was attached to {} [{:d}]", go.short_description, raw_or_none(go.item_number))
        else:
            script_log(g, "It was attached to {} [{:d}]", go.name, go.number)
        # extract_script() works on rooms, but on mobiles and objects, it will be called again if the caller is
        # load_mtrigger or load_otrigger; if it is one of these, we must make sure the script is not just reloaded on
        # the next mob. We make the calling code decide how to handle it, so it doesn't get totally removed unless
        # it's a load_xtrigger().
        extract_script(g, go)
        return SCRIPT_ERROR_CODE

    g.script_depth += 1
    run = _run_of(trig)
    if mode == TRIG_NEW:
        assert isinstance(trig.program, program)
        run.prog = trig.program
        run.frames = [frame(block_role.script, trig.program.body, 0, None)]
        run.passes = 0
        assert sc is not None
        sc.context = 0

    g.dg_owner_purged = False
    r = _runner(g, go, trig, gone)
    # Once extracted, what the trigger belonged to may be gone, and free_trigger() has the rest.
    if r.run() == _outcome.end and not trig.extracted:
        trig.var_list.clear()
        _run_of(trig).stop()
    g.script_depth -= 1
    return r.ret_val


def script_driver(g: GameWorld, go: owner_ptr, trig: Trigger, mode: int) -> run_result:
    """Runs trig on go, from the top (TRIG_NEW) or from where it waited (TRIG_RESTART), with g.dg_ctx describing it,
    restoring the caller's context after. The result says whether go was purged meanwhile, as callers can't otherwise
    tell."""
    from dbat.dg.errors import dg_ctx_begin

    saved = g.dg_ctx
    result = run_result()
    if trig.extracted:  # an earlier trigger on the same thing removed this one
        return result
    dg_ctx_begin(g, go, trig)
    gone = [False]
    result.value = _run_trigger(g, go, trig, mode, gone)
    result.owner_gone = gone[0]
    g.dg_ctx = saved
    if trig.owner_gone:
        result.owner_gone = True
    return result


def trigger_ready(g: GameWorld, t: Trigger, word: int) -> bool:
    """Whether t has any of the types in word, isn't already running, and compiles (which it logs, once, if it
    doesn't)."""
    if not (t.trigger_type & word) or (isinstance(t.run, run_state) and t.run.running()):
        return False
    if isinstance(t.program, program) and t.program.runs():
        return True
    proto = t.index.proto if t.index is not None and t.index.proto is not None else t  # once for all its instances
    if not proto.refusal_logged:
        proto.refusal_logged = True
        mud_log(
            "SCRIPT ERR: trigger #{:d} '{}' does not run: its script has errors, logged when it was loaded or saved",
            trig_get_vnum(g, t),
            t.name,
        )
    return False
