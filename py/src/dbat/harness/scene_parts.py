"""Each scene file's own helpers, as libs/dbat/tests/scenes_PART.cpp has them: scoped to that file (two files have a
helper of the same name, `seated_on`, and `account` is the wizard file's). Defaults are the C++'s.

A game function the port may not have yet is called through _game(), so that it raises NotImplementedError (the case
is pending) until it is ported."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from dbat.consts import (
    VAL_ALL_HEALTH,
    VAL_CONTAINER_FLAGS,
    VAL_FISHPOLE_BAIT,
    VAL_HATCH_DEST,
    VAL_HATCH_FLAGS,
    VAL_KEY_KEYCODE,
    VAL_MATURITY,
    VAL_MAXMATURE,
    VAL_OTHER_INK,
    VAL_PORTAL_DEST,
    VAL_SOILQ,
    AdminLevel,
    AffFlag,
    Apply,
    AssemblyType,
    Ban,
    Condition,
    ContainerFlag,
    CreationMethod,
    Direction,
    ExitFlag,
    ExtraFlag,
    FishState,
    ItemType,
    Limb,
    Liquid,
    MobFlag,
    Position,
    PrefFlag,
    RoomFlag,
    Sector,
    Sex,
    Song,
    WearFlag,
    WearSlot,
    ZoneFlag,
)
from dbat.entities import Character, Object, Room
from dbat.entities.areas import Coordinates
from dbat.entities.flags import set_flag
from dbat.entities.location import NOWHERE, GridKind
from dbat.entities.room import Exit
from dbat.entities.structures import Prototype, Structure
from dbat.harness import scene_kit as kit
from dbat.harness.legacy_api import room_contents, room_people
from dbat.harness.scene_kit import ARENA, cast
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, SocialMessages
from dbat.vnum import obj_vnum, room_vnum, vnum_or_none
lazy from dbat.net.session import GameSession

__all__ = ["constant", "helper"]


def _game(name: str) -> Callable[..., Any]:
    from dbat.harness.scene_bindings import game_index

    fn = game_index().get(name)
    if fn is None:
        raise NotImplementedError(f"the game's {name}(): P5")
    return fn


def _obj(g: GameWorld, vnum: int) -> Object:

    obj = g.read_object(obj_vnum(vnum))
    assert obj is not None
    return obj


def _skill(ch: Character, skill: Skill, v: int) -> None:

    ch.set_skill_base(skill, v)


# ---- comm (act.comm.cpp's) -----------------------------------------------------------------------------------------


def languages_off(g: GameWorld) -> None:
    g.config_info.play.enable_languages = False


def speaks(ch: Character, language: int, skill: int = 50) -> None:
    """... speaking a language, known this well."""

    # (the C++ also set the language as a skill: below the skills' numbers, so never kept)
    ch.set_speaking(language)


def prefers(ch: Character, flag: PrefFlag) -> None:

    set_flag(ch, flag, True)


def _account(ch: Character, user: str) -> None:
    """... known by this account name."""
    if ch.desc is not None:
        ch.desc.account.user = user


def accounts(att: Character, victim: Character) -> None:
    """... the victim known as Namek, and the helper as Help."""
    _account(att, "Me")
    _account(victim, "Namek")
    assert cast.helper is not None
    _account(cast.helper, "Helper")


def party(att: Character, victim: Character, asleep: bool = False) -> None:
    """... leading a group of the victim and the helper, with one of them asleep if asked."""
    assert cast.helper is not None
    kit.group(att, victim)
    kit.group(att, cast.helper)
    if asleep:
        cast.helper.position = Position.SLEEPING


def listeners(victim: Character, skill: int) -> None:
    """... with the victim and helper listening in, this well."""
    assert cast.helper is not None
    _skill(victim, Skill.LISTEN, skill)
    _skill(cast.helper, Skill.LISTEN, skill)


def thing(ch: Character, name: str, type_: ItemType) -> Object:

    g = ch.world
    obj = _obj(g, 70)
    obj.name = name
    obj.type_flag = type_
    ch.inventory.add(obj)
    return obj


def held(ch: Character, name: str, type_: ItemType) -> Object:

    g = ch.world
    obj = _obj(g, 70)
    obj.name = name
    obj.type_flag = type_
    ch.equipment.equip(obj, WearSlot.OFFHAND)
    return obj


def board_here(g: GameWorld) -> None:
    from dbat.harness.legacy_api import obj_to_room

    obj = _obj(g, 70)
    obj.name = "board"
    obj.type_flag = ItemType.BOARD
    obj_to_room(obj, ARENA)


# ---- informative ---------------------------------------------------------------------------------------------------


def clear_host(d: GameSession) -> None:
    """Empties a connection's host."""
    d.host = ""


# ---- items (act.item.cpp's) ----------------------------------------------------------------------------------------


@dataclass(slots=True)
class made:
    """item70 made into something else."""

    name: str = "pebble"
    vnum: obj_vnum = field(default_factory=lambda: obj_vnum(70))
    type: ItemType | None = None
    weight: int = 1
    values: list[tuple[int, int]] = field(default_factory=list[tuple[int, int]])
    flags: list[ExtraFlag] = field(default_factory=list[ExtraFlag])  # extra flags
    wear: list[WearFlag] = field(default_factory=list[WearFlag])  # wear flags


def make(g: GameWorld, m: made) -> Object:

    obj = _obj(g, 70)
    if m.vnum != obj_vnum(70):
        kit.renumber(obj, m.vnum)
    obj.name = m.name
    obj.weight = m.weight
    if m.type is not None:
        obj.type_flag = m.type
    for i, v in m.values:
        obj.value[i] = v
    for flag in m.flags:
        set_flag(obj, flag, True)
    for wflag in m.wear:
        obj.wear_flags = obj.wear_flags.with_flag(wflag, True)
    return obj


def carry(ch: Character, m: made) -> Object:
    """... carrying it."""
    g = ch.world

    obj = make(g, m)
    ch.inventory.add(obj)
    return obj


def here(g: GameWorld, m: made, room: room_vnum = ARENA) -> Object:
    """... by it, in the arena or the room asked."""
    from dbat.harness.legacy_api import obj_to_room

    obj = make(g, m)
    obj_to_room(obj, room)
    return obj


def inside(cont: Object, m: made) -> Object:
    """... it in that container."""
    g = cont.world

    obj = make(g, m)
    cont.inventory.add(obj)
    return obj


