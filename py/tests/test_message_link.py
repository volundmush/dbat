"""A client that speaks dbat.v1 (net/message_link.py, PYTHON_PORT.md §8.23), with no network: logging in and playing,
what it's told besides the text, what it may not do, and the same game over telnet (the parity test)."""

from __future__ import annotations

import os
import sys
from collections.abc import Container, Iterator
from dataclasses import dataclass, field

import pytest

from dbat.consts import LARGE_BUFSIZE, MAX_QUEUED_INPUT, AdminLevel, ConnectionState, PrefFlag
from dbat.entities.flags import set_flag
from dbat.entities.game_world import game_world_create
from dbat.harness import th
from dbat.harness.live import ACCOUNT
from dbat.harness.login import load_grid
from dbat.loop.game_loop import GameLoop
from dbat.net import protocol as p
from dbat.net.colour import CLEAR_SCREEN, colourize, finish_codes, resolve_choices
from dbat.net.connection import admit, close_all
from dbat.net.link import FlushResult, LeaveReason, Link, ReadResult
from dbat.net.message_link import MAX_INBOX, MAX_OUTBOX, MessageLink
from dbat.net.platform import IoResult, IoStatus
from dbat.net.session import GameSession
from dbat.net.telnet_link import TelnetLink
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.structs import GameWorld
from dbat.util.log import set_logfile


@dataclass
class Client:
    """A dbat.v1 client: its session, and every message it has had"""

    d: GameSession
    link: MessageLink
    had: list[p.ServerMessage] = field(default_factory=lambda: [])

    def take(self) -> list[p.ServerMessage]:
        """What has come since the last take, through JSON as it would come"""
        new = [p.decode_server(p.encode(m)) for m in self.link.drain()]
        self.had += new
        return new

    def put(self, message: p.ClientMessage) -> None:
        self.link.receive(p.encode(message))

    def run(self) -> list[p.ServerMessage]:
        """A pass of the game, as a driver runs one"""
        one_pass(self.d)
        return self.take()

    def type(self, line: str) -> list[p.ServerMessage]:
        self.put(p.Command(d=p.CommandData(line=line)))
        return self.run()


def one_pass(d: GameSession) -> None:
    loop = GameLoop(d.world)
    if d.read() is ReadResult.LOST:
        d.close()
        return
    if d.character is not None:
        d.character.wait = 0
    loop.run_commands()
    if d.link.pending and d.flush() is not FlushResult.LOST:
        d.has_prompt = True
    loop.finish_sessions()
    if d.link.pending:  # (what finish_sessions queued, which the next pass would send)
        d.flush()


def said(messages: list[p.ServerMessage]) -> str:
    return "".join(m.text for m in messages if isinstance(m, p.Text))


def connect(g: GameWorld, link: Link | None = None) -> Client:
    link = link or MessageLink()
    d = admit(g, link, "example.org")
    assert d is not None
    assert isinstance(link, MessageLink)
    return Client(d, link)


def opened(g: GameWorld) -> Client:
    """One that has said hello and had its greeting"""
    c = connect(g)
    c.put(p.Hello(id=1))
    c.run()
    return c


@pytest.fixture
def g() -> Iterator[GameWorld]:
    """No world, only room for players: sessions stay at the user name"""
    g = game_world_create()
    g.config_info.operation.max_playing = 10
    yield g
    close_all(g)


@pytest.fixture
def world() -> Iterator[GameWorld]:
    """The fixture world, with the account Probe and its character Builder"""
    g = th.th_boot_at(1_800_000_000)
    th.th_player_as(g, "Builder", AdminLevel.IMPLEMENTOR, Race.HUMAN, Sensei.ROSHI)
    os.makedirs("user/P-T", exist_ok=True)
    with open("user/P-T/probe.usr", "w", encoding="utf-8", newline="") as f:
        f.write(ACCOUNT)
    th.th_stop(g)
    g = th.th_start_again(1_800_000_000)
    yield g
    close_all(g)
    th.th_shutdown(g)
    set_logfile(sys.stderr)  # the log th wrote to is closed


