"""Each scene file's own helpers, as libs/dbat/tests/scenes_PART.cpp has them: scoped to that file (two files have a
helper of the same name, `seated_on`, and `account` is the wizard file's). Defaults are the C++'s.

A game function the port may not have yet is called through _game(), so that it raises NotImplementedError (the case
is pending) until it is ported."""

from __future__ import annotations

import contextlib
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from dbat.consts import (
    ADMLVL_IMPL,
    APPLY_STR,
    CLASS_TSUNA,
    DRUNK,
    HUNGER,
    ITEM_CAMPFIRE,
    ITEM_CONTAINER,
    ITEM_DRINKCON,
    ITEM_FISHPOLE,
    ITEM_FOOD,
    ITEM_HATCH,
    ITEM_OTHER,
    ITEM_VEHICLE,
    LIQ_WATER,
    NORTH,
    POS_SITTING,
    POS_SLEEPING,
    RACE_DEMON,
    RACE_TRUFFLE,
    SCMD_BREW,
    SECT_FIELD,
    SECT_WATER_SWIM,
    SKILL_APPRAISE,
    SKILL_BUILD,
    SKILL_COOKING,
    SKILL_FOCUS,
    SKILL_LISTEN,
    SKILL_MYSTICMUSIC,
    SKILL_OPEN_LOCK,
    SKILL_RUNIC,
    SKILL_STYLE,
    SKILL_SURVIVAL,
    SKILL_WARP,
    SKILL_WELLSPRING,
    SOUTH,
    THIRST,
    VAL_ALL_HEALTH,
    VAL_CONTAINER_FLAGS,
    VAL_HATCH_DEST,
    VAL_HATCH_FLAGS,
    VAL_KEY_KEYCODE,
    VAL_MATURITY,
    VAL_MAXMATURE,
    VAL_PORTAL_DEST,
    VAL_SOILQ,
    WEAR_WIELD1,
    WEAR_WIELD2,
    aff_flag,
    container_flag,
    exit_flag,
    extra_flag,
    mob_flag,
    pref_flag,
    room_flag,
    wear_flag,
    zone_flag,
)
from dbat.flag_set import flag_set
from dbat.harness import scene_kit as kit
from dbat.harness.scene_kit import ARENA, cast
from dbat.structs import GameWorld, char_data, descriptor_data, obj_data, room_data, room_direction_data, social_messg
from dbat.vnum import obj_vnum, room_vnum, vnum_or_none

__all__ = ["constant", "helper"]


def _game(name: str) -> Callable[..., Any]:
    from dbat.harness.scene_bindings import game_index

    fn = game_index().get(name)
    if fn is None:
        raise NotImplementedError(f"the game's {name}(): P5")
    return fn


def _obj(g: GameWorld, vnum: int) -> obj_data:
    from dbat.entities.objects import read_object

    obj = read_object(g, obj_vnum(vnum))
    assert obj is not None
    return obj


def _skill(ch: char_data, skill: int, v: int) -> None:
    from dbat.entities.character_utils import char_set_skills_base

    char_set_skills_base(ch, skill, v)


# ---- comm (act.comm.cpp's) -----------------------------------------------------------------------------------------


def languages_off(g: GameWorld) -> None:
    g.config_info.play.enable_languages = False


def speaks(ch: char_data, language: int, skill: int = 50) -> None:
    """... speaking a language, known this well."""
    from dbat.entities.character_utils import char_set_speaking

    _skill(ch, language, skill)
    char_set_speaking(ch, language)


def prefers(g: GameWorld, ch: char_data, flag: pref_flag) -> None:
    from dbat.entities.character_utils import char_prf_set

    char_prf_set(g, ch, flag, True)


def _account(ch: char_data, user: str) -> None:
    """... known by this account name."""
    if ch.desc is not None:
        ch.desc.acct.user = user


def accounts(att: char_data, victim: char_data) -> None:
    """... the victim known as Namek, and the helper as Help."""
    _account(att, "Me")
    _account(victim, "Namek")
    assert cast.helper is not None
    _account(cast.helper, "Helper")


def party(g: GameWorld, att: char_data, victim: char_data, asleep: bool = False) -> None:
    """... leading a group of the victim and the helper, with one of them asleep if asked."""
    assert cast.helper is not None
    kit.group(g, att, victim)
    kit.group(g, att, cast.helper)
    if asleep:
        cast.helper.position = POS_SLEEPING


def listeners(victim: char_data, skill: int) -> None:
    """... with the victim and helper listening in, this well."""
    assert cast.helper is not None
    _skill(victim, SKILL_LISTEN, skill)
    _skill(cast.helper, SKILL_LISTEN, skill)


def thing(g: GameWorld, ch: char_data, name: str, type_: int) -> obj_data:
    from dbat.entities.relocate import obj_to_char

    obj = _obj(g, 70)
    obj.name = name
    obj.type_flag = type_
    obj_to_char(g, obj, ch)
    return obj


def held(g: GameWorld, ch: char_data, name: str, type_: int) -> obj_data:
    from dbat.entities.relocate import equip_char

    obj = _obj(g, 70)
    obj.name = name
    obj.type_flag = type_
    equip_char(g, ch, obj, WEAR_WIELD2)
    return obj


def board_here(g: GameWorld) -> None:
    from dbat.consts import ITEM_BOARD
    from dbat.entities.relocate import obj_to_room

    obj = _obj(g, 70)
    obj.name = "board"
    obj.type_flag = ITEM_BOARD
    obj_to_room(g, obj, ARENA)


