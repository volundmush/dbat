"""What the scenes of test_techniques share, as libs/dbat/tests/scene_kit.hpp: the helpers that set them up, and the
scene's cast. Each helper's defaults are the C++'s (scene_bindings.cpp gives some of them again, the same)."""

from __future__ import annotations

import contextlib
import os
from collections.abc import Iterator
from dataclasses import dataclass

from dbat.consts import (
    ITEM_PLANT,
    MATERIAL_STEEL,
    NUM_OF_DIRS,
    POS_SITTING,
    SKILL_BLESS,
    SKILL_BLOCK,
    SKILL_BRAWL,
    SKILL_CLUB,
    SKILL_CONCENTRATION,
    SKILL_CREATE,
    SKILL_CURE,
    SKILL_CURSE,
    SKILL_DAGGER,
    SKILL_DODGE,
    SKILL_DUALWIELD,
    SKILL_ENLIGHTEN,
    SKILL_FIRESHIELD,
    SKILL_FLEX,
    SKILL_GARDENING,
    SKILL_GENIUS,
    SKILL_GUN,
    SKILL_MIGHT,
    SKILL_PARRY,
    SKILL_POISON,
    SKILL_PUNCH,
    SKILL_SPEAR,
    SKILL_SWORD,
    SKILL_TABLE_SIZE,
    SKILL_TELEPATHY,
    SKILL_THROW,
    SKILL_TSKIN,
    SKILL_TWOHAND,
    SKILL_VIGOR,
    SKILL_WITHER,
    SKILL_YOIK,
    TYPE_HIT,
    TYPE_SLASH,
    VAL_ALL_MATERIAL,
    VAL_WEAPON_DAMTYPE,
    WEAR_EYE,
    WEAR_WIELD1,
    WEAR_WIELD2,
    AdminFlag,
    AffFlag,
    ContainerFlag,
    ExitFlag,
    ExtraFlag,
    MobFlag,
    PlayerFlag,
    PrefFlag,
    RoomFlag,
    WearFlag,
    ZoneFlag,
)
from dbat.entities.flags import set_flag
from dbat.entities.room_utils import room_of
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.structs import (
    GameWorld,
    affected_type,
    char_data,
    descriptor_data,
    extra_descr_data,
    help_index_element,
    obj_affected_type,
    obj_data,
    player_index_element,
    room_direction_data,
    zone_data,
)
from dbat.vnum import mob_vnum, obj_vnum, room_vnum

ARENA = room_vnum(301)  # the training yard, with its dummies


@dataclass(slots=True)
class scene_cast:
    helper: char_data | None = None  # another attacker, to defend the victim
    android: char_data | None = None  # kept out of the arena until wanted
    chest: obj_data | None = None


cast = scene_cast()


def _people(g: GameWorld, room: room_vnum | None) -> Iterator[char_data]:
    from dbat.entities.iterate import room_people

    return room_people(g, room)


def _obj(g: GameWorld, vnum: int) -> obj_data:
    from dbat.entities.objects import read_object

    obj = read_object(g, obj_vnum(vnum))
    assert obj is not None
    return obj


def clear_arena(g: GameWorld, a: char_data | None, b: char_data | None, c: char_data | None = None) -> None:
    from dbat.entities.relocate import char_from_room, char_to_room

    for who in _people(g, ARENA):
        if who is not a and who is not b and who is not c:
            char_from_room(g, who)
            char_to_room(g, who, room_vnum(300))


def missile(g: GameWorld, att: char_data, damtype: int = TYPE_SLASH - TYPE_HIT, material: int = MATERIAL_STEEL,
            flag: ExtraFlag | None = None) -> obj_data:  # fmt: skip
    """A sword in att's hands for throwing (steel, slashing, three pounds, at full health), made into what is
    asked."""
    from dbat.entities.relocate import obj_to_char

    obj = _obj(g, 301)
    obj.value[VAL_WEAPON_DAMTYPE] = damtype
    obj.value[VAL_ALL_MATERIAL] = material
    if flag is not None:
        set_flag(obj, flag, True)
    obj_to_char(g, obj, att)
    return obj