# ---- hello ----


def test_hello_is_welcomed_before_anything_is_said(g: GameWorld) -> None:
    c = connect(g)
    assert c.run() == []  # the greeting waits
    c.put(p.Hello(id=5, d=p.HelloData(client="web", version="1", width=100, height=40)))
    welcome, display, greeting, wanted = c.run()
    assert welcome == p.Welcome(id=1, re=5, d=p.WelcomeData(session=c.d.number))
    assert display == p.Display(id=2, d=p.DisplayData(colour=True))
    assert isinstance(greeting, p.Text) and "@CEnter Username:@n\n" in greeting.text
    assert wanted == p.Input(id=4, d=p.InputData(mode="menu"))
    assert (c.link.client, c.link.version, c.link.width, c.link.height) == ("web", "1", 100, 40)
    c.put(p.ClientInfo(d=p.ClientInfoData(width=120)))
    c.run()
    assert (c.link.width, c.link.height) == (120, 40)


def test_hello_is_first_and_only_first(g: GameWorld) -> None:
    c = connect(g)
    for sent, code in (
        (p.Command(id=1, d=p.CommandData(line="Probe")), "invalid"),
        (p.Hello(id=2, d=p.HelloData(ticket="t")), "unsupported"),
        (p.Hello(id=3, d=p.HelloData(resume=p.ResumeData(token="t", last=9))), "unsupported"),
    ):
        c.put(sent)
        (error,) = c.run()
        assert isinstance(error, p.Error)
        assert (error.re, error.d.code) == (sent.id, code)
    c.put(p.Hello(id=4))
    assert isinstance(c.run()[0], p.Welcome)
    c.put(p.Hello(id=5))
    error = c.run()[0]
    assert isinstance(error, p.Error) and (error.re, error.d.code) == (5, "invalid")


def test_a_bad_message_is_answered_and_the_next_runs(g: GameWorld) -> None:
    c = opened(g)
    c.link.receive("{")
    c.link.receive('{"t": "dance", "id": 8}')
    c.link.receive('{"t": "cmd", "id": 9, "d": {"line": "two\\nlines"}}')
    c.link.receive('{"t": "cmd", "id": 10, "d": {"line": "Nobody"}}')
    got = c.run()
    assert [(m.re, m.d.code) for m in got if isinstance(m, p.Error)] == [
        (None, "bad_json"),
        (8, "unknown_type"),
        (9, "invalid"),
    ]
    assert c.d.state is ConnectionState.USER_CONF


# ---- a game ----


def test_a_client_logs_in_and_plays(world: GameWorld) -> None:
    c = opened(world)
    assert [m.d.secret for m in c.type("Probe") if isinstance(m, p.Input)] == [True]
    got = c.type("Pa55word1")
    assert [m.d.secret for m in got if isinstance(m, p.Input)] == [False]
    for line in ("1", "", "1"):
        got = c.type(line)
    assert c.d.state is ConnectionState.PLAYING
    assert [m.d for m in got if isinstance(m, p.Input)] == [p.InputData(mode="command")]
    prompts = [m.text for m in got if isinstance(m, p.Prompt)]
    assert len(prompts) == 1 and "PL" in prompts[0]
    got = c.type("say over messages")
    assert "@WYou say, '@Cover messages@W'@n" in said(got)
    assert not any(isinstance(m, p.Input | p.Prompt | p.Display) for m in got)  # nothing of theirs changed
    assert [m.id for m in c.had] == list(range(1, len(c.had) + 1))