# ---- informative ---------------------------------------------------------------------------------------------------


def clear_host(d: descriptor_data) -> None:
    """Empties a connection's host."""
    d.host = ""


# ---- items (act.item.cpp's) ----------------------------------------------------------------------------------------


@dataclass(slots=True)
class made:
    """item70 made into something else."""

    name: str = "pebble"
    vnum: obj_vnum = field(default_factory=lambda: obj_vnum(70))
    type: int = -1
    weight: int = 1
    values: list[tuple[int, int]] = field(default_factory=list[tuple[int, int]])
    flags: list[extra_flag] = field(default_factory=list[extra_flag])  # extra flags
    wear: list[wear_flag] = field(default_factory=list[wear_flag])  # wear flags


def make(g: GameWorld, m: made) -> obj_data:
    from dbat.entities.object_utils import obj_extra_set

    obj = _obj(g, 70)
    if m.vnum != obj_vnum(70):
        kit.renumber(g, obj, m.vnum)
    obj.name = m.name
    obj.weight = m.weight
    if m.type >= 0:
        obj.type_flag = m.type
    for i, v in m.values:
        obj.value[i] = v
    for flag in m.flags:
        obj_extra_set(obj, flag, True)
    for wflag in m.wear:
        obj.wear_flags.set(wflag, True)
    return obj


def carry(g: GameWorld, ch: char_data, m: made) -> obj_data:
    """... carrying it."""
    from dbat.entities.relocate import obj_to_char

    obj = make(g, m)
    obj_to_char(g, obj, ch)
    return obj


def here(g: GameWorld, m: made, room: room_vnum = ARENA) -> obj_data:
    """... by it, in the arena or the room asked."""
    from dbat.entities.relocate import obj_to_room

    obj = make(g, m)
    obj_to_room(g, obj, room)
    return obj


def inside(g: GameWorld, cont: obj_data, m: made) -> obj_data:
    """... it in that container."""
    from dbat.entities.relocate import obj_to_obj

    obj = make(g, m)
    obj_to_obj(g, obj, cont)
    return obj


def worn(g: GameWorld, ch: char_data, m: made, where: int) -> obj_data:
    """... wearing it there."""
    from dbat.entities.relocate import equip_char

    obj = make(g, m)
    equip_char(g, ch, obj, where)
    return obj


def pebbles(g: GameWorld, ch: char_data, count: int, name: str = "pebble") -> None:
    for _ in range(count):
        carry(g, ch, made(name=name))


def stuffed(g: GameWorld, count: int) -> None:
    """... in a room of so many more things, in a house."""
    from dbat.entities.room_utils import room_set_flag

    room_set_flag(g, ARENA, room_flag.house, True)
    for _ in range(count):
        here(g, made(name="clutter"))


def bare(g: GameWorld, ch: char_data) -> None:
    """... carrying nothing, not even the souls players start with."""
    from dbat.entities.extract import extract_obj
    from dbat.entities.iterate import char_inventory

    for obj in char_inventory(g, ch):
        extract_obj(g, obj)


def swept(g: GameWorld) -> None:
    """... the arena's floor swept of everything."""
    from dbat.entities.extract import extract_obj
    from dbat.entities.iterate import room_contents

    for obj in room_contents(g, ARENA):
        extract_obj(g, obj)


def _dummy_here(g: GameWorld) -> char_data | None:
    from dbat.entities.character_utils import char_is_npc
    from dbat.entities.iterate import room_people
    from dbat.systems.search import isname

    for c in room_people(g, ARENA):
        if char_is_npc(c) and isname("dummy", c.name):
            return c
    return None


def dummy(g: GameWorld) -> char_data | None:
    """... the training dummy, with arms to handle things, which the setup makes do something."""
    from dbat.entities.character_utils import char_mob_set

    c = _dummy_here(g)
    if c is not None:
        char_mob_set(c, mob_flag.larm, True)
        char_mob_set(c, mob_flag.rarm, True)
    return c


def zenni_here(g: GameWorld, amount: int) -> None:
    from dbat.entities.relocate import obj_to_room

    obj_to_room(g, _game("create_money")(g, amount), ARENA)


def armless(ch: char_data) -> None:
    ch.limb_condition[0] = 0
    ch.limb_condition[1] = 0


