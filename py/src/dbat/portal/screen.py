"""dbat.v1's messages as a terminal shows them (PORT_HISTORY.md §6.3): the colour codes made ANSI or taken out, by
net/colour.py, and the prompt put after each burst of text, as the game's own telnet (harness/telnet_link.py) has them.
harness/both.py checks that the two are the same.

It wants the prompt after every burst (hello's every_prompt), which marks the burst's end. What it makes is text with
"\\n" ending its lines, for what writes it to the terminal to change if it must."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from dbat.net import protocol as p
from dbat.net.colour import CLEAR_SCREEN, colourize

__all__ = ["Screen"]

_ROOM = 1 << 30  # no limit on what a text may become


@dataclass(slots=True)
class _Dice:
    """What picks @x's random colours"""

    rng_seed: int = field(default_factory=lambda: random.randrange(1, 1 << 31))


@dataclass(slots=True, eq=False)
class Screen:
    """One terminal's: what it was last told of how text is shown, and whether the cursor is after a prompt."""

    colour: bool = True
    compact: bool = True  # no blank line between the text and the prompt
    prompted: bool = False  # the prompt is the last thing shown, so what comes next goes on a new line
    _dice: _Dice = field(default_factory=_Dice)

    def _in_colour(self, text: str) -> str:
        return colourize(self._dice, text, self.colour, {}, _ROOM).text

    def _new_line(self) -> str:
        """What ends the prompt's line, if the cursor is on it"""
        prompted, self.prompted = self.prompted, False
        return "\n" if prompted else ""

    def entered(self) -> None:
        """A line was typed, its end shown, so the cursor is on a new one."""
        self.prompted = False

    def say(self, text: str) -> str:
        return self._new_line() + self._in_colour(text)

    def ask(self, prompt: str) -> str:
        """The prompt, after what was said."""
        shown = self._new_line() + ("" if self.compact else "\n") + self._in_colour(prompt)
        self.prompted = True
        return shown

    def show(self, message: p.ServerMessage) -> str:
        """What message puts on the terminal: nothing, for one that isn't about what is shown (or a bye, whose reason
        is for whoever shows it to put in words)."""
        match message:
            case p.Welcome():  # a new connection's, perhaps of a session taken up again: it says all this afresh
                self.colour = self.compact = True
            case p.Text():
                return self.say(message.text)
            case p.Prompt():
                return self.ask(message.text)
            case p.Clear():
                return self._new_line() + CLEAR_SCREEN
            case p.Display():
                self.colour = message.d.colour
                if message.d.compact is not None:
                    self.compact = message.d.compact
            case _:
                pass
        return ""
