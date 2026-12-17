"""Slow work kept out of the tick (PORT_HISTORY.md §9.2), such as hashing a password: it is done on another thread, and
what's to come of it is done in a later pass, back on the game's. The work touches nothing of the game's."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Protocol

from dbat.util.log import mud_log

__all__ = ["Jobs", "JobsAtOnce", "ThreadJobs"]


class Jobs(Protocol):
    def run[T](self, work: Callable[[], T], done: Callable[[T], None], failed: Callable[[], None]) -> None:
        """Does work, then done with its result in a later pass; or failed, if work raised (which is logged)."""
        ...


class JobsAtOnce:
    """The harness's, and any world's that no driver runs: all of it done there and then."""

    __slots__ = ()

    def run[T](self, work: Callable[[], T], done: Callable[[T], None], failed: Callable[[], None]) -> None:
        done(work())


class ThreadJobs:
    """The driver's: work on a few threads. wake is called, on any thread, as each piece ends."""

    __slots__ = ("_ended", "_pool", "_wake")

    def __init__(self, wake: Callable[[], None], threads: int = 2) -> None:
        self._pool = ThreadPoolExecutor(threads, "job")
        self._wake = wake
        self._ended: deque[Callable[[], None]] = deque()

    def run[T](self, work: Callable[[], T], done: Callable[[T], None], failed: Callable[[], None]) -> None:
        def ended(future: Future[Any]) -> None:
            if future.cancelled():
                return
            self._ended.append(lambda: _finish(future, done, failed))
            self._wake()

        self.submit(work).add_done_callback(ended)

    def submit[T](self, work: Callable[[], T]) -> Future[T]:
        """Does work, for a caller that isn't the game: nothing comes of it in a pass."""
        return self._pool.submit(work)

    def finish(self) -> None:
        """What's to come of the work that has ended: called in a pass."""
        for _ in range(len(self._ended)):
            self._ended.popleft()()

    def close(self) -> None:
        """The work not yet begun is dropped."""
        self._pool.shutdown(wait=False, cancel_futures=True)


def _finish[T](future: Future[T], done: Callable[[T], None], failed: Callable[[], None]) -> None:
    problem = future.exception()
    if problem is None:
        done(future.result())
    else:
        mud_log(f"SYSERR: a job failed: {type(problem).__name__}: {problem}")
        failed()
