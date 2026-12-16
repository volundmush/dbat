"""The login journeys (harness/login.py) played over both kinds of link at once, telnet's and dbat.v1's (PYTHON_PORT.md
§8.24): the same game must come of either.

    python -m dbat.harness.both [PREFIX]

Each session's link is a Both. What's typed comes as dbat.v1 commands, and what the game says goes to a TelnetLink and
to a MessageLink. At each flush, the messages, shown as a terminal would show them, must be what telnet's client was
sent. And the journey's record, which is telnet's side of it, must be the login reference's: so lines that come as
messages do what typed ones do. (There is no reference of its own, nor anything to record.)

The journeys left out are those about telnet's bytes (TELNET_ONLY)."""

from __future__ import annotations

import sys

from dbat.consts import ConnectionState, PrefFlag
from dbat.harness import login
from dbat.harness.cases import REFERENCE, Tally
from dbat.net import protocol as p
from dbat.net.colour import CLEAR_SCREEN, colourize
from dbat.net.link import FlushResult, LeaveReason, ReadResult
from dbat.net.message_link import MessageLink
from dbat.net.platform import IoResult, IoStatus
from dbat.net.telnet_link import TelnetLink
from dbat.net.transport import Transport
lazy from dbat.net.session import GameSession

__all__ = ["Both", "main", "run_shard"]

# The doings of a journey about telnet's bytes: input that isn't whole lines (or more than a line may be), a socket
# that takes only part of what it's given, and output past telnet's buffer, which holds text with its escapes in it
TELNET_ONLY = frozenset(
    {"@raw", "@fill", "@lines", "@sndbuf", "@drain", "@stall", "@eof", "@output", "@colours", "@text"}
)


class _Kept:
    """A transport that also keeps what it sends"""

    def __init__(self, transport: Transport) -> None:
        self.transport = transport
        self.sent = b""

    @property
    def handle(self) -> int | None:
        return self.transport.handle

    def send(self, data: bytes) -> IoResult:
        result = self.transport.send(data)
        if result.status is IoStatus.done:
            self.sent += data[: result.bytes]
        return result

    def receive(self, most: int) -> IoResult:
        return self.transport.receive(most)

    def close(self) -> None:
        self.transport.close()