def group(g: GameWorld, leader: char_data, follower: char_data) -> None:
    """att leads helper's group, or follows them."""
    from dbat.harness.scene_bindings import game_index

    add_follower = game_index().get("add_follower")
    if add_follower is None:
        raise NotImplementedError("the game's add_follower(): P5")
    add_follower(g, follower, leader)
    set_flag(leader, AffFlag.GROUP, True)
    set_flag(follower, AffFlag.GROUP, True)


def wield(
    g: GameWorld, att: char_data, damtype: int, pos: int = WEAR_WIELD1, flag: ExtraFlag | None = None
) -> obj_data:
    """att wields a sword made into this damage type in pos, in place of whatever was there."""
    from dbat.entities.character_utils import char_set_skills_base
    from dbat.entities.extract import extract_obj
    from dbat.entities.relocate import equip_char, unequip_char

    if att.equipment[pos] is not None:
        extract_obj(g, unequip_char(g, att, pos))
    obj = _obj(g, 301)
    obj.value[VAL_WEAPON_DAMTYPE] = damtype
    if flag is not None:
        set_flag(obj, flag, True)
    equip_char(g, att, obj, pos)
    for skill in (SKILL_SWORD, SKILL_DAGGER, SKILL_CLUB, SKILL_SPEAR, SKILL_GUN, SKILL_BRAWL):  # to hit with it
        char_set_skills_base(att, skill, 100)
    return obj


def off_hand(g: GameWorld, att: char_data, damtype: int) -> None:
    """... in the off hand alone."""
    from dbat.entities.extract import extract_obj
    from dbat.entities.relocate import unequip_char

    if att.equipment[WEAR_WIELD1] is not None:
        extract_obj(g, unequip_char(g, att, WEAR_WIELD1))
    wield(g, att, damtype, WEAR_WIELD2)


def dual(g: GameWorld, att: char_data, damtype: int, mastery: int = 100) -> None:
    """... and a sword in the main hand, and a mastery of the two."""
    from dbat.entities.character_utils import char_set_skills_base

    wield(g, att, TYPE_SLASH - TYPE_HIT)
    wield(g, att, damtype, WEAR_WIELD2)
    char_set_skills_base(att, SKILL_DUALWIELD, mastery)


def two_handed(att: char_data, mastery: int) -> None:
    from dbat.entities.character_utils import char_set_skills_base

    set_flag(att, PlayerFlag.THANDW, True)
    char_set_skills_base(att, SKILL_TWOHAND, mastery)


def defends(victim: char_data) -> None:
    from dbat.entities.character_utils import char_set_skills_base

    char_set_skills_base(victim, SKILL_BLOCK, 100)
    char_set_skills_base(victim, SKILL_DODGE, 100)
    char_set_skills_base(victim, SKILL_PARRY, 100)


def focuses(att: char_data, level: int) -> None:
    """att knows every focus at this level."""
    from dbat.entities.character_utils import char_set_skills_base

    for skill in (SKILL_TSKIN, SKILL_MIGHT, SKILL_WITHER, SKILL_ENLIGHTEN, SKILL_GENIUS, SKILL_FLEX, SKILL_BLESS,
                  SKILL_CURSE, SKILL_YOIK, SKILL_VIGOR, SKILL_CURE, SKILL_POISON):  # fmt: skip
        char_set_skills_base(att, skill, level)