def worn(ch: Character, m: made, where: WearSlot) -> Object:
    """... wearing it there."""
    g = ch.world

    obj = make(g, m)
    ch.equipment.equip(obj, where)
    return obj


def pebbles(ch: Character, count: int, name: str = "pebble") -> None:
    for _ in range(count):
        carry(ch, made(name=name))


def stuffed(g: GameWorld, count: int) -> None:
    """... in a room of so many more things, in a house."""
    from dbat.harness.scene_kit import room_set_flag

    room_set_flag(g, ARENA, RoomFlag.HOUSE, True)
    for _ in range(count):
        here(g, made(name="clutter"))


def bare(ch: Character) -> None:
    """... carrying nothing, not even the souls players start with."""

    for obj in ch.inventory:
        obj.extract()


def swept(g: GameWorld) -> None:
    """... the arena's floor swept of everything."""

    for obj in room_contents(g, ARENA):
        obj.extract()


def _dummy_here(g: GameWorld) -> Character | None:
    from dbat.systems.search import isname

    for c in room_people(g, ARENA):
        if c.is_npc() and isname("dummy", c.name):
            return c
    return None


def dummy(g: GameWorld) -> Character | None:
    """... the training dummy, with arms to handle things, which the setup makes do something."""

    c = _dummy_here(g)
    if c is not None:
        set_flag(c, MobFlag.LARM, True)
        set_flag(c, MobFlag.RARM, True)
    return c


def zenni_here(g: GameWorld, amount: int) -> None:
    from dbat.harness.legacy_api import obj_to_room

    obj_to_room(g.create_money(amount), ARENA)


def armless(ch: Character) -> None:
    ch.set_limb(Limb.RIGHT_ARM, 0)
    ch.set_limb(Limb.LEFT_ARM, 0)


def unarmed(ch: Character) -> None:

    if ch.equipment[WearSlot.WIELD] is not None:
        ch.equipment.unequip(WearSlot.WIELD).extract()


def conditions(ch: Character, hunger: int, thirst: int, drunk: int = 0) -> None:
    set_ = _game("char_set_conditions")
    set_(ch, Condition.HUNGER, hunger)
    set_(ch, Condition.THIRST, thirst)
    set_(ch, Condition.DRUNK, drunk)
    ch.foodr = 0


_RIPE_STOCK = (1131, 17212, 17213, 17215, 17217, 17219, 17221, 17223, 17225, 17227, 3703)


def ripe(att: Character, skill: int, plant: obj_vnum, soil: int, stocked: bool = True) -> None:
    """garden: a ripe plant of this vnum in soil of this quality, by a gardener of this skill with clippers."""
    g = att.world
    p = kit.gardening(att, skill, plant)
    assert p is not None
    p.value[VAL_MATURITY] = 6
    p.value[VAL_MAXMATURE] = 6
    p.value[VAL_SOILQ] = soil
    kit.carries_as(att, obj_vnum(253)).value[VAL_ALL_HEALTH] = 5
    if stocked:
        kit.stock(g, [obj_vnum(v) for v in _RIPE_STOCK])


def ship(att: Character, controls: obj_vnum, fuel: int, canisters: list[int] | None = None) -> None:
    """refuel: a ship's controls of this vnum, with this much fuel, and canisters of these weights."""
    g = att.world

    here(g, made(name="controls", vnum=controls, type=ItemType.CONTROL, values=[(2, fuel)]))
    for weight in canisters or []:
        carry(att, made(name="canister", vnum=obj_vnum(17290), weight=weight))


# deploy's capsule houses as prototypes (dbat.convert_property makes them of the rooms): capsule, short, price
_CAPSULE_HOUSES = {
    4: ("a small capsule house", 65000),
    5: ("a deluxe capsule house", 150000),
    6: ("an excel capsule house", 1000000),
}


def _house_prototype(g: GameWorld, capsule: int | None) -> Prototype:
    """The prototype deploy makes of the capsule (put into the world the first time); with none, a house that no
    capsule makes, as one made of a house's rooms."""
    import json

    from dbat.storage import world_json
    from dbat.storage.world import save_prototype

    shelf = g.structure_prototypes
    found = next((p for p in shelf.values() if p.capsule == (None if capsule is None else obj_vnum(capsule))), None)
    if found is not None:
        return found
    short, price = _CAPSULE_HOUSES[capsule] if capsule is not None else ("an odd house", 0)
    document = {
        "format": 1,
        "number": shelf.next,
        "name": short,
        "keywords": "house capsule",
        "short_description": short,
        "long_description": f"{short.capitalize()} stands here.",
        "shapes": [{"reach": {"east": 1}, "sector": "inside", "flags": ["house"], "name": "A room"}],
        "capsule": capsule,
        "price": price,
    }
    p = world_json.prototype_loads(g, GridKind.STRUCTURE, f"{shelf.next}.json", json.dumps(document))
    shelf.next += 1
    save_prototype(g, p)
    return p


def house(att: Character, vnum: obj_vnum, keyed: bool, type_: ItemType = ItemType.VEHICLE) -> Object | Structure:
    """pack: a house of this kind (by the old house objects' numbers: 18800 to 18899 the small, then the deluxe, then
    the excel; 19000 to 19099 one no capsule makes) by the arena, something on each tile, att's if keyed; a thing
    called a house, if of another type."""
    from dbat.storage.structures import make_structure

    g = att.world
    if type_ != ItemType.VEHICLE:
        return here(g, made(name="house", vnum=vnum, type=type_))
    capsule = next(
        (c for c, first in ((4, 18800), (5, 18900), (6, 19100)) if vnum.value in range(first, first + 100)), None
    )
    p = _house_prototype(g, capsule)
    s = make_structure(g, GridKind.STRUCTURE, p.number, g.at(ARENA.value), att.idnum if keyed else None)
    assert isinstance(s, Structure)
    for at in (Coordinates(0, 0, 0), Coordinates(1, 0, 0)):
        here_ = s.tile(at)
        assert here_ is not None
        make(g, made(name="furnishing")).put_at(here_.location)
    return s


