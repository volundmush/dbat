"""What the telnet editors refuse, refused by the admin panel too (net/admin_writes.py checks each document with it):

- numbers and texts beyond the editors' limits (admin_schema.limits, from the editors' field tables: a room's name past
  100 characters, a lifespan past 240 minutes, a reset's chance past 100%, a Shape's reach below 0...);
- an exit to a room that isn't there (redit and areaedit ask again), a reset of a mob, object or trigger that isn't
  there (zedit asks again);
- a prototype's destination, or a Vehicle's controls, where it has no tile (no one could enter it, or drive it); its
  capsule, an object that isn't there;
- a zone's levels above the level cap, or a new maximum below its minimum (zedit checks only that: a minimum may be
  set above a maximum of 0, as 5 zones have);
- a mob's or object's trigger that isn't there (the script editor asks again); a shop's keeper, products or rooms, or
  a guild's master, that aren't there (sedit and gedit ask again); a shop's or guild's message that would be an unsafe
  format (npc_message() would refuse it, and the loader puts the default in its place);
- a help entry with no keywords, or the placeholder's (hedit asks again); its keywords starting with $, or a line of
  its text with # (in the help file, those end it, or the entry: it would be read back wrong, or not at all);
- a social's command or sort that isn't one word, or a message more than one line (its file has a line for each);
- an assembly's product or component that isn't there (assedit asks again);
- the configuration's numbers beyond cedit's limits, a room of it that isn't there, a message of more than one line, a
  ~ in a text (the file ends it with one); a text page longer than tedit lets it be;
- a house's room, owner or guests that aren't there, an atrium direction with no exit, more than MAX_GUESTS guests or
  the owner among them (hsedit asks again);
- a zone's builders changed by a Builder (zedit: "Access Denied"), its range changed by anyone below Implementor, or to
  one overlapping another zone's or leaving out a mob, object, trigger, shop or guild (which the next save would
  destroy: zedit.left_outside).

What is already so is let be: a document is refused only for problems the thing doesn't have now, so that a room loaded
with a description longer than redit allows can still be saved."""

from __future__ import annotations

import math
from collections.abc import Iterator
from typing import cast

from pydantic import BaseModel

from dbat.consts import MAX_GUESTS, Direction
from dbat.entities.location import GridKind
from dbat.net import admin_schema, staff
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.olc import cedit
from dbat.olc.zedit import left_outside
from dbat.storage.content_json import (
    GuildFile,
    MobPrototypeFile,
    ObjectPrototypeFile,
    ShopFile,
    TriggerPrototypeFile,
)
from dbat.storage.game_json import (
    MESSAGES,
    PAGES,
    AssemblyDocument,
    HelpDocument,
    HouseDocument,
    SocialDocument,
    TextDocument,
)
from dbat.storage.world_json import (
    AreaFile,
    AreaOverrideFile,
    BadDocument,
    ExitFile,
    GiveFile,
    LandingSiteFile,
    MobFile,
    ObjectFile,
    PutFile,
    RemoveFile,
    RoomDocument,
    StructurePrototypeFile,
    TriggerFile,
    VehiclePrototypeFile,
    WearFile,
    ZoneSettings,
    place_read,
    prototype_from_document,
)
from dbat.structs import GameWorld
from dbat.systems.shop import npc_msg_format_problem
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum, zone_vnum

__all__ = [
    "ContentDocument",
    "area_problems",
    "config_problems",
    "content_problems",
    "game_problems",
    "house_problems",
    "must_be_better",
    "prototype_problems",
    "room_problems",
    "text_problems",
    "zone_problems",
    "zone_refusal",
]


def _limits(document: BaseModel, where: str = "") -> Iterator[str]:
    """Each number or text of the document (and of what it holds) beyond its limits."""
    model = type(document).__name__
    for name in type(document).model_fields:
        value: object = getattr(document, name)
        here = f"{where}{name}"
        limit = admin_schema.limits(model, name)
        values: list[tuple[str, object]] = [("", value)]
        if isinstance(value, dict) and limit.least is not None:  # (a Shape's reach, by direction)
            values = list(cast("dict[str, object]", value).items())
        for way, v in values:
            at = f"{here}.{way}" if way else here
            if isinstance(v, str) and limit.longest is not None and len(v) > limit.longest:
                yield f"{at} is longer than {limit.longest} characters"
            if isinstance(v, int) and not isinstance(v, bool):
                if limit.least is not None and v < limit.least:
                    yield f"{at} is below {limit.least}"
                if limit.most is not None and v > limit.most:
                    yield f"{at} is above {limit.most}"
        yield from _inside(cast(object, getattr(document, name)), here)