def test_display_and_clear_go_in_turn(world: GameWorld) -> None:
    c = play(world)
    got = c.type("color on")  # (Builder was saved with it off)
    (display,) = [m for m in got if isinstance(m, p.Display)]
    assert display.d.colour is True
    c.d.send("before")
    c.d.clear_screen()
    c.d.send("after")
    c.d.flush()
    assert [(m.t, getattr(m, "text", None)) for m in c.take()] == [
        ("text", "before"),
        ("clear", None),
        ("text", "after"),
    ]


def play(g: GameWorld) -> Client:
    c = opened(g)
    for line in ("Probe", "Pa55word1", "1", "", "1"):
        c.type(line)
    assert c.d.state is ConnectionState.PLAYING
    return c


def test_every_password_is_secret(g: GameWorld) -> None:
    c = opened(g)
    for state in ConnectionState:
        if state in (ConnectionState.PLAYING, ConnectionState.CLOSE, ConnectionState.DISCONNECT):
            continue
        c.d.state = state
        c.d.send("?")
        c.d.flush()
        c.take()
        last = [m for m in c.had if isinstance(m, p.Input)][-1]
        assert last.d == p.InputData(mode="menu", secret="PASSWORD" in state.name), state
    c.d.state = ConnectionState.GET_USER


# ---- text ----


@pytest.mark.parametrize(
    ("text", "plain"),
    [
        ("@Rred@n @@R @x", "@Rred@n @@R @x"),
        ("@[1]a@[13]b@[0]c", "@ca@rb@nc"),
        ("@[99]a@[]b@[15]c", "@na@nb@wc"),
        ("@[3", "@y"),
        ("@[", ""),
        ("ends@", "ends@@"),
    ],
)
def test_choices_resolved(g: GameWorld, text: str, plain: str) -> None:
    assert resolve_choices(text, {}) == plain
    if "@x" not in text:
        assert colourize(g, plain, True, {}, 1000).text == colourize(g, text, True, {}, 1000).text
        assert colourize(g, plain, False, {}, 1000).text == colourize(g, text, False, {}, 1000).text


def test_choices_of_their_own(g: GameWorld) -> None:
    assert resolve_choices("@[1]a@n", {1: "1;31;44", 0: "0;32"}) == "@R@1a@g"


def test_overflow_is_cut_as_telnet_does(g: GameWorld) -> None:
    c = opened(g)
    assert c.d.character is not None
    assert c.d.send("x" * (LARGE_BUFSIZE - 3)) == 2
    assert not c.d.character.overf
    assert c.d.send("@@@Rlost") == 0  # cut to "@@": whole codes
    assert c.d.character.overf
    assert c.d.send("more") == 0
    c.d.flush()
    (text,) = c.take()
    assert isinstance(text, p.Text) and text.text.endswith("x@@**OVERFLOW**\n")
    assert c.d.send("room again") > 0


def test_a_code_is_never_cut_in_half(g: GameWorld) -> None:
    c = opened(g)
    c.d.send("x" * (LARGE_BUFSIZE - 2))
    assert c.d.send("@Rlost") == 0
    c.d.flush()
    assert said(c.take()).endswith("x **OVERFLOW**\n")


def test_a_line_cut_is_shown_as_typed(g: GameWorld) -> None:
    c = opened(g)
    c.put(p.Command(d=p.CommandData(line="@R" + "$" * (p.MAX_LINE - 2))))
    c.d.read()
    (told,) = c.take()
    assert isinstance(told, p.Text) and told.text.startswith("Line too long.  Truncated to:\n@@R$$")


# ---- its end ----


def bye(c: Client) -> p.Bye:
    c.take()
    last = c.had[-1]
    assert isinstance(last, p.Bye)
    assert sum(isinstance(m, p.Bye) for m in c.had) == 1
    assert c.d not in list(c.d.world.each_connection())
    return last


@pytest.mark.parametrize("reason", ["quit", "shutdown", "restart"])
def test_bye_says_why(g: GameWorld, reason: LeaveReason) -> None:
    c = opened(g)
    c.d.close(reason)
    assert bye(c).d.reason == reason
    c.link.receive('{"t": "hello"}')
    assert not c.d.send_now("more")
    assert c.take() == []


