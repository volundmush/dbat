"""What the scenes of test_techniques share, as libs/dbat/tests/scene_kit.hpp: the helpers that set them up, and the
scene's cast. Each helper's defaults are the C++'s (scene_bindings.cpp gives some of them again, the same)."""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import dataclass

from dbat.combat import fighting
from dbat.combat.kinds import Hold
from dbat.consts import (
    VAL_ALL_MATERIAL,
    VAL_WEAPON_DAMTYPE,
    AdminFlag,
    AffFlag,
    Apply,
    AttackType,
    ContainerFlag,
    Direction,
    ExitFlag,
    ExtraFlag,
    ItemType,
    Material,
    MobFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    Sector,
    WearFlag,
    WearSlot,
    ZoneFlag,
)
from dbat.entities import Character, Object, Zone
from dbat.entities.affect import Affect
from dbat.entities.field_paths import setter
from dbat.entities.flags import set_flag
from dbat.entities.object import ObjectAffect
from dbat.entities.room import Exit
from dbat.entities.structures import Structure
from dbat.harness.legacy_api import room_people
from dbat.legacy.planets import PLANET_FLAGS
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill, Spell
from dbat.structs import ExtraDescription, GameWorld, HelpEntry, PlayerIndexEntry
from dbat.vnum import mob_vnum, obj_vnum, room_vnum
lazy from dbat.net.session import GameSession

ARENA = room_vnum(301)  # the training yard, with its dummies


@dataclass(slots=True)
class scene_cast:
    helper: Character | None = None  # another attacker, to defend the victim
    android: Character | None = None  # kept out of the arena until wanted
    chest: Object | None = None


cast = scene_cast()


def _people(g: GameWorld, room: room_vnum | None) -> Iterator[Character]:

    return room_people(g, room)


def _obj(g: GameWorld, vnum: int) -> Object:

    obj = g.read_object(obj_vnum(vnum))
    assert obj is not None
    return obj


def clear_arena(g: GameWorld, a: Character | None, b: Character | None, c: Character | None = None) -> None:
    from dbat.harness.legacy_api import char_to_room

    for who in _people(g, ARENA):
        if who is not a and who is not b and who is not c:
            who.leave()
            char_to_room(who, room_vnum(300))


def missile(att: Character, damtype: int = AttackType.SLASH.number(), material: int = Material.STEEL.id,
            flag: ExtraFlag | None = None) -> Object:  # fmt: skip
    """A sword in att's hands for throwing (steel, slashing, three pounds, at full health), made into what is
    asked."""
    g = att.world

    obj = _obj(g, 301)
    obj.value[VAL_WEAPON_DAMTYPE] = damtype
    obj.value[VAL_ALL_MATERIAL] = material
    if flag is not None:
        set_flag(obj, flag, True)
    att.inventory.add(obj)
    return obj


def group(leader: Character, follower: Character) -> None:
    """att leads helper's group, or follows them."""
    from dbat.harness.scene_bindings import game_index

    add_follower = game_index().get("add_follower")
    if add_follower is None:
        raise NotImplementedError("the game's add_follower(): P5")
    follower.follow(leader)
    set_flag(leader, AffFlag.GROUP, True)
    set_flag(follower, AffFlag.GROUP, True)


def wield(att: Character, damtype: int, pos: WearSlot = WearSlot.WIELD, flag: ExtraFlag | None = None) -> Object:
    """att wields a sword made into this damage type in pos, in place of whatever was there."""
    g = att.world

    if att.equipment[pos] is not None:
        att.equipment.unequip(pos).extract()
    obj = _obj(g, 301)
    obj.value[VAL_WEAPON_DAMTYPE] = damtype
    if flag is not None:
        set_flag(obj, flag, True)
    att.equipment.equip(obj, pos)
    for skill in (Skill.SWORD, Skill.DAGGER, Skill.CLUB, Skill.SPEAR, Skill.GUN, Skill.BRAWL):  # to hit with it
        att.set_skill_base(skill, 100)
    return obj


