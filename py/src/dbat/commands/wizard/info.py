"""The god commands that inspect the world, as libs/dbat/src/commands/wizard/info.cpp: finddoor, vnum, stat, varstat,
vstat, date, last, show, plist, zcheck, checkload, findkey, spells and audit."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable

from dbat.commands.act_item import check_insidebag
from dbat.commands.cmdargs import find_char, find_player, reject
from dbat.commands.command import ported
from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_GOD,
    ADMLVL_GRGOD,
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    AEDIT_PERMISSION,
    APPLY_DAMAGE,
    APPLY_FEAT,
    APPLY_SKILL,
    C_BRI,
    C_NRM,
    CON_PLAYING,
    DRUNK,
    HEDIT_PERMISSION,
    HUNGER,
    ITEM_ARMOR,
    ITEM_CONTAINER,
    ITEM_DRINKCON,
    ITEM_FOOD,
    ITEM_FOUNTAIN,
    ITEM_KEY,
    ITEM_LIGHT,
    ITEM_MONEY,
    ITEM_NOTE,
    ITEM_POTION,
    ITEM_SCROLL,
    ITEM_STAFF,
    ITEM_TRAP,
    ITEM_WAND,
    ITEM_WEAPON,
    MAX_OBJ_AFFECT,
    MAX_SPELLS,
    MOB_TRIGGER,
    NUM_ATTACK_TYPES,
    NUM_OF_DIRS,
    NUM_WEARS,
    OBJ_TRIGGER,
    ROOM_ID_BASE,
    SCMD_DATE,
    THIRST,
    UID_CHAR,
    VAL_ALL_HEALTH,
    VAL_ALL_MAXHEALTH,
    VAL_ARMOR_APPLYAC,
    VAL_ARMOR_CHECK,
    VAL_ARMOR_MAXDEXMOD,
    VAL_ARMOR_SKILL,
    VAL_ARMOR_SPELLFAIL,
    VAL_CONTAINER_CAPACITY,
    VAL_CONTAINER_CORPSE,
    VAL_CONTAINER_KEY,
    VAL_DRINKCON_CAPACITY,
    VAL_DRINKCON_HOWFULL,
    VAL_DRINKCON_LIQUID,
    VAL_DRINKCON_POISON,
    VAL_FOOD_FOODVAL,
    VAL_FOOD_POISON,
    VAL_LIGHT_HOURS,
    VAL_MONEY_SIZE,
    VAL_NOTE_LANGUAGE,
    VAL_POTION_LEVEL,
    VAL_POTION_SPELL1,
    VAL_POTION_SPELL2,
    VAL_POTION_SPELL3,
    VAL_SCROLL_LEVEL,
    VAL_SCROLL_SPELL1,
    VAL_STAFF_CHARGES,
    VAL_STAFF_LEVEL,
    VAL_STAFF_MAXCHARGES,
    VAL_STAFF_SPELL,
    VAL_TRAP_HITPOINTS,
    VAL_TRAP_SPELL,
    VAL_WEAPON_DAMDICE,
    VAL_WEAPON_DAMSIZE,
    VAL_WEAPON_DAMTYPE,
    VAL_WEAPON_SKILL,
    WLD_TRIGGER,
    abbr_dirs,
    admin_level_names,
    aff_flag,
    apply_types,
    armor_type,
    connected_types,
    crit_type,
    dirs,
    drinks,
    equipment_types,
    find_flag,
    genders,
    item_types,
    material_names,
    mob_flag,
    pindex_flag,
    position_types,
    room_flag,
    sector_types,
    size_names,
    unused_spellname,
    weapon_type,
    wear_flag,
)
from dbat.db.house import hcontrol_list_houses
from dbat.db.objsave import Crash_listrent
from dbat.db.players.index import player_name_or
from dbat.db.players.pfile import load_char
from dbat.dg import dg_find
from dbat.dg.dg_scripts import find_trigger
from dbat.dg.dg_wizcmd import do_sstat_character, do_sstat_object, do_sstat_room, find_uid_name
from dbat.entities.accessors import (
    char_affects,
    char_by_id,
    char_get_admlevel,
    char_get_aff_abils_cha,
    char_get_aff_abils_con,
    char_get_aff_abils_dex,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_aff_abils_wis,
    char_get_affected_by,
    char_get_alias,
    char_get_alignment,
    char_get_armor,
    char_get_bank_gold,
    char_get_bonuses,
    char_get_carry_weight,
    char_get_class_level,
    char_get_conditions,
    char_get_dcount,
    char_get_ddesc,
    char_get_desc,
    char_get_droom,
    char_get_equipment,
    char_get_exp,
    char_get_fighting,
    char_get_followers,
    char_get_gold,
    char_get_hometown,
    char_get_id,
    char_get_idnum,
    char_get_in_room,
    char_get_inventory,
    char_get_lastpl,
    char_get_ldesc,
    char_get_level_adj,
    char_get_lifeperc,
    char_get_load_room,
    char_get_loguser,
    char_get_master,
    char_get_master_id,
    char_get_memory,
    char_get_mob_flags,
    char_get_mob_specials_damnodice,
    char_get_mob_specials_damsizedice,
    char_get_mob_specials_default_pos,
    char_get_nr,
    char_get_olc_zone,
    char_get_position,
    char_get_proto_script,
    char_get_race_level,
    char_get_raw_title,
    char_get_sdesc,
    char_get_sex,
    char_get_sits,
    char_get_time_created,
    char_get_time_logon,
    char_get_time_played,
    char_get_timer,
    exit_description,
    exit_keyword,
    getBaseKI,
    getBasePL,
    getBaseST,
    obj_by_id,
    obj_get_action_description,
    obj_get_generation,
    obj_get_healcharge,
    obj_get_item_number,
    obj_get_lload,
    obj_get_proto_script,
    obj_get_room_loaded,
    obj_get_short_description,
    obj_get_sitting,
    obj_get_unique_id,
    obj_get_value,
)
from dbat.entities.assemblies import assemblyListToChar
from dbat.entities.character_utils import (
    age,
    char_aff_flagged,
    char_can_see,
    char_can_see_obj,
    char_class_abbr,
    char_get_equipment_array,
    char_get_exit,
    char_get_level,
    char_get_mob_vnum,
    char_get_name,
    char_get_player_flags,
    char_get_pref,
    char_get_user,
    char_is_mob,
    char_is_npc,
    char_mob_flagged,
    char_pers,
    char_race_abbr,
    char_sensei_name,
    char_true_race_name,
    find_zone,
    getCurKI,
    getCurLF,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxKI,
    getMaxLF,
    getMaxST,
    mob_index_of,
    mob_proto_of,
    send_to_char,
)
from dbat.entities.characters import clear_char, read_mobile, vnum_mobile
from dbat.entities.extract import extract_char, extract_char_final, extract_obj, free_char
from dbat.entities.game_world import game_now
from dbat.entities.iterate import (
    char_followers,
    char_inventory,
    each_char,
    each_desc,
    each_obj,
    obj_contents,
    room_contents,
    room_people,
)
from dbat.entities.object_utils import obj_container_flags, obj_get_spec, obj_wear_flagged
from dbat.entities.objects import (
    obj_get_vnum,
    obj_index_of,
    obj_proto_of,
    read_object,
    sprintuniques,
    vnum_armortype,
    vnum_material,
    vnum_object,
    vnum_weapontype,
)
from dbat.entities.relocate import char_to_room
from dbat.entities.room_utils import (
    room_contents_slot,
    room_flagged,
    room_get_dir_option,
    room_get_name,
    room_get_zone,
    room_of,
)
from dbat.entities.world_audit import world_audit
from dbat.flag_set import flag_count, flag_mask_names, flag_name, flag_names
from dbat.io.reader import scan_ints, scan_range
from dbat.name_table import type_name
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.oasis_list import print_zone
from dbat.structs import (
    GameWorld,
    char_data,
    extra_descr_data,
    id_list,
    mob_vnum,
    obj_data,
    obj_vnum,
    player_special_data,
    room_data,
    room_vnum,
    trig_vnum,
    zone_data,
    zone_vnum,
)
from dbat.systems.class_ import ability_mod_value, class_desc_str
from dbat.systems.guild import count_guilds, show_guild
from dbat.systems.search import (
    generic_find,
    get_char_vis,
    get_char_world_vis,
    get_number,
    get_obj_in_equip_vis,
    get_obj_in_list_vis,
    get_obj_vis,
    get_player_vis,
    search_target,
)
from dbat.systems.shop import count_shops, show_shops
from dbat.systems.spell_parser import skill_name
from dbat.systems.time import real_time_passed
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.cfloat import float32
from dbat.util.cint import cdiv, cmod, int32, nn
from dbat.util.ctype import is_digit, lower
from dbat.util.formatting import printf_digits, printf_width, str_format
from dbat.util.screen import CCCYN, CCNRM, CCYEL
from dbat.util.stringutils import (
    CAP,
    add_commas,
    asctime_text,
    count_color_chars,
    is_abbrev,
    is_number,
    parse_int,
    search_block,
    str_eq_nocase,
    until_nul,
)
from dbat.vnum import raw_or_none, vnum_range

_TRAIT_NAMES = (
    "Thrifty", "Prodigy", "Quick Study", "Die Hard", "Brawler", "Destroyer", "Hard Worker", "Healer", "Loyal", "Brawny",
    "Scholarly", "Sage", "Agile", "Quick", "Sturdy", "Thick Skin", "Recipe Int", "Fireproof", "Powerhitter", "Healthy",
    "Insomniac", "Evasive", "The Wall", "Accurate", "Energy Leech", "Good Memory", "Soft Touch", "Late Sleeper",
    "Impulse Shop", "Sickly", "Punching Bag", "Pushover", "Poor Depth Perception", "Thin Skin", "Fireprone",
    "Energy Intollerant", "Coward", "Arrogant", "Unfocused", "Slacker", "Slow Learner", "Masochistic", "Mute", "Wimp",
    "Dull", "Foolish", "Clumsy", "Slow", "Frail", "Sadistic", "Loner", "Bad Memory",
)  # fmt: skip
"""trait_name() (net/chargen.cpp): the traits' names, in the bonuses' order. Chargen comes with the menus (P6)."""


def _yesno(a: int) -> str:
    return "YES" if a else "NO"


def _next_char_in_room(g: GameWorld, room: room_data, k: char_data) -> bool:
    """Whether someone follows k among the people in its room, as char_next_in_room() finds them."""
    nxt = room.people.after(k.id)
    return nxt != 0 and char_by_id(g, nxt) is not None


def _next_obj_in(g: GameWorld, lst: id_list, j: obj_data) -> bool:
    """Whether something follows j in the list it's in, as obj_next_in_list() finds it."""
    nxt = lst.after(j.id)
    return nxt != 0 and obj_by_id(g, nxt) is not None


@ported("do_finddoor")
def do_finddoor(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """finds the door(s) that a key goes to"""
    num = 0
    vnum: obj_vnum | None = None
    obj: obj_data | None = None

    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "Format: finddoor <obj/vnum>\r\n")
    elif is_number(arg):
        vnum = obj_vnum(parse_int(arg))
        if obj_proto_of(g, vnum) is None:
            send_to_char(g, ch, "There is no object with that vnum.\r\n")
            return
        obj = obj_proto_of(g, vnum)
    else:
        _, _, obj = generic_find(
            g, arg, find_flag.obj_inv | find_flag.obj_room | find_flag.obj_world | find_flag.obj_equip, ch
        )
        if obj is None:
            send_to_char(g, ch, "What key do you want to find a door for?\r\n")
        else:
            vnum = obj_get_vnum(g, obj)
    if vnum is not None:
        assert obj is not None
        buf = str_format("Doors unlocked by key [{:d}] {} are:\r\n", vnum.value, obj_get_short_description(obj))
        for i in g.rooms.vnums():
            for d in range(NUM_OF_DIRS):
                ex = room_get_dir_option(g, i, d)
                if ex is not None and ex.key != obj_vnum(0) and ex.key == vnum:  # a key of 0 is passed over
                    num += 1
                    buf += str_format("[{:>3d}] Room {:d}, {} ({})\r\n", num, i.value, dirs[d], exit_keyword(ex))
        if num > 0:
            send_to_char(g, ch, buf)
        else:
            send_to_char(
                g, ch, "No doors were found for key [{:d}] {}.\r\n", vnum.value, obj_get_short_description(obj)
            )


