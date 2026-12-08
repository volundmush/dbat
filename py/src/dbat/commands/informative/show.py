"""Showing objects and characters to a viewer, as libs/dbat/src/commands/informative/show.cpp (split from
act.informative.c): an object as it lies, is carried or is examined, a list of them, a character as looked at, and
the people in a room."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import (
    MAX_SPELLS,
    VAL_ALL_HEALTH,
    VAL_ALL_MAXHEALTH,
    VAL_CORPSE_HEAD,
    VAL_CORPSE_LARM,
    VAL_CORPSE_LLEG,
    VAL_CORPSE_RARM,
    VAL_CORPSE_RLEG,
    VAL_FOOD_FOODVAL,
    VAL_LIGHT_HOURS,
    VAL_MATURITY,
    VAL_SCROLL_SPELL1,
    VAL_WATERLEVEL,
    AdminFlag,
    AdminLevel,
    AffFlag,
    AttackType,
    ContainerFlag,
    Direction,
    DistinguishingFeature,
    ExtraFlag,
    HairLength,
    ItemType,
    Limb,
    Material,
    MobFlag,
    ObjectDisplay,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    Sector,
    Sex,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    clampHealth,
)
from dbat.entities.flags import has_flag
from dbat.entities.iterate import char_list_from, obj_list_from
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import room_is_dark, room_sect
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.registry import id_list
from dbat.skills import Skill, Spell, label_of
from dbat.storage.players import intro_known
from dbat.structs import obj_vnum, room_vnum
from dbat.systems.boards import board_vnum_of, show_board
from dbat.systems.races import get_size, wield_type
from dbat.systems.spell_parser import skill_name
from dbat.systems.spells import roll_resisted
from dbat.util.asserts import nn
from dbat.util.formatting import as_pointer, str_format
from dbat.util.log import mud_log
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import AN, add_commas, str_eq_nocase, upper_first
from dbat.vnum import opt_gt, opt_le, raw_or_none

__all__ = [
    "diag_char_to_char",
    "diag_obj_to_char",
    "display_scroll",
    "display_spells",
    "list_char_to_char",
    "list_obj_to_char",
    "look_at_char",
    "show_obj_modifiers",
    "show_obj_to_char",
]


# A plant in a planter, by its maturity (then its water hours)
_GROWING = (
    "@wA @G{}@y seed@w has been planted here.",
    "@wA very young @G{}@w has sprouted from a planter here.",
    "@wA half grown @G{}@w is in a planter here.",
    "@wA mature @G{}@w is growing in a planter here.",
    "@wA mature @G{}@w is flowering in a planter here.",
    "@wA mature @G{}@w that is close to harvestable is here.",
    "@wA @Rharvestable @G{}@w is in the planter here.",
)


def _see_plant(obj: Object, ch: Character) -> None:
    water = obj.value[VAL_WATERLEVEL]
    if water >= 0:
        maturity = obj.value[VAL_MATURITY]
        if 0 <= maturity < len(_GROWING):
            ch.send(_GROWING[maturity] + " @D(@C{:d} Water Hours@D)@n\r\n", obj.short_description, water)
    elif water > -4:
        ch.send("@yA @G{}@y that is looking a bit @rdry@y, is here.@n\r\n", obj.short_description)
    elif water > -10:
        ch.send("@yA @G{}@y that is looking extremely @rdry@y, is here.@n\r\n", obj.short_description)
    else:
        ch.send("@yA @G{}@y that is completely @rdead@y and @rwithered@y, is here.@n\r\n", obj.short_description)


# A crafted thing's quality, by its value 0
_QUALITY = ("@RC", "@RC", "@RC+", "@yC++", "@yB", "@CB+", "@CB++", "@CA", "@GA+")
# A growing plant's tag, by its maturity
_MATURITY_TAGS = (
    " @D[@ySeed@D]@n",
    " @D[@GSprout@D]@n",
    " @D[@GYoung@D]@n",
    " @D[@GMature@D]@n",
    " @D[@GBudding@D]@n",
    "@D[@GClose Harvest@D]@n",
    "@D[@gHarvest@D]@n",
)


def display_spells(ch: Character, obj: Object) -> None:
    ch.send("The spellbook contains the following spells:\r\n")
    ch.send("@c---@wSpell Name@c------------------------------------@w# of pages@c-----@n\r\n")
    for spell in obj.spellbook:
        if spell.spellname != 0:
            if spell.spellname > MAX_SPELLS:
                continue
            ch.send("@y{:<20}@n					[@R{:>2d}@n]\r\n", label_of(spell.spellname), spell.pages)


def display_scroll(ch: Character, obj: Object) -> None:
    ch.send("The scroll contains the following spell:\r\n")
    ch.send("@c---@wSpell Name@c---------------------------------------------------@n\r\n")
    ch.send("@y{:<20}@n\r\n", skill_name(obj.value[VAL_SCROLL_SPELL1]))
    return


_WEAPON_KINDS: dict[AttackType | None, str] = {
    AttackType.SLASH: "Sword",
    AttackType.PIERCE: "Dagger",
    AttackType.STAB: "Spear",
    AttackType.CRUSH: "Club",
    AttackType.BLAST: "Gun",
}

# A buried object's mound, by its weight: the first it weighs less than, else the last
_MOUNDS = ((10, "small mound of"), (50, "medium sized mound of"), (1000, "large mound of"))

# A corpse's limbs, as its look tells them: (its value, the limb's name)
_CORPSE_LIMBS = (
    (VAL_CORPSE_RARM, "right arm"),
    (VAL_CORPSE_LARM, "left arm"),
    (VAL_CORPSE_RLEG, "right leg"),
    (VAL_CORPSE_LLEG, "left leg"),
)

_VEHICLE_HATCHES = obj_vnum(19199)  # vehicles past this have a hatch, not a door


def show_obj_to_char(obj: Object, ch: Character, mode: ObjectDisplay) -> None:
    """obj shown to ch: as it lies in the room (LONG), as a line of a list (SHORT), or looked at closely (ACTION)."""
    g = obj.world
    if not obj or not ch:
        mud_log("SYSERR: NULL pointer in show_obj_to_char(): obj={} ch={}", as_pointer(obj), as_pointer(ch))
        return
    spotted = ch.skill(Skill.SPOT) > rand_number(g, 20, 110)
    match mode:
        case ObjectDisplay.LONG:
            if not _show_obj_long(obj, ch, spotted):
                return
        case ObjectDisplay.SHORT:
            _show_obj_short(obj, ch)
        case ObjectDisplay.ACTION:
            if not _show_obj_closely(obj, ch):
                return
    if show_obj_modifiers(obj, ch) or (mode != ObjectDisplay.ACTION):
        ch.send("\r\n")


def _show_obj_long(obj: Object, ch: Character, spotted: bool) -> bool:
    """obj as it lies in the room; False if it shows nothing more (not even the line's end)."""
    g = obj.world
    if obj.description.startswith(".") and (ch.is_npc() or not has_flag(ch, PrefFlag.HOLYLIGHT)):
        return False
    if obj.type_flag == ItemType.VEHICLE and ch.in_room == room_vnum(obj.value[(0)]):
        return False
    if obj.sitting and ch.admlevel < AdminLevel.IMMORTAL:
        return False
    if obj.sitting and ch.admlevel >= AdminLevel.IMMORTAL:
        ch.send("@D(@YBeing Used@D)@w")
    if obj.type_flag == ItemType.PLANT and (
        has_flag(g.room(obj.in_room), RoomFlag.GARDEN1) or has_flag(g.room(obj.in_room), RoomFlag.GARDEN2)
    ):
        _see_plant(obj, ch)
        return False
    if has_flag(obj, ExtraFlag.BURIED):
        _show_buried(obj, ch, spotted)
        return False
    if obj_get_vnum(obj) == obj_vnum(11):
        ch.send("@wA gravity generator, set to {}x gravity, is built here", add_commas(obj.weight))
    elif obj_get_vnum(obj) == obj_vnum(79):
        ch.send(
            "@wA @cG@Cl@wa@cc@Ci@wa@cl @wW@ca@Cl@wl @D[@C{}@D]@w is blocking access to the @G{}@w direction",
            add_commas(obj.weight),
            Direction.label_of(obj.cost),
        )
    else:
        return _show_obj_lying(obj, ch)
    return True


def _show_buried(obj: Object, ch: Character, spotted: bool) -> None:
    """A buried object's mound, if ch spotted it."""
    g = obj.world
    if obj.is_corpse():
        bury = "recent grave covered by"
    else:
        bury = next((mound for under, mound in _MOUNDS if obj.weight < under), "gigantic mound of")
    if spotted and room_sect(g, obj.in_room) != Sector.DESERT:
        ch.send("@yA {} soft dirt is here.@n\r\n", bury)
    elif spotted:
        ch.send("@YA {} soft sand is here.@n\r\n", bury)


def _show_obj_lying(obj: Object, ch: Character) -> bool:
    """An ordinary object lying in the room: its vnum to a builder, its description or posting, and whether it's open,
    locked or eaten; False for a posting on something else (nothing more shown)."""
    ch.send("@w")
    if not ch.is_npc() and has_flag(ch, PrefFlag.ROOMFLAGS) and (obj.posted_to is None or obj.posttype <= 0):
        ch.send("@D[@G{:d}@D]@w ", raw_or_none(obj_get_vnum(obj)))
        if obj.script and obj.proto_script:
            ch.send("@D[@wT{:d}@D]@w ", obj.proto_script[0])
    if obj.posttype > 0:
        if obj.posted_to:
            return False
        ch.send("{}@w, has been posted here.@n", obj.short_description)
    else:
        ch.send("{}@n", obj.description)
    closed = has_flag(obj, ContainerFlag.CLOSED)
    if obj.type_flag == ItemType.VEHICLE and not closed:
        if opt_gt(obj_get_vnum(obj), _VEHICLE_HATCHES):
            ch.send("\r\n@c...its outer hatch is open@n")
        elif opt_le(obj_get_vnum(obj), _VEHICLE_HATCHES):
            ch.send("\r\n@c...its door is open@n")
    if obj.type_flag == ItemType.CONTAINER and not obj.is_corpse() and not has_flag(obj, ExtraFlag.SHEATH):
        ch.send(". @D[@rclosed@D]@n" if closed else ". @D[@G-open-@D]@n")
    if obj.type_flag == ItemType.HATCH:
        ch.send(", it is closed" if closed else ", it is open")
        ch.send(" and locked@n" if has_flag(obj, ContainerFlag.LOCKED) else "@n")
    if obj.type_flag == ItemType.FOOD and obj.value[VAL_FOOD_FOODVAL] < obj.foob:
        ch.send(", and it has been ate on@n")
    return True


def _show_obj_short(obj: Object, ch: Character) -> None:
    """obj as a line of a list: its name, with tags for its state."""
    if not ch.is_npc() and has_flag(ch, PrefFlag.ROOMFLAGS):
        ch.send("[{:d}] ", raw_or_none(obj_get_vnum(obj)))
        if obj.script and obj.proto_script:
            ch.send("[T{:d}] ", obj.proto_script[0])
    if has_flag(ch, PrefFlag.IHEALTH):
        ch.send("@D<@gH@D: @C{:d}@D>@w {}", obj.value[VAL_ALL_HEALTH], obj.short_description)
    else:
        ch.send("{}", obj.short_description)
    if obj.type_flag == ItemType.FOOD and obj.value[VAL_FOOD_FOODVAL] < obj.foob:
        ch.send(", and it has been ate on.@n")
    if obj_get_vnum(obj) == obj_vnum(255):
        quality = obj.value[0]
        if 0 <= quality < len(_QUALITY):
            ch.send(" @D[@wQuality {}@D]@n", _QUALITY[quality])
    if obj_get_vnum(obj) == obj_vnum(3424):
        ch.send(" @D[@bInk Remaining@D: @w{:d}@D]@n", obj.value[(6)])
    if obj_get_vnum(obj) == obj_vnum(3423):
        ch.send(" @D[@B{:d}@D/@B24 Inks@D]@n", obj.value[(6)])
    if has_flag(obj, ExtraFlag.THROW):
        ch.send(" @D[@RThrow Only@D]@n")
    if obj.type_flag == ItemType.PLANT and not has_flag(obj, ExtraFlag.MATURE):
        if obj.value[VAL_WATERLEVEL] < -9:
            ch.send("@D[@RDead@D]@n")
        else:
            maturity = obj.value[VAL_MATURITY]
            if 0 <= maturity < len(_MATURITY_TAGS):
                ch.send(_MATURITY_TAGS[maturity])
    if obj.type_flag == ItemType.CONTAINER and not obj.is_corpse() and not has_flag(obj, ExtraFlag.SHEATH):
        ch.send(" @D[@rclosed@D]@n" if has_flag(obj, ContainerFlag.CLOSED) else " @D[@G-open-@D]@n")
    if has_flag(obj, ExtraFlag.DUPLICATE):
        ch.send(" @D[@YDuplicate@D]@n")


def _show_obj_closely(obj: Object, ch: Character) -> bool:
    """obj looked at closely: what it holds or says by its kind, then (most kinds) its weapon type, condition, material
    and weight; False if it shows nothing more."""
    match obj.type_flag:
        case ItemType.NOTE:
            if obj.action_description:
                ch.send(str_format("There is something written on it:\r\n\r\n{}", obj.action_description))
            else:
                ch.send("There appears to be nothing written on it.\r\n")
            return False
        case ItemType.BOARD:
            show_board(board_vnum_of(obj), ch)
        case ItemType.CONTROL:
            fuel = obj.value[(2)]
            ch.send("@RFUEL@D: {}{}@n\r\n", "@G" if fuel >= 200 else ("@Y" if fuel >= 100 else "@r"), add_commas(fuel))
        case ItemType.DRINK_CONTAINER:
            ch.send("It looks like a drink container.\r\n")
        case ItemType.LIGHT:
            if obj.value[VAL_LIGHT_HOURS] == -1:
                ch.send("Light Cycles left: Infinite\r\n")
            else:
                ch.send("Light Cycles left: [{:d}]\r\n", obj.value[VAL_LIGHT_HOURS])
        case ItemType.FOOD:
            _show_food_condition(obj, ch)
        case ItemType.SPELLBOOK:
            ch.send("It looks like an arcane tome.\r\n")
            display_spells(ch, obj)
        case ItemType.SCROLL:
            ch.send("It looks like an arcane scroll.\r\n")
            display_scroll(ch, obj)
        case ItemType.VEHICLE:
            if opt_gt(obj_get_vnum(obj), _VEHICLE_HATCHES):
                _door_syntax(ch, "hatch", "Enter hatch")
            else:
                _door_syntax(ch, "door", "Enter door")
        case ItemType.HATCH:
            if opt_gt(obj_get_vnum(obj), _VEHICLE_HATCHES):
                _door_syntax(ch, "hatch", "Leave@n")
            else:
                _door_syntax(ch, "door", "Enter door")
        case ItemType.WINDOW:
            from dbat.commands.informative.look import look_out_window

            look_out_window(ch, obj.name)
            return False
        case _:
            if obj.is_corpse():
                _show_corpse_condition(obj, ch)
            else:
                ch.send("You see nothing special..\r\n")
    if obj.type_flag == ItemType.WEAPON:
        kind = _WEAPON_KINDS.get(obj.attack_type(), "Brawling")
        ch.send("The weapon type of {}@n is '{}'.\r\n", obj.short_description, kind)
        ch.send("You could wield it {}.\r\n", wield_type(get_size(ch), obj).label)
    diag_obj_to_char(obj, ch)
    ch.send("It appears to be made of {}, and weighs {}", Material.label_of(obj.value[(7)]), add_commas(obj.weight))
    return True


def _door_syntax(ch: Character, door: str, last: str) -> None:
    """How to work a vehicle's or a hatch's door."""
    for verb in ("Unlock", "Open", "Close"):
        ch.send("@YSyntax@D: @C" + verb + " " + door + "\r\n")
    ch.send("@YSyntax@D: @C" + last + "\r\n")


def _show_food_condition(obj: Object, ch: Character) -> None:
    """How much of a food is left (quirk S3: some lines lack their line ending)."""
    left = obj.value[VAL_FOOD_FOODVAL]
    if obj.foob >= 4:
        if left < obj.foob / 4:
            ch.send("Condition of the food: Almost gone.\r\n")
        elif left < obj.foob / 2:
            ch.send("Condition of the food: Half Eaten.")
        elif left < obj.foob:
            ch.send("Condition of the food: Partially Eaten.")
        elif left == obj.foob:
            ch.send("Condition of the food: Whole.")
    elif obj.foob > 0:
        if left < obj.foob:
            ch.send("Condition of the food: Almost gone.")
        elif left == obj.foob:
            ch.send("Condition of the food: Whole.")
    else:
        ch.send("Condition of the food: Insignificant.")


def _show_corpse_condition(obj: Object, ch: Character) -> None:
    """What a corpse is missing, or has broken."""
    mention = False
    ch.send("This corpse has ")
    if obj.value[VAL_CORPSE_HEAD] == 0:
        ch.send("no head,")
        mention = True
    for value, limb in _CORPSE_LIMBS:
        if obj.value[value] == 0:
            ch.send("no " + limb + ", ")
            mention = True
        elif obj.value[value] == 2:
            ch.send("a broken " + limb + ", ")
            mention = True
    ch.send("and is dead." if mention else "nothing missing from it but life.")
    ch.send("\r\n")


def show_obj_modifiers(obj: Object, ch: Character) -> bool:
    g = obj.world
    found = False
    if has_flag(obj, ExtraFlag.INVISIBLE):
        ch.send(" (invisible)")
        found = True
    if has_flag(obj, ExtraFlag.BLESS) and has_flag(ch, AffFlag.DETECT_ALIGN):
        ch.send(" ..It glows blue!")
        found = True
    if has_flag(obj, ExtraFlag.MAGIC) and has_flag(ch, AffFlag.DETECT_MAGIC):
        ch.send(" ..It glows yellow!")
        found = True
    if has_flag(obj, ExtraFlag.GLOW):
        ch.send(" @D(@GGlowing@D)@n")
        found = True
    if has_flag(obj, ExtraFlag.HOT):
        ch.send(" @D(@RHOT@D)@n")
        found = True
    if has_flag(obj, ExtraFlag.HUM):
        ch.send(" @D(@RHumming@D)@n")
        found = True
    if has_flag(obj, ExtraFlag.SLOT2):
        if has_flag(obj, ExtraFlag.SLOT_ONE) and not has_flag(obj, ExtraFlag.SLOTS_FILLED):
            ch.send(" @D[@m1/2 Tokens@D]@n")
        elif has_flag(obj, ExtraFlag.SLOTS_FILLED):
            ch.send(" @D[@m2/2 Tokens@D]@n")
        else:
            ch.send(" @D[@m0/2 Tokens@D]@n")
        found = True
    if has_flag(obj, ExtraFlag.SLOT1):
        if has_flag(obj, ExtraFlag.SLOTS_FILLED):
            ch.send(" @D[@m1/1 Tokens@D]@n")
        else:
            ch.send(" @D[@m0/1 Tokens@D]@n")
        found = True
    if obj.kicharge > 0:
        num = (obj.distance * 20) + rand_number(g, 1, 5)
        ch.send(" {:d} meters away", num)
        found = True
    if has_flag(obj, ExtraFlag.CUSTOM):
        ch.send(" @D(@YCUSTOM@D)@n")
    if has_flag(obj, ExtraFlag.RESTRING):
        ch.send(" @D(@R{}@D)@n", obj.name if ch.admlevel >= AdminLevel.IMMORTAL else "*")
    if has_flag(obj, ExtraFlag.BROKEN):
        if obj.material() is Material.STEEL or obj.material() is Material.MITHRIL or obj.material() is Material.METAL:
            ch.send(", and appears to be twisted and broken.")
        elif obj.material() is Material.WOOD:
            ch.send(", and is broken into hundreds of splinters.")
        elif obj.material() is Material.GLASS:
            ch.send(", and is shattered on the ground.")
        elif obj.material() is Material.STONE:
            ch.send(", and is a pile of rubble.")
        else:
            ch.send(", and is broken.")
        found = True
    else:
        if obj.type_flag != ItemType.BOARD:
            if obj.type_flag != ItemType.CONTAINER:
                ch.send(".")
            if not ch.is_npc() and obj.posted_to and obj.posttype <= 0:
                obj2 = obj.posted_to
                dvnum = ""
                dvnum = str_format("@D[@G{:d}@D] @w", raw_or_none(obj_get_vnum(obj2)))
                ch.send(
                    "\n...{}{} has been posted to it.",
                    dvnum if has_flag(ch, PrefFlag.ROOMFLAGS) else "",
                    nn(obj2).short_description,
                )
        found = True
    return found


def list_obj_to_char(list_: id_list, ch: Character, mode: ObjectDisplay, show: bool) -> None:
    g = ch.world
    found = False
    # Loop through all objects in the list
    for i in g.objects_in(list_):
        if not i.description:
            continue
        if str_eq_nocase(i.description, "undefined"):
            continue
        num = 0
        d = i
        if g.config_info.play.stack_objs:

            def stacks(j: Object, i: Object = i) -> bool:
                return (
                    (str_eq_nocase(j.short_description, i.short_description)
                     and str_eq_nocase(j.description, i.description))
                    and j.item_number == i.item_number
                    and ((has_flag(j, ExtraFlag.BROKEN) and has_flag(i, ExtraFlag.BROKEN))
                         or (not has_flag(j, ExtraFlag.BROKEN) and not has_flag(i, ExtraFlag.BROKEN)))
                    and (j.sitting is None and i.sitting is None)
                    and j.value[(6)] == i.value[(6)]
                    and ((j.type_flag != ItemType.PLANT and i.type_flag != ItemType.PLANT)
                         or (j.type_flag == ItemType.PLANT and i.type_flag == ItemType.PLANT
                             and j.value[VAL_MATURITY] == i.value[VAL_MATURITY]
                             and j.value[VAL_WATERLEVEL] == i.value[VAL_WATERLEVEL]))
                    and ((not has_flag(j, ExtraFlag.DUPLICATE) and not has_flag(i, ExtraFlag.DUPLICATE))
                         or (has_flag(j, ExtraFlag.DUPLICATE) and has_flag(i, ExtraFlag.DUPLICATE)))
                    and (j.posttype == 0 and i.posttype == 0)
                    and (j.fellow_wall is None and i.fellow_wall is None)
                    and ((j.value[(0)] == i.value[(0)] and obj_get_vnum(j) == obj_vnum(255)
                          and obj_get_vnum(i) == obj_vnum(255))
                         or (obj_get_vnum(j) != obj_vnum(255) and obj_get_vnum(i) != obj_vnum(255)))
                )  # fmt: skip

            # an earlier copy has already been shown, with the count
            if next((j for j in g.objects_in(list_) if j is i or stacks(j)), None) is not i:
                continue
            for j in obj_list_from(g, list_, i):
                if stacks(j) and ch.can_see_object(j):
                    num += 1
                    if d is i and not ch.can_see_object(d):
                        d = j
        if (ch.can_see_object(d) and ((not d.description.startswith(".")
                                             and not d.short_description.startswith("."))
                                            or has_flag(ch, PrefFlag.HOLYLIGHT))) or d.type_flag == ItemType.LIGHT:  # fmt: skip
            if num > 1:
                ch.send("@D(@Rx@Y{:>2d}@D)@n ", num)
            show_obj_to_char(d, ch, mode)
            found = True
    if not found and show:
        ch.send(" Nothing.\r\n")


_OBJ_DIAGNOSIS = (
    (100, "is in excellent condition."),
    (90, "has a few scuffs."),
    (75, "has some small scuffs and scratches."),
    (50, "has quite a few scratches."),
    (30, "has some big nasty scrapes and scratches."),
    (15, "looks pretty damaged."),
    (0, "is in awful condition."),
    (-1, "is in need of repair."),
)


def diag_obj_to_char(obj: Object, ch: Character) -> None:
    objs = obj.short_description_for(ch)
    max_health = obj.value[VAL_ALL_MAXHEALTH]
    percent = 100 * obj.value[VAL_ALL_HEALTH] // max_health if max_health > 0 else 0  # How could MAX_HIT be < 1??
    ar_index = 0
    while _OBJ_DIAGNOSIS[ar_index][0] >= 0:
        if percent >= _OBJ_DIAGNOSIS[ar_index][0]:
            break
        ar_index += 1
    ch.send("\r\n{} {}\r\n", upper_first(objs), _OBJ_DIAGNOSIS[ar_index][1])


_CHAR_DIAGNOSIS = (
    (100, "@wis in @Gexcellent@w condition."),
    (90, "@whas a few @Rscratches@w."),
    (80, "@whas some small @Rwounds@w and @Rbruises@w."),
    (70, "@whas quite a few @Rwounds@w."),
    (60, "@whas some big @rnasty wounds@w and @Rscratches@w."),
    (50, "@wlooks pretty @rhurt@w."),
    (40, "@wis mainly @rinjured@w."),
    (30, "@wis a @rmess@w of @rinjuries@w."),
    (20, "@wis @rstruggling@w to @msurvive@w."),
    (10, "@wis in @mawful condition@w."),
    (0, "@Ris barely alive.@w"),
    (-1, "@ris nearly dead.@w"),
)


def diag_char_to_char(i: Character, ch: Character) -> None:
    percent = int(clampHealth(i.health) * 100.0)
    ar_index = 0
    while _CHAR_DIAGNOSIS[ar_index][0] >= 0:
        if percent >= _CHAR_DIAGNOSIS[ar_index][0]:
            ch.send("{}\r\n", _CHAR_DIAGNOSIS[ar_index][1])
            return
        ar_index += 1


# A player's limbs as they're looked at: (limb, its label, the flag that keeps it from looking whole (quirk: the
# right leg's is the left arm's cybernetic flag), its cybernetic flag, its "Missing." line's padding)
_LIMB_LINES = (
    (Limb.RIGHT_ARM, "Right Arm   ", PlayerFlag.CRARM, PlayerFlag.CRARM, "            "),
    (Limb.LEFT_ARM, "Left Arm    ", PlayerFlag.CLARM, PlayerFlag.CLARM, "            "),
    (Limb.RIGHT_LEG, "Right Leg   ", PlayerFlag.CLARM, PlayerFlag.CRLEG, "            "),
    (Limb.LEFT_LEG, "Left Leg    ", PlayerFlag.CLLEG, PlayerFlag.CLLEG, "             "),
)
_BODY_HAS = "@GHas.                 "
_BODY_MISSING = "@rMissing.             "

# How much older one looks than another, by the years between them
_AGE_GAPS = (
    (30, "very much"),
    (25, "much"),
    (15, "a good amount"),
    (10, "about a decade"),
    (5, "several years"),
    (2, "a bit"),
)


def _age_gap(older: int, younger: int) -> str | None:
    """How much older the older age looks than the younger, or None if it isn't older."""
    gap = next((words for years, words in _AGE_GAPS if older >= younger + years), None)
    if gap is None and older > younger:
        return "slightly"
    return gap


def look_at_char(i: Character, ch: Character) -> None:
    """ch looking at i: i's description, body, form, appearance, condition, equipment, and a peek at i's things."""
    if not ch.desc:
        return
    if i.description:
        ch.send("{}", i.description)
    if not has_flag(i, MobFlag.JUSTDESC):
        from dbat.commands.informative.look import bringdesc

        bringdesc(ch, i)
    ch.send("\r\n")
    if not i.is_npc():
        _look_body(i, ch)
    ch.send("\r\n")
    if not i.is_npc():
        ch.send("            @D[@mClan        @D: @W{:<20}@D]@n\r\n", "None.")
        ch.send("\r\n         @D----------------------------------------@n\r\n")
        from dbat.commands.informative.status import trans_check

        trans_check(ch, i)
        ch.send("         @D----------------------------------------@n\r\n")
    ch.send("\r\n")
    _look_appears(i, ch)
    if i.is_npc():
        ch.send("is {} sized, and\r\n", get_size(i).label)
    else:
        _look_size(i, ch)
        _look_age(i, ch)
    diag_char_to_char(i, ch)
    if any(ch.can_see_object(eq) for eq in i.equipment) and not ch.is_npc() and not has_flag(ch, PrefFlag.NOEQSEE):
        _look_equipment(i, ch)
    if ch != i and ((ch.skill(Skill.KEEN_SIGHT) and has_flag(ch, AffFlag.SNEAK)) or ch.admlevel):
        _peek_inventory(i, ch)


def _look_body(i: Character, ch: Character) -> None:
    """A player's limbs, head and tail."""
    for limb, label, whole_unless, cybernetic, padding in _LIMB_LINES:
        line = "            @D[@c" + label + "@D: "
        health = i.limb(limb)
        if health >= 50 and not has_flag(i, whole_unless):
            ch.send(line + "@G{:>2d}{}@D/@g100{}        @D]@n\r\n", health, "%", "%")
        elif health > 0 and not has_flag(i, cybernetic):
            ch.send(line + "@rBroken @y{:>2d}{}@D/@g100{} @D]@n\r\n", health, "%", "%")
        elif health > 0:
            ch.send(line + "@cCybernetic @G{:>2d}{}@D/@G100{}@D]@n\r\n", health, "%", "%")
        else:
            ch.send(line + "@rMissing." + padding + "@D]@n\r\n")
    head = _BODY_HAS if has_flag(i, PlayerFlag.HEAD) else _BODY_MISSING
    ch.send("            @D[@cHead        @D: " + head + "@D]@n\r\n")
    tail = None
    if (i.race is Race.SAIYAN or i.race is Race.HALFBREED) and not has_flag(i, PlayerFlag.TAILHIDE):
        tail = _BODY_HAS if has_flag(i, PlayerFlag.STAIL) else _BODY_MISSING
    if i.race is Race.ICER or i.race is Race.BIO:
        tail = _BODY_HAS if has_flag(i, PlayerFlag.TAIL) else _BODY_MISSING
    if tail is not None:
        ch.send("            @D[@cTail        @D: " + tail + "@D]@n\r\n")


def _look_appears(i: Character, ch: Character) -> None:
    """Who i is to ch, and what i looks like: sex and race."""
    if not has_flag(i, PlayerFlag.DISGUISED) and (intro_known(ch, i) == 1 and not i.is_npc()):
        who = ch.introduced_name(i) + " appears"
    elif ch == i or i.is_npc():
        who = upper_first(i.display_name()) + " appears"
    else:
        who = "Appears"
    if i.sex == Sex.NEUTRAL:
        ch.send("{} to be {} {}, ", who, AN(i.apparent_race_name(True)), i.apparent_race_name(False))
    else:
        ch.send("{} to be {} {} {}, ", who, AN(i.male_female()), i.male_female(), i.apparent_race_name(False))


def _look_size(i: Character, ch: Character) -> None:
    """A player's size, height and weight, as their form makes them."""
    icer = i.race is Race.ICER
    if not has_flag(i, PlayerFlag.OOZARU) and (not icer or not i.is_transformed()) and not i.is_giant():
        factors: tuple[float, int] = (1, 1)
    elif icer and (has_flag(i, PlayerFlag.TRANS1) or has_flag(i, PlayerFlag.TRANS2)):
        factors = (3, 4)
    elif icer and has_flag(i, PlayerFlag.TRANS3):
        factors = (1.5, 2)  # (a float height: quirk S2)
    elif icer and has_flag(i, PlayerFlag.TRANS4):
        factors = (2, 3)
    elif has_flag(i, PlayerFlag.OOZARU) or i.is_giant():
        factors = (10, 50)
    else:
        return
    tall, heavy = factors
    ch.send(
        "is {} sized, about {:d}cm tall,\r\nabout {:d}kg heavy,",
        get_size(i).label,
        i.pc_height() * tall,
        i.pc_weight() * heavy,
    )


def _look_age(i: Character, ch: Character) -> None:
    """How much younger or older i looks than ch."""
    if i == ch:
        ch.send(" and ")
    elif (gap := _age_gap(ch.age_years(), i.age_years())) is not None:
        ch.send(" appears to be {} younger than you, and ", gap)
    elif ch.age_years() == i.age_years():
        ch.send(" appears to be the same age as you, and ")
    if (gap := _age_gap(i.age_years(), ch.age_years())) is not None:
        ch.send(" appears to be {} older than you, and ", gap)


def _look_equipment(i: Character, ch: Character) -> None:
    """What i is using that ch can see, slot by slot, with what's sheathed."""
    ch.send("\r\n")
    if not has_flag(i, PlayerFlag.DISGUISED):
        act("$n is using:", False, i, None, ch, act_target(act_to.vict))
    else:
        act("The disguised person is using:", False, i, None, ch, act_target(act_to.vict))
    for slot in WearSlot:
        eq = i.equipment[slot]
        if eq is None or not ch.can_see_object(eq):
            continue
        if slot not in (WearSlot.WIELD, WearSlot.OFFHAND) or not has_flag(i, PlayerFlag.THANDW):
            ch.send("{}", slot.shown)
            show_obj_to_char(eq, ch, ObjectDisplay.SHORT)
            if has_flag(eq, ExtraFlag.SHEATH):
                for thing in eq.inventory:
                    if thing:
                        ch.send("@D  ---- @YSheathed@D ----@c> @n")
                        show_obj_to_char(thing, ch, ObjectDisplay.SHORT)
        else:
            ch.send("@c<@CWielded by B. Hands@c>@n ")
            show_obj_to_char(eq, ch, ObjectDisplay.SHORT)


def _peek_inventory(i: Character, ch: Character) -> None:
    """ch, keen-sighted and sneaking (or an admin), trying to see what i carries."""
    g = i.world
    act("\r\nYou attempt to peek at $s inventory:", False, i, None, ch, act_target(act_to.vict))
    if i.can_see(ch):
        act("$n tries to evaluate what you have in your inventory.", True, ch, None, i, act_target(act_to.vict))
    if ch.skill(Skill.KEEN_SIGHT) > axion_dice(g, 0) and (not i.is_npc() or ch.admlevel >= AdminLevel.BUILDER):
        found = False
        for tmp_obj in i.inventory:
            if ch.can_see_object(tmp_obj) and (
                has_flag(ch, AdminFlag.SEEINV) or (rand_number(g, 0, 20) < ch.total_level())
            ):
                show_obj_to_char(tmp_obj, ch, ObjectDisplay.SHORT)
                found = True
        ch.improve_skill(Skill.KEEN_SIGHT, 1)
        if not found:
            ch.send("You can't see anything.\r\n")
            ch.improve_skill(Skill.KEEN_SIGHT, 1)
    elif not i.is_npc() or ch.admlevel >= AdminLevel.BUILDER:
        act("You are unsure about $s inventory.", False, i, None, ch, act_target(act_to.vict))
        if i.can_see(ch):
            act("$n didn't seem to get a good enough look.", True, ch, None, i, act_target(act_to.vict))
        ch.improve_skill(Skill.KEEN_SIGHT, 1)


# A mob's wounds, as the room sees them, by its health: the first whose most it is at or under
_WOUNDS = (
    (0.1, "@R...Should be DEAD soon.@w"),
    (0.2, "@R...Is on $s last leg.@w"),
    (0.3, "@R...Is absolutely covered in wounds.@w"),
    (0.4, "@R...$s body is in terrible shape.@w"),
    (0.5, "@R...Blood is seeping from the wounds on $s body.@w"),
    (0.6, "@R...Horrible wounds on $s body.@w"),
    (0.7, "@R...Quite a few wounds on $s body.@w"),
    (0.8, "@R...Many wounds on $s body.@w"),
    (0.9, "@R...A few wounds on $s body.@w"),
)


_POSITIONS = (
    " is dead",
    " is mortally wounded",
    " is lying here, incapacitated",
    " is lying here, stunned",
    " is sleeping here",
    " is resting here",
    " is sitting here",
    "!FIGHTING!",
    " is standing here",
)

# How tall or heavy a player looks: (above, word) rungs, the first that the measure is over, else the last word
type _Ladder = tuple[tuple[tuple[int, str], ...], str]
_HEIGHTS_TRUFFLE: _Ladder = (((70, "very tall"), (55, "tall"), (35, "average height")), "short")
_HEIGHTS_GIANT: _Ladder = (((2000, "very tall"), (1800, "tall"), (1500, "average height")), "short")
_HEIGHTS: _Ladder = (((200, "very tall"), (180, "tall"), (150, "average height"), (120, "short")), "very short")
_WEIGHTS_TRUFFLE: _Ladder = (((35, "very heavy"), (25, "heavy"), (15, "average weight")), "welterweight")
_WEIGHTS_GIANT: _Ladder = (
    ((6000, "very heavy"), (5000, "heavy"), (4000, "average weight"), (3000, "lightweight")),
    "welterweight",
)
_WEIGHTS: _Ladder = (
    ((120, "very heavy"), (100, "heavy"), (80, "average weight"), (60, "lightweight")),
    "welterweight",
)


def _rung(measure: int, ladder: _Ladder) -> str:
    rungs, last = ladder
    return next((word for above, word in rungs if measure > above), last)


def _seen_as(ch: Character, other: Character | None, unknown: Callable[[Character], str]) -> str:
    """other's name if ch knows it, else what unknown makes of other."""
    return ch.introduced_name(other) if intro_known(ch, other) == 1 else unknown(nn(other))


def _opponent_name(ch: Character, opponent: Character | None) -> str:
    """Who someone is fighting, as ch sees them (an admin sees everyone's name)."""
    if ch.admlevel:
        return nn(opponent).display_name()
    return _seen_as(ch, opponent, lambda c: c.apparent_race_name(False))


def _list_one_char(i: Character, ch: Character) -> None:
    """i, as a line of ch's look at the room: who and what i is doing, then what surrounds i."""
    if not ch.is_npc() and has_flag(ch, PrefFlag.ROOMFLAGS) and i.is_npc():
        ch.send("@D[@G{:d}@D]@w {}", raw_or_none(i.mob_vnum()), "[TRIG] " if i.script else "")
    if i.is_npc() and i.long_descr and i.position == i.mob_specials.default_pos and not i.fighting:
        _list_mob_at_rest(i, ch)
        return
    if i.is_npc():
        _list_mob_doing(i, ch)
    elif i.race is Race.MAJIN and has_flag(i, AffFlag.LIQUEFIED):
        ch.send("@wSeveral blobs of {} colored goo spread out here.@n\n", i.skin.label)
        return
    else:
        _list_player_name(i, ch)
    count = _list_states(i, ch) if not i.is_npc() or not i.fighting else False
    _list_position(i, ch, count)
    _list_tags(i, ch)
    ch.send("@n\r\n")
    _list_surroundings(i, ch)


def _list_mob_at_rest(i: Character, ch: Character) -> None:
    """A mob in its usual position, not fighting: its long description and what it shows."""
    ch.send("{}", i.long_descr)
    wounds = next((text for most, text in _WOUNDS if i.health <= most), None)
    if wounds is None and i.health < 1.0:
        wounds = "@R...Some slight wounds on $s body.@w"
    if wounds is not None:
        act(wounds, True, i, None, ch, act_target(act_to.vict))
    if opt_gt(i.listenroom, room_vnum(0)):
        eaves = str_format(
            "@w...$e is spying on everything to the @c{}@w.", i.eavesdir.label if i.eavesdir is not None else "\n"
        )
        act(eaves, True, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.FLYING) and i.altitude == 1:
        act("...$e is in the air!", False, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.FLYING) and i.altitude == 2:
        act("...$e is high in the air!", False, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.SANCTUARY) and not i.skill(Skill.AQUA_BARRIER):
        act("...$e has a barrier around $s body!", False, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.FIRESHIELD):
        act("...$e has @rf@Rl@Ya@rm@Re@Ys@w around $s body!", False, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.SANCTUARY) and i.skill(Skill.AQUA_BARRIER):
        act(
            "...$e has a @Gbarrier@w of @cwater@w and @Cki@w around $s body!",
            False,
            i,
            None,
            ch,
            act_target(act_to.vict),
        )
    if not i.is_npc() and has_flag(i, PlayerFlag.SPIRAL):
        act("...$e is spinning in a vortex!", False, i, None, ch, act_target(act_to.vict))
    if i.charge:
        act("...$e has a bright %s aura around $s body!", False, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.METAMORPH):
        act(
            "@w...$e has a dark, @rred@w aura and menacing presence.",
            False,
            i,
            None,
            ch,
            act_target(act_to.vict),
        )
    if has_flag(i, AffFlag.HAYASA):
        act("@w...$e has a soft @cblue@w glow around $s body!", False, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.BLIND):
        act("...$e is groping around blindly!", False, i, None, ch, act_target(act_to.vict))
    if i.is_affected_by(Spell.FAERIE_FIRE):
        act("@m...$e @mis outlined with purple fire!@m", False, i, None, ch, act_target(act_to.vict))
    if i.feature:
        woo = str_format("@C{}@n", i.feature)
        act(woo, False, i, None, ch, act_target(act_to.vict))


def _list_mob_doing(i: Character, ch: Character) -> None:
    """A mob out of its usual position, or fighting: its name and who it's tangled with."""
    name = upper_first(i.short_descr)
    up = i.position != Position.SITTING and i.position != Position.SLEEPING
    if not i.fighting and up:
        ch.send("@w{}", name)
    elif i.grappled and i.grappled == ch:
        ch.send("@w{} is being grappled with by YOU!", name)
    elif i.grappled and i.grappled != ch:
        grappler = _seen_as(ch, i.grappled, lambda c: AN(c.apparent_race_name(True)))
        ch.send("@w{} is being absorbed from by {}!", name, grappler)
    elif i.absorbby and i.absorbby == ch:
        ch.send("@w{} is being absorbed from by YOU!", name)
    elif i.absorbby and i.absorbby != ch:
        absorber = _seen_as(ch, i.absorbby, lambda c: AN(c.apparent_race_name(True)))
        ch.send("@w{} is being absorbed from by {}!", name, absorber)
    elif i.fighting and i.fighting != ch and up and i.is_sparring():
        ch.send("@w{} is sparring with {}!", name, _opponent_name(ch, i.fighting))
    elif i.fighting and i.is_sparring() and i.fighting == ch and up:
        ch.send("@w{} is sparring with you!", name)
    elif i.fighting and i.fighting != ch and up:
        ch.send("@w{} is fighting {}!", name, _opponent_name(ch, i.fighting))
    elif i.fighting and i.fighting == ch and up:
        ch.send("@w{} is fighting YOU!", name)
    elif i.fighting and i.position == Position.SITTING:
        ch.send("@w{} is sitting here.", name)
    elif i.fighting and i.position == Position.SLEEPING:
        ch.send("@w{} is sleeping here.", name)
    else:
        ch.send("@w{}", name)


def _list_player_name(i: Character, ch: Character) -> None:
    """A player as ch knows them: by name, or by what stands out about them, or disguised."""
    if (ch.admlevel >= AdminLevel.IMMORTAL or i.admlevel >= AdminLevel.IMMORTAL) or ch.is_npc():
        ch.send("@w{}", i.name)
    elif has_flag(i, PlayerFlag.DISGUISED):
        ch.send("@wA disguised {} {}", i.male_female(), i.apparent_race_name(False))
    elif intro_known(ch, i) == 1:
        ch.send("@w{}", ch.introduced_name(i))
    else:
        _list_player_feature(i, ch)


def _list_player_feature(i: Character, ch: Character) -> None:
    """A player ch doesn't know, by their distinguishing feature."""
    match i.distfea:
        case DistinguishingFeature.EYE:
            ch.send("@wA {} eyed {} {}", i.eye.label, i.male_female(), i.apparent_race_name(False))
        case DistinguishingFeature.HAIR:
            _list_player_hair(i, ch)
        case DistinguishingFeature.SKIN:
            ch.send("@wA {} skinned {} {}", i.skin.label, i.male_female(), i.apparent_race_name(False))
        case DistinguishingFeature.HEIGHT:
            if i.race is Race.TRUFFLE:
                height = _rung(i.pc_height(), _HEIGHTS_TRUFFLE)
            elif has_flag(i, PlayerFlag.OOZARU) or i.is_giant():
                height = _rung(i.pc_height() * 10, _HEIGHTS_GIANT)
            else:
                height = _rung(i.pc_height(), _HEIGHTS)
            ch.send("@wA {} {} {}", height, i.male_female(), i.apparent_race_name(False))
        case DistinguishingFeature.WEIGHT:
            if i.race is Race.TRUFFLE:
                weight = _rung(i.pc_weight(), _WEIGHTS_TRUFFLE)
            elif has_flag(i, PlayerFlag.OOZARU) or i.is_giant():
                weight = _rung(i.pc_weight() * 50, _WEIGHTS_GIANT)
            else:
                weight = _rung(i.pc_weight(), _WEIGHTS)
            ch.send("@wA {} {} {}", weight, i.male_female(), i.apparent_race_name(False))
        case _:
            pass


def _list_player_hair(i: Character, ch: Character) -> None:
    if i.race is Race.MAJIN:
        ch.send("@wA {} majin, with a {} forelock,", i.male_female(), i.hairl.feature)
    elif i.race is Race.NAMEK:
        ch.send("@wA namek, with {} antennae,", i.hairl.feature)
    elif i.race is Race.ARLIAN:
        ch.send("@wA arlian, with {} antennae,", i.hairl.feature)
    elif i.race is Race.ICER or i.race is Race.DEMON:
        ch.send("@wA {} {}, with {} horns", i.male_female(), i.apparent_race_name(False), i.hairl.feature)
    else:
        hair = str_format("{} {} hair {}", i.hairl.label, i.hairc.label, i.hairs.label)
        ch.send(
            "@wA {} {}, with {}",
            i.male_female(),
            i.apparent_race_name(False),
            "a bald head" if i.hairl is HairLength.BALD else hair,
        )


def _list_states(i: Character, ch: Character) -> bool:
    """What i is up to, each after a comma; whether any was."""
    count = False
    if has_flag(i, AffFlag.INVISIBLE):
        ch.send(", is invisible")
        count = True
    if has_flag(i, AffFlag.ETHEREAL):
        ch.send(", has a halo")
        count = True
    if has_flag(i, AffFlag.HIDE) and i != ch:
        ch.send(", is hiding")
        if i.skill(Skill.HIDE) and not ch.is_npc() and i != ch:
            i.improve_skill(Skill.HIDE, 1)
        count = True
    if i.is_npc():
        return count
    if not i.desc:
        ch.send(", has a blank stare")
        count = True
    if has_flag(i, PlayerFlag.WRITING):
        ch.send(", is writing")
        count = True
    if has_flag(i, PrefFlag.BUILDWALK):
        ch.send(", is buildwalking")
        count = True
    if i.absorbing and i.absorbing != ch:
        ch.send(", is absorbing from {}", nn(i.absorbing).display_name())
        count = True
    if i.grappling and i.grappling != ch:
        ch.send(", is grappling with {}", _seen_as(ch, i.grappling, lambda c: c.unintroduced_description()))
        count = True
    if i.carried_character() and i.carried_character() != ch:
        carried = _seen_as(ch, i.carried_character(), lambda c: c.unintroduced_description())
        ch.send(", is carrying {}", carried)
        count = True
    if i.carrier() and i.carrier() != ch:
        ch.send(", is being carried by {}", _seen_as(ch, i.carrier(), lambda c: c.unintroduced_description()))
        count = True
    if i.grappling and i.grappling == ch:
        ch.send(", is grappling with YOU")
        count = True
    if i.absorbing and i.absorbing == ch:
        ch.send(", is absorbing from YOU")
        count = True
    if ch.absorbing and ch.absorbing == i:
        ch.send(", is being absorbed from by YOU")
        count = True
    if ch.grappling and ch.grappling == i:
        ch.send(", is being grappled with by YOU")
        count = True
    if ch.carried_character() and ch.carried_character() == i:
        ch.send(", is being carried by you")
        count = True
    if not ch.is_npc() and i.fighting:
        count = _list_fight(i, ch) or count
    return count


def _list_fight(i: Character, ch: Character) -> bool:
    """Who a player is fighting or sparring with; whether it was named."""
    opponent = nn(i.fighting)
    sparring = has_flag(i, PlayerFlag.SPAR)
    if not sparring or (sparring and (not has_flag(opponent, PlayerFlag.SPAR) or opponent.is_npc())):
        ch.send(", is here fighting ")
    if sparring and has_flag(opponent, PlayerFlag.SPAR):
        ch.send(", is here sparring ")
    if i.fighting == ch:
        ch.send("@rYOU@w")
        return True
    if i.in_room == opponent.in_room:
        ch.send("{}", _opponent_name(ch, i.fighting))
        return True
    ch.send("someone who has already left!")
    return False


def _list_position(i: Character, ch: Character, count: bool) -> None:
    """Where and how i is: sitting on something, its position, piloting, or fighting."""
    if i.sits:
        if has_flag(i, PlayerFlag.HEALT):
            ch.send("@w is floating inside a healing tank.")
        elif count:
            ch.send(",@w and{} on {}.", _POSITIONS[i.position.id], nn(i.sits).short_description)
        else:
            ch.send("@w{} on {}.", _POSITIONS[i.position.id], nn(i.sits).short_description)
    elif not has_flag(i, PlayerFlag.PILOTING) and (not i.is_npc() or not i.fighting):
        if count:
            ch.send("@w, and{}.", _POSITIONS[i.position.id])
        else:
            ch.send("@w{}.", _POSITIONS[i.position.id])
    elif has_flag(i, PlayerFlag.PILOTING):
        ch.send("@w, is sitting in the pilot's chair.\r\n")
    elif i.fighting and not ch.is_npc() and not i.is_npc():
        if not has_flag(i, PlayerFlag.SPAR):
            ch.send(", is here fighting ")
        if has_flag(i, PlayerFlag.SPAR):
            ch.send(", is here sparring ")
        if i.fighting == ch:
            ch.send("@rYOU@w!")
        elif i.in_room == nn(i.fighting).in_room:
            ch.send("{}!", _opponent_name(ch, i.fighting))
        else:
            ch.send("someone who has already left!")
    elif not i.is_npc():
        ch.send(" is here struggling with thin air.")


def _list_tags(i: Character, ch: Character) -> None:
    """i's aura to one who detects alignment, and whether i is away or idle."""
    if has_flag(ch, AffFlag.DETECT_ALIGN):
        if i.is_evil():
            ch.send(" (@rRed@[3] Aura)")
        elif i.is_good():
            ch.send(" (@bBlue@[3] Aura)")
    if not i.is_npc() and has_flag(i, PrefFlag.AFK):
        ch.send(" @D(@RAFK@D)")
    elif not i.is_npc() and i.timer > 3:
        ch.send(" @D(@RIDLE@D)")


def _list_surroundings(i: Character, ch: Character) -> None:
    """What surrounds i, a line each."""
    if opt_gt(i.listenroom, room_vnum(0)):
        eaves = str_format(
            "@w...$e is spying on everything to the @c{}@w.", i.eavesdir.label if i.eavesdir is not None else "\n"
        )
        act(eaves, True, i, None, ch, act_target(act_to.vict))
    if not i.is_npc() and has_flag(i, PlayerFlag.FISHING):
        act("@w...$e is @Cfishing@w.@n", True, i, None, ch, act_target(act_to.vict))
    if has_flag(i, PlayerFlag.AURALIGHT):
        bloom = str_format("...is surrounded by a bright {} aura.@n", i.aura.label)
        act(bloom, True, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.SANCTUARY) and not i.skill(Skill.AQUA_BARRIER):
        act("@w...$e has a @bbarrier@w around $s body!", True, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.FIRESHIELD):
        act("@w...$e has @rf@Rl@Ya@rm@Re@Ys@w around $s body!", False, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.HEALGLOW):
        act("@w...$e has a serene @Cblue@Y glow@w around $s body.", True, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.EARMOR):
        act(
            "@w...$e has ghostly @Ggreen@w ethereal armor around $s body.",
            True,
            i,
            None,
            ch,
            act_target(act_to.vict),
        )
    if has_flag(i, AffFlag.SANCTUARY) and i.skill(Skill.AQUA_BARRIER):
        act(
            "@w...$e has a @bbarrier@w of @cwater@w and @CKi@w around $s body!",
            True,
            i,
            None,
            ch,
            act_target(act_to.vict),
        )
    if has_flag(i, AffFlag.FLYING) and i.altitude == 1:
        act("@w...$e is in the air!", True, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.FLYING) and i.altitude == 2:
        act("@w...$e is high in the air!", True, i, None, ch, act_target(act_to.vict))
    if i.kaioken > 0:
        act("@w...@r$e has a red aura around $s body!", True, i, None, ch, act_target(act_to.vict))
    if not i.is_npc() and has_flag(i, PlayerFlag.SPIRAL):
        act("@w...$e is spinning in a vortex!", False, i, None, ch, act_target(act_to.vict))
    _list_power_surroundings(i, ch)
    if i.feature:
        woo = str_format("@C{}@n", i.feature)
        act(woo, False, i, None, ch, act_target(act_to.vict))
    if i.rdisplay and i.rdisplay != "Empty":
        rdis = str_format("...{}", i.rdisplay)
        act(rdis, False, i, None, ch, act_target(act_to.vict))


def _list_power_surroundings(i: Character, ch: Character) -> None:
    """i's forms and charging: energy, auras, the great ape, a giant's size."""
    saiyan = i.race is Race.SAIYAN or i.race is Race.HALFBREED
    oozaru = has_flag(i, PlayerFlag.OOZARU)
    if i.is_transformed() and i.race is not Race.ANDROID and not saiyan:
        act("@w...$e has energy crackling around $s body!", True, i, None, ch, act_target(act_to.vict))
    if i.charge and not saiyan:
        aura = str_format("@w...$e has a @Ybright@w {} aura around $s body!", i.aura.label)
        act(aura, True, i, None, ch, act_target(act_to.vict))
    if not oozaru and i.charge and i.is_transformed() and saiyan:
        act(
            "@w...$e has a @Ybright @Yg@yo@Yl@yd@Ye@yn@w aura around $s body!",
            True,
            i,
            None,
            ch,
            act_target(act_to.vict),
        )
    if not oozaru and i.charge and not i.is_transformed() and saiyan:
        aura = str_format("@w...$e has a @Ybright@w {} aura around $s body!", i.aura.label)
        act(aura, True, i, None, ch, act_target(act_to.vict))
    if not oozaru and not i.charge and i.is_transformed() and saiyan:
        act("@w...$e has energy crackling around $s body!", True, i, None, ch, act_target(act_to.vict))
    if oozaru and i.charge and saiyan:
        act("@w...$e is in the form of a @rgreat ape@w!", True, i, None, ch, act_target(act_to.vict))
    if i.is_giant():
        act("@w...$e has expanded $s body size@w!", True, i, None, ch, act_target(act_to.vict))
    if has_flag(i, AffFlag.HAYASA):
        act("@w...$e has a soft @cblue@w glow around $s body!", False, i, None, ch, act_target(act_to.vict))
    if oozaru and not i.charge and saiyan:
        act("@w...$e has energy crackling around $s @rgreat ape@w body!", True, i, None, ch, act_target(act_to.vict))


def list_char_to_char(list_: id_list, ch: Character) -> None:
    g = ch.world
    hidden: list[Character] = []
    for i in g.characters_in(list_):
        if has_flag(i, AffFlag.HIDE) and roll_resisted(i, Skill.HIDE, ch, Skill.SPOT):
            if i.skill(Skill.HIDE) and not ch.is_npc() and i is not ch:
                i.improve_skill(Skill.HIDE, 1)
            hidden.append(i)

    def is_hidden(x: Character) -> bool:
        return any(h is x for h in hidden)

    for i in g.characters_in(list_):
        # hide npcs whose description starts with a '.' from non-holylighted people - Idea from Elaseth of TBA
        if ch is i or (not ch.is_npc() and not has_flag(ch, PrefFlag.HOLYLIGHT) and i.is_npc()
                       and i.long_descr.startswith(".")):  # fmt: skip
            continue
        if is_hidden(i):
            continue
        if ch.can_see(i):
            num = 0
            if g.config_info.play.stack_mobs:
                # How many other occurences of this mob are there?
                def stacks(j: Character, i: Character = i) -> bool:
                    return (
                        i.nr == j.nr
                        and i.position == j.position
                        and i.affected_by == j.affected_by
                        and (i.fighting is None and j.fighting is None)
                        and (
                            i.current_power_level() == i.effective_maximum_power_level()
                            and j.current_power_level() == j.effective_maximum_power_level()
                        )
                        and i.display_name() == j.display_name()
                        and not is_hidden(j)
                    )

                # an earlier occurrence has already been shown, with the count
                if next((j for j in g.characters_in(list_) if j is i or stacks(j)), None) is not i:
                    continue
                for j in char_list_from(g, list_, i):
                    if stacks(j):
                        num += 1
            # Now show this mob's name and other stuff
            ch.send("@w")
            if num > 1:
                ch.send("@D(@Rx@Y{:>2d}@D)@n ", num)
            _list_one_char(i, ch)
            ch.send("@n")
        elif room_is_dark(g, ch.in_room) and not ch.can_see_in_dark() and has_flag(i, AffFlag.INFRAVISION):
            ch.send("@wYou see a pair of glowing red eyes looking your way.@n\r\n")