def off_hand(att: Character, damtype: int) -> None:
    """... in the off hand alone."""

    if att.equipment[WearSlot.WIELD] is not None:
        att.equipment.unequip(WearSlot.WIELD).extract()
    wield(att, damtype, WearSlot.OFFHAND)


def dual(att: Character, damtype: int, mastery: int = 100) -> None:
    """... and a sword in the main hand, and a mastery of the two."""

    wield(att, AttackType.SLASH.number())
    wield(att, damtype, WearSlot.OFFHAND)
    att.set_skill_base(Skill.DUAL_WIELD, mastery)


def two_handed(att: Character, mastery: int) -> None:

    set_flag(att, PlayerFlag.THANDW, True)
    att.set_skill_base(Skill.TWOHAND, mastery)


def defends(victim: Character) -> None:

    victim.set_skill_base(Skill.BLOCK, 100)
    victim.set_skill_base(Skill.DODGE, 100)
    victim.set_skill_base(Skill.PARRY, 100)


def focuses(att: Character, level: int) -> None:
    """att knows every focus at this level."""

    for skill in (Skill.TOUGH_SKIN, Skill.MIGHT, Skill.WITHER, Skill.ENLIGHTEN, Skill.GENIUS, Skill.FLEX, Skill.BLESS,
                  Skill.CURSE, Skill.YOIKOMINMINKEN, Skill.VIGOR, Skill.CURE_POISON, Skill.POISON):  # fmt: skip
        att.set_skill_base(skill, level)


def drained(ch: Character) -> None:

    ch.lose_ki(ch.maximum_ki(), 0)


def creates(att: Character, skill: int, concentration: int = 0, practices: int = 0) -> None:
    """att knows how to create things, at this level, with this much concentration."""

    att.set_skill_base(Skill.CREATE, skill)
    att.set_skill_base(Skill.CONCENTRATION, concentration)
    att.practice_points = practices


def trains(att: Character, share: float = 0.3) -> None:
    """att trains at level 70 with every stat at 30, carrying 1 in gravity that makes the training about this share of
    their power level."""
    g = att.world
    from dbat.harness.legacy_api import room_set_gravity

    obj = _obj(g, 70)
    obj.weight = 1
    att.inventory.add(obj)
    att.level = 70
    for set_ in (setter("real_abils.str"), setter("real_abils.cha"), setter("real_abils.con"),
                 setter("real_abils.intel"), setter("real_abils.wis"), setter("real_abils.dex")):  # fmt: skip
        set_(att, 30)
    room_set_gravity(g, att.location.vnum, int(att.effective_maximum_power_level() * share))


def with_sensei(att: Character, paid: bool = True) -> None:
    """... with their sensei (a commoner's is in the town square), who is paid."""
    from dbat.harness.legacy_api import char_to_room

    att.sensei = Sensei.COMMONER  # (it was an Assassin, now a Commoner like every old d20 class)
    att.leave()
    char_to_room(att, room_vnum(300))
    att.gold = 8 if paid else 7
    att.practice_points = 1


def exercises(att: Character, gravity: int, vigor: int = 0) -> None:
    """att exercises at level 50 in this gravity, with this much more stamina, ki and power."""
    g = att.world
    from dbat.harness.legacy_api import room_set_gravity

    att.level = 50
    room_set_gravity(g, att.location.vnum, gravity)
    att.gain_base_stamina(vigor, True)
    att.gain_base_ki(vigor, True)
    att.gain_base_power_level(vigor, True)
    att.restore_vitals(False)


def to_lift(att: Character, weight: int = 1) -> Object:
    """... sitting by item70, of this weight, to meditate on."""
    g = att.world
    from dbat.harness.legacy_api import obj_to_room

    obj = _obj(g, 70)
    obj.weight = weight
    obj_to_room(obj, att.location.vnum)
    att.position = Position.SITTING
    return obj


