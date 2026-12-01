"""Objects, as libs/dbat/include/dbat/objects.hpp's obj_data, split in three (PYTHON_PORT.md §8.8). (Not Python's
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

from dbat.consts import AffFlag, ExtraFlag, WearFlag
from dbat.entities.components import ContainerInventory, object_leave
from dbat.entities.entity import Entity
from dbat.registry import id_list
from dbat.skills import Skill
from dbat.structs import obj_affected_type
from dbat.util.asserts import nn
from dbat.value_semantics import assign, reset
from dbat.vnum import obj_vnum, room_vnum, trig_vnum

if TYPE_CHECKING:
    from dbat.entities import Character, Room
    from dbat.structs import extra_descr_data, obj_spellbook_spell, script_data

__all__ = ["Object", "ObjectPrototype", "ObjectTemplate"]


@dataclass(slots=True, eq=False)
class ObjectTemplate(Entity):
    """What a prototype and the objects made from it share (dbat/objects.hpp)."""

    item_number: obj_vnum | None = obj_vnum(0)  # the prototype's vnum
    value: list[int] = field(default_factory=lambda: [0] * 16)
    type_flag: int = 0
    level: int = 0
    wear_flags: WearFlag = field(default_factory=lambda: WearFlag(0))
    extra_flags: ExtraFlag = field(default_factory=lambda: ExtraFlag(0))
    weight: int = 0
    cost: int = 0
    timer: int = 0
    bitvector: AffFlag = field(default_factory=lambda: AffFlag(0))
    size: int = 0
    affected: list[obj_affected_type] = field(default_factory=lambda: [obj_affected_type() for _ in range(6)])
    name: str = ""
    description: str = ""
    short_description: str = ""
    action_description: str = ""
    ex_description: list[extra_descr_data] = field(default_factory=lambda: [])
    proto_script: list[trig_vnum] = field(default_factory=lambda: [])
    cost_per_day: int = 0
    sbinfo: list[obj_spellbook_spell] | None = None

    def copy_template(self, frm: ObjectTemplate) -> None:
        """self's template fields given frm's by value (its lists, flags, affects, extra descriptions and spellbook
        are self's own); the rest of self as it was."""
        assign(self, frm, only=ObjectTemplate)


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

    in_room: room_vnum | None = room_vnum(0)
    room_loaded: room_vnum | None = room_vnum(0)
    carried_by: Character | None = None
    worn_by: Character | None = None
    worn_on: int = 0
    in_obj: Object | None = None
    contains: id_list = field(default_factory=lambda: id_list())
    id: int = 0
    generation: int = 0
    unique_id: int = 0
    script: script_data | None = None
    sitting_uid: int = 0
    scoutfreq: int = 0
    lload: int = 0
    healcharge: int = 0
    kicharge: int = 0
    kitype: Skill | None = None  # the ki attack that made it
    user_uid: int = 0
    target_uid: int = 0
    distance: int = 0
    foob: int = 0
    aucter: int = 0
    curBidder: int = 0
    aucTime: int = 0
    bid: int = 0
    startbid: int = 0
    auctname: str = ""
    posttype: int = 0
    posted_to_uid: int = 0
    fellow_wall_uid: int = 0

    @property
    def sitting(self) -> Character | None:
        """By id (sitting_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.sitting_uid) if self.sitting_uid else None

    @sitting.setter
    def sitting(self, v: Character | None) -> None:
        self.sitting_uid = v.id if v is not None else 0

    @property
    def posted_to(self) -> Object | None:
        """By id (posted_to_uid): None if it's 0 or names no object now."""
        return self.world.objects.find(self.posted_to_uid) if self.posted_to_uid else None

    @posted_to.setter
    def posted_to(self, v: Object | None) -> None:
        self.posted_to_uid = v.id if v is not None else 0

    @property
    def fellow_wall(self) -> Object | None:
        """By id (fellow_wall_uid): None if it's 0 or names no object now."""
        return self.world.objects.find(self.fellow_wall_uid) if self.fellow_wall_uid else None

    @fellow_wall.setter
    def fellow_wall(self, v: Object | None) -> None:
        self.fellow_wall_uid = v.id if v is not None else 0

    @property
    def target(self) -> Character | None:
        """By id (target_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.target_uid) if self.target_uid else None

    @target.setter
    def target(self, v: Character | None) -> None:
        self.target_uid = v.id if v is not None else 0

    @property
    def user(self) -> Character | None:
        """By id (user_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.user_uid) if self.user_uid else None

    @user.setter
    def user(self, v: Character | None) -> None:
        self.user_uid = v.id if v is not None else 0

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
        self.worn_on = -1  # worn nowhere

    def from_prototype(self, proto: ObjectTemplate) -> None:
        """self made what the C++'s `*obj = *proto` made it: the template's fields, and everything else a fresh
        object's, as a prototype's own were."""
        self.clear()
        self.copy_template(proto)
