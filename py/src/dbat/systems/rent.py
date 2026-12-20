"""Players' objects in their rent files, as libs/dbat/src/db/objsave.cpp: what the game does as it saves and loads them
(the files are dbat.storage.rent's). (Renting at a receptionist, and the !RENT extractions it makes, come with the
commands, P5.)

A rent file (plrobjs/<bucket>/<name>.new) is a header line, "<rent code> <when> <cost> <gold> <bank> <items>", then
the objects' records (dbat.legacy.object_records).
"""

from __future__ import annotations

from dbat.commands.objects import name_from_drinkcon, name_to_drinkcon
from dbat.consts import (
    LOC_INVENTORY,
    VAL_DRINKCON_HOWFULL,
    AdminLevel,
    ConnectionState,
    ExtraFlag,
    ItemType,
    LogLevel,
    PlayerFlag,
    Rent,
    WearFlag,
    WearSlot,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.objects import check_unique_id
from dbat.storage import rent as rent_files
from dbat.storage.players import save_player
from dbat.structs import GameWorld
from dbat.systems.class_ import invalid_class
from dbat.util.asserts import nn
from dbat.util.log import mudlog
from dbat.vnum import obj_vnum, raw_or_none

__all__ = ["auto_equip", "rent_out", "save_belongings", "save_changed_players", "unpack_rented"]


# AutoEQ by Burkhard Knopf <burkhard.knopf@informatik.tu-clausthal.de>: each worn position, and the wear flag an
# object needs to go back on there (None: it goes on whatever it is)
_WEAR_FITS: dict[WearSlot, WearFlag | None] = {
    WearSlot.FINGER_RIGHT: WearFlag.FINGER,
    WearSlot.FINGER_LEFT: WearFlag.FINGER,
    WearSlot.NECK_1: WearFlag.NECK,
    WearSlot.NECK_2: WearFlag.NECK,
    WearSlot.BODY: WearFlag.BODY,
    WearSlot.HEAD: WearFlag.HEAD,
    WearSlot.LEGS: WearFlag.LEGS,
    WearSlot.FEET: WearFlag.FEET,
    WearSlot.HANDS: WearFlag.HANDS,
    WearSlot.ARMS: WearFlag.ARMS,
    WearSlot.ABOUT: WearFlag.ABOUT,
    WearSlot.WAIST: WearFlag.WAIST,
    WearSlot.WRIST_RIGHT: WearFlag.WRIST,
    WearSlot.WRIST_LEFT: WearFlag.WRIST,
    WearSlot.WIELD: WearFlag.WIELD,
    WearSlot.OFFHAND: None,
    WearSlot.EYE: WearFlag.EYE,
    WearSlot.BACKPACK: WearFlag.PACK,
    WearSlot.SHOULDERS: WearFlag.SH,
    WearSlot.EAR_RIGHT: WearFlag.EAR,
    WearSlot.EAR_LEFT: WearFlag.EAR,
}


def auto_equip(ch: Character, obj: Object, location: int) -> None:
    # Lots of checks...
    g = ch.world
    if location > 0:  # Was wearing it.
        j = WearSlot.by_id(location - 1)
        if j == WearSlot.LIGHT:
            j = WearSlot.OFFHAND
        elif j == WearSlot.SHIELD:
            if WearFlag.SHIELD not in obj.wear_flags:
                location = LOC_INVENTORY
            j = WearSlot.OFFHAND
        elif j in _WEAR_FITS:
            needs = _WEAR_FITS[j]
            if needs is not None and needs not in obj.wear_flags:  # not fitting :(
                location = LOC_INVENTORY
        else:
            location = LOC_INVENTORY

        if j is not None and location > 0:  # Wearable.
            if ch.equipment[j] is None:
                # Check the characters's alignment to prevent them from being zapped through the auto-equipping.
                if obj.forbids_alignment_of(ch) or invalid_class(ch, obj):
                    location = LOC_INVENTORY
                else:
                    ch.equipment.equip(obj, j)
            else:  # Oops, saved a player with double equipment?
                mudlog(
                    g,
                    LogLevel.BRIEF,
                    AdminLevel.IMMORTAL,
                    True,
                    f"SYSERR: autoeq: '{ch.display_name()}' already equipped in position {location}.",
                )
                location = LOC_INVENTORY
    if location <= 0:  # Inventory
        ch.inventory.add(obj)


def save_belongings(ch: Character) -> None:
    if ch.is_npc():
        return
    if rent_files.write_rent(ch, Rent.CRASH, 0, "crashsave"):
        set_flag(ch, PlayerFlag.CRASH, False)


def unpack_rented(ch: Character, temp: Object, locate: int) -> None:
    """An object of ch's as it loads from their rent file: given its unique id, its drink named, made breakable if it
    is one of the two that mustn't be, and put on ch where they wore it (or carried)."""
    check_unique_id(temp)
    temp.add_unique_id()
    if temp.type_flag == ItemType.DRINK_CONTAINER:
        name_from_drinkcon(temp)
        if temp.value[VAL_DRINKCON_HOWFULL] != 0:
            name_to_drinkcon(temp, temp.liquid())
    if temp.item_number in (obj_vnum(20099), obj_vnum(20098)) and ExtraFlag.UNBREAKABLE in temp.extra_flags:
        set_flag(temp, ExtraFlag.UNBREAKABLE, False)
    auto_equip(ch, temp, locate)


def _is_unrentable(obj: Object | None) -> bool:
    if obj is None:
        return False
    return (
        has_flag(obj, ExtraFlag.NORENT)
        or obj.cost_per_day < 0
        or (raw_or_none(obj.item_number) <= -1 and not has_flag(obj, ExtraFlag.UNIQUE_SAVE))
    )


def _extract_from(g: GameWorld, ids: list[int], unrentable_only: bool) -> None:
    """The objects of ids, each after what it contains and after the later ones, as the C++'s recursion along the list
    does: every one's contents first, in order, then the objects from the last back (all, or the unrentable)."""

    objs: list[Object | None] = []
    for id_ in ids:
        obj = g.objects.find(id_)
        if obj is not None:
            _extract_from(g, obj.contains.ids(), unrentable_only)
        objs.append(obj)
    for obj in reversed(objs):
        if obj is not None and (not unrentable_only or _is_unrentable(obj)):
            obj.extract()


def _extract_objs(g: GameWorld, obj: Object | None) -> None:
    """Extracts obj after what it contains."""

    if obj is not None:
        _extract_from(g, obj.contains.ids(), False)
        obj.extract()


def _extract_norents(g: GameWorld, obj: Object | None) -> None:

    if obj is not None:
        _extract_from(g, obj.contains.ids(), True)
        if _is_unrentable(obj):
            obj.extract()


def _extract_norent_eq(ch: Character) -> None:

    g = ch.world
    for j in WearSlot:
        worn = ch.equipment[j]
        if worn is None:
            continue
        if _is_unrentable(worn):
            ch.inventory.add(ch.equipment.unequip(j))
        else:
            _extract_norents(g, worn)


def rent_out(ch: Character, cost: int) -> None:
    """ch's things saved as they rent (or quit), the unrentable thrown away first, and then all taken from the game."""
    g = ch.world
    if ch.is_npc():
        return
    _extract_norent_eq(ch)
    _extract_from(g, ch.carrying.ids(), True)
    if not rent_files.write_rent(ch, Rent.RENTED, cost, "rentsave"):
        return
    for j in WearSlot:
        if ch.equipment[j] is not None:
            _extract_objs(g, ch.equipment[j])
    _extract_from(g, ch.carrying.ids(), False)


def save_changed_players(g: GameWorld) -> None:
    """(The receptionist's) Everyone playing whose things changed has them, and themselves, saved."""

    for d in g.each_connection():
        if d.state == ConnectionState.PLAYING and not nn(d.character).is_npc():
            ch = nn(d.character)
            if has_flag(ch, PlayerFlag.CRASH):
                save_belongings(ch)
                save_player(ch)
                set_flag(ch, PlayerFlag.CRASH, False)


def autosave(g: GameWorld) -> None:
    """The heartbeat's each minute: once the configured minutes have passed, everyone whose things changed and every
    house saved."""
    from dbat.net.resume import note_resume_rooms
    from dbat.storage.houses import save_all_houses
    from dbat.storage.structures import save_changed_structures

    g.mins_since_crashsave += 1
    if g.mins_since_crashsave >= g.config_info.csd.autosave_time:
        g.mins_since_crashsave = 0
        save_changed_players(g)
        note_resume_rooms(g)
        save_all_houses(g)
        save_changed_structures(g)
