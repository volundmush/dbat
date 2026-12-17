"""dbat.v1's messages (net/protocol.py, PORT_HISTORY.md §8.23): each out and back, what a client may leave out or add,
what it can't send and the code it's answered with, the game's text made plain, and the schema kept for the clients."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from dbat.net import protocol as p

SCHEMA = Path(__file__).parent.parent / "protocol" / "dbat.v1.schema.json"

SERVER: list[tuple[p.ServerMessage, dict[str, object]]] = [
    (
        p.Welcome(id=1, re=0, d=p.WelcomeData(session=7)),
        {"t": "welcome", "id": 1, "re": 0, "d": {"protocol": "dbat.v1", "session": 7}},
    ),
    (p.Text(id=2, text="@RGoku@n!\n"), {"t": "text", "id": 2, "text": "@RGoku@n!\n"}),
    (p.Prompt(id=3, text="> "), {"t": "prompt", "id": 3, "text": "> "}),
    (
        p.Input(id=4, d=p.InputData(mode="menu", secret=True)),
        {"t": "input", "id": 4, "d": {"mode": "menu", "secret": True}},
    ),
    (p.Clear(id=5), {"t": "clear", "id": 5}),
    (p.Display(id=6, d=p.DisplayData(colour=False)), {"t": "display", "id": 6, "d": {"colour": False}}),
    (
        p.Error(id=7, re=3, d=p.ErrorData(code="invalid"), text="No."),
        {"t": "error", "id": 7, "re": 3, "d": {"code": "invalid"}, "text": "No."},
    ),
    (
        p.Bye(id=8, d=p.ByeData(reason="restart", resume=True)),
        {"t": "bye", "id": 8, "d": {"reason": "restart", "resume": True}},
    ),
]
CLIENT: list[tuple[p.ClientMessage, dict[str, object]]] = [
    (p.Hello(), {"t": "hello", "d": {}}),
    (
        p.Hello(id=0, d=p.HelloData(client="web", width=100, resume=p.ResumeData(token="abc", last=12))),
        {"t": "hello", "id": 0, "d": {"client": "web", "width": 100, "resume": {"token": "abc", "last": 12}}},
    ),
    (p.Command(id=17, d=p.CommandData(line="say hi")), {"t": "cmd", "id": 17, "d": {"line": "say hi"}}),
    (p.ClientInfo(d=p.ClientInfoData(height=40)), {"t": "client.info", "d": {"height": 40}}),
]


@pytest.mark.parametrize(("message", "as_json"), SERVER, ids=lambda x: getattr(x, "t", ""))
def test_server_messages(message: p.ServerMessage, as_json: dict[str, object]) -> None:
    sent = p.encode(message)
    assert json.loads(sent) == as_json
    assert p.decode_server(sent) == message


@pytest.mark.parametrize(("message", "as_json"), CLIENT, ids=lambda x: getattr(x, "t", ""))
def test_client_messages(message: p.ClientMessage, as_json: dict[str, object]) -> None:
    sent = p.encode(message)
    assert json.loads(sent) == as_json
    assert p.decode_client(sent) == message
    assert p.decode_client(sent.encode()) == message


def test_every_message_is_tested() -> None:
    defs = p.schema()["$defs"]
    for side, messages in (("ServerMessage", SERVER), ("ClientMessage", CLIENT)):
        assert set(defs[side]["discriminator"]["mapping"]) == {m.t for m, _ in messages}


def test_fields_to_come_are_passed_over() -> None:
    got = p.decode_client('{"t": "cmd", "id": 1, "new": [1], "d": {"line": "look", "newer": true}}')
    assert got == p.Command(id=1, d=p.CommandData(line="look"))


def test_hello_needs_nothing() -> None:
    assert p.decode_client('{"t": "hello"}') == p.Hello()


@pytest.mark.parametrize(
    ("sent", "code", "re"),
    [
        ("", "bad_json", None),
        ('{"t": "cmd", "id": 4', "bad_json", None),
        (b'{"t": "cmd", "d": {"line": "\xff"}}', "bad_json", None),
        ("[1, 2]", "invalid", None),
        ('{"id": 4}', "unknown_type", 4),
        ('{"t": "dance", "id": 4}', "unknown_type", 4),
        ('{"t": "text", "id": 4, "text": "no, that is the server\'s"}', "unknown_type", 4),
        ('{"t": "cmd", "id": 4}', "invalid", 4),
        ('{"t": "cmd", "id": 4, "d": {"line": 5}}', "invalid", 4),
        ('{"t": "cmd", "id": -4, "d": {"line": "look"}}', "invalid", None),
        ('{"t": "cmd", "id": true, "d": {"line": "look"}}', "invalid", None),
        ('{"t": "client.info", "id": 4, "d": {"width": 0}}', "invalid", 4),
        ('{"t": "client.info", "id": 4, "d": {"width": "80"}}', "invalid", 4),
        (json.dumps({"t": "cmd", "id": 4, "d": {"line": "x" * (p.MAX_LINE + 1)}}), "too_long", 4),
        (" " * (p.MAX_MESSAGE + 1), "too_long", None),
    ],
    ids=range(15),
)
def test_what_cannot_be_used(sent: str | bytes, code: str, re: int | None) -> None:
    with pytest.raises(p.ProtocolError) as refused:
        p.decode_client(sent)
    assert (refused.value.code, refused.value.re) == (code, re)
    assert str(refused.value)


def test_the_longest_line_fits_however_it_is_written() -> None:
    line = "é" * p.MAX_LINE
    got = p.decode_client(json.dumps({"t": "cmd", "d": {"line": line}}))  # each é as \\u00e9
    assert isinstance(got, p.Command) and got.d.line == line


@pytest.mark.parametrize(
    ("text", "plain"),
    [
        ("one\r\ntwo\n\rthree\r\n\r\nfour", "one\ntwo\nthree\n\nfour"),
        ("\tbell\a@R", "\tbell\a@R"),
        (chr(27) + "[0mesc\0\x7f", "[0mesc"),  # (the game has none to send)
        ("café \udcff", "café �"),  # a byte that wasn't UTF-8 in its file
    ],
)
def test_text_is_plain(text: str, plain: str) -> None:
    message = p.Text(id=1, text=text)
    assert message.text == plain
    assert json.loads(p.encode(message))["text"] == plain


def test_the_schema_kept_is_the_models() -> None:
    assert json.loads(SCHEMA.read_text()) == p.schema(), (
        "the messages changed: cd py && .venv/bin/python -m dbat.net.protocol > protocol/dbat.v1.schema.json"
    )


def test_telnet_does_without_pydantic() -> None:
    """Neither the server nor the harness's index of the game's functions imports it: it takes a tenth of a second,
    which the drivers would spend in every forked case."""
    script = (
        "import sys, dbat.net.server\n"
        "from dbat.harness.scene_bindings import game_index\n"
        "game_index()\n"
        "print('pydantic' in sys.modules)"
    )
    ran = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True)
    assert ran.stdout.strip() == "False"