# What vnum lists, by the word for it: every kind the word abbreviates is listed
_VNUM_KINDS: tuple[tuple[str, Callable[[GameWorld, str, char_data], int], str], ...] = (
    ("mob", vnum_mobile, "No mobiles by that name.\r\n"),
    ("obj", vnum_object, "No objects by that name.\r\n"),
    ("mat", vnum_material, "No materials by that name.\r\n"),
    ("wtype", vnum_weapontype, "No weapon types by that name.\r\n"),
    ("atype", vnum_armortype, "No armor types by that name.\r\n"),
)


@ported("do_vnum")
def do_vnum(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    kind, rest = take_word(argument)
    name = skip_spaces(rest)

    named = [k for k in _VNUM_KINDS if is_abbrev(kind, k[0])]
    if not kind or not name or not named:
        send_to_char(g, ch, "Usage: vnum { atype | material | mob | obj | wtype } <name>\r\n")
        return
    for _, list_, none in named:
        if not list_(g, name, ch):
            send_to_char(g, ch, none)


def _trigger_target(arg1: int) -> str:
    return (
        "mobile"
        if arg1 == MOB_TRIGGER
        else ("object" if arg1 == OBJ_TRIGGER else ("room" if arg1 == WLD_TRIGGER else "????"))
    )


def _list_zone_commands_room(g: GameWorld, ch: char_data, rvnum: room_vnum) -> None:
    zrnum = find_zone_by_thing(g, rvnum)
    rrnum: room_vnum | None = rvnum
    cmd_room: room_vnum | None = None
    count = 0

    if zrnum is None or room_of(g, rrnum) is None:
        send_to_char(g, ch, "No zone information available.\r\n")
        return

    send_to_char(g, ch, "Zone commands in this room:@y\r\n")
    subcmd = 0
    while chr((z := zrnum.cmd[subcmd]).command.code) != "S":
        c = chr(z.command.code)
        if c in ("M", "O", "T", "V"):
            cmd_room = room_vnum(z.arg3)
        elif c in ("D", "R"):
            cmd_room = room_vnum(z.arg1)
        if cmd_room == rrnum:
            count += 1
            then = " then " if z.if_flag else ""
            # start listing
            if c == "M":
                send_to_char(g, ch, "{}Load {}@y [@c{:d}@y], MaxMud : {:d}, MaxR : {:d}, Chance : {:d}\r\n",
                             then, char_get_sdesc(nn(mob_proto_of(g, mob_vnum(z.arg1)))),
                             nn(mob_index_of(g, mob_vnum(z.arg1))).vnum.value, z.arg2, z.arg4, z.arg5)  # fmt: skip
            elif c == "G":
                send_to_char(g, ch, "{}Give it {}@y [@c{:d}@y], Max : {:d}, Chance : {:d}\r\n",
                             then, obj_get_short_description(nn(obj_proto_of(g, obj_vnum(z.arg1)))),
                             nn(obj_index_of(g, obj_vnum(z.arg1))).vnum.value, z.arg2, z.arg5)  # fmt: skip
            elif c == "O":
                send_to_char(g, ch, "{}Load {}@y [@c{:d}@y], Max : {:d}, MaxR : {:d}, Chance : {:d}\r\n",
                             then, obj_get_short_description(nn(obj_proto_of(g, obj_vnum(z.arg1)))),
                             nn(obj_index_of(g, obj_vnum(z.arg1))).vnum.value, z.arg2, z.arg4, z.arg5)  # fmt: skip
            elif c == "E":
                send_to_char(g, ch, "{}Equip with {}@y [@c{:d}@y], {}, Max : {:d}, Chance : {:d}\r\n",
                             then, obj_get_short_description(nn(obj_proto_of(g, obj_vnum(z.arg1)))),
                             nn(obj_index_of(g, obj_vnum(z.arg1))).vnum.value, equipment_types[z.arg3], z.arg2, z.arg5)  # fmt: skip
            elif c == "P":
                send_to_char(g, ch, "{}Put {}@y [@c{:d}@y] in {}@y [@c{:d}@y], Max : {:d}, Chance : {:d}\r\n",
                             then, obj_get_short_description(nn(obj_proto_of(g, obj_vnum(z.arg1)))),
                             nn(obj_index_of(g, obj_vnum(z.arg1))).vnum.value,
                             obj_get_short_description(nn(obj_proto_of(g, obj_vnum(z.arg3)))),
                             nn(obj_index_of(g, obj_vnum(z.arg3))).vnum.value, z.arg2, z.arg5)  # fmt: skip
            elif c == "R":
                send_to_char(g, ch, "{}Remove {}@y [@c{:d}@y] from room.\r\n",
                             then, obj_get_short_description(nn(obj_proto_of(g, obj_vnum(z.arg2)))),
                             nn(obj_index_of(g, obj_vnum(z.arg2))).vnum.value)  # fmt: skip
            elif c == "D":
                send_to_char(g, ch, "{}Set door {} as {}.\r\n", then, dirs[z.arg2],
                             ("closed" if z.arg3 == 1 else "locked") if z.arg3 else "open")  # fmt: skip
            elif c == "T":
                send_to_char(g, ch, "{}Attach trigger @c{}@y [@c{:d}@y] to {}\r\n",
                             then, nn(nn(find_trigger(g, trig_vnum(z.arg2))).proto).name, z.arg2, _trigger_target(z.arg1))  # fmt: skip
            elif c == "V":
                send_to_char(g, ch, "{}Assign global {}:{:d} to {} = {}\r\n",
                             then, z.sarg1, z.arg2, _trigger_target(z.arg1), z.sarg2)  # fmt: skip
            else:
                send_to_char(g, ch, "<Unknown Command>\r\n")
        subcmd += 1
    send_to_char(g, ch, "@n")
    if not count:
        send_to_char(g, ch, "None!\r\n")


def _do_stat_room(g: GameWorld, ch: char_data) -> None:
    rm = nn(room_of(g, char_get_in_room(ch)))

    send_to_char(g, ch, "Room name: @c{}@n\r\n", rm.name)

    buf2 = type_name(sector_types, rm.sector_type)
    send_to_char(g, ch, "Zone: [{:>3d}], VNum: [@g{:>5d}@n], RNum: [{:>5d}], IDNum: [{:>5d}], Type: {}\r\n",
                 nn(rm.zone).number.value, rm.number.value, raw_or_none(char_get_in_room(ch)),
                 rm.number.value + ROOM_ID_BASE, buf2)  # fmt: skip

    buf2 = flag_names(rm.room_flags)
    send_to_char(g, ch, "Room Damage: {:d}, Room Effect: {:d}\r\n", rm.dmg, rm.geffect)
    send_to_char(g, ch, "SpecProc: {}, Flags: {}\r\n", "None" if rm.func is None else "Exists", buf2)

    send_to_char(g, ch, "Description:\r\n{}", (rm.description or "  None.\r\n"))

    if rm.ex_description:
        send_to_char(g, ch, "Extra descs:")
        for desc in rm.ex_description:
            send_to_char(g, ch, " [@c{}@n]", desc.keyword)
        send_to_char(g, ch, "\r\n")

    send_to_char(g, ch, "Chars present:")
    column = 14  # ^^^ strlen ^^^
    found = 0
    for k in room_people(g, rm):
        if not char_can_see(g, ch, k):
            continue

        column += send_to_char(g, ch, "{} @y{}@n({})", "," if found else "", char_get_name(k),
                               "PC" if not char_is_npc(k) else ("NPC" if not char_is_mob(g, k) else "MOB"))  # fmt: skip
        found += 1
        if column >= 62:
            send_to_char(g, ch, "{}\r\n", "," if _next_char_in_room(g, rm, k) else "")
            found = 0
            column = 0

    if rm.contents:
        send_to_char(g, ch, "Contents:@g")
        column = 9  # ^^^ strlen ^^^

        found = 0
        for j in room_contents(g, rm):
            if not char_can_see_obj(g, ch, j):
                continue

            column += send_to_char(g, ch, "{} {}", "," if found else "", obj_get_short_description(j))
            found += 1
            if column >= 62:
                send_to_char(g, ch, "{}\r\n", "," if _next_obj_in(g, rm.contents, j) else "")
                found = 0
                column = 0
        send_to_char(g, ch, "@n")

    for i in range(NUM_OF_DIRS):
        ex = rm.dir_option[i]
        if ex is None:
            continue

        buf1 = " @cNONE@n" if ex.to_room is None else str_format("@c{:>5d}@n", raw_or_none(ex.to_room))

        buf2 = flag_mask_names(ex.exit_info)

        send_to_char(g, ch, "Exit @c{:<5}@n:  To: [{}], Key: [{:>5d}], Keywrd: {}, Type: {}\r\n  DC Lock: [{:>2d}], DC Hide: [{:>2d}], DC Skill: [{:>4}], DC Move: [{:>2d}]\r\n{}",
                     dirs[i], buf1, raw_or_none(ex.key), (exit_keyword(ex) or "None"), buf2,
                     ex.dclock, ex.dchide, "None" if ex.dcskill == 0 else g.spell_info[ex.dcskill].name, ex.dcmove,
                     (exit_description(ex) or "  No exit description.\r\n"))  # fmt: skip

    # check the room for a script
    do_sstat_room(g, ch, rm)

    _list_zone_commands_room(g, ch, rm.number)


def _do_stat_object(g: GameWorld, ch: char_data, j: obj_data) -> None:
    vnum = raw_or_none(obj_get_vnum(g, j))  # printed: -1 for one with no prototype
    if obj_get_lload(j) > 0:
        send_to_char(g, ch, "LOADED DROPPED: [{}]\r\n", asctime_text(obj_get_lload(j)))
    if obj_get_vnum(g, j) == obj_vnum(65):
        send_to_char(g, ch, "Healing Tank Charge Level: [{:d}]\r\n", obj_get_healcharge(j))
    send_to_char(g, ch, "Name: '{}', Keywords: {}, Size: {}\r\n",
                 (obj_get_short_description(j) or "<None>"), j.name, size_names[j.size])  # fmt: skip

    buf = type_name(item_types, j.type_flag)
    send_to_char(g, ch, "VNum: [@g{:>5d}@n], RNum: [{:>5d}], Idnum: [{:>5d}], Type: {}, SpecProc: {}\r\n",
                 vnum, raw_or_none(obj_get_item_number(j)), j.id, buf, "Exists" if obj_get_spec(g, j) else "None")  # fmt: skip

    generation = obj_get_generation(j)
    send_to_char(
        g, ch, "Generation time: @g{}@nUnique ID: @g{:d}@n\r\n", asctime_text(generation) + "\n", obj_get_unique_id(j)
    )

    send_to_char(g, ch, "Object Hit Points: [ @g{:>3d}@n/@g{:>3d}@n]\r\n",
                 obj_get_value(j, VAL_ALL_HEALTH), obj_get_value(j, VAL_ALL_MAXHEALTH))  # fmt: skip

    send_to_char(g, ch, "Object loaded in room: @y{:d}@n\r\n", raw_or_none(obj_get_room_loaded(j)))

    send_to_char(g, ch, "Object Material: @y{}@n\r\n", material_names[obj_get_value(j, 7)])

    sitter = obj_get_sitting(g, j)
    if sitter is not None:
        send_to_char(g, ch, "HOLDING: {}\r\n", char_get_name(sitter))

    if j.ex_description:
        send_to_char(g, ch, "Extra descs:")
        for desc in j.ex_description:
            send_to_char(g, ch, " [@g{}@n]", desc.keyword)
        send_to_char(g, ch, "\r\n")

    buf = flag_names(j.wear_flags)
    send_to_char(g, ch, "Can be worn on: {}\r\n", buf)

    buf = flag_names(j.bitvector)
    send_to_char(g, ch, "Set char bits : {}\r\n", buf)

    buf = flag_names(j.extra_flags)
    send_to_char(g, ch, "Extra flags   : {}\r\n", buf)

    send_to_char(g, ch, "Weight: {:d}, Value: {:d}, Cost/day: {:d}, Timer: {:d}, Min Level: {:d}\r\n",
                 j.weight, j.cost, j.cost_per_day, j.timer, j.level)  # fmt: skip

    send_to_char(g, ch, "In room: {:d} ({}), ", raw_or_none(j.in_room),
                 "Nowhere" if j.in_room is None else room_get_name(g, j.in_room))  # fmt: skip

    # NOTE: In order to make it this far, we must already be able to see the character holding the object. Therefore,
    # we do not need CAN_SEE().
    send_to_char(g, ch, "In object: {}, ", obj_get_short_description(j.in_obj) if j.in_obj is not None else "None")
    send_to_char(g, ch, "Carried by: {}, ", char_get_name(j.carried_by) if j.carried_by is not None else "Nobody")
    send_to_char(g, ch, "Worn by: {}\r\n", char_get_name(j.worn_by) if j.worn_by is not None else "Nobody")

    t = j.type_flag
    if t == ITEM_LIGHT:
        if obj_get_value(j, VAL_LIGHT_HOURS) == -1:
            send_to_char(g, ch, "Hours left: Infinite\r\n")
        else:
            send_to_char(g, ch, "Hours left: [{:d}]\r\n", obj_get_value(j, VAL_LIGHT_HOURS))
    elif t == ITEM_SCROLL:
        send_to_char(g, ch, "Spell: (Level {:d}) {}\r\n", obj_get_value(j, VAL_SCROLL_LEVEL),
                     skill_name(g, obj_get_value(j, VAL_SCROLL_SPELL1)))  # fmt: skip
    elif t == ITEM_POTION:
        send_to_char(g, ch, "Spells: (Level {:d}) {}, {}, {}\r\n", obj_get_value(j, VAL_POTION_LEVEL),
                     skill_name(g, obj_get_value(j, VAL_POTION_SPELL1)),
                     skill_name(g, obj_get_value(j, VAL_POTION_SPELL2)),
                     skill_name(g, obj_get_value(j, VAL_POTION_SPELL3)))  # fmt: skip
    elif t in (ITEM_WAND, ITEM_STAFF):
        send_to_char(g, ch, "Spell: {} at level {:d}, {:d} (of {:d}) charges remaining\r\n",
                     skill_name(g, obj_get_value(j, VAL_STAFF_SPELL)), obj_get_value(j, VAL_STAFF_LEVEL),
                     obj_get_value(j, VAL_STAFF_CHARGES), obj_get_value(j, VAL_STAFF_MAXCHARGES))  # fmt: skip
    elif t == ITEM_WEAPON:
        send_to_char(g, ch, "Weapon Type: {}, Todam: {:d}d{:d}, Message type: {:d}\r\n",
                     weapon_type[obj_get_value(j, VAL_WEAPON_SKILL)], obj_get_value(j, VAL_WEAPON_DAMDICE),
                     obj_get_value(j, VAL_WEAPON_DAMSIZE), obj_get_value(j, VAL_WEAPON_DAMTYPE))  # fmt: skip
        send_to_char(
            g,
            ch,
            "Average damage per round {:.1f}\r\n",
            ((obj_get_value(j, VAL_WEAPON_DAMSIZE) + 1) / 2.0) * obj_get_value(j, VAL_WEAPON_DAMDICE),
        )
        send_to_char(
            g, ch, "Crit type: {}, Crit range: {:d}-20\r\n", crit_type[obj_get_value(j, 6)], 20 - obj_get_value(j, 8)
        )
    elif t == ITEM_ARMOR:
        send_to_char(
            g,
            ch,
            "Armor Type: {}, AC-apply: [{:d}]\r\n",
            armor_type[obj_get_value(j, VAL_ARMOR_SKILL)],
            obj_get_value(j, VAL_ARMOR_APPLYAC),
        )
        send_to_char(g, ch, "Max dex bonus: {:d}, Armor penalty: {:d}, Spell failure: {:d}\r\n",
                     obj_get_value(j, VAL_ARMOR_MAXDEXMOD), obj_get_value(j, VAL_ARMOR_CHECK), obj_get_value(j, VAL_ARMOR_SPELLFAIL))  # fmt: skip
    elif t == ITEM_TRAP:
        send_to_char(
            g,
            ch,
            "Spell: {:d}, - Hitpoints: {:d}\r\n",
            obj_get_value(j, VAL_TRAP_SPELL),
            obj_get_value(j, VAL_TRAP_HITPOINTS),
        )
    elif t == ITEM_CONTAINER:
        buf = flag_mask_names(obj_container_flags(j))
        send_to_char(g, ch, "Weight capacity: {:d}, Lock Type: {}, Key Num: {:d}, Corpse: {}\r\n",
                     obj_get_value(j, VAL_CONTAINER_CAPACITY), buf, obj_get_value(j, VAL_CONTAINER_KEY),
                     _yesno(obj_get_value(j, VAL_CONTAINER_CORPSE)))  # fmt: skip
    elif t in (ITEM_DRINKCON, ITEM_FOUNTAIN):
        buf = type_name(drinks, obj_get_value(j, VAL_DRINKCON_LIQUID))
        send_to_char(g, ch, "Capacity: {:d}, Contains: {:d}, Poisoned: {}, Liquid: {}\r\n",
                     obj_get_value(j, VAL_DRINKCON_CAPACITY), obj_get_value(j, VAL_DRINKCON_HOWFULL),
                     _yesno(obj_get_value(j, VAL_DRINKCON_POISON)), buf)  # fmt: skip
    elif t == ITEM_NOTE:
        send_to_char(g, ch, "Tongue: {:d}\r\n", obj_get_value(j, VAL_NOTE_LANGUAGE))
    elif t == ITEM_KEY:
        pass  # Nothing
    elif t == ITEM_FOOD:
        send_to_char(
            g,
            ch,
            "Makes full: {:d}, Poisoned: {}\r\n",
            obj_get_value(j, VAL_FOOD_FOODVAL),
            _yesno(obj_get_value(j, VAL_FOOD_POISON)),
        )
    elif t == ITEM_MONEY:
        send_to_char(g, ch, "Coins: {:d}\r\n", obj_get_value(j, VAL_MONEY_SIZE))
    else:
        send_to_char(g, ch, "Values 0-12: [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}]\r\n",
                     *(obj_get_value(j, n) for n in range(12)))  # fmt: skip

    # I deleted the "equipment status" code from here because it seemed more or less useless and just takes up
    # valuable screen space.

    if j.contains:
        send_to_char(g, ch, "\r\nContents:@g")
        column = 9  # ^^^ strlen ^^^

        found = 0
        for j2 in obj_contents(g, j):
            column += send_to_char(g, ch, "{} {}", "," if found else "", obj_get_short_description(j2))
            found += 1
            if column >= 62:
                send_to_char(g, ch, "{}\r\n", "," if _next_obj_in(g, j.contains, j2) else "")
                found = 0
                column = 0
        send_to_char(g, ch, "@n")

    found = 0
    send_to_char(g, ch, "Affections:")
    for i in range(MAX_OBJ_AFFECT):
        aff = j.affected[i]
        if aff.modifier:
            buf = type_name(apply_types, aff.location)
            send_to_char(g, ch, "{} {:+d} to {}", "," if found else "", aff.modifier, buf)
            found += 1
            if aff.location == APPLY_FEAT:
                send_to_char(g, ch, " ({})", g.feat_list[aff.specific].name)
            elif aff.location == APPLY_SKILL:
                send_to_char(g, ch, " ({})", g.spell_info[aff.specific].name)
    if not found:
        send_to_char(g, ch, " None")

    send_to_char(g, ch, "\r\n")

    # check the object for a script
    do_sstat_object(g, ch, j)


def _do_stat_character(g: GameWorld, ch: char_data, k: char_data) -> None:
    found = 0

    if char_is_npc(k):
        send_to_char(g, ch, "LOADED AT: [{}]\r\n", asctime_text(char_get_lastpl(k)))
    buf = type_name(genders, char_get_sex(k))
    send_to_char(g, ch, "{} {} '{}'  IDNum: [{:>5d}], In room [{:>5d}], Loadroom : [{:>5d}]\r\n",
                 buf, "PC" if not char_is_npc(k) else ("NPC" if not char_is_mob(g, k) else "MOB"),
                 char_get_name(k), char_get_id(k) if char_is_npc(k) else char_get_idnum(k), raw_or_none(char_get_in_room(k)),
                 raw_or_none(char_get_hometown(k)) if char_is_npc(k) else raw_or_none(char_get_load_room(g, k)))  # fmt: skip

    send_to_char(g, ch, "DROOM: [{:>5d}]\r\n", raw_or_none(char_get_droom(k)))
    if char_is_mob(g, k):
        if char_get_master_id(k) > -1:
            buf = str_format(", Master: {}", player_name_or(g, char_get_master_id(k), ""))  # none: "(null)", once
        else:
            buf = ""
        send_to_char(g, ch, "Keyword: {}, VNum: [{:>5d}], RNum: [{:>5d}]{}\r\n", char_get_alias(k),
                     raw_or_none(char_get_mob_vnum(g, k)), raw_or_none(char_get_nr(k)), buf)  # fmt: skip
    else:
        send_to_char(g, ch, "Title: {}\r\n", (char_get_raw_title(k) or "<None>"))

    send_to_char(g, ch, "L-Des: {}@n", (char_get_ldesc(k) or "<None>\r\n"))
    if g.config_info.advance.allow_multiclass:
        buf = class_desc_str(k, 1, False)
    else:
        buf = str_format("{}", char_sensei_name(k))
    buf2 = str_format("{}", char_true_race_name(k))
    send_to_char(g, ch, "Class: {}, Race: {}, Lev: [@y{:>2d}({:d}HD+{:d}cl+{:d})@n], XP: [@y{:d}@n]\r\n",
                 buf, buf2, char_get_level(k), char_get_race_level(k),
                 char_get_class_level(k), char_get_level_adj(k), char_get_exp(k))  # fmt: skip

    if not char_is_npc(k):
        created = asctime_text(char_get_time_created(k))[:10]
        logon = asctime_text(char_get_time_logon(k))[:10]

        send_to_char(g, ch, "Created: [{}], Last Logon: [{}], Played [{:d}h {:d}m], Age [{:d}]\r\n",
                     created, logon, cdiv(int32(char_get_time_played(k)), 3600),
                     int32(cdiv(cmod(char_get_time_played(k), 3600), 60)), age(g, k).year)  # fmt: skip

        if char_get_desc(k) is not None:
            send_to_char(g, ch, "@YOwned by User@D: [@C{}@D]@n\r\n", char_get_user(k))
        else:
            send_to_char(g, ch, "@YOwned by User@D: [@C{}@D]@n\r\n", char_get_loguser(k))
        if not char_is_npc(k):
            send_to_char(g, ch, "@RCharacter Deaths@D: @r{:d}@n\r\n", char_get_dcount(k))

        send_to_char(
            g, ch, "Hometown: [{:d}], Align: [{:>4d}]", raw_or_none(char_get_hometown(k)), char_get_alignment(k)
        )

        # Display OLC zone for immorts
        if char_get_admlevel(k) >= ADMLVL_BUILDER:
            olc_zone = char_get_olc_zone(g, k)
            if olc_zone == AEDIT_PERMISSION:
                send_to_char(g, ch, ", OLC[@cActions@n]")
            elif olc_zone == HEDIT_PERMISSION:
                send_to_char(g, ch, ", OLC[@cHedit@n]")
            elif olc_zone is None:
                send_to_char(g, ch, ", OLC[@cOFF@n]")
            else:
                send_to_char(g, ch, ", OLC: [@c{:d}@n]", olc_zone.value)
        send_to_char(g, ch, "\r\n")
    send_to_char(g, ch, "Str: [@c{:d}@n]  Int: [@c{:d}@n]  Wis: [@c{:d}@n]  Dex: [@c{:d}@n]  Con: [@c{:d}@n]  Cha: [@c{:d}@n]\r\n",
                 char_get_aff_abils_str(k), char_get_aff_abils_intel(k), char_get_aff_abils_wis(k), char_get_aff_abils_dex(k),
                 char_get_aff_abils_con(k), char_get_aff_abils_cha(k))  # fmt: skip

    send_to_char(g, ch, "PL :[@g{:>12}@n]  KI :[@g{:>12}@n]  ST :[@g{:>12}@n]\r\n",
                 add_commas(getCurPL(g, k)), add_commas(getCurKI(g, k)), add_commas(getCurST(g, k)))  # fmt: skip
    send_to_char(g, ch, "MPL:[@g{:>12}@n]  MKI:[@g{:>12}@n]  MST:[@g{:>12}@n]\r\n",
                 add_commas(getEffMaxPL(g, k)), add_commas(getMaxKI(g, k)), add_commas(getMaxST(g, k)))  # fmt: skip
    send_to_char(g, ch, "BPL:[@g{:>12}@n]  BKI:[@g{:>12}@n]  BST:[@g{:>12}@n]\r\n",
                 add_commas(getBasePL(k)), add_commas(getBaseKI(k)), add_commas(getBaseST(k)))  # fmt: skip
    send_to_char(g, ch, "LF :[@g{:>12}@n]  MLF:[@g{:>12}@n]  LFP:[@g{:>3d}@n]\r\n",
                 add_commas(getCurLF(g, k)), add_commas(getMaxLF(g, k)), char_get_lifeperc(k))  # fmt: skip

    if char_get_admlevel(k):
        send_to_char(
            g, ch, "Admin Level: [@y{:d} - {}@n]\r\n", char_get_admlevel(k), admin_level_names[char_get_admlevel(k)]
        )

    send_to_char(g, ch, "Coins: [{:>9d}], Bank: [{:>9d}] (Total: {:d})\r\n",
                 char_get_gold(k), char_get_bank_gold(k), int32(char_get_gold(k) + char_get_bank_gold(k)))  # fmt: skip

    send_to_char(g, ch, "Armor: [{:d} ]\r\n", char_get_armor(k))

    buf = type_name(position_types, char_get_position(k))
    fighting = char_get_fighting(g, k)
    send_to_char(g, ch, "Pos: {}, Fighting: {}", buf, char_get_name(fighting) if fighting is not None else "Nobody")

    desc = char_get_desc(k)
    if desc is not None:
        buf = type_name(connected_types, desc.connected)
        send_to_char(g, ch, ", Connected: {}", buf)

    if char_is_npc(k):
        buf = type_name(position_types, char_get_mob_specials_default_pos(k))
        send_to_char(g, ch, ", Default position: {}\r\n", buf)
        buf = flag_names(char_get_mob_flags(k))
        send_to_char(g, ch, "NPC flags: @c{}@n\r\n", buf)
    else:
        send_to_char(g, ch, ", Idle Timer (in tics) [{:d}]\r\n", char_get_timer(k))

        buf = flag_names(char_get_player_flags(g, k))
        send_to_char(g, ch, "PLR: @c{}@n\r\n", buf)

        buf = flag_names(char_get_pref(g, k))
        send_to_char(g, ch, "PRF: @g{}@n\r\n", buf)

    if char_is_mob(g, k):
        damsize = char_get_mob_specials_damsizedice(k)
        damno = char_get_mob_specials_damnodice(k)
        send_to_char(g, ch, "Mob Spec-Proc: {}, NPC Bare Hand Dam: {:d}d{:d}\r\n",
                     "Exists" if nn(mob_index_of(g, char_get_nr(k))).func else "None", damno, damsize)  # fmt: skip
        send_to_char(g, ch, "Average damage per round {:.1f} ({:.1f} [BHD] + {:d} [STR MOD])\r\n",
                     ((damsize + 1) / 2.0) * damno + ability_mod_value(char_get_aff_abils_str(k)),
                     ((damsize + 1) / 2.0) * damno, ability_mod_value(char_get_aff_abils_str(k)))  # fmt: skip

    counts = 0
    i = 0
    for item in char_inventory(g, k):
        counts += check_insidebag(g, item, 0.5)
        counts += 1
        i += 1
    total = counts
    total += i
    i2 = 0
    for i in range(NUM_WEARS):
        eq = char_get_equipment(k, i)
        if eq is not None:
            i2 += 1
            total += check_insidebag(g, eq, 0.5) + 1
    send_to_char(
        g,
        ch,
        "Carried: weight: {:d}, Total Items (includes bagged items): {:d}, EQ: {:d}\r\n",
        char_get_carry_weight(k),
        total,
        i2,
    )

    if not char_is_npc(k):
        send_to_char(g, ch, "Hunger: {:d}, Thirst: {:d}, Drunk: {:d}\r\n",
                     char_get_conditions(g, k, HUNGER), char_get_conditions(g, k, THIRST), char_get_conditions(g, k, DRUNK))  # fmt: skip

    master = char_get_master(g, k)
    column = send_to_char(
        g, ch, "Master is: {}, Followers are:", char_get_name(master) if master is not None else "<none>"
    )
    if not char_get_followers(k):
        send_to_char(g, ch, " <none>\r\n")
    else:
        followers = list(char_followers(g, k))
        for n, f in enumerate(followers):
            column += send_to_char(g, ch, "{} {}", "," if found else "", char_pers(g, f, ch))
            found += 1
            if column >= 62:
                send_to_char(g, ch, "{}\r\n", "," if n + 1 < len(followers) else "")
                found = 0
                column = 0
        if column != 0:
            send_to_char(g, ch, "\r\n")

    chair = char_get_sits(g, k)
    if chair is not None:
        send_to_char(g, ch, "Is on: {}@n\r\n", obj_get_short_description(chair))

    # Showing the bitvector
    buf = flag_names(char_get_affected_by(k))
    send_to_char(g, ch, "AFF: @y{}@n\r\n", buf)

    # Routine to show what spells a char is affected by
    for aff in char_affects(k):
        send_to_char(g, ch, "SPL: ({:>3d}hr) @c{:<21}@n ", aff.duration + 1, skill_name(g, aff.type))

        if aff.modifier:
            send_to_char(g, ch, "{:+d} to {}", aff.modifier, apply_types[aff.location])

        if aff.bitvector != aff_flag.dontuse:
            if aff.modifier:
                send_to_char(g, ch, ", ")

            buf = flag_name(aff.bitvector)
            send_to_char(g, ch, "sets {}", buf)
        send_to_char(g, ch, "\r\n")

    # check mobiles for a script
    if char_is_npc(k):
        do_sstat_character(g, ch, k)
        mem = char_get_memory(k)
        if mem is not None:
            send_to_char(g, ch, "Script memory:\r\n  Remember             Command\r\n")
            while mem is not None:
                mc = dg_find.find_char(g, mem.id)
                if mc is None:
                    send_to_char(g, ch, "  ** Corrupted!\r\n")
                elif mem.cmd:
                    send_to_char(g, ch, "  {:<20.20}{}\r\n", char_get_name(mc), mem.cmd)
                else:
                    send_to_char(g, ch, "  {:<20.20} <default>\r\n", char_get_name(mc))
                mem = mem.next
    else:
        track = 0

        send_to_char(g, ch, "Bonuses/Negatives:\r\n")

        for x in range(30):
            if char_get_bonuses(k, x) > 0:
                send_to_char(g, ch, "@c{}@n\n" if x < 15 else "@r{}@n\n", _TRAIT_NAMES[x])
                track += 1
        if track <= 0:
            send_to_char(g, ch, "@wNone.@n\r\n")
        send_to_char(g, ch, "To see player variables use varstat now.\r\n")


@ported("do_varstat")
def do_varstat(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    vict = get_char_vis(g, ch, search_target(arg), find_flag.char_world)
    if vict is None:
        send_to_char(g, ch, "That player is not in the game.\r\n")
        return
    if char_is_npc(vict):
        send_to_char(g, ch, "Just use stat for an NPC\r\n")
        return
    # Display their global variables
    sc = vict.script
    if sc is not None and not sc.global_vars.empty():
        send_to_char(g, ch, "{}'s Global Variables:\r\n", char_get_name(vict))

        # currently, variable context for players is always 0, so it is not displayed here. in the future, this might
        # change
        for tv in sc.global_vars:
            if tv.value[:1] == chr(UID_CHAR):
                send_to_char(g, ch, "    {:>10}:  [UID]: {}\r\n", tv.name, find_uid_name(g, tv.value))
            else:
                send_to_char(g, ch, "    {:>10}:  {}\r\n", tv.name, tv.value)


# stat <kind> <name>, kind by kind
def _stat_mob(g: GameWorld, ch: char_data, name: str) -> None:
    if not name:
        send_to_char(g, ch, "Stats on which mobile?\r\n")
        return
    found = find_char(g, ch, search_target(name), find_flag.char_world, "No such mobile around.\r\n")
    if not reject(found, g, ch):
        assert isinstance(found, char_data)
        _do_stat_character(g, ch, found)


def _stat_player(g: GameWorld, ch: char_data, name: str) -> None:
    if not name:
        send_to_char(g, ch, "Stats on which player?\r\n")
        return
    found = find_player(g, ch, search_target(name), find_flag.char_world, "No such player around.\r\n")
    if not reject(found, g, ch):
        assert isinstance(found, char_data)
        _do_stat_character(g, ch, found)


def _new_player_specials() -> char_data:
    """A blank character with player specials, for load_char()."""
    victim = char_data()
    clear_char(victim)
    victim.player_specials = player_special_data()
    return victim


def _stat_file(g: GameWorld, ch: char_data, name: str) -> None:
    if not name:
        send_to_char(g, ch, "Stats on which player?\r\n")
        return
    victim = get_player_vis(g, ch, search_target(name), find_flag.char_world)
    if victim is not None:
        _do_stat_character(g, ch, victim)
        return
    victim = _new_player_specials()
    if load_char(g, name, victim) < 0:
        send_to_char(g, ch, "There is no such player.\r\n")
        free_char(g, victim)
        return
    char_to_room(g, victim, room_vnum(0))
    if char_get_admlevel(victim) > char_get_admlevel(ch):
        send_to_char(g, ch, "Sorry, you can't do that.\r\n")
    else:
        _do_stat_character(g, ch, victim)
    extract_char_final(g, victim)


def _stat_object(g: GameWorld, ch: char_data, name: str) -> None:
    if not name:
        send_to_char(g, ch, "Stats on which object?\r\n")
        return
    obj = get_obj_vis(g, ch, search_target(name))
    if obj is not None:
        _do_stat_object(g, ch, obj)
    else:
        send_to_char(g, ch, "No such object around.\r\n")


def _stat_zone(g: GameWorld, ch: char_data, name: str) -> None:
    if not name:
        send_to_char(g, ch, "Stats on which zone?\r\n")
    else:
        print_zone(g, ch, zone_vnum(parse_int(name)))


def _stat_room(g: GameWorld, ch: char_data, name: str) -> None:
    _do_stat_room(g, ch)


def _stat_anything(g: GameWorld, ch: char_data, name: str) -> None:
    """Anything by that name: worn, carried, here, then anywhere"""
    t = search_target(name)
    t.number = get_number(t)

    if (obj := get_obj_in_equip_vis(g, ch, t, char_get_equipment_array(ch))) is not None or (
        obj := get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
    ) is not None:
        _do_stat_object(g, ch, obj)
    elif (victim := get_char_vis(g, ch, t, find_flag.char_room)) is not None:
        _do_stat_character(g, ch, victim)
    elif (obj := get_obj_in_list_vis(g, ch, t, room_contents_slot(g, char_get_in_room(ch)) or id_list())) is not None:
        _do_stat_object(g, ch, obj)
    elif (victim := get_char_vis(g, ch, t, find_flag.char_world)) is not None:
        _do_stat_character(g, ch, victim)
    elif (obj := get_obj_vis(g, ch, t)) is not None:
        _do_stat_object(g, ch, obj)
    else:
        send_to_char(g, ch, "Nothing around by that name.\r\n")


_STAT_KINDS: tuple[tuple[str, Callable[[GameWorld, char_data, str], None]], ...] = (
    ("room", _stat_room), ("mob", _stat_mob), ("player", _stat_player), ("file", _stat_file), ("object", _stat_object),
    ("zone", _stat_zone),
)  # fmt: skip


@ported("do_stat")
def do_stat(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    kind, rest = take_word(argument)
    name = skip_spaces(rest)

    if not kind:
        send_to_char(g, ch, "Stats on who or what or where?\r\n")
        return
    for word, stat in _STAT_KINDS:
        if is_abbrev(kind, word):
            stat(g, ch, name)
            return
    _stat_anything(g, ch, kind)


@ported("do_vstat")
def do_vstat(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf, rest = take_arg(argument)
    buf2, _ = take_arg(rest)

    if not buf or not buf2 or not is_digit(buf2[0]):
        send_to_char(g, ch, "Usage: vstat { obj | mob } <number>\r\n")
        return
    if not is_number(buf2):
        send_to_char(g, ch, "That's not a valid number.\r\n")
        return

    if is_abbrev(buf, "mob"):
        mr_num = mob_vnum(parse_int(buf2))
        if mob_proto_of(g, mr_num) is None:
            send_to_char(g, ch, "There is no monster with that number.\r\n")
            return
        mob = nn(read_mobile(g, mr_num))
        char_to_room(g, mob, room_vnum(0))
        _do_stat_character(g, ch, mob)
        extract_char(g, mob)
    elif is_abbrev(buf, "obj"):
        or_num = obj_vnum(parse_int(buf2))
        if obj_proto_of(g, or_num) is None:
            send_to_char(g, ch, "There is no object with that number.\r\n")
            return
        obj = nn(read_object(g, or_num))
        _do_stat_object(g, ch, obj)
        extract_obj(g, obj)
    else:
        send_to_char(g, ch, "That'll have to be either 'obj' or 'mob'.\r\n")


@ported("do_date")
def do_date(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if subcmd == SCMD_DATE:
        send_to_char(g, ch, "Current machine time: {}\r\n", asctime_text(game_now(g)))
        return
    up = game_now(g) - g.boot_time
    d, h, m = int32(cdiv(up, 86400)), int32(cmod(cdiv(up, 3600), 24)), int32(cmod(cdiv(up, 60), 60))
    send_to_char(
        g, ch, "Up since {}: {:d} day{}, {:d}:{:02d}\r\n", asctime_text(g.boot_time), d, "" if d == 1 else "s", h, m
    )


@ported("do_last")
def do_last(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "For whom do you wish to search?\r\n")
        return

    vict = _new_player_specials()
    if load_char(g, arg, vict) < 0:
        send_to_char(g, ch, "There is no such player.\r\n")
    elif char_get_admlevel(vict) > char_get_admlevel(ch) and char_get_admlevel(ch) < ADMLVL_IMPL:
        send_to_char(g, ch, "You are not sufficiently godly for that!\r\n")
    else:
        logon = char_get_time_logon(vict)
        host = nn(vict.player_specials).host
        send_to_char(g, ch, "[{:>5d}] [{:>2d} {} {}] {:<12} : {:<18} : {:<20}\r\n", char_get_idnum(vict), char_get_level(vict),
                     char_race_abbr(vict), char_class_abbr(vict), char_get_name(vict), host if host else "(NOHOST)",
                     asctime_text(logon) + "\n")  # fmt: skip
    free_char(g, vict)  # refused or not


def _zone_summary(g: GameWorld, zone: zone_data, listall: bool) -> str:
    """single zone printing fn used by "show zone" so it's not repeated in the code 3 times ... -je, 4/6/93"""
    if listall:
        text = str_format("{:>3d} {:<30.30} By: {:<10.10} Age: {:>3d}; Reset: {:>3d} ({:>1d}); Range: {:>5d}-{:>5d}\r\n",
                          zone.number.value, zone.name, zone.builders, zone.age, zone.lifespan, zone.reset_mode,
                          zone.bot, zone.top)  # fmt: skip

        j = len(g.rooms.vnums_in(room_vnum(zone.bot), room_vnum(zone.top)))
        k = len(g.obj_proto.vnums_in(obj_vnum(zone.bot), obj_vnum(zone.top)))
        l = len(g.mob_proto.vnums_in(mob_vnum(zone.bot), mob_vnum(zone.top)))  # noqa: E741 - the C++'s name

        m = count_shops(g, vnum_range(zone.bot, zone.top))

        n = len(g.trig_index.vnums_in(trig_vnum(zone.bot), trig_vnum(zone.top)))

        o = count_guilds(g, vnum_range(zone.bot, zone.top))

        text += str_format("       Zone stats:\r\n       ---------------\r\n         Rooms:    {:>2d}\r\n         Objects:  {:>2d}\r\n         Mobiles:  {:>2d}\r\n         Shops:    {:>2d}\r\n         Triggers: {:>2d}\r\n         Guilds:   {:>2d}\r\n",
                           j, k, l, m, n, o)  # fmt: skip
        return text

    return str_format("{:>3d} {} By: {:<10.10} Range: {:>5d}-{:>5d}\r\n", zone.number.value,
                      printf_width(zone.name, count_color_chars(zone.name) + 30, True), zone.builders, zone.bot, zone.top)  # fmt: skip


def _show_zones(g: GameWorld, ch: char_data, value: str) -> None:
    buf = ""
    if value == ".":
        buf = _zone_summary(g, nn(room_get_zone(g, char_get_in_room(ch))), True)
    elif value and is_number(value):
        zone = find_zone(g, zone_vnum(parse_int(value)))
        if zone is None:
            send_to_char(g, ch, "That is not a valid zone.\r\n")
            return
        buf = _zone_summary(g, zone, True)
    else:
        for zone in g.zones.all():
            buf += _zone_summary(g, zone, False)
    send_to_char(g, ch, buf)


def _show_player(g: GameWorld, ch: char_data, value: str) -> None:
    if not value:
        send_to_char(g, ch, "A name would help.\r\n")
        return
    vict = _new_player_specials()
    if load_char(g, value, vict) < 0:
        send_to_char(g, ch, "There is no such player.\r\n")
        free_char(g, vict)
        return
    send_to_char(g, ch, "Player: {:<12} ({}) [{:>2d} {} {}]\r\n", char_get_name(vict),
                 genders[char_get_sex(vict)], char_get_level(vict), char_class_abbr(vict), char_race_abbr(vict))  # fmt: skip
    send_to_char(g, ch, "Au: {:<8d}  Bal: {:<8d}  Exp: {:d}  Align: {:<5d}\r\n",
                 char_get_gold(vict), char_get_bank_gold(vict), char_get_exp(vict), char_get_alignment(vict))  # fmt: skip
    if g.config_info.advance.allow_multiclass:
        send_to_char(g, ch, "Class ranks: {}\r\n", class_desc_str(vict, 1, False))

    send_to_char(g, ch, "Started: {:<20.16}  ", asctime_text(char_get_time_created(vict)))
    send_to_char(g, ch, "Last: {:<20.16}  Played: {:>3d}h {:>2d}m\r\n", asctime_text(char_get_time_logon(vict)),
                 int32(cdiv(char_get_time_played(vict), 3600)), int32(cmod(cdiv(char_get_time_played(vict), 60), 60)))  # fmt: skip
    free_char(g, vict)


def _show_rent(g: GameWorld, ch: char_data, value: str) -> None:
    if not value:
        send_to_char(g, ch, "A name would help.\r\n")
        return
    Crash_listrent(g, ch, value)


def _show_stats(g: GameWorld, ch: char_data, value: str) -> None:
    players = connected = mobiles = 0
    for tch in each_char(g):
        if char_is_npc(tch):
            mobiles += 1
        elif char_can_see(g, ch, tch):
            players += 1
            if char_get_desc(tch) is not None:
                connected += 1
    objects = sum(1 for _ in each_obj(g))
    send_to_char(g, ch,
                 "             @D---   @CCore Stats   @D---\r\n  @Y{:>5d}@W players in game  @y{:>5d}@W connected\r\n  @Y{:>5d}@W registered\r\n  @Y{:>5d}@W mobiles          @y{:>5d}@W prototypes\r\n  @Y{:>5d}@W objects          @y{:>5d}@W prototypes\r\n  @Y{:>5d}@W rooms            @y{:>5d}@W zones\r\n  @Y{:>5d}@W triggers\r\n  @Y{:>5d}@W large bufs\r\n  @Y{:>5d}@W buf switches     @y{:>5d}@W overflows\r\n             @D--- @CMiscellaneous  @D---\r\n  @Y{:>5}@W Mob ki attacks this boot\r\n  @Y{:>5}@W Asssassins Generated@n\r\n  @Y{:>5d}@W Wish Selfishness Meter@n\r\n",
                 players, connected, g.top_of_p_table + 1, mobiles, len(g.mob_proto), objects, len(g.obj_proto),
                 len(g.rooms), len(g.zones), len(g.trig_index), g.buf_largecount, g.buf_switches, g.buf_overflows,
                 add_commas(g.mob_specials_used), add_commas(g.number_of_assassins), g.SELFISHMETER)  # fmt: skip


def _show_errors(g: GameWorld, ch: char_data, value: str) -> None:
    buf = "Errant Rooms\r\n------------\r\n"
    k = 0
    for r in g.rooms.vnums():
        for dir_ in range(NUM_OF_DIRS):
            ex = room_get_dir_option(g, r, dir_)
            if ex is None:
                continue
            name = room_get_name(g, r)
            if ex.to_room == room_vnum(0):
                k += 1
                buf += str_format(
                    "{:>2d}: (void   ) [{:>5d}] {}{} ({})\r\n",
                    k,
                    r.value,
                    printf_width(name, count_color_chars(name) + 40, True),
                    CCNRM(g, ch, C_BRI),
                    dirs[dir_],
                )
            if ex.to_room is None and not exit_description(ex):
                k += 1
                buf += str_format(
                    "{:>2d}: (Nowhere) [{:>5d}] {}{} ({})\r\n",
                    k,
                    r.value,
                    printf_width(name, count_color_chars(name) + 40, True),
                    CCNRM(g, ch, C_BRI),
                    dirs[dir_],
                )
    send_to_char(g, ch, buf)


def _show_flagged_rooms(title: str, flag: room_flag) -> Callable[[GameWorld, char_data, str], None]:
    def show(g: GameWorld, ch: char_data, value: str) -> None:
        buf = title
        count = 0
        for r in g.rooms.vnums():
            if room_flagged(g, r, flag):
                count += 1
                buf += str_format("{:>2d}: [{:>5d}] {}\r\n", count, r.value, room_get_name(g, r))
        send_to_char(g, ch, buf)

    return show


def _show_houses(g: GameWorld, ch: char_data, value: str) -> None:
    hcontrol_list_houses(g, ch)


def _show_snoop(g: GameWorld, ch: char_data, value: str) -> None:
    count = 0
    send_to_char(g, ch, "People currently snooping:\r\n--------------------------\r\n")
    for d in each_desc(g):
        if d.snooping is None or d.character is None:
            continue
        if d.connected != CON_PLAYING or char_get_admlevel(ch) < char_get_admlevel(d.character):
            continue
        if not char_can_see(g, ch, d.character) or char_get_in_room(d.character) is None:
            continue
        count += 1
        send_to_char(
            g, ch, "{:<10} - snooped by {}.\r\n", char_get_name(nn(d.snooping.character)), char_get_name(d.character)
        )
    if count == 0:
        send_to_char(g, ch, "No one is currently snooping.\r\n")


def _show_assemblies(g: GameWorld, ch: char_data, value: str) -> None:
    assemblyListToChar(g, ch)


def _show_levels(g: GameWorld, ch: char_data, value: str) -> None:
    send_to_char(g, ch, "This is not used currently.\r\n")


def _show_uniques(g: GameWorld, ch: char_data, value: str) -> None:
    low, high = -1, 9999999  # a range of vnums: -1 takes those with no prototype too
    if value:
        read, low, high = scan_range(value, low, high)
        if read != 2:
            first = [low]
            if scan_ints(until_nul(value), first) != 1:
                send_to_char(g, ch, "Usage: show uniques, show uniques [vnum], or show uniques [low-high]\r\n")
                return
            low = first[0]
            high = low
    send_to_char(g, ch, sprintuniques(g, obj_vnum(low), obj_vnum(high)))


def _show_affects(unit: str) -> Callable[[GameWorld, char_data, str], None]:
    """Everyone affected, newest first, or the one asked about; durations in unit."""

    def show(g: GameWorld, ch: char_data, value: str) -> None:
        victs: list[char_data] = []
        if not value:
            victs.extend(affected for _, affected in g.affect_list.visit())
        else:
            vict = get_char_world_vis(g, ch, search_target(value))
            if vict is None:
                send_to_char(g, ch, "Cannot find that character.\r\n")
                return
            victs.append(vict)
        if not victs:
            send_to_char(g, ch, "None.\r\n")
            return
        text = ""
        for who in victs:
            text += str_format("Name: {}\r\n", char_get_name(who))
            for aff in char_affects(who):
                text += str_format("SPL: ({:>3d}{}) @c{:<21}@n ", aff.duration + 1, unit, skill_name(g, aff.type))
                if aff.modifier:
                    text += str_format("{:+d} to {}", aff.modifier, apply_types[aff.location])
                if aff.bitvector != aff_flag.dontuse:
                    if aff.modifier:
                        text += ", "
                    text += str_format("sets {}", flag_name(aff.bitvector))
                text += "\r\n"
        send_to_char(g, ch, text)

    return show


# Matched by prefix, in this order. "nothing" is there to be matched, and understood as nothing.
_SHOW_FIELDS: tuple[tuple[str, int, Callable[[GameWorld, char_data, str], None] | None], ...] = (
    ("nothing", 0, None),
    ("zones", ADMLVL_IMMORT, _show_zones),
    ("player", ADMLVL_GOD, _show_player),
    ("rent", ADMLVL_GRGOD, _show_rent),
    ("stats", ADMLVL_IMMORT, _show_stats),
    ("errors", ADMLVL_IMPL, _show_errors),
    ("death", ADMLVL_GOD, _show_flagged_rooms("Death Traps\r\n-----------\r\n", room_flag.death)),
    ("godrooms", ADMLVL_IMMORT, _show_flagged_rooms("Godrooms\r\n--------------------------\r\n", room_flag.godroom)),
    ("shops", ADMLVL_IMMORT, show_shops),
    ("houses", ADMLVL_GOD, _show_houses),
    ("snoop", ADMLVL_GRGOD, _show_snoop),
    ("assemblies", ADMLVL_IMMORT, _show_assemblies),
    ("guilds", ADMLVL_GOD, show_guild),
    ("levels", ADMLVL_GRGOD, _show_levels),
    ("uniques", ADMLVL_GRGOD, _show_uniques),
    ("affect", ADMLVL_GRGOD, _show_affects("hr")),
    ("affectv", ADMLVL_GRGOD, _show_affects("rd")),
)


@ported("do_show")
def do_show(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    rest = skip_spaces(argument)

    if not rest:
        send_to_char(g, ch, "Game Info options:\r\n")
        shown = 0
        for name, level, _ in _SHOW_FIELDS[1:]:
            if level <= char_get_admlevel(ch):
                shown += 1
                send_to_char(g, ch, "{:<15}{}", name, "\r\n" if not shown % 5 else "")
        send_to_char(g, ch, "\r\n")
        return

    field, rest = take_arg(rest)
    value, _ = take_arg(rest)

    it = next((f for f in _SHOW_FIELDS if f[0].startswith(field)), None)
    if it is not None and char_get_admlevel(ch) < it[1]:
        send_to_char(g, ch, "You are not godly enough for that!\r\n")
        return
    if it is None or it[2] is None:
        send_to_char(g, ch, "Sorry, I don't understand that.\r\n")
        return
    it[2](g, ch, value)


_PLIST_FORMAT = "players [minlev[-maxlev]] [-n name] [-d days] [-h hours] [-m]"


@ported("do_plist")
def do_plist(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    count = 0
    low, high, low_day, high_day, low_hr, high_hr = 0, 100, 0, 10000, 0, 24

    name_search = ""
    rest = skip_spaces(argument)

    while rest:
        arg, rest = take_word(rest)
        rest = skip_spaces(rest)
        if is_digit(arg[0]):
            read, low, high = scan_range(arg, low, high)
            if read == 1:
                high = low
        elif arg[0] == "-":
            mode = arg[1] if len(arg) > 1 else "\0"  # '\0' for a bare "-"
            if mode == "l":
                arg, rest = take_word(rest)
                rest = skip_spaces(rest)
                _, low, high = scan_range(arg, low, high)
            elif mode == "n":
                name_search, rest = take_word(rest)
                rest = skip_spaces(rest)
            elif mode == "i":
                low = 1
            elif mode == "m":
                high = 100
            elif mode == "d":
                arg, rest = take_word(rest)
                rest = skip_spaces(rest)
                read, low_day, high_day = scan_range(arg, low_day, high_day)
                if read == 1:
                    high_day = low_day
            elif mode == "h":
                arg, rest = take_word(rest)
                rest = skip_spaces(rest)
                read, low_hr, high_hr = scan_range(arg, low_hr, high_hr)
                if read == 1:
                    high_hr = low_hr
            else:
                send_to_char(g, ch, "{}\r\n", _PLIST_FORMAT)
                return
        else:
            send_to_char(g, ch, "{}\r\n", _PLIST_FORMAT)
            return

    buf = str_format("@W[ Id] (Lv) Name         Last@n\r\n{}-----------------------------------------------{}\r\n",
                     CCCYN(g, ch, C_NRM), CCNRM(g, ch, C_NRM))  # fmt: skip

    for i in range(g.top_of_p_table + 1):
        p = g.player_table[i]
        if p.flags.test(pindex_flag.deleted):
            buf += str_format("[{:>3d}] <DELETED> --Will be removed next boot.\r\n", p.id)
            continue

        if p.level < low or p.level > high:
            continue

        time_away = real_time_passed(game_now(g), p.last)

        if name_search and not str_eq_nocase(name_search, p.name):
            continue

        if time_away.day > high_day or time_away.day < low_day:
            continue
        if time_away.hours > high_hr or time_away.hours < low_hr:
            continue

        time_str = asctime_text(p.last)

        buf += str_format("[{:>3d}] ({:>2d}) {:<12} {}\r\n", p.id, p.level, CAP(p.name), time_str)
        count += 1
    buf += str_format("{}-----------------------------------------------{}\r\n{:d} players listed.\r\n",
                      CCCYN(g, ch, C_NRM), CCNRM(g, ch, C_NRM), count)  # fmt: skip
    send_to_char(g, ch, buf)


# Zone Checker Code below

# mob limits
_MAX_LEVEL_ALLOWED = 100
_MAX_MOB_DAM_ALLOWED = 500  # arbitrary limit for per round dam

# item limits
_MAX_DAM_ALLOWED = 50  # for weapons  - avg. dam
_MAX_AFFECTS_ALLOWED = 3

# The object limits, as olc/limits.hpp has them
_MAX_OBJ_WEIGHT = 100000000
_MAX_OBJ_COST = 2000000


def _max_gold_allowed(mob: char_data) -> int:
    return int32(char_get_level(mob) * 3000)


def _max_exp_allowed(mob: char_data) -> int:
    return int32(char_get_level(mob) * char_get_level(mob) * 120)


def _obj_avg_dam(obj: obj_data) -> float:
    return ((obj_get_value(obj, 2) + 1) / 2.0) * obj_get_value(obj, 1)


# Armor class limits: the wear flag, the max. AC allowed for this body part, and a phrase for the error message
_TOTAL_WEAR_CHECKS = flag_count(wear_flag) - 2  # minus Wield and Take
_ZARMOR = (
    (wear_flag.finger, 10, "Ring"), (wear_flag.neck, 10, "Necklace"), (wear_flag.body, 10, "Body armor"),
    (wear_flag.head, 10, "Head gear"), (wear_flag.legs, 10, "Legwear"), (wear_flag.feet, 10, "Footwear"),
    (wear_flag.hands, 10, "Glove"), (wear_flag.arms, 10, "Armwear"), (wear_flag.shield, 10, "Shield"),
    (wear_flag.about, 10, "Cloak"), (wear_flag.waist, 10, "Belt"), (wear_flag.wrist, 10, "Wristwear"),
    (wear_flag.hold, 10, "Held item"), (wear_flag.pack, 10, "Backpack item"), (wear_flag.ear, 10, "Earring item"),
    (wear_flag.sh, 10, "Shoulder item"), (wear_flag.eye, 10, "Eye item"),
)  # fmt: skip

# Applies limits, by apply (in their order): min. allowed value, max. allowed value (-99 to ignore it), and a phrase
# for the error message
_ZAFFS = (
    (0, -99, "unused0"), (-6, 6, "strength"), (-6, 6, "dexterity"), (-6, 6, "intelligence"), (-6, 6, "wisdom"),
    (-6, 6, "constitution"), (-6, 6, "charisma"), (0, 0, "class"), (0, 0, "level"), (-10, 10, "age"),
    (-50, 50, "character weight"), (-50, 50, "character height"), (-50, 50, "mana"), (-50, 50, "hit points"),
    (-50, 50, "movement"), (0, 0, "gold"), (0, 0, "experience"), (-10, 10, "magical AC"), (0, -99, "accuracy"),
    (0, -99, "damage"), (0, 0, "regen"), (0, 0, "train"), (0, 0, "lifemax"), (0, 0, "unused"), (0, 0, "unused"),
    (0, 0, "race"), (-6, 6, "turn level"), (0, 0, "spell level 0"), (0, 0, "spell level 1"), (0, 0, "spell level 2"),
    (0, 0, "spell level 3"), (0, 0, "spell level 4"), (0, 0, "spell level 5"), (0, 0, "spell level 6"),
    (0, 0, "spell level 7"), (0, 0, "spell level 8"), (0, 0, "spell level 9"), (0, 0, "ki"), (-4, 4, "fortitude"),
    (-4, 4, "reflex"), (-4, 4, "will"), (-10, 10, "skill"), (-10, 10, "feat"), (-4, 4, "all 3 save types"),
    (-4, 4, "resistance"), (-6, 6, "all stats"),
)  # fmt: skip

# These are ABS() values.
_MAX_APPLY_ACCURCY_MOD_TOTAL = 5
_MAX_APPLY_DAMAGE_MOD_TOTAL = 5

# room limits
# Off limit zones are any zones a player should NOT be able to walk to (ex. Limbo)
_OFFLIMIT_ZONES = (0, 12, 13, 14, -1)  # what zones can no room connect to (virtual num)
_MIN_ROOM_DESC_LENGTH = 80  # at least one line - set to 0 to not care.
_MAX_COLOUMN_WIDTH = 80  # at most 80 chars per line


def _unformatted(descs: list[extra_descr_data]) -> bool:
    return any(not until_nul(ext.description).startswith("   ") for ext in descs)


@ported("do_zcheck")
def do_zcheck(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    mob: char_data | None = None
    found = False  # found is used as a 'send now' flag
    buf = ""

    zarg, _ = take_arg(argument)

    if not zarg or zarg == ".":
        zrnum = room_get_zone(g, char_get_in_room(ch))
    else:
        zrnum = find_zone(g, zone_vnum(parse_int(zarg)))

    if zrnum is None:
        send_to_char(g, ch, "Check what zone ?\r\n")
        return
    send_to_char(g, ch, "Checking zone {:d}!\r\n", zrnum.number.value)

    # Check mobs
    send_to_char(g, ch, "Checking Mobs for limits...\r\n")
    # check mobs first
    for mvnum in g.mob_proto.vnums():
        if find_zone_by_thing(g, nn(mob_index_of(g, mvnum)).vnum) is zrnum:  # is mob in this zone?
            mob = nn(mob_proto_of(g, mvnum))
            if char_get_alias(mob) == "mob unfinished":
                found = True
                buf += "- Alias hasn't been set.\r\n"

            if char_get_sdesc(mob) == "the unfinished mob":
                found = True
                buf += "- Short description hasn't been set.\r\n"

            if char_get_ldesc(mob).startswith("An unfinished mob stands here."):
                found = True
                buf += "- Long description hasn't been set.\r\n"

            if char_get_ddesc(mob):
                if char_get_ddesc(mob).startswith("It looks unfinished."):
                    found = True
                    buf += "- Description hasn't been set.\r\n"
                elif not char_get_ddesc(mob).startswith("   "):
                    found = True
                    buf += "- Description hasn't been formatted. (/fi)\r\n"

            if char_get_level(mob) > _MAX_LEVEL_ALLOWED:
                found = True
                buf += str_format("- Is level {:d} (limit: 1-{:d})\r\n", char_get_level(mob), _MAX_LEVEL_ALLOWED)

            # avg. dam per round of combat
            avg_dam = float32((char_get_mob_specials_damsizedice(mob) / 2.0) * char_get_mob_specials_damnodice(mob))
            if avg_dam > _MAX_MOB_DAM_ALLOWED:
                found = True
                buf += str_format(
                    "- average damage of {:>4.1f} is too high (limit: {:d})\r\n", avg_dam, _MAX_MOB_DAM_ALLOWED
                )

            if (
                char_get_mob_specials_damsizedice(mob) == 1
                and char_get_mob_specials_damnodice(mob) == 1
                and char_get_level(mob) == 0
            ):
                found = True
                buf += str_format(
                    "- Needs to be fixed - {}Autogenerate!{}\r\n", CCYEL(g, ch, C_NRM), CCNRM(g, ch, C_NRM)
                )

            # quirk: reads MEMORY (AGGR_GOOD | AGGR_EVIL | AGGR_NEUTRAL, 9 | 8 | 10), meant any of them
            if char_mob_flagged(mob, mob_flag.aggressive) and char_mob_flagged(mob, mob_flag.memory):
                found = True
                buf += "- Both aggresive and agressive to align.\r\n"

            if char_get_gold(mob) > _max_gold_allowed(mob):
                found = True
                buf += str_format("- Set to {:d} Gold (limit : {:d}).\r\n", char_get_gold(mob), _max_gold_allowed(mob))

            if char_get_exp(mob) > _max_exp_allowed(mob):
                found = True
                buf += str_format("- Has {:d} experience (limit: {:d})\r\n", char_get_exp(mob), _max_exp_allowed(mob))
            # quirk: reads aff_flag::tamed alone, meant aff_flag::group, aff_flag::charm or aff_flag::poison: their
            # numbers or-ed as bits, 9 | 22 | 12 is 31
            if char_aff_flagged(mob, aff_flag.tamed):
                found = True
                buf += str_format("- Has illegal affection bits set ({} {} {})\r\n",
                                  "GROUP" if char_aff_flagged(mob, aff_flag.group) else "",
                                  "CHARM" if char_aff_flagged(mob, aff_flag.charm) else "",
                                  "POISON" if char_aff_flagged(mob, aff_flag.poison) else "")  # fmt: skip

            if char_mob_flagged(mob, mob_flag.spec):
                found = True
                buf += "- SPEC flag needs to be removed.\r\n"

            # ADDITIONAL MOB CHECKS HERE
            if found:
                send_to_char(g, ch, "{}[{:>5d}]{} {:<30}: {}\r\n{}",
                             CCCYN(g, ch, C_NRM), raw_or_none(char_get_mob_vnum(g, mob)),
                             CCYEL(g, ch, C_NRM), char_get_name(mob), CCNRM(g, ch, C_NRM), buf)  # fmt: skip
            buf = ""
            found = False

    # Check objects
    send_to_char(g, ch, "\r\nChecking Objects for limits...\r\n")
    for ovnum in g.obj_proto.vnums():
        if find_zone_by_thing(g, nn(obj_index_of(g, ovnum)).vnum) is zrnum:  # is object in this zone?
            obj = nn(obj_proto_of(g, ovnum))
            t = obj.type_flag
            if t == ITEM_MONEY:
                value = obj_get_value(obj, 1)
                if value > _max_gold_allowed(nn(mob)):  # quirk: the last mob checked's limit (none crashes the C++)
                    found = True
                    buf += str_format(
                        "- Is worth {:d} (money limit {:d} coins).\r\n", value, _max_gold_allowed(nn(mob))
                    )
            elif t == ITEM_WEAPON:
                if obj_get_value(obj, 3) >= NUM_ATTACK_TYPES:
                    found = True
                    buf += str_format("- has out of range attack type {:d}.\r\n", obj_get_value(obj, 3))

                if _obj_avg_dam(obj) > _MAX_DAM_ALLOWED:
                    found = True
                    buf += str_format("- Damroll is {:>2.1f} (limit {:d})\r\n", _obj_avg_dam(obj), _MAX_DAM_ALLOWED)
            elif t == ITEM_ARMOR:
                ac = obj_get_value(obj, 0)
                for j in range(_TOTAL_WEAR_CHECKS):
                    bit, ac_allowed, message = _ZARMOR[j]
                    if obj_wear_flagged(obj, bit) and ac > ac_allowed:
                        found = True
                        buf += str_format("- Has AC {:d} ({} limit is {:d})\r\n", ac, message, ac_allowed)

            if not obj_wear_flagged(obj, wear_flag.take):
                if obj.cost or (obj.weight and obj.type_flag != ITEM_FOUNTAIN) or obj.cost_per_day:
                    found = True
                    buf += str_format("- is NO_TAKE, but has cost ({:d}) weight ({:d}) or rent ({:d}) set.\r\n",
                                      obj.cost, obj.weight, obj.cost_per_day)  # fmt: skip
            else:
                if obj.cost == 0:
                    found = True
                    buf += "- has 0 cost (min. 1).\r\n"

                if obj.weight == 0:
                    found = True
                    buf += "- has 0 weight (min. 1).\r\n"

                if obj.weight > _MAX_OBJ_WEIGHT:
                    found = True
                    buf += str_format("  Weight is too high: {:d} (limit  {:d}).\r\n", obj.weight, _MAX_OBJ_WEIGHT)

                if obj.cost > _MAX_OBJ_COST:
                    found = True
                    buf += str_format("- has {:d} cost (max {:d}).\r\n", obj.cost, _MAX_OBJ_COST)

            if obj.level > ADMLVL_IMMORT - 1:
                found = True
                buf += str_format("- has min level set to {:d} (max {:d}).\r\n", obj.level, ADMLVL_IMMORT - 1)

            if obj_get_action_description(obj) and obj.type_flag not in (ITEM_STAFF, ITEM_WAND, ITEM_SCROLL, ITEM_NOTE):
                found = True
                buf += "- has action_description set, but is inappropriate type.\r\n"

            # first check for over-all affections
            affs = sum(1 for j in range(MAX_OBJ_AFFECT) if obj.affected[j].modifier)

            if affs > _MAX_AFFECTS_ALLOWED:
                found = True
                buf += str_format("- has {:d} affects (limit {:d}).\r\n", affs, _MAX_AFFECTS_ALLOWED)

            # check for out of range affections.
            for j in range(MAX_OBJ_AFFECT):
                aff = obj.affected[j]
                min_aff, max_aff, message = _ZAFFS[aff.location]
                if max_aff != -99 and (
                    aff.modifier > max_aff or aff.modifier < min_aff or min_aff == max_aff
                ):  # only care if a range is set
                    found = True
                    buf += str_format(
                        "- apply to {} is {:d} (limit {:d} - {:d}).\r\n", message, aff.modifier, min_aff, max_aff
                    )

            # special handling of +hit and +dam because of +hit_n_dam
            todam = 0
            tohit = 0
            for j in range(MAX_OBJ_AFFECT):
                if obj.affected[j].location == APPLY_DAMAGE:
                    todam += obj.affected[j].modifier
            if abs(todam) > _MAX_APPLY_DAMAGE_MOD_TOTAL:
                found = True
                buf += str_format(
                    "- total damage mod {:d} out of range (limit +/-{:d}.\r\n", todam, _MAX_APPLY_DAMAGE_MOD_TOTAL
                )
            if abs(tohit) > _MAX_APPLY_ACCURCY_MOD_TOTAL:
                found = True
                buf += str_format(
                    "- total accurcy mod {:d} out of range (limit +/-{:d}).\r\n", tohit, _MAX_APPLY_ACCURCY_MOD_TOTAL
                )

            if _unformatted(obj.ex_description):
                found = True
                buf += "- has unformatted extra description\r\n"
            # ADDITIONAL OBJ CHECKS HERE
            if found:
                send_to_char(
                    g,
                    ch,
                    "[{:>5d}] {:<30}: \r\n{}",
                    raw_or_none(obj_get_vnum(g, obj)),
                    obj_get_short_description(obj),
                    buf,
                )
            buf = ""
            found = False

    # Check rooms
    send_to_char(g, ch, "\r\nChecking Rooms for limits...\r\n")
    for i in g.rooms.vnums():
        if room_get_zone(g, i) is zrnum:
            for j in range(NUM_OF_DIRS):
                # check for exit, but ignore off limits if you're in an offlimit zone
                ex = room_get_dir_option(g, i, j)
                if ex is None:
                    continue
                exroom = ex.to_room
                if exroom is None:
                    continue
                if room_get_zone(g, exroom) is zrnum:
                    continue
                if room_get_zone(g, exroom) is room_get_zone(g, i):
                    continue

                k = 0
                while _OFFLIMIT_ZONES[k] != -1:
                    if room_get_zone(g, exroom) is find_zone(g, zone_vnum(_OFFLIMIT_ZONES[k])):
                        found = True
                        buf += str_format(
                            "- Exit {} cannot connect to {:d} (zone off limits).\r\n", dirs[j], raw_or_none(exroom)
                        )
                    k += 1

            # quirk: reads room_flag::bfs_mark alone, meant any of the five: the flags' numbers were or-ed as if they
            # were bits, and 11 | 12 | 13 | 14 | 15 is 15
            if room_flagged(g, i, room_flag.bfs_mark):
                buf += str_format("- Has illegal affection bits set ({} {} {} {} {})\r\n",
                                  "ATRIUM" if room_flagged(g, i, room_flag.atrium) else "",
                                  "HOUSE" if room_flagged(g, i, room_flag.house) else "",
                                  "HCRSH" if room_flagged(g, i, room_flag.house_crash) else "",
                                  "OLC" if room_flagged(g, i, room_flag.olc) else "",
                                  "*" if room_flagged(g, i, room_flag.bfs_mark) else "")  # fmt: skip

            rm = nn(room_of(g, i))
            description = rm.description
            if len(description) < _MIN_ROOM_DESC_LENGTH:
                found = True
                buf += str_format("- Room description is too short. ({:>4} of min. {:d} characters).\r\n",
                                  printf_digits(len(description), 4), _MIN_ROOM_DESC_LENGTH)  # fmt: skip

            if not description.startswith("   "):
                found = True
                buf += "- Room description not formatted with indent (/fi in the editor).\r\n"

            # the length of the first line
            first_end = min(
                (p for p in (description.find("\r"), description.find("\n")) if p != -1), default=len(description)
            )
            if first_end > _MAX_COLOUMN_WIDTH:
                found = True
                buf += str_format(
                    "- Room description not wrapped at {:d} chars (/fi in the editor).\r\n", _MAX_COLOUMN_WIDTH
                )

            if _unformatted(rm.ex_description):
                found = True
                buf += "- has unformatted extra description\r\n"

            if found:
                send_to_char(g, ch, "[{:>5d}] {:<30}: \r\n{}", i.value, (rm.name or "An unnamed room"), buf)
                buf = ""
                found = False

    m = 0
    l = 0  # noqa: E741 - the C++'s name
    for i in g.rooms.vnums():
        if room_get_zone(g, i) is zrnum:
            m += 1
            k = sum(1 for j in range(NUM_OF_DIRS) if room_get_dir_option(g, i, j) is None)

            if k == NUM_OF_DIRS:
                l += 1  # noqa: E741
    if l * 3 > m:
        send_to_char(g, ch, "More than 1/3 of the rooms are not linked.\r\n")


def _mob_checkload(g: GameWorld, ch: char_data, mvnum: mob_vnum) -> None:
    count = 0
    mrnum = mvnum

    if mob_proto_of(g, mrnum) is None:
        send_to_char(g, ch, "That mob does not exist.\r\n")
        return

    send_to_char(
        g,
        ch,
        "Checking load info for the mob [{:d}] {}...\r\n",
        mvnum.value,
        char_get_sdesc(nn(mob_proto_of(g, mrnum))),
    )

    for zone in g.zones.all():
        cmd_no = 0
        while chr((z := zone.cmd[cmd_no]).command.code) != "S":
            cmd_no += 1
            if chr(z.command.code) != "M":
                continue

            # read a mobile
            if mob_vnum(z.arg1) == mrnum:
                send_to_char(g, ch, "  [{:>5d}] {} ({:d} MAX)\r\n", z.arg3, room_get_name(g, room_vnum(z.arg3)), z.arg2)
                count += 1
    if count > 0:
        send_to_char(g, ch, "@D[@nTotal counted: {}.@D]@n\r\n", add_commas(count))


def _obj_checkload(g: GameWorld, ch: char_data, ovnum: obj_vnum) -> None:
    count = 0
    ornum = ovnum
    lastroom_v = room_vnum(0)
    lastroom_r = room_vnum(0)
    lastmob_r = mob_vnum(0)

    if obj_proto_of(g, ornum) is None:
        send_to_char(g, ch, "That object does not exist.\r\n")
        return

    send_to_char(
        g,
        ch,
        "Checking load info for the obj [{:d}] {}...\r\n",
        ovnum.value,
        obj_get_short_description(nn(obj_proto_of(g, ornum))),
    )

    for zone in g.zones.all():
        cmd_no = 0
        while chr((z := zone.cmd[cmd_no]).command.code) != "S":
            cmd_no += 1
            c = chr(z.command.code)
            if c == "M":
                lastroom_v = room_vnum(z.arg3)
                lastroom_r = room_vnum(z.arg3)
                lastmob_r = mob_vnum(z.arg1)
            elif c == "O":  # read an object
                lastroom_v = room_vnum(z.arg3)
                lastroom_r = room_vnum(z.arg3)
                if obj_vnum(z.arg1) == ornum:
                    send_to_char(
                        g, ch, "  [{:>5d}] {} ({:d} Max)\r\n", lastroom_v.value, room_get_name(g, lastroom_r), z.arg2
                    )
                    count += 1
            elif c == "P":  # object to object
                if obj_vnum(z.arg1) == ornum:
                    send_to_char(
                        g,
                        ch,
                        "  [{:>5d}] {} (Put in another object [{:d} Max])\r\n",
                        lastroom_v.value,
                        room_get_name(g, lastroom_r),
                        z.arg2,
                    )
                    count += 1
            elif c == "G":  # obj_to_char
                if obj_vnum(z.arg1) == ornum:
                    send_to_char(g, ch, "  [{:>5d}] {} (Given to {} [{:d}][{:d} Max])\r\n", lastroom_v.value, room_get_name(g, lastroom_r),
                                 char_get_sdesc(nn(mob_proto_of(g, lastmob_r))), nn(mob_index_of(g, lastmob_r)).vnum.value, z.arg2)  # fmt: skip
                    count += 1
            elif c == "E":  # object to equipment list
                if obj_vnum(z.arg1) == ornum:
                    send_to_char(g, ch, "  [{:>5d}] {} (Equipped to {} [{:d}][{:d} Max])\r\n", lastroom_v.value, room_get_name(g, lastroom_r),
                                 char_get_sdesc(nn(mob_proto_of(g, lastmob_r))), nn(mob_index_of(g, lastmob_r)).vnum.value, z.arg2)  # fmt: skip
                    count += 1
            elif c == "R":  # rem obj from room
                lastroom_v = room_vnum(z.arg1)
                lastroom_r = room_vnum(z.arg1)
                if obj_vnum(z.arg2) == ornum:
                    send_to_char(
                        g, ch, "  [{:>5d}] {} (Removed from room)\r\n", lastroom_v.value, room_get_name(g, lastroom_r)
                    )
                    count += 1

    if count > 0:
        send_to_char(g, ch, "@D[@nTotal counted: {}.@D]@n\r\n", add_commas(count))


def _trg_checkload(g: GameWorld, ch: char_data, tvnum: trig_vnum) -> None:
    found = False
    trnum = find_trigger(g, tvnum)
    lastroom_v = room_vnum(0)
    lastroom_r = room_vnum(0)
    lastmob_r = mob_vnum(0)
    lastobj_r = obj_vnum(0)

    if trnum is None:
        send_to_char(g, ch, "That trigger does not exist.\r\n")
        return

    proto = nn(trnum.proto)
    send_to_char(g, ch, "Checking load info for the {} trigger [{:d}] '{}':\r\n",
                 "mobile" if proto.attach_type == MOB_TRIGGER else ("object" if proto.attach_type == OBJ_TRIGGER else "room"),
                 tvnum.value, proto.name)  # fmt: skip

    for zone in g.zones.all():
        cmd_no = 0
        while chr((z := zone.cmd[cmd_no]).command.code) != "S":
            cmd_no += 1
            c = chr(z.command.code)
            if c == "M":
                lastroom_v = room_vnum(z.arg3)
                lastroom_r = room_vnum(z.arg3)
                lastmob_r = mob_vnum(z.arg1)
            elif c == "O":  # read an object
                lastroom_v = room_vnum(z.arg3)
                lastroom_r = room_vnum(z.arg3)
                lastobj_r = obj_vnum(z.arg1)
            elif c in ("P", "G", "E"):  # object to object, obj_to_char, object to equipment list
                lastobj_r = obj_vnum(z.arg1)
            elif c == "R":  # rem obj from room
                lastroom_v = room_vnum(0)
                lastroom_r = room_vnum(0)
                lastobj_r = obj_vnum(0)
                lastmob_r = mob_vnum(0)
            elif c == "T":  # trigger to something
                if trig_vnum(z.arg2) != tvnum:
                    continue
                if z.arg1 == MOB_TRIGGER:
                    send_to_char(g, ch, "mob [{:>5d}] {:<60} (zedit room {:>5d})\r\n", nn(mob_index_of(g, lastmob_r)).vnum.value,
                                 char_get_sdesc(nn(mob_proto_of(g, lastmob_r))), lastroom_v.value)  # fmt: skip
                    found = True
                elif z.arg1 == OBJ_TRIGGER:
                    send_to_char(g, ch, "obj [{:>5d}] {:<60}  (zedit room {:d})\r\n", nn(obj_index_of(g, lastobj_r)).vnum.value,
                                 obj_get_short_description(nn(obj_proto_of(g, lastobj_r))), lastroom_v.value)  # fmt: skip
                    found = True
                elif z.arg1 == WLD_TRIGGER:
                    send_to_char(
                        g, ch, "room [{:>5d}] {:<60} (zedit)\r\n", lastroom_v.value, room_get_name(g, lastroom_r)
                    )
                    found = True

    for i in g.mob_proto.vnums():
        for vnum in char_get_proto_script(nn(mob_proto_of(g, i))):
            if vnum == tvnum:
                send_to_char(
                    g,
                    ch,
                    "mob [{:>5d}] {}\r\n",
                    nn(mob_index_of(g, i)).vnum.value,
                    char_get_sdesc(nn(mob_proto_of(g, i))),
                )
                found = True

    for j in g.obj_proto.vnums():
        for vnum in obj_get_proto_script(nn(obj_proto_of(g, j))):
            if vnum == tvnum:
                send_to_char(
                    g,
                    ch,
                    "obj [{:>5d}] {}\r\n",
                    nn(obj_index_of(g, j)).vnum.value,
                    obj_get_short_description(nn(obj_proto_of(g, j))),
                )
                found = True

    for k in g.rooms.vnums():
        for vnum in nn(room_of(g, k)).proto_script:
            if vnum == tvnum:
                send_to_char(g, ch, "room[{:>5d}] {}\r\n", k.value, room_get_name(g, k))
                found = True

    if not found:
        send_to_char(g, ch, "This trigger is not attached to anything.\r\n")


@ported("do_checkloadstatus")
def do_checkloadstatus(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    kind, rest = take_arg(argument)
    number, _ = take_arg(rest)

    if not kind or not number or not is_digit(number[0]):
        send_to_char(g, ch, "Checkload <M | O | T> <vnum>\r\n")
        return
    c = lower(kind[0])
    if c == "m":
        _mob_checkload(g, ch, mob_vnum(parse_int(number)))
    elif c == "o":
        _obj_checkload(g, ch, obj_vnum(parse_int(number)))
    elif c == "t":
        _trg_checkload(g, ch, trig_vnum(parse_int(number)))


# Zone Checker code above


@ported("do_findkey")
def do_findkey(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """finds where the key to a door loads to using do_checkloadstatus()"""
    arg, _ = take_word(argument)  # not take_arg(): "in" is a valid direction

    if not arg:
        send_to_char(g, ch, "Format: findkey <dir>\r\n")
    elif (dir_ := search_block(arg, dirs, False)) >= 0 or (dir_ := search_block(arg, abbr_dirs, False)) >= 0:
        ex = char_get_exit(g, ch, dir_)
        if ex is None:
            send_to_char(g, ch, "There's no exit in that direction!\r\n")
        elif (key := ex.key) is None or key == obj_vnum(0):
            send_to_char(g, ch, "There's no key for that exit.\r\n")
        else:
            buf = str_format("obj {:d}", key.value)
            do_checkloadstatus(g, ch, buf, 0, 0)
    else:
        send_to_char(g, ch, "What direction is that?!?\r\n")


@ported("do_spells")
def do_spells(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    send_to_char(g, ch, "The following spells are in the game:\r\n")

    qend = 0
    for i in range(MAX_SPELLS):
        if g.spell_info[i].name == unused_spellname:  # This is valid.
            continue
        send_to_char(g, ch, "{:>18}", g.spell_info[i].name)
        if qend % 4 == 3:
            send_to_char(g, ch, "\r\n")
        qend += 1
    if qend % 4 != 0:
        send_to_char(g, ch, "\r\n")


@ported("do_audit")
def do_audit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    def report(problem: str) -> None:
        send_to_char(g, ch, "{}\r\n", problem)

    problems = world_audit(g, report)

    send_to_char(g, ch, "World audit: {:d} problem{} found.\r\n", problems, "" if problems == 1 else "s")