def capsule(att: Character, vnum: obj_vnum, rpp: int = 10, sect: Sector = Sector.FIELD) -> None:
    """deploy: a capsule of this vnum, and a place for a house."""
    g = att.world

    carry(att, made(name="capsule", vnum=vnum))
    if vnum.value in _CAPSULE_HOUSES:
        _house_prototype(g, vnum.value)
    _game("char_set_rp")(att, rpp)
    r = g.room(ARENA)
    if r is not None:
        r.sector_type = sect


def sites(g: GameWorld, first: room_vnum, step: int, taken: int) -> None:
    """(The rooms deploy used to put houses in: a Structure stands where its player does, so there are none to
    take.)"""


def furniture(att: Character, vnum: obj_vnum, flags: list[RoomFlag] | None = None) -> None:
    """... a furniture capsule of this vnum, in a house unless `where` says otherwise."""
    g = att.world
    from dbat.harness.scene_kit import room_set_flag

    carry(att, made(name="capsule", vnum=vnum))
    for flag in flags if flags is not None else [RoomFlag.HOUSE]:
        room_set_flag(g, ARENA, flag, True)
    kit.stock(g, [obj_vnum(v) for v in (19090, 19091, 19092, 19093, 11)])


def rock(ch: Character, flags: list[ExtraFlag] | None = None) -> Object:
    """auction: selling a rock for this much (said before the line, and the pulses of it played `calls` times)."""
    return carry(ch, made(name="rock", flags=list(flags or [])))


def auction(ch: Character, what: str) -> None:
    from dbat.commands.objects import do_auction

    do_auction(ch, what)


def calls(g: GameWorld, times: int) -> None:
    for _ in range(times):
        _game("check_auction")(g)


def lot(g: GameWorld, owner: int, bidder: int, bid: int, age: int, m: made | None = None) -> Object:
    """bid: something on auction in the auction house, owned and bid on so, put up `age` seconds ago."""
    obj = here(g, m if m is not None else made(name="lot"), room_vnum(80))
    obj.aucter = owner
    obj.curBidder = bidder
    obj.bid = bid
    obj.aucTime = g.now() - age
    return obj


def lots(att: Character, victim: Character) -> None:
    """... one of every kind the list shows."""
    g = att.world
    lot(g, victim.id, -1, 100, 60)
    lot(g, victim.id, att.id, 200, 60)
    lot(g, 99999, victim.id, 300, 90000)
    lot(g, victim.id, -1, 400, 90000)
    here(g, made(name="lot"), room_vnum(80))  # not auctioned
    lot(g, victim.id, att.id, 500, 86400)


def bidder(att: Character, gold: int = 1000) -> None:
    kit.scouter_on(att)
    att.gold = gold


def appraiser(att: Character, skill: int = 100) -> None:
    kit.scouter_on(att)
    _skill(att, Skill.APPRAISE, skill)


def toolkit(att: Character, health: int = 100) -> None:
    """build: a toolkit of this health; the chest's parts; a campfire, and a beacon, to make."""
    carry(att, made(name="toolkit", vnum=obj_vnum(386), values=[(VAL_ALL_HEALTH, health)]))


def parts(att: Character, build: int = 100) -> None:

    g = att.world
    att.inventory.add(_obj(g, 301))
    att.inventory.add(_obj(g, 302))
    _skill(att, Skill.BUILD, build)


def named_proto(g: GameWorld, vnum: obj_vnum, name: str) -> None:

    kit.stock(g, [vnum])
    proto = g.obj_proto(vnum)
    assert proto is not None
    proto.name = name
    proto.short_description = name


def campfire(att: Character, survival: int = 50) -> None:

    g = att.world
    named_proto(g, obj_vnum(1611), "campfire")
    _game("assemblyCreate")(g, obj_vnum(1611), AssemblyType.BREW)
    _game("assemblyAddComponent")(g, obj_vnum(1611), obj_vnum(302), True, False)
    att.inventory.add(_obj(g, 302))
    _skill(att, Skill.SURVIVAL, survival)


def beacon(att: Character, build: int) -> None:

    g = att.world
    named_proto(g, obj_vnum(5001), "signal beacon")
    _game("assemblyCreate")(g, obj_vnum(5001), AssemblyType.BREW)
    _game("assemblyAddComponent")(g, obj_vnum(5001), obj_vnum(301), True, False)
    att.inventory.add(_obj(g, 301))
    _skill(att, Skill.BUILD, build)


def truffle(att: Character, cost: int, bonuses: int) -> None:
    """... a truffle, the chest worth this much, with bonuses at so many of its places."""
    g = att.world

    att.race = Race.TRUFFLE
    proto = g.obj_proto(obj_vnum(300))
    assert proto is not None
    proto.cost = cost
    for i in range(bonuses):
        proto.set_affect(i, Apply.STRENGTH, 1)


def bag(att: Character, capacity: int = 100, flags: list[ExtraFlag] | None = None,
        closed: int = 0) -> Object:  # fmt: skip
    """put and get: a bag, of this capacity, flagged so."""
    return carry(att, made(name="bag", type=ItemType.CONTAINER, values=[(0, capacity), (1, closed)],
                              flags=list(flags or [])))  # fmt: skip


def sheath(att: Character, holds: int, swords: int) -> Object:

    g = att.world
    obj = make(
        g, made(name="sheath", type=ItemType.CONTAINER, weight=holds, values=[(0, 100)], flags=[ExtraFlag.SHEATH])
    )
    for _ in range(swords):
        obj.inventory.add(_obj(g, 301))
    att.inventory.add(obj)
    return obj


def flask(att: Character, liquid: int = Liquid.WATER.id, full: int = 10, capacity: int = 10,
          flags: list[ExtraFlag] | None = None, poison: int = 0, name: str = "flask") -> Object:  # fmt: skip
    """drink: a flask of this liquid, so full of so much."""
    values = [(0, capacity), (1, full), (2, liquid), (3, poison)]
    return carry(att, made(name=name, type=ItemType.DRINK_CONTAINER, weight=12, values=values, flags=list(flags or [])))


def thirsty(att: Character, thirst: int = 10, hunger: int = 20, drunk: int = 0) -> None:
    conditions(att, hunger, thirst, drunk)


def wellspring(att: Character, drained_all: bool = True, deep: bool = False) -> None:
    """... a wellspring, with a deep well of ki if asked, spent or nearly so."""

    _skill(att, Skill.WELLSPRING, 50)
    if deep:
        att.baseki = 1000000000
        att.restore_vitals(False)
    if drained_all:
        kit.drained(att)
    else:
        att.lose_ki(1, 0)


