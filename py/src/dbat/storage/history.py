"""The world's side of the history of changes (storage/changes.py): each zone's, room's, Area's, prototype's,
Structure's and Vehicle's document as JSON, and each mob's, object's, shop's, guild's and trigger's, and each object's
in the game (as iedit edits it), as the admin panel has it (storage/world_json.py, storage/structure_json.py,
storage/content_json.py), and each help entry's, social's and assembly's, the configuration's, each text page's and
each house's (storage/game_json.py), and a change to one recorded with what it was before and is after.

Most are known by a number (a house by its room, an object in the game by its id); a help entry by its first keyword,
a social by its command, a text page by its name, the configuration as "game" (their Key is a str).

The admin panel records its changes here, and so do the telnet editors (redit, zedit, areaedit, medit, oedit, sedit,
gedit, trigedit, hedit, aedit, assedit, cedit, tedit, hsedit, iedit) when they save, so that the history has both
while both exist. Who made one is an account's name.

A prototype's change is recorded as kind "prototype", its key saying which kind: "#SP2" (structure prototype 2), "#VP2"
(the history's kinds are short)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from dbat.entities.location import GridKind
from dbat.storage import game_keys
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, room_vnum, shop_vnum, trig_vnum, zone_vnum

if TYPE_CHECKING:
    from pydantic import BaseModel

    from dbat.entities import Character
    from dbat.storage.changes import Action, Change, Kind
    from dbat.structs import GameWorld
lazy from dbat.storage import content_json, game_json, structure_json, world_json  # lazy: pydantic

__all__ = ["Key", "Thing", "document_of", "key_of", "record", "snapshot", "thing_of", "who"]

type Key = int | str  # a thing's number, or its name (a help entry's, a social's)

type Thing = Literal[
    "zone",
    "room",
    "area",
    "structure_prototype",
    "vehicle_prototype",
    "structure",
    "vehicle",
    "mob",
    "object",
    "shop",
    "guild",
    "trigger",
    "help",
    "social",
    "assembly",
    "config",
    "text",
    "house",
    "live_object",
    "landing_site",
]

# the world's content: its key's letters ("#M100" a mob prototype, "#SH30" a shop)
CONTENT_LETTERS: dict[Thing, str] = {"mob": "M", "object": "O", "shop": "SH", "guild": "G", "trigger": "T"}

PROTOTYPE_KINDS: dict[Thing, GridKind] = {
    "structure_prototype": GridKind.STRUCTURE,
    "vehicle_prototype": GridKind.VEHICLE,
}
INSTANCE_KINDS: dict[Thing, GridKind] = {"structure": GridKind.STRUCTURE, "vehicle": GridKind.VEHICLE}


def who(ch: Character) -> str:
    """Whom a change a character makes is recorded as: its account's name, else its own."""
    return ch.desc.account.user if ch.desc is not None and ch.desc.account.user else ch.name


def key_of(kind: Thing, number: Key) -> str:
    """How a change names it: "30" (a zone), "#R300", "#A2", "#SP2", "#VP2", "#S5", "#V7"; the world's content
    "#M100", "#O100", "#SH100", "#G100", "#T100"; "help:armor", "social:smile", "#O100" (an assembly), "config",
    "text:motd", "house:300" (by its room), "#I5023" (an object in the game, by its id), "landing:3" (a landing
    site)."""
    match kind:
        case "room":
            return f"#R{number}"
        case "area":
            return f"#A{number}"
        case "zone":
            return str(number)
        case "structure_prototype" | "vehicle_prototype":
            return f"#{PROTOTYPE_KINDS[kind].value}P{number}"
        case "structure":
            return f"#S{number}"
        case "vehicle":
            return f"#V{number}"
        case "mob" | "object" | "shop" | "guild" | "trigger":
            return f"#{CONTENT_LETTERS[kind]}{number}"
        case "help" | "social" | "text":
            return f"{kind}:{number}"
        case "assembly":
            return f"#O{number}"
        case "config":
            return "config"
        case "house":
            return f"house:{number}"
        case "live_object":
            return f"#I{number}"
        case "landing_site":
            return f"landing:{number}"


def _stored(kind: Thing) -> Kind:
    match kind:
        case "structure_prototype" | "vehicle_prototype":
            return "prototype"
        case _:
            return kind