def lasting(att: Character, skill: str) -> None:
    """att is under a lasting effect of the skill of this name."""
    from dbat.harness.scene_bindings import game_index
    from dbat.systems.spell_parser import skill_name

    # the first by number, as the old table's (for "!UNUSED!", the first such member: the table's was 9, no member)
    for i in sorted((*Spell, *Skill), key=lambda m: m.id):
        if skill_name(i).lower() == skill.lower():
            assign_affect = game_index().get("assign_affect")
            if assign_affect is None:
                raise NotImplementedError("the game's assign_affect(): P5")
            att.assign_affect(AffFlag.INFUSE, i, 5, 0, 0, 0, 0, 0, 0)
            return


def before_shenron(att: Character, dragon: Character, wishes: int = 0) -> None:
    """... with Shenron summoned where they stand, played by the victim."""
    g = att.world
    g.SHENRON = True
    g.DRAGONR = att.location
    g.EDRAGON_uid = dragon.id
    g.WISH[0] = int(wishes > 0)
    g.WISH[1] = int(wishes > 1)


def the_dead(att: Character, alive: str = "") -> None:
    """... and every player there dead, but `alive`."""
    g = att.world

    for c in _people(g, att.location.vnum):
        if not c.is_npc():
            set_flag(c, AffFlag.SPIRIT, c.display_name() != alive)


def _snooped(att: Character) -> Iterator[Character]:
    """... with the first other player there snooping them: each snooper, as it is set."""
    g = att.world
    for c in _people(g, att.location.vnum):
        if c is not att and c.desc is not None and att.desc is not None and att.desc.snoop_by is None:
            c.desc.snooping = att.desc
            att.desc.snoop_by = c.desc
            yield c


def exit_to(g: GameWorld, dir_: Direction, to: room_vnum | None, description: str = "") -> None:
    """... with an exit from room 301 in `dir` to `to`."""
    from dbat.harness.legacy_api import room_set_dir_option

    exit_ = Exit()
    exit_.to_room = g.at(to)
    exit_.general_description = description
    room_set_dir_option(g, ARENA, dir_, exit_)


def renumber(obj: Object, vnum: obj_vnum) -> None:
    """Gives obj the vnum of something the fixture world doesn't have, with an index and a bare prototype made for
    it."""
    g = obj.world

    index = g.object_prototypes.find(vnum)
    if index is None:
        index = g.object_prototypes.emplace(vnum)
        index.item_number = vnum
    old = g.obj_proto(obj.item_number)
    assert old is not None
    old.number -= 1
    index.number += 1
    obj.item_number = vnum


def carries_as(att: Character, vnum: obj_vnum, name: str = "item70 tool") -> Object:
    """... carrying something standing in for gardening gear (or a plant) of this vnum."""
    g = att.world

    obj = _obj(g, 70)
    renumber(obj, vnum)
    obj.name = name
    obj.weight = 1
    att.inventory.add(obj)
    return obj


def gardening(att: Character, skill: int, seedling: obj_vnum = obj_vnum(250)) -> Object | None:
    """... a gardener of this skill, in a garden of the arena, by a seedling of this vnum planted there."""
    g = att.world
    from dbat.harness.legacy_api import obj_to_room

    att.set_skill_base(Skill.GARDENING, skill)
    room_set_flag(g, ARENA, RoomFlag.GARDEN1, True)
    if seedling.value < 0:
        return None
    plant = _obj(g, 70)
    renumber(plant, seedling)
    plant.name = "seedling"
    plant.type_flag = ItemType.PLANT
    obj_to_room(plant, ARENA)
    return plant


def planters(g: GameWorld, count: int) -> None:
    """... with `count` more plants growing there."""
    from dbat.harness.legacy_api import obj_to_room

    for _ in range(count):
        plant = _obj(g, 70)
        plant.type_flag = ItemType.PLANT
        obj_to_room(plant, ARENA)


def toplist_of(g: GameWorld, places: int) -> None:
    """... with a toplist of this many places, or none."""
    from dbat.storage import etc_json

    text = "".join(f"Name{x} {(x + 1) * 100}\n" for x in range(places))
    g.world_store.replace("toplist", [] if places < 0 else [etc_json.toplist_document(text)])


