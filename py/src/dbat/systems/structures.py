"""Structures and Vehicles in play (entities/structures.py): finding one where you stand by its keywords, what look
shows of it, its hatch worked from outside, and where you come out when you leave; who may lock it (its owner and the
players they authorize, with no key), what staff are shown of one, and moving, destroying and making one special.
Entering and leaving are movement's (commands/movement.py)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.consts import AdminFlag
from dbat.entities.areas import take_out_tile
from dbat.entities.flags import has_flag
from dbat.entities.location import Location, read_tile
from dbat.entities.structures import Hatch, Structure, copy_prototype, standing_at
from dbat.net.messages import To, act
from dbat.systems.search import SearchTarget, get_number, isname
lazy from dbat.commands.informative.look import look_at_room
lazy from dbat.storage.structures import delete_structure_file, save_structure

if TYPE_CHECKING:
    from dbat.entities import Character
    from dbat.structs import GameWorld

__all__ = [
    "NOT_YOURS",
    "authorized_names",
    "destroy_structure",
    "found_here",
    "hatch_from_outside",
    "inside_of",
    "list_standing",
    "look_at_structure",
    "make_special",
    "may_lock",
    "move_structure",
    "named",
    "owner_name",
    "safe",
    "settle_tiles",
    "stat_structure",
    "way_out",
    "where_words",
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


def found_here(ch: Character, word: str, where: Location | None = None) -> Structure | None:
    """The one standing where ch is (or there) that the word names by its keywords ("2.house": the second); "hatch"
    names the first. None if there's none."""
    t = SearchTarget(word)
    n = get_number(t)
    if not n or not t.name:
        return None
    here = standing_at(ch.world, ch.location if where is None else where)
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


def may_lock(ch: Character, s: Structure) -> bool:
    """Whether ch may lock and unlock its hatch: its owner, a player they authorized, or staff who need no keys."""
    if has_flag(ch, AdminFlag.NOKEYS):
        return True
    return not ch.is_npc() and ch.idnum >= 0 and (ch.idnum == s.owner or ch.idnum in s.authorized)


NOT_YOURS = "Only its owner, and those they authorize, may lock or unlock it.\r\n"

# What each of open, close, lock and unlock needs the hatch to be, what it makes it, and what's said when it isn't
_OPEN, _CLOSED, _NOT_LOCKED = (
    "But it's currently open!",
    "But it's already closed!",
    "Oh.. it wasn't locked, after all..",
)
_HATCH = {
    "open": (Hatch.CLOSED, Hatch.OPEN, {Hatch.OPEN: _OPEN, Hatch.LOCKED: "It seems to be locked."}),
    "close": (Hatch.OPEN, Hatch.CLOSED, {Hatch.CLOSED: _CLOSED, Hatch.LOCKED: _CLOSED}),
    "lock": (Hatch.CLOSED, Hatch.LOCKED, {Hatch.OPEN: _OPEN, Hatch.LOCKED: "It's already locked."}),
    "unlock": (Hatch.LOCKED, Hatch.CLOSED, {Hatch.OPEN: _NOT_LOCKED, Hatch.CLOSED: _NOT_LOCKED}),
}


def hatch_from_outside(ch: Character, s: Structure, word: str) -> None:
    """ch opening, closing, locking or unlocking its hatch, standing outside it."""
    needs, makes, otherwise = _HATCH[word]
    if s.hatch is not needs:
        ch.send(f"{otherwise[s.hatch]}\r\n")
        return
    if word in ("lock", "unlock") and not may_lock(ch, s):
        ch.send(NOT_YOURS)
        return
    s.hatch = makes
    short = safe(s.short_description)
    act(f"You {word} the hatch of {short}.", ch, to=To.ACTOR)
    act(f"$n {word}s the hatch of {short}.", ch)
    inside = s.entrance()
    if inside is not None and word in ("open", "close"):
        inside.location.send(f"The hatch is {'opened' if word == 'open' else 'closed'} from outside.\r\n")
    save_structure(ch.world, s)


def named(g: GameWorld, word: str) -> Structure | None:
    """The Structure or Vehicle a word names: "#S5", "#V7"."""
    found = read_tile(word)
    if found is None or found[1] is not None:
        return None
    grid = g.grid(found[0])
    return grid if isinstance(grid, Structure) else None


