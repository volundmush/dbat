"""dbat.v1, the messages a game session and its client exchange when they don't speak telnet (PORT_HISTORY.md §6.3,
§8.23): a model for each, the one place their shapes are written down. Each is a JSON object:

    {"t": "text", "id": 12, "text": "@RGoku@n punches you!\\n"}

t is its type; id its sender's number for it (the server numbers every message, from 1; a client may); re the id of
the message it answers; d what its type carries; and text the game's text, with its colour codes ("@R") for the client
to work out. What text never has: an ANSI escape, or a line end but "\\n".

Within dbat.v1 changes only add: types, and fields that may be left out. So a client passes over a type, a field or a
reason it doesn't know, and the server passes over a field it doesn't know, and answers a type it doesn't with an
error.

`python -m dbat.net.protocol` prints the JSON Schema, which py/protocol/dbat.v1.schema.json keeps for the clients:

    cd py && .venv/bin/python -m dbat.net.protocol > protocol/dbat.v1.schema.json

Importing this loads pydantic (a tenth of a second), which a telnet session has no use for: only net/message_link.py
and what serves it do."""

from __future__ import annotations

import json
from typing import Annotated, Any, Final, Literal, cast

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, TypeAdapter, ValidationError
from pydantic_core import from_json

from dbat.consts import MAX_INPUT_LENGTH
from dbat.net.link import LeaveReason
from dbat.util.encoding import encode as encode_text

__all__ = [
    "MAX_LINE",
    "MAX_MESSAGE",
    "MAX_SIZE",
    "MAX_TTYPE",
    "PROTOCOL",
    "Bye",
    "Clear",
    "ClientInfo",
    "ClientMessage",
    "Command",
    "Display",
    "Error",
    "ErrorCode",
    "GameText",
    "Hello",
    "Input",
    "InputMode",
    "LeaveReason",
    "Prompt",
    "ProtocolError",
    "ServerMessage",
    "Text",
    "Welcome",
    "decode_client",
    "decode_server",
    "encode",
    "schema",
]

PROTOCOL: Final = "dbat.v1"  # the WebSocket subprotocol, and what welcome says
MAX_LINE: Final = MAX_INPUT_LENGTH - 2  # the longest line typed, in characters: what clean_line() keeps of one
MAX_MESSAGE: Final = 128 * 1024  # the longest message from a client, in bytes (a whole line, every character escaped)
MAX_SIZE: Final = 10_000  # the widest and the highest a terminal may be
MAX_TTYPE: Final = 64  # the longest terminal type, in characters

# The control characters text may have are the line end, the tab and the bell; "\r" goes as "\r\n" and "\n\r" both do
_DROPPED: Final = {c: None for c in (*range(0x20), 0x7F) if chr(c) not in "\n\t\a"}


def _plain(text: object) -> object:
    """The game's text as a message has it: its line ends "\\n", no other control characters, and bytes that weren't
    UTF-8 in a file (util/encoding.py) marked as such."""
    if not isinstance(text, str):
        return text
    if not text.isascii():
        text = encode_text(text).decode("utf-8", "replace")
    return text.translate(_DROPPED)


type GameText = Annotated[str, BeforeValidator(_plain)]
type Size = Annotated[int, Field(ge=1, le=MAX_SIZE)]
type ErrorCode = Literal["bad_json", "unknown_type", "invalid", "too_long", "unsupported"]
type InputMode = Literal["command", "menu", "editor"]


class _Data(BaseModel):
    """What a message's d holds"""

    model_config = ConfigDict(strict=True, frozen=True, extra="ignore")


class _Message(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="ignore")


# ---- from the server ----


class _FromServer(_Message):
    id: int = Field(ge=1, description="The server's number for it: each message's is one more than the last's")
    re: int | None = Field(default=None, description="The id of the client's message it answers")


class WelcomeData(_Data):
    protocol: str = PROTOCOL
    session: int = Field(description="The session's number, as the game's who and logs have it")
    resume: str | None = Field(
        default=None, description="The token that takes the session up again, once, if it can be"
    )


class Welcome(_FromServer):
    """The answer to hello."""

    t: Literal["welcome"] = "welcome"
    d: WelcomeData


class Text(_FromServer):
    """What the game says, to go after what it said before."""

    t: Literal["text"] = "text"
    text: GameText


class Prompt(_FromServer):
    """The prompt, in place of the last one, when it changes (empty: there is none)."""

    t: Literal["prompt"] = "prompt"
    text: GameText


class InputData(_Data):
    mode: InputMode = Field(description="A command, a menu's answer, or a line of the text being written")
    secret: bool = Field(default=False, description="A password: what's typed isn't to be shown, nor kept")


class Input(_FromServer):
    """What the next line typed is for, when that changes."""

    t: Literal["input"] = "input"
    d: InputData


class Clear(_FromServer):
    """The screen is to be cleared."""

    t: Literal["clear"] = "clear"


class DisplayData(_Data):
    colour: bool = Field(description="Whether the player wants colour; if not, the codes are only taken out")
    compact: bool | None = Field(
        default=None,
        description="Whether the prompt goes right after the text, with no blank line between them: at first it does, "
        "and it is left out while that hasn't changed",
    )


class Display(_FromServer):
    """How the player wants text shown: at the start, and when it changes."""

    t: Literal["display"] = "display"
    d: DisplayData


class ErrorData(_Data):
    code: ErrorCode


class Error(_FromServer):
    """A message the server couldn't use (re is its id, if it had one); the session carries on."""

    t: Literal["error"] = "error"
    d: ErrorData
    text: GameText


