"""Structures and Vehicles in play (entities/structures.py): finding one where you stand by its keywords, what look
shows of it, its hatch worked from outside, and where you come out when you leave. Entering and leaving are movement's
(commands/movement.py)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.entities.location import Location
from dbat.entities.structures import Hatch, Structure, standing_at
from dbat.net.messages import To, act
from dbat.systems.search import SearchTarget, get_number, isname
lazy from dbat.storage.structures import save_structure

if TYPE_CHECKING:
    from dbat.entities import Character
    from dbat.structs import GameWorld

__all__ = [
    "found_here",
    "hatch_from_outside",
    "inside_of",
    "list_standing",
    "look_at_structure",
    "safe",
    "way_out",
]


def safe(text: str) -> str:
    """Text to go into an act() message as it is ("$" kept)."""
    return text.replace("$", "$$")


def inside_of(where: Location) -> Structure | None:
    """The Structure or Vehicle whose tile it is, if it is one."""
    if where.grid is None:
        return None
    grid = where.world.grid(where.grid)
    return grid if isinstance(grid, Structure) else None


def found_here(ch: Character, word: str) -> Structure | None:
    """The one standing where ch is that the word names by its keywords ("2.house": the second); "hatch" names the
    first. None if there's none."""
    t = SearchTarget(word)
    n = get_number(t)
    if not n or not t.name:
        return None
    here = standing_at(ch.world, ch.location)
    if t.name.lower() == "hatch":
        return here[n - 1] if len(here) >= n else None
    matching = [s for s in here if s.keywords and isname(t.name, s.keywords)]
    return matching[n - 1] if len(matching) >= n else None


def list_standing(ch: Character, where: Location) -> None:
    """Each standing there, as look shows it after the objects."""
    for s in standing_at(ch.world, where):
        ch.send(f"@w{s.long_description.rstrip()}@n\r\n")


def look_at_structure(ch: Character, s: Structure) -> None:
    text = s.outside_description
    ch.send(text if text else f"You see nothing special about {s.short_description}.\r\n")
    if not text.endswith("\n") and text:
        ch.send("\r\n")
    state = {Hatch.OPEN: "open", Hatch.CLOSED: "closed", Hatch.LOCKED: "closed and locked"}[s.hatch]
    ch.send(f"Its hatch is {state}.\r\n")


def way_out(g: GameWorld, s: Structure) -> Location:
    """Where leaving it comes out: where it stands, or if that's gone, the nearest place there is going outward (what
    it stands in, and so on), or else the mortal start room."""
    for one in (s, *s.holders()):
        if one.standing.exists():
            return one.standing
    return g.r_mortal_start_room


def hatch_from_outside(ch: Character, s: Structure, opening: bool) -> None:
    """ch opening (or closing) its hatch, standing outside it."""
    short = safe(s.short_description)
    if s.hatch is Hatch.LOCKED:
        ch.send("It seems to be locked.\r\n")
        return
    if (s.hatch is Hatch.OPEN) == opening:
        ch.send("But it's currently open!\r\n" if opening else "But it's already closed!\r\n")
        return
    s.hatch = Hatch.OPEN if opening else Hatch.CLOSED
    word = "open" if opening else "close"
    act(f"You {word} the hatch of {short}.", ch, to=To.ACTOR)
    act(f"$n {word}s the hatch of {short}.", ch)
    inside = s.entrance()
    if inside is not None:
        inside.location.send(f"The hatch is {'opened' if opening else 'closed'} from outside.\r\n")
    save_structure(ch.world, s)