def player_named(att: Character, name: str) -> Character | None:
    """... another player there, by name."""
    g = att.world

    for c in _people(g, att.location.vnum):
        if not c.is_npc() and c.display_name() == name:
            return c
    return None


def holding(att: Character, name: str, type_: ItemType | None = None) -> Object:
    """... holding item70 under another name, of another type."""
    g = att.world

    obj = _obj(g, 70)
    obj.name = name
    obj.weight = 1
    if type_ is not None:
        obj.type_flag = type_
    att.inventory.add(obj)
    return obj


def at_duel_table(att: Character, cards: int) -> Object:
    """... sitting at an official duel table (vnum 604), its own table (600) in the room, with a case of cards."""
    g = att.world
    from dbat.harness.legacy_api import obj_to_room

    seat = _obj(g, 70)
    renumber(seat, obj_vnum(604))
    obj_to_room(seat, att.location.vnum)
    att.sits = seat
    seat.sitting = att
    att.position = Position.SITTING
    table = _obj(g, 70)
    renumber(table, obj_vnum(600))
    table.name = "table"
    obj_to_room(table, att.location.vnum)
    box = holding(att, "case")
    for _ in range(cards):
        card = _obj(g, 70)
        card.name = "card"
        card.weight = 0
        set_flag(card, ExtraFlag.ANTI_HIEROPHANT, True)
        box.inventory.add(card)
    return table


def restricted_help_table(g: GameWorld) -> None:
    """... with a help table of five entries, the first "fixture" one for level 5."""
    g.help_table = [HelpEntry("QQQ", "q\n", 0, 5)]


def longer_help_table(g: GameWorld) -> None:
    g.help_table = [
        HelpEntry("AAA", "a\n", 0, 0),
        HelpEntry("FIXTURE", "f\n", 0, 5),
        HelpEntry("FIXTUREB", "fb\n", 0, 0),
        HelpEntry("FIXTUREC", "fc\n", 0, 0),
        HelpEntry("ZZZ", "z\n", 0, 0),
    ]


def cont_value(*flags: ContainerFlag) -> int:
    """Container flags as the int value VAL_CONTAINER_FLAGS holds."""
    return ContainerFlag.combine(list(flags)).word(0)


_AROUND = (51, 52, 53, 54, 55, 56, 81, 82, 83, 84, 85, 86)


def surrounded(g: GameWorld, sect: Sector, geffect: int = 0, exit_info: ExitFlag | None = None,
               keyword: str = "door") -> None:  # fmt: skip
    """... with a room in every direction from the arena, of this sector and ground effect, through exits like so."""
    from dbat.harness.legacy_api import room_get_dir_option, room_set_dir_option, room_set_geffect

    info = exit_info if exit_info is not None else ExitFlag(0)
    for dir_ in Direction:
        around = room_vnum(_AROUND[dir_.id])
        exit_to(g, dir_, around)
        exit_ = room_get_dir_option(g, ARENA, dir_)
        assert exit_ is not None
        exit_.exit_info = info
        exit_.keyword = keyword
        r = g.room(around)
        if r is not None:
            r.sector_type = sect
        room_set_geffect(g, around, geffect)
        # and onward, for scanning
        far = Exit()
        far.to_room = g.at(300)
        room_set_dir_option(g, around, dir_, far)


def thing_here(g: GameWorld, name: str, type_: ItemType, values: list[tuple[int, int]] | None = None) -> Object:
    """... and a thing in the room by that name, of this type, with these values."""
    from dbat.harness.legacy_api import obj_to_room

    obj = _obj(g, 70)
    obj.name = name
    obj_to_room(obj, ARENA)
    obj.type_flag = type_
    for i, v in values or []:
        obj.value[i] = v
    return obj


def described(list_: list[ExtraDescription], keyword: str) -> None:
    list_.append(ExtraDescription(keyword, "You see it closely.\r\n"))


