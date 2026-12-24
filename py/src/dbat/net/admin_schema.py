"""The admin panel's forms (PYTHON_PORT.md, "Admin mode"): the JSON Schema of each kind of document, which is its file's
model (storage/world_json.py), with what the telnet editors say of each field (olc/fields.py): its label as the title,
its context help as the description, and the names it may be (sectors, flags, directions, skills) as its choices.

It is JSON Schema draft 7, the form the page's json-editor reads: definitions, not $defs, and a tuple's items as a list.
A schema is built in a pass, since the help comes from the game's files."""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal, cast

from pydantic import BaseModel

from dbat.consts import (
    AffFlag,
    Apply,
    AssemblyType,
    ContextHelp,
    CreationMethod,
    Direction,
    ExtraFlag,
    HouseFlag,
    HouseMode,
    ItemType,
    MobFlag,
    Position,
    RoomFlag,
    ScriptType,
    Sector,
    Sex,
    ShopFlag,
    Size,
    TradeFlag,
    WearFlag,
    WearSlot,
    ZoneFlag,
)
from dbat.dg import olc as trigedit
from dbat.dg.triggers import Trigger
from dbat.entities import Character, Guild, Object, Room, Shop, Zone
from dbat.entities.areas import Area, Shape, TileOverride
from dbat.entities.room import Exit
from dbat.item_values import ITEM_VALUES, ValueField, ValueKind
from dbat.legacy.planets import PLANET_FLAGS
from dbat.net.colour import colourize
from dbat.olc import aedit, areaedit, assedit, cedit, gedit, hedit, hsedit, medit, oedit, redit, sedit, zedit
from dbat.olc.fields import Field, FieldKind, fields_of
from dbat.olc.limits import MAX_DUPLICATES, MAX_FROM_ROOM
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.storage import game_json
from dbat.storage.structure_json import StructureDocument
from dbat.storage.text import NO_HELP
from dbat.storage.world_json import (
    AreaFile,
    RoomDocument,
    StructurePrototypeFile,
    VehiclePrototypeFile,
    ZoneSettings,
)
from dbat.structs import Assembly, AssemblyComponent, GameWorld, HelpEntry, House, SocialMessages
lazy from dbat.commands.informative.help import search_help

__all__ = ["DOCUMENTS", "DocumentKind", "Limits", "limits", "model_schema", "schema"]

type DocumentKind = Literal[
    "zones", "rooms", "areas", "structure_prototypes", "vehicle_prototypes", "structures", "vehicles"
]
type Json = dict[str, Any]

DOCUMENTS: dict[DocumentKind, type[BaseModel]] = {
    "zones": ZoneSettings,
    "rooms": RoomDocument,
    "areas": AreaFile,
    "structure_prototypes": StructurePrototypeFile,
    "vehicle_prototypes": VehiclePrototypeFile,
    "structures": StructureDocument,
    "vehicles": StructureDocument,
}

_EDITORS = (
    aedit,
    areaedit,
    assedit,
    gedit,
    hedit,
    hsedit,
    medit,
    oedit,
    redit,
    sedit,
    trigedit,
    zedit,
)  # (imported for their field tables)
_DRAFT = "http://json-schema.org/draft-07/schema#"
_REF = "#/definitions/{model}"


@dataclass(frozen=True, slots=True)
class _As:
    """What a property of a model is in the game: the editors' field (by its thing and attribute) for its title and
    help, or a title of its own; and what names it may be."""

    thing: type | None = None
    attr: str = ""
    title: str = ""
    one_of: type[Enum] | None = None  # one name of the family
    keyed: Callable[[], Sequence[Race | Sensei]] | None = None  # one key of these (races, senseis)
    flags: type[Enum] | None = None  # a list of them
    by_way: bool = False  # a dict by direction
    block: bool = False  # lines of text (as an editor's TEXT_BLOCK field is)
    fixed: bool = False  # not to be changed here
    least: int | None = None  # a number's least, and most, where the editors' field doesn't say (zedit's resets')
    most: int | None = None
    help: str = ""  # its help, where the editors' field has none
    by_type: bool = False  # an object's values: their fields as its type has them (dbat.item_values)


@dataclass(frozen=True, slots=True)
class Limits:
    """What the editors refuse of a property (net/admin_rules.py refuses it too; the form says it): a number below
    least or above most (each of a dict's, by direction), a text longer than longest."""

    least: int | None = None
    most: int | None = None
    longest: int | None = None


_NONE = Limits()


_EXIT_FLAGS = _As(Exit, "exit_info")

