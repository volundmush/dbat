"""The simple accessors the scene files (shared with the frozen C++) still call by their C++ names, moved here as
they were when the game's code took to reading and writing the fields themselves (PYTHON_PORT.md §8.8).
dbat.harness.scene_bindings finds them; nothing else should use them."""

from __future__ import annotations

from collections.abc import Iterator

from dbat.entities import Character, MobTemplate, Object, ObjectTemplate, Room
from dbat.entities.accessors import ps_of
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.structs import (
    GameWorld,
    descriptor_data,
)
from dbat.util.log import mud_log
from dbat.vnum import room_vnum


def char_get_in_room(ch: Character) -> room_vnum | None:
    return ch.in_room


def char_get_weight(ch: MobTemplate) -> int:
    return ch.weight


def char_get_height(ch: MobTemplate) -> int:
    return ch.height


def char_set_aff_abils_str(ch: MobTemplate, v: int) -> None:
    ch.aff_abils.str = v


def char_set_aff_abils_dex(ch: MobTemplate, v: int) -> None:
    ch.aff_abils.dex = v


def char_set_aff_abils_intel(ch: MobTemplate, v: int) -> None:
    ch.aff_abils.intel = v


def char_set_aff_abils_wis(ch: MobTemplate, v: int) -> None:
    ch.aff_abils.wis = v


def char_set_aff_abils_con(ch: MobTemplate, v: int) -> None:
    ch.aff_abils.con = v


def char_set_sleeptime(ch: Character, v: int) -> None:
    ch.sleeptime = v


def char_set_foodr(ch: Character, v: int) -> None:
    ch.foodr = v


def char_set_altitude(ch: Character, v: int) -> None:
    ch.altitude = v


def char_set_spam(ch: Character, v: int) -> None:
    ch.spam = v


def char_set_bonuses(ch: Character, i: int, v: int) -> None:
    ch.bonuses[i] = v


def char_set_combine(ch: Character, v: int) -> None:
    ch.combine = v


def char_set_asb(ch: Character, v: int) -> None:
    ch.asb = v


def char_set_regen(ch: Character, v: int) -> None:
    ch.regen = v


def char_set_speedboost(ch: Character, v: int) -> None:
    ch.speedboost = v


def char_set_backstabcool(ch: Character, v: int) -> None:
    ch.backstabcool = v


def char_set_fishstate(ch: Character, v: int) -> None:
    ch.fishstate = v


def char_get_idnum(ch: Character) -> int:
    return ch.idnum


def char_get_id(ch: Character) -> int:
    return ch.id


def char_set_combatexpertise(ch: Character, v: int) -> None:
    ch.combatexpertise = v


def char_set_grap(ch: Character, v: int) -> None:
    ch.grap = v


def char_set_listenroom(ch: Character, v: room_vnum | None) -> None:
    ch.listenroom = v


def char_set_eavesdir(ch: Character, v: int) -> None:
    ch.eavesdir = v


def char_get_equipment(ch: Character, i: int) -> Object | None:
    return ch.worn[i]


def char_set_arenawatch(ch: Character, v: int) -> None:
    ch.arenawatch = v


def char_get_alias(ch: MobTemplate) -> str:
    return ch.name


def char_set_ddesc(ch: MobTemplate, v: str) -> None:
    ch.description = v


def char_set_class(ch: MobTemplate, v: Sensei) -> None:
    ch.sensei = v


def char_get_desc(ch: Character) -> descriptor_data | None:
    return ch.desc


def char_set_desc(ch: Character, v: descriptor_data | None) -> None:
    ch.desc = v


def char_set_health(ch: MobTemplate, v: float) -> None:
    ch.health = v


def char_set_raw_lifebonus(ch: Character, v: int) -> None:
    ch.lifebonus = v


def char_set_mimic(ch: Character, v: Race | None) -> None:
    ch.mimic = v


def char_set_race(ch: MobTemplate, v: Race) -> None:
    ch.race = v


def obj_set_level(obj: ObjectTemplate, v: int) -> None:
    obj.level = v


def obj_set_type_flag(obj: ObjectTemplate, v: int) -> None:
    obj.type_flag = v