def thing_of(change: Change) -> tuple[Thing, Key] | None:
    """What a change changed, and its number (or name); None for an account's."""
    key = change.key
    match change.kind:
        case "account":
            return None
        case "room":
            return "room", int(key.removeprefix("#R"))
        case "area":
            return "area", int(key.removeprefix("#A"))
        case "zone":
            return "zone", int(key)
        case "prototype":
            kind: Thing = "vehicle_prototype" if key.startswith("#VP") else "structure_prototype"
            return kind, int(key[3:])
        case "structure" | "vehicle":
            return change.kind, int(key[2:])
        case "mob" | "object" | "shop" | "guild" | "trigger":
            return change.kind, int(key.removeprefix(f"#{CONTENT_LETTERS[change.kind]}"))
        case "help" | "social" | "text":
            return change.kind, key.removeprefix(f"{change.kind}:")
        case "assembly":
            return "assembly", int(key.removeprefix("#O"))
        case "config":
            return "config", "game"
        case "house":
            return "house", int(key.removeprefix("house:"))
        case "live_object":
            return "live_object", int(key.removeprefix("#I"))
        case "landing_site":
            return "landing_site", int(key.removeprefix("landing:"))


def document_of(g: GameWorld, kind: Thing, number: Key) -> BaseModel | None:
    """Its document now; None if there's no such thing (or the key is of the wrong sort for its kind)."""
    if isinstance(number, str):
        return _named_document(g, kind, number)
    match kind:
        case "room":
            room = g.room(room_vnum(number)) if number >= 0 else None
            return None if room is None else world_json.room_document(room)
        case "area":
            area = g.areas.get(number)
            return None if area is None else world_json.area_document(area)
        case "zone":
            zone = g.zone(zone_vnum(number)) if number >= 0 else None
            return None if zone is None else world_json.zone_document(zone)
        case "structure_prototype" | "vehicle_prototype":
            p = g.prototypes(PROTOTYPE_KINDS[kind]).get(number)
            return None if p is None else world_json.prototype_document(p)
        case "structure" | "vehicle":
            s = g.instances(INSTANCE_KINDS[kind]).get(number)
            return None if s is None else structure_json.panel_document(s)
        case "mob":
            mob = g.mob_proto(mob_vnum(number)) if number >= 0 else None
            return None if mob is None else content_json.mob_document(mob)
        case "object":
            obj = g.obj_proto(obj_vnum(number)) if number >= 0 else None
            return None if obj is None else content_json.object_document(obj)
        case "shop":
            shop = g.shops.find(shop_vnum(number)) if number >= 0 else None
            return None if shop is None else content_json.shop_document(shop)
        case "guild":
            guild = g.guilds.find(guild_vnum(number)) if number >= 0 else None
            return None if guild is None else content_json.guild_document(guild)
        case "trigger":
            trig = g.trigger_prototypes.find(trig_vnum(number)) if number >= 0 else None
            return None if trig is None else content_json.trigger_document(trig)
        case "assembly":
            a = g.assembly(obj_vnum(number)) if number >= 0 else None
            return None if a is None else game_json.assembly_document(a)
        case "house":
            house = g.house(room_vnum(number)) if number >= 0 else None
            return None if house is None else game_json.house_document(house)
        case "live_object":
            obj = g.objects.find(number)
            return None if obj is None else content_json.live_object_document(obj)
        case "landing_site":
            site = g.landing_sites.get(number)
            return None if site is None else world_json.landing_site_document(site)
        case _:
            return None


def _named_document(g: GameWorld, kind: Thing, key: str) -> BaseModel | None:
    match kind:
        case "help":
            entry = game_keys.help_entry(g, key)
            return None if entry is None else game_json.help_document(entry)
        case "social":
            social = game_keys.socials_keyed(g).get(key)
            return None if social is None else game_json.social_document(social)
        case "config":
            return game_json.config_document(g) if key == "game" else None
        case "text":
            return game_json.text_document(g, key)
        case _:
            return None


def snapshot(g: GameWorld, kind: Thing, number: Key) -> str | None:
    """Its document now as JSON, as a change keeps it; None if there's no such thing."""
    document = document_of(g, kind, number)
    return None if document is None else document.model_dump_json()


def record(
    g: GameWorld, who: str, kind: Thing, number: Key, before: str | None, action: Action | None = None
) -> Change | None:
    """The change to it since its snapshot `before`, recorded as who's: made, changed or deleted, unless another action
    is given (an undo). None if nothing changed, or it couldn't be recorded (logged)."""
    after = snapshot(g, kind, number)
    if before == after:
        return None
    if action is None:
        action = "create" if before is None else "delete" if after is None else "change"
    return g.changes.record(who, g.now(), _stored(kind), key_of(kind, number), action, before, after)