# What a prototype has as an Area has it (its form is an Area's, without the zone and the old rooms)
_LAYOUT = {
    "description": _As(Area, "description"),
    "tile_name": _As(Area, "tile_name"),
    "sector": _As(Area, "sector", one_of=Sector),
    "flags": _As(Area, "flags", flags=RoomFlag),
    "destination": _As(title="Where it is entered (x, y, z)"),
    "shapes": _As(Area, "shapes"),
    "overrides": _As(Area, "overrides"),
}
_STRUCTURE_PROTOTYPE = {
    "format": _As(title="Format", fixed=True),
    "number": _As(title="Number", fixed=True),
    "name": _As(Area, "name", title="Name (for staff)"),
    "keywords": _As(title="Keywords (what look and enter find it by)"),
    "short_description": _As(title="Short description (a small capsule house)"),
    "long_description": _As(title="Shown where it stands (A small capsule house stands here.)"),
    "outside_description": _As(title="Looked at from outside", block=True),
    **_LAYOUT,
    "capsule": _As(title="The capsule object deploy makes one from (its number; empty, none)"),
    "price": _As(title="What pack sells one for", least=0),
}

# By model, then property. (A property not here keeps only what the model says of it.)
_PROPERTIES: dict[str, dict[str, _As]] = {
    "RoomDocument": {
        "number": _As(title="Number", fixed=True),
        "zone": _As(Room, "zone"),
        "name": _As(Room, "name"),
        "description": _As(Room, "description"),
        "sector": _As(Room, "sector_type", one_of=Sector),
        "flags": _As(Room, "room_flags", flags=RoomFlag),
        "exits": _As(Room, "exits", by_way=True),
        "extra_descriptions": _As(Room, "ex_description"),
        "triggers": _As(Room, "proto_script"),
        "resets": _As(Room, "resets"),
    },
    "ExitFile": {
        "to": _As(Exit, "to_room"),
        "description": _As(Exit, "general_description"),
        "keyword": _As(Exit, "keyword"),
        "door": _As(Exit, "exit_info", title="A door"),
        "pickproof": _As(Exit, "exit_info", title="Pickproof"),
        "secret": _As(Exit, "exit_info", title="Secret"),
        "key": _As(Exit, "key"),
        "lock_dc": _As(Exit, "dclock"),
        "hide_dc": _As(Exit, "dchide"),
        "skill": _As(Exit, "dcskill", one_of=Skill),
        "move_dc": _As(Exit, "dcmove"),
        "save_type": _As(Exit, "failsavetype"),
        "save_dc": _As(Exit, "dcfailsave"),
        "fail_room": _As(Exit, "failroom"),
        "total_fail_room": _As(Exit, "totalfailroom"),
    },
    "ExtraFile": {"keyword": _As(title="Keywords"), "description": _As(title="Description", block=True)},
    "ZoneSettings": {
        "format": _As(title="Format", fixed=True),
        "number": _As(title="Number", fixed=True),
        "name": _As(Zone, "name"),
        "builders": _As(Zone, "builders"),
        "lowest": _As(Zone, "numbers.bot"),
        "highest": _As(Zone, "numbers.top"),
        "lifespan": _As(Zone, "lifespan"),
        "reset_mode": _As(Zone, "reset_mode"),
        "flags": _As(Zone, "zone_flags", flags=ZoneFlag),
        "min_level": _As(Zone, "min_level"),
        "max_level": _As(Zone, "max_level"),
        "parent": _As(
            title="In zone",
            help="The zone it is in: it holds what that zone holds (its flags, gravity "
            "and planet) where it doesn't say otherwise.",
        ),
        "planet": _As(
            title="Planet",
            help="If it is a planet, the planet's key (earth, vegeta...): the zones in it "
            "are on that planet. No two zones may be the same planet.",
        ),
        "planet_name": _As(title="Planet's name", help="The planet's name as players see it (colour codes allowed)."),
        "gravity": _As(
            title="Gravity", help="Its rooms' gravity where they have none of their own; none: its parent's.", least=0
        ),
        "orbit": _As(
            title="Orbit (a planet's)",
            help='The place above the planet ("50", "#A1:5:5:0"): launching goes there, and its landing sites are '
            "landed on from there.",
        ),
        "warp_point": _As(title="Warp point (a planet's)", help="Where shipwarp takes a ship to the planet."),
        "launch_from": _As(
            title="Fly off from (a planet's)",
            help="If given, the one place flyers may fly off the planet from (ships launch from anywhere).",
        ),
        "dragon_balls": _As(
            title="Shadow dragons scatter here",
            help="Whether the shadow dragons may scatter to its rooms; none: as the zone it is in says.",
        ),
    },
    "LandingSiteFile": {
        "format": _As(title="Format", fixed=True),
        "number": _As(title="Number", fixed=True),
        "name": _As(title="Name", help='What it is landed at by ("land Nexus City"), and listed as.'),
        "at": _As(title="Place", help='A room ("300") or a tile ("#A2:59:399:2"): its planet is the one it is on.'),
        "flyers": _As(title="Flyers land here"),
        "ships": _As(title="Ships land here"),
        "pad": _As(
            title="Landing pad's code",
            help='A ship\'s pad, landed on by this code ("pilot land 1") instead of its name, and not listed.',
        ),
    },
    "AreaFile": {
        "format": _As(title="Format", fixed=True),
        "number": _As(title="Number", fixed=True),
        "name": _As(Area, "name"),
        "zone": _As(Area, "zone_number"),
        "description": _As(Area, "description"),
        "tile_name": _As(Area, "tile_name"),
        "sector": _As(Area, "sector", one_of=Sector),
        "flags": _As(Area, "flags", flags=RoomFlag),
        "destination": _As(Area, "destination"),
        "shapes": _As(Area, "shapes"),
        "overrides": _As(Area, "overrides"),
        "old_rooms": _As(title="Old rooms"),
    },
    "StructureDocument": {
        "number": _As(title="Number", fixed=True),
        "prototype": _As(title="Prototype (its kind's number)"),
        "standing": _As(title='Where it stands (a room\'s number, "#A2:1:0:0", "#S5")'),
        "owner": _As(title="Owner (a player's name; empty, nobody)"),
        "authorized": _As(title="Authorized players (who may enter it locked, and lock it)"),
        "hatch": _As(title="Hatch"),
        "fuel": _As(title="Fuel (a Vehicle's)", least=0),
        "special": _As(title="Special (a layout of its own: the structure command makes one)", fixed=True),
    },
    "StructurePrototypeFile": _STRUCTURE_PROTOTYPE,
    "VehiclePrototypeFile": {
        **_STRUCTURE_PROTOTYPE,
        "controls": _As(title="Where it is driven from (x, y, z)"),
        "fuel": _As(title="How much fuel it holds", least=0),
        "speed": _As(
            title="Speed: 1 (slowest) to 5, how long its pilot waits after a move (0: not at all)", least=0, most=5
        ),
        "warps": _As(title="It has an Instant Travel Warp Accelerator (shipwarp)"),
    },
    "ShapeFile": {
        "kind": _As(Shape, "kind"),
        "centre": _As(Shape, "centre"),
        "reach": _As(Shape, "reach", by_way=True, least=0),
        "priority": _As(Shape, "priority"),
        "sector": _As(Shape, "sector", one_of=Sector),
        "name": _As(Shape, "name"),
        "description": _As(Shape, "description"),
        "flags": _As(Shape, "flags", flags=RoomFlag),
        "gravity": _As(Shape, "gravity"),
    },
    "OverrideFile": {
        "at": _As(title="At"),
        "sector": _As(TileOverride, "sector", one_of=Sector),
        "name": _As(TileOverride, "name"),
        "description": _As(TileOverride, "description"),
        "flags": _As(TileOverride, "flags", flags=RoomFlag),
        "gravity": _As(TileOverride, "gravity"),
        "extra_descriptions": _As(TileOverride, "extra_descriptions"),
        "exits": _As(TileOverride, "exits", by_way=True),
    },
    "MobFile": {
        "mob": _As(title="Mob"),
        "limit": _As(title="How many may exist", least=0, most=MAX_DUPLICATES),
        "room_limit": _As(title="How many may be here (0: any)", least=0, most=MAX_FROM_ROOM),
        "miss": _As(title="Chance it doesn't happen (%)", least=0, most=100),
    },
    "ObjectFile": {
        "obj": _As(title="Object"),
        "limit": _As(title="How many may exist", least=0, most=MAX_DUPLICATES),
        "room_limit": _As(title="How many may be here (0: any)", least=0, most=MAX_FROM_ROOM),
        "miss": _As(title="Chance it doesn't happen (%)", least=0, most=100),
    },
    "GiveFile": {
        "obj": _As(title="Object"),
        "limit": _As(title="How many may exist", least=0, most=MAX_DUPLICATES),
        "miss": _As(title="Chance it doesn't happen (%)", least=0, most=100),
    },
    "WearFile": {
        "obj": _As(title="Object"),
        "slot": _As(title="Worn", one_of=WearSlot),
        "limit": _As(title="How many may exist", least=0, most=MAX_DUPLICATES),
        "miss": _As(title="Chance it doesn't happen (%)", least=0, most=100),
    },
    "PutFile": {
        "obj": _As(title="Object"),
        "limit": _As(title="How many may exist", least=0, most=MAX_DUPLICATES),
        "miss": _As(title="Chance it doesn't happen (%)", least=0, most=100),
    },
    "DoorFile": {"way": _As(title="Direction", one_of=Direction)},
    "MobPrototypeFile": {
        "number": _As(title="Number", fixed=True),
        "keywords": _As(Character, "name", title="Keywords (Alias)"),
        "short_description": _As(Character, "short_descr"),
        "long_description": _As(Character, "long_descr"),
        "description": _As(Character, "description", block=True),
        "flags": _As(Character, "mob_flags", flags=MobFlag),
        "affect_flags": _As(Character, "affected_by", flags=AffFlag),
        "alignment": _As(Character, "alignment"),
        "level": _As(Character, "race_level"),
        "accuracy": _As(Character, "accuracy_mod"),
        "armor": _As(Character, "armor"),
        "power": _As(title="Power level (base)"),
        "ki": _As(title="Ki (base)"),
        "stamina": _As(title="Stamina (base)"),
        "damage_dice": _As(Character, "mob_specials.damnodice"),
        "damage_sides": _As(Character, "mob_specials.damsizedice"),
        "gold": _As(Character, "gold"),
        "exp": _As(Character, "exp"),
        "race": _As(Character, "race", keyed=Race.all),
        "sensei": _As(Character, "sensei", title="Sensei (Class)", keyed=Sensei.all),
        "position": _As(Character, "position", one_of=Position),
        "default_position": _As(Character, "mob_specials.default_pos", title="Default position", one_of=Position),
        "sex": _As(Character, "sex", one_of=Sex),
        "size": _As(Character, "size", title="Size (none: its race's)", one_of=Size),
        "attack_type": _As(title="Attack type (its bare hands', by number)"),
        "roll_abilities": _As(title="Abilities rolled for its level and race when loaded (else all 0)"),
        "max_hit": _As(title="Max hit"),
        "max_mana": _As(title="Max mana"),
        "max_move": _As(title="Max move"),
        "affects": _As(title="Affects"),
        "personality": _As(Character, "personality"),
        "triggers": _As(Character, "proto_script"),
    },
    "MobAffectFile": {
        "ability": _As(title='What it comes from ("skill:<name>" or "spell:<name>"; none: nothing)'),
        "duration": _As(title="Duration"),
        "modifier": _As(title="Modifier"),
        "location": _As(title="Location", one_of=Apply),
        "specific": _As(title="The skill or feat it changes, by number"),
        "flag": _As(title="The affect flag it gives", one_of=AffFlag),
    },
    "ObjectPrototypeFile": {
        "number": _As(title="Number", fixed=True),
        "keywords": _As(Object, "name", title="Keywords (Namelist)"),
        "short_description": _As(Object, "short_description"),
        "long_description": _As(Object, "description"),
        "action_description": _As(Object, "action_description"),
        "type": _As(Object, "type_flag", one_of=ItemType),
        "flags": _As(Object, "extra_flags", flags=ExtraFlag),
        "wear": _As(Object, "wear_flags", flags=WearFlag),
        "affect_flags": _As(Object, "bitvector", flags=AffFlag),
        "values": _As(Object, "value", title="Values (as its type has them; those left out are 0)", by_type=True),
        "unnamed_values": _As(title="Values at places its type names nothing (by place)"),
        "weight": _As(Object, "weight"),
        "cost": _As(Object, "cost"),
        "rent": _As(Object, "cost_per_day"),
        "level": _As(Object, "level"),
        "timer": _As(Object, "timer"),
        "size": _As(Object, "size", one_of=Size),
        "extra_descriptions": _As(Object, "ex_description", title="Extra descriptions"),
        "affects": _As(Object, "affected", title="Applies (by place: one at none is a blank place)"),
        "spells": _As(Object, "spellbook", title="Spellbook"),
        "triggers": _As(Object, "proto_script"),
    },
    "ObjectAffectFile": {
        "location": _As(title="Location", one_of=Apply),
        "modifier": _As(title="Modifier"),
        "specific": _As(title="The skill or feat it changes, by number"),
    },
    "SpellFile": {"spell": _As(title="Spell (by number)"), "pages": _As(title="Pages")},
    "ShopFile": {
        "number": _As(title="Number", fixed=True),
        "keeper": _As(Shop, "keeper", title="Keeper (a mob's number; none: no keeper)"),
        "open1": _As(Shop, "open1", title="Opens (hour)"),
        "close1": _As(Shop, "close1", title="Closes (hour)"),
        "open2": _As(Shop, "open2", title="Opens again (hour)"),
        "close2": _As(Shop, "close2", title="Closes again (hour)"),
        "buy_profit": _As(Shop, "profit_buy", title="Sells at (times the cost)"),
        "sell_profit": _As(Shop, "profit_sell", title="Buys at (times the cost)"),
        "no_such_item1": _As(Shop, "no_such_item1", title="It hasn't the item"),
        "no_such_item2": _As(Shop, "no_such_item2", title="The player hasn't the item"),
        "missing_cash1": _As(Shop, "missing_cash1", title="It hasn't the cash"),
        "missing_cash2": _As(Shop, "missing_cash2", title="The player hasn't the cash"),
        "do_not_buy": _As(Shop, "do_not_buy", title="It doesn't buy that"),
        "message_buy": _As(Shop, "message_buy", title="Sold (%d: the price)"),
        "message_sell": _As(Shop, "message_sell", title="Bought (%d: the price)"),
        "temper": _As(title="Temper, when the player can't pay (0: pukes, 1: smokes, else nothing)"),
        "flags": _As(Shop, "bitvector", flags=ShopFlag),
        "refuses": _As(Shop, "with_who", flags=TradeFlag),
        "rooms": _As(Shop, "rooms", title='Rooms (a room\'s number, or a tile, "#A2:59:399:2")'),
        "products": _As(Shop, "producing", title="Products (objects' numbers)"),
        "buys": _As(Shop, "type", title="What it buys"),
    },
    "BuysFile": {
        "type": _As(title="Item type", one_of=ItemType),
        "keywords": _As(title="Which ones: extra flags or names, with ( ) | & and ^ for not (empty: all)"),
    },
    "GuildFile": {
        "number": _As(title="Number", fixed=True),
        "guildmaster": _As(Guild, "gm", title="Guild master (a mob's number; none: no master)"),
        "skills": _As(Guild, "skills", title="Skills taught", flags=Skill),
        "feats": _As(Guild, "feats", title="Feats taught (by number)"),
        "charge": _As(Guild, "charge"),
        "no_such_skill": _As(Guild, "no_such_skill"),
        "not_enough_gold": _As(Guild, "not_enough_gold"),
        "min_level": _As(Guild, "minlvl", title="Minimum level"),
        "refuses": _As(Guild, "with_who", flags=TradeFlag),
        "open": _As(Guild, "open", title="Opens (hour)"),
        "close": _As(Guild, "close", title="Closes (hour)"),
    },
    "HelpDocument": {
        "keywords": _As(HelpEntry, "keywords", title='Keywords (words, or "words in quotes"; the first names it)'),
        "text": _As(HelpEntry, "entry", title="Text", block=True),
        "min_level": _As(HelpEntry, "min_level", title="Min level (who may read it)"),
    },
    "SocialDocument": {
        "command": _As(SocialMessages, "command"),
        "sort_as": _As(SocialMessages, "sort_as"),
        "hide": _As(SocialMessages, "hide", title="Shown even to whom can't see who does it"),
        "min_char_position": _As(SocialMessages, "min_char_position", one_of=Position),
        "min_victim_position": _As(SocialMessages, "min_victim_position", one_of=Position),
        "min_level_char": _As(SocialMessages, "min_level_char"),
        **{name: _As(SocialMessages, name) for name in game_json.MESSAGES},
    },
    "AssemblyDocument": {
        "product": _As(Assembly, "lVnum", title="Product (the object made)", fixed=True),
        "type": _As(Assembly, "uchAssemblyType", one_of=AssemblyType),
        "components": _As(Assembly, "components"),
    },
    "ComponentFile": {
        "object": _As(AssemblyComponent, "lVnum", title="Object"),
        "extract": _As(title="Used up in the making"),
        "in_the_room": _As(title="In the room (else carried)"),
    },
    "TriggerPrototypeFile": {
        "number": _As(title="Number", fixed=True),
        "name": _As(Trigger, "name"),
        "attach": _As(Trigger, "attach_type", one_of=ScriptType),
        "types": _As(Trigger, "trigger_type", title="Trigger types (by name, of its attach type's: greet, command...)"),
        "narg": _As(Trigger, "narg"),
        "argument": _As(Trigger, "arglist"),
        "script": _As(Trigger, "program", block=True),
    },
}