class Both(MessageLink):
    """One session's game over both kinds of link. It is a message client's, with a telnet client's beside it, over
    transport, that is sent what the game says too. What transport receives is the lines typed."""

    __slots__ = ("colour", "compared", "prompt", "telnet", "wire")

    def __init__(self, transport: Transport) -> None:
        super().__init__()
        self.wire = _Kept(transport)
        self.telnet = TelnetLink(self.wire)
        # the message client, as a terminal: what it was last told
        self.colour = True
        self.prompt = ""
        self.compared: list[p.ServerMessage] = []  # every message it has had
        self.receive(p.encode(p.Hello()))

    @property
    def handle(self) -> int | None:
        return self.telnet.handle

    @property
    def pending(self) -> bool:
        return self.telnet.pending

    # ---- what's said ----

    def _seen(self, t: GameSession) -> str:
        """What the messages waiting show on the terminal"""
        shown = ""
        for message in self.drain():
            self.compared.append(message)
            match message:
                case p.Text():
                    shown += self._show(t, message.text)
                case p.Clear():
                    shown += CLEAR_SCREEN
                case p.Display():
                    self.colour = message.d.colour
                case p.Prompt():
                    self.prompt = message.text
                case _:
                    assert isinstance(message, p.Input | p.Welcome), f"not expected: {message}"
        return shown

    def _show(self, t: GameSession, text: str) -> str:
        return colourize(t.world, text, self.colour, {}, 1 << 20).text

    def _same(self, shown: str) -> None:
        """What the messages showed is what telnet's client has been sent since the last time."""
        sent = self.wire.sent.decode().replace("\r", "")
        self.wire.sent = b""
        shown = shown.replace("\r", "")
        assert shown == sent, f"the messages show {shown!r}, but telnet was sent {sent!r}"

    def send(self, t: GameSession, text: str) -> int:
        assert "@x" not in text, "telnet picks @x's colour with the game's generator, a client with its own"
        overflows, overf = t.world.buf_overflows, t.character is not None and t.character.overf
        left = super().send(t, text)
        t.world.buf_overflows = overflows  # (telnet's side counts it)
        if t.character is not None:
            t.character.overf = overf
        telnets = self.telnet.send(t, text)
        assert (left == 0) == (telnets == 0), "only one of them overflowed"
        return telnets

    def clear_screen(self, t: GameSession) -> None:
        super().clear_screen(t)
        self.telnet.clear_screen(t)

    def send_now(self, t: GameSession, text: str) -> bool:
        self._open(t)
        told = self.telnet.send_now(t, text)
        super().send_now(t, text)
        if told:
            self._same(self._seen(t))
        return told

    def _open(self, t: GameSession) -> None:
        """(Its hello is there from the start, but a journey flushes the greeting before it types anything.)"""
        if not self.opened:
            super().read(t)

    def flush(self, t: GameSession) -> FlushResult:
        self._open(t)
        interrupts = t.has_prompt
        result = self.telnet.flush(t)
        if result is not FlushResult.SENT:
            return result
        snooper, t.snoop_by = t.snoop_by, None  # (who has had telnet's copy)
        assert super().flush(t) is FlushResult.SENT
        t.snoop_by = snooper
        shown = ("\n" if interrupts else "") + self._seen(t)
        ch = t.character
        if t.state is ConnectionState.PLAYING and ch is not None and not ch.is_npc():
            assert ch.player_specials is not None
            shown += "" if PrefFlag.COMPACT in ch.player_specials.pref else "\n"
        if t.state not in (ConnectionState.CLOSE, ConnectionState.DISCONNECT):  # (one leaving isn't prompted)
            shown += self._show(t, self.prompt)
        self._same(shown)
        return result

    def send_rest(self, t: GameSession) -> None:
        self.telnet.send_rest(t)
        super().send_rest(t)
        self._same(self._seen(t))

    # ---- what's typed ----

    def read(self, t: GameSession) -> ReadResult:
        got = self.wire.receive(1 << 16)
        if got.status is IoStatus.done:
            for line in got.data.decode("utf-8", "replace").removesuffix("\r\n").split("\r\n"):
                self.receive(p.encode(p.Command(d=p.CommandData(line=line))))
        elif got.status is not IoStatus.would_block:
            self.hang_up()
        return super().read(t)

    # ---- its end ----

    def refuse(self, why: str) -> None:
        self.telnet.refuse(why)
        super().refuse(why)
        [bye] = self.drain()
        assert isinstance(bye, p.Bye) and bye.d.reason == "refused"
        assert (bye.text or "").replace("\r", "") == self.wire.sent.decode().replace("\r", "")

    def close(self, t: GameSession, reason: LeaveReason) -> None:
        self.telnet.close(t, reason)
        super().close(t, reason)
        [bye] = self.drain()
        assert isinstance(bye, p.Bye), f"not its bye: {bye}"
        self.compared.append(bye)


def about_telnet(j: login.journey) -> bool:
    return any(line.split(" ")[0] in TELNET_ONLY for line in (*j.lines, *j.after))


def run_shard(transcript: str, shard: int, shards: int, only: str | None) -> Tally:
    return login.run_shard(transcript, shard, shards, only, link=Both, leave_out=about_telnet)


def main(argv: list[str] | None = None) -> int:
    from dbat.harness.techniques import main as drive

    args = list(sys.argv[1:] if argv is None else argv)
    if "--shard" not in args:  # (a worker's are its own)
        if any(a.startswith("--") for a in args):
            print(__doc__)
            return 2
        args = [str(REFERENCE / "login"), *args]
    return drive(args, "dbat.harness.both", run_shard)


if __name__ == "__main__":
    sys.exit(main())
