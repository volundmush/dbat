"""Owning Structures and Vehicles (entities/structures.py): property, what you own or may use; authorize, who may lock
and unlock yours; and the staff's structure and vehicle, which make, move, destroy and list them. What they do is
in dbat.systems.structures."""

from __future__ import annotations

from typing import ClassVar

from dbat.commands.base import Command
from dbat.consts import AdminLevel, Position
from dbat.entities.location import GridKind
from dbat.entities.structures import Structure
from dbat.storage.structures import make_structure, save_structure
from dbat.systems.structures import (
    authorized_names,
    destroy_structure,
    inside_of,
    make_special,
    move_structure,
    named,
    owner_name,
    where_words,
)
from dbat.util.args import take_arg


def _all(command: Command) -> list[Structure]:
    g = command.g
    return [s for kind in (GridKind.STRUCTURE, GridKind.VEHICLE) for _, s in sorted(g.instances(kind).items())]


class CmdProperty(Command):
    """The Structures and Vehicles you own or may use, and where each stands."""

    names = ("property",)
    priority = -10  # (after the others: no abbreviation of theirs comes here)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        mine = [s for s in _all(self) if ch.idnum >= 0 and (s.owner == ch.idnum or ch.idnum in s.authorized)]
        if ch.is_npc() or not mine:
            ch.send("You own nothing, and nobody has let you use theirs.\r\n")
            return
        lines = ["What you own, or may use:"]
        for s in mine:
            whose = "yours" if s.owner == ch.idnum else f"{owner_name(g, s)}'s"
            place = s.standing.place
            lines.append(f"  {s.ref}  {s.short_description} ({whose}), in {place.name if place else 'nowhere'}")
        ch.send("".join(f"{line}\r\n" for line in lines))


class CmdAuthorize(Command):
    """Inside one you own: lets a player lock and unlock it, or no longer; alone, who may."""

    names = ("authorize",)
    priority = -10
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        s = inside_of(ch.location)
        if s is None or ch.is_npc() or s.owner != ch.idnum:
            ch.send("You must be inside something you own.\r\n")
            return
        name, _ = take_arg(self.args)
        if not name:
            who = authorized_names(g, s)
            ch.send(f"Those you authorize: {', '.join(who) if who else 'nobody'}.\r\n")
            return
        id_ = g.player_id(name)
        if id_ < 0:
            ch.send("There is no player by that name.\r\n")
            return
        if id_ == ch.idnum:
            ch.send("It's yours already.\r\n")
            return
        player = g.player_name_or(id_, name).capitalize()
        if id_ in s.authorized:
            s.authorized.discard(id_)
            ch.send(f"{player} may no longer lock or unlock it.\r\n")
        else:
            s.authorized.add(id_)
            ch.send(f"{player} may lock and unlock it now.\r\n")
        save_structure(g, s)


_USAGE = (
    "Usage: {kind} make <prototype> [owner]   (where you stand)\r\n"
    "       {kind} move <#{v}n> <place>\r\n"
    "       {kind} destroy <#{v}n> [confirm]\r\n"
    "       {kind} special <#{v}n>\r\n"
    "       {kind} owner <#{v}n> <player | nobody>\r\n"
    "       {kind} list\r\n"
)


class CmdStructure(Command):
    """Staff's: Structures (and, as "vehicle", Vehicles) made, moved, destroyed, made special, given away, listed."""

    names = ("structure", "vehicle")
    priority = -10
    min_admin = AdminLevel.GREATER_GOD  # (as hcontrol)
    kinds: ClassVar[dict[str, GridKind]] = {"structure": GridKind.STRUCTURE, "vehicle": GridKind.VEHICLE}

    def execute(self) -> None:
        g, ch = self.g, self.ch
        kind = self.kinds.get(self.name, GridKind.STRUCTURE)
        word, rest = take_arg(self.args)
        what, rest = take_arg(rest)
        usage = _USAGE.format(kind=self.name, v=kind.value)
        if word == "list":
            mine = [s for s in g.instances(kind).values()]
            if not mine:
                ch.send(f"There are no {self.name}s.\r\n")
                return
            ch.send(
                "".join(
                    f"{s.ref}  {s.short_description} (prototype {s.prototype}), owned by {owner_name(g, s)},"
                    f" in {where_words(g, s.standing)}\r\n"
                    for s in sorted(mine, key=lambda s: s.number)
                )
            )
            return
        if word == "make":
            if not what.isdecimal():
                ch.send(usage)
                return
            owner_word, _ = take_arg(rest)
            owner = None
            if owner_word:
                owner = g.player_id(owner_word)
                if owner < 0:
                    ch.send("There is no player by that name.\r\n")
                    return
            made = make_structure(g, kind, int(what), ch.location, owner)
            if isinstance(made, str):
                ch.send(f"{made}\r\n")
                return
            ch.send(f"{made.label} made: {made.short_description}, owned by {owner_name(g, made)}.\r\n")
            ch.location.send(f"{made.short_description.capitalize()} appears.\r\n")
            return
        if word not in ("move", "destroy", "special", "owner"):
            ch.send(usage)
            return
        s = named(g, what)
        if s is None or s.kind is not kind:
            ch.send(f"There is no {self.name} {what.upper() or 'by that name'} (write it as #{kind.value}5).\r\n")
            return
        self._on(s, word, rest)

    def _on(self, s: Structure, word: str, rest: str) -> None:
        g, ch = self.g, self.ch
        match word:
            case "move":
                place, _ = take_arg(rest)
                where = g.find_location(place) if place else ch.location
                why = "There is no such place." if where is None else move_structure(g, s, where)
                ch.send(f"{why}\r\n" if why else f"{s.label} moved to {where_words(g, s.standing)}.\r\n")
            case "destroy":
                confirm, _ = take_arg(rest)
                if confirm != "confirm":
                    people = sum(len(t.people) for t in s.tiles.values())
                    things = sum(len(t.contents) for t in s.tiles.values())
                    ch.send(f"{s.label} holds {people} people, who will come out, and {things} things, which will go "
                            f"with it. To destroy it, type: {self.name} destroy {s.ref} confirm\r\n")  # fmt: skip
                    return
                destroy_structure(g, s)
                ch.send(f"{s.label} destroyed.\r\n")
            case "special":
                if make_special(g, s):
                    ch.send(f"{s.label} has a layout of its own now, copied from its prototype's.\r\n")
                else:
                    ch.send(f"{s.label} has a layout of its own already, or no prototype to copy.\r\n")
            case _:  # owner
                name, _ = take_arg(rest)
                if not name:
                    ch.send(f"Who is to own {s.ref}? (a player, or nobody)\r\n")
                    return
                if name == "nobody":
                    s.owner = None
                else:
                    id_ = g.player_id(name)
                    if id_ < 0:
                        ch.send("There is no player by that name.\r\n")
                        return
                    s.owner = id_
                save_structure(g, s)
                ch.send(f"{s.label} is owned by {owner_name(g, s)}.\r\n")


__all__ = ["CmdAuthorize", "CmdProperty", "CmdStructure"]