def owner_name(g: GameWorld, s: Structure) -> str:
    return "nobody" if s.owner is None else g.player_name_or(s.owner, f"a player who is gone ({s.owner})").capitalize()


def authorized_names(g: GameWorld, s: Structure) -> list[str]:
    return sorted(g.player_name_or(i, f"({i})").capitalize() for i in s.authorized)


def where_words(g: GameWorld, where: Location) -> str:
    """A place as a player is told it: its name, and how staff write it."""
    place = where.place
    return f"{place.name} ({where})" if place is not None else f"nowhere ({where or 'none'})"


def stat_structure(ch: Character, s: Structure) -> None:
    g = ch.world
    layout = s.layout
    kind = "vehicle" if s.kind.value == "V" else "structure"
    lines = [
        f"{s.label}: {s.short_description}",
        f"Prototype: {kind} prototype {s.prototype}"
        + (" (it has a special layout of its own)" if s.special else "")
        + ("" if layout is not None else " (gone: it has no tiles)"),
        f"Keywords: {s.keywords or 'none'}",
        f"Standing in: {where_words(g, s.standing)}",
        f"Zone: {z.number} ({z.name})" if (z := s.zone) is not None else "Zone: none",
        f"Owner: {owner_name(g, s)}",
        "Authorized: " + (", ".join(authorized_names(g, s)) or "nobody"),
        f"Hatch: {s.hatch.value}",
        f"Tiles in play: {len(s.tiles)}, people inside: {sum(len(t.people) for t in s.tiles.values())}, "
        f"things on them: {sum(len(t.contents) for t in s.tiles.values())}",
    ]
    if kind == "vehicle":
        lines.append(f"Fuel: {s.fuel}" + (f" of {layout.fuel}" if layout is not None else ""))
    ch.send("".join(f"{line}\r\n" for line in lines))


def move_structure(g: GameWorld, s: Structure, where: Location) -> str | None:
    """It moved to stand there (whoever is inside stays inside), saved; or why it can't be."""
    if not where.exists():
        return "There is no such place."
    if s.would_hold_itself(where):
        return "It can't stand inside itself."
    if where == s.standing:
        return "It stands there already."
    s.standing.send(f"{s.short_description.capitalize()} vanishes.\r\n")
    s.place_at(where)
    where.send(f"{s.short_description.capitalize()} appears.\r\n")
    save_structure(g, s)
    return None


def destroy_structure(g: GameWorld, s: Structure, *, told: bool = True) -> None:
    """It taken out of the world, its file with it (its number is never used again): whoever is inside comes out,
    what stands inside it is moved out with them, and what lies inside goes with it. Where it stood is told it
    vanished, unless the caller tells it otherwise (told=False)."""
    out = way_out(g, s)
    inner = [o for o in (*g.structures.values(), *g.vehicles.values()) if o is not s and inside_of(o.standing) is s]
    for o in inner:
        o.place_at(out)
        save_structure(g, o)
    for tile in list(s.tiles.values()):
        for ch in list(tile.occupants):
            ch.leave()
            ch.put_at(out)
            ch.send("The walls around you vanish!\r\n")
            look_at_room(out, ch, 0)
        for obj in list(tile.inventory):
            obj.extract()
        take_out_tile(tile)
    if told:
        out.send(f"{s.short_description.capitalize()} vanishes.\r\n")
    del g.instances(s.kind)[s.number]
    delete_structure_file(s)


def settle_tiles(g: GameWorld, s: Structure) -> None:
    """Whoever and whatever is on a tile its layout no longer has, taken to its entrance (or out, if it has none)."""
    gone = [at for at in s.tiles if not s.has_tile(at)]
    if not gone:
        return
    there = s.entrance()
    to = there.location if there is not None else way_out(g, s)
    for at in gone:
        tile = s.tiles[at]
        for obj in list(tile.inventory):
            obj.leave()
            obj.put_at(to)
        for ch in list(tile.occupants):
            ch.leave()
            ch.put_at(to)
            ch.send("The world shifts around you!\r\n")
            look_at_room(to, ch, 0)
        take_out_tile(tile)


def make_special(g: GameWorld, s: Structure) -> bool:
    """It given a copy of its prototype's layout, its own from now on, saved; False if it has one, or no prototype."""
    proto = g.prototypes(s.kind).get(s.prototype)
    if s.special is not None or proto is None:
        return False
    s.special = copy_prototype(proto)
    save_structure(g, s)
    return True