def scouter_on(ch: Character, flag: ExtraFlag | None = None, freq: int = 0) -> Object:
    """... a scouter on ch's eye (item70), flagged as asked and tuned to freq."""
    g = ch.world

    obj = _obj(g, 70)
    obj.name = "scouter"
    if flag is not None:
        set_flag(obj, flag, True)
    obj.scoutfreq = freq
    ch.equipment.equip(obj, WearSlot.EYE)
    return obj


def away(ch: Character, freq: int = -1) -> None:
    """... moved to room 300, by the arena, wearing a scouter on freq unless it's -1."""
    from dbat.harness.legacy_api import char_to_room

    ch.leave()
    char_to_room(ch, room_vnum(300))
    if freq >= 0:
        scouter_on(ch, None, freq)


def telepath(att: Character, victim: Character, victim_away: bool = True) -> None:
    """... a telepath, the victim away by the arena unless asked."""

    att.set_skill_base(Skill.TELEPATHY, 100)
    if victim_away:
        away(victim)


def tired(victim: Character, sixteenths: int) -> None:
    """... with the victim at sixteenths/16 of their stamina."""
    from dbat.util.cint import cdiv

    victim.lose_stamina(victim.current_stamina() - cdiv(victim.maximum_stamina() * sixteenths, 16), 0)


def grappled_by(victim: Character, by: Character, grap: int = 1) -> None:
    """... the victim tied up with someone: grappling, grappled, absorbing or absorbed by them, with grap as the
    hold."""

    victim.grappled = by
    by.grappling = victim
    victim.hold = by.hold = Hold.by_id(grap)


def absorbed_by(victim: Character, by: Character) -> None:

    victim.absorbby = by
    by.absorbing = victim


def empowered(ch: Character, pl: int) -> None:
    """... ch with this much more power than usual."""

    ch.basepl = pl
    ch.restore_vitals(False)


def repair_model(att: Character) -> None:
    """... an android of the repair model."""

    att.race = Race.ANDROID
    set_flag(att, PlayerFlag.REPAIR, True)


def holding_as(att: Character, name: str, vnum: obj_vnum, type_: ItemType | None = None) -> Object:
    """... carrying item70 as an item of another number, named so."""
    obj = holding(att, name, type_)
    renumber(obj, vnum)
    return obj


def wearing(att: Character, name: str, where: WearSlot, type_: ItemType | None = None) -> Object:
    """... wearing item70, named so, where asked."""
    g = att.world

    obj = _obj(g, 70)
    obj.name = name
    if type_ is not None:
        obj.type_flag = type_
    att.equipment.equip(obj, where)
    return obj


def enchanted(obj: Object) -> None:
    """... and enchanted, with affects of every kind appraise names differently."""

    affects = ((Apply.STRENGTH, 2), (Apply.REGENERATION, 5), (Apply.SKILL, 3), (Apply.FEAT, 1), (Apply.AUTO_TRAIN, -2),
               (Apply.LIFEFORCE, 4))  # fmt: skip
    for i in range(6):
        obj.set_affect(i, *affects[i])
    obj.set_affect(2, *affects[2], Skill.PUNCH.id)
    set_flag(obj, AffFlag.INFRAVISION, True)


def medical_stock(g: GameWorld) -> None:
    """... with the medical supplies a construction kit makes in the world, which the fixture lacks."""

    for vnum in (381, 382, 383, 385):
        spare = _obj(g, 70)
        renumber(spare, obj_vnum(vnum))
        spare.extract()


def dragon_balls(att: Character, stars: list[int], forged: int = 0) -> None:
    """... carrying dragon balls: those of these stars, forged where asked."""

    for star in stars:
        ball = holding_as(att, "ball", obj_vnum(19 + star))
        if star == forged:
            set_flag(ball, ExtraFlag.FORGED, True)


def stock(g: GameWorld, vnums: list[obj_vnum]) -> None:
    """... with prototypes for these vnums, which the fixture lacks."""

    for vnum in vnums:
        if g.object_prototypes.find(vnum) is not None:
            continue
        spare = _obj(g, 70)
        renumber(spare, vnum)
        spare.extract()


