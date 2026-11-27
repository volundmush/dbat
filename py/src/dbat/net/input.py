"""Queued input, as libs/dbat/src/net/input.cpp: so far the queue itself. (Reading from a socket is P6.)"""

from __future__ import annotations

from dbat.consts import MAX_INPUT_LENGTH
from dbat.structs import txt_line, txt_q

__all__ = ["get_from_q", "write_to_q"]


def write_to_q(txt: str, queue: txt_q, aliased: bool) -> None:
    queue.lines.append(txt_line(text=txt, aliased=aliased))
    if not aliased:
        queue.typed += 1


def get_from_q(queue: txt_q) -> txt_line | None:
    if not queue.lines:
        return None
    line = queue.lines.pop(0)
    if not line.aliased:
        queue.typed -= 1
    if len(line.text) > MAX_INPUT_LENGTH - 1:  # lines are queued at most this long
        line.text = line.text[: MAX_INPUT_LENGTH - 1]
    return line