# The server's settings (server.toml) over these, when they're set; and two the game no longer reads
_SET_BY_SERVER = {
    "DFLT_DIR": "Read when the game starts, unless server.toml's data_dir (or DBAT_DATA_DIR) is set.",
    "LOGNAME": "Read when the game starts, unless server.toml's log_file (or DBAT_LOG_FILE) is set.",
    "DFLT_PORT": "Not used: telnet is the Portal's (portal.toml).",
    "DFLT_IP": "Not used: telnet is the Portal's (portal.toml).",
}


def _option(o: cedit.ConfigOption) -> _As:
    """A cedit option as a property of the configuration's document: its menu label, its file's comment as help."""
    comment = " ".join(line.removeprefix("*").strip() for line in o.comment.splitlines()).strip()
    note = _SET_BY_SERVER.get(o.key, "")
    if o.type is cedit.OptionType.PORT:
        least, most = 0, cedit.UINT16_MAX
    else:
        least, most = (o.min, o.max) if o.range else (None, None)
    return _As(
        title=(o.label.strip() or o.key) + (" (none: -1)" if o.or_none else ""),
        help=f"{comment} {note}".strip(),
        one_of=CreationMethod if o.type is cedit.OptionType.METHOD else None,
        block=o.type is cedit.OptionType.TEXT,
        least=least,
        most=most,
    )