def bread(att: Character, food: int = 10, flags: list[ExtraFlag] | None = None, poison: int = 0,
          type_: ItemType = ItemType.FOOD, weight: int = 2) -> Object:  # fmt: skip
    """eat: food, so nourishing."""
    values = [(0, food), (1, 10), (2, 5), (3, poison), (6, 10)]
    return carry(att, made(name="bread", type=type_, weight=weight, values=values, flags=list(flags or [])))


def wearable(att: Character, name: str, wear: WearFlag, flags: list[ExtraFlag] | None = None,
             level: int = 0, type_: ItemType | None = None) -> Object:  # fmt: skip
    """wear: something that goes there."""
    g = att.world

    obj = make(g, made(name=name, type=type_, flags=list(flags or []), wear=[wear]))
    obj.level = level
    att.inventory.add(obj)
    return obj


_WARDROBE = (WearFlag.FINGER, WearFlag.NECK, WearFlag.BODY, WearFlag.HEAD, WearFlag.LEGS, WearFlag.FEET,
             WearFlag.HANDS, WearFlag.ARMS, WearFlag.SHIELD, WearFlag.ABOUT, WearFlag.WAIST, WearFlag.WRIST,
             WearFlag.HOLD, WearFlag.PACK, WearFlag.EAR, WearFlag.SH, WearFlag.EYE)  # fmt: skip


def wardrobe(att: Character) -> None:
    """... one of everything."""
    for wear in _WARDROBE:
        wearable(att, "garment", wear)


# ---- misc ----------------------------------------------------------------------------------------------------------


def musician(att: Character, skill: int = 100, ocarina: obj_vnum = obj_vnum(8807)) -> None:
    """... knowing mystic music this well, carrying an ocarina of this vnum unless it's 0."""
    _skill(att, Skill.MYSTIC_MUSIC, skill)
    if ocarina.value != 0:
        kit.carries_as(att, ocarina, "ocarina")


def playing(att: Character, song: Song) -> None:
    """... playing this song, a verse of which the pulse plays before the command."""
    g = att.world
    att.song = song
    _game("handle_songs")(g)


def limbs_hurt(victim: Character, right_arm: int = 95) -> None:
    """... the victim hurt in every limb, the right arm (whose state the left leg goes by) as asked."""
    victim.set_limb(Limb.RIGHT_ARM, right_arm)
    victim.set_limb(Limb.LEFT_ARM, 50)
    victim.set_limb(Limb.RIGHT_LEG, 95)
    victim.set_limb(Limb.LEFT_LEG, 95)


def token(att: Character, stat: Apply = Apply.STRENGTH, flag: ExtraFlag | None = ExtraFlag.TOKEN) -> Object:
    """... a token of this stat, flagged as asked."""

    obj = kit.holding(att, "token")
    if flag is not None:
        set_flag(obj, flag, True)
    obj.set_affect(0, stat, 3)
    return obj


def ring(att: Character, slots: list[ExtraFlag], stats: list[Apply] | None = None) -> Object:
    """... a ring with slots so, and its affects at these locations."""

    obj = kit.holding(att, "ring")
    obj.wear_flags = obj.wear_flags.with_flag(WearFlag.FINGER, True)
    for slot in slots:
        set_flag(obj, slot, True)
    for i, stat in enumerate(stats or []):
        obj.set_affect(i, stat, 1)
    return obj


def seated(att: Character) -> None:
    """... sitting on the chest."""

    assert cast.chest is not None
    att.sits = cast.chest
    cast.chest.sitting = att


def spirited(ch: Character, ki: int) -> None:
    """... with this much more ki than usual."""

    ch.baseki = ki
    ch.restore_vitals(False)


def named(att: Character, name: str) -> None:
    """... called this (the C++'s char_set_pc_name())."""
    att.name = name


def silk(att: Character, vnum: obj_vnum = obj_vnum(16703), forged: bool = False) -> Object:
    """... a bundle of silk of this vnum."""
    g = att.world

    obj = g.read_object(vnum)
    assert obj is not None
    if forged:
        set_flag(obj, ExtraFlag.FORGED, True)
    att.inventory.add(obj)
    return obj


def angler(att: Character, bait: int = 5, fresh: bool = True,
           planet: RoomFlag | None = RoomFlag.EARTH) -> Object:  # fmt: skip
    """... fishing at the arena, of this water, with a pole baited so."""
    g = att.world
    from dbat.harness.scene_kit import room_set_flag

    room_set_flag(g, ARENA, RoomFlag.FISHING, True)
    if fresh:
        room_set_flag(g, ARENA, RoomFlag.FISHFRESH, True)
    if planet is not None:
        room_set_flag(g, ARENA, planet, True)
    pole = kit.wearing(att, "pole", WearSlot.OFFHAND, ItemType.FISHING_POLE)
    pole.value[VAL_FISHPOLE_BAIT] = bait
    kit.stock(g, [obj_vnum(v) for v in range(1000, 1016)])
    return pole


def fishing(att: Character, state: FishState, distance: int, accuracy: int = 50) -> None:
    """... cast already, the fish so, and a pulse of fishing played."""
    g = att.world
    from dbat.consts import PlayerFlag

    set_flag(att, PlayerFlag.FISHING, True)
    att.fishstate = state
    att.accuracy_mod = distance
    att.accuracy = accuracy
    _game("fish_update")(g)


def runic(att: Character, ink: int = 24, skill: int = 100) -> None:
    """... a runic writer with a brush and a bottle of this much ink."""
    _skill(att, Skill.RUNIC, skill)
    kit.carries_as(att, obj_vnum(3427), "brush")
    if ink >= 0:
        kit.holding_as(att, "bottle", obj_vnum(3424)).value[VAL_OTHER_INK] = ink


_COOK_STOCK = tuple(range(1220, 1238))


def cook(att: Character, ingredients: list[obj_vnum], stove: bool = False, skill: int = 100) -> None:
    """... a cook by a campfire, or a stove, with the ingredients of these vnums and the meals in stock."""
    g = att.world
    from dbat.harness.legacy_api import obj_to_room

    _skill(att, Skill.COOKING, skill)
    if stove:
        fire = _obj(g, 70)
        kit.renumber(fire, obj_vnum(19093))
        obj_to_room(fire, ARENA)
    else:
        kit.thing_here(g, "campfire", ItemType.CAMPFIRE)
    for vnum in ingredients:
        kit.carries_as(att, vnum, "ingredient")
    kit.stock(g, [obj_vnum(v) for v in _COOK_STOCK])


