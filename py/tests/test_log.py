"""The game log on loguru (util/log.py, PORT_HISTORY.md §8.22): the game's lines byte for byte as before, the stream
set_logfile() names, levels from the text, and the standard library's logging (asyncio's) in the same log."""

from __future__ import annotations

import asyncio
import io
import logging
import re
import sys
import time
from collections.abc import Iterator

import pytest
from loguru import logger

from dbat.util.log import mud_log, route_standard_logging, set_logfile
from dbat.util.stringutils import asctime_text


@pytest.fixture
def captured() -> Iterator[io.StringIO]:
    out = io.StringIO()
    set_logfile(out)
    yield out
    set_logfile(sys.stderr)


@pytest.fixture
def routed() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    route_standard_logging()
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


def _old_stamps(before: int, after: int) -> set[str]:
    """The time stamps the old mud_log() could have written between two moments."""
    return {f"{asctime_text(t)[4:][:15]:<15}" for t in range(before, after + 1)}


def test_a_line_is_as_it_always_was(captured: io.StringIO) -> None:
    before = int(time.time())
    mud_log("SYSERR: braces {kept} and 100% intact")
    after = int(time.time())
    line = captured.getvalue()
    stamp, sep, text = line.partition(" :: ")
    assert sep and text == "SYSERR: braces {kept} and 100% intact\n"
    assert stamp in _old_stamps(before, after)  # "Dec  4 09:43:00": asctime's day, space-padded


def test_set_logfile_swaps_the_stream(captured: io.StringIO) -> None:
    other = io.StringIO()
    mud_log("first")
    set_logfile(other)
    mud_log("second")
    assert captured.getvalue().endswith(" :: first\n") and "second" not in captured.getvalue()
    assert other.getvalue().endswith(" :: second\n")


def test_the_level_comes_from_the_text(captured: io.StringIO) -> None:
    levels: list[str] = []
    sink = logger.add(lambda m: levels.append(m.record["level"].name), level=0)
    try:
        mud_log("SYSERR: broken")
        mud_log("WARNING: odd")
        mud_log("Booting.")
    finally:
        logger.remove(sink)
    assert levels == ["ERROR", "WARNING", "INFO"]


def test_standard_logging_lands_in_the_game_log(captured: io.StringIO, routed: None) -> None:
    logging.getLogger("weft").warning("listening on %d", 4000)
    logging.getLogger("weft").debug("not below INFO")
    assert re.fullmatch(r"\w{3} [ \d]\d \d\d:\d\d:\d\d :: weft: listening on 4000\n", captured.getvalue())


def test_an_asyncio_callback_error_is_logged_with_its_traceback(captured: io.StringIO, routed: None) -> None:
    def broken() -> None:
        raise ZeroDivisionError("in a callback")

    async def main() -> None:
        asyncio.get_running_loop().call_soon(broken)
        await asyncio.sleep(0.01)

    asyncio.run(main())
    log = captured.getvalue()
    assert " :: asyncio: Exception in callback" in log
    assert "Traceback (most recent call last):" in log and "ZeroDivisionError: in a callback" in log