def _inside(value: object, here: str) -> Iterator[str]:
    if isinstance(value, BaseModel):
        yield from _limits(value, f"{here}.")
    elif isinstance(value, list):
        for i, v in enumerate(cast("list[object]", value)):
            yield from _inside(v, f"{here}.{i}")
    elif isinstance(value, dict):
        for k, v in cast("dict[str, object]", value).items():
            yield from _inside(v, f"{here}.{k}")


def _exits(g: GameWorld, exits: dict[str, ExitFile] | dict[str, ExitFile | None], where: str) -> Iterator[str]:
    """An exit to a room that isn't there (a tile's place is checked as it's read)."""
    for way, e in exits.items():
        if e is None:
            continue
        for name in ("to", "fail_room", "total_fail_room"):
            v = getattr(e, name)
            if isinstance(v, int) and v >= 0 and g.room(room_vnum(v)) is None:
                yield f"{where}{way}.{name}: there is no room {v}"


def _resets(g: GameWorld, resets: list[object], where: str) -> Iterator[str]:
    """A reset of a mob, object or trigger that isn't there."""
    for i, r in enumerate(resets):
        here = f"{where}{i}"
        match r:
            case MobFile() if g.mob_proto(mob_vnum(r.mob)) is None:
                yield f"{here}: there is no mob {r.mob}"
            case ObjectFile() | GiveFile() | WearFile() | PutFile() | RemoveFile() if (
                g.obj_proto(obj_vnum(r.obj)) is None
            ):
                yield f"{here}: there is no object {r.obj}"
            case TriggerFile() if g.trigger_prototypes.find(trig_vnum(r.trigger)) is None:
                yield f"{here}: there is no trigger {r.trigger}"
            case _:
                pass
        then: list[object] | None = getattr(r, "then", None)
        if then:
            yield from _resets(g, then, f"{here}.then.")


def room_problems(g: GameWorld, document: RoomDocument) -> set[str]:
    return {
        *_limits(document),
        *_exits(g, document.exits, "exits."),
        *_resets(g, list(document.resets), "resets."),
    }


type ContentDocument = MobPrototypeFile | ObjectPrototypeFile | ShopFile | GuildFile | TriggerPrototypeFile

_SHOP_MESSAGES = ("no_such_item1", "no_such_item2", "do_not_buy", "missing_cash1", "missing_cash2", "message_buy",
                  "message_sell")  # fmt: skip
_TAKES_AMOUNT = ("message_buy", "message_sell")


def _messages(document: ShopFile | GuildFile, names: tuple[str, ...]) -> Iterator[str]:
    for name in names:
        text: str = getattr(document, name)
        problem = npc_msg_format_problem(text, name in _TAKES_AMOUNT) if text else None
        if problem is not None:
            yield f"{name}: {problem}"


def _mob_there(g: GameWorld, where: str, n: int | None) -> Iterator[str]:
    if n is not None and g.mob_proto(mob_vnum(n)) is None:
        yield f"{where}: there is no mob {n}"


def content_problems(g: GameWorld, document: ContentDocument) -> set[str]:
    """Its limits; a mob's or object's triggers that aren't there; a shop's keeper, products and rooms, a guild's
    master, that aren't there, and their messages that are unsafe formats."""
    problems = set(_limits(document))
    match document:
        case MobPrototypeFile() | ObjectPrototypeFile():
            for i, n in enumerate(document.triggers):
                if g.trigger_prototypes.find(trig_vnum(n)) is None:
                    problems.add(f"triggers.{i}: there is no trigger {n}")
        case ShopFile():
            problems.update(_mob_there(g, "keeper", document.keeper))
            for i, n in enumerate(document.products):
                if g.obj_proto(obj_vnum(n)) is None:
                    problems.add(f"products.{i}: there is no object {n}")
            for i, r in enumerate(document.rooms):
                if isinstance(r, int) and g.room(room_vnum(r)) is None:
                    problems.add(f"rooms.{i}: there is no room {r}")
            problems.update(_messages(document, _SHOP_MESSAGES))
        case GuildFile():
            problems.update(_mob_there(g, "guildmaster", document.guildmaster))
            problems.update(_messages(document, ("no_such_skill", "not_enough_gold")))
        case TriggerPrototypeFile():
            pass
    return problems