def ruby_ready(att: Character, hot: bool = False) -> None:
    """... dressed as a demon, at a lava flow, with a blood ruby."""
    g = att.world
    from dbat.harness.legacy_api import room_set_geffect

    att.race = Race.DEMON
    _skill(att, Skill.FIGHTING_ARTS, 100)
    room_set_geffect(g, ARENA, 3)
    ruby = kit.holding_as(att, "ruby", obj_vnum(6600))
    if hot:
        set_flag(ruby, ExtraFlag.HOT, True)


def tsuna(att: Character, style: int = 100) -> None:
    g = att.world

    att.sensei = Sensei.TSUNA
    _skill(att, Skill.FIGHTING_ARTS, style)
    r = g.room(ARENA)
    if r is not None:
        r.sector_type = Sector.SHALLOWS
    kit.stock(g, [obj_vnum(19056), obj_vnum(19057), obj_vnum(19058)])


def at_sea(att: Character, where: room_vnum = room_vnum(4600)) -> None:
    _skill(att, Skill.WARP_POOL, 100)
    kit.moved(att, where)


def ashes(att: Character) -> None:
    att.race = Race.DEMON
    att.aff_abils.intel = 100
    spirited(att, 10000000)
    kit.holding_as(att, "ash", obj_vnum(1305))


# ---- movement (act.movement.cpp's) ---------------------------------------------------------------------------------


def door_south(g: GameWorld, flags: ExitFlag, keyword: str = "door", key: int = -1,
               back: bool = True) -> Exit:  # fmt: skip
    """... the way south, to room 300, a door of these flags (and the way back too), named so, opened by this
    key."""
    from dbat.harness.legacy_api import room_get_dir_option, room_set_dir_option

    exit_ = room_get_dir_option(g, ARENA, Direction.SOUTH)
    assert exit_ is not None
    exit_.exit_info = flags
    exit_.keyword = keyword
    exit_.key = vnum_or_none(obj_vnum, key)
    if back:
        other = Exit()
        other.to_room = g.at(ARENA)
        other.exit_info = flags
        other.keyword = "gate"
        room_set_dir_option(g, room_vnum(300), Direction.NORTH, other)
    return exit_


def room_to(g: GameWorld, dir_: Direction, to: room_vnum, sect: Sector | None = None) -> Room | None:
    """... a room this way, of its own, stocked if it isn't there."""

    kit.room_stock(g, to)
    kit.exit_to(g, dir_, to)
    r = g.room(to)
    if sect is not None and r is not None:
        r.sector_type = sect
    return r


def orbiting(att: Character, above: room_vnum, landings: list[int]) -> None:
    """... above the planet whose orbit is that room (moved() puts its landing rooms on it), the rooms named stocked."""
    g = att.world
    for landing in landings:
        kit.room_stock(g, room_vnum(landing))
    kit.moved(att, above)


def asleep(ch: Character) -> None:
    ch.position = Position.SLEEPING


def carrying(att: Character, victim: Character) -> None:
    asleep(victim)
    _game("char_set_carrying")(att, victim)
    _game("char_set_carried_by")(victim, att)


def dragging(att: Character, victim: Character) -> None:

    att.drag = victim
    victim.dragged = att


def thing_named(g: GameWorld, name: str, type_: ItemType, values: list[tuple[int, int]] | None = None,
                vnum: obj_vnum = obj_vnum(70)) -> Object:  # fmt: skip
    obj = kit.thing_here(g, name, type_, values)
    if vnum != obj_vnum(70):
        kit.renumber(obj, vnum)
    return obj


def _movement_seated_on(ch: Character, type_: ItemType, position: Position = Position.SITTING,
                        name: str = "seat") -> Object:  # fmt: skip
    """... sitting on a seat of this type."""
    g = ch.world

    seat = thing_named(g, name, type_)
    ch.sits = seat
    seat.sitting = ch
    ch.position = position
    return seat


def focused(ch: Character, focus: int = 50) -> None:
    _skill(ch, Skill.FOCUS, focus)


def flying(ch: Character, altitude: int = 1) -> None:

    set_flag(ch, AffFlag.FLYING, True)
    ch.altitude = altitude


def picker(att: Character, skill: int = 100) -> None:
    _skill(att, Skill.OPEN_LOCK, skill)
    kit.carries_as(att, obj_vnum(18), "kit")


def keyed(att: Character, key: obj_vnum) -> None:
    """... carrying the key of this vnum."""
    kit.carries_as(att, key, "key")


def ship_at(att: Character, vnum: obj_vnum, aboard: bool, in_space: bool = False, closed: bool = True,
            locked: bool = False) -> None:  # fmt: skip
    """... a ship of this vnum by the arena (in space if asked), with a hatch inside it in room 81, closed and locked
    as asked; att aboard by the hatch, or by the ship."""
    g = att.world
    from dbat.harness.legacy_api import obj_to_room
    from dbat.harness.scene_kit import room_set_flag

    flags = (kit.cont_value(ContainerFlag.CLOSEABLE) | (kit.cont_value(ContainerFlag.CLOSED) if closed else 0)
             | (kit.cont_value(ContainerFlag.LOCKED) if locked else 0))  # fmt: skip
    kit.room_stock(g, room_vnum(81))
    thing_named(
        g, "ship", ItemType.VEHICLE, [(VAL_PORTAL_DEST, 81), (VAL_CONTAINER_FLAGS, flags), (VAL_KEY_KEYCODE, 1)], vnum
    )
    hatch = _obj(g, 70)
    hatch.name = "hatch"
    hatch.type_flag = ItemType.HATCH
    hatch.value[VAL_HATCH_DEST] = vnum.value
    hatch.value[VAL_HATCH_FLAGS] = flags
    hatch.value[VAL_KEY_KEYCODE] = 1
    if vnum.value > 19199:  # a ship's hatch is numbered as ships are
        kit.renumber(hatch, obj_vnum(vnum.value + 1))
    obj_to_room(hatch, room_vnum(81))
    if in_space:
        room_set_flag(g, ARENA, RoomFlag.SPACE, True)
    if aboard:
        kit.moved(att, room_vnum(81))