_PROPERTIES["AreaOverrideFile"] = {**_PROPERTIES["OverrideFile"], "resets": _As(Room, "resets")}
_PROPERTIES["ConfigDocument"] = {o.key: _option(o) for o in cedit.CEDIT_OPTIONS}
_PROPERTIES["TextDocument"] = {"text": _As(title="Text", block=True)}
_PROPERTIES["LiveObjectDocument"] = {
    **_PROPERTIES["ObjectPrototypeFile"],
    "number": _As(title="Prototype (its number)", fixed=True),
    "triggers": _As(title="Triggers (its prototype's: iedit makes them again from it)", fixed=True),
}
_PROPERTIES["HouseDocument"] = {
    "room": _As(House, "vnum", title="Room", fixed=True),
    "owner": _As(House, "owner", title="Owner (a player's id; 0: nobody)"),
    "direction": _As(House, "exit_num", title="Atrium (the direction of the exit to it)", one_of=Direction),
    "type": _As(House, "mode", one_of=HouseMode),
    "built_on": _As(House, "built_on", title="Built on (seconds since 1970)"),
    "last_payment": _As(House, "last_payment", title="Last payment (seconds since 1970)"),
    "guests": _As(House, "guests", title="Guests (players' ids)"),
    "flags": _As(House, "bitvector", flags=HouseFlag),
}

