"""Connections, as libs/dbat/src/net/connection.cpp: so far making a descriptor and reading and clearing its output,
as the test harness does. (Sockets are networking, P6: the harness's descriptors have none.)"""

from __future__ import annotations

from dbat.consts import CON_GET_USER, HOST_LENGTH
from dbat.entities.game_world import game_now
from dbat.net.output import reset_output
from dbat.structs import GameWorld, descriptor_data

__all__ = [
    "add_descriptor",
    "desc_discard_output",
    "desc_output",
    "desc_rewrite_output",
    "desc_set_connected",
    "init_descriptor",
]


def init_descriptor(g: GameWorld, newd: descriptor_data, sock: object | None) -> None:
    newd.sock = sock
    newd.login_time = game_now(g)
    newd.has_prompt = True  # prompt is part of greetings
    newd.connected = CON_GET_USER
    # Numbers run from 1 to 999 and wrap, skipping any still in use.
    while True:
        g.last_desc += 1
        if g.last_desc == 1000:
            g.last_desc = 1
        if not (g.descriptors.find(g.last_desc) is not None and g.descriptors.size() < 999):
            break
    newd.desc_num = g.last_desc


def add_descriptor(g: GameWorld, sock: object | None, host: str) -> descriptor_data:
    d = descriptor_data()
    d.host = host[:HOST_LENGTH]
    init_descriptor(g, d, sock)
    g.descriptors.add(d.desc_num, d)
    return d


def desc_output(d: descriptor_data) -> str:
    return d.out.text


def desc_discard_output(g: GameWorld, d: descriptor_data) -> None:
    reset_output(g, d.out)


def desc_rewrite_output(d: descriptor_data, text: str) -> None:
    d.out.text = text


def desc_set_connected(d: descriptor_data, v: int) -> None:
    d.connected = v