def limbs(ch: Character, ra: int, la: int, rl: int, ll: int) -> None:
    ch.set_limb(Limb.RIGHT_ARM, ra)
    ch.set_limb(Limb.LEFT_ARM, la)
    ch.set_limb(Limb.RIGHT_LEG, rl)
    ch.set_limb(Limb.LEFT_LEG, ll)


# ---- social (act.social.cpp's) -------------------------------------------------------------------------------------


def nod(g: GameWorld) -> SocialMessages:
    return g.soc_mess_list[0]


def bodily(g: GameWorld) -> None:
    """... nod made into a social of body parts too."""
    nod(g).char_body_found = "You nod at $N's $t."
    nod(g).others_body_found = "$n nods at $N's $t."
    nod(g).vict_body_found = "$n nods at your $t."


_WITHOUT = ("char_auto", "not_found", "char_obj_found", "char_found", "others_auto")


def without(g: GameWorld, text: str) -> None:
    """... nod with this message gone."""
    from dbat.harness.scenes import SceneError

    if text not in _WITHOUT:
        raise SceneError(f"without(): no such message: {text}")
    setattr(nod(g), text, None)


def sexes(att: Character, victim: Character, a: Sex, v: Sex) -> None:
    att.sex = a
    victim.sex = v


# ---- wizard --------------------------------------------------------------------------------------------------------

NEWS = ("#1 First news\nThe first.\nThe first.\nTHE FIRST.\nAnd more.\n#2 Second news\nThe second.\n#x Broken\n"
        "Nothing.\n#3 Third\nThe third.\n")  # fmt: skip


def imm(att: Character, level: AdminLevel = AdminLevel.IMPLEMENTOR) -> None:
    """... an immortal of this level, with the powers it brings."""

    att.set_admin_level(level)


def news_file(g: GameWorld, text: str) -> None:
    """... with this as the news file (in the database, where the game reads it)."""
    from dbat.storage.text import save_page

    assert save_page(g, "news", text)


def lockout_file(g: GameWorld, names: list[str], count: int = 0) -> None:
    """... with a lockout file of these names, or of count made up ones, or none (in the database)."""
    from dbat.storage.players import write_lockout

    if not names and count < 0:
        g.world_store.replace("lockout", [])
        return
    assert write_lockout(g, [*names, *(f"Locked{i}" for i in range(count))])


def account_named(ch: Character, user: str, playing: bool = True) -> None:
    """... with a user file for this account name, which ch plays unless asked."""
    d = ch.desc
    assert d is not None
    d.account.user = user
    d.save_account()
    if not playing:
        d.account.user = ""


def one_of_a_kind(att: Character) -> Object:
    """... carrying something one of a kind, with no prototype."""
    g = att.world

    obj = g.create_object()
    obj.item_number = None
    obj.location = NOWHERE
    obj.name = "head"
    obj.short_description = "a bloody head"
    obj.type_flag = ItemType.OTHER
    obj.wear_flags = obj.wear_flags.with_flag(WearFlag.TAKE, True)
    obj.add_unique_id()
    att.inventory.add(obj)
    return obj


def typed(att: Character, type_: ItemType) -> Object:
    """... a thing here of this type, for stat to show."""
    obj = kit.holding(att, "thing", type_)
    for i in range(12):
        obj.value[i] = 0 if i in (6, 7, 8) else 1
    return obj


def _wizard_seated_on(ch: Character, seat: Object) -> None:

    ch.sits = seat
    seat.sitting = ch


def the_dummy(g: GameWorld) -> Character | None:
    return _dummy_here(g)


def flag_zone(g: GameWorld, room: room_vnum, flag: ZoneFlag) -> None:

    r = g.room(room)
    zone = r.zone if r is not None else None
    assert zone is not None
    zone.zone_flags = zone.zone_flags.with_flag(flag, True)


def key_exit(g: GameWorld, key: int) -> None:
    from dbat.harness.legacy_api import room_get_dir_option

    kit.exit_to(g, Direction.NORTH, room_vnum(300))
    exit_ = room_get_dir_option(g, ARENA, Direction.NORTH)
    assert exit_ is not None
    exit_.key = vnum_or_none(obj_vnum, key)
    exit_.keyword = "door"


# ---- the registries ------------------------------------------------------------------------------------------------

# ---- login (test_login's journeys) ---------------------------------------------------------------------------------


def _account_file(rpp: int, slots: int, first: str = "Empty", level: int = 1, customfile: int = 1) -> None:
    """An account already made, before connecting: Tester, with its password, these RPP and slots, and its first
    character if named; a staff account (level 1) with its customs file, unless said."""
    os.makedirs("user/P-T", exist_ok=True)
    with open("user/P-T/tester.usr", "w", encoding="utf-8", newline="") as fl:
        fl.write(
            f"Tester\ntester<AT>example.com\nPa55word1\n{slots}\n{rpp}\n{first}\nEmpty\nEmpty\nEmpty\nEmpty\n"
            f"{level}\n{customfile}\n0\n"
        )


def rich_account(g: GameWorld) -> None:
    _account_file(40, 3)


def full_account(g: GameWorld) -> None:
    _account_file(40, 5)


def four_slot_account(g: GameWorld) -> None:
    _account_file(5, 4)


def deleted_in_slot(g: GameWorld) -> None:
    """The account's first slot holds Gonechar, whose player file is marked deleted (as one deleted with the fast wipe
    off leaves it)."""
    from dbat.consts import PlayerFlag
    from dbat.entities.character import PlayerSpecials
    from dbat.entities.characters import clear_char
    from dbat.storage.players import save_index, save_player
    from dbat.systems.player_index import create_entry

    pc = Character(g)
    clear_char(pc)
    pc.player_specials = PlayerSpecials()
    pc.name = "Gonechar"
    pc.race = Race.HUMAN
    pc.sensei = Sensei.ROSHI
    pc.pfilepos = create_entry(g, pc.name)
    pc.init_new_player()
    set_flag(pc, PlayerFlag.DELETED, True)
    save_player(pc)
    save_index(g)
    pc.free()
    _account_file(40, 3, "Gonechar")


def mortal_account(g: GameWorld) -> None:
    """(Python's own) An account of no staff level, as the wizlock refuses."""
    _account_file(40, 3, level=0)


def account_without_customs(g: GameWorld) -> None:
    """(Python's own) An account that has no customs file yet, as entering the game makes."""
    _account_file(40, 3, customfile=0)