def unarmed(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.extract import extract_obj
    from dbat.entities.relocate import unequip_char

    if ch.equipment[WEAR_WIELD1] is not None:
        extract_obj(g, unequip_char(g, ch, WEAR_WIELD1))


def conditions(g: GameWorld, ch: char_data, hunger: int, thirst: int, drunk: int = 0) -> None:
    set_ = _game("char_set_conditions")
    set_(g, ch, HUNGER, hunger)
    set_(g, ch, THIRST, thirst)
    set_(g, ch, DRUNK, drunk)
    ch.foodr = 0


_RIPE_STOCK = (1131, 17212, 17213, 17215, 17217, 17219, 17221, 17223, 17225, 17227, 3703)


def ripe(g: GameWorld, att: char_data, skill: int, plant: obj_vnum, soil: int, stocked: bool = True) -> None:
    """garden: a ripe plant of this vnum in soil of this quality, by a gardener of this skill with clippers."""
    p = kit.gardening(g, att, skill, plant)
    assert p is not None
    p.value[VAL_MATURITY] = 6
    p.value[VAL_MAXMATURE] = 6
    p.value[VAL_SOILQ] = soil
    kit.carries_as(g, att, obj_vnum(253)).value[VAL_ALL_HEALTH] = 5
    if stocked:
        kit.stock(g, [obj_vnum(v) for v in _RIPE_STOCK])


def ship(g: GameWorld, att: char_data, controls: obj_vnum, fuel: int, canisters: list[int] | None = None) -> None:
    """refuel: a ship's controls of this vnum, with this much fuel, and canisters of these weights."""
    from dbat.consts import ITEM_CONTROL

    here(g, made(name="controls", vnum=controls, type=ITEM_CONTROL, values=[(2, fuel)]))
    for weight in canisters or []:
        carry(g, att, made(name="canister", vnum=obj_vnum(17290), weight=weight))


def house(g: GameWorld, att: char_data, vnum: obj_vnum, keyed: bool, type_: int = ITEM_VEHICLE) -> obj_data:
    """pack: a house of this vnum, its rooms with something in each, and its key if asked."""
    home = here(g, made(name="house", vnum=vnum, type=type_))
    key = obj_vnum(18800) if vnum == obj_vnum(18802) else obj_vnum(vnum.value - 1)
    for n in range(key.value, key.value + 4):
        room = room_vnum(n)
        kit.room_stock(g, room)
        here(g, made(name="furnishing"), room)
    if keyed:
        carry(g, att, made(name="key", vnum=key))
    return home


def capsule(g: GameWorld, att: char_data, vnum: obj_vnum, rpp: int = 10, sect: int = SECT_FIELD) -> None:
    """deploy: a capsule of this vnum, a place for a house, and the house sites from `first`, `taken` of them
    taken."""
    from dbat.entities.room_utils import room_of

    carry(g, att, made(name="capsule", vnum=vnum))
    _game("char_set_rp")(att, rpp)
    r = room_of(g, ARENA)
    if r is not None:
        r.sector_type = sect


def sites(g: GameWorld, first: room_vnum, step: int, taken: int) -> None:
    for n in range(first.value, first.value + 100, step):
        room = room_vnum(n)
        kit.room_stock(g, room)
        kit.room_stock(g, room_vnum(n + 1))
        kit.stock(g, [obj_vnum(n)])
        if taken > 0:
            here(g, made(name="door", vnum=obj_vnum(18801)), room)
        taken -= 1


def furniture(g: GameWorld, att: char_data, vnum: obj_vnum, flags: list[room_flag] | None = None) -> None:
    """... a furniture capsule of this vnum, in a house unless `where` says otherwise."""
    from dbat.entities.room_utils import room_set_flag

    carry(g, att, made(name="capsule", vnum=vnum))
    for flag in flags if flags is not None else [room_flag.house]:
        room_set_flag(g, ARENA, flag, True)
    kit.stock(g, [obj_vnum(v) for v in (19090, 19091, 19092, 19093, 11)])


def rock(g: GameWorld, ch: char_data, flags: list[extra_flag] | None = None) -> obj_data:
    """auction: selling a rock for this much (said before the line, and the pulses of it played `calls` times)."""
    return carry(g, ch, made(name="rock", flags=list(flags or [])))


def auction(g: GameWorld, ch: char_data, what: str) -> None:
    from dbat.commands.command import acmd

    acmd("do_auction")(g, ch, what, 0, 0)


def calls(g: GameWorld, times: int) -> None:
    for _ in range(times):
        _game("check_auction")(g)


def lot(g: GameWorld, owner: int, bidder: int, bid: int, age: int, m: made | None = None) -> obj_data:
    """bid: something on auction in the auction house, owned and bid on so, put up `age` seconds ago."""
    obj = here(g, m if m is not None else made(name="lot"), room_vnum(80))
    obj.aucter = owner
    obj.curBidder = bidder
    obj.bid = bid
    obj.aucTime = _game("game_now")(g) - age
    return obj


def lots(g: GameWorld, att: char_data, victim: char_data) -> None:
    """... one of every kind the list shows."""
    lot(g, victim.id, -1, 100, 60)
    lot(g, victim.id, att.id, 200, 60)
    lot(g, 99999, victim.id, 300, 90000)
    lot(g, victim.id, -1, 400, 90000)
    here(g, made(name="lot"), room_vnum(80))  # not auctioned
    lot(g, victim.id, att.id, 500, 86400)


def bidder(g: GameWorld, att: char_data, gold: int = 1000) -> None:
    kit.scouter_on(g, att)
    att.gold = gold


def appraiser(g: GameWorld, att: char_data, skill: int = 100) -> None:
    kit.scouter_on(g, att)
    _skill(att, SKILL_APPRAISE, skill)


def toolkit(g: GameWorld, att: char_data, health: int = 100) -> None:
    """build: a toolkit of this health; the chest's parts; a campfire, and a beacon, to make."""
    carry(g, att, made(name="toolkit", vnum=obj_vnum(386), values=[(VAL_ALL_HEALTH, health)]))


def parts(g: GameWorld, att: char_data, build: int = 100) -> None:
    from dbat.entities.relocate import obj_to_char

    obj_to_char(g, _obj(g, 301), att)
    obj_to_char(g, _obj(g, 302), att)
    _skill(att, SKILL_BUILD, build)


def named_proto(g: GameWorld, vnum: obj_vnum, name: str) -> None:
    from dbat.entities.objects import obj_proto_of

    kit.stock(g, [vnum])
    proto = obj_proto_of(g, vnum)
    assert proto is not None
    proto.name = name
    proto.short_description = name


def campfire(g: GameWorld, att: char_data, survival: int = 50) -> None:
    from dbat.entities.relocate import obj_to_char

    named_proto(g, obj_vnum(1611), "campfire")
    _game("assemblyCreate")(g, obj_vnum(1611), SCMD_BREW)
    _game("assemblyAddComponent")(g, obj_vnum(1611), obj_vnum(302), True, False)
    obj_to_char(g, _obj(g, 302), att)
    _skill(att, SKILL_SURVIVAL, survival)


def beacon(g: GameWorld, att: char_data, build: int) -> None:
    from dbat.entities.relocate import obj_to_char

    named_proto(g, obj_vnum(5001), "signal beacon")
    _game("assemblyCreate")(g, obj_vnum(5001), SCMD_BREW)
    _game("assemblyAddComponent")(g, obj_vnum(5001), obj_vnum(301), True, False)
    obj_to_char(g, _obj(g, 301), att)
    _skill(att, SKILL_BUILD, build)


def truffle(g: GameWorld, att: char_data, cost: int, bonuses: int) -> None:
    """... a truffle, the chest worth this much, with bonuses at so many of its places."""
    from dbat.entities.objects import obj_proto_of

    att.race = RACE_TRUFFLE
    proto = obj_proto_of(g, obj_vnum(300))
    assert proto is not None
    proto.cost = cost
    for i in range(bonuses):
        proto.affected[i].location = APPLY_STR
        proto.affected[i].modifier = 1


def bag(g: GameWorld, att: char_data, capacity: int = 100, flags: list[extra_flag] | None = None,
        closed: int = 0) -> obj_data:  # fmt: skip
    """put and get: a bag, of this capacity, flagged so."""
    return carry(g, att, made(name="bag", type=ITEM_CONTAINER, values=[(0, capacity), (1, closed)],
                              flags=list(flags or [])))  # fmt: skip


def sheath(g: GameWorld, att: char_data, holds: int, swords: int) -> obj_data:
    from dbat.entities.relocate import obj_to_char, obj_to_obj

    obj = make(g, made(name="sheath", type=ITEM_CONTAINER, weight=holds, values=[(0, 100)], flags=[extra_flag.sheath]))
    for _ in range(swords):
        obj_to_obj(g, _obj(g, 301), obj)
    obj_to_char(g, obj, att)
    return obj


def flask(g: GameWorld, att: char_data, liquid: int = LIQ_WATER, full: int = 10, capacity: int = 10,
          flags: list[extra_flag] | None = None, poison: int = 0, name: str = "flask") -> obj_data:  # fmt: skip
    """drink: a flask of this liquid, so full of so much."""
    values = [(0, capacity), (1, full), (2, liquid), (3, poison)]
    return carry(g, att, made(name=name, type=ITEM_DRINKCON, weight=12, values=values, flags=list(flags or [])))


def thirsty(g: GameWorld, att: char_data, thirst: int = 10, hunger: int = 20, drunk: int = 0) -> None:
    conditions(g, att, hunger, thirst, drunk)


def wellspring(g: GameWorld, att: char_data, drained_all: bool = True, deep: bool = False) -> None:
    """... a wellspring, with a deep well of ki if asked, spent or nearly so."""
    from dbat.entities.character_utils import decCurKI, restoreVitals

    _skill(att, SKILL_WELLSPRING, 50)
    if deep:
        att.baseki = 1000000000
        restoreVitals(att, False)
    if drained_all:
        kit.drained(g, att)
    else:
        decCurKI(g, att, 1, 0)


def bread(g: GameWorld, att: char_data, food: int = 10, flags: list[extra_flag] | None = None, poison: int = 0,
          type_: int = ITEM_FOOD, weight: int = 2) -> obj_data:  # fmt: skip
    """eat: food, so nourishing."""
    values = [(0, food), (1, 10), (2, 5), (3, poison), (6, 10)]
    return carry(g, att, made(name="bread", type=type_, weight=weight, values=values, flags=list(flags or [])))


def wearable(g: GameWorld, att: char_data, name: str, wear: wear_flag, flags: list[extra_flag] | None = None,
             level: int = 0, type_: int = -1) -> obj_data:  # fmt: skip
    """wear: something that goes there."""
    from dbat.entities.relocate import obj_to_char

    obj = make(g, made(name=name, type=type_, flags=list(flags or []), wear=[wear]))
    obj.level = level
    obj_to_char(g, obj, att)
    return obj


_WARDROBE = (wear_flag.finger, wear_flag.neck, wear_flag.body, wear_flag.head, wear_flag.legs, wear_flag.feet,
             wear_flag.hands, wear_flag.arms, wear_flag.shield, wear_flag.about, wear_flag.waist, wear_flag.wrist,
             wear_flag.hold, wear_flag.pack, wear_flag.ear, wear_flag.sh, wear_flag.eye)  # fmt: skip


def wardrobe(g: GameWorld, att: char_data) -> None:
    """... one of everything."""
    for wear in _WARDROBE:
        wearable(g, att, "garment", wear)


# ---- misc ----------------------------------------------------------------------------------------------------------


def musician(g: GameWorld, att: char_data, skill: int = 100, ocarina: obj_vnum = obj_vnum(8807)) -> None:  # noqa: B008
    """... knowing mystic music this well, carrying an ocarina of this vnum unless it's 0."""
    _skill(att, SKILL_MYSTICMUSIC, skill)
    if ocarina.value != 0:
        kit.carries_as(g, att, ocarina, "ocarina")


def playing(g: GameWorld, att: char_data, song: int) -> None:
    """... playing this song, a verse of which the pulse plays before the command."""
    att.powerattack = song
    _game("handle_songs")(g)


def limbs_hurt(victim: char_data, right_arm: int = 95) -> None:
    """... the victim hurt in every limb, the right arm (whose state the left leg goes by) as asked."""
    victim.limb_condition[0] = right_arm
    victim.limb_condition[1] = 50
    victim.limb_condition[2] = 95
    victim.limb_condition[3] = 95


def token(g: GameWorld, att: char_data, stat: int = APPLY_STR, flag: extra_flag | None = extra_flag.token) -> obj_data:
    """... a token of this stat, flagged as asked."""
    from dbat.entities.object_utils import obj_extra_set

    obj = kit.holding(g, att, "token")
    if flag is not None:
        obj_extra_set(obj, flag, True)
    obj.affected[0].location = stat
    obj.affected[0].modifier = 3
    return obj


def ring(g: GameWorld, att: char_data, slots: list[extra_flag], stats: list[int] | None = None) -> obj_data:
    """... a ring with slots so, and its affects at these locations."""
    from dbat.entities.object_utils import obj_extra_set

    obj = kit.holding(g, att, "ring")
    obj.wear_flags.set(wear_flag.finger, True)
    for slot in slots:
        obj_extra_set(obj, slot, True)
    for i, stat in enumerate(stats or []):
        obj.affected[i].location = stat
        obj.affected[i].modifier = 1
    return obj


def seated(att: char_data) -> None:
    """... sitting on the chest."""
    from dbat.entities.accessors import char_set_sits, obj_set_sitting

    assert cast.chest is not None
    char_set_sits(att, cast.chest)
    obj_set_sitting(cast.chest, att)


def spirited(ch: char_data, ki: int) -> None:
    """... with this much more ki than usual."""
    from dbat.entities.character_utils import restoreVitals

    ch.baseki = ki
    restoreVitals(ch, False)


def named(att: char_data, name: str) -> None:
    _game("char_set_pc_name")(att, name)


def silk(g: GameWorld, att: char_data, vnum: obj_vnum = obj_vnum(16703), forged: bool = False) -> obj_data:  # noqa: B008
    """... a bundle of silk of this vnum."""
    from dbat.entities.object_utils import obj_extra_set
    from dbat.entities.objects import read_object
    from dbat.entities.relocate import obj_to_char

    obj = read_object(g, vnum)
    assert obj is not None
    if forged:
        obj_extra_set(obj, extra_flag.forged, True)
    obj_to_char(g, obj, att)
    return obj


def angler(g: GameWorld, att: char_data, bait: int = 5, fresh: bool = True,
           planet: room_flag | None = room_flag.earth) -> obj_data:  # fmt: skip
    """... fishing at the arena, of this water, with a pole baited so."""
    from dbat.entities.room_utils import room_set_flag

    room_set_flag(g, ARENA, room_flag.fishing, True)
    if fresh:
        room_set_flag(g, ARENA, room_flag.fishfresh, True)
    if planet is not None:
        room_set_flag(g, ARENA, planet, True)
    pole = kit.wearing(g, att, "pole", WEAR_WIELD2, ITEM_FISHPOLE)
    pole.value[0] = bait
    kit.stock(g, [obj_vnum(v) for v in range(1000, 1016)])
    return pole


def fishing(g: GameWorld, att: char_data, state: int, distance: int, accuracy: int = 50) -> None:
    """... cast already, the fish so, and a pulse of fishing played."""
    from dbat.consts import player_flag
    from dbat.entities.character_utils import char_plr_set

    char_plr_set(att, player_flag.fishing, True)
    att.fishstate = state
    att.accuracy_mod = distance
    att.accuracy = accuracy
    _game("fish_update")(g)


def runic(g: GameWorld, att: char_data, ink: int = 24, skill: int = 100) -> None:
    """... a runic writer with a brush and a bottle of this much ink."""
    _skill(att, SKILL_RUNIC, skill)
    kit.carries_as(g, att, obj_vnum(3427), "brush")
    if ink >= 0:
        kit.holding_as(g, att, "bottle", obj_vnum(3424)).value[6] = ink


_COOK_STOCK = tuple(range(1220, 1238))


def cook(g: GameWorld, att: char_data, ingredients: list[obj_vnum], stove: bool = False, skill: int = 100) -> None:
    """... a cook by a campfire, or a stove, with the ingredients of these vnums and the meals in stock."""
    from dbat.entities.relocate import obj_to_room

    _skill(att, SKILL_COOKING, skill)
    if stove:
        fire = _obj(g, 70)
        kit.renumber(g, fire, obj_vnum(19093))
        obj_to_room(g, fire, ARENA)
    else:
        kit.thing_here(g, "campfire", ITEM_CAMPFIRE)
    for vnum in ingredients:
        kit.carries_as(g, att, vnum, "ingredient")
    kit.stock(g, [obj_vnum(v) for v in _COOK_STOCK])


def ruby_ready(g: GameWorld, att: char_data, hot: bool = False) -> None:
    """... dressed as a demon, at a lava flow, with a blood ruby."""
    from dbat.entities.object_utils import obj_extra_set
    from dbat.entities.room_utils import room_set_geffect

    att.race = RACE_DEMON
    _skill(att, SKILL_STYLE, 100)
    room_set_geffect(g, ARENA, 3)
    ruby = kit.holding_as(g, att, "ruby", obj_vnum(6600))
    if hot:
        obj_extra_set(ruby, extra_flag.hot, True)


def tsuna(g: GameWorld, att: char_data, style: int = 100) -> None:
    from dbat.entities.room_utils import room_of

    att.chclass = CLASS_TSUNA
    _skill(att, SKILL_STYLE, style)
    r = room_of(g, ARENA)
    if r is not None:
        r.sector_type = SECT_WATER_SWIM
    kit.stock(g, [obj_vnum(19056), obj_vnum(19057), obj_vnum(19058)])


def at_sea(g: GameWorld, att: char_data, where: room_vnum = room_vnum(4600)) -> None:  # noqa: B008
    _skill(att, SKILL_WARP, 100)
    kit.moved(g, att, where)


def ashes(g: GameWorld, att: char_data) -> None:
    att.race = RACE_DEMON
    att.aff_abils.intel = 100
    spirited(att, 10000000)
    kit.holding_as(g, att, "ash", obj_vnum(1305))


# ---- movement (act.movement.cpp's) ---------------------------------------------------------------------------------


def door_south(g: GameWorld, flags: flag_set[exit_flag], keyword: str = "door", key: int = -1,
               back: bool = True) -> room_direction_data:  # fmt: skip
    """... the way south, to room 300, a door of these flags (and the way back too), named so, opened by this
    key."""
    from dbat.entities.room_utils import room_get_dir_option, room_set_dir_option

    exit_ = room_get_dir_option(g, ARENA, SOUTH)
    assert exit_ is not None
    exit_.exit_info = flags.copy()
    exit_.keyword = keyword
    exit_.key = vnum_or_none(obj_vnum, key)
    if back:
        other = room_direction_data()
        other.to_room = ARENA
        other.exit_info = flags.copy()
        other.keyword = "gate"
        room_set_dir_option(g, room_vnum(300), NORTH, other)
    return exit_


def room_to(g: GameWorld, dir_: int, to: room_vnum, sect: int = -1) -> room_data | None:
    """... a room this way, of its own, stocked if it isn't there."""
    from dbat.entities.room_utils import room_of

    kit.room_stock(g, to)
    kit.exit_to(g, dir_, to)
    r = room_of(g, to)
    if sect >= 0 and r is not None:
        r.sector_type = sect
    return r


def orbiting(g: GameWorld, att: char_data, above: room_vnum, landings: list[int]) -> None:
    for landing in landings:
        kit.room_stock(g, room_vnum(landing))
    kit.moved(g, att, above)


def asleep(ch: char_data) -> None:
    ch.position = POS_SLEEPING


def carrying(g: GameWorld, att: char_data, victim: char_data) -> None:
    asleep(victim)
    _game("char_set_carrying")(g, att, victim)
    _game("char_set_carried_by")(g, victim, att)


def dragging(att: char_data, victim: char_data) -> None:
    from dbat.entities.accessors import char_set_drag, char_set_dragged

    char_set_drag(att, victim)
    char_set_dragged(victim, att)


def thing_named(g: GameWorld, name: str, type_: int, values: list[tuple[int, int]] | None = None,
                vnum: obj_vnum = obj_vnum(70)) -> obj_data:  # fmt: skip  # noqa: B008
    obj = kit.thing_here(g, name, type_, values)
    if vnum != obj_vnum(70):
        kit.renumber(g, obj, vnum)
    return obj


def _movement_seated_on(g: GameWorld, ch: char_data, type_: int, position: int = POS_SITTING,
                        name: str = "seat") -> obj_data:  # fmt: skip
    """... sitting on a seat of this type."""
    from dbat.entities.accessors import char_set_sits, obj_set_sitting

    seat = thing_named(g, name, type_)
    char_set_sits(ch, seat)
    obj_set_sitting(seat, ch)
    ch.position = position
    return seat


def focused(ch: char_data, focus: int = 50) -> None:
    _skill(ch, SKILL_FOCUS, focus)


def flying(ch: char_data, altitude: int = 1) -> None:
    from dbat.entities.character_utils import char_aff_set

    char_aff_set(ch, aff_flag.flying, True)
    ch.altitude = altitude


def picker(g: GameWorld, att: char_data, skill: int = 100) -> None:
    _skill(att, SKILL_OPEN_LOCK, skill)
    kit.carries_as(g, att, obj_vnum(18), "kit")


def keyed(g: GameWorld, att: char_data, key: obj_vnum) -> None:
    """... carrying the key of this vnum."""
    kit.carries_as(g, att, key, "key")


def ship_at(g: GameWorld, att: char_data, vnum: obj_vnum, aboard: bool, in_space: bool = False, closed: bool = True,
            locked: bool = False) -> None:  # fmt: skip
    """... a ship of this vnum by the arena (in space if asked), with a hatch inside it in room 81, closed and locked
    as asked; att aboard by the hatch, or by the ship."""
    from dbat.entities.relocate import obj_to_room
    from dbat.entities.room_utils import room_set_flag

    flags = (kit.cont_value(container_flag.closeable) | (kit.cont_value(container_flag.closed) if closed else 0)
             | (kit.cont_value(container_flag.locked) if locked else 0))  # fmt: skip
    kit.room_stock(g, room_vnum(81))
    thing_named(g, "ship", ITEM_VEHICLE, [(VAL_PORTAL_DEST, 81), (VAL_CONTAINER_FLAGS, flags), (VAL_KEY_KEYCODE, 1)],
                vnum)  # fmt: skip
    hatch = _obj(g, 70)
    hatch.name = "hatch"
    hatch.type_flag = ITEM_HATCH
    hatch.value[VAL_HATCH_DEST] = vnum.value
    hatch.value[VAL_HATCH_FLAGS] = flags
    hatch.value[VAL_KEY_KEYCODE] = 1
    if vnum.value > 19199:  # a ship's hatch is numbered as ships are
        kit.renumber(g, hatch, obj_vnum(vnum.value + 1))
    obj_to_room(g, hatch, room_vnum(81))
    if in_space:
        room_set_flag(g, ARENA, room_flag.space, True)
    if aboard:
        kit.moved(g, att, room_vnum(81))


def limbs(ch: char_data, ra: int, la: int, rl: int, ll: int) -> None:
    ch.limb_condition[0] = ra
    ch.limb_condition[1] = la
    ch.limb_condition[2] = rl
    ch.limb_condition[3] = ll


# ---- social (act.social.cpp's) -------------------------------------------------------------------------------------


def nod(g: GameWorld) -> social_messg:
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


def sexes(att: char_data, victim: char_data, a: int, v: int) -> None:
    att.sex = a
    victim.sex = v


# ---- wizard --------------------------------------------------------------------------------------------------------

NEWS = ("#1 First news\nThe first.\nThe first.\nTHE FIRST.\nAnd more.\n#2 Second news\nThe second.\n#x Broken\n"
        "Nothing.\n#3 Third\nThe third.\n")  # fmt: skip


def imm(g: GameWorld, att: char_data, level: int = ADMLVL_IMPL) -> None:
    """... an immortal of this level, with the powers it brings."""
    from dbat.entities.character_utils import admin_set

    admin_set(g, att, level)


def news_file(text: str) -> None:
    """... with this as the news file."""
    with contextlib.suppress(OSError), open("text/news", "w", encoding="latin-1", newline="") as fl:
        fl.write(text)


def lockout_file(names: list[str], count: int = 0) -> None:
    """... with a lockout file of these names, or of count made up ones, or none."""
    import os

    from dbat.consts import INTRO_FILE
    from dbat.db.fileop import player_path

    path = player_path(INTRO_FILE, "lockout")
    if path is None:
        return
    with contextlib.suppress(OSError):
        os.remove(path)
    if not names and count < 0:
        return
    with contextlib.suppress(OSError), open(path, "w", encoding="latin-1", newline="") as fl:
        for name in names:
            fl.write(f"{name}\n")
        for i in range(count):
            fl.write(f"Locked{i}\n")


def account_named(g: GameWorld, ch: char_data, user: str, playing: bool = True) -> None:
    """... with a user file for this account name, which ch plays unless asked."""
    d = ch.desc
    assert d is not None
    d.acct.user = user
    _game("save_account")(d)
    if not playing:
        d.acct.user = ""


def one_of_a_kind(g: GameWorld, att: char_data) -> obj_data:
    """... carrying something one of a kind, with no prototype."""
    from dbat.entities.objects import add_unique_id, create_obj
    from dbat.entities.relocate import obj_to_char

    obj = create_obj(g)
    obj.item_number = None
    obj.in_room = None
    obj.name = "head"
    obj.short_description = "a bloody head"
    obj.type_flag = ITEM_OTHER
    obj.wear_flags.set(wear_flag.take, True)
    add_unique_id(g, obj)
    obj_to_char(g, obj, att)
    return obj


def typed(g: GameWorld, att: char_data, type_: int) -> obj_data:
    """... a thing here of this type, for stat to show."""
    obj = kit.holding(g, att, "thing", type_)
    for i in range(12):
        obj.value[i] = 0 if i in (6, 7, 8) else 1
    return obj


def _wizard_seated_on(ch: char_data, seat: obj_data) -> None:
    from dbat.entities.accessors import char_set_sits, obj_set_sitting

    char_set_sits(ch, seat)
    obj_set_sitting(seat, ch)


def the_dummy(g: GameWorld) -> char_data | None:
    return _dummy_here(g)


def flag_zone(g: GameWorld, room: room_vnum, flag: zone_flag) -> None:
    from dbat.entities.room_utils import room_of

    r = room_of(g, room)
    zone = r.zone if r is not None else None
    assert zone is not None
    zone.zone_flags.set(flag, True)


def key_exit(g: GameWorld, key: int) -> None:
    from dbat.entities.room_utils import room_get_dir_option

    kit.exit_to(g, NORTH, room_vnum(300))
    exit_ = room_get_dir_option(g, ARENA, NORTH)
    assert exit_ is not None
    exit_.key = vnum_or_none(obj_vnum, key)
    exit_.keyword = "door"


# ---- the registries ------------------------------------------------------------------------------------------------

# ---- login (test_login's journeys) ---------------------------------------------------------------------------------


def _account_file(rpp: int, slots: int, first: str = "Empty") -> None:
    """An account already made, before connecting: Tester, with its password, these RPP and slots, and its first
    character if named."""
    os.makedirs("user/P-T", exist_ok=True)
    with open("user/P-T/tester.usr", "w", encoding="utf-8", newline="") as fl:
        fl.write(
            f"Tester\ntester<AT>example.com\nPa55word1\n{slots}\n{rpp}\n{first}\nEmpty\nEmpty\nEmpty\nEmpty\n1\n1\n0\n"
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
    from dbat.consts import CLASS_ROSHI, RACE_HUMAN, player_flag
    from dbat.db.players.index import create_entry, save_player_index
    from dbat.db.players.pfile import save_char
    from dbat.entities.character_utils import char_plr_set
    from dbat.entities.characters import clear_char, init_char
    from dbat.entities.extract import free_char
    from dbat.structs import player_special_data

    pc = char_data()
    clear_char(pc)
    pc.player_specials = player_special_data()
    pc.name = "Gonechar"
    pc.race = RACE_HUMAN
    pc.chclass = CLASS_ROSHI
    pc.pfilepos = create_entry(g, pc.name)
    init_char(g, pc)
    char_plr_set(pc, player_flag.deleted, True)
    save_char(g, pc)
    save_player_index(g)
    free_char(g, pc)
    _account_file(40, 3, "Gonechar")


def points_method_2(g: GameWorld) -> None:
    """Base stats set by points (creation methods 2 and 3), with rerolling or not."""
    from dbat.consts import CEDIT_CREATION_METHOD_2

    g.config_info.creation.method = CEDIT_CREATION_METHOD_2
    g.config_info.play.reroll_player = True


def points_method_2_no_reroll(g: GameWorld) -> None:
    from dbat.consts import CEDIT_CREATION_METHOD_2

    g.config_info.creation.method = CEDIT_CREATION_METHOD_2
    g.config_info.play.reroll_player = False


def points_method_3(g: GameWorld) -> None:
    from dbat.consts import CEDIT_CREATION_METHOD_3

    g.config_info.creation.method = CEDIT_CREATION_METHOD_3


def reroll_method_1(g: GameWorld) -> None:
    from dbat.consts import CEDIT_CREATION_METHOD_1

    g.config_info.creation.method = CEDIT_CREATION_METHOD_1
    g.config_info.play.reroll_player = True


def one_player_game(g: GameWorld) -> None:
    """For the network journeys: a game with room for one."""
    g.config_info.operation.max_playing = 1


def banned_address(g: GameWorld) -> None:
    """For the network journeys: a game that bans the clients' address."""
    from dbat.consts import BAN_ALL
    from dbat.structs import ban_list_element

    ban = ban_list_element(site="127.0.0.1", type=BAN_ALL)
    ban.next = g.ban_list
    g.ban_list = ban


_PARTS: dict[str, dict[str, Callable[..., Any]]] = {
    "comm": {"accounts": accounts, "board_here": board_here, "held": held, "languages_off": languages_off,
             "listeners": listeners, "party": party, "prefers": prefers, "speaks": speaks, "thing": thing},
    "informative": {"clear_host": clear_host},
    "login": {"rich_account": rich_account, "full_account": full_account, "four_slot_account": four_slot_account,
              "deleted_in_slot": deleted_in_slot, "points_method_2": points_method_2,
              "points_method_2_no_reroll": points_method_2_no_reroll, "points_method_3": points_method_3,
              "reroll_method_1": reroll_method_1, "one_player_game": one_player_game, "banned_address": banned_address},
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


def zone_3(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.accessors import char_set_olc_zone
    from dbat.vnum import zone_vnum

    char_set_olc_zone(g, ch, zone_vnum(3))


def zone_4(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.accessors import char_set_olc_zone
    from dbat.vnum import zone_vnum

    char_set_olc_zone(g, ch, zone_vnum(4))


def ten_players(g: GameWorld, ch: char_data) -> None:
    """Ten more players, Guesta to Guestj, to fill a house's guest list"""
    from dbat.db.players.index import create_entry

    for i, last in enumerate("abcdefghij"):
        pos = create_entry(g, f"Guest{last}")
        g.player_table[pos].id = 5000 + i


def rich(g: GameWorld, ch: char_data) -> None:
    """With RPP and zenni to spend"""
    from dbat.entities.accessors import char_set_gold, char_set_rp

    char_set_rp(ch, 400)
    char_set_gold(ch, 100000)


def droid_only(g: GameWorld, ch: char_data) -> None:
    """A mortal holding the remodeling droid"""
    from dbat.entities.objects import read_object
    from dbat.entities.relocate import obj_to_char
    from dbat.vnum import obj_vnum

    obj_to_char(g, read_object(g, obj_vnum(19094)), ch)


def remodelable(g: GameWorld, ch: char_data) -> None:
    """In a room that can be remodeled"""
    from dbat.consts import room_flag
    from dbat.entities.room_utils import room_set_flag

    room_set_flag(g, ch.in_room, room_flag.canremodel, True)


def with_droid(g: GameWorld, ch: char_data) -> None:
    droid_only(g, ch)
    remodelable(g, ch)


_PARTS["olc"] = {"droid_only": droid_only, "remodelable": remodelable, "rich": rich, "ten_players": ten_players,
                 "with_droid": with_droid, "zone_3": zone_3, "zone_4": zone_4}  # fmt: skip