# What each model is called, in the form (each kind of reset, in a list of them)
_TITLES = {
    "RoomDocument": "Room",
    "ZoneSettings": "Zone",
    "AreaFile": "Area",
    "StructureDocument": "Structure",
    "StructurePrototypeFile": "Structure prototype",
    "VehiclePrototypeFile": "Vehicle prototype",
    "ExitFile": "Exit",
    "ExtraFile": "Extra description",
    "ShapeFile": "Shape",
    "OverrideFile": "Override",
    "AreaOverrideFile": "Override",
    "MobFile": "Load a mob",
    "ObjectFile": "Load an object",
    "GiveFile": "Give an object",
    "WearFile": "Equip an object",
    "PutFile": "Put an object in the last one",
    "RemoveFile": "Remove an object",
    "DoorFile": "Set a door",
    "TriggerFile": "Attach a trigger",
    "VariableFile": "Set a variable",
    "MobPrototypeFile": "Mob",
    "MobAffectFile": "Affect",
    "ObjectPrototypeFile": "Object",
    "ObjectAffectFile": "Apply",
    "SpellFile": "Spell",
    "ShopFile": "Shop",
    "BuysFile": "Buys",
    "GuildFile": "Guild",
    "TriggerPrototypeFile": "Trigger",
    "HelpDocument": "Help entry",
    "SocialDocument": "Social",
    "AssemblyDocument": "Assembly",
    "ComponentFile": "Component",
    "ConfigDocument": "The game's configuration",
    "TextDocument": "Text page",
    "LiveObjectDocument": "Object in the game",
    "HouseDocument": "House",
    "LandingSiteFile": "Landing site",
}


