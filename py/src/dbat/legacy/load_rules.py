"""The loaders' fix-ups to what the world's files say, as libs/dbat/src/db/world/load_rules.cpp: each a rule with a
name, called from its kind's reader as the record loads."""

from __future__ import annotations

from dbat.consts import (
    VAL_DOOR_DCHIDE,
    VAL_DOOR_DCLOCK,
    VAL_DRINKCON_HOWFULL,
    VAL_WEAPON_SKILL,
    AffFlag,
    ItemType,
    MobFlag,
    RoomFlag,
    WeaponType,
)
from dbat.entities import Character, ObjectTemplate, Room
from dbat.entities.flags import set_flag
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.structs import ExtraDescription
from dbat.util.ctype import to_lower
from dbat.util.log import mud_log
from dbat.util.stringutils import fname
from dbat.vnum import mob_vnum, obj_vnum, room_vnum

__all__ = [
    "article_in_lowercase",
    "autobalance_starts_bare",
    "drink_container_weight",
    "extra_description_ends_a_line",
    "gravity_by_flags",
    "gravity_by_vnum",
    "infravision_unless_human",
    "mob_race",
    "mob_sensei",
    "not_dead_yet_cleared",
    "object_charm_cleared",
    "portal_and_hatch_dcs",
    "portal_timer",
    "suntzu_weapon_types",
]


def gravity_by_flags(room: Room) -> None:
    """Rooms flagged Vegeta or gravity x10 have 10 times gravity."""
    if RoomFlag.VEGETA in room.room_flags or RoomFlag.GRAVITYX10 in room.room_flags:
        room.gravity = 10


_GRAVITY_RANGES = (
    (19800, 19899, 1000),
    (64000, 64006, 100),
    (64007, 64016, 300),
    (64017, 64030, 500),
    (64031, 64048, 1000),
    (64049, 64070, 5000),
    (64071, 64096, 10000),
    (64097, 64097, 1000),
)


def gravity_by_vnum(room: Room, vnum: room_vnum) -> None:
    """The gravity-training rooms have the gravity of their range of vnums, whatever their flags say."""
    for low, high, gravity in _GRAVITY_RANGES:
        if low <= vnum.value <= high:
            room.gravity = gravity


def extra_description_ends_a_line(descr: ExtraDescription) -> None:
    """An extra description ends in a line end, as the editors' formatting assumes (Welcor 09/03)."""
    if descr.description and not descr.description.endswith("\n"):
        descr.description += "\r\n"


def article_in_lowercase(text: str) -> str:
    """A short description that starts with "a", "an" or "the" starts in lowercase, so that it reads well
    mid-sentence."""
    word = fname(text)
    if word.lower() == "a" or word.lower() == "an" or word.lower() == "the":
        return to_lower(text[0]) + text[1:]
    return text


def mob_sensei(n: int, vnum: mob_vnum) -> Sensei:
    """A mob's sensei by their number: one there is, or a commoner (logged)."""
    sensei = Sensei.by_id(n)
    if sensei is None:
        mud_log(f"SYSERR: Invalid class {n} for mob #{vnum}")
        return Sensei.COMMONER
    return sensei


def mob_race(n: int, vnum: mob_vnum) -> Race:
    """A mob's race by its number: one there is, or a human (logged)."""
    race = Race.by_id(n)
    if race is None:
        mud_log(f"SYSERR: Invalid race {n} for mob #{vnum}")
        return Race.HUMAN
    return race


def infravision_unless_human(mob: Character) -> None:
    """Every mob but a human sees in the dark."""
    if mob.race is not Race.HUMAN and AffFlag.INFRAVISION not in mob.affected_by:
        set_flag(mob, AffFlag.INFRAVISION, True)


def autobalance_starts_bare(mob: Character) -> None:
    """A mob flagged to autobalance starts with no experience, armor or damage dice, which autobalancing gives it."""
    if mob.player_specials is not None or MobFlag.AUTOBALANCE not in mob.mob_flags:
        return
    mob.exp = 0
    mob.armor = 0
    mob.mob_specials.damnodice = 0
    mob.mob_specials.damsizedice = 0


def not_dead_yet_cleared(mob: Character, vnum: mob_vnum) -> None:
    """mob_flag::notdeadyet marks a mob being extracted, so no prototype has it."""
    if mob.player_specials is None and MobFlag.NOTDEADYET in mob.mob_flags:
        mud_log(f"SYSERR: Mob #{vnum} has reserved bit MOB_NOTDEADYET set.")
        set_flag(mob, MobFlag.NOTDEADYET, False)


def portal_and_hatch_dcs(obj: ObjectTemplate) -> None:
    """A portal or hatch with no lock or hide DC has 20 for both."""
    if obj.type_flag in (ItemType.PORTAL, ItemType.HATCH) and (
        not obj.value[VAL_DOOR_DCLOCK] or not obj.value[VAL_DOOR_DCHIDE]
    ):
        obj.value[VAL_DOOR_DCLOCK] = 20
        obj.value[VAL_DOOR_DCHIDE] = 20


_SUNTZU = (
    WeaponType.DAGGER,
    WeaponType.SHORTSWORD,
    WeaponType.LONGSWORD,
    WeaponType.GREATSWORD,
    WeaponType.MACE,
    WeaponType.AXE,
    WeaponType.WHIP,
    WeaponType.SPEAR,
    WeaponType.POLEARM,
    WeaponType.UNARMED,
    WeaponType.FLAIL,
    WeaponType.STAFF,
    WeaponType.HAMMER,
)  # 170 to 182


def suntzu_weapon_types(obj: ObjectTemplate) -> None:
    """Weapons with CWG-SunTzu's weapon types (170-182) get today's."""
    old = obj.value[VAL_WEAPON_SKILL]
    if obj.type_flag != ItemType.WEAPON or old <= 169:
        return
    now = _SUNTZU[old - 170] if old - 170 < len(_SUNTZU) else WeaponType.UNDEFINED
    mud_log(f"Converted weapon from [{old}] to [{now.id}].")
    obj.value[VAL_WEAPON_SKILL] = now.id


def drink_container_weight(obj: ObjectTemplate) -> None:
    """A drink container or fountain weighs more than what it holds."""
    if obj.type_flag in (ItemType.DRINK_CONTAINER, ItemType.FOUNTAIN) and obj.weight < obj.value[VAL_DRINKCON_HOWFULL]:
        obj.weight = obj.value[VAL_DRINKCON_HOWFULL] + 5


def portal_timer(obj: ObjectTemplate) -> None:
    """A portal never times out."""
    if obj.type_flag == ItemType.PORTAL:
        obj.timer = -1


def object_charm_cleared(obj: ObjectTemplate, vnum: obj_vnum) -> None:
    """No object charms who wears it."""
    if AffFlag.CHARM in obj.bitvector:
        mud_log(f"SYSERR: Object #{vnum} has reserved bit AFF_CHARM set.")
        set_flag(obj, AffFlag.CHARM, False)