def test_quitting_the_menus(world: GameWorld) -> None:
    c = opened(world)
    c.d.send("Good bye.")
    c.d.state = ConnectionState.CLOSE
    c.run()
    assert "Good bye." in said(c.had)
    assert bye(c).d.reason == "quit"


def test_shutdown_is_said(g: GameWorld) -> None:
    c = opened(g)
    close_all(g)
    assert bye(c).d.reason == "shutdown"


def test_refused(g: GameWorld) -> None:
    g.config_info.operation.max_playing = 0
    link = MessageLink()
    assert admit(g, link, "example.org") is None
    (message,) = link.drain()
    assert isinstance(message, p.Bye) and message.d.reason == "refused"
    assert message.text is not None and message.text.startswith("Sorry, ")


def test_flood_of_commands(g: GameWorld) -> None:
    c = opened(g)
    for _ in range(MAX_QUEUED_INPUT + 1):
        c.put(p.Command(d=p.CommandData(line="x")))
    c.run()
    assert "Too many commands waiting to run" in said(c.had)
    assert bye(c).d.reason == "flood"


def test_flood_of_messages(g: GameWorld) -> None:
    c = opened(g)
    for _ in range(MAX_INBOX + 1):
        c.link.receive("{")
    c.run()
    assert bye(c).d.reason == "flood"


def test_slow_client(g: GameWorld) -> None:
    c = opened(g)
    for _ in range(MAX_OUTBOX):
        c.d.send("x")
        assert c.d.flush() is FlushResult.SENT
    c.d.send("x")
    assert c.d.flush() is FlushResult.LOST
    assert bye(c).d.reason == "slow"


def test_hang_up_reads_what_came_first(g: GameWorld) -> None:
    c = opened(g)
    c.put(p.Command(d=p.CommandData(line="last")))
    c.link.hang_up()
    assert c.d.read() is ReadResult.LOST
    assert [line.text for line in c.d.commands.lines] == ["last"]
    assert c.d.flush() is FlushResult.LOST
    assert c.d not in list(g.each_connection())


# ---- beside telnet ----


def test_snooping_between_the_two(g: GameWorld) -> None:
    c = opened(g)
    telnet, peer = th.th_connect(g)
    assert telnet is not None
    telnet.flush()
    os.read(peer, 65536)

    telnet.snooping, c.d.snoop_by = c.d, telnet
    c.d.send("@Rred@n @@R\r\n")
    c.d.flush()
    telnet.flush()
    assert "\x1b[1;31mred\x1b[0m @R\r\n" in os.read(peer, 65536).decode().replace("\n\r\n", "\r\n")
    telnet.snooping = c.d.snoop_by = None
    c.take()

    c.d.snooping, telnet.snoop_by = telnet, c.d
    telnet.send("@Rred@n @@R\r\n")
    telnet.flush()
    c.d.flush()
    assert "@Rred@n @@R\n" in said(c.take())
    telnet.snoop_by = c.d.snooping = None
    os.close(peer)


class Wire:
    """A transport that takes everything, and keeps it"""

    handle = None

    def __init__(self) -> None:
        self.sent = b""

    def send(self, data: bytes) -> IoResult:
        self.sent += data
        return IoResult(IoStatus.done, bytes=len(data))

    def receive(self, most: int) -> IoResult:
        raise AssertionError

    def close(self) -> None: ...


