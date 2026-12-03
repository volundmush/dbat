"""What the dead leave: corpses, and parts of them."""

from __future__ import annotations

from enum import Enum
from typing import Final

from dbat.consts import (
    VAL_CONTAINER_CAPACITY,
    VAL_CONTAINER_CORPSE,
    VAL_CONTAINER_OWNER,
    VAL_CORPSE_HEAD,
    VAL_CORPSE_LARM,
    VAL_CORPSE_LLEG,
    VAL_CORPSE_RARM,
    VAL_CORPSE_RLEG,
    AffFlag,
    DeathType,
    ExtraFlag,
    ItemType,
    Limb,
    Material,
    MobFlag,
    PlayerFlag,
    PrefFlag,
    WearFlag,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.object_utils import create_money
from dbat.entities.objects import create_obj, obj_get_vnum, read_object
from dbat.entities.relocate import obj_to_room, object_list_new_owner
from dbat.net.messages import act, act_target
from dbat.skills import Skill
from dbat.systems.races import get_size
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.vnum import obj_vnum
lazy from dbat.dg import events

__all__ = ["Severed", "leave_part", "make_corpse", "make_player_corpse"]

ASHES: Final = obj_vnum(1305)
STEAK: Final = obj_vnum(1612)


class Severed(Enum):
    """A part of a body that can come off. A member is `NAME = limb, its name, the flag of a cybernetic one`."""

    HEAD = None, "head", None
    RIGHT_ARM = Limb.RIGHT_ARM, "right arm", PlayerFlag.CRARM
    LEFT_ARM = Limb.LEFT_ARM, "left arm", PlayerFlag.CLARM
    RIGHT_LEG = Limb.RIGHT_LEG, "right leg", PlayerFlag.CRLEG
    LEFT_LEG = Limb.LEFT_LEG, "left leg", PlayerFlag.CLLEG
    TAIL = None, "tail", None

    def __init__(self, limb: Limb | None, label: str, cybernetic: PlayerFlag | None) -> None:
        self.limb = limb
        self.label = label
        self.cybernetic = cybernetic

    @classmethod
    def of(cls, limb: Limb) -> Severed:
        return next(part for part in cls if part.limb is limb)


def leave_part(vict: Character, part: Severed) -> None:
    """That part of vict's body is left lying in their room."""
    g = vict.world
    obj = create_obj(g)
    obj.item_number = None
    obj.in_room = None
    match part:
        case Severed.HEAD:
            obj.name = str_format("{} bloody head", vict.display_name())
            obj.short_description = str_format("@C{}@w's bloody head@n", vict.display_name())
            obj.description = str_format("{}@w is lying here@n", obj.short_description)
        case Severed.TAIL:
            obj.name = part.label
            obj.short_description = str_format("@wA {} tail@n", vict.true_race_name())
            obj.description = str_format("@wA {} is lying here@n", obj.short_description)
        case _:
            obj.name = part.label
            obj.short_description = str_format("@w{} {}@n", vict.true_race_name(), part.label)
            obj.description = str_format("@wA {} is lying here@n", obj.short_description)
            if part.cybernetic is not None and has_flag(vict, part.cybernetic):
                set_flag(vict, part.cybernetic, False)
    obj.type_flag = ItemType.OTHER
    set_flag(obj, WearFlag.TAKE, True)
    set_flag(obj, ExtraFlag.UNIQUE_SAVE, True)
    for i, value in enumerate((0, 0, 0, 0, 1, 1)):
        obj.value[i] = value
    obj.weight = rand_number(g, 4, 10)
    obj.cost_per_day = 0
    obj.add_unique_id()
    obj_to_room(g, obj, vict.in_room)


# How a corpse looks by how its owner died: (keywords, long description, short description), each taking the name
_LOOKS: Final = {
    DeathType.HEAD: (
        "headless corpse {}",
        "The headless corpse of {} is lying here",
        "The headless remains of {}'s corpse",
    ),
    DeathType.HALF: ("half corpse {}", "Half of {}'s corpse is lying here", "Half of {}'s corpse"),
    DeathType.VAPOR: (
        "burnt chunks corpse {}",
        "The burnt chunks of {}'s corpse are scattered here",
        "The burnt chunks of {}'s corpse",
    ),
    DeathType.PULP: (
        "beaten bloody corpse {}",
        "The bloody and beaten corpse of {} is lying here",
        "The bloody and beaten remains of {}'s corpse",
    ),
    DeathType.NORMAL: ("corpse {}", "The corpse of {} is lying here", "the remains of {}'s corpse"),
}

# Where a corpse's values say what is left of it
_LEFT: Final = {
    Limb.RIGHT_ARM: VAL_CORPSE_RARM, Limb.LEFT_ARM: VAL_CORPSE_LARM,
    Limb.RIGHT_LEG: VAL_CORPSE_RLEG, Limb.LEFT_LEG: VAL_CORPSE_LLEG,
}  # fmt: skip


def _body(ch: Character) -> Object:
    """A corpse that looks as ch died, without what they had."""
    corpse = create_obj(ch.world)
    corpse.item_number = None
    corpse.in_room = None
    name, description, short = _LOOKS[ch.death_type]
    corpse.name = str_format(name, ch.display_name())
    corpse.description = str_format(description, ch.display_name())
    corpse.short_description = str_format(short, ch.display_name())
    corpse.value[VAL_CORPSE_HEAD] = 0 if ch.death_type == DeathType.HEAD else 1
    for limb, value in _LEFT.items():
        corpse.value[value] = 1
        if not ch.is_npc():
            if ch.limb(limb) <= 0:
                corpse.value[value] = 0
            elif ch.limb(limb) < 50:
                corpse.value[value] = 2
    return corpse


def _falls_to_ash(ch: Character) -> None:
    """Some ashes fall off an ashed corpse: one to three."""
    if not has_flag(ch, AffFlag.ASHED):
        return
    g = ch.world
    act(g, "@WSome ashes fall off the corpse.@n", True, ch, None, None, act_target(act_to.room))
    if rand_number(g, 1, 3) == 2:
        n = 3
    elif rand_number(g, 1, 2) == 2:
        n = 2
    else:
        n = 1
    for _ in range(n):
        obj_to_room(g, nn(read_object(g, ASHES)), ch.in_room)


def _as_container(corpse: Object, ch: Character) -> None:
    """What every corpse is: a container that can't hold anything, owned by the dead."""
    corpse.type_flag = ItemType.CONTAINER
    corpse.size = get_size(ch)
    corpse.extra_flags = ExtraFlag(0)
    corpse.wear_flags = WearFlag(0)
    set_flag(corpse, WearFlag.TAKE, True)
    set_flag(corpse, ExtraFlag.NODONATE, True)
    corpse.value[VAL_CONTAINER_CAPACITY] = 0
    corpse.value[VAL_CONTAINER_CORPSE] = 1
    corpse.value[VAL_CONTAINER_OWNER] = ch.pfilepos
    corpse.weight = ch.pc_weight() + ch.carry_weight
    corpse.cost_per_day = 100000


def _take_gold(corpse: Object, ch: Character) -> None:
    if ch.gold <= 0:
        return
    if ch.is_npc() or ch.desc is not None:  # (or someone linkdead could have it twice)
        corpse.inventory.add(nn(create_money(ch.world, ch.gold)))
    ch.gold = 0


def _stays_with_owner(g_vnum: obj_vnum | None) -> bool:
    """Whether a player's object of this vnum isn't left in their corpse."""
    if g_vnum is None:
        return False
    return (
        g_vnum >= obj_vnum(19900)
        or g_vnum == obj_vnum(17998)
        or obj_vnum(18800) <= g_vnum <= obj_vnum(18999)
        or obj_vnum(19100) <= g_vnum <= obj_vnum(19199)
    )


def make_player_corpse(ch: Character) -> None:
    g = ch.world
    corpse = _body(ch)
    _falls_to_ash(ch)
    _as_container(corpse, ch)
    corpse.timer = g.config_info.play.max_pc_corpse_time
    set_flag(corpse, ExtraFlag.UNIQUE_SAVE, True)
    for obj in ch.inventory:
        if not _stays_with_owner(obj_get_vnum(g, obj)):
            obj.leave()
            corpse.inventory.add(obj)
    _take_gold(corpse, ch)
    obj_to_room(g, corpse, ch.in_room)


def _carve(ch: Character, killer: Character | None) -> None:
    """A survivor can get meat off an animal."""
    g = ch.world
    if (
        killer is None
        or killer.is_npc()
        or not killer.skill(Skill.SURVIVAL)
        or ch.is_humanoid()
        or not has_flag(killer, PrefFlag.CARVE)
        or axion_dice(g, 0) >= killer.skill(Skill.SURVIVAL)
    ):
        return
    killer.send("The choice edible meat is preserved because of your skill.\r\n")
    meat = nn(read_object(g, STEAK))
    ch.inventory.add(meat)
    meat.short_description = str_format("@RRaw {}@R Steak@n", ch.display_name())
    meat.name = str_format("Raw {} Steak", ch.name)
    meat.description = str_format("@wA @Rraw {}@R steak@w is lying here@n", ch.display_name())
    meat.value[7] = Material.ORGANIC.id


def make_corpse(ch: Character, killer: Character | None) -> None:
    """A mob's corpse, with all it had; a husk's is empty."""
    g = ch.world
    corpse = _body(ch)
    _falls_to_ash(ch)
    _carve(ch, killer)
    _as_container(corpse, ch)
    corpse.timer = g.config_info.play.max_npc_corpse_time
    set_flag(corpse, ExtraFlag.UNIQUE_SAVE, True)
    if has_flag(ch, MobFlag.HUSK):
        for obj in ch.inventory:
            obj.leave()
            obj.extract()
    else:
        corpse.contains = ch.carrying.copy()
        for obj in corpse.inventory:
            obj.in_obj = corpse
        object_list_new_owner(g, corpse.contains, None)
        corpse.carried_by = None
        for slot in WearSlot:
            worn = ch.equipment[slot]
            if worn is not None:
                events.remove(worn, ch)
                if ch.equipment[slot] is not None:  # its script can purge it
                    corpse.inventory.add(nn(ch.equipment.unequip(slot)))
        _take_gold(corpse, ch)
        ch.carrying.clear()
        ch.carry_items = 0
        ch.carry_weight = 0
    obj_to_room(g, corpse, ch.in_room)