def _field(thing: type, attr: str) -> Field | None:
    return next((f for f in fields_of(thing) if f.attr == attr), None)


def limits(model: str, prop: str) -> Limits:
    """What the editors refuse of a model's property: its _As's least and most, or else its field's."""
    as_ = _PROPERTIES.get(model, {}).get(prop)
    if as_ is None:
        return _NONE
    field = _field(as_.thing, as_.attr) if as_.thing is not None else None
    least = as_.least if as_.least is not None else field.low if field is not None else None
    most = as_.most if as_.most is not None else field.high if field is not None else None
    longest = field.limit if field is not None else None
    return _NONE if least is None and most is None and longest is None else Limits(least, most, longest)


def _limit(prop: Json, limit: Limits) -> None:
    """The limits put into the schema (each way's, of a dict by direction), for the form to check."""
    for branch in _branches(prop):
        match branch.get("type"):
            case "string" if limit.longest is not None:
                branch["maxLength"] = limit.longest
            case "integer":
                if limit.least is not None:
                    branch["minimum"] = limit.least
                if limit.most is not None:
                    branch["maximum"] = limit.most
            case "object":
                for each in cast("dict[str, Json]", branch.get("properties", {})).values():
                    _limit(each, limit)
            case _:
                pass


def _plain(g: GameWorld, text: str) -> str:
    """Help as the page shows it: without colour codes, and with plain line ends."""
    return colourize(g, text, False, {}, len(text) + 1).text.replace("\r\n", "\n").strip()


