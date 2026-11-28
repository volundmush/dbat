"""Item commands, as libs/dbat/src/commands/act.item.cpp: so far the naming of drink containers, which loading rent
files uses, and counting what a house room holds. (The commands themselves are P5e.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable

from dbat.commands.cmdargs import find_carried, find_in_room, reject
from dbat.commands.command import acmd, ported
from dbat.commands.informative.look import find_exdesc
from dbat.commands.other.rp import log_imm_action
from dbat.consts import (
    ADMLVL_GRGOD,
    APPLY_FEAT,
    APPLY_NONE,
    APPLY_SKILL,
    AUC_GOING_ONCE,
    AUC_GOING_TWICE,
    AUC_LAST_CALL,
    AUC_NORMAL_CANCEL,
    AUC_NULL_STATE,
    AUC_OFFERING,
    AUC_QUIT_CANCEL,
    AUC_SOLD,
    AUC_STAT,
    AUC_WIZ_CANCEL,
    BONUS_FIREPRONE,
    BONUS_FIREPROOF,
    CON_PLAYING,
    DRUNK,
    HUNGER,
    ITEM_ARMOR,
    ITEM_BOARD,
    ITEM_CONTAINER,
    ITEM_DRINKCON,
    ITEM_FOOD,
    ITEM_FOUNTAIN,
    ITEM_LIGHT,
    ITEM_MONEY,
    ITEM_PORTAL,
    ITEM_POTION,
    ITEM_SCROLL,
    ITEM_STAFF,
    ITEM_VEHICLE,
    ITEM_WAND,
    ITEM_WEAPON,
    ITEM_WORN,
    ITEM_YUM,
    LIQ_WATER,
    MAX_OBJ_AFFECT,
    NUM_LIQ_TYPES,
    NUM_WEARS,
    PULSE_1SEC,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    PULSE_6SEC,
    SCMD_DONATE,
    SCMD_DRINK,
    SCMD_DROP,
    SCMD_EAT,
    SCMD_FILL,
    SCMD_JUNK,
    SCMD_POUR,
    SCMD_SIP,
    SCMD_TASTE,
    SECT_FIELD,
    SECT_FOREST,
    SECT_HILLS,
    SECT_INSIDE,
    SECT_MOUNTAIN,
    SECT_SPACE,
    SECT_UNDERWATER,
    SECT_WATER_NOSWIM,
    SECT_WATER_SWIM,
    SKILL_APPRAISE,
    SKILL_BUILD,
    SKILL_GARDENING,
    SKILL_SURVIVAL,
    SKILL_WELLSPRING,
    SPELL_POISON,
    THIRST,
    VAL_ALL_HEALTH,
    VAL_ARMOR_SKILL,
    VAL_CONTAINER_CAPACITY,
    VAL_CONTAINER_CORPSE,
    VAL_DRINKCON_CAPACITY,
    VAL_DRINKCON_HOWFULL,
    VAL_DRINKCON_LIQUID,
    VAL_DRINKCON_POISON,
    VAL_FOOD_EXPBONUS,
    VAL_FOOD_FOODVAL,
    VAL_FOOD_MAXFOODVAL,
    VAL_FOOD_POISON,
    VAL_FOOD_PSBONUS,
    VAL_GROWTH,
    VAL_LIGHT_HOURS,
    VAL_MATGOAL,
    VAL_MATURITY,
    VAL_MAXMATURE,
    VAL_MONEY_SIZE,
    VAL_SOILQ,
    VAL_WATERLEVEL,
    VAL_WEAPON_SKILL,
    WEAR_ABOUT,
    WEAR_ARMS,
    WEAR_BACKPACK,
    WEAR_BODY,
    WEAR_EAR_R,
    WEAR_EYE,
    WEAR_FEET,
    WEAR_FINGER_R,
    WEAR_HANDS,
    WEAR_HEAD,
    WEAR_LEGS,
    WEAR_NECK_1,
    WEAR_SH,
    WEAR_WAIST,
    WEAR_WIELD1,
    WEAR_WIELD2,
    WEAR_WRIST_R,
    WIELD_TWOHAND,
    act_to,
    admin_flag,
    aff_flag,
    apply_types,
    consume_cmd,
    container_flag,
    drink_aff,
    drinknames,
    drinks,
    extra_flag,
    find_dots,
    find_flag,
    player_flag,
    pref_flag,
    room_flag,
    size_names,
    wear_flag,
)
from dbat.db.boards import board_vnum_of, remove_board_msg
from dbat.db.etc.auction import auc_save
from dbat.db.players.index import player_name_or
from dbat.dg.dg_triggers import (
    bribe_mtrigger,
    consume_otrigger,
    drop_otrigger,
    drop_wtrigger,
    get_otrigger,
    give_otrigger,
    receive_mtrigger,
    remove_otrigger,
    wear_otrigger,
)
from dbat.entities.accessors import (
    char_by_id,
    char_get_absorbby,
    char_get_absorbing,
    char_get_admlevel,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_aff_abils_wis,
    char_get_bank_gold,
    char_get_bonuses,
    char_get_carry_items,
    char_get_conditions,
    char_get_equipment,
    char_get_exp,
    char_get_foodr,
    char_get_genome,
    char_get_gold,
    char_get_grappled,
    char_get_grappling,
    char_get_inventory,
    char_get_limb_condition,
    char_get_practice_points,
    char_get_rp,
    char_get_sits,
    char_get_skill_slots,
    char_set_bank_gold,
    char_set_foodr,
    char_set_gold,
    char_set_practice_points,
    char_set_wait,
    getBaseKI,
    getBasePL,
    getBaseST,
    obj_by_id,
    obj_get_action_description,
    obj_get_aucter,
    obj_get_aucTime,
    obj_get_bid,
    obj_get_bitvector,
    obj_get_carried_by,
    obj_get_contains,
    obj_get_cost,
    obj_get_curBidder,
    obj_get_in_obj,
    obj_get_in_room,
    obj_get_level,
    obj_get_name,
    obj_get_short_description,
    obj_get_sitting,
    obj_get_size,
    obj_get_type_flag,
    obj_get_value,
    obj_get_wear_flags,
    obj_get_weight,
    obj_set_bid,
    obj_set_cost,
    obj_set_curBidder,
    obj_set_name,
    obj_set_timer,
    obj_set_value,
    obj_set_weight,
)
from dbat.entities.affect import affect_join
from dbat.entities.assemblies import assemblyCheckComponents, assemblyFindAssembly, assemblyGetType
from dbat.entities.character_utils import (
    char_adm_flagged,
    char_aff_flagged,
    char_aff_set,
    char_body_flagged,
    char_can_carry_n,
    char_can_see_obj,
    char_get_equipment_array,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_gold_carry,
    char_has_arms,
    char_is_affected,
    char_is_android,
    char_is_demon,
    char_is_humanoid,
    char_is_majin,
    char_is_mutant,
    char_is_namek,
    char_is_npc,
    char_is_truffle,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    char_set_skills_base,
    decCurHealthPercent,
    decCurST,
    gainBaseKI,
    gainBasePL,
    gainBaseST,
    getCurCarriedWeight,
    getCurKI,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxCarryWeight,
    getMaxKI,
    getMaxST,
    improve_skill,
    incCurHealthPercent,
    incCurKI,
    incCurLFPercent,
    incCurST,
    incCurSTPercent,
    is_soft_cap,
    isFullKI,
    mob_index_of,
    restoreKI,
    reveal_hiding,
    send_to_char,
    send_to_imm,
)
from dbat.entities.game_world import game_now
from dbat.entities.iterate import char_inventory, each_desc, first_obj, obj_contents, obj_list_from, room_contents
from dbat.entities.object_utils import (
    create_money,
    is_better,
    money_desc,
    obj_extra_flagged,
    obj_extra_set,
    obj_val_flagged,
    obj_wear_flagged,
)
from dbat.entities.objects import add_unique_id, obj_get_vnum, read_object
from dbat.entities.relocate import (
    equip_char,
    invalid_align,
    obj_from_char,
    obj_from_obj,
    obj_from_room,
    obj_to_char,
    obj_to_obj,
    obj_to_room,
    unequip_char,
)
from dbat.entities.room_utils import (
    room_contents_slot,
    room_ex_description,
    room_flagged,
    room_get_geffect,
    room_get_gravity,
    room_of,
    room_sect,
    room_sunken,
)
from dbat.flag_set import flag_names
from dbat.name_table import type_name
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.structs import (
    GameWorld,
    affected_type,
    char_data,
    extra_descr_data,
    flag_set,
    id_list,
    obj_data,
    obj_vnum,
    room_vnum,
)
from dbat.systems.class_ import invalid_class, level_exp
from dbat.systems.feats import is_proficient_with_armor, is_proficient_with_weapon
from dbat.systems.guild import slot_count
from dbat.systems.local_limits import gain_condition, gain_exp
from dbat.systems.races import get_size, wield_type
from dbat.systems.search import (
    find_all_dots,
    generic_find,
    get_char_vis,
    get_obj_in_list_vis,
    get_obj_pos_in_equip_vis,
    isname,
    obj_named_and_visible,
    search_target,
)
from dbat.systems.spec_procs import shop_keeper
from dbat.systems.vehicles import find_control
from dbat.util.args import skip_spaces, take_arg
from dbat.util.cint import cdiv, int32, nn
from dbat.util.ctype import is_digit, lower
from dbat.util.formatting import printf_width, str_format
from dbat.util.log import mud_log
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import (
    AN,
    CAP,
    add_commas,
    count_color_chars,
    fname,
    is_abbrev,
    is_number,
    parse_int,
    search_block,
    search_replace,
    str_eq_nocase,
    until_nul,
)
from dbat.vnum import dataclass, opt_ge, opt_gt, opt_le, opt_lt, raw_or_none
lazy from dbat.entities.extract import extract_obj  # lazy: extract saves objects, which names drink containers here

__all__ = [
    "check_insidebag",
    "check_saveroom_count",
    "find_eq_pos",
    "name_from_drinkcon",
    "name_to_drinkcon",
]


def name_from_drinkcon(g: GameWorld, obj: obj_data | None) -> None:
    if obj is None or obj_get_type_flag(obj) not in (ITEM_DRINKCON, ITEM_FOUNTAIN):
        return
    liquid_n = obj_get_value(obj, VAL_DRINKCON_LIQUID)
    if liquid_n < 0 or liquid_n >= NUM_LIQ_TYPES:
        return
    liquid = drinknames[liquid_n]
    if not isname(liquid, obj.name):
        return

    # The name without its words that start with the liquid's name (quirk: a longer word such as "waterskin" goes
    # too), a space between those kept; a space at the very start is passed over
    name = obj.name
    kept = ""
    at = 0
    for word in name.split(" "):
        here = at
        at += len(word) + 1
        if here == 0 and name.startswith(" "):
            continue
        if str_eq_nocase(name[here : here + len(liquid)], liquid):
            continue
        if kept:
            kept += " "
        kept += word

    obj_set_name(obj, kept)


def name_to_drinkcon(g: GameWorld, obj: obj_data | None, type_: int) -> None:
    if obj is None or obj_get_type_flag(obj) not in (ITEM_DRINKCON, ITEM_FOUNTAIN):
        return
    if type_ < 0 or type_ >= NUM_LIQ_TYPES:
        return
    obj_set_name(obj, str_format("{} {}", obj.name, drinknames[type_]))


def check_insidebag(g: GameWorld, cont: obj_data, mult: float) -> int:
    """What a container counts for, inside: each thing, and those inside containers, times mult (truncated, as the
    C++'s int keeps it), and each container inside once more."""
    count = 0
    containers = 0
    for inside in obj_contents(g, cont):
        count += 1
        if inside.type_flag == ITEM_CONTAINER:
            count += check_insidebag(g, inside, mult)
            containers += 1
    count = int(count * mult)
    return count + containers


def check_saveroom_count(g: GameWorld, ch: char_data, cont: obj_data | None) -> int:
    """How many things ch's house room holds (and cont, if it is to go there too)."""
    room = ch.in_room
    if room is None or not room_flagged(g, room, room_flag.house):
        return 0
    count = 0
    for obj in room_contents(g, room):
        count += 1
        if not obj.extra_flags.test(extra_flag.cardcase):
            count += check_insidebag(g, obj, 0.5)
    if cont is not None:
        if not cont.extra_flags.test(extra_flag.cardcase):
            count += check_insidebag(g, cont, 0.5)
        count += 1
    return count


# The words for the places a thing can be worn, as wear names them: by WEAR_*
_WEAR_KEYWORDS = (
    "!RESERVED!", "finger", "!RESERVED!", "neck", "!RESERVED!", "body", "head", "legs", "feet", "hands", "arms", "shield",
    "about", "waist", "wrist", "!RESERVED!", "!RESERVED!", "!RESERVED!", "back", "ear", "\r!RESERVED!", "shoulders", "scouter",
)  # fmt: skip

# Where a thing goes when no place is named: the first of these its wear flags and the body allow
_NATURAL_PLACES: tuple[tuple[wear_flag, int], ...] = (
    (wear_flag.finger, WEAR_FINGER_R),
    (wear_flag.neck, WEAR_NECK_1),
    (wear_flag.body, WEAR_BODY),
    (wear_flag.head, WEAR_HEAD),
    (wear_flag.legs, WEAR_LEGS),
    (wear_flag.feet, WEAR_FEET),
    (wear_flag.hands, WEAR_HANDS),
    (wear_flag.arms, WEAR_ARMS),
    (wear_flag.shield, WEAR_WIELD2),
    (wear_flag.about, WEAR_ABOUT),
    (wear_flag.waist, WEAR_WAIST),
    (wear_flag.wrist, WEAR_WRIST_R),
    (wear_flag.hold, WEAR_WIELD2),
    (wear_flag.pack, WEAR_BACKPACK),
    (wear_flag.ear, WEAR_EAR_R),
    (wear_flag.sh, WEAR_SH),
    (wear_flag.eye, WEAR_EYE),
)


def find_eq_pos(g: GameWorld, ch: char_data, obj: obj_data, arg: str) -> int:
    """Where obj would be worn: at the place named, or else the first its flags and ch's body allow; -1 for none."""
    if not arg:
        return next(
            (where for flag, where in _NATURAL_PLACES if obj_wear_flagged(obj, flag) and char_body_flagged(ch, where)),
            -1,
        )
    where = search_block(arg, _WEAR_KEYWORDS, False)
    if where < 0:
        # lowercased, unless it starts with '!' (which search_block() refuses before lowercasing)
        said = arg if arg[:1] == "!" else lower(arg)
        send_to_char(g, ch, "'{}'?  What part of your body is THAT?\r\n", said)
    return where


def auction_seller(g: GameWorld) -> char_data | None:
    return char_by_id(g, g.ch_selling_uid)


def auction_buyer(g: GameWorld) -> char_data | None:
    return char_by_id(g, g.ch_buying_uid)


def auction_obj(g: GameWorld) -> obj_data | None:
    return obj_by_id(g, g.obj_selling_uid)


def auction_set_seller(g: GameWorld, ch: char_data | None) -> None:
    g.ch_selling_uid = ch.id if ch is not None else 0


def auction_set_buyer(g: GameWorld, ch: char_data | None) -> None:
    g.ch_buying_uid = ch.id if ch is not None else 0


def auction_set_obj(g: GameWorld, obj: obj_data | None) -> None:
    g.obj_selling_uid = obj.id if obj is not None else 0


def _last_carried(g: GameWorld, ch: char_data, pick: Callable[[obj_data], bool]) -> obj_data | None:
    """The last of ch's things that pick chooses."""
    found = None
    for obj in char_inventory(g, ch):
        if pick(obj):
            found = obj
    return found


def _in_garden(g: GameWorld, room: room_vnum | None) -> bool:
    return room_flagged(g, room, room_flag.garden1) or room_flagged(g, room, room_flag.garden2)


def _is_dragon_ball(g: GameWorld, obj: obj_data) -> bool:
    return opt_ge(obj_get_vnum(g, obj), obj_vnum(20)) and opt_le(obj_get_vnum(g, obj), obj_vnum(26))


def _tell_both(g: GameWorld, ch: char_data, obj: obj_data | None, to_char: str, to_room: str) -> None:
    """A message to ch and one to the rest of the room, about obj."""
    act_triple(g, act_msgs(to_char, "", to_room, True), ch, obj, None)


# refuel

_FUEL_CANISTER = obj_vnum(17290)


def _fuel_capacity(controls: obj_vnum | None) -> int:
    """How much fuel a ship holds, by its controls."""
    if opt_ge(controls, obj_vnum(44000)) and opt_le(controls, obj_vnum(44199)):
        return 300
    if opt_ge(controls, obj_vnum(44200)) and opt_le(controls, obj_vnum(44499)):
        return 500
    if opt_ge(controls, obj_vnum(44200)) and opt_le(controls, obj_vnum(44999)):
        return 1000
    return 0


@ported("do_refuel")
def do_refuel(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    controls = find_control(g, ch)
    if controls is None:
        send_to_char(g, ch, "@wYou need to be in the cockpit to place a new fuel canister into the ship.\r\n")
        return
    fuel = _last_carried(g, ch, lambda obj: obj_get_vnum(g, obj) == _FUEL_CANISTER)
    if fuel is None:
        send_to_char(g, ch, "You do not have any fuel canisters on you.\r\n")
        return
    max_ = _fuel_capacity(obj_get_vnum(g, controls))
    if obj_get_value(controls, 2) == max_:
        send_to_char(g, ch, "The ship is full on fuel!\r\n")
        return
    obj_set_value(controls, 2, min(obj_get_value(controls, 2) + obj_get_weight(fuel) * 4, max_))
    extract_obj(g, fuel)
    send_to_char(
        g,
        ch,
        "You place the fuel canister into the ship. Within seconds the fuel has been extracted from the canister into the ships' internal tanks.\r\n",
    )


# garden


@dataclass(frozen=True, slots=True)
class _harvest:
    """A plant that can be harvested: what it yields, and how the yield is adjusted."""

    plant: obj_vnum
    fruit: obj_vnum
    bonus: int  # added to the yield
    kills: bool  # harvesting kills the plant


_HARVESTS = (
    _harvest(obj_vnum(250), obj_vnum(1), 0, False),  # at most 2
    _harvest(obj_vnum(1129), obj_vnum(1131), 0, True),
    _harvest(obj_vnum(17210), obj_vnum(17212), 2, True),
    _harvest(obj_vnum(17211), obj_vnum(17213), 2, True),
    _harvest(obj_vnum(17214), obj_vnum(17215), 1, True),
    _harvest(obj_vnum(17216), obj_vnum(17217), 0, True),
    _harvest(obj_vnum(17218), obj_vnum(17219), 14, True),
    _harvest(obj_vnum(17220), obj_vnum(17221), 0, True),  # a quarter
    _harvest(obj_vnum(17222), obj_vnum(17223), 0, True),  # plus 1 to 3
    _harvest(obj_vnum(17224), obj_vnum(17225), 10, True),
    _harvest(obj_vnum(17226), obj_vnum(17227), -8, True),
    _harvest(obj_vnum(3702), obj_vnum(3703), -2, True),
)


def _find_harvest(g: GameWorld, plant: obj_data) -> _harvest | None:
    return next((h for h in _HARVESTS if h.plant == obj_get_vnum(g, plant)), None)


def _can_harvest(g: GameWorld, plant: obj_data) -> bool:
    return _find_harvest(g, plant) is not None


# How much more a plant yields, by a measure of at least so much: the soil's, or the gardener's
_SOIL_BOUNTY: tuple[tuple[int, int, str], ...] = (
    (8, 10, "@GThe soil seems to have made the plant exteremely bountiful"),
    (5, 6, "@GThe soil seems to have made the plant very bountiful"),
    (3, 4, "@GThe soil seems to have made the plant bountiful"),
    (1, 2, "@GThe soil seems to have made the plant a bit more bountiful"),
)
_SKILL_BOUNTY: tuple[tuple[int, int, str], ...] = (
    (100, 10, " and your outstanding skill has helped the plant be more bountiful yet!@n\r\n"),
    (90, 8, " and your great skill has also helped the plant be more bountiful yet!@n\r\n"),
    (80, 5, " and your good skill has also helped the plant be more bountiful yet!@n\r\n"),
    (50, 3, " and your decent skill has also helped the plant be more bountiful yet!@n\r\n"),
    (40, 2, " and your mastery of the basics of gardening has also helped the plant be more bountiful yet!@n\r\n"),
    (30, 1, " and you somehow managed to make the plant slightly more bountiful with what little you know!@n\r\n"),
    (-2147483648, 0, ".@n\r\n"),
)


def _bounty_of(table: tuple[tuple[int, int, str], ...], measure: int) -> tuple[int, int, str] | None:
    return next((row for row in table if measure >= row[0]), None)


def _harvest_plant(g: GameWorld, ch: char_data, plant: obj_data) -> None:
    reward = rand_number(g, 5, 15)

    soil = _bounty_of(_SOIL_BOUNTY, obj_get_value(plant, VAL_SOILQ))
    if soil is not None:
        reward += soil[1]
        send_to_char(g, ch, soil[2])
    skill = nn(_bounty_of(_SKILL_BOUNTY, char_get_skill(ch, SKILL_GARDENING)))
    reward += skill[1]
    send_to_char(g, ch, skill[2])

    h = _find_harvest(g, plant)
    if h is None:
        send_to_imm(
            g,
            str_format(
                "ERROR: Harvest plant called for illegitimate plant, VNUM {:d}.", raw_or_none(obj_get_vnum(g, plant))
            ),
        )
        return
    if h.plant == obj_vnum(250):
        reward = min(reward, 2)
    elif h.plant == obj_vnum(17220):
        reward = int(reward - reward * 0.75)
    elif h.plant == obj_vnum(17222):
        reward += rand_number(g, 1, 3)
    reward += h.bonus
    reward = max(reward, 1)  # every harvest yields something

    fruit: obj_data | None = None
    for _ in range(reward):
        fruit = read_object(g, h.fruit)
        if fruit is None:
            send_to_imm(
                g,
                str_format(
                    "ERROR: Harvest plant {:d} yields missing object {:d}.", raw_or_none(h.plant), raw_or_none(h.fruit)
                ),
            )
            return
        obj_to_char(g, fruit, ch)
    send_to_char(g, ch, "@YYou harvest @D[@G{:d}@D]@Y @g{}@Y!@n\r\n", reward, obj_get_short_description(nn(fruit)))

    if h.kills:
        send_to_char(
            g, ch, "@wThe harvesting process has killed the plant. Do not worry, this is normal for that type.@n\r\n"
        )
        extract_obj(g, plant)
    else:
        obj_set_value(plant, VAL_MATURITY, 3)
        obj_set_value(plant, VAL_GROWTH, 0)


_GROW_WATER = obj_vnum(251)
_CLIPPERS = obj_vnum(253)
_SHOVEL = obj_vnum(254)
_SOIL = obj_vnum(255)


def _carried(g: GameWorld, ch: char_data, vnum: obj_vnum, working: bool) -> obj_data | None:
    """The last carried of `vnum` that isn't forged, nor broken if it has to work."""
    return _last_carried(
        g,
        ch,
        lambda obj: (
            obj_get_vnum(g, obj) == vnum
            and not (working and obj_extra_flagged(obj, extra_flag.broken))
            and not obj_extra_flagged(obj, extra_flag.forged)
        ),
    )


def _knows_gardening(g: GameWorld, ch: char_data) -> bool:
    """False when ch has no gardening and no room to learn it."""
    if char_get_skill(ch, SKILL_GARDENING):
        return True
    if slot_count(ch) + 1 > char_get_skill_slots(ch):
        send_to_char(g, ch, "You need additional skill slots to pick up the skill linked with this.\r\n")
        return False
    char_set_skills_base(ch, SKILL_GARDENING, rand_number(g, 8, 16))
    send_to_char(g, ch, "@GYou learn the very basics of gardening.\r\n")
    return True


def _garden_syntax(g: GameWorld, ch: char_data) -> None:
    send_to_char(g, ch, "Syntax: garden (plant) ( water | harvest | dig | plant | pick )\r\n")
    send_to_char(g, ch, "Syntax: garden collect [Will collect soil from a room with soil.\r\n")


# The soil a room gives, by its flag (None for any): its kind, and its quality from lo to hi
_SOIL_GRADES: tuple[tuple[room_flag | None, str, int, int], ...] = (
    (room_flag.fertile1, "fertile soil", 8, 8),
    (room_flag.fertile2, "good soil", 5, 7),
    (None, "soil", 0, 4),
)


def _collect_soil(g: GameWorld, ch: char_data) -> None:
    if _carried(g, ch, _SHOVEL, True) is None:
        send_to_char(g, ch, "You need a shovel in order to collect soil.\r\n")
        return
    sect = room_sect(g, ch.in_room)
    if sect not in (SECT_FOREST, SECT_FIELD, SECT_MOUNTAIN, SECT_HILLS):
        send_to_char(g, ch, "You can not collect soil from this area.\r\n")
        return
    _, kind, lo, hi = next(row for row in _SOIL_GRADES if row[0] is None or room_flagged(g, ch.in_room, row[0]))
    soil = nn(read_object(g, _SOIL))
    obj_to_char(g, soil, ch)
    act(
        g,
        str_format("@yYou sink your shovel into the soft ground and manage to dig up a pile of {}!@n", kind),
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        str_format("@w$n@y sinks $s shovel into the soft ground and manages to dig up a pile of {}!@n", kind),
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    obj_set_value(soil, 0, lo if lo == hi else rand_number(g, lo, hi))
    char_set_wait(ch, PULSE_4SEC)


def _worked(g: GameWorld, ch: char_data) -> None:
    """Every bit of gardening done ends so."""
    char_set_wait(ch, PULSE_3SEC)
    improve_skill(g, ch, SKILL_GARDENING, 0)


@dataclass(slots=True)
class _tending:
    """One way of tending a plant: what to do with it, the stamina it costs and the gardener's skill."""

    g: GameWorld
    ch: char_data
    plant: obj_data
    cost: int
    skill: int

    def tire(self) -> None:
        decCurST(self.g, self.ch, self.cost, 0)

    def tell(self, to_char: str, to_room: str) -> None:
        _tell_both(self.g, self.ch, self.plant, to_char, to_room)


def _add_water(t: _tending, amount: int, full_at: int) -> None:
    """quirk: a careless watering only says the plant is full above 500, a careful one at 500 too"""
    obj_set_value(t.plant, VAL_WATERLEVEL, obj_get_value(t.plant, VAL_WATERLEVEL) + amount)
    if obj_get_value(t.plant, VAL_WATERLEVEL) >= full_at:
        obj_set_value(t.plant, VAL_WATERLEVEL, 500)
        send_to_char(t.g, t.ch, "@YThe plant is now at full water level.@n\r\n")


def _water(t: _tending) -> None:
    water = _carried(t.g, t.ch, _GROW_WATER, False)
    if water is None:
        send_to_char(t.g, t.ch, "You do not have any grow water!\r\n")
        return
    if obj_get_value(t.plant, VAL_WATERLEVEL) >= 500:
        send_to_char(t.g, t.ch, "You stop as you realize that the plant already has enough water.\r\n")
        return
    if obj_get_value(t.plant, VAL_WATERLEVEL) <= -10:
        send_to_char(t.g, t.ch, "The plant is dead!\r\n")
        return
    if t.skill < axion_dice(t.g, 0):
        t.tell(
            "@GAs you go to water @g$p@G you end up sloppily wasting about half of it on the ground.@n",
            "@g$n@G takes a bottle of grow water and sloshes some of it on @g$p@G.@n",
        )
        t.tire()
        _add_water(t, 40, 501)
    else:
        t.tell(
            "@GYou calmly and expertly pour the grow water on @g$p@G.@n",
            "@g$n@G calmly and expertly pours some grow water on @g$p@G.@n",
        )
        t.tire()
        _add_water(t, 225, 500)
    extract_obj(t.g, water)
    _worked(t.g, t.ch)


def _harvest_it(t: _tending) -> None:
    clippers = _carried(t.g, t.ch, _CLIPPERS, True)
    if clippers is None:
        send_to_char(t.g, t.ch, "You do not have any working gardening clippers!\r\n")
        return
    if not _can_harvest(t.g, t.plant):
        send_to_char(t.g, t.ch, "You can not harvest that plant. Instead, Syntax: garden (plant) (pick)\r\n")
        return
    if obj_get_value(t.plant, VAL_WATERLEVEL) <= -10:
        send_to_char(t.g, t.ch, "That plant is dead!\r\n")
        return
    if obj_get_value(t.plant, VAL_MATURITY) < obj_get_value(t.plant, VAL_MAXMATURE):
        send_to_char(t.g, t.ch, "You stop as you realize that the plant isn't mature enough to harvest.\r\n")
        return
    if t.skill < axion_dice(t.g, -5):
        t.tell(
            "@GAs you go to harvest @g$p@G you end up cutting it in half instead!@n",
            "@g$n@G attempts to harvest @g$p@G with $s clippers, but accidently cuts the plant in half!@n",
        )
        t.tire()
        extract_obj(t.g, t.plant)
        _worked(t.g, t.ch)
        return
    t.tell("@GYou calmly and expertly harvest @g$p@G.@n", "@g$n@G calmly and expertly harvests @g$p@G.@n")
    t.tire()
    obj_set_value(clippers, VAL_ALL_HEALTH, obj_get_value(clippers, VAL_ALL_HEALTH) - 1)
    if obj_get_value(clippers, VAL_ALL_HEALTH) <= 0:
        # quirk: the clippers dull before the harvest, which is lost
        send_to_char(t.g, t.ch, "The clippers are now too dull to use.\r\n")
        return
    _harvest_plant(t.g, t.ch, t.plant)
    _worked(t.g, t.ch)


def _has_shovel(t: _tending) -> bool:
    if _carried(t.g, t.ch, _SHOVEL, True) is not None:
        return True
    send_to_char(t.g, t.ch, "You do not have any working gardening shovels!\r\n")
    return False


def _dig(t: _tending) -> None:
    if not _has_shovel(t):
        return
    t.tell("@GYou calmly dig up @g$p@G.@n", "@g$n@G calmly digs up @g$p@G.@n")
    t.tire()
    obj_from_room(t.g, t.plant)
    obj_to_char(t.g, t.plant, t.ch)
    obj_set_value(t.plant, VAL_SOILQ, 0)
    _worked(t.g, t.ch)


# How much sooner a plant matures, by the soil's quality from 1; any other is as 8.
_SOIL_HASTE = (10, 15, 20, 25, 50, 60, 70)


def _planters_full(g: GameWorld, ch: char_data) -> bool:
    return (check_saveroom_count(g, ch, None) > 7 and room_flagged(g, ch.in_room, room_flag.garden1)) or (
        check_saveroom_count(g, ch, None) > 19 and room_flagged(g, ch.in_room, room_flag.garden2)
    )


def _plant(t: _tending) -> None:
    if not _has_shovel(t):
        return
    soil = _carried(t.g, t.ch, _SOIL, False)
    if soil is None:
        send_to_char(t.g, t.ch, "You don't have any real soil.\r\n")
        return
    if _planters_full(t.g, t.ch):
        send_to_char(t.g, t.ch, "This room already has all its planters full. Try digging up some plants.\r\n")
        return
    if t.skill < axion_dice(t.g, -5):
        t.tell(
            "@GYou end up digging a hole too shallow to hold @g$p@G. Better try again.@n",
            "@g$n@G digs a very shallow hole in one of the planters and then realizes @g$p@G won't fit in it.@n",
        )
        t.tire()
        _worked(t.g, t.ch)
        return
    t.tell(
        "@GYou dig a proper sized hole and plant @g$p@G in it.@n",
        "@g$n@G digs a proper sized hole in a planter and plants @g$p@G in it.@n",
    )
    obj_from_char(t.g, t.plant)
    obj_to_room(t.g, t.plant, t.ch.in_room)
    t.tire()
    obj_set_value(t.plant, VAL_MAXMATURE, 6)
    obj_set_value(t.plant, VAL_SOILQ, obj_get_value(soil, 0))
    quality = obj_get_value(t.plant, VAL_SOILQ)
    # quirk: soil of quality 0 does as well as the best
    obj_set_value(t.plant, VAL_MATGOAL, 200 - (_SOIL_HASTE[quality - 1] if 1 <= quality <= 7 else 80))
    extract_obj(t.g, soil)
    _worked(t.g, t.ch)


def _pick(t: _tending) -> None:
    if not obj_extra_flagged(t.plant, extra_flag.mature):
        send_to_char(t.g, t.ch, "You can't pick that type of plant. Syntax: garden (plant) harvest\r\n")
        return
    if obj_get_value(t.plant, VAL_MATURITY) < obj_get_value(t.plant, VAL_MAXMATURE):
        send_to_char(t.g, t.ch, "That plant is not mature enough yet.\r\n")
        return
    if t.skill < axion_dice(t.g, -5):
        # quirk: shredding it costs nothing, and leaves it be
        t.tell(
            "@GYou end up shredding @g$p@G with your clumsy unskilled hands.@n",
            "@g$n@G grabs a hold of @g$p@G and shreds it in an attempt to pick it.@n",
        )
        return
    t.tell(
        "@GYou grab a hold of @g$p@G and carefully pick it out of the soil.@n",
        "@g$n@G grabs a hold of @g$p@G and carefully picks it out of the soil.@n",
    )
    obj_from_room(t.g, t.plant)
    obj_to_char(t.g, t.plant, t.ch)
    t.tire()
    _worked(t.g, t.ch)


_GARDEN_ACTIONS: tuple[tuple[str, Callable[[_tending], None]], ...] = (
    ("water", _water),
    ("harvest", _harvest_it),
    ("dig", _dig),
    ("plant", _plant),
    ("pick", _pick),
)


@ported("do_garden")
def do_garden(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not _knows_gardening(g, ch):
        return
    if str_eq_nocase(arg, "collect"):
        _collect_soil(g, ch)
        return
    if not arg or not arg2:
        _garden_syntax(g, ch)
        return
    if not _in_garden(g, ch.in_room):
        send_to_char(g, ch, "You are not even in a garden!\r\n")
        return

    # A plant to plant is carried; any other is in the room.
    if str_eq_nocase(arg2, "plant"):
        obj = get_obj_in_list_vis(g, ch, search_target(arg), char_get_inventory(ch))
        if obj is None:
            send_to_char(g, ch, "What are you trying to plant?\r\n")
            send_to_char(g, ch, "Syntax: garden (plant in inventory) plant\r\n")
            return
    else:
        obj = get_obj_in_list_vis(g, ch, search_target(arg), room_contents_slot(g, ch.in_room) or id_list())
        if obj is None:
            send_to_char(g, ch, "That plant doesn't seem to be here.\r\n")
            return

    t = _tending(
        g, ch, obj, int((getMaxST(g, ch) * 0.005) + rand_number(g, 50, 150)), char_get_skill(ch, SKILL_GARDENING)
    )
    if getCurST(g, ch) < t.cost:
        send_to_char(g, ch, "@WYou need at least @G{}@W stamina to garden.\r\n", add_commas(t.cost))
        return

    action = next((tend for word, tend in _GARDEN_ACTIONS if str_eq_nocase(arg2, word)), None)
    if action is None:
        _garden_syntax(g, ch)
        return
    action(t)


# pack, and the counting of what a house holds


def _house_key(g: GameWorld, house: obj_data) -> obj_vnum:
    """The key to a house: the house before it, but for the first."""
    vnum = obj_get_vnum(g, house)
    return obj_vnum(18800) if vnum == obj_vnum(18802) else obj_vnum(raw_or_none(vnum) - 1)


def _has_housekey(g: GameWorld, ch: char_data, house: obj_data) -> bool:
    # quirk: a copied house is no one's
    if obj_extra_flagged(house, extra_flag.duplicate):
        return False
    return any(obj_get_vnum(g, key) == _house_key(g, house) for key in char_inventory(g, ch))


# What houses sell for, by their vnums; each has four rooms, from its key's vnum
_HOUSES: tuple[tuple[obj_vnum, obj_vnum, int], ...] = (
    (obj_vnum(18800), obj_vnum(18899), 65000),
    (obj_vnum(18900), obj_vnum(18999), 150000),
    (obj_vnum(19100), obj_vnum(19199), 1000000),
)


def _pack_furniture(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    here = ch.in_room
    _tell_both(
        g,
        ch,
        obj,
        "@CYou push a hidden button on $p@C and a cloud of smoke erupts and covers it. As the smoke clears a small capsule can be seen on the ground.@n",
        "@c$n@C pushes a hidden button on $p@C and a cloud of smokes erupts and covers it. As the smoke clears a small capsule can be seen on the ground.@n",
    )
    if obj_get_vnum(g, obj) == obj_vnum(11):
        extract_obj(g, obj)
        obj_to_room(g, read_object(g, obj_vnum(19085)), here)
        return
    packed = read_object(g, obj_vnum(raw_or_none(obj_get_vnum(g, obj)) - 10))
    extract_obj(g, obj)
    obj_to_room(g, packed, here)


def _sell_house(g: GameWorld, ch: char_data, house: obj_data) -> None:
    _tell_both(
        g,
        ch,
        house,
        "@CYou push a hidden button on $p@C and a cloud of smoke erupts and covers it. As the smoke clears a pile of money can be seen on the ground!@n",
        "@c$n@C pushes a hidden button on $p@C and a cloud of smokes erupts and covers it. As the smoke clears a pile of money can be seen on the ground!@n",
    )
    vnum = obj_get_vnum(g, house)
    key = _house_key(g, house)
    kind = next((k for k in _HOUSES if opt_ge(vnum, k[0]) and opt_le(vnum, k[1])), None)
    money = 0
    # quirk: a house of 19000 to 19099 sells for nothing, and keeps what it holds
    if kind is not None:
        money = kind[2]
        for raw in range(key.value, key.value + 4):  # quirk: its key's vnum read as its first room's
            room = room_vnum(raw)
            while contents := room_contents_slot(g, room):
                extract_obj(g, nn(first_obj(g, contents)))
    for held in char_inventory(g, ch):
        if obj_get_vnum(g, held) == key:
            extract_obj(g, held)
    obj_to_room(g, create_money(g, money), ch.in_room)
    extract_obj(g, house)


@ported("do_pack")
def do_pack(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg:
        send_to_char(g, ch, "Pack up which type of house capsule?\nSyntax: pack (target)\r\n")
        return
    obj = find_in_room(g, ch, search_target(arg), "That house item doesn't seem to be around.\r\n")
    if reject(obj, g, ch):
        return
    vnum = obj_get_vnum(g, obj)

    if (opt_ge(vnum, obj_vnum(19090)) and opt_le(vnum, obj_vnum(19099))) or vnum == obj_vnum(11):
        _pack_furniture(g, ch, obj)
        return
    if opt_lt(vnum, obj_vnum(18800)) or opt_gt(vnum, obj_vnum(19199)) or obj_get_type_flag(obj) != ITEM_VEHICLE:
        send_to_char(g, ch, "That isn't something you can pack up!\r\n")
        return
    if not str_eq_nocase(arg2, "yes"):
        send_to_char(
            g,
            ch,
            "This will sell off your house and delete everything inside. Are you sure? If you are then enter the command again with a yes at the end.\nSyntax: pack (house) yes\r\n",
        )
        return
    if not _has_housekey(g, ch, obj):
        send_to_char(g, ch, "You do not own this house.\r\n")
        return
    _sell_house(g, ch, obj)


# deploy

_HOUSE_DOOR = obj_vnum(18801)
_HOUSE_FURNISHING = obj_vnum(18803)

# What each furniture capsule unpacks into
_FURNITURE: tuple[tuple[obj_vnum, obj_vnum], ...] = (
    (obj_vnum(19080), obj_vnum(19090)),
    (obj_vnum(19081), obj_vnum(19091)),
    (obj_vnum(19082), obj_vnum(19092)),
    (obj_vnum(19083), obj_vnum(19093)),
    (obj_vnum(19085), obj_vnum(11)),
)

# Where each house capsule's houses stand, and how many rooms apart
_HOUSE_SITES: tuple[tuple[obj_vnum, int, int], ...] = (
    (obj_vnum(4), 18800, 4),
    (obj_vnum(5), 18900, 5),
    (obj_vnum(6), 19100, 5),
)


def _is_house_capsule(g: GameWorld, obj: obj_data) -> bool:
    return any(obj_get_vnum(g, obj) == capsule for capsule, _, _ in _HOUSE_SITES)


def _deploy_furniture(g: GameWorld, ch: char_data, capsule: obj_data) -> None:
    unpacked = next((furniture for cap, furniture in _FURNITURE if cap == obj_get_vnum(g, capsule)), None)
    if unpacked is None:
        send_to_imm(g, str_format("ERROR: Furniture failed to deploy at {:d}.", raw_or_none(ch.in_room)))
        return
    furniture = read_object(g, unpacked)
    _tell_both(
        g,
        ch,
        furniture,
        "@CYou click the capsule's button and toss it to the floor. A puff of smoke erupts immediately and quickly dissipates to reveal, $p@C.@n",
        "@c$n@C clicks a capsule's button and tosses it to the floor. A puff of smoke erupts immediately and quickly dissipates to reveal, $p@C.@n",
    )
    obj_to_room(g, furniture, ch.in_room)
    extract_obj(g, capsule)


def _deploy_house(g: GameWorld, ch: char_data, capsule: obj_data) -> None:
    _, first, apart = next(site for site in _HOUSE_SITES if obj_get_vnum(g, capsule) == site[0])
    for raw in range(first, first + 99, apart):
        room = room_vnum(raw)
        if any(obj_get_vnum(g, obj) == _HOUSE_DOOR for obj in room_contents(g, room)):
            continue
        door = nn(read_object(g, _HOUSE_DOOR))
        obj_set_value(door, 6, raw_or_none(ch.in_room))
        obj_set_value(door, 0, raw + 1 if room != room_vnum(18800) else 18802)
        obj_set_value(door, 2, raw)
        obj_to_room(g, door, room)
        obj_to_char(g, read_object(g, obj_vnum(raw)), ch)  # its key; quirk: the object numbered as its first room
        act_triple(
            g,
            act_msgs(
                "@WYou click the capsule and toss it to the ground. A large cloud of smoke erupts from the capsule and after it clears a house is visible in its place!@n",
                "",
                "@C$n@W clicks a capsule and then tosses it to the ground. A large cloud of smoke erupts from the capsule and after it clears a house is visible in its place!@n",
                True,
            ),
            ch,
            None,
            None,
        )
        obj_to_room(g, read_object(g, _HOUSE_FURNISHING), room_vnum(raw + 1))
        extract_obj(g, capsule)
        return
    send_to_char(
        g,
        ch,
        "@ROOC@D: @wSorry for the inconvenience, but it appears there are no houses available. Please contact Iovan.@n\r\n",
    )


@ported("do_deploy")
def do_deploy(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    here = ch.in_room

    if not arg:
        capsule = _last_carried(g, ch, lambda obj: _is_house_capsule(g, obj))
        if capsule is None:
            send_to_char(g, ch, "You do not have any house type capsules to deploy.@n\r\n")
            return
        if char_get_rp(ch) < 10:
            send_to_char(g, ch, "You are required to have (not spend) 10 RPP in order to place a house.\r\n")
            return
        if room_sect(g, here) in (SECT_INSIDE, SECT_WATER_NOSWIM, SECT_WATER_SWIM, SECT_SPACE):
            send_to_char(
                g, ch, "You can not deploy that in this kind of area. Try an area more suitable for a house.\r\n"
            )
            return
        _deploy_house(g, ch, capsule)
        return

    found = find_carried(
        g,
        ch,
        search_target(arg),
        "Syntax: deploy (no argument for houses)\nSyntax: deploy (target) <-- For furniture\r\n",
    )
    if reject(found, g, ch):
        return
    if opt_lt(obj_get_vnum(g, found), obj_vnum(19080)) or opt_gt(obj_get_vnum(g, found), obj_vnum(19099)):
        send_to_char(g, ch, "That is not a furniture capsule!\r\n")
        return
    if not room_flagged(g, here, room_flag.house) or room_flagged(g, here, room_flag.ship) or _in_garden(g, here):
        send_to_char(g, ch, "You can't deploy house furniture capsules here.\r\n")
        return
    _deploy_furniture(g, ch, found)


@ported("do_twohand")
def do_twohand(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_get_grappling(g, ch) is not None or char_get_grappled(g, ch) is not None:
        send_to_char(g, ch, "You are busy grappling with someone!\r\n")
        return
    if char_get_absorbing(g, ch) is not None or char_get_absorbby(g, ch) is not None:
        send_to_char(g, ch, "You are busy struggling with someone!\r\n")
        return
    if char_plr_flagged(ch, player_flag.thandw):
        send_to_char(g, ch, "You stop wielding your weapon with both hands.\r\n")
        act(g, "$n stops wielding $s weapon with both hands.", True, ch, None, None, act_target(act_to.room))
        char_plr_set(ch, player_flag.thandw, False)
        return
    if char_get_equipment(ch, WEAR_WIELD1) is None:
        send_to_char(g, ch, "You need to wield a sword to use this.\r\n")
        return
    if char_get_equipment(ch, WEAR_WIELD2) is not None:
        send_to_char(g, ch, "You have something in your offhand already and can't two hand wield your main weapon.\r\n")
        return
    if char_get_limb_condition(ch, 0) <= 0 or char_get_limb_condition(ch, 1) <= 0:
        send_to_char(g, ch, "Kind of hard with only one arm...\r\n")
        return
    send_to_char(g, ch, "You grab your weapon with both hands.\r\n")
    act(g, "$n starts wielding $s weapon with both hands.", True, ch, None, None, act_target(act_to.room))
    char_plr_set(ch, player_flag.thandw, True)


# The auction, for which there's no command any more

_AUCTIONEER = (
    "@D[@CAUCTION@c: @C$n@W puts $p@W up for sale at @Y{:d}@W zenni.@D]@n",
    "@D[@CAUCTION@c: @W$p@W at @Y{:d}@W zenni going once!@D]@n",
    "@D[@CAUCTION@c: @W$p@W at @Y{:d}@W zenni going twice!@D]@n",
    "@D[@CAUCTION@c: @WLast call: $p@W going for @Y{:d}@W zenni.@D]@n",
    "@D[@CAUCTION@c: @WUnfortunately $p@W is unsold, returning it to $n. @D]@n",
    "@D[@CAUCTION@c: @WSOLD! $p@W to @C$n@W for @Y{:d}@W zenni!@D]@n",
    "@D[@CAUCTION@c: @WSorry, @C$n@W has cancelled the auction.@D]@n",
    "@D[@CAUCTION@c: @WSorry, @C$n@W has left us, the auction can't go on.@D]@n",
    "@D[@CAUCTION@c: @WSorry, $p@W has been confiscated, shame on you $n.@D]@n",
    "@D[@CAUCTION@c: @C$n@W is selling $p@W for @Y{:d}@W zenni.@D]@n",
    "@D[@CAUCTION@c: @C$n@W bids @Y{:d}@W zenni on $p@W.@D]@n",
)


def _auction_message(i: int, bid: int, capitalised: bool = False) -> str:
    """The auctioneer's line i, with the bid where it has {:d}, capitalised if asked."""
    message = str_format(_AUCTIONEER[i], bid) if "{:d}" in _AUCTIONEER[i] else _AUCTIONEER[i]
    return CAP(message) if capitalised else message


def _auc_send_to_all(g: GameWorld, messg: str, buyer: bool) -> None:
    """To everyone playing but in the time chamber or the past, as the buyer or the seller says it."""
    for i in each_desc(g):
        if i.connected != CON_PLAYING:
            continue
        tch = nn(i.character)
        if room_flagged(g, tch.in_room, room_flag.hbtc) or room_flagged(g, tch.in_room, room_flag.past):
            continue
        act(
            g,
            messg,
            True,
            auction_buyer(g) if buyer else auction_seller(g),
            auction_obj(g),
            tch,
            act_target(act_to.vict, even_asleep=True),
        )


def _auction_over(g: GameWorld) -> None:
    """No one is selling, buying or bidding any more."""
    auction_set_seller(g, None)
    auction_set_buyer(g, None)
    g.curbid = 0
    g.aucstat = AUC_NULL_STATE


def _auction_lost(g: GameWorld) -> None:
    """... as the thing has gone"""
    _auc_send_to_all(
        g, "@RThe auction has stopped because someone has made off with the auctioned object!@n\r\n", False
    )
    _auction_over(g)


def _auction_return(g: GameWorld, ch: char_data) -> None:
    """The thing on auction, back to ch."""
    obj = nn(auction_obj(g))
    send_to_char(
        g, ch, CAP(str_format("{} flies out the sky and into your hands.\r\n", obj_get_short_description(obj)))
    )
    obj_to_char(g, obj, ch)


def _start_auction(g: GameWorld, ch: char_data, obj: obj_data, bid: int) -> None:
    obj_from_char(g, obj)
    auction_set_obj(g, obj)
    auction_set_seller(g, ch)
    auction_set_buyer(g, None)
    g.curbid = bid
    send_to_char(
        g,
        nn(auction_seller(g)),
        CAP(str_format("{} magicly flies away from your hands to be auctioned!\r\n", obj_get_short_description(obj))),
    )
    _auc_send_to_all(g, _auction_message(AUC_NULL_STATE, g.curbid), False)
    g.aucstat = AUC_OFFERING


def _auction_sold(g: GameWorld) -> None:
    seller, buyer, obj = nn(auction_seller(g)), nn(auction_buyer(g)), nn(auction_obj(g))

    _auc_send_to_all(g, _auction_message(AUC_SOLD, g.curbid), True)
    obj_to_char(g, obj, buyer)
    send_to_char(
        g,
        buyer,
        CAP(str_format("{} flies out the sky and into your hands, what a steal!\r\n", obj_get_short_description(obj))),
    )
    send_to_char(
        g, seller, "Congrats! You have sold {} for @Y{:d}@W zenni!\r\n", obj_get_short_description(obj), g.curbid
    )

    if char_get_gold(seller) + g.curbid > char_gold_carry(seller):
        # quirk: the buyer is told of the seller's deposit
        send_to_char(g, buyer, "You couldn't hold all the zenni, so some of it was deposited for you.\r\n")
        diff = (char_get_gold(seller) + g.curbid) - char_gold_carry(seller)
        char_set_gold(seller, char_gold_carry(seller))
        char_set_bank_gold(seller, char_get_bank_gold(seller) + diff)
    else:
        char_set_gold(seller, char_get_gold(seller) + g.curbid)
    auction_set_obj(g, None)
    _auction_over(g)


def _auc_stat(g: GameWorld, ch: char_data, obj: obj_data | None) -> None:
    if g.aucstat == AUC_NULL_STATE:
        send_to_char(g, ch, "Nothing is being auctioned!\r\n")
        return
    if ch is auction_seller(g):
        send_to_char(g, ch, "You should have found that out BEFORE auctioning it!\r\n")
        return
    if char_get_gold(ch) < 500:
        send_to_char(g, ch, "You can't afford to find the stats on that, it costs 500 zenni!\r\n")
        return
    act(
        g,
        _auction_message(AUC_STAT, g.curbid),
        True,
        auction_seller(g),
        obj,
        ch,
        act_target(act_to.vict, even_asleep=True),
    )
    char_set_gold(ch, char_get_gold(ch) - 500)


def check_auction(g: GameWorld) -> None:
    """The auction moved on a step, each auction pulse."""
    if g.aucstat == AUC_NULL_STATE:
        return
    if auction_obj(g) is None:
        _auction_lost(g)
        return
    if g.aucstat in (AUC_OFFERING, AUC_GOING_ONCE, AUC_GOING_TWICE):
        _auc_send_to_all(g, _auction_message(g.aucstat, g.curbid, True), False)
        g.aucstat += 1
    elif g.aucstat == AUC_LAST_CALL:
        if auction_buyer(g) is not None:
            _auction_sold(g)
            return
        _auc_send_to_all(g, _auction_message(AUC_LAST_CALL, g.curbid, True), False)
        _auction_return(g, nn(auction_seller(g)))
        auction_set_obj(g, None)
        _auction_over(g)


def stop_auction(g: GameWorld, type_: int, ch: char_data | None) -> None:
    """The auction called off, as type says (by the seller, as they quit, or by an immortal, who gets the thing)."""
    if auction_obj(g) is None:
        _auction_lost(g)
        return
    if type_ not in (AUC_NORMAL_CANCEL, AUC_QUIT_CANCEL, AUC_WIZ_CANCEL):
        send_to_char(g, nn(ch), "Sorry, that is an unrecognised cancel command, please report.")
        return
    _auc_send_to_all(g, _auction_message(type_, g.curbid), False)
    _auction_return(g, nn(ch if type_ == AUC_WIZ_CANCEL else auction_seller(g)))
    buyer = auction_buyer(g)
    if buyer is not None:
        char_set_gold(buyer, char_get_gold(buyer) + g.curbid)
    auction_set_obj(g, None)
    _auction_over(g)


@ported("do_auction")
def do_auction(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if room_flagged(g, ch.in_room, room_flag.hbtc):
        send_to_char(g, ch, "This is a different dimension!\r\n")
        return
    if room_flagged(g, ch.in_room, room_flag.past):
        send_to_char(g, ch, "You are in the past!\r\n")
        return
    if char_prf_flagged(g, ch, pref_flag.hide):
        send_to_char(g, ch, "The auctioneer will not accept items from hidden people.\r\n")
        return
    if not arg1:
        send_to_char(g, ch, "Auction what?\r\n")
        send_to_char(g, ch, "[ Auction: <item> | <cancel> ]\r\n")
        return
    if is_abbrev(arg1, "cancel") or is_abbrev(arg1, "stop"):
        if (ch is not auction_seller(g) and char_get_admlevel(ch) <= ADMLVL_GRGOD) or g.aucstat == AUC_NULL_STATE:
            send_to_char(g, ch, "You're not even selling anything!\r\n")
        elif ch is auction_seller(g):
            stop_auction(g, AUC_NORMAL_CANCEL, None)
        else:
            stop_auction(g, AUC_WIZ_CANCEL, ch)
        return
    if is_abbrev(arg1, "stats") or is_abbrev(arg1, "identify"):
        _auc_stat(g, ch, auction_obj(g))
        return
    t = search_target(arg1)
    obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    arg1 = t.name  # the finder takes off a "2."
    if obj is None:
        send_to_char(g, ch, "You don't seem to have {} {}.\r\n", AN(arg1), arg1)
        return
    if not arg2:
        send_to_char(g, ch, "What should be the minimum bid?\r\n")
        return
    bid = parse_int(arg2)
    if bid <= 0:
        send_to_char(g, ch, "Come on? One zenni at least?\r\n")
        return
    if g.aucstat != AUC_NULL_STATE:
        # quirk: tells of the bid asked for, not the one standing
        send_to_char(
            g,
            ch,
            "Sorry, but {} is already auctioning {} at @Y{:d}@W zenni!\r\n",
            char_get_name(nn(auction_seller(g))),
            obj_get_short_description(nn(auction_obj(g))),
            bid,
        )
        return
    if obj_extra_flagged(obj, extra_flag.nosell) or obj_get_value(obj, VAL_CONTAINER_CORPSE) == 1:
        send_to_char(g, ch, "Sorry but you can't sell that!\r\n")
        return
    send_to_char(g, ch, "Ok.\r\n")
    _start_auction(g, ch, obj, bid)


# bid, at the auction house

_AUCTION_HOUSE = room_vnum(80)
_BIDDING_TIME = 86400


def _name_or_nobody(g: GameWorld, id_: int) -> str:
    """The player's name capitalised, leaving the player table's lowercase name alone, or "Nobody"."""
    return CAP(player_name_or(g, id_, "Nobody"))


def _on_auction(obj: obj_data) -> bool:
    return obj_get_aucter(obj) > 0


def _auction_lot(g: GameWorld, n: int) -> obj_data | None:
    """The nth thing on auction, counting from 1."""
    at = 0
    for obj in room_contents(g, _AUCTION_HOUSE):
        if _on_auction(obj):
            at += 1
            if at == n:
                return obj
    return None


def _bid_syntax(g: GameWorld, ch: char_data, why: str) -> None:
    send_to_char(g, ch, "Syntax: bid [ list | # ] (amt)\r\nOr...\r\nSyntax: bid appraise (list number)\r\n")
    send_to_char(g, ch, why)


def _list_lots(g: GameWorld, ch: char_data) -> None:
    send_to_char(g, ch, "@Y                                   Auction@n\r\n")
    send_to_char(g, ch, "@c------------------------------------------------------------------------------@n\r\n")
    at = 0
    for obj in room_contents(g, _AUCTION_HOUSE):
        if not _on_auction(obj):
            continue
        at += 1
        owner = _name_or_nobody(g, obj_get_aucter(obj))
        item = printf_width(
            obj_get_short_description(obj), count_color_chars(obj_get_short_description(obj)) + 30, True
        )
        bid_on = obj_get_curBidder(obj) > -1
        if obj_get_aucTime(obj) + _BIDDING_TIME > game_now(g):
            state = (
                str_format(
                    "[@RTop Bid@W: {} @Y{}@D]", _name_or_nobody(g, obj_get_curBidder(obj)), add_commas(obj_get_bid(obj))
                )
                if bid_on
                else str_format("[@GCost@W: @Y{}@D]", add_commas(obj_get_bid(obj)))
            )
        elif obj_get_aucTime(obj) + _BIDDING_TIME < game_now(g) and bid_on:
            state = str_format(
                "[@RBid Winner@W: {} @Y{}@D]", _name_or_nobody(g, obj_get_curBidder(obj)), add_commas(obj_get_bid(obj))
            )
        else:
            state = "[@RClosed@D]"
        send_to_char(
            g, ch, "@D[@R#@W{:>3d}@D][@mOwner@W: @w{:>10}@D][@GItem Name@W: @w{}@D]{}@n\r\n", at, owner, item, state
        )
    if not at:
        send_to_char(g, ch, "No items are currently being auctioned.\r\n")
    send_to_char(g, ch, "@c------------------------------------------------------------------------------@n\r\n")


def _condition_colour(health: int) -> str:
    if health >= 100:
        return "@C"
    if health >= 50:
        return "@y"
    if health >= 1:
        return "@r"
    return "@D"


_WEAPON_GRADES: tuple[tuple[extra_flag, int], ...] = (
    (extra_flag.weaplvl1, 5),
    (extra_flag.weaplvl2, 10),
    (extra_flag.weaplvl3, 20),
    (extra_flag.weaplvl4, 30),
    (extra_flag.weaplvl5, 50),
)


def _appraisal(g: GameWorld, ch: char_data, lot: obj_data) -> None:
    send_to_char(g, ch, "You look at images of the object on your scouter.\r\n")
    act(g, "@c$n@w looks at something on their scouter screen.@n", True, ch, None, None, act_target(act_to.room))
    send_to_char(g, ch, "@c------------------------------------------------------------------------\n")
    send_to_char(g, ch, "@GOwner       @W: @w{}@n\n", _name_or_nobody(g, obj_get_aucter(lot)))
    send_to_char(g, ch, "@GItem Name   @W: @w{}@n\n", obj_get_short_description(lot))
    send_to_char(g, ch, "@GCurrent Bid @W: @Y{}@n\n", add_commas(obj_get_bid(lot)))
    send_to_char(g, ch, "@GStore Value @W: @Y{}@n\n", add_commas(obj_get_cost(lot)))
    send_to_char(g, ch, "@GItem Min LVL@W: @w{:d}@n\n", obj_get_level(lot))
    send_to_char(
        g,
        ch,
        "@GCondition   @W: {}{:d}%@n\n",
        _condition_colour(obj_get_value(lot, VAL_ALL_HEALTH)),
        obj_get_value(lot, VAL_ALL_HEALTH),
    )
    send_to_char(g, ch, "@GItem Weight @W: @w{}@n\n", add_commas(obj_get_weight(lot)))
    bits = search_replace(flag_names(obj_get_wear_flags(lot)), "TAKE", "")
    send_to_char(g, ch, "@GWear Loc.   @W:@w{}\n", bits)
    if obj_get_type_flag(lot) == ITEM_WEAPON:
        bonus = next((b for flag, b in _WEAPON_GRADES if obj_extra_flagged(lot, flag)), None)
        # quirk: every grade shows as level 1
        if bonus is not None:
            send_to_char(g, ch, "@GWeapon Level@W: @D[@C1@D]\n@GDamage Bonus@W: @D[@w{:d}%@D]@n\r\n", bonus)
    send_to_char(g, ch, "@GItem Size   @W:@w {}@n\r\n", size_names[obj_get_size(lot)])
    send_to_char(g, ch, "@GItem Bonuses@W:@w")
    found_bonus = 0
    for aff in lot.affected[:MAX_OBJ_AFFECT]:
        if not aff.modifier:
            continue
        send_to_char(
            g,
            ch,
            "{} {:+d} to {}",
            "," if found_bonus else "",
            aff.modifier,
            type_name(apply_types.names, aff.location),
        )
        found_bonus += 1
        if aff.location == APPLY_FEAT:
            send_to_char(g, ch, " ({})", g.feat_list[aff.specific].name)
        elif aff.location == APPLY_SKILL:
            send_to_char(g, ch, " ({})", g.spell_info[aff.specific].name)
    send_to_char(g, ch, "@n" if found_bonus else " None@n")
    send_to_char(g, ch, "\n@GSpecial     @W:@w {}\n", flag_names(obj_get_bitvector(lot)))
    send_to_char(g, ch, "@c------------------------------------------------------------------------\n")


def _appraise(g: GameWorld, ch: char_data, lot: obj_data) -> None:
    if not char_get_skill(ch, SKILL_APPRAISE):
        send_to_char(g, ch, "You are unskilled at appraising.\r\n")
        return
    improve_skill(g, ch, SKILL_APPRAISE, 1)
    if char_get_skill(ch, SKILL_APPRAISE) < rand_number(g, 1, 101):
        send_to_char(
            g, ch, "You look at the images for {} and fail to perceive its worth..\r\n", obj_get_short_description(lot)
        )
        act(
            g,
            "@c$n@w looks stumped about something they viewed on their scouter screen.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        char_set_wait(ch, PULSE_2SEC)
        return
    _appraisal(g, ch, lot)


def _place_bid(g: GameWorld, ch: char_data, lot: obj_data, amount: int) -> None:
    if obj_get_curBidder(lot) == ch.id:
        send_to_char(g, ch, "You already have the highest bid.\r\n")
        return
    if obj_get_aucter(lot) == ch.id:
        send_to_char(g, ch, "You auctioned the item, go to the auction house and cancel if you can.\r\n")
        return
    if obj_get_curBidder(lot) > 0 and amount <= (obj_get_bid(lot) + (obj_get_bid(lot) * 0.1)):
        send_to_char(g, ch, "You have to bid at least 10 percent over the current bid.\r\n")
        return
    if amount < obj_get_bid(lot) and obj_get_curBidder(lot) <= -1:
        send_to_char(g, ch, "You have to bid at least the starting bid.\r\n")
        return
    money = char_get_gold(ch) + char_get_bank_gold(ch)
    if amount > (cdiv(money, 100) * 50) + money:
        send_to_char(g, ch, "You can not bid more than 150% of your total money (on hand and in the bank).\r\n")
        return
    if obj_get_aucTime(lot) + _BIDDING_TIME <= game_now(g):
        send_to_char(g, ch, "Bidding on that object has been closed.\r\n")
        return
    obj_set_bid(lot, amount)
    obj_set_curBidder(lot, ch.id)
    auc_save(g)
    # quirk: the log has the thing and the amount the wrong way round
    mud_log("AUCTION: {} has bid {} on {}", char_get_name(ch), obj_get_short_description(lot), add_commas(amount))
    for d in each_desc(g):
        tch = d.character
        if d.connected != CON_PLAYING or tch is None or char_is_npc(tch) or char_get_equipment(tch, WEAR_EYE) is None:
            continue
        if tch is ch:
            send_to_char(
                g,
                ch,
                "@RScouter Auction News@D: @GYou have bid @Y{}@G on @w{}@G@n\r\n",
                add_commas(obj_get_bid(lot)),
                obj_get_short_description(lot),
            )
        else:
            send_to_char(
                g,
                tch,
                "@RScouter Auction News@D: @GThe bid on, @w{}@G, has been raised to @Y{}@n\r\n",
                obj_get_short_description(lot),
                add_commas(obj_get_bid(lot)),
            )


@ported("do_bid")
def do_bid(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    if char_get_equipment(ch, WEAR_EYE) is None:
        send_to_char(g, ch, "You need a scouter to make an auction bid.\r\n")
        return
    if room_flagged(g, ch.in_room, room_flag.hbtc):
        send_to_char(g, ch, "This is a different dimension!\r\n")
        return
    if room_flagged(g, ch.in_room, room_flag.past):
        send_to_char(g, ch, "This is the past, nothing is being auctioned!\r\n")
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg:
        send_to_char(g, ch, "Syntax: bid [ list | # ] (amt)\r\nOr...\r\nSyntax: bid appraise (list number)\r\n")
        return
    things = sum(1 for _ in room_contents(g, _AUCTION_HOUSE))

    if str_eq_nocase(arg, "list"):
        _list_lots(g, ch)
        return
    if str_eq_nocase(arg, "appraise"):
        if not arg2:
            _bid_syntax(g, ch, "What item number did you want to appraise?\r\n")
            return
        if parse_int(arg2) < 0 or parse_int(arg2) > things:
            _bid_syntax(g, ch, "That item number doesn't exist.\r\n")
            return
        lot = _auction_lot(g, parse_int(arg2))
        if lot is None:
            send_to_char(g, ch, "That item number is not found.\r\n")
            return
        _appraise(g, ch, lot)
        return
    if not arg2:
        _bid_syntax(g, ch, "What amount did you want to bid?\r\n")
        return
    if parse_int(arg) < 0 or parse_int(arg) > things:
        _bid_syntax(g, ch, "That item number is not found.\r\n")
        return
    lot = _auction_lot(g, parse_int(arg))
    if lot is None:
        send_to_char(g, ch, "That item number is not found.\r\n")
        return
    _place_bid(g, ch, lot, parse_int(arg2))


# build, and the other ways of assembling things

_TOOLKIT = obj_vnum(386)
_CAMPFIRE = obj_vnum(1611)


@dataclass(slots=True)
class _making:
    """What ch is making, and how it's said."""

    g: GameWorld
    ch: char_data
    verb: str
    text: str
    vnum: obj_vnum = obj_vnum(0)

    def cant(self) -> None:
        send_to_char(self.g, self.ch, "You can't {} {} {}.\r\n", self.verb, AN(self.text), self.text)

    def botch(self, how: str) -> bool:
        """The thing made and unmade, as a try fails so; False if it can't be made at all."""
        made = read_object(self.g, self.vnum)
        if made is None:
            self.cant()
            return False
        extract_obj(self.g, made)
        send_to_char(self.g, self.ch, "You start to {} {} {}, {}\r\n", self.verb, AN(self.text), self.text, how)
        return True


def _truffle_touch(g: GameWorld, ch: char_data, made: obj_data) -> None:
    """A truffle's knack: one of the made thing's bonuses grows, or, if none does by the 11th try, one more is
    added."""
    aff = made.affected
    hasstat = 0
    for tries in range(1, 12):
        i = (tries - 1) % 6
        if aff[i].location > 0:
            if rand_number(g, 1, 6) <= 2:
                aff[i].modifier += rand_number(g, 1, 3)
                send_to_char(g, ch, "@YYour intuitive skill with building has made this item even better!@n\r\n")
                return
            hasstat += 1
        if tries == 11:
            send_to_char(g, ch, "@YYour intuitive skill with building has made this item even better!@n\r\n")
            aff[i + 1].location = rand_number(g, 1, 6)
            aff[i + 1].modifier += rand_number(g, 1, 3)
            return
        if tries == 6 and not hasstat:
            return


def _quality(g: GameWorld, ch: char_data, made: obj_data) -> None:
    """The made thing's worth, by how well it was made."""
    if not char_is_truffle(ch) and axion_dice(g, 8) > char_get_skill(ch, SKILL_BUILD):
        send_to_char(g, ch, "@yYou've made an inferior product. Its value will be somewhat less.@n\r\n")
        obj_set_cost(made, int(obj_get_cost(made) - (obj_get_cost(made) * 0.25)))
    elif char_is_truffle(ch) and axion_dice(g, 18) > char_get_skill(ch, SKILL_BUILD):
        send_to_char(g, ch, "@yYou've made an inferior product. Its value will be somewhat less.@n\r\n")
        obj_set_cost(made, int(obj_get_cost(made) - (obj_get_cost(made) * 0.12)))
    elif int(char_is_truffle(ch)) < char_get_skill(ch, SKILL_BUILD):  # quirk: whether a truffle, against the skill
        send_to_char(g, ch, "@YYou've made an excellent product. Its value will be somewhat more.@n\r\n")
        obj_set_cost(made, int(obj_get_cost(made) + (obj_get_cost(made) * 0.12)))


def _truffle_bonus(g: GameWorld, ch: char_data) -> None:
    if char_get_level(ch) < 100 and level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) > 0:
        gain = int(level_exp(ch, char_get_level(ch) + 1) * 0.011)
        send_to_char(g, ch, "@RExp Bonus@D: @G{}@n\r\n", add_commas(gain))
        gain_exp(g, ch, gain)
    else:
        gain_exp(g, ch, 1375000)
        send_to_char(g, ch, "@RExp Bonus@D: @G{}@n\r\n", add_commas(1375000))


@ported("do_assemble")
def do_assemble(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    text = skip_spaces(argument)
    tool: obj_data | None = None

    for kit in char_inventory(g, ch):
        if obj_get_vnum(g, kit) != _TOOLKIT or obj_get_value(kit, VAL_ALL_HEALTH) <= 0:
            continue
        tool = kit
        _tell_both(
            g,
            ch,
            None,
            "@WYou open up your toolkit and take out the necessary tools.@n",
            "@C$n@W opens up $s toolkit and takes out the necessary tools.@n",
        )

    verb = g.complete_cmd_info[cmd].command
    if not text:
        send_to_char(g, ch, "What would you like to {}?\r\n", verb)
        return
    m = _making(g, ch, verb, text)
    assembly = assemblyFindAssembly(g, until_nul(text))
    if assembly is None or assemblyGetType(g, assembly) != subcmd:
        m.cant()
        return
    m.vnum = assembly
    if not assemblyCheckComponents(g, m.vnum, ch, False):
        send_to_char(g, ch, "You haven't got all the things you need.\r\n")
        return
    if room_flagged(g, ch.in_room, room_flag.space):
        send_to_char(g, ch, "You can't do that in space.")
        return
    campfire = str_eq_nocase(text, "campfire")
    if not char_get_skill(ch, SKILL_SURVIVAL) and campfire:
        send_to_char(g, ch, "You know nothing about building campfires.\r\n")
        return
    if ("Signal" in text or "signal" in text) and char_get_skill(ch, SKILL_BUILD) < 70:
        send_to_char(g, ch, "You need at least a build skill level of 70.\r\n")
        return

    roll = 0
    if tool is None:
        send_to_char(g, ch, "You wish you had tools, but make the best out of what you do have anyway...\r\n")
        roll = 20
    if not campfire:
        # quirk: everything but a campfire needs a place a fire could burn
        if (
            room_flagged(g, ch.in_room, room_flag.space)
            or room_sect(g, ch.in_room) == SECT_WATER_NOSWIM
            or room_sunken(g, ch.in_room)
        ):
            send_to_char(g, ch, "This area will not allow a fire to burn properly.\r\n")
            return
        roll += axion_dice(g, 0)
        improve_skill(g, ch, SKILL_BUILD, 1)
        if char_get_skill(ch, SKILL_BUILD) <= roll:
            if m.botch("but mess up royally!"):
                assemblyCheckComponents(g, m.vnum, ch, True)
            return
    else:
        roll += axion_dice(g, 0 if char_get_skill(ch, SKILL_SURVIVAL) >= 90 else -10)
        improve_skill(g, ch, SKILL_BUILD, 1)
        if char_get_skill(ch, SKILL_SURVIVAL) <= roll:
            if not m.botch("but mess up royally!"):
                return
            if tool is not None and rand_number(g, 1, 3) == 3 and obj_get_value(tool, VAL_ALL_HEALTH) > 0:
                obj_set_value(tool, VAL_ALL_HEALTH, obj_get_value(tool, VAL_ALL_HEALTH) - rand_number(g, 1, 5))
                act(g, "@RYour toolset is looking a bit more worn.@n", True, ch, None, None, act_target(act_to.actor))
                if obj_get_value(tool, VAL_ALL_HEALTH) <= 0:
                    obj_set_value(tool, VAL_ALL_HEALTH, 0)
            assemblyCheckComponents(g, m.vnum, ch, True)
            return

    if axion_dice(g, 0) - cdiv(char_get_aff_abils_intel(ch), 5) > 95:
        if m.botch("but forget a couple of steps. You take it apart and give up."):
            char_set_wait(ch, PULSE_6SEC)
        return
    if rand_number(g, 1, 100) >= 92:
        if m.botch("but put it together wrong and have to stop. You take it apart and give up."):
            char_set_wait(ch, PULSE_4SEC)
        return

    made = read_object(g, m.vnum)
    if made is None:
        m.cant()
        return
    add_unique_id(g, made)
    if obj_get_vnum(g, made) != _CAMPFIRE:
        obj_to_char(g, made, ch)
        if char_is_truffle(ch):
            _truffle_touch(g, ch, made)
    else:
        obj_to_room(g, made, ch.in_room)
        obj_set_timer(made, int(char_get_skill(ch, SKILL_SURVIVAL) * 0.12))
    act(g, str_format("You {} $p.", m.verb), False, ch, made, None, act_target(act_to.actor))
    act(g, str_format("$n {}s $p.", m.verb), False, ch, made, None, act_target(act_to.room))
    assemblyCheckComponents(g, m.vnum, ch, True)
    _quality(g, ch, made)
    if char_is_truffle(ch) and rand_number(g, 1, 5) >= 4 and obj_get_cost(made) >= 500:
        _truffle_bonus(g, ch)


# put


def _is_duel_table(g: GameWorld, obj: obj_data) -> bool:
    return opt_ge(obj_get_vnum(g, obj), obj_vnum(600)) and opt_le(obj_get_vnum(g, obj), obj_vnum(603))


def _is_card_case(g: GameWorld, obj: obj_data) -> bool:
    vnum = obj_get_vnum(g, obj)
    return vnum in (obj_vnum(697), obj_vnum(698), obj_vnum(682), obj_vnum(683), obj_vnum(684)) or obj_extra_flagged(
        obj, extra_flag.cardcase
    )


def _sheath_fits(g: GameWorld, ch: char_data, obj: obj_data, sheath: obj_data) -> bool:
    """Whether a sheath has room for one more weapon, saying why not."""
    if obj_get_type_flag(obj) != ITEM_WEAPON:
        send_to_char(g, ch, "That is made to only hold weapons.\r\n")
        return False
    count = minus = 0
    for item in obj_contents(g, sheath):
        minus += obj_get_weight(item)
        count += 1
    holds = obj_get_weight(sheath) - minus
    if count >= holds:
        send_to_char(g, ch, "It can only hold {:d} weapon{} at a time.\r\n", holds, "s" if holds > 1 else "")
        return False
    return True


def _can_put(g: GameWorld, ch: char_data, obj: obj_data, cont: obj_data) -> bool:
    """Whether obj may go in cont, saying why not."""
    if obj_extra_flagged(cont, extra_flag.forged):
        act(g, "$P is forged and won't hold anything.", False, ch, None, cont, act_target(act_to.actor))
        return False
    if obj_extra_flagged(cont, extra_flag.sheath) and not _sheath_fits(g, ch, obj, cont):
        return False
    container = obj_get_type_flag(cont) == ITEM_CONTAINER
    capacity = obj_get_value(cont, VAL_CONTAINER_CAPACITY)
    if container and capacity == 0:
        act(g, "$p won't fit in $P.", False, ch, obj, cont, act_target(act_to.actor))
        return False
    if _is_duel_table(g, cont):
        send_to_char(g, ch, "You can't put cards on a duel table. You have to @Gplay@n them.\r\n")
        return False
    if _is_card_case(g, cont) and not obj_extra_flagged(obj, extra_flag.anti_hierophant):
        send_to_char(g, ch, "You can only put cards in a case.\r\n")
        return False
    if container and capacity > 0 and obj_get_weight(cont) + obj_get_weight(obj) > capacity:
        act(g, "$p won't fit in $P.", False, ch, obj, cont, act_target(act_to.actor))
        return False
    if obj_extra_flagged(obj, extra_flag.nodrop) and obj_get_in_room(cont) is not None:
        act(g, "You can't get $p out of your hand.", False, ch, obj, None, act_target(act_to.actor))
        return False
    if _is_dragon_ball(g, obj):
        send_to_char(g, ch, "You can not bag dragon balls.\r\n")
        return False
    if obj_extra_flagged(obj, extra_flag.norent):
        send_to_char(g, ch, "That isn't worth bagging. Better keep that close if you wanna keep it at all.\r\n")
        return False
    if obj_get_carried_by(cont) is None and check_saveroom_count(g, ch, obj) > 150:
        send_to_char(
            g, ch, "The save room can not hold anymore items. (150 max, count of items in containers is halved)\r\n"
        )
        return False
    return True


def _perform_put(g: GameWorld, ch: char_data, obj: obj_data, cont: obj_data) -> None:
    if not drop_otrigger(g, obj, ch) or not _can_put(g, ch, obj, cont):
        return

    obj_from_char(g, obj)
    obj_to_obj(g, obj, cont)
    if not obj_extra_flagged(obj, extra_flag.anti_hierophant):
        act(g, "$n puts $p in $P.", True, ch, obj, cont, act_target(act_to.room))
    else:
        act(
            g,
            "$n puts an @DA@wd@cv@Ce@Wnt @DD@wu@ce@Cl @mC@Ma@Wr@wd@n in $P.",
            True,
            ch,
            obj,
            cont,
            act_target(act_to.room),
        )

    # Yes, I realize this is strange until we have auto-equip on rent. -gg
    if obj_extra_flagged(obj, extra_flag.nodrop) and not obj_extra_flagged(cont, extra_flag.nodrop):
        obj_extra_set(cont, extra_flag.nodrop, True)
        act(g, "You get a strange feeling as you put $p in $P.", False, ch, obj, cont, act_target(act_to.actor))
    else:
        act(g, "You put $p in $P.", False, ch, obj, cont, act_target(act_to.actor))
    # What's put in a portal or a vehicle goes where it leads
    if obj_get_type_flag(cont) in (ITEM_PORTAL, ITEM_VEHICLE):
        obj_from_obj(g, obj)
        obj_to_room(g, obj, room_vnum(obj_get_value(cont, VAL_CONTAINER_CAPACITY)))
        if obj_get_type_flag(cont) == ITEM_PORTAL:
            act(g, "What? $U$p disappears from $P in a puff of smoke!", True, ch, obj, cont, act_target(act_to.room))
            act(g, "What? $U$p disappears from $P in a puff of smoke!", False, ch, obj, cont, act_target(act_to.actor))


def _put_some(g: GameWorld, ch: char_data, what: str, cont: obj_data, howmany: int) -> None:
    """put <object> <container>, of so many"""
    t = search_target(what)
    obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    what = t.name  # the finder takes off a "2."
    if obj is None:
        send_to_char(g, ch, "You aren't carrying {} {}.\r\n", AN(what), what)
        return
    if obj is cont and howmany == 1:
        send_to_char(g, ch, "You attempt to fold it into itself, but fail.\r\n")
        return
    for match in obj_list_from(g, char_get_inventory(ch), obj):
        if not howmany:
            break
        if not obj_named_and_visible(g, ch, what, match) or match is cont:
            continue
        howmany -= 1
        _perform_put(g, ch, match, cont)


def _put_all(g: GameWorld, ch: char_data, what: str, dotmode: find_dots, cont: obj_data) -> None:
    """put all <container>, or put all.<object> <container>"""
    found = False
    for item in char_inventory(g, ch):
        if (
            item is not cont
            and char_can_see_obj(g, ch, item)
            and (dotmode == find_dots.all or isname(what, obj_get_name(item)))
        ):
            found = True
            _perform_put(g, ch, item, cont)
    if found:
        return
    if dotmode == find_dots.all:
        send_to_char(g, ch, "You don't seem to have anything to put in it.\r\n")
    else:
        send_to_char(g, ch, "You don't seem to have any {}s.\r\n", what)


@ported("do_put")
def do_put(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """The put modes: put <object> <container>, put all.<object> <container>, put all <container>. The container must
    be carried or on the ground; what goes in it must be carried."""
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    arg3, rest = take_arg(rest)

    if not char_has_arms(g, ch):
        send_to_char(g, ch, "You have no arms!\r\n")
        return

    counted = bool(arg3) and is_number(arg1)  # put <count> <thing> <container>
    howmany = parse_int(arg1) if counted else 1
    theobj = arg2 if counted else arg1
    thecont = arg3 if counted else arg2
    obj_dotmode, theobj = find_all_dots(theobj)
    cont_dotmode, thecont = find_all_dots(thecont)

    if not theobj:
        send_to_char(g, ch, "Put what in what?\r\n")
        return
    if cont_dotmode != find_dots.indiv:
        send_to_char(g, ch, "You can only put things into one container at a time.\r\n")
        return
    if not thecont:
        send_to_char(g, ch, "What do you want to put {} in?\r\n", "it" if obj_dotmode == find_dots.indiv else "them")
        return
    _, _, cont = generic_find(
        g, thecont, flag_set(find_flag, [find_flag.obj_inv, find_flag.obj_equip, find_flag.obj_room]), ch
    )
    if cont is None:
        send_to_char(g, ch, "You don't see {} {} here.\r\n", AN(thecont), thecont)
        return
    if obj_get_type_flag(cont) not in (ITEM_CONTAINER, ITEM_PORTAL, ITEM_VEHICLE):
        act(g, "$p is not a container.", False, ch, cont, None, act_target(act_to.actor))
        return
    if obj_val_flagged(cont, container_flag.closed):
        send_to_char(g, ch, "You'd better open it first!\r\n")
        return
    if obj_dotmode == find_dots.indiv:
        _put_some(g, ch, theobj, cont, howmany)
    else:
        _put_all(g, ch, theobj, obj_dotmode, cont)


# get


def item_check(g: GameWorld, obj: obj_data, ch: char_data) -> None:
    """(handler.cpp) A humanoid mob, not a shopkeeper, wearing or wielding what it takes up if it's better."""
    if not char_is_humanoid(ch) or nn(mob_index_of(g, ch.nr)).func is shop_keeper:
        return
    if invalid_align(ch, obj) or invalid_class(ch, obj):
        return
    if obj_get_type_flag(obj) == ITEM_WEAPON:
        wielded = char_get_equipment(ch, WEAR_WIELD1)
        if wielded is None:
            perform_wear(g, ch, obj, WEAR_WIELD1)
        elif is_better(obj, wielded):
            perform_remove(g, ch, WEAR_WIELD1)
            perform_wear(g, ch, obj, WEAR_WIELD1)
    elif obj_get_type_flag(obj) in (ITEM_ARMOR, ITEM_WORN):
        where = find_eq_pos(g, ch, obj, "")
        if where < 0:  # armor with nowhere to wear it
            return
        worn = char_get_equipment(ch, where)
        if worn is None:
            perform_wear(g, ch, obj, where)
        elif is_better(obj, worn):
            perform_remove(g, ch, where)
            perform_wear(g, ch, obj, where)


def _can_take_obj(g: GameWorld, ch: char_data, obj: obj_data) -> bool:
    if not obj_wear_flagged(obj, wear_flag.take):
        act(g, "$p: you can't take that!", False, ch, obj, None, act_target(act_to.actor))
        return False
    if char_get_carry_items(ch) >= char_can_carry_n(ch):
        act(g, "$p: your arms are full!", False, ch, obj, None, act_target(act_to.actor))
        return False
    if getCurCarriedWeight(ch) + obj_get_weight(obj) > getMaxCarryWeight(g, ch):
        act(g, "$p: you can't carry that much weight.", False, ch, obj, None, act_target(act_to.actor))
        return False
    if (obj_get_weight(obj) + room_get_gravity(g, ch.in_room)) + getCurCarriedWeight(ch) > getMaxCarryWeight(g, ch):
        act(
            g,
            "$p: you can't carry that much weight because of the gravity.",
            False,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )
        return False
    return True


def _get_check_money(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    """Zenni taken up is counted as zenni, as much as can be carried."""
    value = obj_get_value(obj, VAL_MONEY_SIZE)
    if obj_get_type_flag(obj) != ITEM_MONEY or value <= 0:
        return

    if char_get_gold(ch) + value > char_gold_carry(ch):
        send_to_char(
            g,
            ch,
            "You can only carry {} zenni at your current level, and leave the rest.\r\n",
            add_commas(char_gold_carry(ch)),
        )
        act(g, "@w$n @wdrops some onto the ground.@n", False, ch, None, None, act_target(act_to.room))
        extract_obj(g, obj)
        obj_to_room(g, create_money(g, (char_get_gold(ch) + value) - char_gold_carry(ch)), ch.in_room)
        char_set_gold(ch, char_gold_carry(ch))
        return
    char_set_gold(ch, char_get_gold(ch) + value)
    extract_obj(g, obj)
    if value == 1:
        send_to_char(g, ch, "There was 1 zenni.\r\n")
        return
    send_to_char(g, ch, "There were {:d} zenni.\r\n", value)
    if char_is_affected(ch, aff_flag.group) and char_prf_flagged(g, ch, pref_flag.autosplit):
        acmd("do_split")(g, ch, str_format("{:d}", value), 0, 0)


def _scorch(g: GameWorld, holder: char_data, hurt: char_data, obj: obj_data, floor: int) -> None:
    """A hot thing burns the one who takes it up, unless they're fireproof or a demon; `hurt` is who it hurts."""
    if (
        not obj_extra_flagged(obj, extra_flag.hot)
        or char_get_bonuses(holder, BONUS_FIREPROOF) > 0
        or char_is_demon(holder)
    ):
        return
    decCurHealthPercent(g, hurt, 0.25, floor)
    if char_get_bonuses(holder, BONUS_FIREPRONE) > 0:
        decCurHealthPercent(g, hurt, 1, 1)
    char_aff_set(holder, aff_flag.burned, True)
    _tell_both(g, holder, None, "@RYou are burned by it!@n", "@R$n@R is burned by it!@n")


def _taken(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    """What's been taken up, and is held now."""
    if char_is_npc(ch):
        item_check(g, obj, ch)
    _get_check_money(g, ch, obj)


def _at_another_table(g: GameWorld, ch: char_data, cont: obj_data) -> bool:
    seat = char_get_sits(g, ch)
    if seat is None:
        return False
    sv, cv = obj_get_vnum(g, seat), obj_get_vnum(g, cont)
    return (
        opt_gt(sv, obj_vnum(603))
        and opt_lt(sv, obj_vnum(608))
        and obj_vnum(raw_or_none(sv) - 4) != cv
        and opt_gt(cv, obj_vnum(599))
        and opt_lt(cv, obj_vnum(604))
    )


def _perform_get_from_container(
    g: GameWorld, ch: char_data, obj: obj_data, cont: obj_data, mode: find_flag | None
) -> None:
    if mode not in (find_flag.obj_inv, find_flag.obj_equip) and not _can_take_obj(g, ch, obj):
        return
    if char_get_carry_items(ch) >= char_can_carry_n(ch):
        act(g, "$p: you can't hold any more items.", False, ch, obj, None, act_target(act_to.actor))
        return
    if _at_another_table(g, ch, cont):
        send_to_char(g, ch, "You aren't playing at that table!\r\n")
        return
    if not get_otrigger(g, obj, ch):
        return
    obj_from_obj(g, obj)
    obj_to_char(g, obj, ch)
    drawn = obj_extra_flagged(cont, extra_flag.sheath)
    act(g, "You draw $p from $P." if drawn else "You get $p from $P.", False, ch, obj, cont, act_target(act_to.actor))
    act(g, "$n draws $p from $P." if drawn else "$n gets $p from $P.", True, ch, obj, cont, act_target(act_to.room))
    # quirk: a hot thing taken from a container may burn the last of one's health, as taking it up doesn't
    _scorch(g, ch, ch, obj, 0)
    _taken(g, ch, obj)


def _get_from_container(
    g: GameWorld, ch: char_data, cont: obj_data, arg: str, mode: find_flag | None, howmany: int
) -> None:
    dotmode, arg = find_all_dots(arg)

    if obj_val_flagged(cont, container_flag.closed):
        act(g, "$p is closed.", False, ch, cont, None, act_target(act_to.actor))
        return
    if dotmode == find_dots.indiv:
        t = search_target(arg)
        obj = get_obj_in_list_vis(g, ch, t, obj_get_contains(cont))
        arg = t.name  # the finder takes off a "2."
        if obj is None:
            act(
                g,
                str_format("There doesn't seem to be {} {} in $p.", AN(arg), arg),
                False,
                ch,
                cont,
                None,
                act_target(act_to.actor),
            )
            return
        for match in obj_list_from(g, obj_get_contains(cont), obj):
            if not obj_named_and_visible(g, ch, arg, match):
                continue
            if not howmany:
                break
            howmany -= 1
            _perform_get_from_container(g, ch, match, cont, mode)
        return
    if dotmode == find_dots.alldot and not arg:
        send_to_char(g, ch, "Get all of what?\r\n")
        return
    found = False
    for item in obj_contents(g, cont):
        if char_can_see_obj(g, ch, item) and (dotmode == find_dots.all or isname(arg, obj_get_name(item))):
            found = True
            _perform_get_from_container(g, ch, item, cont, mode)
    if found:
        return
    if dotmode == find_dots.all:
        act(g, "$p seems to be empty.", False, ch, cont, None, act_target(act_to.actor))
    else:
        act(
            g, str_format("You can't seem to find any {}s in $p.", arg), False, ch, cont, None, act_target(act_to.actor)
        )


def _find_exdesc_keywords(word: str, descs: list[extra_descr_data]) -> str:
    for i in descs:
        if isname(word, until_nul(i.keyword)):
            return until_nul(i.keyword)
    return ""


def _get_from_room(g: GameWorld, ch: char_data, arg: str, howmany: int) -> None:
    here = ch.in_room

    # Are they trying to take something in a room extra description?
    if find_exdesc(arg, room_ex_description(g, here)) is not None:
        send_to_char(g, ch, "You can't take {} {}.\r\n", AN(arg), arg)
        return
    dotmode, arg = find_all_dots(arg)

    if dotmode == find_dots.indiv:
        descword = _find_exdesc_keywords(arg, room_ex_description(g, here))
        if descword:
            send_to_char(g, ch, "{}: you can't take that!\r\n", fname(descword))
            return
        contents = room_contents_slot(g, here) or id_list()
        t = search_target(arg)
        obj = get_obj_in_list_vis(g, ch, t, contents)
        arg = t.name  # the finder takes off a "2."
        if obj is None:
            send_to_char(g, ch, "You don't see {} {} here.\r\n", AN(arg), arg)
            return
        for match in obj_list_from(g, contents, obj):
            if not obj_named_and_visible(g, ch, arg, match):
                continue
            if not howmany:
                break
            howmany -= 1
            perform_get_from_room(g, ch, match)
        return
    if dotmode == find_dots.alldot and not arg:
        send_to_char(g, ch, "Get all of what?\r\n")
        return
    found = False
    for item in room_contents(g, here):
        if char_can_see_obj(g, ch, item) and (dotmode == find_dots.all or isname(arg, obj_get_name(item))):
            found = True
            perform_get_from_room(g, ch, item)
    if found:
        return
    if dotmode == find_dots.all:
        send_to_char(g, ch, "There doesn't seem to be anything here.\r\n")
    else:
        send_to_char(g, ch, "You don't see any {}s here.\r\n", arg)


def _get_from_one(g: GameWorld, ch: char_data, what: str, from_: str, amount: int) -> None:
    """get <things> <container>"""
    mode, _, cont = generic_find(
        g, from_, flag_set(find_flag, [find_flag.obj_inv, find_flag.obj_equip, find_flag.obj_room]), ch
    )
    if cont is None:
        send_to_char(g, ch, "You don't have {} {}.\r\n", AN(from_), from_)
    elif obj_get_type_flag(cont) == ITEM_VEHICLE:
        send_to_char(g, ch, "You will need to enter it first.\r\n")
    elif obj_get_type_flag(cont) != ITEM_CONTAINER and not (
        obj_get_type_flag(cont) == ITEM_PORTAL and obj_val_flagged(cont, container_flag.closeable)
    ):
        act(g, "$p is not a container.", False, ch, cont, None, act_target(act_to.actor))
    else:
        _get_from_container(g, ch, cont, what, mode, amount)


def _get_from_all(g: GameWorld, ch: char_data, what: str, from_: str, dotmode: find_dots, amount: int) -> None:
    """get <things> all.<containers>, or all of them: those carried, then those in the room"""
    found = False

    def from_each(cont: obj_data, mode: find_flag) -> None:
        nonlocal found
        if not char_can_see_obj(g, ch, cont) or (dotmode != find_dots.all and not isname(from_, obj_get_name(cont))):
            return
        if obj_get_type_flag(cont) == ITEM_CONTAINER:
            found = True
            _get_from_container(g, ch, cont, what, mode, amount)
        elif dotmode == find_dots.alldot:
            found = True
            act(g, "$p is not a container.", False, ch, cont, None, act_target(act_to.actor))

    for thing in char_inventory(g, ch):
        from_each(thing, find_flag.obj_inv)
    for item in room_contents(g, ch.in_room):
        from_each(item, find_flag.obj_room)
    if found:
        return
    if dotmode == find_dots.all:
        send_to_char(g, ch, "You can't seem to find any containers.\r\n")
    else:
        send_to_char(g, ch, "You can't seem to find any {}s here.\r\n", from_)


def perform_get_from_room(g: GameWorld, ch: char_data, obj: obj_data) -> bool:
    """ch takes up obj from the room, if they can (always False, as the C++ returns)."""
    if obj_get_sitting(g, obj) is not None:
        send_to_char(g, ch, "Someone is on that!\r\n")
        return False
    if obj_extra_flagged(obj, extra_flag.buried):
        send_to_char(g, ch, "Get what?\r\n")
        return False
    if _in_garden(g, ch.in_room):
        send_to_char(g, ch, "You can't get things from a garden. Help garden.\r\n")
        return False
    if not _can_take_obj(g, ch, obj) or not get_otrigger(g, obj, ch):
        return False
    obj_from_room(g, obj)
    obj_to_char(g, obj, ch)
    _tell_both(g, ch, obj, "You get $p.", "$n gets $p.")
    _scorch(g, ch, ch, obj, 1)
    _taken(g, ch, obj)
    return False


@ported("do_get")
def do_get(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    arg3, rest = take_arg(rest)

    if not char_has_arms(g, ch):
        send_to_char(g, ch, "You have no arms!\r\n")
        return
    if not arg1:
        send_to_char(g, ch, "Get what?\r\n")
        return
    if not arg2:
        _get_from_room(g, ch, arg1, 1)
        return
    if is_number(arg1) and not arg3:
        _get_from_room(g, ch, arg2, parse_int(arg1))
        return
    amount = 1
    if is_number(arg1):
        amount = parse_int(arg1)
        arg1 = arg2
        arg2 = arg3
    cont_dotmode, arg2 = find_all_dots(arg2)
    if cont_dotmode == find_dots.indiv:
        _get_from_one(g, ch, arg1, arg2, amount)
        return
    if cont_dotmode == find_dots.alldot and not arg2:
        send_to_char(g, ch, "Get from all of what?\r\n")
        return
    _get_from_all(g, ch, arg1, arg2, cont_dotmode, amount)


# drop, junk and donate


def _log_imm_drop(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    if char_get_admlevel(ch) <= 0:
        return
    text = str_format(
        "IMM DROP: {} dropped {} in room [{:d}]",
        char_get_name(ch),
        obj_get_short_description(obj),
        raw_or_none(obj_get_in_room(obj)),
    )
    send_to_imm(g, text)
    log_imm_action(g, text)


def _perform_drop_gold(g: GameWorld, ch: char_data, amount: int, mode: int, rdr: room_vnum | None) -> None:
    if amount <= 0:
        send_to_char(g, ch, "Heh heh heh.. we are jolly funny today, eh?\r\n")
        return
    if char_get_gold(ch) < amount:
        send_to_char(g, ch, "You don't have that many zenni!\r\n")
        return
    if mode == SCMD_JUNK:
        act(
            g,
            str_format("$n drops {} which disappears in a puff of smoke!", money_desc(amount)),
            False,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        send_to_char(g, ch, "You drop some zenni which disappears in a puff of smoke!\r\n")
    else:
        char_set_wait(ch, PULSE_1SEC)  # to prevent zenni-bombing
        obj = nn(create_money(g, amount))
        if mode == SCMD_DONATE:
            send_to_char(g, ch, "You throw some zenni into the air where it disappears in a puff of smoke!\r\n")
            act(
                g,
                "$n throws some gold into the air where it disappears in a puff of smoke!",
                False,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            obj_to_room(g, obj, rdr)
            act(g, "$p suddenly appears in a puff of orange smoke!", False, None, obj, None, act_target(act_to.room))
        else:
            if not drop_wtrigger(g, obj, ch):
                extract_obj(g, obj)
                return
            act(g, str_format("$n drops {}.", money_desc(amount)), True, ch, None, None, act_target(act_to.room))
            send_to_char(g, ch, "You drop some zenni.\r\n")
            obj_to_room(g, obj, ch.in_room)
            _log_imm_drop(g, ch, obj)
    char_set_gold(ch, char_get_gold(ch) - amount)


def _can_drop_dragon_ball(g: GameWorld, ch: char_data, obj: obj_data, mode: int, sname: str) -> bool:
    """Whether a dragon ball may be let go of here, saying why not."""
    here = ch.in_room

    def refuse(where: str) -> bool:
        act(g, str_format("You can't {} $p {}!", sname, where), False, ch, obj, None, act_target(act_to.actor))
        return False

    if room_flagged(g, here, room_flag.space):
        return refuse("in space")
    if _in_garden(g, here):
        act(
            g,
            str_format("You can't {} $p in here. Read help garden.", sname),
            False,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )
        return False
    if mode == SCMD_DROP and obj_extra_flagged(obj, extra_flag.norent):
        act(g, "You drop $p but it gets lost on the ground!", False, ch, obj, None, act_target(act_to.actor))
        obj_from_char(g, obj)
        extract_obj(g, obj)
        return False
    if room_flagged(g, here, room_flag.noinstant):
        return refuse("in this protected area")
    if room_flagged(g, here, room_flag.ship):
        return refuse("on a private ship")
    if room_flagged(g, here, room_flag.house):
        return refuse("in a private house")
    return True


def _perform_drop(g: GameWorld, ch: char_data, obj: obj_data, mode: int, sname: str, rdr: room_vnum | None) -> None:
    if not drop_otrigger(g, obj, ch):
        return
    if mode == SCMD_DROP and not drop_wtrigger(g, obj, ch):
        return

    def refuse(why: str) -> None:
        act(g, why, False, ch, obj, None, act_target(act_to.actor))

    if obj_get_vnum(g, obj) in (obj_vnum(17), obj_vnum(17998)):
        refuse(str_format("You can't {} $p, it is grafted into your soul :P", sname))
        return
    if _is_dragon_ball(g, obj) and not _can_drop_dragon_ball(g, ch, obj, mode, sname):
        return
    if obj_extra_flagged(obj, extra_flag.nodrop) and char_get_admlevel(ch) < 1:
        refuse(str_format("You can't {} $p, it must be CURSED!", sname))
        return
    if mode in (SCMD_DONATE, SCMD_JUNK) and obj_extra_flagged(obj, extra_flag.nodonate):
        refuse(str_format("You can't {} $p!", sname))
        return

    act(g, str_format("You {} $p.", sname), False, ch, obj, None, act_target(act_to.actor))
    act(g, str_format("$n {}s $p.", sname), True, ch, obj, None, act_target(act_to.room))
    obj_from_char(g, obj)

    if mode == SCMD_DONATE:
        obj_to_room(g, obj, rdr)
        act(g, "$p suddenly appears in a puff a smoke!", False, None, obj, None, act_target(act_to.room))
        return
    if mode == SCMD_JUNK:
        extract_obj(g, obj)
        return
    if room_get_geffect(g, ch.in_room) == 6:
        if not obj_extra_flagged(obj, extra_flag.unbreakable):
            act(g, "$p melts in the lava!", False, ch, obj, None, act_target(act_to.actor))
            act(g, "$p melts in the lava!", False, ch, obj, None, act_target(act_to.room))
            extract_obj(g, obj)
            return
        act(g, "$p plops down on some cooled lava!", False, ch, obj, None, act_target(act_to.actor))
        act(g, "$p plops down on some cooled lava!", False, ch, obj, None, act_target(act_to.room))
    obj_to_room(g, obj, ch.in_room)
    _log_imm_drop(g, ch, obj)


def _donating(g: GameWorld, ch: char_data, mode: int, rdr: room_vnum | None) -> tuple[bool, int, room_vnum | None]:
    """Where donations go: a donation room, or the junk, by a roll; False if there's nowhere. (And the mode and room,
    as the C++ changes them.)"""
    rooms = g.config_info.room_nums
    # fail + double chance for room 1
    num_don_rooms = (
        (rooms.donation_room_1 is not None) * 2
        + (rooms.donation_room_2 is not None)
        + (rooms.donation_room_3 is not None)
        + 1
    )
    # quirk: the roll is of more rooms than there may be, and past them it leaves room 0
    match rand_number(g, 0, num_don_rooms):
        case 0:
            mode = SCMD_JUNK
        case 1 | 2:
            rdr = rooms.donation_room_1
        case 3:
            rdr = rooms.donation_room_2
        case 4:
            rdr = rooms.donation_room_3
        case _:
            pass
    if room_of(g, rdr) is not None:
        return True, mode, rdr
    send_to_char(g, ch, "Sorry, you can't donate anything right now.\r\n")
    return False, mode, rdr


_SAVE_ROOM_FULL = "Some of the items couldn't be dropped into this save room. It is too full. (150 max, containers half the count inside)\r\n"


@ported("do_drop")
def do_drop(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_has_arms(g, ch):
        send_to_char(g, ch, "You have no arms!\r\n")
        return
    if _in_garden(g, ch.in_room):
        send_to_char(g, ch, "You can not do that in a garden.\r\n")
        return

    rdr: room_vnum | None = room_vnum(0)
    mode = SCMD_DROP
    sname = "drop"
    if subcmd == SCMD_JUNK:
        sname = "junk"
        mode = SCMD_JUNK
    elif subcmd == SCMD_DONATE:
        sname = "donate"
        mode = SCMD_DONATE
        ok, mode, rdr = _donating(g, ch, mode, rdr)
        if not ok:
            return

    arg, rest = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "What do you want to {}?\r\n", sname)
        return
    if is_number(arg):
        multi = parse_int(arg)
        arg, rest = take_arg(rest)
        if str_eq_nocase("zenni", arg) or str_eq_nocase("gold", arg):
            _perform_drop_gold(g, ch, multi, mode, rdr)
            return
        if multi <= 0:
            send_to_char(g, ch, "Yeah, that makes sense.\r\n")
            return
        if not arg:
            send_to_char(g, ch, "What do you want to {} {:d} of?\r\n", sname, multi)
            return
        t = search_target(arg)
        obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
        arg = t.name  # the finder takes off a "2."
        if obj is None:
            send_to_char(g, ch, "You don't seem to have any {}s.\r\n", arg)
            return
        if check_saveroom_count(g, ch, obj) > 150:
            send_to_char(
                g,
                ch,
                "The save room you are in can not hold anymore items! (150 max, count of items in containers is halved)\r\n",
            )
            return
        for match in obj_list_from(g, char_get_inventory(ch), obj):
            if not obj_named_and_visible(g, ch, arg, match):
                continue
            _perform_drop(g, ch, match, mode, sname, rdr)
            multi -= 1
            if not multi:
                break
        return

    dotmode, arg = find_all_dots(arg)
    # Can't junk or donate all
    if dotmode == find_dots.all and subcmd in (SCMD_JUNK, SCMD_DONATE):
        send_to_char(
            g,
            ch,
            "Go to the dump if you want to junk EVERYTHING!\r\n"
            if subcmd == SCMD_JUNK
            else "Go do the donation room if you want to donate EVERYTHING!\r\n",
        )
        return

    # Each thing dropped, unless the save room here is full
    full = False

    def drop_or_note(thing: obj_data) -> None:
        nonlocal full
        if check_saveroom_count(g, ch, thing) > 150:
            full = True
        else:
            _perform_drop(g, ch, thing, mode, sname, rdr)

    if dotmode == find_dots.all:
        if not char_get_inventory(ch):
            send_to_char(g, ch, "You don't seem to be carrying anything.\r\n")
            return
        for thing in char_inventory(g, ch):
            drop_or_note(thing)
        if full:
            send_to_char(g, ch, _SAVE_ROOM_FULL)
        return
    if dotmode == find_dots.alldot:
        if not arg:
            send_to_char(g, ch, "What do you want to {} all of?\r\n", sname)
            return
        t = search_target(arg)
        obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
        arg = t.name
        if obj is None:
            send_to_char(g, ch, "You don't seem to have any {}s.\r\n", arg)
            return
        for match in obj_list_from(g, char_get_inventory(ch), obj):
            if obj_named_and_visible(g, ch, arg, match):
                drop_or_note(match)
        if full:
            send_to_char(g, ch, _SAVE_ROOM_FULL)
        return

    t = search_target(arg)
    obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    arg = t.name
    if obj is None:
        send_to_char(g, ch, "You don't seem to have {} {}.\r\n", AN(arg), arg)
    elif check_saveroom_count(g, ch, obj) > 150:
        send_to_char(
            g,
            ch,
            "The item couldn't be dropped into this save room. It is too full. (150 max, containers half the count inside)\r\n",
        )
    else:
        _perform_drop(g, ch, obj, mode, sname, rdr)


# give


def _log_imm_give(g: GameWorld, ch: char_data, vict: char_data, what: str) -> None:
    if char_get_admlevel(ch) <= 0 or char_is_npc(vict):
        return
    text = str_format("IMM GIVE: {} has given {} to {}.", char_get_name(ch), what, char_get_name(vict))
    send_to_imm(g, text)
    log_imm_action(g, text)


def _cant_take(g: GameWorld, ch: char_data, vict: char_data, obj: obj_data, why: str) -> None:
    """vict can't take obj, ch is told why; a mob that tried drops it."""
    act(g, why, False, ch, None, vict, act_target(act_to.actor))
    if not char_is_npc(ch):
        return
    act_triple(
        g,
        act_msgs(
            "",
            "$n@n drops $p because you can't carry anymore.",
            "$n@n drops $p on the ground since $N's unable to carry it.",
            True,
        ),
        ch,
        obj,
        vict,
    )
    obj_from_char(g, obj)
    obj_to_room(g, obj, ch.in_room)


def _perform_give(g: GameWorld, ch: char_data, vict: char_data, obj: obj_data) -> None:
    if not give_otrigger(g, obj, ch, vict) or not receive_mtrigger(g, vict, ch, obj):
        return

    if obj_extra_flagged(obj, extra_flag.nodrop):
        act(g, "You can't let go of $p!!  Yeech!", False, ch, obj, None, act_target(act_to.actor))
        return
    if char_get_carry_items(vict) >= char_can_carry_n(vict):
        _cant_take(g, ch, vict, obj, "$N seems to have $S hands full.")
        return
    if char_is_npc(vict) and obj_extra_flagged(obj, extra_flag.forged):
        act(g, "$n tries to hand $p to $N.", True, ch, obj, vict, act_target(act_to.notvict))
        acmd("do_say")(g, vict, "I don't want that piece of junk.", 0, 0)
        return
    if obj_get_weight(obj) + getCurCarriedWeight(vict) > getMaxCarryWeight(g, vict):
        _cant_take(g, ch, vict, obj, "$E can't carry that much weight.")
        return
    if (obj_get_weight(obj) + room_get_gravity(g, vict.in_room)) + getCurCarriedWeight(vict) > getMaxCarryWeight(
        g, vict
    ):
        _cant_take(g, ch, vict, obj, "$E can't carry that much weight because of the gravity.")
        return
    if not char_is_npc(vict) and not char_is_npc(ch) and char_prf_flagged(g, vict, pref_flag.nogive):
        act_triple(
            g,
            act_msgs(
                "$N refuses to accept $p at this time.",
                "$n tries to give you $p, but you are refusing to be handed things.",
                "$n tries to give $N, $p, but $E is refusing to be handed things right now.",
            ),
            ch,
            obj,
            vict,
        )
        return
    obj_from_char(g, obj)
    obj_to_char(g, obj, vict)
    act_triple(g, act_msgs("You give $p to $N.", "$n gives you $p.", "$n gives $p to $N.", True), ch, obj, vict)
    # quirk: the one burned isn't the one hurt, who is the giver
    _scorch(g, vict, ch, obj, 1)


def _give_and_log(g: GameWorld, ch: char_data, vict: char_data, obj: obj_data) -> None:
    _perform_give(g, ch, vict, obj)
    _log_imm_give(g, ch, vict, obj_get_short_description(obj))


def _give_find_vict(g: GameWorld, ch: char_data, arg: str) -> char_data | None:
    """Who ch means to give to, or None, having said why not."""
    name = skip_spaces(arg)
    if not name:
        send_to_char(g, ch, "To who?\r\n")
        return None
    t = search_target(name)
    vict = get_char_vis(g, ch, t, find_flag.char_room)
    if vict is None:
        send_to_char(g, ch, g.config_info.play.NOPERSON)
        if char_is_npc(ch):
            send_to_imm(g, str_format("Mob Give: Victim, {}, doesn't exist.", t.name))
        return None
    if vict is ch:
        send_to_char(g, ch, "What's the point of that?\r\n")
        return None
    return vict


def _perform_give_gold(g: GameWorld, ch: char_data, vict: char_data, amount: int) -> None:
    pays = char_is_npc(ch) or not char_adm_flagged(ch, admin_flag.money)
    if amount <= 0:
        send_to_char(g, ch, "Heh heh heh ... we are jolly funny today, eh?\r\n")
        return
    if char_get_gold(ch) < amount and pays:
        send_to_char(g, ch, "You don't have that much zenni!\r\n")
        return
    if char_get_gold(vict) + amount > char_gold_carry(vict):
        send_to_char(g, ch, "They can't carry that much zenni.\r\n")
        return
    send_to_char(g, ch, g.config_info.play.OK)
    act(g, str_format("$n gives you {:d} zenni.", amount), False, ch, None, vict, act_target(act_to.vict))
    act(g, str_format("$n gives {} to $N.", money_desc(amount)), True, ch, None, vict, act_target(act_to.notvict))
    if pays:
        char_set_gold(ch, char_get_gold(ch) - amount)
    char_set_gold(vict, char_get_gold(vict) + amount)
    bribe_mtrigger(g, vict, ch, amount)


def _give_counted(g: GameWorld, ch: char_data, amount: int, rest: str) -> None:
    """give <count> <things> <who>, or give <count> zenni <who>"""
    arg, rest = take_arg(rest)

    if str_eq_nocase("zenni", arg) or str_eq_nocase("gold", arg):
        arg, rest = take_arg(rest)
        vict = _give_find_vict(g, ch, arg)
        if vict is None:
            return
        _perform_give_gold(g, ch, vict, amount)
        _log_imm_give(g, ch, vict, str_format("{} zenni", add_commas(amount)))
        return
    if not arg:
        send_to_char(g, ch, "What do you want to give {:d} of?\r\n", amount)
        return
    vict = _give_find_vict(g, ch, rest)
    if vict is None:
        return
    t = search_target(arg)
    obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    arg = t.name
    if obj is None:
        send_to_char(g, ch, "You don't seem to have any {}s.\r\n", arg)
        return
    for match in obj_list_from(g, char_get_inventory(ch), obj):
        if not obj_named_and_visible(g, ch, arg, match):
            continue
        if not amount:
            break
        amount -= 1
        _give_and_log(g, ch, vict, match)


@ported("do_give")
def do_give(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)

    if not char_has_arms(g, ch):
        send_to_char(g, ch, "You have no arms!\r\n")
        return
    reveal_hiding(g, ch, 0)
    if not arg:
        send_to_char(g, ch, "Give what to who?\r\n")
        return
    if is_number(arg):
        _give_counted(g, ch, parse_int(arg), rest)
        return

    who, rest = take_arg(rest)
    vict = _give_find_vict(g, ch, who)
    if vict is None:
        return
    dotmode, arg = find_all_dots(arg)
    if dotmode == find_dots.indiv:
        t = search_target(arg)
        obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
        arg = t.name
        if obj is None:
            send_to_char(g, ch, "You don't seem to have {} {}.\r\n", AN(arg), arg)
        else:
            _give_and_log(g, ch, vict, obj)
        return
    if dotmode == find_dots.alldot and not arg:
        send_to_char(g, ch, "All of what?\r\n")
        return
    if not char_get_inventory(ch):
        send_to_char(g, ch, "You don't seem to be holding anything.\r\n")
        return
    for item in char_inventory(g, ch):
        if char_can_see_obj(g, ch, item) and (dotmode == find_dots.all or isname(arg, obj_get_name(item))):
            _give_and_log(g, ch, vict, item)


def weight_change_object(g: GameWorld, obj: obj_data, weight: int) -> None:
    """obj's weight changed by so much, taking it out and putting it back where it is so its holder's load follows."""
    carrier = obj_get_carried_by(obj)
    holder = obj_get_in_obj(obj)
    if obj_get_in_room(obj) is not None:
        obj_set_weight(obj, obj_get_weight(obj) + weight)
    elif carrier is not None:
        obj_from_char(g, obj)
        obj_set_weight(obj, obj_get_weight(obj) + weight)
        obj_to_char(g, obj, carrier)
    elif holder is not None:
        obj_from_obj(g, obj)
        obj_set_weight(obj, obj_get_weight(obj) + weight)
        obj_to_obj(g, obj, holder)
    else:
        mud_log("SYSERR: Unknown attempt to subtract weight from an object.")


# drink, eat and pour, and the things they hold


def _poison(g: GameWorld, ch: char_data, duration: int) -> None:
    af = affected_type(type=SPELL_POISON, duration=duration, modifier=0, location=APPLY_NONE, bitvector=aff_flag.poison)
    affect_join(g, ch, af, False, False, False, False)


def _wellspring(g: GameWorld, ch: char_data, always_full: bool) -> None:
    """A wellspring's drink restores ki; quirk: the water around always says it's full."""
    amount = int(
        ((getMaxKI(g, ch) * 0.005) + (char_get_aff_abils_wis(ch) * rand_number(g, 80, 100)))
        * char_get_skill(ch, SKILL_WELLSPRING)
    )
    if incCurKI(g, ch, amount, True) == getMaxKI(g, ch) or always_full:
        send_to_char(g, ch, "You feel your ki return to full strength.\r\n")
    else:
        send_to_char(g, ch, "You feel your ki has rejuvenated.\r\n")


def _quenched(g: GameWorld, ch: char_data) -> None:
    if char_get_conditions(g, ch, THIRST) >= 48:
        send_to_char(g, ch, "You don't feel thirsty anymore.\r\n")


def _drink_around(g: GameWorld, ch: char_data, wasthirsty: int, subcmd: int) -> None:
    """A drink from the water around ch, if there is any."""
    water = room_sect(g, ch.in_room) in (SECT_WATER_SWIM, SECT_WATER_NOSWIM, SECT_UNDERWATER)
    if not water and not room_sunken(g, ch.in_room):
        send_to_char(g, ch, "Drink from what?\r\n")
        return
    act(g, "$n takes a refreshing drink from the surrounding water.", True, ch, None, None, act_target(act_to.room))
    send_to_char(g, ch, "You take a refreshing drink from the surrounding water.\r\n")
    gain_condition(g, ch, THIRST, 1)
    if (
        char_get_skill(ch, SKILL_WELLSPRING)
        and (getCurKI(g, ch) < getMaxKI(g, ch) if water else not isFullKI(ch))
        and wasthirsty <= 30
        and subcmd != SCMD_SIP
    ):
        _wellspring(g, ch, water)
    _quenched(g, ch)


def _drinkable(g: GameWorld, ch: char_data, temp: obj_data, on_ground: bool) -> bool:
    """Whether ch can drink from temp, saying why not."""
    if obj_get_type_flag(temp) not in (ITEM_DRINKCON, ITEM_FOUNTAIN):
        if obj_get_vnum(g, temp) == obj_vnum(86) and not on_ground:  # a ki potion
            act_triple(
                g,
                act_msgs(
                    "@wYou uncork the $p and tip it to your lips. Drinking it down you feel a warmth flow through your body and your ki returns to full strength .@n",
                    "",
                    "@C$n@w uncorks the $p and tips it to $s lips. Drinking it down and then smiling.@n",
                    True,
                ),
                ch,
                temp,
                None,
            )
            obj_from_char(g, temp)
            extract_obj(g, temp)
            restoreKI(ch, True)
            gain_condition(g, ch, THIRST, 8)
        elif obj_get_vnum(g, temp) == obj_vnum(86):
            send_to_char(g, ch, "You need to pick that up first.\r\n")
        else:
            send_to_char(g, ch, "You can't drink from that!\r\n")
        return False
    if on_ground and obj_get_type_flag(temp) == ITEM_DRINKCON:
        send_to_char(g, ch, "You have to be holding that to drink from it.\r\n")
        return False
    if obj_extra_flagged(temp, extra_flag.broken):
        send_to_char(g, ch, "Seems like it's broken!\r\n")
        return False
    if obj_extra_flagged(temp, extra_flag.forged):
        send_to_char(g, ch, "Seems like it doesn't work, maybe it is fake...\r\n")
        return False
    if char_get_conditions(g, ch, DRUNK) > 10 and char_get_conditions(g, ch, THIRST) > 0:
        # The pig is drunk
        send_to_char(g, ch, "You can't seem to get close enough to your mouth.\r\n")
        act(g, "$n tries to drink but misses $s mouth!", True, ch, None, None, act_target(act_to.room))
        return False
    if obj_get_value(temp, VAL_DRINKCON_HOWFULL) <= 0 and obj_get_value(temp, VAL_DRINKCON_CAPACITY) >= 1:
        send_to_char(g, ch, "It's empty.\r\n")
        return False
    return True


@ported("do_drink")
def do_drink(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch):
        return
    if char_is_android(ch) or char_get_conditions(g, ch, THIRST) < 0:
        send_to_char(g, ch, "You need not drink!\r\n")
        return
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if (
        char_get_conditions(g, ch, HUNGER) <= 1
        and char_get_conditions(g, ch, THIRST) >= 2
        and not char_is_namek(ch)
        and char_get_genome(ch, 0) != 3
        and char_get_genome(ch, 1) != 3
    ):
        send_to_char(g, ch, "You need to eat first!\r\n")
        return
    wasthirsty = char_get_conditions(g, ch, THIRST)
    if not arg:
        _drink_around(g, ch, wasthirsty, subcmd)
        return

    on_ground = False
    t = search_target(arg)
    temp = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    if temp is None:
        t.number = None
        temp = get_obj_in_list_vis(g, ch, t, room_contents_slot(g, ch.in_room) or id_list())
        if temp is None:
            send_to_char(g, ch, "You can't find it!\r\n")
            return
        on_ground = True
    if not _drinkable(g, ch, temp, on_ground) or not consume_otrigger(g, temp, ch, consume_cmd.drink):
        return

    if subcmd == SCMD_DRINK:
        act(
            g,
            str_format("$n drinks {} from $p.", drinks[obj_get_value(temp, VAL_DRINKCON_LIQUID)]),
            True,
            ch,
            temp,
            None,
            act_target(act_to.room),
        )
        send_to_char(g, ch, "You drink the {}.\r\n", drinks[obj_get_value(temp, VAL_DRINKCON_LIQUID)])
        if obj_get_action_description(temp):
            act(g, obj_get_action_description(temp), True, ch, temp, None, act_target(act_to.actor))
        amount = 4
    else:
        act(g, "$n sips from $p.", True, ch, temp, None, act_target(act_to.room))
        send_to_char(g, ch, "It tastes like {}.\r\n", drinks[obj_get_value(temp, VAL_DRINKCON_LIQUID)])
        if obj_get_value(temp, VAL_DRINKCON_POISON):
            send_to_char(g, ch, "It has a sickening taste! Better not eat it...")
            return
        amount = 1
    amount = min(amount, obj_get_value(temp, VAL_DRINKCON_HOWFULL))

    # What's eternal (of no capacity) weighs no less
    if obj_get_value(temp, VAL_DRINKCON_CAPACITY) > 0:
        weight_change_object(g, temp, -min(amount, obj_get_weight(temp)))

    liquid = obj_get_value(temp, VAL_DRINKCON_LIQUID)
    gain_condition(g, ch, DRUNK, drink_aff[liquid][DRUNK] * amount)
    gain_condition(g, ch, HUNGER, drink_aff[liquid][HUNGER] * amount)
    gain_condition(g, ch, THIRST, drink_aff[liquid][THIRST] * amount)
    if char_get_foodr(ch) == 0 and subcmd != SCMD_SIP:
        incCurST(g, ch, cdiv(getMaxST(g, ch), 100) * amount, True)
        char_set_foodr(ch, 2)
        send_to_char(g, ch, "You feel rejuvinated by it.\r\n")
    if (
        char_get_skill(ch, SKILL_WELLSPRING)
        and getCurKI(g, ch) < getMaxKI(g, ch)
        and wasthirsty <= 30
        and subcmd != SCMD_SIP
        and liquid in (LIQ_WATER, 14, 15)
    ):
        _wellspring(g, ch, False)

    if char_get_conditions(g, ch, DRUNK) > 10:
        send_to_char(g, ch, "You feel drunk.\r\n")
    _quenched(g, ch)

    if obj_get_value(temp, VAL_DRINKCON_POISON) and (
        not char_is_mutant(ch) or (char_get_genome(ch, 0) != 7 and char_get_genome(ch, 1) != 7)
    ):
        send_to_char(g, ch, "Oops, it tasted rather strange!\r\n")
        act(g, "$n chokes and utters some strange sounds.", True, ch, None, None, act_target(act_to.room))
        _poison(g, ch, amount * 3)
    # What's eternal doesn't empty, nor is it unpoisoned
    if obj_get_value(temp, VAL_DRINKCON_CAPACITY) > 0:
        obj_set_value(temp, VAL_DRINKCON_HOWFULL, obj_get_value(temp, VAL_DRINKCON_HOWFULL) - amount)
        if not obj_get_value(temp, VAL_DRINKCON_HOWFULL):  # The last bit
            name_from_drinkcon(g, temp)
            obj_set_value(temp, VAL_DRINKCON_POISON, 0)


@dataclass(frozen=True, slots=True)
class _candy:
    """A candy a majin grows by: the stamina restored, and the most each of their powers can grow, at a share of it."""

    vnum: obj_vnum
    stamina: float
    most: int
    share: int


_CANDIES = (
    _candy(obj_vnum(53), 0.033, 300000, 1200),
    _candy(obj_vnum(93), 0.05, 500000, 1200),
    _candy(obj_vnum(94), 0.1, 1200000, 1000),
    _candy(obj_vnum(95), 0.1, 1500000, 900),
)


def _majin_gain(g: GameWorld, ch: char_data, c: _candy) -> None:
    if not char_is_majin(ch) or char_is_npc(ch):
        return
    # Rillao: transloc, add new transes here
    if is_soft_cap(ch, 0, 1.0):
        send_to_char(g, ch, "You can not gain anymore from candy consumption at your current level.\r\n")
        return

    def gain(base: int) -> int:
        # quirk: MIN() is a macro, so the roll is made twice: once to compare, and again for the gain
        if c.most < cdiv(base, c.share) + rand_number(g, char_get_level(ch), char_get_level(ch) * 2):
            return c.most
        return cdiv(base, c.share) + rand_number(g, char_get_level(ch), char_get_level(ch) * 2)

    st = gain(getBaseST(ch))
    pl = gain(getBasePL(ch))
    ki = gain(getBaseKI(ch))
    gainBasePL(ch, pl, True)
    gainBaseKI(ch, ki, True)
    gainBaseST(ch, st, True)
    send_to_char(
        g,
        ch,
        "@mYou feel stronger after consuming the candy @D[@RPL@W: @r{} @CKi@D: @c{} @GSt@D: @g{}@D]@m!@n\r\n",
        add_commas(pl),
        add_commas(ki),
        add_commas(st),
    )


def _full(g: GameWorld, ch: char_data) -> None:
    send_to_char(
        g, ch, "You are full, but there's always room for candy!\r\n" if char_is_majin(ch) else "You are full.\r\n"
    )


def _nourished(g: GameWorld, ch: char_data, food: obj_data, percent_eaten: float) -> None:
    """The good of what was eaten, but for a taste."""
    maxfval = max(1, obj_get_value(food, VAL_FOOD_MAXFOODVAL))
    psbonus = int32(int(float(maxfval + obj_get_value(food, VAL_FOOD_PSBONUS)) * percent_eaten))
    expbonus = int32(
        int(float(obj_get_value(food, VAL_FOOD_EXPBONUS)) * ((char_get_level(ch) * 0.4) + 1) * percent_eaten)
    )
    gain_exp(g, ch, expbonus)
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) + psbonus)
    send_to_char(
        g,
        ch,
        "That was exceptionally delicious! @D[@mPS@D: @C+{:d}@D] [@gEXP@D: @G+{}@D]@n\r\n",
        psbonus,
        add_commas(expbonus),
    )
    if obj_get_value(food, VAL_FOOD_POISON) or getCurPL(g, ch) >= getEffMaxPL(g, ch):
        return
    incCurHealthPercent(g, ch, 0.05 if obj_get_weight(food) < 6 else 0.1, True)
    if obj_extra_flagged(
        food, extra_flag.only_wizard
    ):  # quirk: reads extra flag ONLY_WIZARD (33), meant item type YUM (33)
        incCurHealthPercent(g, ch, 0.2, True)
    send_to_char(g, ch, "@MYou feel some of your strength return!@n\r\n")


@ported("do_eat")
def do_eat(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch):  # Cannot use GET_COND() on mobs.
        return
    if char_is_android(ch) or char_get_conditions(g, ch, HUNGER) < 0:
        send_to_char(g, ch, "You need not eat!\r\n")
        return
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if char_aff_flagged(ch, aff_flag.poison):
        send_to_char(g, ch, "You feel too sick from the poison to eat!\r\n")
        return
    if not arg:
        send_to_char(g, ch, "Eat what?\r\n")
        return
    t = search_target(arg)
    food = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    arg = t.name
    if food is None:
        send_to_char(g, ch, "You don't seem to have {} {}.\r\n", AN(arg), arg)
        return
    if char_get_conditions(g, ch, THIRST) <= 1 and char_get_conditions(g, ch, HUNGER) >= 2:
        send_to_char(g, ch, "You need to drink first!\r\n")
        return
    if subcmd == SCMD_TASTE and obj_get_type_flag(food) in (ITEM_DRINKCON, ITEM_FOUNTAIN):
        do_drink(g, ch, argument, 0, SCMD_SIP)
        return
    if obj_get_type_flag(food) not in (ITEM_FOOD, ITEM_YUM):
        send_to_char(g, ch, "You can't eat THAT!\r\n")
        return
    if not consume_otrigger(g, food, ch, consume_cmd.eat):  # check trigger
        return

    sweet = next((c for c in _CANDIES if c.vnum == obj_get_vnum(g, food)), None)
    if sweet is not None:
        incCurLFPercent(g, ch, 0.01, True)
        incCurSTPercent(g, ch, sweet.stamina, True)
        if obj_extra_flagged(food, extra_flag.forged):
            send_to_char(g, ch, "This is a forgery. You gain nothing!\r\n")
        else:
            send_to_char(g, ch, "You feel more energetic!\r\n")
            _majin_gain(g, ch, sweet)
        extract_obj(g, food)
        return

    if char_get_conditions(g, ch, HUNGER) >= 48:
        _full(g, ch)
        return
    if subcmd == SCMD_EAT:
        act(g, "You eat some of $p.", False, ch, food, None, act_target(act_to.actor))
        if obj_get_action_description(food):
            act(g, obj_get_action_description(food), False, ch, food, None, act_target(act_to.actor))
        act(g, "$n eats some of $p.", True, ch, food, None, act_target(act_to.room))
    else:
        _tell_both(g, ch, food, "You nibble a little bit of $p.", "$n tastes a little bit of $p.")
        if obj_get_value(food, VAL_FOOD_POISON):
            send_to_char(g, ch, "It has a sickening taste! Better not eat it...")
            return

    # Tasting takes 1 point of the food's nourishment, eating as much as there's room for
    foob = 48 - char_get_conditions(g, ch, HUNGER)
    maxfval = max(1, obj_get_value(food, VAL_FOOD_MAXFOODVAL))
    amount = max(1, min(foob, obj_get_value(food, VAL_FOOD_FOODVAL) if subcmd == SCMD_EAT else 1))
    percent_eaten = float(amount) / float(maxfval)

    gain_condition(g, ch, HUNGER, amount)
    if char_get_foodr(ch) == 0 and subcmd != SCMD_TASTE:
        incCurSTPercent(g, ch, 0.01 * float(amount), True)
        char_set_foodr(ch, 2)
        if obj_extra_flagged(
            food, extra_flag.only_wizard
        ):  # quirk: reads extra flag ONLY_WIZARD (33), meant item type YUM (33)
            incCurSTPercent(g, ch, 0.25, True)
        send_to_char(g, ch, "You feel rejuvinated by it.\r\n")
    if subcmd != SCMD_TASTE:
        _nourished(g, ch, food, percent_eaten)
    if char_get_conditions(g, ch, HUNGER) >= 48:
        _full(g, ch)

    if obj_get_value(food, VAL_FOOD_POISON) and not char_adm_flagged(ch, admin_flag.nopoison):
        send_to_char(g, ch, "Oops, that tasted rather strange!\r\n")
        act(g, "$n coughs and utters some strange sounds.", False, ch, None, None, act_target(act_to.room))
        _poison(g, ch, amount * 2)
    obj_set_value(food, VAL_FOOD_FOODVAL, obj_get_value(food, VAL_FOOD_FOODVAL) - amount)
    if obj_get_value(food, VAL_FOOD_FOODVAL) <= 0:
        send_to_char(g, ch, "You finish the last bite.\r\n")
        extract_obj(g, food)


def _emptied(g: GameWorld, obj: obj_data) -> None:
    """A container's liquid gone, and its poison with it."""
    name_from_drinkcon(g, obj)
    obj_set_value(obj, VAL_DRINKCON_HOWFULL, 0)
    obj_set_value(obj, VAL_DRINKCON_LIQUID, 0)
    obj_set_value(obj, VAL_DRINKCON_POISON, 0)


def _pour_out(g: GameWorld, ch: char_data, from_obj: obj_data) -> None:
    """pour <from> out"""
    if obj_get_value(from_obj, VAL_DRINKCON_CAPACITY) <= 0:
        send_to_char(g, ch, "You can't possibly pour that container out!\r\n")
        return
    act(g, "$n empties $p.", True, ch, from_obj, None, act_target(act_to.room))
    act(g, "You empty $p.", False, ch, from_obj, None, act_target(act_to.actor))
    weight_change_object(g, from_obj, -obj_get_value(from_obj, VAL_DRINKCON_HOWFULL))  # Empty
    _emptied(g, from_obj)


def _pour_from(g: GameWorld, ch: char_data, arg1: str) -> obj_data | None:
    """Where to pour from, for pour: something carried."""
    if not arg1:
        send_to_char(g, ch, "From what do you want to pour?\r\n")
        return None
    from_obj = get_obj_in_list_vis(g, ch, search_target(arg1), char_get_inventory(ch))
    if from_obj is None:
        send_to_char(g, ch, "You can't find it!\r\n")
        return None
    if obj_get_type_flag(from_obj) != ITEM_DRINKCON:
        send_to_char(g, ch, "You can't pour from that!\r\n")
        return None
    return from_obj


def _fill_from(g: GameWorld, ch: char_data, arg1: str, arg2: str) -> tuple[obj_data, obj_data] | None:
    """What to fill, and from what, for fill: something carried, from a fountain in the room."""
    if not arg1:
        send_to_char(g, ch, "What do you want to fill?  And what are you filling it from?\r\n")
        return None
    to_obj = get_obj_in_list_vis(g, ch, search_target(arg1), char_get_inventory(ch))
    if to_obj is None:
        send_to_char(g, ch, "You can't find it!\r\n")
        return None
    if obj_get_type_flag(to_obj) != ITEM_DRINKCON:
        act(g, "You can't fill $p!", False, ch, to_obj, None, act_target(act_to.actor))
        return None
    if not arg2:
        act(g, "What do you want to fill $p from?", False, ch, to_obj, None, act_target(act_to.actor))
        return None
    t = search_target(arg2)
    from_obj = get_obj_in_list_vis(g, ch, t, room_contents_slot(g, ch.in_room) or id_list())
    arg2 = t.name
    if from_obj is None:
        send_to_char(g, ch, "There doesn't seem to be {} {} here.\r\n", AN(arg2), arg2)
        return None
    # quirk: a broken thing that isn't a fountain can be filled from
    if obj_get_type_flag(from_obj) != ITEM_FOUNTAIN and not obj_extra_flagged(from_obj, extra_flag.broken):
        act(g, "You can't fill something from $p.", False, ch, from_obj, None, act_target(act_to.actor))
        return None
    if obj_get_type_flag(from_obj) == ITEM_FOUNTAIN and obj_extra_flagged(from_obj, extra_flag.broken):
        act(g, "You can't fill something from a broken fountain.", False, ch, from_obj, None, act_target(act_to.actor))
        return None
    return to_obj, from_obj


@ported("do_pour")
def do_pour(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    from_obj: obj_data | None = None
    to_obj: obj_data | None = None

    if subcmd == SCMD_POUR:
        from_obj = _pour_from(g, ch, arg1)
        if from_obj is None:
            return
    if subcmd == SCMD_FILL:
        filling = _fill_from(g, ch, arg1, arg2)
        if filling is None:
            return
        to_obj, from_obj = filling
    from_obj = nn(from_obj)
    if obj_get_value(from_obj, VAL_DRINKCON_HOWFULL) == 0:
        act(g, "The $p is empty.", False, ch, from_obj, None, act_target(act_to.actor))
        return
    if subcmd == SCMD_POUR:
        if not arg2:
            send_to_char(g, ch, "Where do you want it?  Out or in what?\r\n")
            return
        if str_eq_nocase(arg2, "out"):
            _pour_out(g, ch, from_obj)
            return
        t = search_target(arg2)
        to_obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
        arg2 = t.name
        if to_obj is None:
            send_to_char(g, ch, "You can't find it!\r\n")
            return
        if obj_get_type_flag(to_obj) not in (ITEM_DRINKCON, ITEM_FOUNTAIN):
            send_to_char(g, ch, "You can't pour anything into that.\r\n")
            return
    to_obj = nn(to_obj)
    if to_obj is from_obj:
        send_to_char(g, ch, "A most unproductive effort.\r\n")
        return
    if obj_get_value(to_obj, VAL_DRINKCON_HOWFULL) != 0 and obj_get_value(to_obj, VAL_DRINKCON_LIQUID) != obj_get_value(
        from_obj, VAL_DRINKCON_LIQUID
    ):
        send_to_char(g, ch, "There is already another liquid in it!\r\n")
        return
    if obj_get_value(to_obj, VAL_DRINKCON_CAPACITY) < 0 or obj_get_value(to_obj, VAL_DRINKCON_HOWFULL) >= obj_get_value(
        to_obj, VAL_DRINKCON_CAPACITY
    ):
        send_to_char(g, ch, "There is no room for more.\r\n")
        return
    if subcmd == SCMD_POUR:  # quirk: with no newline
        send_to_char(g, ch, "You pour the {} into the {}.", drinks[obj_get_value(from_obj, VAL_DRINKCON_LIQUID)], arg2)
    if subcmd == SCMD_FILL:
        act(g, "You gently fill $p from $P.", False, ch, to_obj, from_obj, act_target(act_to.actor))
        act(g, "$n gently fills $p from $P.", True, ch, to_obj, from_obj, act_target(act_to.room))

    # New alias, and the same liquid
    if obj_get_value(to_obj, VAL_DRINKCON_HOWFULL) == 0:
        name_to_drinkcon(g, to_obj, obj_get_value(from_obj, VAL_DRINKCON_LIQUID))
    obj_set_value(to_obj, VAL_DRINKCON_LIQUID, obj_get_value(from_obj, VAL_DRINKCON_LIQUID))

    # Then how much to pour: as much as there's room for, or all there is
    amount = 0
    if obj_get_value(from_obj, VAL_DRINKCON_CAPACITY) > 0:
        amount = obj_get_value(to_obj, VAL_DRINKCON_CAPACITY) - obj_get_value(to_obj, VAL_DRINKCON_HOWFULL)
        obj_set_value(from_obj, VAL_DRINKCON_HOWFULL, obj_get_value(from_obj, VAL_DRINKCON_HOWFULL) - amount)
        obj_set_value(to_obj, VAL_DRINKCON_HOWFULL, obj_get_value(to_obj, VAL_DRINKCON_CAPACITY))
        if obj_get_value(from_obj, VAL_DRINKCON_HOWFULL) < 0:  # There was too little
            obj_set_value(
                to_obj,
                VAL_DRINKCON_HOWFULL,
                obj_get_value(to_obj, VAL_DRINKCON_HOWFULL) + obj_get_value(from_obj, VAL_DRINKCON_HOWFULL),
            )
            amount += obj_get_value(from_obj, VAL_DRINKCON_HOWFULL)
            _emptied(g, from_obj)
    else:
        obj_set_value(to_obj, VAL_DRINKCON_HOWFULL, obj_get_value(to_obj, VAL_DRINKCON_CAPACITY))

    # Then the poison boogie, and the weight boogie for what isn't eternal
    obj_set_value(
        to_obj,
        VAL_DRINKCON_POISON,
        int(bool(obj_get_value(to_obj, VAL_DRINKCON_POISON) or obj_get_value(from_obj, VAL_DRINKCON_POISON))),
    )
    if obj_get_value(from_obj, VAL_DRINKCON_CAPACITY) > 0:
        weight_change_object(g, from_obj, -amount)
    weight_change_object(g, to_obj, amount)  # Add weight


# wear, wield, grab and remove

# By where it's worn: what's said to the room, and to the wearer
_WEAR_MESSAGES: tuple[tuple[str, str], ...] = (
    ("$n lights $p and holds it.", "You light $p and hold it."),
    ("$n slides $p on to $s right ring finger.", "You slide $p on to your right ring finger."),
    ("$n slides $p on to $s left ring finger.", "You slide $p on to your left ring finger."),
    ("$n wears $p around $s neck.", "You wear $p around your neck."),
    ("$n wears $p around $s neck.", "You wear $p around your neck."),
    ("$n wears $p on $s body.", "You wear $p on your body."),
    ("$n wears $p on $s head.", "You wear $p on your head."),
    ("$n puts $p on $s legs.", "You put $p on your legs."),
    ("$n wears $p on $s feet.", "You wear $p on your feet."),
    ("$n puts $p on $s hands.", "You put $p on your hands."),
    ("$n wears $p on $s arms.", "You wear $p on your arms."),
    ("$n straps $p around $s arm as a shield.", "You start to use $p as a shield."),
    ("$n wears $p about $s body.", "You wear $p around your body."),
    ("$n wears $p around $s waist.", "You wear $p around your waist."),
    ("$n puts $p on around $s right wrist.", "You put $p on around your right wrist."),
    ("$n puts $p on around $s left wrist.", "You put $p on around your left wrist."),
    ("$n wields $p.", "You wield $p."),
    ("$n grabs $p.", "You grab $p."),
    ("$n wears $p on $s back.", "You wear $p on your back."),
    ("$n puts $p in $s right ear.", "You put $p in your right ear."),
    ("$n puts $p in $s left ear.", "You put $p in your left ear."),
    ("$n wears $p as a cape.", "You wear $p as a cape."),
    ("$n covers $s left eye with $p.", "You wear $p over your left eye."),
)

# By where it's worn, what it takes to be worn there: wear_flag.take is used for objects that do not require special
# bits to be put into that position (e.g. you can hold any object, not just an object with a HOLD bit.)
_WEAR_BITVECTORS = (
    wear_flag.take, wear_flag.finger, wear_flag.finger, wear_flag.neck,
    wear_flag.neck, wear_flag.body, wear_flag.head, wear_flag.legs,
    wear_flag.feet, wear_flag.hands, wear_flag.arms, wear_flag.shield,
    wear_flag.about, wear_flag.waist, wear_flag.wrist, wear_flag.wrist,
    wear_flag.take, wear_flag.take, wear_flag.pack, wear_flag.ear,
    wear_flag.ear, wear_flag.sh, wear_flag.eye,
)  # fmt: skip

_ALREADY_WEARING = (
    "You're already using a light.\r\n",
    "YOU SHOULD NEVER SEE THIS MESSAGE.  PLEASE REPORT.\r\n",
    "You're already wearing something on both of your ring fingers.\r\n",
    "YOU SHOULD NEVER SEE THIS MESSAGE.  PLEASE REPORT.\r\n",
    "You can't wear anything else around your neck.\r\n",
    "You're already wearing something on your body.\r\n",
    "You're already wearing something on your head.\r\n",
    "You're already wearing something on your legs.\r\n",
    "You're already wearing something on your feet.\r\n",
    "You're already wearing something on your hands.\r\n",
    "You're already wearing something on your arms.\r\n",
    "You're already using a shield.\r\n",
    "You're already wearing something about your body.\r\n",
    "You already have something around your waist.\r\n",
    "YOU SHOULD NEVER SEE THIS MESSAGE.  PLEASE REPORT.\r\n",
    "You're already wearing something around both of your wrists.\r\n",
    "You're already wielding a weapon.\r\n",
    "You're already holding something.\r\n",
    "You're already wearing something on your back.\r\n",
    "YOU SHOULD NEVER SEE THIS MESSAGE.  PLEASE REPORT.\r\n",
    "You're already wearing something in both ears.\r\n",
    "You're already wearing something on your shoulders.\r\n",
    "You're already wearing something as a scouter.\r\n",
)


def _wear_message(g: GameWorld, ch: char_data, obj: obj_data, where: int) -> None:
    act(g, _WEAR_MESSAGES[where][0], True, ch, obj, None, act_target(act_to.room))
    act(g, _WEAR_MESSAGES[where][1], False, ch, obj, None, act_target(act_to.actor))


def _two_handed(ch: char_data, obj: obj_data) -> bool:
    return obj_extra_flagged(obj, extra_flag.two_handed) or wield_type(get_size(ch), obj) == WIELD_TWOHAND


def _hands(ch: char_data) -> int:
    """How many hands ch's weapons take."""
    x = 0
    for pos in (WEAR_WIELD1, WEAR_WIELD2):
        held = char_get_equipment(ch, pos)
        if held is not None:
            x += 2 if _two_handed(ch, held) else 1
    return x


def _max_carry_weight(g: GameWorld, ch: char_data) -> int:
    return cdiv(getEffMaxPL(g, ch), 200) + (char_get_aff_abils_str(ch) * 50)


def _wear_warned(g: GameWorld, ch: char_data, obj: obj_data, where: int) -> None:
    """Worn where it goes, with a warning for armor ch isn't used to."""
    if not is_proficient_with_armor(ch, obj_get_value(obj, VAL_ARMOR_SKILL)) and obj_get_type_flag(obj) == ITEM_ARMOR:
        send_to_char(
            g,
            ch,
            "You have no proficiency with this type of armor.\r\nYour fighting and physical skills will be greatly impeded.\r\n",
        )
    perform_wear(g, ch, obj, where)


def _unworn_why(g: GameWorld, ch: char_data, obj: obj_data) -> bool:
    """Whether a thing can't be worn, saying why not."""
    if obj_extra_flagged(obj, extra_flag.broken):
        send_to_char(g, ch, "But it seems to be broken!\r\n")
    elif obj_extra_flagged(obj, extra_flag.forged):
        send_to_char(g, ch, "But it seems to be fake!\r\n")
    elif char_get_level(ch) < obj_get_level(obj):
        send_to_char(g, ch, "You are not experienced enough to use that.\r\n")
    else:
        return False
    return True


def _wear_all(g: GameWorld, ch: char_data) -> None:
    """wear all"""
    items_worn = 0
    for thing in char_inventory(g, ch):
        if not char_can_see_obj(g, ch, thing):
            continue
        where = find_eq_pos(g, ch, thing, "")
        if where < 0:
            continue
        if char_get_level(ch) < obj_get_level(thing):
            act(g, "$p: you are not experienced enough to use that.", False, ch, thing, None, act_target(act_to.actor))
            send_to_char(g, ch, "You need to be at least {:d} level to use it.\r\n", obj_get_level(thing))
        elif obj_extra_flagged(thing, extra_flag.broken):
            act(g, "$p: it seems to be broken.", False, ch, thing, None, act_target(act_to.actor))
        elif obj_extra_flagged(thing, extra_flag.forged):
            act(g, "$p: it seems to be fake...", False, ch, thing, None, act_target(act_to.actor))
        else:
            items_worn += 1
            _wear_warned(g, ch, thing, where)
    if not items_worn:
        send_to_char(g, ch, "You don't seem to have anything wearable.\r\n")


def _wear_all_of(g: GameWorld, ch: char_data, what: str) -> None:
    """wear all.<things>"""
    t = search_target(what)
    obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    what = t.name
    if obj is None:
        send_to_char(g, ch, "You don't seem to have any {}s.\r\n", what)
        return
    if char_get_level(ch) < obj_get_level(obj):
        send_to_char(g, ch, "You are not experienced enough to use that.\r\n")
        return
    for match in obj_list_from(g, char_get_inventory(ch), obj):
        if not obj_named_and_visible(g, ch, what, match):
            continue
        where = find_eq_pos(g, ch, match, "")
        if where >= 0:
            _wear_warned(g, ch, match, where)
        else:
            act(g, "You can't wear $p.", False, ch, match, None, act_target(act_to.actor))


def perform_wear(g: GameWorld, ch: char_data, obj: obj_data, where: int) -> None:
    """ch wears obj at where (or the second place of a pair, if the first is taken), if it fits."""
    # first, make sure that the wear position is valid.
    if not obj_wear_flagged(obj, _WEAR_BITVECTORS[where]):
        act(g, "You can't wear $p there.", False, ch, obj, None, act_target(act_to.actor))
        return
    # do they even have that wear slot by race?
    if not char_body_flagged(ch, where):
        send_to_char(g, ch, "Seems like your body type doesn't really allow that.\r\n")
        return
    # for neck, finger, and wrist, try pos 2 if pos 1 is already full
    if (
        where in (WEAR_FINGER_R, WEAR_NECK_1, WEAR_WRIST_R, WEAR_EAR_R, WEAR_WIELD1)
        and char_get_equipment(ch, where) is not None
    ):
        where += 1

    # checks for 2H sanity
    if (
        (_two_handed(ch, obj) and _hands(ch) > 0)
        or (where == WEAR_WIELD2 and char_plr_flagged(ch, player_flag.thandw))
        or (where in (WEAR_WIELD1, WEAR_WIELD2) and _hands(ch) > 1)
    ):
        send_to_char(g, ch, "Seems like you might not have enough free hands.\r\n")
        return
    if char_get_equipment(ch, where) is not None:
        send_to_char(g, ch, "{}", _ALREADY_WEARING[where])
        return
    # See if a trigger disallows it
    if not wear_otrigger(g, obj, ch, where) or obj_get_carried_by(obj) is not ch:
        return
    if obj_get_type_flag(obj) == ITEM_WEAPON and obj_extra_flagged(obj, extra_flag.custom) and char_get_level(ch) < 20:
        send_to_char(g, ch, "You are not experienced enough to hold that.\r\n")
        return
    _wear_message(g, ch, obj, where)
    obj_from_char(g, obj)
    equip_char(g, ch, obj, where)


@ported("do_wear")
def do_wear(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg1:
        send_to_char(g, ch, "Wear what?\r\n")
        return
    dotmode, arg1 = find_all_dots(arg1)
    if arg2 and dotmode != find_dots.indiv:
        send_to_char(g, ch, "You can't specify the same body location for more than one item!\r\n")
        return
    if dotmode == find_dots.all:
        _wear_all(g, ch)
        return
    if dotmode == find_dots.alldot:
        if not arg1:
            send_to_char(g, ch, "Wear all of what?\r\n")
        else:
            _wear_all_of(g, ch, arg1)
        return
    t = search_target(arg1)
    obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    arg1 = t.name
    if obj is None:
        send_to_char(g, ch, "You don't seem to have {} {}.\r\n", AN(arg1), arg1)
        return
    if _unworn_why(g, ch, obj):
        return
    where = find_eq_pos(g, ch, obj, arg2)
    if where >= 0:
        _wear_warned(g, ch, obj, where)
    elif not arg2:
        act(g, "You can't wear $p.", False, ch, obj, None, act_target(act_to.actor))


@ported("do_wield")
def do_wield(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "Wield what?\r\n")
        return
    t = search_target(arg)
    obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    arg = t.name
    if obj is None:
        send_to_char(g, ch, "You don't seem to have {} {}.\r\n", AN(arg), arg)
        return
    if not obj_wear_flagged(obj, wear_flag.wield):
        send_to_char(g, ch, "You can't wield that.\r\n")
        return
    if obj_get_weight(obj) > _max_carry_weight(g, ch):
        send_to_char(g, ch, "It's too heavy for you to use.\r\n")
        return
    if _unworn_why(g, ch, obj):
        return
    if char_plr_flagged(ch, player_flag.thandw):
        send_to_char(g, ch, "You are holding a weapon with two hands right now!\r\n")
        return
    # quirk: warns of an unfamiliar weapon only when it's armor
    if (
        not char_is_npc(ch)
        and not is_proficient_with_weapon(ch, obj_get_value(obj, VAL_WEAPON_SKILL))
        and obj_get_type_flag(obj) == ITEM_ARMOR
    ):
        send_to_char(
            g,
            ch,
            "You have no proficiency with this type of weapon.\r\nYour attack accuracy will be greatly reduced.\r\n",
        )
    perform_wear(g, ch, obj, WEAR_WIELD1)


@ported("do_grab")
def do_grab(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "Hold what?\r\n")
        return
    t = search_target(arg)
    obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    arg = t.name
    if obj is None:
        send_to_char(g, ch, "You don't seem to have {} {}.\r\n", AN(arg), arg)
        return
    if char_get_level(ch) < obj_get_level(obj):
        send_to_char(g, ch, "You are not experienced enough to use that.\r\n")
        return
    if char_plr_flagged(ch, player_flag.thandw):
        send_to_char(g, ch, "You are wielding a weapon with both hands currently.\r\n")
        return
    if obj_get_type_flag(obj) == ITEM_LIGHT:
        perform_wear(g, ch, obj, WEAR_WIELD2)
        # quirk: lit, or not, though it couldn't be held
        if obj_get_value(obj, VAL_LIGHT_HOURS) != 0:
            _tell_both(g, ch, obj, "@wYou light $p@w.", "@C$n@w lights $p@w.")
        else:
            _tell_both(
                g,
                ch,
                obj,
                "@wYou try to light $p@w but it is burnt out.",
                "@C$n@w tries to light $p@w but nothing happens.",
            )
        return
    if not obj_wear_flagged(obj, wear_flag.hold) and obj_get_type_flag(obj) not in (
        ITEM_WAND,
        ITEM_STAFF,
        ITEM_SCROLL,
        ITEM_POTION,
    ):
        send_to_char(g, ch, "You can't hold that.\r\n")
    else:
        perform_wear(g, ch, obj, WEAR_WIELD2)


def perform_remove(g: GameWorld, ch: char_data, pos: int) -> None:
    """ch takes off what they wear at pos, if they can."""
    previous = getCurPL(g, ch)
    obj = char_get_equipment(ch, pos)

    if obj is None:
        mud_log("SYSERR: perform_remove: bad pos {:d} passed.", pos)
        return
    if obj_extra_flagged(obj, extra_flag.nodrop) and char_get_admlevel(ch) < 1:
        act(g, "You can't remove $p, it must be CURSED!", False, ch, obj, None, act_target(act_to.actor))
        return
    if char_get_carry_items(ch) >= char_can_carry_n(ch):
        act(g, "$p: your arms are full!", False, ch, obj, None, act_target(act_to.actor))
        return
    if not remove_otrigger(g, obj, ch):
        return
    if pos == WEAR_WIELD1 and char_plr_flagged(ch, player_flag.thandw):
        char_plr_set(ch, player_flag.thandw, False)
    obj_to_char(g, unequip_char(g, ch, pos), ch)
    _tell_both(g, ch, obj, "You stop using $p.", "$n stops using $p.")
    if previous > getCurPL(g, ch):
        act(
            g,
            str_format(
                "@RYour powerlevel has dropped from removing $p@R! @D[@r-{}@D]\r\n",
                add_commas(previous - getCurPL(g, ch)),
            ),
            False,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )


@ported("do_remove")
def do_remove(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "Remove what?\r\n")
        return
    # A board's message, by its number, first
    board = next((o for o in char_inventory(g, ch) if obj_get_type_flag(o) == ITEM_BOARD), None)
    if board is None:
        board = next((o for o in room_contents(g, ch.in_room) if obj_get_type_flag(o) == ITEM_BOARD), None)
    if board is not None and is_digit(arg[0]):
        msg = parse_int(arg)
        if msg:
            remove_board_msg(g, board_vnum_of(g, board), ch, msg)
            return

    dotmode, arg = find_all_dots(arg)
    if dotmode == find_dots.alldot and not arg:
        send_to_char(g, ch, "Remove all of what?\r\n")
        return
    if dotmode in (find_dots.all, find_dots.alldot):
        found = False
        for i in range(NUM_WEARS):
            worn = char_get_equipment(ch, i)
            if worn is not None and (
                dotmode == find_dots.all or (char_can_see_obj(g, ch, worn) and isname(arg, obj_get_name(worn)))
            ):
                perform_remove(g, ch, i)
                found = True
        if found:
            return
        if dotmode == find_dots.all:
            send_to_char(g, ch, "You're not using anything.\r\n")
        else:
            send_to_char(g, ch, "You don't seem to be using any {}s.\r\n", arg)
        return
    t = search_target(arg)
    i = get_obj_pos_in_equip_vis(g, ch, t, char_get_equipment_array(ch))
    arg = t.name
    if i < 0:
        send_to_char(g, ch, "You don't seem to be using {} {}.\r\n", AN(arg), arg)
    else:
        perform_remove(g, ch, i)