def game_problems(g: GameWorld, document: HelpDocument | SocialDocument | AssemblyDocument) -> set[str]:
    """A help entry's, social's or assembly's: its limits, and what its editor refuses."""
    problems = set(_limits(document))
    match document:
        case HelpDocument():
            keywords = document.keywords.strip()
            if not keywords or "undefined" in keywords:
                problems.add("keywords: a help entry needs keywords")
            if "<<x<<" in keywords.lower():
                problems.add("keywords: those are the placeholder's")
            if keywords.startswith("$") or "\n" in keywords:
                problems.add("keywords: one line, not starting with $ (which ends the help file)")
            if any(line.startswith("#") for line in document.text.splitlines()):
                problems.add("text: a line may not start with # (the help file's level line, it would end the entry)")
        case SocialDocument():
            for name in ("command", "sort_as"):
                text: str = getattr(document, name)
                if (name == "command" and not text) or len(text.split()) > 1:
                    problems.add(f"{name}: a social's {name.replace('_', ' ')} is one word")
            for name in MESSAGES:
                message: str | None = getattr(document, name)
                if message is not None and ("\n" in message or "\r" in message):
                    problems.add(f"{name}: a social's message is one line (its file has one for each)")
        case AssemblyDocument():
            if g.obj_proto(obj_vnum(document.product)) is None:
                problems.add(f"product: there is no object {document.product}")
            for i, c in enumerate(document.components):
                if g.obj_proto(obj_vnum(c.object)) is None:
                    problems.add(f"components.{i}: there is no object {c.object}")
    return problems


def config_problems(g: GameWorld, document: BaseModel) -> set[str]:
    """The configuration's: its numbers' limits, and what cedit refuses (a room that isn't there, a message of more
    than one line, a "~" where the file ends a text with one)."""
    problems = set(_limits(document))
    for o in cedit.CEDIT_OPTIONS:
        v: object = getattr(document, o.key)
        match o.type:
            case cedit.OptionType.ROOM:
                assert isinstance(v, int)
                if not (o.or_none and v == -1) and (v < 0 or g.rooms.find(room_vnum(v)) is None):
                    problems.add(f"{o.key}: there is no room {v}")
            case cedit.OptionType.FLOAT:
                assert isinstance(v, float)
                if not math.isfinite(v):
                    problems.add(f"{o.key}: a number is wanted")
            case cedit.OptionType.MSG | cedit.OptionType.STR:
                assert isinstance(v, str)
                if "\n" in v or "\r" in v:
                    problems.add(f"{o.key}: one line (the file has one for it)")
                if "~" in v and o.type is cedit.OptionType.MSG:
                    problems.add(f"{o.key}: no ~ (cedit takes them out)")
            case cedit.OptionType.TEXT:
                assert isinstance(v, str)
                if "~" in v:
                    problems.add(f"{o.key}: no ~ (it ends the text in the file)")
            case _:
                pass
    return problems


def text_problems(name: str, document: TextDocument) -> set[str]:
    """A text page's: no longer than tedit lets it be."""
    longest = PAGES[name][1]
    return {f"text is longer than {longest} characters"} if len(document.text) > longest else set()


def house_problems(g: GameWorld, document: HouseDocument) -> set[str]:
    """A house's: what hsedit refuses (a room, owner or guest that isn't there, an atrium direction with no exit, too
    many guests, the owner a guest too)."""
    problems: set[str] = set()
    if document.room < 0 or g.room(room_vnum(document.room)) is None:
        problems.add(f"room: there is no room {document.room}")
    elif document.direction is not None:
        direction = Direction.__members__.get(document.direction.upper())
        exit_ = g.at(room_vnum(document.room)).exit(direction) if direction is not None else None
        if exit_ is None or not exit_.to_room:
            problems.add(f"direction: there is no exit {document.direction} from room {document.room}")
    if document.owner != 0 and g.player_name(document.owner) is None:
        problems.add(f"owner: there is no player {document.owner}")
    for i, guest in enumerate(document.guests):
        if g.player_name(guest) is None:
            problems.add(f"guests.{i}: there is no player {guest}")
        elif guest == document.owner:
            problems.add(f"guests.{i}: the owner isn't a guest too")
        elif guest in document.guests[:i]:
            problems.add(f"guests.{i}: listed already")
    if len(document.guests) > MAX_GUESTS:
        problems.add(f"guests: a house has at most {MAX_GUESTS}")
    return problems


def area_problems(g: GameWorld, document: AreaFile | StructurePrototypeFile) -> set[str]:
    problems = set(_limits(document))
    for i, o in enumerate(document.overrides):
        problems.update(_exits(g, o.exits, f"overrides.{i}.exits."))
        if isinstance(o, AreaOverrideFile):
            problems.update(_resets(g, list(o.resets), f"overrides.{i}.resets."))
    return problems


def prototype_problems(g: GameWorld, kind: GridKind, document: StructurePrototypeFile) -> set[str]:
    """An Area's problems, and its destination or controls where there's no tile (unless it can't be read at all,
    which is refused as it's read); its capsule, an object that isn't there."""
    problems = area_problems(g, document)
    try:
        p = prototype_from_document(g, kind, document)
    except BadDocument:
        return problems
    if not p.has_tile(p.destination):
        problems.add(f"destination: there is no tile at {p.destination}, where it is entered")
    if isinstance(document, VehiclePrototypeFile) and p.controls is not None and not p.has_tile(p.controls):
        problems.add(f"controls: there is no tile at {p.controls}")
    if p.capsule is not None and g.obj_proto(p.capsule) is None:
        problems.add(f"capsule: there is no object {p.capsule.value}")
    return problems