def _help(g: GameWorld, help: ContextHelp | None) -> str:
    """A field's context help, or its help entry's ("*topic"); "" if it has none."""
    if help is None or help.id >= len(g.context_help_list):
        return ""
    text = g.context_help_list[help.id]
    if not text or text == NO_HELP:
        return ""
    if text.startswith("*"):
        found = search_help(g, text[1:].strip(), 0)
        return "" if found is None else _plain(g, g.help_table[found].entry)
    return _plain(g, text)


def _names(family: type[Enum]) -> list[str]:
    return [member.name.lower() for member in family]


def _titles(family: type[Enum]) -> list[str]:
    return [str(getattr(member, "label", None) or member.name.lower()) for member in family]


def _branches(prop: Json) -> Iterable[Json]:
    """The schemas a property may be: itself, or each of its anyOf's."""
    return prop.get("anyOf", [prop])


def _choose(prop: Json, names: list[str], titles: list[str]) -> None:
    for branch in _branches(prop):
        if branch.get("type") == "string":
            branch["enum"] = names
            branch.setdefault("options", {})["enum_titles"] = titles


def _choose_flags(prop: Json, family: type[Enum]) -> None:
    shown = [m for m in family if m not in PLANET_FLAGS]  # (a planet is a zone's: dbat/legacy/planets.py)
    names = [m.name.lower() for m in shown]
    titles = [str(getattr(m, "label", None) or m.name.lower()) for m in shown]
    for branch in _branches(prop):
        if branch.get("type") == "array":
            branch["items"] = {"type": "string", "enum": names, "options": {"enum_titles": titles}}
            branch["uniqueItems"] = True
            branch["format"] = "checkbox"


def _by_way(prop: Json) -> None:
    """A dict by direction, as one property for each way."""
    for branch in _branches(prop):
        each = branch.pop("additionalProperties", None)
        if branch.get("type") == "object" and each is not None:
            branch["properties"] = {
                way.name.lower(): {"title": way.label.capitalize(), **copy.deepcopy(each)} for way in Direction
            }
            branch["additionalProperties"] = False
            branch["options"] = {"disable_properties": False}  # (its button adds a way)


_KIND_TITLES = {"null": "None", "integer": "A number", "string": "Set", "array": "Set"}


def _draft_7(node: Any) -> Any:
    """Pydantic's 2020-12 forms in draft 7's (a tuple's items as a list), and what json-editor needs."""
    if isinstance(node, dict):
        out: Json = {k: _draft_7(v) for k, v in node.items()}  # pyright: ignore[reportUnknownVariableType]
        if "const" in out:  # (json-editor fills in a default, or the one choice of an enum, not a const)
            out.setdefault("enum", [out["const"]])
            out.setdefault("default", out["const"])
        if "prefixItems" in out:
            items: list[Json] = out.pop("prefixItems")
            if len(items) == 3:  # coordinates
                # (json-editor heads an array's item with its title and number, "x 1", but for a template)
                items = [
                    {**item, "title": axis, "headerTemplate": axis} for item, axis in zip(items, "xyz", strict=True)
                ]
            out["items"] = items
            out["minItems"] = out["maxItems"] = len(items)
            out["additionalItems"] = False
            out["options"] = {"disable_array_add": True, "disable_array_delete": True, "disable_array_reorder": True}
        if "anyOf" in out:  # what json-editor's choice of them shows
            for branch in cast("list[Json]", out["anyOf"]):
                if "title" not in branch and "$ref" not in branch:
                    branch["title"] = _KIND_TITLES.get(str(branch.get("type")), "Set")
        return out
    if isinstance(node, list):
        return [_draft_7(v) for v in node]  # pyright: ignore[reportUnknownVariableType]
    return node