def mob_stock(g: GameWorld, vnum: mob_vnum) -> None:
    """... with a mob prototype of this vnum, copied from the critter's."""

    if g.mob_proto(vnum) is not None:
        return
    proto = g.mob_prototypes.emplace(vnum)
    critter = g.mob_proto(mob_vnum(310))
    assert critter is not None
    proto.copy_template(critter)
    proto.nr = vnum


def room_stock(g: GameWorld, vnum: room_vnum) -> None:
    """... with a bare room of this vnum, in the arena's zone."""

    if g.rooms.find(vnum) is not None:
        return
    room = g.rooms.emplace(vnum)
    room.number = vnum
    arena = g.room(ARENA)
    room.move_to_zone(arena.zone if arena is not None else None)
    room.name = "A built room"


def landing_rooms_on_planet(g: GameWorld, above: room_vnum) -> None:
    """The landing rooms of the planet whose orbit is that room put on it, as the live world has them (the fixture's
    are on no planet, and a planet's landing sites are those on it)."""
    from dbat.legacy.landing import FLYER_SITES, ORBITS, PADS, SHIP_SITES

    planet = next((key for key, orbit in ORBITS.items() if room_vnum(orbit) == above), None)
    if planet is None:
        return
    rooms = {n for table in (FLYER_SITES, SHIP_SITES, PADS) for _, n in table.get(planet, ())}
    for n in sorted(rooms):
        r = g.room(room_vnum(n))
        if r is not None and (r.zone is None or r.zone.on_planet() != planet):
            room_set_planet(g, room_vnum(n), planet)


def moved(ch: Character, to: room_vnum) -> None:
    """... moved there; to a planet's orbit, its landing rooms put on it (landing_rooms_on_planet())."""
    g = ch.world
    from dbat.harness.legacy_api import char_to_room

    room_stock(g, to)
    landing_rooms_on_planet(g, to)
    ch.leave()
    char_to_room(ch, to)


def laden(att: Character) -> None:
    """... carrying as much weight as can be carried."""
    g = att.world

    rock = _obj(g, 70)
    rock.name = "boulder"
    rock.weight = att.maximum_carry_weight() - att.carry_weight
    att.inventory.add(rock)


def crowded(att: Character) -> None:
    """... carrying as many things as can be carried."""

    while att.carry_items < att.maximum_carried_items():
        holding(att, "pebble")


# ---- For the scene files: what their translations of the setups above call ---------------------------------------


def others_of(att: Character) -> Iterator[Character]:
    """Everyone in att's room but att, walked as room_people() is."""
    g = att.world
    return (c for c in _people(g, att.location.vnum) if c is not att)


def snoop_first(att: Character) -> Character | None:
    """snooped() with no `then`: the snooper, or None."""
    found = None
    for c in _snooped(att):
        if found is None:
            found = c
    return found


def first_named(list_: list[Object], name: str) -> Object | None:
    from dbat.systems.search import isname

    for o in list_:
        if isname(name, o.name):
            return o
    return None


def first_vnum(g: GameWorld, list_: list[Object], vnum: obj_vnum) -> Object | None:

    for o in list_:
        if o.item_number == vnum:
            return o
    return None


def is_snooped(ch: Character) -> bool:
    assert ch.desc is not None
    return ch.desc.snoop_by is not None


def desc_character(d: GameSession) -> Character | None:
    return d.character


def clear_help_table(g: GameWorld) -> None:
    g.help_table.clear()


def room_described(g: GameWorld, room: room_vnum, keyword: str) -> None:
    r = g.rooms.find(room)
    assert r is not None
    described(r.ex_description, keyword)


def player_index(g: GameWorld, i: int) -> PlayerIndexEntry:
    return g.player_table[i]


def fresh_affect() -> Affect:
    """An Affect of the scene's own, cleared, for its fields to be set and then given to affect_to_char()."""
    return Affect()


def first_obj_in(g: GameWorld, room: room_vnum) -> Object | None:

    r = g.room(room)
    return r.inventory.first() if r is not None else None


def first_carried(ch: Character) -> Object | None:

    return ch.inventory.first()