def zone_problems(g: GameWorld, document: ZoneSettings) -> set[str]:
    problems = set(_limits(document)) | tree_problems(g, document) | planet_problems(g, document)
    cap = g.config_info.play.level_cap
    for name in ("min_level", "max_level"):
        if getattr(document, name) > cap:
            problems.add(f"{name} is above the level cap, {cap}")
    return problems


def tree_problems(g: GameWorld, document: ZoneSettings) -> set[str]:
    """What's wrong with where the zone would be in the tree of zones, and the planet it would be."""
    problems: set[str] = set()
    if document.parent is not None:
        parent = g.zone(zone_vnum(document.parent))
        if parent is None:
            problems.add(f"there is no zone {document.parent} for it to be in")
        elif any(z.number.value == document.number for z in parent.ancestry()):
            problems.add(f"zone {document.parent} is inside it already")
    if document.planet is not None:
        other = next(
            (z for z in g.zones.all() if z.planet == document.planet and z.number.value != document.number), None
        )
        if other is not None:
            problems.add(f"zone {other.number} is the planet {document.planet} already")
    return problems


def _place_problem(g: GameWorld, name: str, v: int | str | None) -> str | None:
    if v is None:
        return None
    try:
        where = place_read(g, v)
    except BadDocument as e:
        return f"{name}: {e}"
    return None if where.exists() else f"{name}: there is no place {v}"


def planet_problems(g: GameWorld, document: ZoneSettings) -> set[str]:
    """What's wrong with a planet's settings: a place that isn't there, or one given a zone that isn't a planet."""
    problems: set[str] = set()
    for name in ("orbit", "warp_point", "launch_from"):
        v = getattr(document, name)
        if v is not None and document.planet is None:
            problems.add(f"{name}: only a planet has one")
        elif (problem := _place_problem(g, name, v)) is not None:
            problems.add(problem)
    return problems


def landing_site_problems(g: GameWorld, document: LandingSiteFile) -> set[str]:
    """A landing site's: a place that isn't there, or a pad's code another pad on its planet has."""
    problems: set[str] = set()
    problem = _place_problem(g, "at", document.at)
    if problem is not None:
        problems.add(problem)
        return problems
    if document.pad is not None:
        planet = place_read(g, document.at).planet
        other = next((s for s in g.landing_sites.values() if s.number != document.number and s.pad == document.pad
                      and s.planet == planet), None)  # fmt: skip
        if other is not None:
            problems.add(f"pad: landing site {other.number} on its planet has the code {document.pad!r} already")
    return problems


def must_be_better(now: set[str], then: set[str]) -> None:
    """Refused for a problem the thing doesn't have now (the first, in order)."""
    new = sorted(then - now)
    if new:
        first = new[0]
        raise Refused("bad_document", first[:1].upper() + first[1:] + ".")


def zone_refusal(g: GameWorld, account: Account, document: ZoneSettings) -> None:
    """Refused if the account may not make the zone's changes to its builders or range (as zedit), or the new range
    overlaps another zone's or leaves something out. (Its zone: one with the document's number.)"""
    zone = g.zone(zone_vnum(document.number))
    if zone is None:
        return
    if document.max_level != zone.max_level and document.max_level < document.min_level:
        raise Refused("bad_document", "Max_level is below min_level.")  # (as zedit checks it: only a new maximum)
    level = staff.level_of(account)
    if document.builders != zone.builders and level <= staff.STAFF:
        raise Refused("not_allowed", "Only staff above Builder may change a zone's builders.")
    span = zone.numbers
    if (document.lowest, document.highest) == ((span.bot, span.top) if span is not None else (None, None)):
        return
    if level < staff.MAKES_ZONES:
        raise Refused("not_allowed", "Only an Implementor may change a zone's range.")
    if document.lowest is None or document.highest is None:
        lost = left_outside(zone, 0, -1)  # (no numbers: everything in its range is left outside)
        if lost:
            raise Refused(
                "bad_document", f"That would leave {lost} outside the zone, and the next save would destroy it."
            )
        return
    before, after = zone.numbered_neighbours()
    if before is not None and before.numbers is not None and document.lowest <= before.numbers.top:
        raise Refused(
            "bad_document", f"Its range would overlap zone {before.number}'s, which ends at {before.numbers.top}."
        )
    if after is not None and after.numbers is not None and document.highest >= after.numbers.bot:
        raise Refused(
            "bad_document", f"Its range would overlap zone {after.number}'s, which starts at {after.numbers.bot}."
        )
    lost = left_outside(zone, document.lowest, document.highest)
    if lost:
        raise Refused("bad_document", f"That would leave {lost} outside the zone, and the next save would destroy it.")