def drained(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.character_utils import decCurKI, getMaxKI

    decCurKI(g, ch, getMaxKI(g, ch), 0)


def creates(g: GameWorld, att: char_data, skill: int, concentration: int = 0, practices: int = 0) -> None:
    """att knows how to create things, at this level, with this much concentration."""
    from dbat.entities.accessors import char_set_practice_points
    from dbat.entities.character_utils import char_set_skills_base

    char_set_skills_base(att, SKILL_CREATE, skill)
    char_set_skills_base(att, SKILL_CONCENTRATION, concentration)
    char_set_practice_points(g, att, practices)


def trains(g: GameWorld, att: char_data, share: float = 0.3) -> None:
    """att trains at level 70 with every stat at 30, carrying 1 in gravity that makes the training about this share of
    their power level."""
    from dbat.entities import accessors as a
    from dbat.entities.character_utils import getEffMaxPL
    from dbat.entities.relocate import obj_to_char
    from dbat.entities.room_utils import room_set_gravity

    obj = _obj(g, 70)
    obj.weight = 1
    obj_to_char(g, obj, att)
    a.char_set_class_level(att, 70)
    for set_ in (a.char_set_real_abils_str, a.char_set_real_abils_cha, a.char_set_real_abils_con,
                 a.char_set_real_abils_intel, a.char_set_real_abils_wis, a.char_set_real_abils_dex):  # fmt: skip
        set_(att, 30)
    room_set_gravity(g, att.in_room, int(getEffMaxPL(g, att) * share))


def with_sensei(g: GameWorld, att: char_data, paid: bool = True) -> None:
    """... with their sensei (a commoner's is in the town square), who is paid."""
    from dbat.entities.accessors import char_set_practice_points
    from dbat.entities.relocate import char_from_room, char_to_room

    att.sensei = Sensei.COMMONER  # (it was an Assassin, now a Commoner like every old d20 class)
    char_from_room(g, att)
    char_to_room(g, att, room_vnum(300))
    att.gold = 8 if paid else 7
    char_set_practice_points(g, att, 1)


def exercises(g: GameWorld, att: char_data, gravity: int, vigor: int = 0) -> None:
    """att exercises at level 50 in this gravity, with this much more stamina, ki and power."""
    from dbat.entities.accessors import char_set_class_level
    from dbat.entities.character_utils import gainBaseKI, gainBasePL, gainBaseST, restoreVitals
    from dbat.entities.room_utils import room_set_gravity

    char_set_class_level(att, 50)
    room_set_gravity(g, att.in_room, gravity)
    gainBaseST(att, vigor, True)
    gainBaseKI(att, vigor, True)
    gainBasePL(att, vigor, True)
    restoreVitals(att, False)


def to_lift(g: GameWorld, att: char_data, weight: int = 1) -> obj_data:
    """... sitting by item70, of this weight, to meditate on."""
    from dbat.entities.relocate import obj_to_room

    obj = _obj(g, 70)
    obj.weight = weight
    obj_to_room(g, obj, att.in_room)
    att.position = POS_SITTING
    return obj


def lasting(g: GameWorld, att: char_data, skill: str) -> None:
    """att is under a lasting effect of the skill of this name."""
    from dbat.harness.scene_bindings import game_index
    from dbat.systems.spell_parser import skill_name
    from dbat.util.stringutils import str_eq_nocase

    for i in range(SKILL_TABLE_SIZE):
        if g.spell_info[i].name and str_eq_nocase(skill_name(g, i), skill):
            assign_affect = game_index().get("assign_affect")
            if assign_affect is None:
                raise NotImplementedError("the game's assign_affect(): P5")
            assign_affect(g, att, AffFlag.INFUSE, i, 5, 0, 0, 0, 0, 0, 0)
            return


def before_shenron(g: GameWorld, att: char_data, dragon: char_data, wishes: int = 0) -> None:
    """... with Shenron summoned where they stand, played by the victim."""
    g.SHENRON = True
    g.DRAGONR = att.in_room
    g.EDRAGON_uid = dragon.id
    g.WISH[0] = int(wishes > 0)
    g.WISH[1] = int(wishes > 1)


def the_dead(g: GameWorld, att: char_data, alive: str = "") -> None:
    """... and every player there dead, but `alive`."""
    from dbat.entities.character_utils import char_get_name, char_is_npc

    for c in _people(g, att.in_room):
        if not char_is_npc(c):
            set_flag(c, AffFlag.SPIRIT, char_get_name(c) != alive)


def _snooped(g: GameWorld, att: char_data) -> Iterator[char_data]:
    """... with the first other player there snooping them: each snooper, as it is set."""
    for c in _people(g, att.in_room):
        if c is not att and c.desc is not None and att.desc is not None and att.desc.snoop_by is None:
            c.desc.snooping = att.desc
            att.desc.snoop_by = c.desc
            yield c


def exit_to(g: GameWorld, dir_: int, to: room_vnum | None, description: str = "") -> None:
    """... with an exit from room 301 in `dir` to `to`."""
    from dbat.entities.room_utils import room_set_dir_option

    exit_ = room_direction_data()
    exit_.to_room = to
    exit_.general_description = description
    room_set_dir_option(g, ARENA, dir_, exit_)


def renumber(g: GameWorld, obj: obj_data, vnum: obj_vnum) -> None:
    """Gives obj the vnum of something the fixture world doesn't have, with an index and a bare prototype made for
    it."""
    from dbat.entities.objects import obj_index_of

    index = g.obj_index.find(vnum)
    if index is None:
        index = g.obj_index.emplace(vnum)
        index.vnum = vnum
        g.obj_proto.emplace(vnum).item_number = vnum
    old = obj_index_of(g, obj.item_number)
    assert old is not None
    old.number -= 1
    index.number += 1
    obj.item_number = vnum


def carries_as(g: GameWorld, att: char_data, vnum: obj_vnum, name: str = "item70 tool") -> obj_data:
    """... carrying something standing in for gardening gear (or a plant) of this vnum."""
    from dbat.entities.relocate import obj_to_char

    obj = _obj(g, 70)
    renumber(g, obj, vnum)
    obj.name = name
    obj.weight = 1
    obj_to_char(g, obj, att)
    return obj


def gardening(g: GameWorld, att: char_data, skill: int, seedling: obj_vnum = obj_vnum(250)) -> obj_data | None:  # noqa: B008
    """... a gardener of this skill, in a garden of the arena, by a seedling of this vnum planted there."""
    from dbat.entities.character_utils import char_set_skills_base
    from dbat.entities.relocate import obj_to_room

    char_set_skills_base(att, SKILL_GARDENING, skill)
    room_set_flag(g, ARENA, RoomFlag.GARDEN1, True)
    if seedling.value < 0:
        return None
    plant = _obj(g, 70)
    renumber(g, plant, seedling)
    plant.name = "seedling"
    plant.type_flag = ITEM_PLANT
    obj_to_room(g, plant, ARENA)
    return plant


def planters(g: GameWorld, count: int) -> None:
    """... with `count` more plants growing there."""
    from dbat.entities.relocate import obj_to_room

    for _ in range(count):
        plant = _obj(g, 70)
        plant.type_flag = ITEM_PLANT
        obj_to_room(g, plant, ARENA)


def toplist_of(places: int) -> None:
    """... with a toplist file of this many places, or none."""
    with contextlib.suppress(OSError):
        os.remove("intro/P-T/toplist.itr")
    if places < 0:
        return
    try:
        with open("intro/P-T/toplist.itr", "w", encoding="latin-1", newline="") as fl:
            for x in range(places):
                fl.write(f"Name{x} {(x + 1) * 100}\n")
    except OSError:
        pass


def player_named(g: GameWorld, att: char_data, name: str) -> char_data | None:
    """... another player there, by name."""
    from dbat.entities.character_utils import char_get_name, char_is_npc

    for c in _people(g, att.in_room):
        if not char_is_npc(c) and char_get_name(c) == name:
            return c
    return None


def holding(g: GameWorld, att: char_data, name: str, type_: int = -1) -> obj_data:
    """... holding item70 under another name, of another type."""
    from dbat.entities.relocate import obj_to_char

    obj = _obj(g, 70)
    obj.name = name
    obj.weight = 1
    if type_ >= 0:
        obj.type_flag = type_
    obj_to_char(g, obj, att)
    return obj


def at_duel_table(g: GameWorld, att: char_data, cards: int) -> obj_data:
    """... sitting at an official duel table (vnum 604), its own table (600) in the room, with a case of cards."""
    from dbat.entities.accessors import char_set_sits, obj_set_sitting
    from dbat.entities.relocate import obj_to_obj, obj_to_room

    seat = _obj(g, 70)
    renumber(g, seat, obj_vnum(604))
    obj_to_room(g, seat, att.in_room)
    char_set_sits(att, seat)
    obj_set_sitting(seat, att)
    att.position = POS_SITTING
    table = _obj(g, 70)
    renumber(g, table, obj_vnum(600))
    table.name = "table"
    obj_to_room(g, table, att.in_room)
    box = holding(g, att, "case")
    for _ in range(cards):
        card = _obj(g, 70)
        card.name = "card"
        card.weight = 0
        set_flag(card, ExtraFlag.ANTI_HIEROPHANT, True)
        obj_to_obj(g, card, box)
    return table


def restricted_help_table(g: GameWorld) -> None:
    """... with a help table of five entries, the first "fixture" one for level 5."""
    g.help_table = [help_index_element("QQQ", "q\n", 0, 5)]


def longer_help_table(g: GameWorld) -> None:
    g.help_table = [
        help_index_element("AAA", "a\n", 0, 0),
        help_index_element("FIXTURE", "f\n", 0, 5),
        help_index_element("FIXTUREB", "fb\n", 0, 0),
        help_index_element("FIXTUREC", "fc\n", 0, 0),
        help_index_element("ZZZ", "z\n", 0, 0),
    ]


def cont_value(*flags: ContainerFlag) -> int:
    """Container flags as the int value VAL_CONTAINER_FLAGS holds."""
    return ContainerFlag.combine(list(flags)).word(0)


_AROUND = (51, 52, 53, 54, 55, 56, 81, 82, 83, 84, 85, 86)


def surrounded(g: GameWorld, sect: int, geffect: int = 0, exit_info: ExitFlag | None = None,
               keyword: str = "door") -> None:  # fmt: skip
    """... with a room in every direction from the arena, of this sector and ground effect, through exits like so."""
    from dbat.entities.room_utils import room_get_dir_option, room_of, room_set_dir_option, room_set_geffect

    info = exit_info if exit_info is not None else ExitFlag(0)
    for dir_ in range(NUM_OF_DIRS):
        around = room_vnum(_AROUND[dir_])
        exit_to(g, dir_, around)
        exit_ = room_get_dir_option(g, ARENA, dir_)
        assert exit_ is not None
        exit_.exit_info = info
        exit_.keyword = keyword
        r = room_of(g, around)
        if r is not None:
            r.sector_type = sect
        room_set_geffect(g, around, geffect)
        # and onward, for scanning
        far = room_direction_data()
        far.to_room = room_vnum(300)
        room_set_dir_option(g, around, dir_, far)


def thing_here(g: GameWorld, name: str, type_: int, values: list[tuple[int, int]] | None = None) -> obj_data:
    """... and a thing in the room by that name, of this type, with these values."""
    from dbat.entities.relocate import obj_to_room

    obj = _obj(g, 70)
    obj.name = name
    obj_to_room(g, obj, ARENA)
    obj.type_flag = type_
    for i, v in values or []:
        obj.value[i] = v
    return obj


def described(list_: list[extra_descr_data], keyword: str) -> None:
    list_.append(extra_descr_data(keyword, "You see it closely.\r\n"))


def scouter_on(g: GameWorld, ch: char_data, flag: ExtraFlag | None = None, freq: int = 0) -> obj_data:
    """... a scouter on ch's eye (item70), flagged as asked and tuned to freq."""
    from dbat.entities.relocate import equip_char

    obj = _obj(g, 70)
    obj.name = "scouter"
    if flag is not None:
        set_flag(obj, flag, True)
    obj.scoutfreq = freq
    equip_char(g, ch, obj, WEAR_EYE)
    return obj


def away(g: GameWorld, ch: char_data, freq: int = -1) -> None:
    """... moved to room 300, by the arena, wearing a scouter on freq unless it's -1."""
    from dbat.entities.relocate import char_from_room, char_to_room

    char_from_room(g, ch)
    char_to_room(g, ch, room_vnum(300))
    if freq >= 0:
        scouter_on(g, ch, None, freq)


def telepath(g: GameWorld, att: char_data, victim: char_data, victim_away: bool = True) -> None:
    """... a telepath, the victim away by the arena unless asked."""
    from dbat.entities.character_utils import char_set_skills_base

    char_set_skills_base(att, SKILL_TELEPATHY, 100)
    if victim_away:
        away(g, victim)


def tired(g: GameWorld, victim: char_data, sixteenths: int) -> None:
    """... with the victim at sixteenths/16 of their stamina."""
    from dbat.entities.character_utils import decCurST, getCurST, getMaxST
    from dbat.util.cint import cdiv

    decCurST(g, victim, getCurST(g, victim) - cdiv(getMaxST(g, victim) * sixteenths, 16), 0)


def grappled_by(victim: char_data, by: char_data, grap: int = 1) -> None:
    """... the victim tied up with someone: grappling, grappled, absorbing or absorbed by them, with grap as the
    hold."""
    from dbat.entities.accessors import char_set_grappled, char_set_grappling

    char_set_grappled(victim, by)
    char_set_grappling(by, victim)
    victim.grap = grap
    by.grap = grap


def absorbed_by(victim: char_data, by: char_data) -> None:
    from dbat.entities.accessors import char_set_absorbby, char_set_absorbing

    char_set_absorbby(victim, by)
    char_set_absorbing(by, victim)


def empowered(ch: char_data, pl: int) -> None:
    """... ch with this much more power than usual."""
    from dbat.entities.character_utils import restoreVitals

    ch.basepl = pl
    restoreVitals(ch, False)


def repair_model(att: char_data) -> None:
    """... an android of the repair model."""

    att.race = Race.ANDROID
    set_flag(att, PlayerFlag.REPAIR, True)


def holding_as(g: GameWorld, att: char_data, name: str, vnum: obj_vnum, type_: int = -1) -> obj_data:
    """... carrying item70 as an item of another number, named so."""
    obj = holding(g, att, name, type_)
    renumber(g, obj, vnum)
    return obj


def wearing(g: GameWorld, att: char_data, name: str, where: int, type_: int = -1) -> obj_data:
    """... wearing item70, named so, where asked."""
    from dbat.entities.relocate import equip_char

    obj = _obj(g, 70)
    obj.name = name
    if type_ >= 0:
        obj.type_flag = type_
    equip_char(g, att, obj, where)
    return obj


def enchanted(obj: obj_data) -> None:
    """... and enchanted, with affects of every kind appraise names differently."""
    from dbat.consts import APPLY_FEAT, APPLY_LIFEMAX, APPLY_REGEN, APPLY_SKILL, APPLY_STR, APPLY_TRAIN

    affects = ((APPLY_STR, 2), (APPLY_REGEN, 5), (APPLY_SKILL, 3), (APPLY_FEAT, 1), (APPLY_TRAIN, -2),
               (APPLY_LIFEMAX, 4))  # fmt: skip
    for i in range(6):
        obj.affected[i].location = affects[i][0]
        obj.affected[i].modifier = affects[i][1]
    obj.affected[2].specific = SKILL_PUNCH
    set_flag(obj, AffFlag.INFRAVISION, True)


def medical_stock(g: GameWorld) -> None:
    """... with the medical supplies a construction kit makes in the world, which the fixture lacks."""
    from dbat.entities.extract import extract_obj

    for vnum in (381, 382, 383, 385):
        spare = _obj(g, 70)
        renumber(g, spare, obj_vnum(vnum))
        extract_obj(g, spare)


def dragon_balls(g: GameWorld, att: char_data, stars: list[int], forged: int = 0) -> None:
    """... carrying dragon balls: those of these stars, forged where asked."""

    for star in stars:
        ball = holding_as(g, att, "ball", obj_vnum(19 + star))
        if star == forged:
            set_flag(ball, ExtraFlag.FORGED, True)


def stock(g: GameWorld, vnums: list[obj_vnum]) -> None:
    """... with prototypes for these vnums, which the fixture lacks."""
    from dbat.entities.extract import extract_obj

    for vnum in vnums:
        if g.obj_index.find(vnum) is not None:
            continue
        spare = _obj(g, 70)
        renumber(g, spare, vnum)
        extract_obj(g, spare)


def mob_stock(g: GameWorld, vnum: mob_vnum) -> None:
    """... with a mob prototype of this vnum, copied from the critter's."""
    from dbat.entities.character_utils import mob_proto_of
    from dbat.entities.characters import char_assign

    if mob_proto_of(g, vnum) is not None:
        return
    index = g.mob_index.emplace(vnum)
    index.vnum = vnum
    proto = g.mob_proto.emplace(vnum)
    critter = mob_proto_of(g, mob_vnum(310))
    assert critter is not None
    char_assign(proto, critter)
    proto.nr = vnum


def room_stock(g: GameWorld, vnum: room_vnum) -> None:
    """... with a bare room of this vnum, in the arena's zone."""
    from dbat.entities.room_utils import room_of

    if g.rooms.find(vnum) is not None:
        return
    room = g.rooms.emplace(vnum)
    room.number = vnum
    arena = room_of(g, ARENA)
    room.zone = arena.zone if arena is not None else None
    room.name = "A built room"


def moved(g: GameWorld, ch: char_data, to: room_vnum) -> None:
    from dbat.entities.relocate import char_from_room, char_to_room

    room_stock(g, to)
    char_from_room(g, ch)
    char_to_room(g, ch, to)


def laden(g: GameWorld, att: char_data) -> None:
    """... carrying as much weight as can be carried."""
    from dbat.entities.character_utils import getMaxCarryWeight
    from dbat.entities.relocate import obj_to_char

    rock = _obj(g, 70)
    rock.name = "boulder"
    rock.weight = getMaxCarryWeight(g, att) - att.carry_weight
    obj_to_char(g, rock, att)


def crowded(g: GameWorld, att: char_data) -> None:
    """... carrying as many things as can be carried."""
    from dbat.entities.character_utils import char_can_carry_n

    while att.carry_items < char_can_carry_n(att):
        holding(g, att, "pebble")


# ---- For the scene files: what their translations of the setups above call ---------------------------------------


def others_of(g: GameWorld, att: char_data) -> Iterator[char_data]:
    """Everyone in att's room but att, walked as room_people() is."""
    return (c for c in _people(g, att.in_room) if c is not att)


def snoop_first(g: GameWorld, att: char_data) -> char_data | None:
    """snooped() with no `then`: the snooper, or None."""
    found = None
    for c in _snooped(g, att):
        if found is None:
            found = c
    return found


def first_named(list_: list[obj_data], name: str) -> obj_data | None:
    from dbat.systems.search import isname

    for o in list_:
        if isname(name, o.name):
            return o
    return None


def first_vnum(g: GameWorld, list_: list[obj_data], vnum: obj_vnum) -> obj_data | None:
    from dbat.entities.objects import obj_get_vnum

    for o in list_:
        if obj_get_vnum(g, o) == vnum:
            return o
    return None


def is_snooped(ch: char_data) -> bool:
    assert ch.desc is not None
    return ch.desc.snoop_by is not None


def desc_character(d: descriptor_data) -> char_data | None:
    return d.character


def clear_help_table(g: GameWorld) -> None:
    g.help_table.clear()


def room_described(g: GameWorld, room: room_vnum, keyword: str) -> None:
    r = g.rooms.find(room)
    assert r is not None
    described(r.ex_description, keyword)


def player_index(g: GameWorld, i: int) -> player_index_element:
    return g.player_table[i]


def fresh_affect() -> affected_type:
    """An affected_type of the scene's own, cleared, for its fields to be set and then given to affect_to_char()."""
    return affected_type()


def first_obj_in(g: GameWorld, room: room_vnum) -> obj_data | None:
    from dbat.entities.iterate import first_obj
    from dbat.entities.room_utils import room_of

    r = room_of(g, room)
    return first_obj(g, r.contents) if r is not None else None


def first_carried(g: GameWorld, ch: char_data) -> obj_data | None:
    from dbat.entities.iterate import first_obj

    return first_obj(g, ch.carrying)


def affect_of(obj: obj_data, i: int) -> obj_affected_type:
    return obj.affected[i]


def fireshielded(victim: char_data) -> None:
    from dbat.entities.character_utils import char_set_skills_base

    set_flag(victim, AffFlag.FIRESHIELD, True)
    char_set_skills_base(victim, SKILL_FIRESHIELD, 80)


def throw_ready(att: char_data) -> None:
    from dbat.entities.character_utils import char_set_skills_base

    char_set_skills_base(att, SKILL_THROW, 100)


def th_type(g: GameWorld, ch: char_data, line: str) -> None:
    from dbat.harness import th

    th.th_type(g, ch, line)


def range_(a: int, b: int) -> list[int]:
    """The scenes' range(a, b): a, a + 1, ... b - 1, for a for."""
    return list(range(a, b))


def get_char_room_vis(g: GameWorld, ch: char_data, name: str, number: int | None = None) -> char_data | None:
    """The game's get_char_room_vis() as the C++ binds it: the name, and the count or nullptr."""
    from dbat.systems.search import get_char_room_vis as find
    from dbat.systems.search import search_target

    return find(g, ch, search_target(name, number))


def remove(path: str) -> int:
    """C's remove(): 0, or -1 if it can't."""
    try:
        os.remove(path)
    except OSError:
        return -1
    return 0


# The game's per-family flag setters, as the scenes (shared with the C++) still call them; the game itself uses
# dbat.entities.flags' set_flag() now.
def char_aff_set(ch: char_data, flag: AffFlag, on: bool) -> None:
    set_flag(ch, flag, on)


def char_adm_set(ch: char_data, flag: AdminFlag, on: bool) -> None:
    set_flag(ch, flag, on)


def char_plr_set(ch: char_data, flag: PlayerFlag, on: bool) -> None:
    set_flag(ch, flag, on)


def char_prf_set(g: GameWorld, ch: char_data, flag: PrefFlag, on: bool) -> None:
    set_flag(ch, flag, on)


def char_mob_set(ch: char_data, flag: MobFlag, on: bool) -> None:
    set_flag(ch, flag, on)


def obj_aff_set(obj: obj_data, flag: AffFlag, on: bool) -> None:
    set_flag(obj, flag, on)


def obj_extra_set(obj: obj_data, flag: ExtraFlag, on: bool) -> None:
    set_flag(obj, flag, on)


def obj_wear_set(obj: obj_data, part: WearFlag, on: bool) -> None:
    set_flag(obj, part, on)


def zone_set_flag(zone: zone_data, flag: ZoneFlag, on: bool) -> None:
    set_flag(zone, flag, on)


def room_set_flag(g: GameWorld, room: room_vnum | None, flag: RoomFlag, on: bool) -> None:
    set_flag(room_of(g, room), flag, on)