def missing_in_slot(g: GameWorld) -> None:
    """(Python's own) The account's first slot holds Ghostchar, who has no player file."""
    _account_file(40, 3, "Ghostchar")


def locked_out_testchar(g: GameWorld) -> None:
    """(Python's own) Testchar is in the lockout list (for rule violations)."""
    from dbat.storage.players import write_lockout

    assert write_lockout(g, ["Testchar"])


def other_account_with_testchar(g: GameWorld) -> None:
    """(Python's own) A second account, Other (password Pa55word1), whose first slot is Testchar, as Tester's will be:
    two accounts can then play the same character."""
    from dbat.storage.paths import PlayerFile, player_file

    path = player_file(PlayerFile.ACCOUNT, "Other")
    assert path is not None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fl:
        fl.write("Other\nother<AT>example.com\nPa55word1\n3\n40\nTestchar\nEmpty\nEmpty\nEmpty\nEmpty\n1\n1\n0\n")


def second_player(g: GameWorld) -> None:
    """(Python's own) A second account, Other (password Pa55word1), with a character ready to play in its first slot:
    Otherchar, a human of Roshi's."""
    from dbat.entities.character import PlayerSpecials
    from dbat.entities.characters import clear_char
    from dbat.storage.paths import PlayerFile, player_file
    from dbat.storage.players import save_index, save_player
    from dbat.systems.player_index import create_entry

    pc = Character(g)
    clear_char(pc)
    pc.player_specials = PlayerSpecials()
    pc.name = "Otherchar"
    pc.race = Race.HUMAN
    pc.sensei = Sensei.ROSHI
    pc.pfilepos = create_entry(g, pc.name)
    pc.init_new_player()
    save_player(pc)
    save_index(g)
    pc.free()
    path = player_file(PlayerFile.ACCOUNT, "Other")
    assert path is not None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fl:
        fl.write("Other\nother<AT>example.com\nPa55word1\n3\n40\nOtherchar\nEmpty\nEmpty\nEmpty\nEmpty\n1\n1\n0\n")


def pulled_into_void(ch: Character) -> None:
    """(Python's own) Ch idled into the void, as _check_idling() pulls a player there: in room 1, its room kept."""
    from dbat.harness.legacy_api import char_to_room

    ch.was_in_room = ch.location
    ch.leave()
    char_to_room(ch, room_vnum(1))


def snoops(ch: Character, name: str) -> None:
    """(Python's own) Ch's connection snoops the connection of the player called name, as snoop sets them."""
    d = ch.desc
    assert d is not None
    victim = next(k for k in ch.world.each_connection() if k.character is not None and k.character.name == name)
    d.snooping = victim
    victim.snoop_by = d


def _ban(g: GameWorld, kind: Ban) -> None:
    from dbat.structs import BanEntry

    g.ban_list.insert(0, BanEntry(site="127.0.0.1", type=kind))


def new_banned_address(g: GameWorld) -> None:
    """(Python's own) The clients' address may make no new characters."""
    _ban(g, Ban.NEW)


def select_banned_address(g: GameWorld) -> None:
    """(Python's own) Only characters cleared for it (SITEOK) may log in from the clients' address."""
    _ban(g, Ban.SELECT)


def mail_waiting(ch: Character) -> None:
    """(Python's own) A letter waits for ch."""
    from dbat.structs import MailLetter

    g = ch.world
    g.mail.append(MailLetter(to=ch.idnum, from_=ch.idnum, time=g.now(), text="A letter.\n"))


def interest_owed(ch: Character) -> None:
    """(Python's own) Ch has money in the bank and two days' interest due."""
    ch.bank_gold = 100000
    ch.lastint = 1
    ch.world.LASTINTEREST = 1 + 2 * 86400


def vitals_percent(ch: Character, which: str, percent: int) -> None:
    """(Python's own) For the prompt's bands: ch's charge, barrier, ki, stamina or health set to percent of its most
    (the charge and barrier rounded up, so they reach the band)."""
    import math

    f = percent / 100
    if which == "charge":
        ch.charge = math.ceil(ch.maximum_ki() * f)
    elif which == "barrier":
        ch.barrier = math.ceil(ch.maximum_ki() * f)
    elif which == "ki":
        ch.set_current_ki_percent(f)
    elif which == "stamina":
        ch.stamina = f  # the share itself, unclamped, as the scenes were written when the setter did nothing
    elif which == "health":
        ch.set_current_health_percent(f)
    else:
        raise ValueError(which)


def combo_asks(ch: Character, strike: str) -> None:
    """(Python's own) The strike ch's combo asks for next, by AttackKind's name ("" for none)."""
    from dbat.combat.kinds import AttackKind

    ch.combo = AttackKind[strike.upper()] if strike else None


def playing_song(ch: Character) -> None:
    """(Python's own) Ch plays the song of safety."""
    from dbat.consts.songs import Song

    ch.song = Song.SAFETY


def points_method_2(g: GameWorld) -> None:
    """Base stats set by points (creation methods 2 and 3), with rerolling or not."""

    g.config_info.creation.method = CreationMethod.METHOD_2
    g.config_info.play.reroll_player = True


def points_method_2_no_reroll(g: GameWorld) -> None:

    g.config_info.creation.method = CreationMethod.METHOD_2
    g.config_info.play.reroll_player = False


def points_method_3(g: GameWorld) -> None:

    g.config_info.creation.method = CreationMethod.METHOD_3


def reroll_method_1(g: GameWorld) -> None:

    g.config_info.creation.method = CreationMethod.METHOD_1
    g.config_info.play.reroll_player = True


def one_player_game(g: GameWorld) -> None:
    """For the network journeys: a game with room for one."""
    g.config_info.operation.max_playing = 1


def banned_address(g: GameWorld) -> None:
    """For the network journeys: a game that bans the clients' address."""
    from dbat.structs import BanEntry

    ban = BanEntry(site="127.0.0.1", type=Ban.ALL)
    g.ban_list.insert(0, ban)


