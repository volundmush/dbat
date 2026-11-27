"""Limits and gains, as libs/dbat/src/systems/local_limits.cpp: so far set_title() and run_autowiz(), which making a
player uses."""

from __future__ import annotations

from dbat.entities.character_utils import send_to_char
from dbat.structs import GameWorld, char_data

__all__ = ["run_autowiz", "set_title"]


def set_title(g: GameWorld, ch: char_data | None, title: str) -> None:
    """quirk: titles are disabled, and setting one only says so."""
    if ch is not None:
        send_to_char(
            g, ch, "Title is disabled for the time being while Iovan works on a brand new and fancier title system.\r\n"
        )


def run_autowiz(g: GameWorld) -> None:
    """Rewrites the wizlist and immlist with the autowiz program, if the config says to."""
    if g.config_info.autowiz.use_autowiz:
        raise NotImplementedError("running autowiz (an outside program) and rebooting the wizlists")