class ByeData(_Data):
    reason: LeaveReason
    resume: bool = Field(
        default=False,
        description="Whether the session can be taken up again, with welcome's token, once the server is back",
    )


class Bye(_FromServer):
    """The last message: the server is closing the connection."""

    t: Literal["bye"] = "bye"
    d: ByeData
    text: GameText | None = None


type ServerMessage = Annotated[
    Welcome | Text | Prompt | Input | Clear | Display | Error | Bye, Field(discriminator="t")
]  # fmt: skip


# ---- from the client ----


class _FromClient(_Message):
    id: int | None = Field(default=None, ge=0, description="The client's number for it, for an error to name")


class ResumeData(_Data):
    token: str = Field(max_length=256, description="The last welcome's")
    last: int = Field(
        ge=0,
        description="The id of the last message it had from the server (which doesn't send again what came after)",
    )


class _AboutTerminal(_Data):
    """What a client in front of another, telnet's say, has been told of it"""

    width: Size | None = Field(default=None, description="In characters")
    height: Size | None = Field(default=None, description="In lines")
    ttype: str | None = Field(
        default=None, max_length=MAX_TTYPE, description="The terminal's type, as telnet's TTYPE has it"
    )
    mtts: int | None = Field(default=None, ge=0, le=0xFFFF, description="What it can do, as the bits of MTTS")


class HelloData(_AboutTerminal):
    client: str | None = Field(default=None, max_length=64, description="The client's name")
    version: str | None = Field(default=None, max_length=64)
    every_prompt: bool | None = Field(
        default=None, description="Send the prompt after each burst of text, changed or not: it marks the burst's end"
    )
    ticket: str | None = Field(default=None, max_length=256, description="A play ticket: whom to play, without menus")
    resume: ResumeData | None = Field(
        default=None, description="The session to take up again, its connection lost or the server restarted"
    )


class Hello(_FromClient):
    """The first message, and only the first."""

    t: Literal["hello"] = "hello"
    d: HelloData = HelloData()


class CommandData(_Data):
    line: str = Field(max_length=MAX_LINE, pattern=r"^[^\r\n]*$", description="One line, without its end")


class Command(_FromClient):
    """A line typed: a command, a menu's answer, or a line of text, as the last input message said."""

    t: Literal["cmd"] = "cmd"
    d: CommandData


class ClientInfoData(_AboutTerminal):
    """(What's left out hasn't changed.)"""


class ClientInfo(_FromClient):
    """What has changed about the client since its hello; what's left out hasn't."""

    t: Literal["client.info"] = "client.info"
    d: ClientInfoData


type ClientMessage = Annotated[Hello | Command | ClientInfo, Field(discriminator="t")]


# ---- to and from JSON ----

_client: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)
_server: TypeAdapter[ServerMessage] = TypeAdapter(ServerMessage)


class ProtocolError(Exception):
    """A client's message that can't be used: the code to answer it with, what was wrong, and its id if it had one."""

    def __init__(self, code: ErrorCode, why: str, re: int | None = None) -> None:
        super().__init__(why)
        self.code: ErrorCode = code
        self.re = re


def encode(message: ServerMessage | ClientMessage) -> str:
    """The message as JSON, what it leaves out left out."""
    return message.model_dump_json(exclude_none=True)


def _id_of(data: str | bytes) -> int | None:
    """The id of a message that isn't right otherwise, if it has one"""
    try:
        found: object = from_json(data)
    except ValueError:
        return None
    number = cast("dict[str, object]", found).get("id") if isinstance(found, dict) else None
    return number if type(number) is int and number >= 0 else None


_CODES: dict[str, ErrorCode] = {
    "json_invalid": "bad_json",
    "union_tag_invalid": "unknown_type",
    "union_tag_not_found": "unknown_type",
    "string_too_long": "too_long",
}


def decode_client(data: str | bytes) -> ClientMessage:
    """The message a client sent; ProtocolError if it can't be used."""
    if len(data) > MAX_MESSAGE:
        raise ProtocolError("too_long", f"A message is at most {MAX_MESSAGE} bytes")
    try:
        return _client.validate_json(data)
    except ValidationError as e:
        first = e.errors(include_url=False, include_context=False, include_input=False)[0]
        where = ".".join(str(p) for p in first["loc"][1:])  # (past the type, which the union puts first)
        why = f"{where}: {first['msg']}" if where else first["msg"]
        raise ProtocolError(_CODES.get(first["type"], "invalid"), why, _id_of(data)) from e


def decode_server(data: str | bytes) -> ServerMessage:
    """The message the server sent, for a client in Python (the portal, the tests); ValidationError if it isn't one
    this version knows."""
    return _server.validate_json(data)


def schema() -> dict[str, Any]:
    """The JSON Schema of every message: ClientMessage and ServerMessage in $defs, and each one's own."""
    found, shared = TypeAdapter.json_schemas(
        [("ClientMessage", "validation", _client), ("ServerMessage", "serialization", _server)]
    )
    defs: dict[str, Any] = dict(shared["$defs"])
    for one in defs.values():  # t has a default in Python, but every message has one
        if "t" in one.get("properties", {}):
            one["required"] = ["t", *one.get("required", [])]
    for (name, _), one in found.items():
        if one != {"$ref": f"#/$defs/{name}"}:
            defs[name] = one
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": PROTOCOL,
        "description": "The messages of a game session that isn't telnet's. "
        "Generated by `python -m dbat.net.protocol`: change the models there, not this.",
        "anyOf": [{"$ref": "#/$defs/ClientMessage"}, {"$ref": "#/$defs/ServerMessage"}],
        "$defs": dict(sorted(defs.items())),
    }


if __name__ == "__main__":
    print(json.dumps(schema(), indent=2))