_PARTS: dict[str, dict[str, Callable[..., Any]]] = {
    "comm": {"accounts": accounts, "board_here": board_here, "held": held, "languages_off": languages_off,
             "listeners": listeners, "party": party, "prefers": prefers, "speaks": speaks, "thing": thing},
    "informative": {"clear_host": clear_host},
    "login": {"rich_account": rich_account, "full_account": full_account, "four_slot_account": four_slot_account,
              "deleted_in_slot": deleted_in_slot, "points_method_2": points_method_2,
              "points_method_2_no_reroll": points_method_2_no_reroll, "points_method_3": points_method_3,
              "reroll_method_1": reroll_method_1, "one_player_game": one_player_game, "banned_address": banned_address,
              "mortal_account": mortal_account, "account_without_customs": account_without_customs,
              "missing_in_slot": missing_in_slot, "locked_out_testchar": locked_out_testchar,
              "new_banned_address": new_banned_address, "select_banned_address": select_banned_address,
              "mail_waiting": mail_waiting, "interest_owed": interest_owed, "vitals_percent": vitals_percent,
              "combo_asks": combo_asks, "playing_song": playing_song,
              "other_account_with_testchar": other_account_with_testchar, "second_player": second_player,
              "snoops": snoops, "pulled_into_void": pulled_into_void},
    "items": {"appraiser": appraiser, "armless": armless, "auction": auction, "bag": bag, "bare": bare,
              "beacon": beacon, "bidder": bidder, "bread": bread, "calls": calls, "campfire": campfire,
              "capsule": capsule, "carry": carry, "conditions": conditions, "dummy": dummy, "flask": flask,
              "furniture": furniture, "here": here, "house": house, "inside": inside, "lot": lot, "lots": lots,
              "make": make, "named_proto": named_proto, "parts": parts, "pebbles": pebbles, "ripe": ripe,
              "rock": rock, "sheath": sheath, "ship": ship, "sites": sites, "stuffed": stuffed, "swept": swept,
              "thirsty": thirsty, "toolkit": toolkit, "truffle": truffle, "unarmed": unarmed, "wardrobe": wardrobe,
              "wearable": wearable, "wellspring": wellspring, "worn": worn, "zenni_here": zenni_here},
    "misc": {"angler": angler, "ashes": ashes, "at_sea": at_sea, "cook": cook, "fishing": fishing,
             "limbs_hurt": limbs_hurt, "musician": musician, "named": named, "playing": playing, "ring": ring,
             "ruby_ready": ruby_ready, "runic": runic, "seated": seated, "silk": silk, "spirited": spirited,
             "token": token, "tsuna": tsuna},
    "movement": {"asleep": asleep, "carrying": carrying, "door_south": door_south, "dragging": dragging,
                 "flying": flying, "focused": focused, "keyed": keyed, "limbs": limbs, "orbiting": orbiting,
                 "picker": picker, "room_to": room_to, "seated_on": _movement_seated_on, "ship_at": ship_at,
                 "thing_named": thing_named},
    "social": {"nod": nod, "bodily": bodily, "without": without, "sexes": sexes},
    "wizard": {"account": account_named, "flag_zone": flag_zone, "imm": imm, "key_exit": key_exit,
               "lockout_file": lockout_file, "news_file": news_file, "one_of_a_kind": one_of_a_kind,
               "the_dummy": the_dummy, "seated_on": _wizard_seated_on, "typed": typed},
}  # fmt: skip

_CONSTANTS: dict[str, dict[str, Any]] = {"wizard": {"NEWS": NEWS}}


def helper(part: str, name: str) -> Callable[..., Any]:
    return _PARTS[part][name]


def constant(part: str, name: str) -> Any:
    return _CONSTANTS.get(part, {}).get(name)


# ---- olc.grid's setups (test_olc), each given the builder ----


def zone_3(ch: Character) -> None:
    from dbat.vnum import zone_vnum

    ch.olc_zone = zone_vnum(3)


def zone_4(ch: Character) -> None:
    from dbat.vnum import zone_vnum

    ch.olc_zone = zone_vnum(4)


def ten_players(ch: Character) -> None:
    """Ten more players, Guesta to Guestj, to fill a house's guest list"""
    g = ch.world
    from dbat.systems.player_index import create_entry

    for i, last in enumerate("abcdefghij"):
        pos = create_entry(g, f"Guest{last}")
        g.player_table[pos].id = 5000 + i


def rich(ch: Character) -> None:
    """With RPP and zenni to spend"""

    ch.rp = 400
    ch.gold = 100000


def droid_only(ch: Character) -> None:
    """A mortal holding the remodeling droid"""
    g = ch.world
    from dbat.vnum import obj_vnum

    ch.inventory.add(g.read_object(obj_vnum(19094)))


def remodelable(ch: Character) -> None:
    """In a room that can be remodeled"""
    g = ch.world
    from dbat.consts import RoomFlag
    from dbat.harness.scene_kit import room_set_flag

    room_set_flag(g, ch.location.vnum, RoomFlag.CANREMODEL, True)


def with_droid(ch: Character) -> None:
    droid_only(ch)
    remodelable(ch)


def full_of_houses(ch: Character) -> None:
    """The house list full (MAX_HOUSES of them), of houses in rooms that aren't there"""
    g = ch.world
    from dbat.consts import MAX_HOUSES
    from dbat.structs import House
    from dbat.vnum import room_vnum

    while len(g.houses) < MAX_HOUSES:
        g.houses.append(House(vnum=room_vnum(90000 + len(g.houses))))


def no_autosave(ch: Character) -> None:
    """OLC saves to memory only"""
    ch.world.config_info.operation.auto_save_olc = False


def board_by(ch: Character) -> None:
    """A message board where the builder stands"""
    from dbat.harness.legacy_api import obj_to_room

    obj = _obj(ch.world, 70)
    obj.name = "board"
    obj.type_flag = ItemType.BOARD
    obj_to_room(obj, ch.location.vnum)


_PARTS["olc"] = {"board_by": board_by, "droid_only": droid_only, "full_of_houses": full_of_houses,
                 "no_autosave": no_autosave,
                 "remodelable": remodelable, "rich": rich, "ten_players": ten_players, "with_droid": with_droid,
                 "zone_3": zone_3, "zone_4": zone_4}  # fmt: skip


def _loop_parts() -> dict[str, Callable[..., Any]]:
    from dbat.harness.scene_loop import PARTS

    return dict(PARTS)


_PARTS["loop"] = _loop_parts()


def _sweep_parts() -> dict[str, Callable[..., Any]]:
    from dbat.harness.scene_sweep import PARTS

    return dict(PARTS)


_PARTS["sweep"] = _sweep_parts()