def obj_set_cost(obj: ObjectTemplate, v: int) -> None:
    obj.cost = v


def obj_set_value(obj: ObjectTemplate, i: int, v: int) -> None:
    obj.value[i] = v


def obj_set_weight(obj: ObjectTemplate, v: int) -> None:
    obj.weight = v


def obj_set_kicharge(obj: Object, v: int) -> None:
    obj.kicharge = v


def obj_set_scoutfreq(obj: Object, v: int) -> None:
    obj.scoutfreq = v


def obj_set_lload(obj: Object, v: int) -> None:
    obj.lload = v


def obj_set_size(obj: ObjectTemplate, v: int) -> None:
    obj.size = v


def obj_get_name(obj: ObjectTemplate) -> str:
    return obj.name


def obj_set_name(obj: ObjectTemplate, v: str) -> None:
    obj.name = v


def obj_set_short_description(obj: ObjectTemplate, v: str) -> None:
    obj.short_description = v


def room_set_sector_type(room: Room, v: int) -> None:
    room.sector_type = v


def char_set_sits(ch: Character, v: Object | None) -> None:
    ch.sits_uid = v.id if v is not None else 0


def char_set_mindlink(ch: Character, v: Character | None) -> None:
    ch.mindlink_uid = v.id if v is not None else 0


def char_set_drag(ch: Character, v: Character | None) -> None:
    ch.drag_uid = v.id if v is not None else 0


def char_set_dragged(ch: Character, v: Character | None) -> None:
    ch.dragged_uid = v.id if v is not None else 0


def char_set_grappling(ch: Character, v: Character | None) -> None:
    ch.grappling_uid = v.id if v is not None else 0


def char_set_grappled(ch: Character, v: Character | None) -> None:
    ch.grappled_uid = v.id if v is not None else 0


def char_set_original(ch: Character, v: Character | None) -> None:
    ch.original_uid = v.id if v is not None else 0


def char_set_defender(ch: Character, v: Character | None) -> None:
    ch.defender_uid = v.id if v is not None else 0


def char_set_defending(ch: Character, v: Character | None) -> None:
    ch.defending_uid = v.id if v is not None else 0


def char_set_blocks(ch: Character, v: Character | None) -> None:
    ch.blocks_uid = v.id if v is not None else 0


def char_set_blocked(ch: Character, v: Character | None) -> None:
    ch.blocked_uid = v.id if v is not None else 0


def char_set_last_tell(g: GameWorld, ch: Character, v: int) -> None:
    ps = ps_of(g, ch, "last_tell")
    if ps is not None:
        ps.last_tell = v


def obj_set_sitting(obj: Object, v: Character | None) -> None:
    obj.sitting_uid = v.id if v is not None else 0


def obj_set_user(obj: Object, v: Character | None) -> None:
    obj.user_uid = v.id if v is not None else 0


def obj_to_obj(g: GameWorld, obj: Object | None, obj_to: Object | None) -> None:
    """Puts an object in a container (container.inventory.add())."""
    if obj_to is None:
        mud_log(
            "SYSERR: NULL object ({}) or same source ({}) and target ({} VNUM: {:d}) obj passed to obj_to_obj.",
            "obj",
            "obj",
            "obj",
            -1,
        )
        return
    obj_to.inventory.add(obj)


def obj_from_char(g: GameWorld, object_: Object | None) -> None:
    """Takes an object from its carrier (obj.leave())."""
    if object_ is None:
        mud_log("SYSERR: NULL object passed to obj_from_char.")
        return
    assert object_.carried_by is not None
    object_.leave()


def equip_char(g: GameWorld, ch: Character, obj: Object, pos: int) -> None:
    ch.equipment.equip(obj, pos)


def char_from_room(g: GameWorld, ch: Character | None) -> None:
    """Moves a character out of their room (ch.leave())."""
    if ch is None:
        mud_log("SYSERR: NULL character or NOWHERE in {}, char_from_room", "relocate.cpp")
        return
    ch.leave()


def char_inventory(g: GameWorld, ch: Character) -> Iterator[Object]:
    """What a character carries (ch.inventory)."""
    return iter(ch.inventory)