def affect_of(obj: Object, i: int) -> ObjectAffect:
    while len(obj.affected) <= i:  # for the scene to change
        obj.affected.append(ObjectAffect())
    return obj.affected[i]


def fireshielded(victim: Character) -> None:

    set_flag(victim, AffFlag.FIRESHIELD, True)
    victim.set_skill_base(Skill.FIRESHIELD, 80)


def throw_ready(att: Character) -> None:

    att.set_skill_base(Skill.THROW, 100)


def th_type(ch: Character, line: str) -> None:
    from dbat.harness import th

    th.th_type(ch, line)


def range_(a: int, b: int) -> list[int]:
    """The scenes' range(a, b): a, a + 1, ... b - 1, for a for."""
    return list(range(a, b))


def get_char_room_vis(ch: Character, name: str, number: int | None = None) -> Character | None:
    """The game's get_char_room_vis() as the C++ binds it: the name, and the count or nullptr."""
    from dbat.systems.search import SearchTarget
    from dbat.systems.search import get_char_room_vis as find

    return find(ch, SearchTarget(name, number))


def remove(g: GameWorld, path: str) -> int:
    """C's remove(): 0, or -1 if it can't; the news, which the game keeps in the database, is taken from there."""
    if path == "text/news":
        if g.world_store.get("text_pages", "news") is None:
            return -1
        g.world_store.delete("text_pages", "news")
        return 0
    try:
        os.remove(path)
    except OSError:
        return -1
    return 0


# The game's per-family flag setters, as the scenes (shared with the C++) still call them; the game itself uses
# dbat.entities.flags' set_flag() now.
def char_aff_set(ch: Character, flag: AffFlag, on: bool) -> None:
    set_flag(ch, flag, on)


def char_adm_set(ch: Character, flag: AdminFlag, on: bool) -> None:
    set_flag(ch, flag, on)


def char_plr_set(ch: Character, flag: PlayerFlag, on: bool) -> None:
    set_flag(ch, flag, on)


def char_prf_set(ch: Character, flag: PrefFlag, on: bool) -> None:
    set_flag(ch, flag, on)


def char_mob_set(ch: Character, flag: MobFlag, on: bool) -> None:
    set_flag(ch, flag, on)


def obj_aff_set(obj: Object, flag: AffFlag, on: bool) -> None:
    set_flag(obj, flag, on)


def obj_extra_set(obj: Object | Structure, flag: ExtraFlag, on: bool) -> None:
    if isinstance(obj, Object):  # (a Structure has no flags: pack's copied house, now one like any other)
        set_flag(obj, flag, on)


def obj_wear_set(obj: Object, part: WearFlag, on: bool) -> None:
    set_flag(obj, part, on)


def zone_set_flag(zone: Zone, flag: ZoneFlag, on: bool) -> None:
    set_flag(zone, flag, on)


def room_set_flag(g: GameWorld, room: room_vnum | None, flag: RoomFlag, on: bool) -> None:
    """The C++'s: a planet's flag (EARTH and the rest) is a zone's now, so the room is put on the planet, or taken off
    it, instead (room_set_planet())."""
    if flag in PLANET_FLAGS:
        r = g.room(room)
        if on:
            room_set_planet(g, room, PLANET_FLAGS[flag])
        elif r is not None and r.zone is not None and r.zone.on_planet() == PLANET_FLAGS[flag]:
            room_set_planet(g, room, None)
        return
    set_flag(g.room(room), flag, on)


def room_set_planet(g: GameWorld, room: room_vnum | None, planet: str | None) -> None:
    """The room moved into the zone of the planet keyed so (one the world has), or, for None, back to the zone its
    number is in."""
    r = g.room(room)
    assert r is not None
    if planet is None:
        r.move_to_zone(g.zone_holding(r.number))
        return
    zone = next((z for _, z in g.zones.visit() if z.planet == planet), None)
    assert zone is not None, f"the world has no planet {planet}"
    r.move_to_zone(zone)


def set_fighting(ch: Character, vict: Character) -> None:
    fighting.set_fighting(ch, vict)