class Both(MessageLink):
    """One session's game over both kinds of link. At each flush, what the messages say, shown as a terminal would,
    is what telnet's client was sent, with the blank line and the prompt telnet puts after each."""

    __slots__ = ("colour", "compared", "prompt", "telnet", "wire")

    def __init__(self) -> None:
        super().__init__()
        self.wire = Wire()
        self.telnet = TelnetLink(self.wire)
        self.colour = True
        self.prompt = ""
        self.compared: list[p.ServerMessage] = []

    def send(self, t: GameSession, text: str) -> int:
        assert "@x" not in text  # telnet's picks with the game's generator, a client with its own
        left, telnets = super().send(t, text), self.telnet.send(t, text)
        assert (left == 0) == (telnets == 0)
        return left

    def clear_screen(self, t: GameSession) -> None:
        super().clear_screen(t)
        self.telnet.clear_screen(t)

    def send_now(self, t: GameSession, text: str) -> bool:
        raise AssertionError

    def flush(self, t: GameSession) -> FlushResult:
        interrupts = t.has_prompt
        self.wire.sent = b""
        assert self.telnet.flush(t) is FlushResult.SENT
        result = super().flush(t)
        assert result is FlushResult.SENT

        def show(text: str) -> str:
            return colourize(t.world, text, self.colour, {}, 1 << 20).text

        shown = "\r\n" if interrupts else ""
        for m in self.drain():
            self.compared.append(m)
            match m:
                case p.Text():
                    shown += show(m.text)
                case p.Clear():
                    shown += CLEAR_SCREEN
                case p.Display():
                    self.colour = m.d.colour
                case p.Prompt():
                    self.prompt = m.text
                case _:
                    assert isinstance(m, p.Input | p.Welcome)
        ch = t.character
        if t.state is ConnectionState.PLAYING and ch is not None and PrefFlag.COMPACT not in prefs(t):
            shown += "\n"
        shown += show(self.prompt)
        assert shown.replace("\r", "") == self.wire.sent.decode().replace("\r", "")
        return result


def prefs(t: GameSession) -> Container[PrefFlag]:
    assert t.character is not None and t.character.player_specials is not None
    return t.character.player_specials.pref


def test_the_same_game_over_both(world: GameWorld) -> None:
    """Character creation, answered as the login reference's first journey answers it, then playing"""
    grid = load_grid()
    j = grid.journeys[0]
    link = Both()
    c = connect(world, link)
    c.put(p.Hello())
    c.run()
    for line in ("Newbie", *j.lines[1:]):
        c.type(line)
    used = dict.fromkeys(ConnectionState, 0)
    for _ in range(200):
        state = c.d.state
        if state is ConnectionState.PLAYING:
            break
        answers = [text for lst in (j.by_state, grid.defaults) for n, text in lst if n == state.id]
        c.type(answers[used[state]] if used[state] < len(answers) else "1")
        used[state] += 1
    assert c.d.state is ConnectionState.PLAYING
    for line in ("say @@R", "look", "score", "inventory", "equipment", "who", "help", "color off", "look", "color on",
                 "prompt all", "toggle", "time", "say one@", "skills", "clear", "nonsense", "compact",
                 "look"):  # fmt: skip
        c.type(line)
    assert c.d.character is not None
    set_flag(c.d.character, PrefFlag.COMPACT, True)
    c.type("exits")
    kinds = {m.t for m in link.compared}
    assert kinds == {"welcome", "text", "prompt", "input", "display", "clear"}
    assert len(said(link.compared)) > 20_000


@pytest.mark.parametrize(
    ("typed", "finished"),
    [
        ("say one@", "say one@@"),
        ("say one@@", "say one@@"),
        ("say one@@@", "say one@@@@"),
        ("say one@[", "say one@@["),
        ("say one@[3", "say one@@[3"),
        ("say one@[3]", "say one@[3]"),
        ("say one@@[3", "say one@@[3"),
        ("say @Rone", "say @Rone"),
        ("@", "@@"),
    ],
)
def test_codes_typed_are_finished(typed: str, finished: str) -> None:
    assert finish_codes(typed) == finished


def test_an_at_sign_typed_last_is_shown(world: GameWorld) -> None:
    c = play(world)
    assert "@WYou say, '@Cone@@@W'@n" in said(c.type("say one@"))
