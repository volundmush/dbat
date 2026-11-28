"""Showing objects and characters to a viewer, as libs/dbat/src/commands/informative/show.cpp (split from
act.informative.c): an object as it lies, is carried or is examined, a list of them, a character as looked at, and
the people in a room."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.informative.rp import readIntro
from dbat.consts import (
    DISTFEA_EYE,
    DISTFEA_HAIR,
    DISTFEA_HEIGHT,
    DISTFEA_SKIN,
    DISTFEA_WEIGHT,
    ITEM_BOARD,
    ITEM_CONTAINER,
    ITEM_CONTROL,
    ITEM_DRINKCON,
    ITEM_FOOD,
    ITEM_HATCH,
    ITEM_LIGHT,
    ITEM_NOTE,
    ITEM_PLANT,
    ITEM_SCROLL,
    ITEM_SPELLBOOK,
    ITEM_VEHICLE,
    ITEM_WEAPON,
    ITEM_WINDOW,
    MATERIAL_GLASS,
    MATERIAL_METAL,
    MATERIAL_MITHRIL,
    MATERIAL_STEEL,
    MATERIAL_STONE,
    MATERIAL_WOOD,
    MAX_SPELLS,
    NUM_WEARS,
    POS_SITTING,
    POS_SLEEPING,
    SECT_DESERT,
    SEX_NEUTRAL,
    SHOW_OBJ_ACTION,
    SHOW_OBJ_LONG,
    SHOW_OBJ_SHORT,
    SKILL_AQUA_BARRIER,
    SKILL_HIDE,
    SKILL_KEEN,
    SKILL_SPOT,
    SPELL_FAERIE_FIRE,
    SPELLBOOK_SIZE,
    TYPE_BLAST,
    TYPE_CRUSH,
    TYPE_HIT,
    TYPE_PIERCE,
    TYPE_SLASH,
    TYPE_STAB,
    VAL_ALL_HEALTH,
    VAL_ALL_MATERIAL,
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
    VAL_WEAPON_DAMTYPE,
    WEAR_WIELD1,
    WEAR_WIELD2,
    FHA_types,
    act_to,
    admin_flag,
    aff_flag,
    aura_types,
    container_flag,
    dirs,
    extra_flag,
    eye_types,
    hairc_types,
    hairl_types,
    hairs_types,
    material_names,
    mob_flag,
    player_flag,
    pref_flag,
    room_flag,
    size_names,
    skin_types,
    wear_where,
    wield_names,
)
from dbat.db.boards import board_vnum_of, show_board
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_absorbing,
    char_get_admlevel,
    char_get_affected_by,
    char_get_alias,
    char_get_altitude,
    char_get_aura,
    char_get_charge,
    char_get_ddesc,
    char_get_desc,
    char_get_distfea,
    char_get_eavesdir,
    char_get_equipment,
    char_get_eye,
    char_get_feature,
    char_get_fighting,
    char_get_genome,
    char_get_grappled,
    char_get_grappling,
    char_get_hairc,
    char_get_hairl,
    char_get_hairs,
    char_get_health,
    char_get_in_room,
    char_get_kaioken,
    char_get_ldesc,
    char_get_limb_condition,
    char_get_listenroom,
    char_get_mob_specials_default_pos,
    char_get_nr,
    char_get_position,
    char_get_rdisplay,
    char_get_script,
    char_get_sdesc,
    char_get_sex,
    char_get_sits,
    char_get_skin,
    char_get_timer,
    obj_get_action_description,
    obj_get_cost,
    obj_get_description,
    obj_get_distance,
    obj_get_fellow_wall,
    obj_get_foob,
    obj_get_in_room,
    obj_get_item_number,
    obj_get_kicharge,
    obj_get_name,
    obj_get_posttype,
    obj_get_proto_script,
    obj_get_script,
    obj_get_short_description,
    obj_get_sitting,
    obj_get_type_flag,
    obj_get_value,
    obj_get_weight,
)
from dbat.entities.affect import affected_by_spell
from dbat.entities.character_utils import (
    char_adm_flagged,
    char_aff_flagged,
    char_can_see,
    char_can_see_in_dark,
    char_can_see_obj,
    char_get_age_years,
    char_get_carried_by,
    char_get_carrying,
    char_get_level,
    char_get_mob_vnum,
    char_get_name,
    char_get_pc_height,
    char_get_pc_weight,
    char_get_skill,
    char_is_android,
    char_is_arlian,
    char_is_bio,
    char_is_demon,
    char_is_evil,
    char_is_good,
    char_is_halfbreed,
    char_is_icer,
    char_is_majin,
    char_is_namek,
    char_is_npc,
    char_is_saiyan,
    char_is_transformed,
    char_is_truffle,
    char_mafe,
    char_mob_flagged,
    char_plr_flagged,
    char_prf_flagged,
    clampHealth,
    get_i_name,
    getCurPL,
    getEffMaxPL,
    improve_skill,
    introd_calc,
    is_affected,
    is_sparring,
    juggleRaceName,
    obj_shortdesc_for,
    send_to_char,
)
from dbat.entities.iterate import char_inventory, char_list, char_list_from, obj_contents, obj_list, obj_list_from
from dbat.entities.object_utils import obj_extra_flagged, obj_get_sbinfo, obj_is_corpse, obj_val_flagged
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import obj_get_posted_to
from dbat.entities.room_utils import room_flagged, room_is_dark, room_sect
from dbat.net.messages import act, act_target
from dbat.registry import id_list
from dbat.structs import GameWorld, char_data, obj_data, obj_vnum, room_vnum
from dbat.systems.races import get_size, wield_type
from dbat.systems.spell_parser import skill_name
from dbat.systems.spells import roll_resisted
from dbat.util.cint import cdiv, nn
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


def _see_plant(g: GameWorld, obj: obj_data, ch: char_data) -> None:
    water = obj_get_value(obj, VAL_WATERLEVEL)
    if water >= 0:
        _sw1 = obj_get_value(obj, VAL_MATURITY)
        if _sw1 == 0:
            send_to_char(
                g,
                ch,
                "@wA @G{}@y seed@w has been planted here. @D(@C{:d} Water Hours@D)@n\r\n",
                obj_get_short_description(obj),
                water,
            )
        elif _sw1 == 1:
            send_to_char(
                g,
                ch,
                "@wA very young @G{}@w has sprouted from a planter here. @D(@C{:d} Water Hours@D)@n\r\n",
                obj_get_short_description(obj),
                water,
            )
        elif _sw1 == 2:
            send_to_char(
                g,
                ch,
                "@wA half grown @G{}@w is in a planter here. @D(@C{:d} Water Hours@D)@n\r\n",
                obj_get_short_description(obj),
                water,
            )
        elif _sw1 == 3:
            send_to_char(
                g,
                ch,
                "@wA mature @G{}@w is growing in a planter here. @D(@C{:d} Water Hours@D)@n\r\n",
                obj_get_short_description(obj),
                water,
            )
        elif _sw1 == 4:
            send_to_char(
                g,
                ch,
                "@wA mature @G{}@w is flowering in a planter here. @D(@C{:d} Water Hours@D)@n\r\n",
                obj_get_short_description(obj),
                water,
            )
        elif _sw1 == 5:
            send_to_char(
                g,
                ch,
                "@wA mature @G{}@w that is close to harvestable is here. @D(@C{:d} Water Hours@D)@n\r\n",
                obj_get_short_description(obj),
                water,
            )
        elif _sw1 == 6:
            send_to_char(
                g,
                ch,
                "@wA @Rharvestable @G{}@w is in the planter here. @D(@C{:d} Water Hours@D)@n\r\n",
                obj_get_short_description(obj),
                water,
            )
        else:
            pass
    else:
        if water > -4:
            send_to_char(
                g, ch, "@yA @G{}@y that is looking a bit @rdry@y, is here.@n\r\n", obj_get_short_description(obj)
            )
        elif water > -10:
            send_to_char(
                g, ch, "@yA @G{}@y that is looking extremely @rdry@y, is here.@n\r\n", obj_get_short_description(obj)
            )
        elif water <= -10:
            send_to_char(
                g,
                ch,
                "@yA @G{}@y that is completely @rdead@y and @rwithered@y, is here.@n\r\n",
                obj_get_short_description(obj),
            )


_weapon_disp = ("Sword", "Dagger", "Spear", "Club", "Gun", "Brawling")


def display_spells(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    send_to_char(g, ch, "The spellbook contains the following spells:\r\n")
    send_to_char(g, ch, "@c---@wSpell Name@c------------------------------------@w# of pages@c-----@n\r\n")
    sb = obj_get_sbinfo(obj)
    if not sb:
        return
    for i in range(SPELLBOOK_SIZE):
        if sb[i].spellname != 0:
            if sb[i].spellname > MAX_SPELLS:
                continue
            send_to_char(
                g, ch, "@y{:<20}@n					[@R{:>2d}@n]\r\n", g.spell_info[sb[i].spellname].name, sb[i].pages
            )


def display_scroll(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    send_to_char(g, ch, "The scroll contains the following spell:\r\n")
    send_to_char(g, ch, "@c---@wSpell Name@c---------------------------------------------------@n\r\n")
    send_to_char(g, ch, "@y{:<20}@n\r\n", skill_name(g, obj_get_value(obj, VAL_SCROLL_SPELL1)))
    return


def show_obj_to_char(g: GameWorld, obj: obj_data, ch: char_data, mode: int) -> None:
    if not obj or not ch:
        mud_log("SYSERR: NULL pointer in show_obj_to_char(): obj={} ch={}", as_pointer(obj), as_pointer(ch))
        return
    spotted = False
    if char_get_skill(ch, SKILL_SPOT) > rand_number(g, 20, 110):
        spotted = True
    _sw2 = mode
    if _sw2 == SHOW_OBJ_LONG:
        if obj_get_description(obj).startswith(".") and (
            char_is_npc(ch) or not char_prf_flagged(g, ch, pref_flag.holylight)
        ):
            return
        if obj_get_type_flag(obj) == ITEM_VEHICLE and char_get_in_room(ch) == room_vnum(obj_get_value(obj, 0)):
            return
        if obj_get_sitting(g, obj) and char_get_admlevel(ch) < 1:
            return
        if obj_get_sitting(g, obj) and char_get_admlevel(ch) >= 1:
            send_to_char(g, ch, "@D(@YBeing Used@D)@w")
        if obj_get_type_flag(obj) == ITEM_PLANT and (
            room_flagged(g, obj_get_in_room(obj), room_flag.garden1)
            or room_flagged(g, obj_get_in_room(obj), room_flag.garden2)
        ):
            _see_plant(g, obj, ch)
            return
        if obj_extra_flagged(obj, extra_flag.buried):
            bury = ""
            if not obj_is_corpse(obj):
                if obj_get_weight(obj) < 10:
                    bury = "small mound of"
                elif obj_get_weight(obj) < 50:
                    bury = "medium sized mound of"
                elif obj_get_weight(obj) < 1000:
                    bury = "large mound of"
                else:
                    bury = "gigantic mound of"
            else:
                bury = "recent grave covered by"
            if spotted and room_sect(g, obj_get_in_room(obj)) != SECT_DESERT:
                send_to_char(g, ch, "@yA {} soft dirt is here.@n\r\n", bury)
                return
            if spotted and room_sect(g, obj_get_in_room(obj)) == SECT_DESERT:
                send_to_char(g, ch, "@YA {} soft sand is here.@n\r\n", bury)
                return
            return
        if obj_get_vnum(g, obj) == obj_vnum(11):
            send_to_char(
                g, ch, "@wA gravity generator, set to {}x gravity, is built here", add_commas(obj_get_weight(obj))
            )
        elif obj_get_vnum(g, obj) == obj_vnum(79):
            send_to_char(
                g,
                ch,
                "@wA @cG@Cl@wa@cc@Ci@wa@cl @wW@ca@Cl@wl @D[@C{}@D]@w is blocking access to the @G{}@w direction",
                add_commas(obj_get_weight(obj)),
                dirs[obj_get_cost(obj)],
            )
        else:
            send_to_char(g, ch, "@w")
            if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.roomflags):
                if obj_get_posted_to(g, obj) is None:
                    send_to_char(g, ch, "@D[@G{:d}@D]@w ", raw_or_none(obj_get_vnum(g, obj)))
                    if obj_get_script(obj) and obj_get_proto_script(obj):
                        send_to_char(g, ch, "@D[@wT{:d}@D]@w ", obj_get_proto_script(obj)[0])
                else:
                    if obj_get_posttype(obj) <= 0:
                        send_to_char(g, ch, "@D[@G{:d}@D]@w ", raw_or_none(obj_get_vnum(g, obj)))
                        if obj_get_script(obj) and obj_get_proto_script(obj):
                            send_to_char(g, ch, "@D[@wT{:d}@D]@w ", obj_get_proto_script(obj)[0])
            if obj_get_posttype(obj) > 0:
                if obj_get_posted_to(g, obj):
                    return
                send_to_char(g, ch, "{}@w, has been posted here.@n", obj_get_short_description(obj))
            else:
                if not obj_extra_flagged(obj, extra_flag.buried):
                    send_to_char(g, ch, "{}@n", obj_get_description(obj))
            if obj_get_type_flag(obj) == ITEM_VEHICLE:
                if not obj_val_flagged(obj, container_flag.closed) and opt_gt(obj_get_vnum(g, obj), obj_vnum(19199)):
                    send_to_char(g, ch, "\r\n@c...its outer hatch is open@n")
                elif not obj_val_flagged(obj, container_flag.closed) and opt_le(obj_get_vnum(g, obj), obj_vnum(19199)):
                    send_to_char(g, ch, "\r\n@c...its door is open@n")
            if obj_get_type_flag(obj) == ITEM_CONTAINER and not obj_is_corpse(obj):
                if not obj_val_flagged(obj, container_flag.closed) and not obj_extra_flagged(obj, extra_flag.sheath):
                    send_to_char(g, ch, ". @D[@G-open-@D]@n")
                elif not obj_extra_flagged(obj, extra_flag.sheath):
                    send_to_char(g, ch, ". @D[@rclosed@D]@n")
            if obj_get_type_flag(obj) == ITEM_HATCH:
                if not obj_val_flagged(obj, container_flag.closed):
                    send_to_char(g, ch, ", it is open")
                elif obj_val_flagged(obj, container_flag.closed):
                    send_to_char(g, ch, ", it is closed")
                if obj_val_flagged(obj, container_flag.locked):
                    send_to_char(g, ch, " and locked@n")
                else:
                    send_to_char(g, ch, "@n")
            if obj_get_type_flag(obj) == ITEM_FOOD:
                if obj_get_value(obj, VAL_FOOD_FOODVAL) < obj_get_foob(obj):
                    send_to_char(g, ch, ", and it has been ate on@n")
    elif _sw2 == SHOW_OBJ_SHORT:
        if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.roomflags):
            send_to_char(g, ch, "[{:d}] ", raw_or_none(obj_get_vnum(g, obj)))
            if obj_get_script(obj) and obj_get_proto_script(obj):
                send_to_char(g, ch, "[T{:d}] ", obj_get_proto_script(obj)[0])
        if char_prf_flagged(g, ch, pref_flag.ihealth):
            send_to_char(
                g, ch, "@D<@gH@D: @C{:d}@D>@w {}", obj_get_value(obj, VAL_ALL_HEALTH), obj_get_short_description(obj)
            )
        else:
            send_to_char(g, ch, "{}", obj_get_short_description(obj))
        if obj_get_type_flag(obj) == ITEM_FOOD:
            if obj_get_value(obj, VAL_FOOD_FOODVAL) < obj_get_foob(obj):
                send_to_char(g, ch, ", and it has been ate on.@n")
        if obj_get_vnum(g, obj) == obj_vnum(255):
            _sw3 = obj_get_value(obj, 0)
            if _sw3 in (0, 1):
                send_to_char(g, ch, " @D[@wQuality @RC@D]@n")
            elif _sw3 == 2:
                send_to_char(g, ch, " @D[@wQuality @RC+@D]@n")
            elif _sw3 == 3:
                send_to_char(g, ch, " @D[@wQuality @yC++@D]@n")
            elif _sw3 == 4:
                send_to_char(g, ch, " @D[@wQuality @yB@D]@n")
            elif _sw3 == 5:
                send_to_char(g, ch, " @D[@wQuality @CB+@D]@n")
            elif _sw3 == 6:
                send_to_char(g, ch, " @D[@wQuality @CB++@D]@n")
            elif _sw3 == 7:
                send_to_char(g, ch, " @D[@wQuality @CA@D]@n")
            elif _sw3 == 8:
                send_to_char(g, ch, " @D[@wQuality @GA+@D]@n")
        if obj_get_vnum(g, obj) == obj_vnum(3424):
            send_to_char(g, ch, " @D[@bInk Remaining@D: @w{:d}@D]@n", obj_get_value(obj, 6))
        if obj_get_vnum(g, obj) == obj_vnum(3423):
            send_to_char(g, ch, " @D[@B{:d}@D/@B24 Inks@D]@n", obj_get_value(obj, 6))
        if obj_extra_flagged(obj, extra_flag.throw_):
            send_to_char(g, ch, " @D[@RThrow Only@D]@n")
        if obj_get_type_flag(obj) == ITEM_PLANT and not obj_extra_flagged(obj, extra_flag.mature):
            if obj_get_value(obj, VAL_WATERLEVEL) < -9:
                send_to_char(g, ch, "@D[@RDead@D]@n")
            else:
                _sw4 = obj_get_value(obj, VAL_MATURITY)
                if _sw4 == 0:
                    send_to_char(g, ch, " @D[@ySeed@D]@n")
                elif _sw4 == 1:
                    send_to_char(g, ch, " @D[@GSprout@D]@n")
                elif _sw4 == 2:
                    send_to_char(g, ch, " @D[@GYoung@D]@n")
                elif _sw4 == 3:
                    send_to_char(g, ch, " @D[@GMature@D]@n")
                elif _sw4 == 4:
                    send_to_char(g, ch, " @D[@GBudding@D]@n")
                elif _sw4 == 5:
                    send_to_char(g, ch, "@D[@GClose Harvest@D]@n")
                elif _sw4 == 6:
                    send_to_char(g, ch, "@D[@gHarvest@D]@n")
        if obj_get_type_flag(obj) == ITEM_CONTAINER and not obj_is_corpse(obj):
            if not obj_val_flagged(obj, container_flag.closed) and not obj_extra_flagged(obj, extra_flag.sheath):
                send_to_char(g, ch, " @D[@G-open-@D]@n")
            elif not obj_extra_flagged(obj, extra_flag.sheath):
                send_to_char(g, ch, " @D[@rclosed@D]@n")
        if obj_extra_flagged(obj, extra_flag.duplicate):
            send_to_char(g, ch, " @D[@YDuplicate@D]@n")
    elif _sw2 == SHOW_OBJ_ACTION:
        _sw5 = obj_get_type_flag(obj)
        if _sw5 == ITEM_NOTE:
            if obj_get_action_description(obj):
                notebuf = str_format("There is something written on it:\r\n\r\n{}", obj_get_action_description(obj))
                send_to_char(g, ch, notebuf)
            else:
                send_to_char(g, ch, "There appears to be nothing written on it.\r\n")
            return
        elif _sw5 == ITEM_BOARD:
            show_board(g, board_vnum_of(g, obj), ch)
        elif _sw5 == ITEM_CONTROL:
            send_to_char(
                g,
                ch,
                "@RFUEL@D: {}{}@n\r\n",
                ("@G" if obj_get_value(obj, 2) >= 200 else ("@Y" if obj_get_value(obj, 2) >= 100 else "@r")),
                add_commas(obj_get_value(obj, 2)),
            )
        elif _sw5 == ITEM_DRINKCON:
            send_to_char(g, ch, "It looks like a drink container.\r\n")
        elif _sw5 == ITEM_LIGHT:
            if obj_get_value(obj, VAL_LIGHT_HOURS) == -1:
                send_to_char(g, ch, "Light Cycles left: Infinite\r\n")
            else:
                send_to_char(g, ch, "Light Cycles left: [{:d}]\r\n", obj_get_value(obj, VAL_LIGHT_HOURS))
        elif _sw5 == ITEM_FOOD:
            if obj_get_foob(obj) >= 4:
                if obj_get_value(obj, VAL_FOOD_FOODVAL) < obj_get_foob(obj) / 4:
                    send_to_char(g, ch, "Condition of the food: Almost gone.\r\n")
                elif obj_get_value(obj, VAL_FOOD_FOODVAL) < obj_get_foob(obj) / 2:
                    send_to_char(g, ch, "Condition of the food: Half Eaten.")
                elif obj_get_value(obj, VAL_FOOD_FOODVAL) < obj_get_foob(obj):
                    send_to_char(g, ch, "Condition of the food: Partially Eaten.")
                elif obj_get_value(obj, VAL_FOOD_FOODVAL) == obj_get_foob(obj):
                    send_to_char(g, ch, "Condition of the food: Whole.")
            elif obj_get_foob(obj) > 0:
                if obj_get_value(obj, VAL_FOOD_FOODVAL) < obj_get_foob(obj):
                    send_to_char(g, ch, "Condition of the food: Almost gone.")
                elif obj_get_value(obj, VAL_FOOD_FOODVAL) == obj_get_foob(obj):
                    send_to_char(g, ch, "Condition of the food: Whole.")
            else:
                send_to_char(g, ch, "Condition of the food: Insignificant.")
        elif _sw5 == ITEM_SPELLBOOK:
            send_to_char(g, ch, "It looks like an arcane tome.\r\n")
            display_spells(g, ch, obj)
        elif _sw5 == ITEM_SCROLL:
            send_to_char(g, ch, "It looks like an arcane scroll.\r\n")
            display_scroll(g, ch, obj)
        elif _sw5 == ITEM_VEHICLE:
            if opt_gt(obj_get_vnum(g, obj), obj_vnum(19199)):
                send_to_char(g, ch, "@YSyntax@D: @CUnlock hatch\r\n")
                send_to_char(g, ch, "@YSyntax@D: @COpen hatch\r\n")
                send_to_char(g, ch, "@YSyntax@D: @CClose hatch\r\n")
                send_to_char(g, ch, "@YSyntax@D: @CEnter hatch\r\n")
            else:
                send_to_char(g, ch, "@YSyntax@D: @CUnlock door\r\n")
                send_to_char(g, ch, "@YSyntax@D: @COpen door\r\n")
                send_to_char(g, ch, "@YSyntax@D: @CClose door\r\n")
                send_to_char(g, ch, "@YSyntax@D: @CEnter door\r\n")
        elif _sw5 == ITEM_HATCH:
            if opt_gt(obj_get_vnum(g, obj), obj_vnum(19199)):
                send_to_char(g, ch, "@YSyntax@D: @CUnlock hatch\r\n")
                send_to_char(g, ch, "@YSyntax@D: @COpen hatch\r\n")
                send_to_char(g, ch, "@YSyntax@D: @CClose hatch\r\n")
                send_to_char(g, ch, "@YSyntax@D: @CLeave@n\r\n")
            else:
                send_to_char(g, ch, "@YSyntax@D: @CUnlock door\r\n")
                send_to_char(g, ch, "@YSyntax@D: @COpen door\r\n")
                send_to_char(g, ch, "@YSyntax@D: @CClose door\r\n")
                send_to_char(g, ch, "@YSyntax@D: @CEnter door\r\n")
        elif _sw5 == ITEM_WINDOW:
            from dbat.commands.informative.look import look_out_window

            look_out_window(g, ch, obj_get_name(obj))
            return
        else:
            if not obj_is_corpse(obj):
                send_to_char(g, ch, "You see nothing special..\r\n")
            else:
                mention = False
                send_to_char(g, ch, "This corpse has ")
                if obj_get_value(obj, VAL_CORPSE_HEAD) == 0:
                    send_to_char(g, ch, "no head,")
                    mention = True
                if obj_get_value(obj, VAL_CORPSE_RARM) == 0:
                    send_to_char(g, ch, "no right arm, ")
                    mention = True
                elif obj_get_value(obj, VAL_CORPSE_RARM) == 2:
                    send_to_char(g, ch, "a broken right arm, ")
                    mention = True
                if obj_get_value(obj, VAL_CORPSE_LARM) == 0:
                    send_to_char(g, ch, "no left arm, ")
                    mention = True
                elif obj_get_value(obj, VAL_CORPSE_LARM) == 2:
                    send_to_char(g, ch, "a broken left arm, ")
                    mention = True
                if obj_get_value(obj, VAL_CORPSE_RLEG) == 0:
                    send_to_char(g, ch, "no right leg, ")
                    mention = True
                elif obj_get_value(obj, VAL_CORPSE_RLEG) == 2:
                    send_to_char(g, ch, "a broken right leg, ")
                    mention = True
                if obj_get_value(obj, VAL_CORPSE_LLEG) == 0:
                    send_to_char(g, ch, "no left leg, ")
                    mention = True
                elif obj_get_value(obj, VAL_CORPSE_LLEG) == 2:
                    send_to_char(g, ch, "a broken left leg, ")
                    mention = True
                if not mention:
                    send_to_char(g, ch, "nothing missing from it but life.")
                else:
                    send_to_char(g, ch, "and is dead.")
                send_to_char(g, ch, "\r\n")
        if obj_get_type_flag(obj) == ITEM_WEAPON:
            num = 0
            if obj_get_value(obj, VAL_WEAPON_DAMTYPE) == TYPE_PIERCE - TYPE_HIT:
                num = 1
            elif obj_get_value(obj, VAL_WEAPON_DAMTYPE) == TYPE_SLASH - TYPE_HIT:
                num = 0
            elif obj_get_value(obj, VAL_WEAPON_DAMTYPE) == TYPE_CRUSH - TYPE_HIT:
                num = 3
            elif obj_get_value(obj, VAL_WEAPON_DAMTYPE) == TYPE_STAB - TYPE_HIT:
                num = 2
            elif obj_get_value(obj, VAL_WEAPON_DAMTYPE) == TYPE_BLAST - TYPE_HIT:
                num = 4
            else:
                num = 5
            send_to_char(
                g, ch, "The weapon type of {}@n is '{}'.\r\n", obj_get_short_description(obj), _weapon_disp[num]
            )
            send_to_char(g, ch, "You could wield it {}.\r\n", wield_names[wield_type(get_size(ch), obj)])
        diag_obj_to_char(g, obj, ch)
        send_to_char(
            g,
            ch,
            "It appears to be made of {}, and weighs {}",
            material_names[obj_get_value(obj, 7)],
            add_commas(obj_get_weight(obj)),
        )
    else:
        mud_log("SYSERR: Bad display mode ({:d}) in show_obj_to_char().", mode)
        return
    if show_obj_modifiers(g, obj, ch) or (mode != SHOW_OBJ_ACTION):
        send_to_char(g, ch, "\r\n")


def show_obj_modifiers(g: GameWorld, obj: obj_data, ch: char_data) -> bool:
    found = False
    if obj_extra_flagged(obj, extra_flag.invisible):
        send_to_char(g, ch, " (invisible)")
        found = True
    if obj_extra_flagged(obj, extra_flag.bless) and char_aff_flagged(ch, aff_flag.detect_align):
        send_to_char(g, ch, " ..It glows blue!")
        found = True
    if obj_extra_flagged(obj, extra_flag.magic) and char_aff_flagged(ch, aff_flag.detect_magic):
        send_to_char(g, ch, " ..It glows yellow!")
        found = True
    if obj_extra_flagged(obj, extra_flag.glow):
        send_to_char(g, ch, " @D(@GGlowing@D)@n")
        found = True
    if obj_extra_flagged(obj, extra_flag.hot):
        send_to_char(g, ch, " @D(@RHOT@D)@n")
        found = True
    if obj_extra_flagged(obj, extra_flag.hum):
        send_to_char(g, ch, " @D(@RHumming@D)@n")
        found = True
    if obj_extra_flagged(obj, extra_flag.slot2):
        if obj_extra_flagged(obj, extra_flag.slot_one) and not obj_extra_flagged(obj, extra_flag.slots_filled):
            send_to_char(g, ch, " @D[@m1/2 Tokens@D]@n")
        elif obj_extra_flagged(obj, extra_flag.slots_filled):
            send_to_char(g, ch, " @D[@m2/2 Tokens@D]@n")
        else:
            send_to_char(g, ch, " @D[@m0/2 Tokens@D]@n")
        found = True
    if obj_extra_flagged(obj, extra_flag.slot1):
        if obj_extra_flagged(obj, extra_flag.slots_filled):
            send_to_char(g, ch, " @D[@m1/1 Tokens@D]@n")
        else:
            send_to_char(g, ch, " @D[@m0/1 Tokens@D]@n")
        found = True
    if obj_get_kicharge(obj) > 0:
        num = (obj_get_distance(obj) * 20) + rand_number(g, 1, 5)
        send_to_char(g, ch, " {:d} meters away", num)
        found = True
    if obj_extra_flagged(obj, extra_flag.custom):
        send_to_char(g, ch, " @D(@YCUSTOM@D)@n")
    if obj_extra_flagged(obj, extra_flag.restring):
        send_to_char(g, ch, " @D(@R{}@D)@n", (obj_get_name(obj) if char_get_admlevel(ch) > 0 else "*"))
    if obj_extra_flagged(obj, extra_flag.broken):
        if (
            obj_get_value(obj, VAL_ALL_MATERIAL) == MATERIAL_STEEL
            or obj_get_value(obj, VAL_ALL_MATERIAL) == MATERIAL_MITHRIL
            or obj_get_value(obj, VAL_ALL_MATERIAL) == MATERIAL_METAL
        ):
            send_to_char(g, ch, ", and appears to be twisted and broken.")
        elif obj_get_value(obj, VAL_ALL_MATERIAL) == MATERIAL_WOOD:
            send_to_char(g, ch, ", and is broken into hundreds of splinters.")
        elif obj_get_value(obj, VAL_ALL_MATERIAL) == MATERIAL_GLASS:
            send_to_char(g, ch, ", and is shattered on the ground.")
        elif obj_get_value(obj, VAL_ALL_MATERIAL) == MATERIAL_STONE:
            send_to_char(g, ch, ", and is a pile of rubble.")
        else:
            send_to_char(g, ch, ", and is broken.")
        found = True
    else:
        if obj_get_type_flag(obj) != ITEM_BOARD:
            if obj_get_type_flag(obj) != ITEM_CONTAINER:
                send_to_char(g, ch, ".")
            if not char_is_npc(ch) and obj_get_posted_to(g, obj) and obj_get_posttype(obj) <= 0:
                obj2 = obj_get_posted_to(g, obj)
                dvnum = ""
                dvnum = str_format("@D[@G{:d}@D] @w", raw_or_none(obj_get_vnum(g, obj2)))
                send_to_char(
                    g,
                    ch,
                    "\n...{}{} has been posted to it.",
                    (dvnum if char_prf_flagged(g, ch, pref_flag.roomflags) else ""),
                    obj_get_short_description(nn(obj2)),
                )
        found = True
    return found


def list_obj_to_char(g: GameWorld, list_: id_list, ch: char_data, mode: int, show: bool) -> None:
    found = False
    # Loop through all objects in the list
    for i in obj_list(g, list_):
        if not obj_get_description(i):
            continue
        if str_eq_nocase(obj_get_description(i), "undefined"):
            continue
        num = 0
        d = i
        if g.config_info.play.stack_objs:

            def stacks(j: obj_data, i: obj_data = i) -> bool:
                return (
                    (str_eq_nocase(obj_get_short_description(j), obj_get_short_description(i))
                     and str_eq_nocase(obj_get_description(j), obj_get_description(i)))
                    and obj_get_item_number(j) == obj_get_item_number(i)
                    and ((obj_extra_flagged(j, extra_flag.broken) and obj_extra_flagged(i, extra_flag.broken))
                         or (not obj_extra_flagged(j, extra_flag.broken) and not obj_extra_flagged(i, extra_flag.broken)))
                    and (obj_get_sitting(g, j) is None and obj_get_sitting(g, i) is None)
                    and obj_get_value(j, 6) == obj_get_value(i, 6)
                    and ((obj_get_type_flag(j) != ITEM_PLANT and obj_get_type_flag(i) != ITEM_PLANT)
                         or (obj_get_type_flag(j) == ITEM_PLANT and obj_get_type_flag(i) == ITEM_PLANT
                             and obj_get_value(j, VAL_MATURITY) == obj_get_value(i, VAL_MATURITY)
                             and obj_get_value(j, VAL_WATERLEVEL) == obj_get_value(i, VAL_WATERLEVEL)))
                    and ((not obj_extra_flagged(j, extra_flag.duplicate) and not obj_extra_flagged(i, extra_flag.duplicate))
                         or (obj_extra_flagged(j, extra_flag.duplicate) and obj_extra_flagged(i, extra_flag.duplicate)))
                    and (obj_get_posttype(j) == 0 and obj_get_posttype(i) == 0)
                    and (obj_get_fellow_wall(g, j) is None and obj_get_fellow_wall(g, i) is None)
                    and ((obj_get_value(j, 0) == obj_get_value(i, 0) and obj_get_vnum(g, j) == obj_vnum(255)
                          and obj_get_vnum(g, i) == obj_vnum(255))
                         or (obj_get_vnum(g, j) != obj_vnum(255) and obj_get_vnum(g, i) != obj_vnum(255)))
                )  # fmt: skip

            # an earlier copy has already been shown, with the count
            if next((j for j in obj_list(g, list_) if j is i or stacks(j)), None) is not i:
                continue
            for j in obj_list_from(g, list_, i):
                if stacks(j) and char_can_see_obj(g, ch, j):
                    num += 1
                    if d is i and not char_can_see_obj(g, ch, d):
                        d = j
        if (char_can_see_obj(g, ch, d) and ((not obj_get_description(d).startswith(".")
                                             and not obj_get_short_description(d).startswith("."))
                                            or char_prf_flagged(g, ch, pref_flag.holylight))) or obj_get_type_flag(d) == ITEM_LIGHT:  # fmt: skip
            if num > 1:
                send_to_char(g, ch, "@D(@Rx@Y{:>2d}@D)@n ", num)
            show_obj_to_char(g, d, ch, mode)
            found = True
    if not found and show:
        send_to_char(g, ch, " Nothing.\r\n")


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


def diag_obj_to_char(g: GameWorld, obj: obj_data, ch: char_data) -> None:
    objs = obj_shortdesc_for(g, obj, ch)
    if obj_get_value(obj, VAL_ALL_MAXHEALTH) > 0:
        percent = cdiv(100 * obj_get_value(obj, VAL_ALL_HEALTH), obj_get_value(obj, VAL_ALL_MAXHEALTH))
    else:
        percent = 0  # How could MAX_HIT be < 1??
    ar_index = 0
    while _OBJ_DIAGNOSIS[ar_index][0] >= 0:
        if percent >= _OBJ_DIAGNOSIS[ar_index][0]:
            break
        ar_index += 1
    send_to_char(g, ch, "\r\n{} {}\r\n", upper_first(objs), _OBJ_DIAGNOSIS[ar_index][1])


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


def diag_char_to_char(g: GameWorld, i: char_data, ch: char_data) -> None:
    percent = int(clampHealth(char_get_health(i)) * 100.0)
    ar_index = 0
    while _CHAR_DIAGNOSIS[ar_index][0] >= 0:
        if percent >= _CHAR_DIAGNOSIS[ar_index][0]:
            send_to_char(g, ch, "{}\r\n", _CHAR_DIAGNOSIS[ar_index][1])
            return
        ar_index += 1


def look_at_char(g: GameWorld, i: char_data, ch: char_data) -> None:
    j = 0
    found = False
    if not char_get_desc(ch):
        return
    if char_get_ddesc(i):
        send_to_char(g, ch, "{}", char_get_ddesc(i))
    if not char_mob_flagged(i, mob_flag.justdesc):
        from dbat.commands.informative.look import bringdesc

        bringdesc(g, ch, i)
    send_to_char(g, ch, "\r\n")
    if not char_is_npc(i):
        if char_get_limb_condition(i, (1) - 1) >= 50 and not char_plr_flagged(i, player_flag.crarm):
            send_to_char(
                g,
                ch,
                "            @D[@cRight Arm   @D: @G{:>2d}{}@D/@g100{}        @D]@n\r\n",
                char_get_limb_condition(i, (1) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (1) - 1) > 0 and not char_plr_flagged(i, player_flag.crarm):
            send_to_char(
                g,
                ch,
                "            @D[@cRight Arm   @D: @rBroken @y{:>2d}{}@D/@g100{} @D]@n\r\n",
                char_get_limb_condition(i, (1) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (1) - 1) > 0 and char_plr_flagged(i, player_flag.crarm):
            send_to_char(
                g,
                ch,
                "            @D[@cRight Arm   @D: @cCybernetic @G{:>2d}{}@D/@G100{}@D]@n\r\n",
                char_get_limb_condition(i, (1) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (1) - 1) <= 0:
            send_to_char(g, ch, "            @D[@cRight Arm   @D: @rMissing.            @D]@n\r\n")
        if char_get_limb_condition(i, (2) - 1) >= 50 and not char_plr_flagged(i, player_flag.clarm):
            send_to_char(
                g,
                ch,
                "            @D[@cLeft Arm    @D: @G{:>2d}{}@D/@g100{}        @D]@n\r\n",
                char_get_limb_condition(i, (2) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (2) - 1) > 0 and not char_plr_flagged(i, player_flag.clarm):
            send_to_char(
                g,
                ch,
                "            @D[@cLeft Arm    @D: @rBroken @y{:>2d}{}@D/@g100{} @D]@n\r\n",
                char_get_limb_condition(i, (2) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (2) - 1) > 0 and char_plr_flagged(i, player_flag.clarm):
            send_to_char(
                g,
                ch,
                "            @D[@cLeft Arm    @D: @cCybernetic @G{:>2d}{}@D/@G100{}@D]@n\r\n",
                char_get_limb_condition(i, (2) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (2) - 1) <= 0:
            send_to_char(g, ch, "            @D[@cLeft Arm    @D: @rMissing.            @D]@n\r\n")
        if char_get_limb_condition(i, (3) - 1) >= 50 and not char_plr_flagged(i, player_flag.clarm):
            send_to_char(
                g,
                ch,
                "            @D[@cRight Leg   @D: @G{:>2d}{}@D/@g100{}        @D]@n\r\n",
                char_get_limb_condition(i, (3) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (3) - 1) > 0 and not char_plr_flagged(i, player_flag.crleg):
            send_to_char(
                g,
                ch,
                "            @D[@cRight Leg   @D: @rBroken @y{:>2d}{}@D/@g100{} @D]@n\r\n",
                char_get_limb_condition(i, (3) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (3) - 1) > 0 and char_plr_flagged(i, player_flag.crleg):
            send_to_char(
                g,
                ch,
                "            @D[@cRight Leg   @D: @cCybernetic @G{:>2d}{}@D/@G100{}@D]@n\r\n",
                char_get_limb_condition(i, (3) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (3) - 1) <= 0:
            send_to_char(g, ch, "            @D[@cRight Leg   @D: @rMissing.            @D]@n\r\n")
        if char_get_limb_condition(i, (4) - 1) >= 50 and not char_plr_flagged(i, player_flag.clleg):
            send_to_char(
                g,
                ch,
                "            @D[@cLeft Leg    @D: @G{:>2d}{}@D/@g100{}        @D]@n\r\n",
                char_get_limb_condition(i, (4) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (4) - 1) > 0 and not char_plr_flagged(i, player_flag.clleg):
            send_to_char(
                g,
                ch,
                "            @D[@cLeft Leg    @D: @rBroken @y{:>2d}{}@D/@g100{} @D]@n\r\n",
                char_get_limb_condition(i, (4) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (4) - 1) > 0 and char_plr_flagged(i, player_flag.clleg):
            send_to_char(
                g,
                ch,
                "            @D[@cLeft Leg    @D: @cCybernetic @G{:>2d}{}@D/@G100{}@D]@n\r\n",
                char_get_limb_condition(i, (4) - 1),
                "%",
                "%",
            )
        elif char_get_limb_condition(i, (4) - 1) <= 0:
            send_to_char(g, ch, "            @D[@cLeft Leg    @D: @rMissing.             @D]@n\r\n")
        if char_plr_flagged(i, player_flag.head):
            send_to_char(g, ch, "            @D[@cHead        @D: @GHas.                 @D]@n\r\n")
        if not char_plr_flagged(i, player_flag.head):
            send_to_char(g, ch, "            @D[@cHead        @D: @rMissing.             @D]@n\r\n")
        if (
            (char_is_saiyan(i) or char_is_halfbreed(i)) and char_plr_flagged(i, player_flag.stail)
        ) and not char_plr_flagged(i, player_flag.tailhide):
            send_to_char(g, ch, "            @D[@cTail        @D: @GHas.                 @D]@n\r\n")
        if (
            (char_is_saiyan(i) or char_is_halfbreed(i))
            and (not char_plr_flagged(i, player_flag.stail))
            and (not char_plr_flagged(i, player_flag.tailhide))
        ):
            send_to_char(g, ch, "            @D[@cTail        @D: @rMissing.             @D]@n\r\n")
        if (char_is_icer(i) or char_is_bio(i)) and char_plr_flagged(i, player_flag.tail):
            send_to_char(g, ch, "            @D[@cTail        @D: @GHas.                 @D]@n\r\n")
        if (char_is_icer(i) or char_is_bio(i)) and not char_plr_flagged(i, player_flag.tail):
            send_to_char(g, ch, "            @D[@cTail        @D: @rMissing.             @D]@n\r\n")
    send_to_char(g, ch, "\r\n")
    if not char_is_npc(i):
        send_to_char(g, ch, "            @D[@mClan        @D: @W{:<20}@D]@n\r\n", "None.")
    if not char_is_npc(i):
        send_to_char(g, ch, "\r\n         @D----------------------------------------@n\r\n")
        from dbat.commands.informative.status import trans_check

        trans_check(g, ch, i)
        send_to_char(g, ch, "         @D----------------------------------------@n\r\n")
    send_to_char(g, ch, "\r\n")
    if not char_plr_flagged(i, player_flag.disguised) and (readIntro(ch, i) == 1 and not char_is_npc(i)):
        if char_get_sex(i) == SEX_NEUTRAL:
            send_to_char(
                g,
                ch,
                "{} appears to be {} {}, ",
                get_i_name(ch, i),
                AN(juggleRaceName(i, True)),
                juggleRaceName(i, False),
            )
        else:
            send_to_char(
                g,
                ch,
                "{} appears to be {} {} {}, ",
                get_i_name(ch, i),
                AN(char_mafe(i)),
                char_mafe(i),
                juggleRaceName(i, False),
            )
    elif ch == i or char_is_npc(i):
        if char_get_sex(i) == SEX_NEUTRAL:
            send_to_char(
                g,
                ch,
                "{} appears to be {} {}, ",
                upper_first(char_get_name(i)),
                AN(juggleRaceName(i, True)),
                juggleRaceName(i, False),
            )
        else:
            send_to_char(
                g,
                ch,
                "{} appears to be {} {} {}, ",
                upper_first(char_get_name(i)),
                AN(char_mafe(i)),
                char_mafe(i),
                juggleRaceName(i, False),
            )
    else:
        if char_get_sex(i) == SEX_NEUTRAL:
            send_to_char(g, ch, "Appears to be {} {}, ", AN(juggleRaceName(i, True)), juggleRaceName(i, False))
        else:
            send_to_char(g, ch, "Appears to be {} {} {}, ", AN(char_mafe(i)), char_mafe(i), juggleRaceName(i, False))
    if char_is_npc(i):
        send_to_char(g, ch, "is {} sized, and\r\n", size_names[get_size(i)])
    if not char_is_npc(i):
        if (
            not char_plr_flagged(i, player_flag.oozaru)
            and (not char_is_icer(i) or not char_is_transformed(i))
            and char_get_genome(i, 0) < 11
        ):
            send_to_char(
                g,
                ch,
                "is {} sized, about {:d}cm tall,\r\nabout {:d}kg heavy,",
                size_names[get_size(i)],
                char_get_pc_height(g, i),
                char_get_pc_weight(g, i),
            )
        elif (char_is_icer(i) and char_plr_flagged(i, player_flag.trans1)) or (
            char_is_icer(i) and char_plr_flagged(i, player_flag.trans2)
        ):
            num1 = char_get_pc_height(g, i) * 3
            num2 = char_get_pc_weight(g, i) * 4
            send_to_char(
                g, ch, "is {} sized, about {:d}cm tall,\r\nabout {:d}kg heavy,", size_names[get_size(i)], num1, num2
            )
        elif char_is_icer(i) and char_plr_flagged(i, player_flag.trans3):
            num1 = char_get_pc_height(g, i) * 1.5
            num2 = char_get_pc_weight(g, i) * 2
            send_to_char(
                g, ch, "is {} sized, about {:d}cm tall,\r\nabout {:d}kg heavy,", size_names[get_size(i)], num1, num2
            )
        elif char_is_icer(i) and char_plr_flagged(i, player_flag.trans4):
            num1 = char_get_pc_height(g, i) * 2
            num2 = char_get_pc_weight(g, i) * 3
            send_to_char(
                g, ch, "is {} sized, about {:d}cm tall,\r\nabout {:d}kg heavy,", size_names[get_size(i)], num1, num2
            )
        elif char_plr_flagged(i, player_flag.oozaru) or char_get_genome(i, 0) == 11:
            num1 = char_get_pc_height(g, i) * 10
            num2 = char_get_pc_weight(g, i) * 50
            send_to_char(
                g, ch, "is {} sized, about {:d}cm tall,\r\nabout {:d}kg heavy,", size_names[get_size(i)], num1, num2
            )
        if i == ch:
            send_to_char(g, ch, " and ")
        elif char_get_age_years(g, ch) >= char_get_age_years(g, i) + 30:
            send_to_char(g, ch, " appears to be very much younger than you, and ")
        elif char_get_age_years(g, ch) >= char_get_age_years(g, i) + 25:
            send_to_char(g, ch, " appears to be much younger than you, and ")
        elif char_get_age_years(g, ch) >= char_get_age_years(g, i) + 15:
            send_to_char(g, ch, " appears to be a good amount younger than you, and ")
        elif char_get_age_years(g, ch) >= char_get_age_years(g, i) + 10:
            send_to_char(g, ch, " appears to be about a decade younger than you, and ")
        elif char_get_age_years(g, ch) >= char_get_age_years(g, i) + 5:
            send_to_char(g, ch, " appears to be several years younger than you, and ")
        elif char_get_age_years(g, ch) >= char_get_age_years(g, i) + 2:
            send_to_char(g, ch, " appears to be a bit younger than you, and ")
        elif char_get_age_years(g, ch) > char_get_age_years(g, i):
            send_to_char(g, ch, " appears to be slightly younger than you, and ")
        elif char_get_age_years(g, ch) == char_get_age_years(g, i):
            send_to_char(g, ch, " appears to be the same age as you, and ")
        if char_get_age_years(g, i) >= char_get_age_years(g, ch) + 30:
            send_to_char(g, ch, " appears to be very much older than you, and ")
        elif char_get_age_years(g, i) >= char_get_age_years(g, ch) + 25:
            send_to_char(g, ch, " appears to be much older than you, and ")
        elif char_get_age_years(g, i) >= char_get_age_years(g, ch) + 15:
            send_to_char(g, ch, " appears to be a good amount older than you, and ")
        elif char_get_age_years(g, i) >= char_get_age_years(g, ch) + 10:
            send_to_char(g, ch, " appears to be about a decade older than you, and ")
        elif char_get_age_years(g, i) >= char_get_age_years(g, ch) + 5:
            send_to_char(g, ch, " appears to be several years older than you, and ")
        elif char_get_age_years(g, i) >= char_get_age_years(g, ch) + 2:
            send_to_char(g, ch, " appears to be a bit older than you, and ")
        elif char_get_age_years(g, i) > char_get_age_years(g, ch):
            send_to_char(g, ch, " appears to be slightly older than you, and ")
    diag_char_to_char(g, i, ch)
    found = False
    j = 0
    while not found and j < NUM_WEARS:
        eq = char_get_equipment(i, j)
        if eq is not None and char_can_see_obj(g, ch, eq):
            found = True
        j += 1
    if found and (not char_is_npc(ch) and not char_prf_flagged(g, ch, pref_flag.noeqsee)):
        send_to_char(g, ch, "\r\n")
        if not char_plr_flagged(i, player_flag.disguised):
            act(g, "$n is using:", False, i, None, ch, act_target(act_to.vict))
        else:
            act(g, "The disguised person is using:", False, i, None, ch, act_target(act_to.vict))
        for j in range(NUM_WEARS):
            eq = char_get_equipment(i, j)
            if eq is not None and char_can_see_obj(g, ch, eq) and (j != WEAR_WIELD1 and j != WEAR_WIELD2):
                send_to_char(g, ch, "{}", wear_where[j])
                show_obj_to_char(g, eq, ch, SHOW_OBJ_SHORT)
                if obj_extra_flagged(eq, extra_flag.sheath):
                    sheath = eq
                    for thing in obj_contents(g, sheath):
                        if thing:
                            send_to_char(g, ch, "@D  ---- @YSheathed@D ----@c> @n")
                            show_obj_to_char(g, thing, ch, SHOW_OBJ_SHORT)
            elif eq is not None and char_can_see_obj(g, ch, eq) and (not char_plr_flagged(i, player_flag.thandw)):
                send_to_char(g, ch, "{}", wear_where[j])
                show_obj_to_char(g, eq, ch, SHOW_OBJ_SHORT)
                if obj_extra_flagged(eq, extra_flag.sheath):
                    sheath = eq
                    for item in obj_contents(g, sheath):
                        if item:
                            send_to_char(g, ch, "@D  ---- @YSheathed@D ----@c> @n")
                            show_obj_to_char(g, item, ch, SHOW_OBJ_SHORT)
            elif eq is not None and char_can_see_obj(g, ch, eq) and (char_plr_flagged(i, player_flag.thandw)):
                send_to_char(g, ch, "@c<@CWielded by B. Hands@c>@n ")
                show_obj_to_char(g, eq, ch, SHOW_OBJ_SHORT)
    if ch != i and ((char_get_skill(ch, SKILL_KEEN) and char_aff_flagged(ch, aff_flag.sneak)) or char_get_admlevel(ch)):
        found = False
        act(g, "\r\nYou attempt to peek at $s inventory:", False, i, None, ch, act_target(act_to.vict))
        if char_can_see(g, i, ch):
            act(g, "$n tries to evaluate what you have in your inventory.", True, ch, None, i, act_target(act_to.vict))
        if char_get_skill(ch, SKILL_KEEN) > axion_dice(g, 0) and (not char_is_npc(i) or char_get_admlevel(ch) > 1):
            for tmp_obj in char_inventory(g, i):
                if char_can_see_obj(g, ch, tmp_obj) and (
                    char_adm_flagged(ch, admin_flag.seeinv) or (rand_number(g, 0, 20) < char_get_level(ch))
                ):
                    show_obj_to_char(g, tmp_obj, ch, SHOW_OBJ_SHORT)
                    found = True
            improve_skill(g, ch, SKILL_KEEN, 1)
        elif char_is_npc(i) and char_get_admlevel(ch) < 2:
            return
        else:
            act(g, "You are unsure about $s inventory.", False, i, None, ch, act_target(act_to.vict))
            if char_can_see(g, i, ch):
                act(g, "$n didn't seem to get a good enough look.", True, ch, None, i, act_target(act_to.vict))
            improve_skill(g, ch, SKILL_KEEN, 1)
            return
        if not found:
            send_to_char(g, ch, "You can't see anything.\r\n")
            improve_skill(g, ch, SKILL_KEEN, 1)


def _list_one_char(g: GameWorld, i: char_data, ch: char_data) -> None:
    chair = None
    count = False
    positions = (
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
    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.roomflags) and char_is_npc(i):
        send_to_char(
            g, ch, "@D[@G{:d}@D]@w {}", raw_or_none(char_get_mob_vnum(g, i)), ("[TRIG] " if char_get_script(i) else "")
        )
    if (
        char_is_npc(i)
        and char_get_ldesc(i)
        and char_get_position(i) == char_get_mob_specials_default_pos(i)
        and not char_get_fighting(g, i)
    ):
        send_to_char(g, ch, "{}", char_get_ldesc(i))
        if char_is_npc(i):
            health = char_get_health(i)
            if health <= 0.1:
                act(g, "@R...Should be DEAD soon.@w", True, i, None, ch, act_target(act_to.vict))
            elif health <= 0.2:
                act(g, "@R...Is on $s last leg.@w", True, i, None, ch, act_target(act_to.vict))
            elif health <= 0.3:
                act(g, "@R...Is absolutely covered in wounds.@w", True, i, None, ch, act_target(act_to.vict))
            elif health <= 0.4:
                act(g, "@R...$s body is in terrible shape.@w", True, i, None, ch, act_target(act_to.vict))
            elif health <= 0.5:
                act(
                    g, "@R...Blood is seeping from the wounds on $s body.@w", True, i, None, ch, act_target(act_to.vict)
                )
            elif health <= 0.6:
                act(g, "@R...Horrible wounds on $s body.@w", True, i, None, ch, act_target(act_to.vict))
            elif health <= 0.7:
                act(g, "@R...Quite a few wounds on $s body.@w", True, i, None, ch, act_target(act_to.vict))
            elif health <= 0.8:
                act(g, "@R...Many wounds on $s body.@w", True, i, None, ch, act_target(act_to.vict))
            elif health <= 0.9:
                act(g, "@R...A few wounds on $s body.@w", True, i, None, ch, act_target(act_to.vict))
            elif health < 1.0:
                act(g, "@R...Some slight wounds on $s body.@w", True, i, None, ch, act_target(act_to.vict))
        if opt_gt(char_get_listenroom(i), room_vnum(0)):
            eaves = str_format("@w...$e is spying on everything to the @c{}@w.", dirs[char_get_eavesdir(i)])
            act(g, eaves, True, i, None, ch, act_target(act_to.vict))
        if char_aff_flagged(i, aff_flag.flying) and char_get_altitude(i) == 1:
            act(g, "...$e is in the air!", False, i, None, ch, act_target(act_to.vict))
        if char_aff_flagged(i, aff_flag.flying) and char_get_altitude(i) == 2:
            act(g, "...$e is high in the air!", False, i, None, ch, act_target(act_to.vict))
        if char_aff_flagged(i, aff_flag.sanctuary) and not char_get_skill(i, SKILL_AQUA_BARRIER):
            act(g, "...$e has a barrier around $s body!", False, i, None, ch, act_target(act_to.vict))
        if char_aff_flagged(i, aff_flag.fireshield):
            act(g, "...$e has @rf@Rl@Ya@rm@Re@Ys@w around $s body!", False, i, None, ch, act_target(act_to.vict))
        if char_aff_flagged(i, aff_flag.sanctuary) and char_get_skill(i, SKILL_AQUA_BARRIER):
            act(
                g,
                "...$e has a @Gbarrier@w of @cwater@w and @Cki@w around $s body!",
                False,
                i,
                None,
                ch,
                act_target(act_to.vict),
            )
        if not char_is_npc(i) and char_plr_flagged(i, player_flag.spiral):
            act(g, "...$e is spinning in a vortex!", False, i, None, ch, act_target(act_to.vict))
        if char_get_charge(i):
            act(g, "...$e has a bright %s aura around $s body!", False, i, None, ch, act_target(act_to.vict))
        if char_aff_flagged(i, aff_flag.metamorph):
            act(
                g,
                "@w...$e has a dark, @rred@w aura and menacing presence.",
                False,
                i,
                None,
                ch,
                act_target(act_to.vict),
            )
        if char_aff_flagged(i, aff_flag.hayasa):
            act(g, "@w...$e has a soft @cblue@w glow around $s body!", False, i, None, ch, act_target(act_to.vict))
        if char_aff_flagged(i, aff_flag.blind):
            act(g, "...$e is groping around blindly!", False, i, None, ch, act_target(act_to.vict))
        if affected_by_spell(i, SPELL_FAERIE_FIRE):
            act(g, "@m...$e @mis outlined with purple fire!@m", False, i, None, ch, act_target(act_to.vict))
        if char_get_feature(i):
            woo = str_format("@C{}@n", char_get_feature(i))
            act(g, woo, False, i, None, ch, act_target(act_to.vict))
        return
    if (
        char_is_npc(i)
        and not char_get_fighting(g, i)
        and char_get_position(i) != POS_SITTING
        and char_get_position(i) != POS_SLEEPING
    ):
        send_to_char(g, ch, "@w{}", upper_first(char_get_sdesc(i)))
    elif char_is_npc(i) and char_get_grappled(g, i) and char_get_grappled(g, i) == ch:
        send_to_char(g, ch, "@w{} is being grappled with by YOU!", upper_first(char_get_sdesc(i)))
    elif char_is_npc(i) and char_get_grappled(g, i) and char_get_grappled(g, i) != ch:
        send_to_char(
            g,
            ch,
            "@w{} is being absorbed from by {}!",
            upper_first(char_get_sdesc(i)),
            (
                get_i_name(ch, char_get_grappled(g, i))
                if readIntro(ch, char_get_grappled(g, i)) == 1
                else AN(juggleRaceName(nn(char_get_grappled(g, i)), True))
            ),
        )
    elif char_is_npc(i) and char_get_absorbby(g, i) and char_get_absorbby(g, i) == ch:
        send_to_char(g, ch, "@w{} is being absorbed from by YOU!", upper_first(char_get_sdesc(i)))
    elif char_is_npc(i) and char_get_absorbby(g, i) and char_get_absorbby(g, i) != ch:
        send_to_char(
            g,
            ch,
            "@w{} is being absorbed from by {}!",
            upper_first(char_get_sdesc(i)),
            (
                get_i_name(ch, char_get_absorbby(g, i))
                if readIntro(ch, char_get_absorbby(g, i)) == 1
                else AN(juggleRaceName(nn(char_get_absorbby(g, i)), True))
            ),
        )
    elif (
        char_is_npc(i)
        and char_get_fighting(g, i)
        and char_get_fighting(g, i) != ch
        and char_get_position(i) != POS_SITTING
        and char_get_position(i) != POS_SLEEPING
        and is_sparring(i)
    ):
        send_to_char(
            g,
            ch,
            "@w{} is sparring with {}!",
            upper_first(char_get_sdesc(i)),
            (
                char_get_name(nn(char_get_fighting(g, i)))
                if char_get_admlevel(ch)
                else (
                    get_i_name(ch, char_get_fighting(g, i))
                    if readIntro(ch, char_get_fighting(g, i)) == 1
                    else juggleRaceName(nn(char_get_fighting(g, i)), False)
                )
            ),
        )
    elif (
        char_is_npc(i)
        and char_get_fighting(g, i)
        and is_sparring(i)
        and char_get_fighting(g, i) == ch
        and char_get_position(i) != POS_SITTING
        and char_get_position(i) != POS_SLEEPING
    ):
        send_to_char(g, ch, "@w{} is sparring with you!", upper_first(char_get_sdesc(i)))
    elif (
        char_is_npc(i)
        and char_get_fighting(g, i)
        and char_get_fighting(g, i) != ch
        and char_get_position(i) != POS_SITTING
        and char_get_position(i) != POS_SLEEPING
    ):
        send_to_char(
            g,
            ch,
            "@w{} is fighting {}!",
            upper_first(char_get_sdesc(i)),
            (
                char_get_name(nn(char_get_fighting(g, i)))
                if char_get_admlevel(ch)
                else (
                    get_i_name(ch, char_get_fighting(g, i))
                    if readIntro(ch, char_get_fighting(g, i)) == 1
                    else juggleRaceName(nn(char_get_fighting(g, i)), False)
                )
            ),
        )
    elif (
        char_is_npc(i)
        and char_get_fighting(g, i)
        and char_get_fighting(g, i) == ch
        and char_get_position(i) != POS_SITTING
        and char_get_position(i) != POS_SLEEPING
    ):
        send_to_char(g, ch, "@w{} is fighting YOU!", upper_first(char_get_sdesc(i)))
    elif char_is_npc(i) and char_get_fighting(g, i) and char_get_position(i) == POS_SITTING:
        send_to_char(g, ch, "@w{} is sitting here.", upper_first(char_get_sdesc(i)))
    elif char_is_npc(i) and char_get_fighting(g, i) and char_get_position(i) == POS_SLEEPING:
        send_to_char(g, ch, "@w{} is sleeping here.", upper_first(char_get_sdesc(i)))
    elif char_is_npc(i):
        send_to_char(g, ch, "@w{}", upper_first(char_get_sdesc(i)))
    elif not char_is_npc(i):
        if char_is_majin(i) and char_aff_flagged(i, aff_flag.liquefied):
            send_to_char(g, ch, "@wSeveral blobs of {} colored goo spread out here.@n\n", skin_types[char_get_skin(i)])
            return
        if (char_get_admlevel(ch) > 0 or char_get_admlevel(i) > 0) or char_is_npc(ch):
            send_to_char(g, ch, "@w{}", char_get_alias(i))
        elif not char_plr_flagged(i, player_flag.disguised) and readIntro(ch, i) == 1:
            send_to_char(g, ch, "@w{}", get_i_name(ch, i))
        elif not char_plr_flagged(i, player_flag.disguised) and readIntro(ch, i) != 1:
            if char_get_distfea(i) == DISTFEA_EYE:
                send_to_char(
                    g, ch, "@wA {} eyed {} {}", eye_types[char_get_eye(i)], char_mafe(i), juggleRaceName(i, False)
                )
            elif char_get_distfea(i) == DISTFEA_HAIR:
                if char_is_majin(i):
                    send_to_char(g, ch, "@wA {} majin, with a {} forelock,", char_mafe(i), FHA_types[char_get_hairl(i)])
                elif char_is_namek(i):
                    send_to_char(g, ch, "@wA namek, with {} antennae,", FHA_types[char_get_hairl(i)])
                elif char_is_arlian(i):
                    send_to_char(g, ch, "@wA arlian, with {} antennae,", FHA_types[char_get_hairl(i)])
                elif char_is_icer(i) or char_is_demon(i):
                    send_to_char(
                        g,
                        ch,
                        "@wA {} {}, with {} horns",
                        char_mafe(i),
                        juggleRaceName(i, False),
                        FHA_types[char_get_hairl(i)],
                    )
                else:
                    blarg = str_format(
                        "{} {} hair {}",
                        hairl_types[char_get_hairl(i)],
                        hairc_types[char_get_hairc(i)],
                        hairs_types[char_get_hairs(i)],
                    )
                    send_to_char(
                        g,
                        ch,
                        "@wA {} {}, with {}",
                        char_mafe(i),
                        juggleRaceName(i, False),
                        ("a bald head" if char_get_hairl(i) == 0 else (blarg)),
                    )
            elif char_get_distfea(i) == DISTFEA_SKIN:
                send_to_char(
                    g, ch, "@wA {} skinned {} {}", skin_types[char_get_skin(i)], char_mafe(i), juggleRaceName(i, False)
                )
            elif char_get_distfea(i) == DISTFEA_HEIGHT:
                height = ""
                if char_is_truffle(i):
                    if char_get_pc_height(g, i) > 70:
                        height = "very tall"
                    elif char_get_pc_height(g, i) > 55:
                        height = "tall"
                    elif char_get_pc_height(g, i) > 35:
                        height = "average height"
                    else:
                        height = "short"
                elif char_plr_flagged(i, player_flag.oozaru) or char_get_genome(i, 0) == 11:
                    if char_get_pc_height(g, i) * 10 > 2000:
                        height = "very tall"
                    elif char_get_pc_height(g, i) * 10 > 1800:
                        height = "tall"
                    elif char_get_pc_height(g, i) * 10 > 1500:
                        height = "average height"
                    else:
                        height = "short"
                else:
                    if char_get_pc_height(g, i) > 200:
                        height = "very tall"
                    elif char_get_pc_height(g, i) > 180:
                        height = "tall"
                    elif char_get_pc_height(g, i) > 150:
                        height = "average height"
                    elif char_get_pc_height(g, i) > 120:
                        height = "short"
                    else:
                        height = "very short"
                send_to_char(g, ch, "@wA {} {} {}", height, char_mafe(i), juggleRaceName(i, False))
            elif char_get_distfea(i) == DISTFEA_WEIGHT:
                height = ""
                if char_is_truffle(i):
                    if char_get_pc_weight(g, i) > 35:
                        height = "very heavy"
                    elif char_get_pc_weight(g, i) > 25:
                        height = "heavy"
                    elif char_get_pc_weight(g, i) > 15:
                        height = "average weight"
                    else:
                        height = "welterweight"
                elif char_plr_flagged(i, player_flag.oozaru) or char_get_genome(i, 0) == 11:
                    if char_get_pc_weight(g, i) * 50 > 6000:
                        height = "very heavy"
                    elif char_get_pc_weight(g, i) * 50 > 5000:
                        height = "heavy"
                    elif char_get_pc_weight(g, i) * 50 > 4000:
                        height = "average weight"
                    elif char_get_pc_weight(g, i) * 50 > 3000:
                        height = "lightweight"
                    else:
                        height = "welterweight"
                else:
                    if char_get_pc_weight(g, i) > 120:
                        height = "very heavy"
                    elif char_get_pc_weight(g, i) > 100:
                        height = "heavy"
                    elif char_get_pc_weight(g, i) > 80:
                        height = "average weight"
                    elif char_get_pc_weight(g, i) > 60:
                        height = "lightweight"
                    else:
                        height = "welterweight"
                send_to_char(g, ch, "@wA {} {} {}", height, char_mafe(i), juggleRaceName(i, False))
        else:
            send_to_char(g, ch, "@wA disguised {} {}", char_mafe(i), juggleRaceName(i, False))
    if not char_is_npc(i) or not char_get_fighting(g, i):
        if char_aff_flagged(i, aff_flag.invisible):
            send_to_char(g, ch, ", is invisible")
            count = True
        if char_aff_flagged(i, aff_flag.ethereal):
            send_to_char(g, ch, ", has a halo")
            count = True
        if char_aff_flagged(i, aff_flag.hide) and i != ch:
            send_to_char(g, ch, ", is hiding")
            if char_get_skill(i, SKILL_HIDE) and not char_is_npc(ch) and i != ch:
                improve_skill(g, i, SKILL_HIDE, 1)
            count = True
        if not char_is_npc(i) and not char_get_desc(i):
            send_to_char(g, ch, ", has a blank stare")
            count = True
        if not char_is_npc(i) and char_plr_flagged(i, player_flag.writing):
            send_to_char(g, ch, ", is writing")
            count = True
        if not char_is_npc(i) and char_prf_flagged(g, i, pref_flag.buildwalk):
            send_to_char(g, ch, ", is buildwalking")
            count = True
        if not char_is_npc(i) and char_get_absorbing(g, i) and char_get_absorbing(g, i) != ch:
            send_to_char(g, ch, ", is absorbing from {}", char_get_name(nn(char_get_absorbing(g, i))))
            count = True
        if not char_is_npc(i) and char_get_grappling(g, i) and char_get_grappling(g, i) != ch:
            send_to_char(
                g,
                ch,
                ", is grappling with {}",
                (
                    get_i_name(ch, char_get_grappling(g, i))
                    if readIntro(ch, char_get_grappling(g, i)) == 1
                    else introd_calc(nn(char_get_grappling(g, i)))
                ),
            )
            count = True
        if not char_is_npc(i) and char_get_carrying(g, i) and char_get_carrying(g, i) != ch:
            send_to_char(
                g,
                ch,
                ", is carrying {}",
                (
                    get_i_name(ch, char_get_carrying(g, i))
                    if readIntro(ch, char_get_carrying(g, i)) == 1
                    else introd_calc(nn(char_get_carrying(g, i)))
                ),
            )
            count = True
        if not char_is_npc(i) and char_get_carried_by(g, i) and char_get_carried_by(g, i) != ch:
            send_to_char(
                g,
                ch,
                ", is being carried by {}",
                (
                    get_i_name(ch, char_get_carried_by(g, i))
                    if readIntro(ch, char_get_carried_by(g, i)) == 1
                    else introd_calc(nn(char_get_carried_by(g, i)))
                ),
            )
            count = True
        if not char_is_npc(i) and char_get_grappling(g, i) and char_get_grappling(g, i) == ch:
            send_to_char(g, ch, ", is grappling with YOU")
            count = True
        if not char_is_npc(i) and char_get_absorbing(g, i) and char_get_absorbing(g, i) == ch:
            send_to_char(g, ch, ", is absorbing from YOU")
            count = True
        if not char_is_npc(i) and char_get_absorbing(g, ch) and char_get_absorbing(g, ch) == i:
            send_to_char(g, ch, ", is being absorbed from by YOU")
            count = True
        if not char_is_npc(i) and char_get_grappling(g, ch) and char_get_grappling(g, ch) == i:
            send_to_char(g, ch, ", is being grappled with by YOU")
            count = True
        if not char_is_npc(i) and char_get_carrying(g, ch) and char_get_carrying(g, ch) == i:
            send_to_char(g, ch, ", is being carried by you")
            count = True
        if not char_is_npc(ch) and not char_is_npc(i) and char_get_fighting(g, i):
            if not char_plr_flagged(i, player_flag.spar) or (
                char_plr_flagged(i, player_flag.spar)
                and (
                    not char_plr_flagged(nn(char_get_fighting(g, i)), player_flag.spar)
                    or char_is_npc(nn(char_get_fighting(g, i)))
                )
            ):
                send_to_char(g, ch, ", is here fighting ")
            if char_plr_flagged(i, player_flag.spar) and char_plr_flagged(
                nn(char_get_fighting(g, i)), player_flag.spar
            ):
                send_to_char(g, ch, ", is here sparring ")
            if char_get_fighting(g, i) == ch:
                send_to_char(g, ch, "@rYOU@w")
                count = True
            else:
                if char_get_in_room(i) == char_get_in_room(nn(char_get_fighting(g, i))):
                    send_to_char(
                        g,
                        ch,
                        "{}",
                        (
                            char_get_name(nn(char_get_fighting(g, i)))
                            if char_get_admlevel(ch)
                            else (
                                get_i_name(ch, char_get_fighting(g, i))
                                if readIntro(ch, char_get_fighting(g, i)) == 1
                                else juggleRaceName(nn(char_get_fighting(g, i)), False)
                            )
                        ),
                    )
                    count = True
                else:
                    send_to_char(g, ch, "someone who has already left!")
    if char_get_sits(g, i):
        chair = char_get_sits(g, i)
        if char_plr_flagged(i, player_flag.healt):
            send_to_char(g, ch, "@w is floating inside a healing tank.")
        elif count:
            send_to_char(
                g, ch, ",@w and{} on {}.", positions[char_get_position(i)], obj_get_short_description(nn(chair))
            )
        elif not count:
            send_to_char(g, ch, "@w{} on {}.", positions[char_get_position(i)], obj_get_short_description(nn(chair)))
    elif (
        not char_plr_flagged(i, player_flag.piloting)
        and not char_get_sits(g, i)
        and (not char_is_npc(i) or not char_get_fighting(g, i))
    ):
        if count:
            send_to_char(g, ch, "@w, and{}.", positions[char_get_position(i)])
        if not count:
            send_to_char(g, ch, "@w{}.", positions[char_get_position(i)])
    elif char_plr_flagged(i, player_flag.piloting):
        send_to_char(g, ch, "@w, is sitting in the pilot's chair.\r\n")
    else:
        if char_get_fighting(g, i) and not char_is_npc(ch) and not char_is_npc(i):
            if not char_plr_flagged(i, player_flag.spar):
                send_to_char(g, ch, ", is here fighting ")
            if char_plr_flagged(i, player_flag.spar):
                send_to_char(g, ch, ", is here sparring ")
            if char_get_fighting(g, i) == ch:
                send_to_char(g, ch, "@rYOU@w!")
            else:
                if char_get_in_room(i) == char_get_in_room(nn(char_get_fighting(g, i))):
                    send_to_char(
                        g,
                        ch,
                        "{}!",
                        (
                            char_get_name(nn(char_get_fighting(g, i)))
                            if char_get_admlevel(ch)
                            else (
                                get_i_name(ch, char_get_fighting(g, i))
                                if readIntro(ch, char_get_fighting(g, i)) == 1
                                else juggleRaceName(nn(char_get_fighting(g, i)), False)
                            )
                        ),
                    )
                else:
                    send_to_char(g, ch, "someone who has already left!")
        elif not char_is_npc(i):
            send_to_char(g, ch, " is here struggling with thin air.")
    if char_aff_flagged(ch, aff_flag.detect_align):
        if char_is_evil(i):
            send_to_char(g, ch, " (@rRed@[3] Aura)")
        elif char_is_good(i):
            send_to_char(g, ch, " (@bBlue@[3] Aura)")
    if not char_is_npc(i) and char_prf_flagged(g, i, pref_flag.afk):
        send_to_char(g, ch, " @D(@RAFK@D)")
    elif not char_is_npc(i) and char_get_timer(i) > 3:
        send_to_char(g, ch, " @D(@RIDLE@D)")
    send_to_char(g, ch, "@n\r\n")
    if opt_gt(char_get_listenroom(i), room_vnum(0)):
        eaves = str_format("@w...$e is spying on everything to the @c{}@w.", dirs[char_get_eavesdir(i)])
        act(g, eaves, True, i, None, ch, act_target(act_to.vict))
    if not char_is_npc(i):
        if char_plr_flagged(i, player_flag.fishing):
            act(g, "@w...$e is @Cfishing@w.@n", True, i, None, ch, act_target(act_to.vict))
    if char_plr_flagged(i, player_flag.auralight):
        bloom = str_format("...is surrounded by a bright {} aura.@n", aura_types[char_get_aura(i)])
        act(g, bloom, True, i, None, ch, act_target(act_to.vict))
    if char_aff_flagged(i, aff_flag.sanctuary) and not char_get_skill(i, SKILL_AQUA_BARRIER):
        act(g, "@w...$e has a @bbarrier@w around $s body!", True, i, None, ch, act_target(act_to.vict))
    if char_aff_flagged(i, aff_flag.fireshield):
        act(g, "@w...$e has @rf@Rl@Ya@rm@Re@Ys@w around $s body!", False, i, None, ch, act_target(act_to.vict))
    if char_aff_flagged(i, aff_flag.healglow):
        act(g, "@w...$e has a serene @Cblue@Y glow@w around $s body.", True, i, None, ch, act_target(act_to.vict))
    if char_aff_flagged(i, aff_flag.earmor):
        act(
            g,
            "@w...$e has ghostly @Ggreen@w ethereal armor around $s body.",
            True,
            i,
            None,
            ch,
            act_target(act_to.vict),
        )
    if char_aff_flagged(i, aff_flag.sanctuary) and char_get_skill(i, SKILL_AQUA_BARRIER):
        act(
            g,
            "@w...$e has a @bbarrier@w of @cwater@w and @CKi@w around $s body!",
            True,
            i,
            None,
            ch,
            act_target(act_to.vict),
        )
    if char_aff_flagged(i, aff_flag.flying) and char_get_altitude(i) == 1:
        act(g, "@w...$e is in the air!", True, i, None, ch, act_target(act_to.vict))
    if char_aff_flagged(i, aff_flag.flying) and char_get_altitude(i) == 2:
        act(g, "@w...$e is high in the air!", True, i, None, ch, act_target(act_to.vict))
    if char_get_kaioken(i) > 0:
        act(g, "@w...@r$e has a red aura around $s body!", True, i, None, ch, act_target(act_to.vict))
    if not char_is_npc(i) and char_plr_flagged(i, player_flag.spiral):
        act(g, "@w...$e is spinning in a vortex!", False, i, None, ch, act_target(act_to.vict))
    if char_is_transformed(i) and not char_is_android(i) and not char_is_saiyan(i) and not char_is_halfbreed(i):
        act(g, "@w...$e has energy crackling around $s body!", True, i, None, ch, act_target(act_to.vict))
    if char_get_charge(i) and not char_is_saiyan(i) and not char_is_halfbreed(i):
        aura = ""
        aura = str_format("@w...$e has a @Ybright@w {} aura around $s body!", aura_types[char_get_aura(i)])
        act(g, aura, True, i, None, ch, act_target(act_to.vict))
    if (
        not char_plr_flagged(i, player_flag.oozaru)
        and char_get_charge(i)
        and char_is_transformed(i)
        and (char_is_saiyan(i) or char_is_halfbreed(i))
    ):
        act(
            g,
            "@w...$e has a @Ybright @Yg@yo@Yl@yd@Ye@yn@w aura around $s body!",
            True,
            i,
            None,
            ch,
            act_target(act_to.vict),
        )
    if (
        not char_plr_flagged(i, player_flag.oozaru)
        and char_get_charge(i)
        and not char_is_transformed(i)
        and (char_is_saiyan(i) or char_is_halfbreed(i))
    ):
        aura = ""
        aura = str_format("@w...$e has a @Ybright@w {} aura around $s body!", aura_types[char_get_aura(i)])
        act(g, aura, True, i, None, ch, act_target(act_to.vict))
    if (
        not char_plr_flagged(i, player_flag.oozaru)
        and not char_get_charge(i)
        and char_is_transformed(i)
        and (char_is_saiyan(i) or char_is_halfbreed(i))
    ):
        act(g, "@w...$e has energy crackling around $s body!", True, i, None, ch, act_target(act_to.vict))
    if char_plr_flagged(i, player_flag.oozaru) and char_get_charge(i) and (char_is_saiyan(i) or char_is_halfbreed(i)):
        act(g, "@w...$e is in the form of a @rgreat ape@w!", True, i, None, ch, act_target(act_to.vict))
    if is_affected(i, aff_flag.kyodaika):
        act(g, "@w...$e has expanded $s body size@w!", True, i, None, ch, act_target(act_to.vict))
    if char_aff_flagged(i, aff_flag.hayasa):
        act(g, "@w...$e has a soft @cblue@w glow around $s body!", False, i, None, ch, act_target(act_to.vict))
    if (
        char_plr_flagged(i, player_flag.oozaru)
        and not char_get_charge(i)
        and (char_is_saiyan(i) or char_is_halfbreed(i))
    ):
        act(g, "@w...$e has energy crackling around $s @rgreat ape@w body!", True, i, None, ch, act_target(act_to.vict))
    if char_get_feature(i):
        woo = str_format("@C{}@n", char_get_feature(i))
        act(g, woo, False, i, None, ch, act_target(act_to.vict))
    if char_get_rdisplay(i):
        if char_get_rdisplay(i) != "Empty":
            rdis = str_format("...{}", char_get_rdisplay(i))
            act(g, rdis, False, i, None, ch, act_target(act_to.vict))


def list_char_to_char(g: GameWorld, list_: id_list, ch: char_data) -> None:
    hidden: list[char_data] = []
    for i in char_list(g, list_):
        if char_aff_flagged(i, aff_flag.hide) and roll_resisted(g, i, SKILL_HIDE, ch, SKILL_SPOT):
            if char_get_skill(i, SKILL_HIDE) and not char_is_npc(ch) and i is not ch:
                improve_skill(g, i, SKILL_HIDE, 1)
            hidden.append(i)

    def is_hidden(x: char_data) -> bool:
        return any(h is x for h in hidden)

    for i in char_list(g, list_):
        # hide npcs whose description starts with a '.' from non-holylighted people - Idea from Elaseth of TBA
        if ch is i or (not char_is_npc(ch) and not char_prf_flagged(g, ch, pref_flag.holylight) and char_is_npc(i)
                       and char_get_ldesc(i).startswith(".")):  # fmt: skip
            continue
        if is_hidden(i):
            continue
        if char_can_see(g, ch, i):
            num = 0
            if g.config_info.play.stack_mobs:
                # How many other occurences of this mob are there?
                def stacks(j: char_data, i: char_data = i) -> bool:
                    return (
                        char_get_nr(i) == char_get_nr(j)
                        and char_get_position(i) == char_get_position(j)
                        and char_get_affected_by(i) == char_get_affected_by(j)
                        and (char_get_fighting(g, i) is None and char_get_fighting(g, j) is None)
                        and (getCurPL(g, i) == getEffMaxPL(g, i) and getCurPL(g, j) == getEffMaxPL(g, j))
                        and char_get_name(i) == char_get_name(j)
                        and not is_hidden(j)
                    )

                # an earlier occurrence has already been shown, with the count
                if next((j for j in char_list(g, list_) if j is i or stacks(j)), None) is not i:
                    continue
                for j in char_list_from(g, list_, i):
                    if stacks(j):
                        num += 1
            # Now show this mob's name and other stuff
            send_to_char(g, ch, "@w")
            if num > 1:
                send_to_char(g, ch, "@D(@Rx@Y{:>2d}@D)@n ", num)
            _list_one_char(g, i, ch)
            send_to_char(g, ch, "@n")
        elif (
            room_is_dark(g, char_get_in_room(ch))
            and not char_can_see_in_dark(g, ch)
            and char_aff_flagged(i, aff_flag.infravision)
        ):
            send_to_char(g, ch, "@wYou see a pair of glowing red eyes looking your way.@n\r\n")
