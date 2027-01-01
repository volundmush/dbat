"""Rooms laid out by their exits: each at the coordinates its compass exits give, as a Grid's tiles would be. The
property conversion lays out a ship's or a house's rooms so (convert_property), and the admin panel shows a zone's rooms
so (study()), with the exits that disagree with where their rooms were put, to plan which rooms become an Area.

The rooms are placed from the first, breadth first, by the ten compass ways (not In and Out): a room goes where the
first exit to reach it says, unless that place is taken. A room that can't be placed so (reached only another way, or
its place taken) starts a piece of its own beyond the others."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from dbat.consts import Direction
from dbat.entities import Room
from dbat.entities.areas import STEPS, Coordinates
from dbat.structs import GameWorld
from dbat.vnum import room_vnum

__all__ = ["COMPASS", "ExitFit", "Laid", "LaidExit", "Layout", "lay_out", "lay_out_by", "packed", "placed", "study"]

COMPASS = tuple(STEPS)  # the ways that lead to the place next door


@dataclass(slots=True)
class Layout:
    """Where each room was put, and which piece (from 0, the first room's) it is in."""

    at: dict[room_vnum, Coordinates] = field(default_factory=dict[room_vnum, Coordinates])
    piece: dict[room_vnum, int] = field(default_factory=dict[room_vnum, int])

    def room_at(self) -> dict[Coordinates, room_vnum]:
        return {c: n for n, c in self.at.items()}


def lay_out(g: GameWorld, start: room_vnum, members: set[room_vnum]) -> Layout:
    """The members laid out from start, at 0:0:0; each further piece starts two east of the furthest east, at y and z
    0, from the lowest-numbered room not yet placed."""

    def exits_of(n: room_vnum) -> Mapping[Direction, room_vnum | None]:
        room = g.room(n)
        assert room is not None
        return {way: e.to_room.vnum for way, e in room.exits.items()}

    return lay_out_by(exits_of, start, members)


def lay_out_by(
    exits_of: Callable[[room_vnum], Mapping[Direction, room_vnum | None]], start: room_vnum, members: set[room_vnum]
) -> Layout:
    """As lay_out, with each room's exits (each way: the room it leads to, None if no room) from exits_of: for rooms
    that aren't a booted world's (the zone studio's, from documents)."""
    laid = Layout()
    taken: dict[Coordinates, room_vnum] = {}
    furthest = 0  # the furthest east a room is

    def spread(first: room_vnum, c: Coordinates, piece: int) -> None:
        nonlocal furthest
        laid.at[first], laid.piece[first], taken[c] = c, piece, first
        furthest = max(furthest, c.x)
        queue = deque([first])
        while queue:
            n = queue.popleft()
            exits = exits_of(n)
            for way in COMPASS:
                to = exits.get(way)
                step = laid.at[n].step(way)
                if to is None or to not in members or to in laid.at or step is None or step in taken:
                    continue
                laid.at[to], laid.piece[to], taken[step] = step, piece, to
                furthest = max(furthest, step.x)
                queue.append(to)

    spread(start, Coordinates(), 0)
    pieces = 1
    for n in sorted(members, key=lambda r: r.value):
        if n not in laid.at:
            spread(n, Coordinates(furthest + 2, 0, 0), pieces)
            pieces += 1
    return laid


def placed(g: GameWorld, start: room_vnum, members: set[room_vnum]) -> dict[Coordinates, room_vnum]:
    """The members by the coordinates lay_out gives them, in room number order."""
    laid = lay_out(g, start, members)
    return {c: n for n, c in sorted(laid.at.items(), key=lambda item: item[0].value)}


def packed(laid: Layout) -> Layout:
    """The pieces moved into rows, to be seen together: from the first, which stays where it is, each east of the one
    before, a place apart, and a row further south once a row is as wide as the widest piece or the pieces would be
    if they were square, whichever is wider."""
    boxes: dict[int, tuple[int, int, int, int]] = {}
    for n, c in laid.at.items():
        p = laid.piece[n]
        x0, x1, y0, y1 = boxes.get(p, (c.x, c.x, c.y, c.y))
        boxes[p] = (min(x0, c.x), max(x1, c.x), min(y0, c.y), max(y1, c.y))
    if not boxes:
        return laid
    sizes = {p: (x1 - x0 + 1, y1 - y0 + 1) for p, (x0, x1, y0, y1) in boxes.items()}
    width = max(max(w for w, _ in sizes.values()), round(sum((w + 1) * (h + 1) for w, h in sizes.values()) ** 0.5))
    left, top = boxes[0][0], boxes[0][3]
    x, tallest = left, 0
    moved: dict[int, tuple[int, int]] = {}
    for p in sorted(boxes):
        x0, _, _, y1 = boxes[p]
        w, h = sizes[p]
        if x > left and x - left + w > width:
            x, top, tallest = left, top - tallest - 1, 0
        moved[p] = (x - x0, top - y1)
        x, tallest = x + w + 1, max(tallest, h)
    out = Layout(piece=dict(laid.piece))
    for n, c in laid.at.items():
        dx, dy = moved[laid.piece[n]]
        out.at[n] = Coordinates(c.x + dx, c.y + dy, c.z)
    return out


class ExitFit(StrEnum):
    """How an exit agrees with the layout."""

    FITS = "fits"  # to the room next door that way, which leads back
    ONE_WAY = "one_way"  # to the room next door that way, which doesn't lead back
    DISAGREES = "disagrees"  # to a room of the zone that isn't next door that way
    UNPLACED = "unplaced"  # In or Out, to a room of the zone: no place next door
    OUT = "out"  # to a room of another zone, or a tile
    NOWHERE = "nowhere"  # to nothing


@dataclass(frozen=True, slots=True)
class LaidExit:
    room: room_vnum
    way: Direction
    to: str  # where it leads, as staff are shown a place ("#R300", "#A1:0:0:0", "nowhere")
    fit: ExitFit
    there: room_vnum | None = None  # for a DISAGREES exit, the room at the place next door that way, if one is


@dataclass(slots=True)
class Laid:
    """A zone's rooms laid out, and each of their exits as it agrees with the layout."""

    layout: Layout
    exits: list[LaidExit]

    def count(self, fit: ExitFit) -> int:
        return sum(1 for e in self.exits if e.fit is fit)


def _fit(laid: Layout, room: Room, way: Direction, to: room_vnum | None, back: Room | None) -> ExitFit:
    if to is None:
        return ExitFit.OUT
    if to not in laid.at:
        return ExitFit.OUT
    if way not in STEPS:
        return ExitFit.UNPLACED
    if laid.at[room.number].step(way) != laid.at[to]:
        return ExitFit.DISAGREES
    e = back.exits.get(way.reverse()) if back is not None else None
    return ExitFit.FITS if e is not None and e.to_room.vnum == room.number else ExitFit.ONE_WAY


def study(g: GameWorld, rooms: Iterable[Room]) -> Laid:
    """The rooms laid out from the lowest-numbered, the pieces packed, with every exit of theirs and how it agrees."""
    rooms = sorted(rooms, key=lambda r: r.number.value)
    if not rooms:
        return Laid(Layout(), [])
    laid = packed(lay_out(g, rooms[0].number, {r.number for r in rooms}))
    at = laid.room_at()
    exits: list[LaidExit] = []
    for room in rooms:
        for way, e in sorted(room.exits.items(), key=lambda item: item[0].id):
            if not e.to_room:
                exits.append(LaidExit(room.number, way, str(e.to_room), ExitFit.NOWHERE))
                continue
            to = e.to_room.vnum
            fit = _fit(laid, room, way, to, g.room(to) if to is not None else None)
            step = laid.at[room.number].step(way)
            there = at.get(step) if fit is ExitFit.DISAGREES and step is not None else None
            exits.append(LaidExit(room.number, way, str(e.to_room), fit, there))
    return Laid(laid, exits)
