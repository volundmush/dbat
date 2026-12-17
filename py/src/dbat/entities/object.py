"""Objects, as libs/dbat/include/dbat/objects.hpp's obj_data, split in three (PORT_HISTORY.md §8.8). (Not Python's
`object`: the legacy names, obj_to_char() and the like, and the C++'s comments call these objects.)

  ObjectTemplate   what an object file stores and oedit edits: the part a prototype and its copies share
  ObjectPrototype  a template the world loaded, by vnum, with what the C++ kept in its index (count, special)
  Object           an object in the game: a template's fields, and where it is, its id and its own state

The C++ used obj_data for all of these, and copied a whole prototype into each new object; the live fields a
prototype had were always a fresh object's (clear_object()'s), which is what from_prototype() gives them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import (
    VAL_ALL_MATERIAL,
    VAL_DRINKCON_LIQUID,
    VAL_WEAPON_DAMTYPE,
    AffFlag,
    Apply,
    AttackType,
    Direction,
    ExtraFlag,
    ItemType,
    Liquid,
    Material,
    Size,
    WearFlag,
    WearSlot,
)
from dbat.dg.owners import ObjectOwner
from dbat.entities.components import ContainerInventory, object_leave
from dbat.entities.entity import Entity
from dbat.entities.location import NOWHERE, Location
from dbat.entities.refs import character_ref, object_ref
from dbat.registry import IdList
from dbat.skills import Skill
from dbat.util.asserts import nn
from dbat.value_semantics import assign, reset
from dbat.vnum import obj_vnum, room_vnum, trig_vnum
lazy from dbat.consts import (
    MAX_OBJ_AFFECT,
    SPELLBOOK_SIZE,
    VAL_ARMOR_APPLYAC,
    VAL_CONTAINER_FLAGS,
    VAL_WEAPON_DAMDICE,
    VAL_WEAPON_DAMSIZE,
    ContainerFlag,
)
lazy from dbat.dg.registry import unregister_object
lazy from dbat.entities.flags import set_flag
lazy from dbat.entities.object_utils import WEARABLE
lazy from dbat.entities.objects import (
    NUM_OBJ_UNIQUE_POOLS,
    UniqueHashEntry,
    init_obj_unique_hash,
    remove_unique_id,
    unique_hash_pools,
)
lazy from dbat.entities.room import Exit
lazy from dbat.entities.room_utils import room_get_dir_option
lazy from dbat.util.log import mud_log
lazy from dbat.util.rng import circle_random, rand_number

if TYPE_CHECKING:
    from dbat.dg.scripts import ScriptData
    from dbat.entities import Character, Room
    from dbat.structs import ExtraDescription

__all__ = ["Object", "ObjectAffect", "ObjectPrototype", "ObjectTemplate", "SpellbookSpell"]


@dataclass(slots=True, eq=False)
class ObjectAffect:
    """dbat/affected.hpp"""

    location: Apply = Apply.NONE
    specific: int = 0
    modifier: int = 0

    def is_blank(self) -> bool:
        return self.location is Apply.NONE and self.modifier == 0 and self.specific == 0


@dataclass(slots=True, eq=False)
class SpellbookSpell:
    """dbat/objects.hpp"""

    spellname: int = 0
    pages: int = 0

    def is_blank(self) -> bool:
        return self.spellname == 0 and self.pages == 0


# the stats a mob's equipment can be given
_STATS = (Apply.STRENGTH, Apply.AGILITY, Apply.INTELLIGENCE, Apply.WISDOM, Apply.CONSTITUTION, Apply.SPEED)


@dataclass(slots=True, eq=False)
class ObjectTemplate(Entity, ObjectOwner):
    """What a prototype and the objects made from it share (dbat/objects.hpp)."""

    item_number: obj_vnum | None = obj_vnum(0)  # the prototype's vnum
    value: list[int] = field(default_factory=lambda: [0] * 16)
    type_flag: ItemType = ItemType.UNDEFINED
    level: int = 0
    wear_flags: WearFlag = field(default_factory=lambda: WearFlag(0))
    extra_flags: ExtraFlag = field(default_factory=lambda: ExtraFlag(0))
    weight: int = 0
    cost: int = 0
    timer: int = 0
    bitvector: AffFlag = field(default_factory=lambda: AffFlag(0))
    size: Size = Size.FINE
    affected: list[ObjectAffect] = field(default_factory=lambda: [])  # by place: see affect_at() and set_affect()
    name: str = ""
    description: str = ""
    short_description: str = ""
    action_description: str = ""
    ex_description: list[ExtraDescription] = field(default_factory=lambda: [])
    proto_script: list[trig_vnum] = field(default_factory=lambda: [])
    cost_per_day: int = 0
    spellbook: list[SpellbookSpell] = field(default_factory=lambda: [])  # by place: see set_spell()

    def copy_template(self, frm: ObjectTemplate) -> None:
        """self's template fields given frm's by value (its lists, flags, affects, extra descriptions and spellbook
        are self's own); the rest of self as it was."""
        assign(self, frm, only=ObjectTemplate)

    def affect_at(self, i: int) -> ObjectAffect:
        """Its affect at place i, of MAX_OBJ_AFFECT, to look at: a blank one if there's none there."""
        return self.affected[i] if i < len(self.affected) else ObjectAffect()

    def set_affect(self, i: int, location: Apply, modifier: int, specific: int | None = None) -> None:
        """Its affect at place i set (its specific kept if none is given). The places before it are blank if they were
        nothing, and the blank ones at the end go."""
        if not 0 <= i < MAX_OBJ_AFFECT:
            raise IndexError(i)
        while len(self.affected) <= i:
            self.affected.append(ObjectAffect())
        af = self.affected[i]
        af.location = location
        af.modifier = modifier
        if specific is not None:
            af.specific = specific
        while self.affected and self.affected[-1].is_blank():
            self.affected.pop()

    def spell_at(self, i: int) -> SpellbookSpell:
        """Its spell at place i, of SPELLBOOK_SIZE, to look at: a blank one if there's none there."""
        return self.spellbook[i] if i < len(self.spellbook) else SpellbookSpell()

    def set_spell(self, i: int, spellname: int, pages: int) -> None:
        """Its spell at place i set, as set_affect() does."""
        if not 0 <= i < SPELLBOOK_SIZE:
            raise IndexError(i)
        while len(self.spellbook) <= i:
            self.spellbook.append(SpellbookSpell())
        self.spellbook[i] = SpellbookSpell(spellname, pages)
        while self.spellbook and self.spellbook[-1].is_blank():
            self.spellbook.pop()

    def material(self) -> Material | None:
        """What it's made of, if its values say; None for a number that's no material."""
        return Material.by_id(self.value[VAL_ALL_MATERIAL])

    def attack_type(self) -> AttackType | None:
        """How a weapon hurts; None for a number that's no way."""
        return AttackType.by_number(self.value[VAL_WEAPON_DAMTYPE])

    def liquid(self) -> Liquid | None:
        """What a drink container or a fountain holds; None for a number that's no liquid."""
        return Liquid.by_id(self.value[VAL_DRINKCON_LIQUID])

    def container_flags(self) -> ContainerFlag:
        """VAL_CONTAINER_FLAGS's value as container flags (its low 32 bits, those the family names)."""
        from dbat.consts import VAL_CONTAINER_FLAGS

        return ContainerFlag(0).with_word(0, self.value[VAL_CONTAINER_FLAGS])

    def set_container_flags(self, flags: ContainerFlag) -> None:
        """(object_utils.cpp)"""
        self.value[VAL_CONTAINER_FLAGS] = flags.word(0)


@dataclass(slots=True, eq=False)
class ObjectPrototype(ObjectTemplate):
    """An object as the world files define it, which the game's objects are made from (world.object_prototypes; the
    C++'s obj_index entry folded in)."""

    number: int = 0  # how many objects made from it are in the game
    func: object | None = None  # its special procedure

    @property
    def vnum(self) -> obj_vnum:
        return nn(self.item_number)

    def spawn(self) -> Object:
        """A new object made from this prototype, in the game (registered) but nowhere yet."""
        from dbat.entities.objects import spawn_object

        return spawn_object(self)


@dataclass(slots=True, eq=False)
class Object(ObjectTemplate):
    """An object in the game (dbat/objects.hpp)."""

    location: Location = NOWHERE  # change it with put_at()
    room_loaded: room_vnum | None = room_vnum(0)
    carried_by: Character | None = None
    worn_by: Character | None = None
    worn_on: WearSlot | None = None
    in_obj: Object | None = None
    contains: IdList = field(default_factory=lambda: IdList())
    id: int = 0
    generation: int = 0
    unique_id: int = 0
    script: ScriptData | None = None
    sitting_uid: int | None = None
    scoutfreq: int = 0
    lload: int = 0
    healcharge: int = 0
    kicharge: int = 0
    kitype: Skill | None = None  # the ki attack that made it
    user_uid: int | None = None
    target_uid: int | None = None
    distance: int = 0
    foob: int = 0
    aucter: int = 0
    curBidder: int = 0
    aucTime: int = 0
    bid: int = 0
    startbid: int = 0
    auctname: str = ""
    posttype: int = 0
    posted_to_uid: int | None = None
    fellow_wall_uid: int | None = None

    # The entities it points at, by the ids above
    sitting = character_ref()
    posted_to = object_ref()
    fellow_wall = object_ref()
    target = character_ref()
    user = character_ref()

    @property
    def in_room(self) -> room_vnum | None:
        """The number of its location's room (what is left of the old way: see tools/check-location.py)."""
        return self.location.vnum

    @in_room.setter
    def in_room(self, v: room_vnum | None) -> None:
        self.location = self.world.at(v)

    def put_at(self, where: Location) -> None:
        """Puts the object, which is nowhere, at a place (that isn't there: logged, and nothing is done)."""
        from dbat.entities.components import object_to_room

        object_to_room(self, where)

    @property
    def uid(self) -> int:
        """The number DG Scripts know it by (its id)."""
        return self.id

    @property
    def inventory(self) -> ContainerInventory:
        """What it holds (a container's contents)."""
        return ContainerInventory(self)

    @property
    def room(self) -> Room | None:
        """The room it's in, or its carrier's, wearer's or container's."""
        if self.in_room is not None:
            return self.world.rooms.find(self.in_room)
        holder = self.carried_by or self.worn_by
        if holder is not None:
            return holder.room
        return self.in_obj.room if self.in_obj is not None else None

    @property
    def holder(self) -> Character | None:
        """Who has it: its carrier or wearer, or its outermost container's."""
        outer = self
        while outer.in_obj is not None:
            outer = outer.in_obj
        return outer.carried_by or outer.worn_by

    def leave(self) -> None:
        """Out of its carrier, container or room, and then nowhere (obj_from_char(), obj_from_obj(),
        obj_from_room()); worn, it comes off with its wearer's equipment.unequip()."""
        object_leave(self)

    @property
    def prototype(self) -> ObjectPrototype | None:
        """The prototype it was made from, or None (a prototype goes only after every copy of it)."""
        return self.world.object_prototypes.find(self.item_number) if self.item_number is not None else None

    def clear(self) -> None:
        """Every field's initial value, then of no prototype, nowhere and worn nowhere (clear_object())."""
        reset(self)
        self.item_number = None
        self.in_room = None
        self.worn_on = None

    def from_prototype(self, proto: ObjectTemplate) -> None:
        """self made what the C++'s `*obj = *proto` made it: the template's fields, and everything else a fresh
        object's, as a prototype's own were."""
        self.clear()
        self.copy_template(proto)

    def is_wearable(self) -> bool:
        return any(f in self.wear_flags for f in WEARABLE)

    def randomize(self) -> None:
        """A mob's equipment's stat bonuses varied by a roll each, and maybe one or two added, and its slots."""
        g = self.world
        if not self.is_wearable() or ExtraFlag.NORANDOM in self.extra_flags:
            return
        roll = rand_number(g, 2, 12)
        slot1 = slot2 = 1
        has: set[Apply] = set()  # which of the stats
        for slot in range(MAX_OBJ_AFFECT):
            stat = self.affect_at(slot).location
            value = self.affect_at(slot).modifier
            if stat in _STATS:
                if roll == 12:
                    value += 3
                elif roll >= 9:
                    value += 2
                elif roll >= 6:
                    value += 1
                elif roll == 3:
                    value -= 1
                elif roll <= 2:
                    value -= 2
                if self.level >= 80:
                    if value <= 0:
                        value = 1
                elif self.level >= 60 and value < 0:
                    value = 0
                if value == 0:
                    self.set_affect(slot, Apply.NONE, 0)
                else:
                    self.set_affect(slot, stat, value)
                    has.add(stat)
            elif stat is Apply.NONE:
                if slot == 1:
                    slot1 = 0
                elif slot == 2:
                    slot2 = 0
            roll = rand_number(g, 2, 12)

        if slot1 == 0:
            # the first stat it hasn't got whose roll of 1 in 6 comes up
            for stat in _STATS:
                if stat not in has and rand_number(g, 1, 6) == 1:
                    has.add(stat)
                    self.set_affect(0, stat, 1)
                    break
        if slot2 == 0 and roll >= 10:
            for stat in _STATS:
                if stat not in has and rand_number(g, 1, 6) == 1:
                    has.add(stat)
                    self.set_affect(1, stat, 1)
                    break
        dice = rand_number(g, 2, 12)
        if dice >= 10:
            set_flag(self, ExtraFlag.SLOT2, True)
        elif dice >= 7:
            set_flag(self, ExtraFlag.SLOT1, True)

    def article(self) -> str:
        """The article for obj's name: "an" before a vowel, and for no name (kept: it can't be seen)."""
        first = self.name[0] if self.name else "\0"
        return "an" if first == "\0" or first in "aeiouAEIOU" else "a"

    def is_corpse(self) -> bool:
        from dbat.consts import VAL_CONTAINER_CORPSE

        return self.type_flag == ItemType.CONTAINER and self.value[VAL_CONTAINER_CORPSE] == 1

    def is_better_than(self, obj2: Object) -> bool:
        """Whether obj is better armour (by its AC) or a better weapon (by its dice) than obj2."""
        value1 = value2 = 0
        if self.type_flag == ItemType.ARMOR:
            value1 = self.value[VAL_ARMOR_APPLYAC]
            value2 = obj2.value[VAL_ARMOR_APPLYAC]
        elif self.type_flag == ItemType.WEAPON:
            value1 = (1 + self.value[VAL_WEAPON_DAMSIZE]) * self.value[VAL_WEAPON_DAMDICE]
            value2 = (1 + obj2.value[VAL_WEAPON_DAMSIZE]) * obj2.value[VAL_WEAPON_DAMDICE]
        return value1 > value2

    def special_procedure(self) -> object | None:
        """The special procedure of obj's prototype, if it has one."""
        g = self.world

        if g.obj_proto(self.item_number) is None:
            return None
        ix = g.obj_proto(self.item_number)
        return ix.func if ix is not None else None

    def retire(self) -> None:
        remove_unique_id(self)
        unregister_object(self)

    def add_unique_id(self) -> None:
        g = self.world
        if g.obj_unique_hash_pools is None:
            init_obj_unique_hash(g)
        if self.unique_id < 0:  # none yet: circle_random() is below 2^31, so a new one is never negative
            # a long long is no bigger than a long on Linux, so the C++'s two-number branch is never taken
            self.unique_id = circle_random(g)
        if g.config_info.play.all_items_unique and ExtraFlag.UNIQUE_SAVE not in self.extra_flags:
            set_flag(self, ExtraFlag.UNIQUE_SAVE, True)
        pools = unique_hash_pools(g)
        i = self.unique_id % NUM_OBJ_UNIQUE_POOLS
        pools[i] = UniqueHashEntry(generation=self.generation, unique_id=self.unique_id, obj=self, next_e=pools[i])

    def extract(self) -> None:
        """obj, and what it holds, out of the game: gone from where it was and from the lists, and kept (in
        extracted_objects) until the pulse ends, so that whoever still holds it this pulse holds something."""
        g = self.world
        if self.worn_by is not None and self.worn_by.equipment.unequip(nn(self.worn_on)) is not self:
            mud_log("SYSERR: Inconsistent worn_by and worn_on pointers!!")
        if self.in_room is not None or self.carried_by is not None or self.in_obj is not None:
            self.leave()

        # Get rid of the contents of the object, as well.
        wall = self.fellow_wall
        if wall is not None and self.item_number == obj_vnum(79):
            self.fellow_wall = None
            wall.fellow_wall = None
            wall.extract()
        ch = self.sitting
        if ch is not None:
            self.sitting = None
            ch.sits = None
        obj2 = self.posted_to
        if obj2 is not None and self.in_obj is None:
            obj2.posted_to = None
            obj2.posttype = 0
            self.posted_to = None
        if self.target is not None:
            self.target = None
        if self.user is not None:
            self.user = None

        while self.contains:
            inner = g.objects.find(self.contains.newest())
            assert inner is not None
            inner.extract()

        unregister_object(self)

        if self.item_number is not None:
            index = g.obj_proto(self.item_number)
            assert index is not None
            index.number -= 1

        self.scripts.extract()

        # Gone from the game now, but freed later, so that whoever still holds a pointer to it this pulse holds memory.
        self.retire()
        g.extracted_objects.append(self)

    def free(self) -> None:
        """(objects.cpp) What is left of an extracted object, released."""
        remove_unique_id(self)
        self.scripts.extract()
        unregister_object(self)

    def exit(self, door: Direction) -> Exit | None:
        """(object_utils.cpp)"""
        g = self.world
        return room_get_dir_option(g, self.in_room, door)

    def weight_changed(self, change: int) -> None:
        top = self  # the outermost container, once each holding self has its weight changed
        while (outer := top.in_obj) is not None:
            outer.weight += change
            top = outer
        carrier = top.carried_by
        if carrier is not None:
            carrier.carry_weight = carrier.carry_weight + change

    def short_description_for(self, vict: Character) -> str:
        return self.short_description if vict.can_see_object(self) else "something"

    def name_for(self, vict: Character) -> str:
        from dbat.util.stringutils import fname

        return fname(self.name) if vict.can_see_object(self) else "something"

    def forbids_alignment_of(self, ch: Character) -> bool:
        if ExtraFlag.ANTI_EVIL in self.extra_flags and ch.is_evil():
            return True
        if ExtraFlag.ANTI_GOOD in self.extra_flags and ch.is_good():
            return True
        return ExtraFlag.ANTI_NEUTRAL in self.extra_flags and ch.is_neutral()