def _inline(node: Any, definitions: Json) -> Any:
    """Each reference to a definition that isn't a model (a Triple) given in full, since draft 7 ignores what is beside
    a reference: its title."""
    if isinstance(node, dict):
        ref = node.get("$ref")  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
        if (
            isinstance(ref, str)
            and (found := definitions.get(ref.rpartition("/")[2]))
            and found.get("type") != "object"
        ):
            node = {**copy.deepcopy(found), **{k: v for k, v in node.items() if k != "$ref"}}  # pyright: ignore
        return {k: _inline(v, definitions) for k, v in node.items()}  # pyright: ignore[reportUnknownVariableType]
    if isinstance(node, list):
        return [_inline(v, definitions) for v in node]  # pyright: ignore[reportUnknownVariableType]
    return node


def _value_field(field: ValueField) -> Json:
    out: Json = {"title": field.title}
    match field.kind:
        case ValueKind.NUMBER:
            out |= {"type": "integer", "default": 0}
            if field.low is not None:
                out["minimum"] = field.low
            if field.high is not None:
                out["maximum"] = field.high
        case ValueKind.OBJECT | ValueKind.PLACE:
            out |= {"type": ["integer", "null"], "default": None}
        case ValueKind.FLAGS:
            out |= {"type": "array", "uniqueItems": True, "format": "checkbox", "default": []}
            out["items"] = {"type": "string", "enum": field.names(), "options": {"enum_titles": field.titles()}}
        case _:
            names: list[str | None] = [*field.names()]
            titles = field.titles()
            if field.none:
                names, titles = [None, *names], ["None", *titles]
            out |= {"type": ["string", "null"] if field.none else "string", "enum": names, "default": names[0]}
            out["options"] = {"enum_titles": titles}
    return out


def _values_by_type() -> Json:
    """An object's values as each item type has them: the page's form shows those of its type ("x-by" names the
    property that says which), each left out unless it's ticked (so those at 0 stay out)."""
    return {
        "type": "object",
        "x-by": "type",
        "x-by-type": {
            item.name.lower(): {
                "type": "object",
                "properties": {f.name: _value_field(f) for f in fields},
                "additionalProperties": False,
                "options": {"show_opt_in": True},
            }
            for item, fields in ITEM_VALUES.items()
        },
    }


def _describe(g: GameWorld, name: str, model: Json) -> None:
    model.pop("description", None)  # (the model's docstring, for programmers)
    if name in _TITLES:
        model["title"] = _TITLES[name]
    for prop_name, prop in model.get("properties", {}).items():
        as_ = _PROPERTIES.get(name, {}).get(prop_name)
        if as_ is None:
            continue
        field = _field(as_.thing, as_.attr) if as_.thing is not None else None
        prop["title"] = as_.title or (field.label if field is not None else prop_name.replace("_", " ").capitalize())
        help = _help(g, field.help) if field is not None else as_.help
        if help:
            prop["description"] = help
        if as_.one_of is not None:
            _choose(prop, _names(as_.one_of), _titles(as_.one_of))
        if as_.keyed is not None:
            _choose(prop, [k.key for k in as_.keyed()], [k.name for k in as_.keyed()])
        if as_.flags is not None:
            _choose_flags(prop, as_.flags)
        if as_.by_way:
            _by_way(prop)
        if as_.block or (field is not None and field.kind is FieldKind.TEXT_BLOCK):
            for branch in _branches(prop):
                if branch.get("type") == "string":
                    branch["format"] = "textarea"
        if as_.by_type:
            kept = {k: v for k, v in prop.items() if k in ("title", "description")}
            prop.clear()
            prop.update(_values_by_type(), **kept)
        if as_.fixed:
            prop["readOnly"] = True
        _limit(prop, limits(name, prop_name))


def schema(g: GameWorld, kind: DocumentKind) -> Json:
    """The JSON Schema of a kind's document, for the page's form."""
    return model_schema(g, DOCUMENTS[kind])


def model_schema(g: GameWorld, document: type[BaseModel]) -> Json:
    """The JSON Schema of a document, for the page's form: its properties' titles and help from the editors' fields."""
    made = document.model_json_schema(ref_template=_REF)
    definitions: Json = made.pop("$defs", {})
    top = document.__name__
    _describe(g, top, made)
    for name, model in definitions.items():
        _describe(g, name, model)
    plain = [name for name, model in definitions.items() if model.get("type") != "object"]
    made = _draft_7(_inline(made, definitions))
    definitions = {name: _inline(model, definitions) for name, model in definitions.items() if name not in plain}
    if definitions:
        made["definitions"] = _draft_7(definitions)
    return {"$schema": _DRAFT, **made}
