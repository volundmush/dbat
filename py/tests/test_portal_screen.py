"""What the Portal puts on a terminal (portal/screen.py, PORT_HISTORY.md §6.3). That it is what the game's own telnet
sends is harness/both.py's to check, over the login journeys; here are the parts of it one by one."""

from __future__ import annotations

from dbat.net import protocol as p
from dbat.net.colour import CLEAR_SCREEN
from dbat.portal.screen import Screen


def _shown(screen: Screen, *messages: p.ServerMessage) -> str:
    return "".join(screen.show(m) for m in messages)


def _text(text: str) -> p.Text:
    return p.Text(id=1, text=text)


def _prompt(text: str) -> p.Prompt:
    return p.Prompt(id=1, text=text)


def _display(colour: bool, compact: bool | None = None) -> p.Display:
    return p.Display(id=1, d=p.DisplayData(colour=colour, compact=compact))


def test_the_prompt_goes_after_each_burst() -> None:
    s = Screen()
    assert _shown(s, _text("One.\n"), _text("Two.\n"), _prompt("> ")) == "One.\nTwo.\n> "
    assert _shown(s, _text("Three.\n"), _prompt("> ")) == "\nThree.\n> "  # it interrupts the prompt
    s.entered()
    assert _shown(s, _text("Four.\n"), _prompt("> ")) == "Four.\n> "


def test_a_menus_question_is_a_prompt_too() -> None:
    s = Screen()
    assert _shown(s, _text("Password: "), _prompt("")) == "Password: "
    assert _shown(s, _text("Too slow.\n")) == "\nToo slow.\n"


def test_the_blank_line() -> None:
    s = Screen()
    assert _shown(s, _display(True, False), _text("One.\n"), _prompt("> ")) == "One.\n\n> "
    s.entered()
    assert _shown(s, _display(True, True), _text("One.\n"), _prompt("> ")) == "One.\n> "
    _shown(s, _display(True, False), _display(False))  # (one that doesn't say changes nothing)
    assert _shown(s, _prompt("> ")) == "\n\n> "


def test_colour() -> None:
    s = Screen()
    assert _shown(s, _text("@Rred@n @@R")) == "\x1b[1;31mred\x1b[0m @R"
    assert _shown(s, _display(False), _text("@Rred@n @@R")) == "red @R"
    assert _shown(s, p.Clear(id=1)) == CLEAR_SCREEN


def test_a_random_colour_is_one() -> None:
    assert _shown(Screen(), _text("@xany")).startswith("\x1b[")


def test_a_welcome_starts_afresh() -> None:
    """The server says only what differs from the start, which a session taken up again is at too"""
    s = Screen()
    _shown(s, _display(False, False), _prompt("> "))
    assert _shown(s, p.Welcome(id=1, d=p.WelcomeData(session=1))) == ""
    assert s.colour and s.compact and s.prompted


def test_what_shows_nothing() -> None:
    s = Screen()
    s.ask("> ")
    for message in (p.Input(id=1, d=p.InputData(mode="command")), p.Bye(id=2, d=p.ByeData(reason="quit"))):
        assert s.show(message) == ""
    assert s.prompted
