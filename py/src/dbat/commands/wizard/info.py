"""The god commands that inspect the world, as libs/dbat/src/commands/wizard/info.cpp: finddoor, vnum, stat, varstat,
vstat, date, last, show, plist, zcheck, checkload, findkey, spells and audit."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable

from dbat.commands.act_item import check_insidebag
from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import find_char, find_player, reject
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
    POS_RESTING,
    POS_SLEEPING,
    ROOM_ID_BASE,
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
    AffFlag,
    BodyPart,
    FindFlag,
    MobFlag,
    PindexFlag,
    RoomFlag,
    WearFlag,
    abbr_dirs,
    admin_level_names,
    apply_types,
    armor_type,
    connected_types,
    crit_type,
    dirs,
    drinks,
    genders,
    item_types,
    material_names,
    position_types,
    sector_types,
    size_names,
    weapon_type,
)
from dbat.db.house import hcontrol_list_houses
from dbat.db.objsave import Crash_listrent
from dbat.db.players.index import player_name_or
from dbat.db.players.pfile import load_char
from dbat.dg import uids as dg_find
from dbat.dg.wizard import name_of_uid, stat_character_scripts, stat_object_scripts, stat_room_scripts
from dbat.entities import Character, MobPrototype, MobTemplate, Object, ObjectTemplate, Room, Zone
from dbat.entities.assemblies import assemblyListToChar
from dbat.entities.character_utils import (
    find_zone,
    mob_proto_of,
)
from dbat.entities.characters import clear_char, read_mobile, vnum_mobile
from dbat.entities.flags import has_flag
from dbat.entities.game_world import game_now
from dbat.entities.iterate import (
    room_contents,
    room_people,
)
from dbat.entities.objects import (
    obj_get_vnum,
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
    room_get_dir_option,
    room_get_name,
    room_get_zone,
    room_of,
)
from dbat.entities.world_audit import world_audit
from dbat.io.reader import scan_ints, scan_range
from dbat.name_table import type_name
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.oasis_list import print_zone
from dbat.skills import UNUSED_LABEL, label_of
from dbat.structs import (
    GameWorld,
    extra_descr_data,
    id_list,
    mob_vnum,
    obj_vnum,
    player_special_data,
    room_vnum,
    trig_vnum,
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
from dbat.util.asserts import nn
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


def _next_char_in_room(g: GameWorld, room: Room, k: Character) -> bool:
    """Whether someone follows k among the people in its room, as char_next_in_room() finds them."""
    nxt = room.people.after(k.id)
    return nxt != 0 and g.characters.find(nxt) is not None


def _next_obj_in(g: GameWorld, lst: id_list, j: Object) -> bool:
    """Whether something follows j in the list it's in, as obj_next_in_list() finds it."""
    nxt = lst.after(j.id)
    return nxt != 0 and g.objects.find(nxt) is not None


class CmdFinddoor(Command):
    """finds the door(s) that a key goes to"""

    names = (Name("finddoor", "findd"),)
    min_position = POS_SLEEPING
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        num = 0
        vnum: obj_vnum | None = None
        obj: ObjectTemplate | None = None

        arg, _ = take_arg(argument)

        if not arg:
            ch.send("Format: finddoor <obj/vnum>\r\n")
        elif is_number(arg):
            vnum = obj_vnum(parse_int(arg))
            if obj_proto_of(g, vnum) is None:
                ch.send("There is no object with that vnum.\r\n")
                return
            obj = obj_proto_of(g, vnum)
        else:
            _, _, obj = generic_find(
                g, arg, FindFlag.OBJ_INV | FindFlag.OBJ_ROOM | FindFlag.OBJ_WORLD | FindFlag.OBJ_EQUIP, ch
            )
            if obj is None:
                ch.send("What key do you want to find a door for?\r\n")
            else:
                vnum = obj_get_vnum(g, obj)
        if vnum is not None:
            assert obj is not None
            buf = str_format("Doors unlocked by key [{:d}] {} are:\r\n", vnum.value, obj.short_description)
            for i in g.rooms.vnums():
                for d in range(NUM_OF_DIRS):
                    ex = room_get_dir_option(g, i, d)
                    if ex is not None and ex.key != obj_vnum(0) and ex.key == vnum:  # a key of 0 is passed over
                        num += 1
                        buf += str_format("[{:>3d}] Room {:d}, {} ({})\r\n", num, i.value, dirs[d], ex.keyword)
            if num > 0:
                ch.send(buf)
            else:
                ch.send("No doors were found for key [{:d}] {}.\r\n", vnum.value, obj.short_description)


# What vnum lists, by the word for it: every kind the word abbreviates is listed
_VNUM_KINDS: tuple[tuple[str, Callable[[GameWorld, str, Character], int], str], ...] = (
    ("mob", vnum_mobile, "No mobiles by that name.\r\n"),
    ("obj", vnum_object, "No objects by that name.\r\n"),
    ("mat", vnum_material, "No materials by that name.\r\n"),
    ("wtype", vnum_weapontype, "No weapon types by that name.\r\n"),
    ("atype", vnum_armortype, "No armor types by that name.\r\n"),
)


class CmdVnum(Command):
    names = ("vnum",)
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        kind, rest = take_word(argument)
        name = skip_spaces(rest)

        named = [k for k in _VNUM_KINDS if is_abbrev(kind, k[0])]
        if not kind or not name or not named:
            ch.send("Usage: vnum { atype | material | mob | obj | wtype } <name>\r\n")
            return
        for _, list_, none in named:
            if not list_(g, name, ch):
                ch.send(none)


def _trigger_target(arg1: int) -> str:
    return (
        "mobile"
        if arg1 == MOB_TRIGGER
        else ("object" if arg1 == OBJ_TRIGGER else ("room" if arg1 == WLD_TRIGGER else "????"))
    )


def _list_zone_commands_room(g: GameWorld, ch: Character, rvnum: room_vnum) -> None:
    zrnum = find_zone_by_thing(g, rvnum)
    rrnum: room_vnum | None = rvnum
    cmd_room: room_vnum | None = None
    count = 0

    if zrnum is None or room_of(g, rrnum) is None:
        ch.send("No zone information available.\r\n")
        return

    ch.send("Zone commands in this room:@y\r\n")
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
                ch.send("{}Load {}@y [@c{:d}@y], MaxMud : {:d}, MaxR : {:d}, Chance : {:d}\r\n", then, nn(mob_proto_of(g, mob_vnum(z.arg1))).short_descr, nn(mob_proto_of(g, mob_vnum(z.arg1))).vnum.value, z.arg2, z.arg4, z.arg5)  # fmt: skip
            elif c == "G":
                ch.send("{}Give it {}@y [@c{:d}@y], Max : {:d}, Chance : {:d}\r\n", then, nn(obj_proto_of(g, obj_vnum(z.arg1))).short_description, nn(obj_proto_of(g, obj_vnum(z.arg1))).vnum.value, z.arg2, z.arg5)  # fmt: skip
            elif c == "O":
                ch.send("{}Load {}@y [@c{:d}@y], Max : {:d}, MaxR : {:d}, Chance : {:d}\r\n", then, nn(obj_proto_of(g, obj_vnum(z.arg1))).short_description, nn(obj_proto_of(g, obj_vnum(z.arg1))).vnum.value, z.arg2, z.arg4, z.arg5)  # fmt: skip
            elif c == "E":
                ch.send("{}Equip with {}@y [@c{:d}@y], {}, Max : {:d}, Chance : {:d}\r\n", then, nn(obj_proto_of(g, obj_vnum(z.arg1))).short_description, nn(obj_proto_of(g, obj_vnum(z.arg1))).vnum.value, BodyPart.labels()[z.arg3], z.arg2, z.arg5)  # fmt: skip
            elif c == "P":
                ch.send("{}Put {}@y [@c{:d}@y] in {}@y [@c{:d}@y], Max : {:d}, Chance : {:d}\r\n", then, nn(obj_proto_of(g, obj_vnum(z.arg1))).short_description, nn(obj_proto_of(g, obj_vnum(z.arg1))).vnum.value, nn(obj_proto_of(g, obj_vnum(z.arg3))).short_description, nn(obj_proto_of(g, obj_vnum(z.arg3))).vnum.value, z.arg2, z.arg5)  # fmt: skip
            elif c == "R":
                ch.send("{}Remove {}@y [@c{:d}@y] from room.\r\n", then, nn(obj_proto_of(g, obj_vnum(z.arg2))).short_description, nn(obj_proto_of(g, obj_vnum(z.arg2))).vnum.value)  # fmt: skip
            elif c == "D":
                ch.send("{}Set door {} as {}.\r\n", then, dirs[z.arg2], ("closed" if z.arg3 == 1 else "locked") if z.arg3 else "open")  # fmt: skip
            elif c == "T":
                ch.send("{}Attach trigger @c{}@y [@c{:d}@y] to {}\r\n", then, nn(g.trigger_prototypes.find(trig_vnum(z.arg2))).name, z.arg2, _trigger_target(z.arg1))  # fmt: skip
            elif c == "V":
                ch.send("{}Assign global {}:{:d} to {} = {}\r\n", then, z.sarg1, z.arg2, _trigger_target(z.arg1), z.sarg2)  # fmt: skip
            else:
                ch.send("<Unknown Command>\r\n")
        subcmd += 1
    ch.send("@n")
    if not count:
        ch.send("None!\r\n")


def _do_stat_room(g: GameWorld, ch: Character) -> None:
    rm = nn(room_of(g, ch.in_room))

    ch.send("Room name: @c{}@n\r\n", rm.name)

    buf2 = type_name(sector_types, rm.sector_type)
    ch.send("Zone: [{:>3d}], VNum: [@g{:>5d}@n], RNum: [{:>5d}], IDNum: [{:>5d}], Type: {}\r\n", nn(rm.zone).number.value, rm.number.value, raw_or_none(ch.in_room), rm.number.value + ROOM_ID_BASE, buf2)  # fmt: skip

    buf2 = rm.room_flags.label_list() or "None "
    ch.send("Room Damage: {:d}, Room Effect: {:d}\r\n", rm.dmg, rm.geffect)
    ch.send("SpecProc: {}, Flags: {}\r\n", "None" if rm.func is None else "Exists", buf2)

    ch.send("Description:\r\n{}", rm.description or "  None.\r\n")

    if rm.ex_description:
        ch.send("Extra descs:")
        for desc in rm.ex_description:
            ch.send(" [@c{}@n]", desc.keyword)
        ch.send("\r\n")

    ch.send("Chars present:")
    column = 14  # ^^^ strlen ^^^
    found = 0
    for k in room_people(g, rm):
        if not ch.can_see(k):
            continue

        column += ch.send("{} @y{}@n({})", "," if found else "", k.display_name(), "PC" if not k.is_npc() else ("NPC" if not k.is_mob() else "MOB"))  # fmt: skip
        found += 1
        if column >= 62:
            ch.send("{}\r\n", "," if _next_char_in_room(g, rm, k) else "")
            found = 0
            column = 0

    if rm.contents:
        ch.send("Contents:@g")
        column = 9  # ^^^ strlen ^^^

        found = 0
        for j in room_contents(g, rm):
            if not ch.can_see_object(j):
                continue

            column += ch.send("{} {}", "," if found else "", j.short_description)
            found += 1
            if column >= 62:
                ch.send("{}\r\n", "," if _next_obj_in(g, rm.contents, j) else "")
                found = 0
                column = 0
        ch.send("@n")

    for i in range(NUM_OF_DIRS):
        ex = rm.dir_option[i]
        if ex is None:
            continue

        buf1 = " @cNONE@n" if ex.to_room is None else str_format("@c{:>5d}@n", raw_or_none(ex.to_room))

        buf2 = ex.exit_info.mask_label_list() or "None "

        ch.send("Exit @c{:<5}@n:  To: [{}], Key: [{:>5d}], Keywrd: {}, Type: {}\r\n  DC Lock: [{:>2d}], DC Hide: [{:>2d}], DC Skill: [{:>4}], DC Move: [{:>2d}]\r\n{}", dirs[i], buf1, raw_or_none(ex.key), ex.keyword or "None", buf2, ex.dclock, ex.dchide, "None" if ex.dcskill is None else ex.dcskill.label, ex.dcmove, ex.general_description or "  No exit description.\r\n")  # fmt: skip

    # check the room for a script
    stat_room_scripts(g, ch, rm)

    _list_zone_commands_room(g, ch, rm.number)


def _do_stat_object(g: GameWorld, ch: Character, j: Object) -> None:
    vnum = raw_or_none(obj_get_vnum(g, j))  # printed: -1 for one with no prototype
    if j.lload > 0:
        ch.send("LOADED DROPPED: [{}]\r\n", asctime_text(j.lload))
    if obj_get_vnum(g, j) == obj_vnum(65):
        ch.send("Healing Tank Charge Level: [{:d}]\r\n", j.healcharge)
    ch.send("Name: '{}', Keywords: {}, Size: {}\r\n", j.short_description or "<None>", j.name, size_names[j.size])  # fmt: skip

    buf = type_name(item_types, j.type_flag)
    ch.send("VNum: [@g{:>5d}@n], RNum: [{:>5d}], Idnum: [{:>5d}], Type: {}, SpecProc: {}\r\n", vnum, raw_or_none(j.item_number), j.id, buf, "Exists" if j.special_procedure() else "None")  # fmt: skip

    generation = j.generation
    ch.send("Generation time: @g{}@nUnique ID: @g{:d}@n\r\n", asctime_text(generation) + "\n", j.unique_id)

    ch.send("Object Hit Points: [ @g{:>3d}@n/@g{:>3d}@n]\r\n", j.value[VAL_ALL_HEALTH], j.value[VAL_ALL_MAXHEALTH])  # fmt: skip

    ch.send("Object loaded in room: @y{:d}@n\r\n", raw_or_none(j.room_loaded))

    ch.send("Object Material: @y{}@n\r\n", material_names[j.value[(7)]])

    sitter = j.sitting
    if sitter is not None:
        ch.send("HOLDING: {}\r\n", sitter.display_name())

    if j.ex_description:
        ch.send("Extra descs:")
        for desc in j.ex_description:
            ch.send(" [@g{}@n]", desc.keyword)
        ch.send("\r\n")

    buf = j.wear_flags.label_list() or "None "
    ch.send("Can be worn on: {}\r\n", buf)

    buf = j.bitvector.label_list() or "None "
    ch.send("Set char bits : {}\r\n", buf)

    buf = j.extra_flags.label_list() or "None "
    ch.send("Extra flags   : {}\r\n", buf)

    ch.send("Weight: {:d}, Value: {:d}, Cost/day: {:d}, Timer: {:d}, Min Level: {:d}\r\n", j.weight, j.cost, j.cost_per_day, j.timer, j.level)  # fmt: skip

    ch.send("In room: {:d} ({}), ", raw_or_none(j.in_room), "Nowhere" if j.in_room is None else room_get_name(g, j.in_room))  # fmt: skip

    # NOTE: In order to make it this far, we must already be able to see the character holding the object. Therefore,
    # we do not need CAN_SEE().
    ch.send("In object: {}, ", j.in_obj.short_description if j.in_obj is not None else "None")
    ch.send("Carried by: {}, ", j.carried_by.display_name() if j.carried_by is not None else "Nobody")
    ch.send("Worn by: {}\r\n", j.worn_by.display_name() if j.worn_by is not None else "Nobody")

    t = j.type_flag
    if t == ITEM_LIGHT:
        if j.value[VAL_LIGHT_HOURS] == -1:
            ch.send("Hours left: Infinite\r\n")
        else:
            ch.send("Hours left: [{:d}]\r\n", j.value[VAL_LIGHT_HOURS])
    elif t == ITEM_SCROLL:
        ch.send("Spell: (Level {:d}) {}\r\n", j.value[VAL_SCROLL_LEVEL], skill_name(j.value[VAL_SCROLL_SPELL1]))  # fmt: skip
    elif t == ITEM_POTION:
        ch.send("Spells: (Level {:d}) {}, {}, {}\r\n", j.value[VAL_POTION_LEVEL], skill_name(j.value[VAL_POTION_SPELL1]), skill_name(j.value[VAL_POTION_SPELL2]), skill_name(j.value[VAL_POTION_SPELL3]))  # fmt: skip
    elif t in (ITEM_WAND, ITEM_STAFF):
        ch.send("Spell: {} at level {:d}, {:d} (of {:d}) charges remaining\r\n", skill_name(j.value[VAL_STAFF_SPELL]), j.value[VAL_STAFF_LEVEL], j.value[VAL_STAFF_CHARGES], j.value[VAL_STAFF_MAXCHARGES])  # fmt: skip
    elif t == ITEM_WEAPON:
        ch.send("Weapon Type: {}, Todam: {:d}d{:d}, Message type: {:d}\r\n", weapon_type[j.value[VAL_WEAPON_SKILL]], j.value[VAL_WEAPON_DAMDICE], j.value[VAL_WEAPON_DAMSIZE], j.value[VAL_WEAPON_DAMTYPE])  # fmt: skip
        ch.send(
            "Average damage per round {:.1f}\r\n",
            ((j.value[VAL_WEAPON_DAMSIZE] + 1) / 2.0) * j.value[VAL_WEAPON_DAMDICE],
        )
        ch.send("Crit type: {}, Crit range: {:d}-20\r\n", crit_type[j.value[(6)]], 20 - j.value[(8)])
    elif t == ITEM_ARMOR:
        ch.send(
            "Armor Type: {}, AC-apply: [{:d}]\r\n", armor_type[j.value[VAL_ARMOR_SKILL]], j.value[VAL_ARMOR_APPLYAC]
        )
        ch.send("Max dex bonus: {:d}, Armor penalty: {:d}, Spell failure: {:d}\r\n", j.value[VAL_ARMOR_MAXDEXMOD], j.value[VAL_ARMOR_CHECK], j.value[VAL_ARMOR_SPELLFAIL])  # fmt: skip
    elif t == ITEM_TRAP:
        ch.send("Spell: {:d}, - Hitpoints: {:d}\r\n", j.value[VAL_TRAP_SPELL], j.value[VAL_TRAP_HITPOINTS])
    elif t == ITEM_CONTAINER:
        buf = j.container_flags().mask_label_list() or "None "
        ch.send("Weight capacity: {:d}, Lock Type: {}, Key Num: {:d}, Corpse: {}\r\n", j.value[VAL_CONTAINER_CAPACITY], buf, j.value[VAL_CONTAINER_KEY], _yesno(j.value[VAL_CONTAINER_CORPSE]))  # fmt: skip
    elif t in (ITEM_DRINKCON, ITEM_FOUNTAIN):
        buf = type_name(drinks, j.value[VAL_DRINKCON_LIQUID])
        ch.send("Capacity: {:d}, Contains: {:d}, Poisoned: {}, Liquid: {}\r\n", j.value[VAL_DRINKCON_CAPACITY], j.value[VAL_DRINKCON_HOWFULL], _yesno(j.value[VAL_DRINKCON_POISON]), buf)  # fmt: skip
    elif t == ITEM_NOTE:
        ch.send("Tongue: {:d}\r\n", j.value[VAL_NOTE_LANGUAGE])
    elif t == ITEM_KEY:
        pass  # Nothing
    elif t == ITEM_FOOD:
        ch.send("Makes full: {:d}, Poisoned: {}\r\n", j.value[VAL_FOOD_FOODVAL], _yesno(j.value[VAL_FOOD_POISON]))
    elif t == ITEM_MONEY:
        ch.send("Coins: {:d}\r\n", j.value[VAL_MONEY_SIZE])
    else:
        ch.send("Values 0-12: [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}] [{:d}]\r\n", *(j.value[n] for n in range(12)))  # fmt: skip

    # I deleted the "equipment status" code from here because it seemed more or less useless and just takes up
    # valuable screen space.

    if j.contains:
        ch.send("\r\nContents:@g")
        column = 9  # ^^^ strlen ^^^

        found = 0
        for j2 in j.inventory:
            column += ch.send("{} {}", "," if found else "", j2.short_description)
            found += 1
            if column >= 62:
                ch.send("{}\r\n", "," if _next_obj_in(g, j.contains, j2) else "")
                found = 0
                column = 0
        ch.send("@n")

    found = 0
    ch.send("Affections:")
    for i in range(MAX_OBJ_AFFECT):
        aff = j.affected[i]
        if aff.modifier:
            buf = type_name(apply_types, aff.location)
            ch.send("{} {:+d} to {}", "," if found else "", aff.modifier, buf)
            found += 1
            if aff.location == APPLY_FEAT:
                ch.send(" ({})", g.feat_list[aff.specific].name)
            elif aff.location == APPLY_SKILL:
                ch.send(" ({})", label_of(aff.specific))
    if not found:
        ch.send(" None")

    ch.send("\r\n")

    # check the object for a script
    stat_object_scripts(g, ch, j)


def _do_stat_character(g: GameWorld, ch: Character, k: Character) -> None:
    found = 0

    if k.is_npc():
        ch.send("LOADED AT: [{}]\r\n", asctime_text(k.lastpl))
    buf = type_name(genders, k.sex)
    ch.send("{} {} '{}'  IDNum: [{:>5d}], In room [{:>5d}], Loadroom : [{:>5d}]\r\n", buf, "PC" if not k.is_npc() else ("NPC" if not k.is_mob() else "MOB"), k.display_name(), k.id if k.is_npc() else k.idnum, raw_or_none(k.in_room), raw_or_none(k.hometown) if k.is_npc() else raw_or_none(k.load_room))  # fmt: skip

    ch.send("DROOM: [{:>5d}]\r\n", raw_or_none(k.droom))
    if k.is_mob():
        # none: "(null)", once
        buf = str_format(", Master: {}", player_name_or(g, k.master_id, "")) if k.master_id > -1 else ""
        ch.send("Keyword: {}, VNum: [{:>5d}], RNum: [{:>5d}]{}\r\n", k.name, raw_or_none(k.mob_vnum()), raw_or_none(k.nr), buf)  # fmt: skip
    else:
        ch.send("Title: {}\r\n", k.title or "<None>")

    ch.send("L-Des: {}@n", k.long_descr or "<None>\r\n")
    buf = class_desc_str(k, 1, False) if g.config_info.advance.allow_multiclass else str_format("{}", k.sensei_name())
    buf2 = str_format("{}", k.true_race_name())
    ch.send("Class: {}, Race: {}, Lev: [@y{:>2d}({:d}HD+{:d}cl+{:d})@n], XP: [@y{:d}@n]\r\n", buf, buf2, k.total_level(), k.race_level, k.level, k.level_adj, k.exp)  # fmt: skip

    if not k.is_npc():
        created = asctime_text(k.time.created)[:10]
        logon = asctime_text(k.time.logon)[:10]

        ch.send("Created: [{}], Last Logon: [{}], Played [{:d}h {:d}m], Age [{:d}]\r\n", created, logon, k.time.played // 3600, k.time.played % 3600 // 60, k.age().year)  # fmt: skip

        if k.desc is not None:
            ch.send("@YOwned by User@D: [@C{}@D]@n\r\n", k.account_name())
        else:
            ch.send("@YOwned by User@D: [@C{}@D]@n\r\n", k.loguser)
        if not k.is_npc():
            ch.send("@RCharacter Deaths@D: @r{:d}@n\r\n", k.dcount)

        ch.send("Hometown: [{:d}], Align: [{:>4d}]", raw_or_none(k.hometown), k.alignment)

        # Display OLC zone for immorts
        if k.admlevel >= ADMLVL_BUILDER:
            olc_zone = k.olc_zone
            if olc_zone == AEDIT_PERMISSION:
                ch.send(", OLC[@cActions@n]")
            elif olc_zone == HEDIT_PERMISSION:
                ch.send(", OLC[@cHedit@n]")
            elif olc_zone is None:
                ch.send(", OLC[@cOFF@n]")
            else:
                ch.send(", OLC: [@c{:d}@n]", olc_zone.value)
        ch.send("\r\n")
    ch.send("Str: [@c{:d}@n]  Int: [@c{:d}@n]  Wis: [@c{:d}@n]  Dex: [@c{:d}@n]  Con: [@c{:d}@n]  Cha: [@c{:d}@n]\r\n", k.aff_abils.str, k.aff_abils.intel, k.aff_abils.wis, k.aff_abils.dex, k.aff_abils.con, k.aff_abils.cha)  # fmt: skip

    ch.send("PL :[@g{:>12}@n]  KI :[@g{:>12}@n]  ST :[@g{:>12}@n]\r\n", add_commas(k.current_power_level()), add_commas(k.current_ki()), add_commas(k.current_stamina()))  # fmt: skip
    ch.send("MPL:[@g{:>12}@n]  MKI:[@g{:>12}@n]  MST:[@g{:>12}@n]\r\n", add_commas(k.effective_maximum_power_level()), add_commas(k.maximum_ki()), add_commas(k.maximum_stamina()))  # fmt: skip
    ch.send("BPL:[@g{:>12}@n]  BKI:[@g{:>12}@n]  BST:[@g{:>12}@n]\r\n", add_commas(k.basepl), add_commas(k.baseki), add_commas(k.basest))  # fmt: skip
    ch.send("LF :[@g{:>12}@n]  MLF:[@g{:>12}@n]  LFP:[@g{:>3d}@n]\r\n", add_commas(k.current_life_force()), add_commas(k.maximum_life_force()), k.lifeperc)  # fmt: skip

    if k.admlevel:
        ch.send("Admin Level: [@y{:d} - {}@n]\r\n", k.admlevel, admin_level_names[k.admlevel])

    ch.send("Coins: [{:>9d}], Bank: [{:>9d}] (Total: {:d})\r\n", k.gold, k.bank_gold, k.gold + k.bank_gold)  # fmt: skip

    ch.send("Armor: [{:d} ]\r\n", k.armor)

    buf = type_name(position_types, k.position)
    fighting = k.fighting
    ch.send("Pos: {}, Fighting: {}", buf, fighting.display_name() if fighting is not None else "Nobody")

    desc = k.desc
    if desc is not None:
        buf = type_name(connected_types, desc.connected)
        ch.send(", Connected: {}", buf)

    if k.is_npc():
        buf = type_name(position_types, k.mob_specials.default_pos)
        ch.send(", Default position: {}\r\n", buf)
        buf = k.mob_flags.label_list() or "None "
        ch.send("NPC flags: @c{}@n\r\n", buf)
    else:
        ch.send(", Idle Timer (in tics) [{:d}]\r\n", k.timer)

        buf = k.player_flags().label_list() or "None "
        ch.send("PLR: @c{}@n\r\n", buf)

        buf = k.preferences().label_list() or "None "
        ch.send("PRF: @g{}@n\r\n", buf)

    if k.is_mob():
        damsize = k.mob_specials.damsizedice
        damno = k.mob_specials.damnodice
        ch.send("Mob Spec-Proc: {}, NPC Bare Hand Dam: {:d}d{:d}\r\n", "Exists" if nn(mob_proto_of(g, k.nr)).func else "None", damno, damsize)  # fmt: skip
        ch.send("Average damage per round {:.1f} ({:.1f} [BHD] + {:d} [STR MOD])\r\n", ((damsize + 1) / 2.0) * damno + ability_mod_value(k.aff_abils.str), ((damsize + 1) / 2.0) * damno, ability_mod_value(k.aff_abils.str))  # fmt: skip

    counts = 0
    i = 0
    for item in k.inventory:
        counts += check_insidebag(g, item, 0.5)
        counts += 1
        i += 1
    total = counts
    total += i
    i2 = 0
    for i in range(NUM_WEARS):
        eq = k.worn[i]
        if eq is not None:
            i2 += 1
            total += check_insidebag(g, eq, 0.5) + 1
    ch.send("Carried: weight: {:d}, Total Items (includes bagged items): {:d}, EQ: {:d}\r\n", k.carry_weight, total, i2)

    if not k.is_npc():
        ch.send("Hunger: {:d}, Thirst: {:d}, Drunk: {:d}\r\n", k.condition(HUNGER), k.condition(THIRST), k.condition(DRUNK))  # fmt: skip

    master = k.master
    column = ch.send("Master is: {}, Followers are:", master.display_name() if master is not None else "<none>")
    if not k.follower_ids:
        ch.send(" <none>\r\n")
    else:
        followers = list(k.followers)
        for n, f in enumerate(followers):
            column += ch.send("{} {}", "," if found else "", f.name_seen_by(ch))
            found += 1
            if column >= 62:
                ch.send("{}\r\n", "," if n + 1 < len(followers) else "")
                found = 0
                column = 0
        if column != 0:
            ch.send("\r\n")

    chair = k.sits
    if chair is not None:
        ch.send("Is on: {}@n\r\n", chair.short_description)

    # Showing the bitvector
    buf = k.affected_by.label_list() or "None "
    ch.send("AFF: @y{}@n\r\n", buf)

    # Routine to show what spells a char is affected by
    for aff in k.affected:
        ch.send("SPL: ({:>3d}hr) @c{:<21}@n ", aff.duration + 1, skill_name(aff.type))

        if aff.modifier:
            ch.send("{:+d} to {}", aff.modifier, apply_types[aff.location])

        if aff.bitvector != AffFlag.DONTUSE:
            if aff.modifier:
                ch.send(", ")

            buf = AffFlag.labels()[aff.bitvector.bit]
            ch.send("sets {}", buf)
        ch.send("\r\n")

    # check mobiles for a script
    if k.is_npc():
        stat_character_scripts(g, ch, k)
        if k.memory:
            ch.send("Script memory:\r\n  Remember             Command\r\n")
            for mem in k.memory:
                mc = dg_find.character_by_uid(g, dg_find.Uid(dg_find.UidKind.CHARACTER, mem.id))
                if mc is None:
                    ch.send("  ** Corrupted!\r\n")
                elif mem.cmd:
                    ch.send("  {:<20.20}{}\r\n", mc.display_name(), mem.cmd)
                else:
                    ch.send("  {:<20.20} <default>\r\n", mc.display_name())
    else:
        track = 0

        ch.send("Bonuses/Negatives:\r\n")

        for x in range(30):
            if k.bonuses[x] > 0:
                ch.send("@c{}@n\n" if x < 15 else "@r{}@n\n", _TRAIT_NAMES[x])
                track += 1
        if track <= 0:
            ch.send("@wNone.@n\r\n")
        ch.send("To see player variables use varstat now.\r\n")


class CmdVarstat(Command):
    names = (Name("varstat", "varst"),)
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        vict = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_WORLD)
        if vict is None:
            ch.send("That player is not in the game.\r\n")
            return
        if vict.is_npc():
            ch.send("Just use stat for an NPC\r\n")
            return
        # Display their global variables
        sc = vict.script
        if sc is not None and not sc.global_vars.empty():
            ch.send("{}'s Global Variables:\r\n", vict.display_name())

            # currently, variable context for players is always 0, so it is not displayed here. in the future, this might
            # change
            for tv in sc.global_vars:
                if tv.value[:1] == chr(UID_CHAR):
                    ch.send("    {:>10}:  [UID]: {}\r\n", tv.name, name_of_uid(g, tv.value))
                else:
                    ch.send("    {:>10}:  {}\r\n", tv.name, tv.value)


# stat <kind> <name>, kind by kind
def _stat_mob(g: GameWorld, ch: Character, name: str) -> None:
    if not name:
        ch.send("Stats on which mobile?\r\n")
        return
    found = find_char(g, ch, search_target(name), FindFlag.CHAR_WORLD, "No such mobile around.\r\n")
    if not reject(found, g, ch):
        assert isinstance(found, Character)
        _do_stat_character(g, ch, found)


def _stat_player(g: GameWorld, ch: Character, name: str) -> None:
    if not name:
        ch.send("Stats on which player?\r\n")
        return
    found = find_player(g, ch, search_target(name), FindFlag.CHAR_WORLD, "No such player around.\r\n")
    if not reject(found, g, ch):
        assert isinstance(found, Character)
        _do_stat_character(g, ch, found)


def _new_player_specials(g: GameWorld) -> Character:
    """A blank character with player specials, for load_char()."""
    victim = Character(g)
    clear_char(victim)
    victim.player_specials = player_special_data()
    return victim


def _stat_file(g: GameWorld, ch: Character, name: str) -> None:
    if not name:
        ch.send("Stats on which player?\r\n")
        return
    victim = get_player_vis(g, ch, search_target(name), FindFlag.CHAR_WORLD)
    if victim is not None:
        _do_stat_character(g, ch, victim)
        return
    victim = _new_player_specials(g)
    if load_char(g, name, victim) < 0:
        ch.send("There is no such player.\r\n")
        victim.free()
        return
    char_to_room(g, victim, room_vnum(0))
    if victim.admlevel > ch.admlevel:
        ch.send("Sorry, you can't do that.\r\n")
    else:
        _do_stat_character(g, ch, victim)
    victim.extract_final()


def _stat_object(g: GameWorld, ch: Character, name: str) -> None:
    if not name:
        ch.send("Stats on which object?\r\n")
        return
    obj = get_obj_vis(g, ch, search_target(name))
    if obj is not None:
        _do_stat_object(g, ch, obj)
    else:
        ch.send("No such object around.\r\n")


def _stat_zone(g: GameWorld, ch: Character, name: str) -> None:
    if not name:
        ch.send("Stats on which zone?\r\n")
    else:
        print_zone(g, ch, zone_vnum(parse_int(name)))


def _stat_room(g: GameWorld, ch: Character, name: str) -> None:
    _do_stat_room(g, ch)


def _stat_anything(g: GameWorld, ch: Character, name: str) -> None:
    """Anything by that name: worn, carried, here, then anywhere"""
    t = search_target(name)
    t.number = get_number(t)

    if (obj := get_obj_in_equip_vis(g, ch, t, ch.worn)) is not None or (
        obj := get_obj_in_list_vis(g, ch, t, ch.carrying)
    ) is not None:
        _do_stat_object(g, ch, obj)
    elif (victim := get_char_vis(g, ch, t, FindFlag.CHAR_ROOM)) is not None:
        _do_stat_character(g, ch, victim)
    elif (obj := get_obj_in_list_vis(g, ch, t, room_contents_slot(g, ch.in_room) or id_list())) is not None:
        _do_stat_object(g, ch, obj)
    elif (victim := get_char_vis(g, ch, t, FindFlag.CHAR_WORLD)) is not None:
        _do_stat_character(g, ch, victim)
    elif (obj := get_obj_vis(g, ch, t)) is not None:
        _do_stat_object(g, ch, obj)
    else:
        ch.send("Nothing around by that name.\r\n")


_STAT_KINDS: tuple[tuple[str, Callable[[GameWorld, Character, str], None]], ...] = (
    ("room", _stat_room), ("mob", _stat_mob), ("player", _stat_player), ("file", _stat_file), ("object", _stat_object),
    ("zone", _stat_zone),
)  # fmt: skip


class CmdStat(Command):
    names = ("stat",)
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        kind, rest = take_word(argument)
        name = skip_spaces(rest)

        if not kind:
            ch.send("Stats on who or what or where?\r\n")
            return
        for word, stat in _STAT_KINDS:
            if is_abbrev(kind, word):
                stat(g, ch, name)
                return
        _stat_anything(g, ch, kind)


class CmdVstat(Command):
    names = ("vstat",)
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        buf, rest = take_arg(argument)
        buf2, _ = take_arg(rest)

        if not buf or not buf2 or not is_digit(buf2[0]):
            ch.send("Usage: vstat { obj | mob } <number>\r\n")
            return
        if not is_number(buf2):
            ch.send("That's not a valid number.\r\n")
            return

        if is_abbrev(buf, "mob"):
            mr_num = mob_vnum(parse_int(buf2))
            if mob_proto_of(g, mr_num) is None:
                ch.send("There is no monster with that number.\r\n")
                return
            mob = nn(read_mobile(g, mr_num))
            char_to_room(g, mob, room_vnum(0))
            _do_stat_character(g, ch, mob)
            mob.extract()
        elif is_abbrev(buf, "obj"):
            or_num = obj_vnum(parse_int(buf2))
            if obj_proto_of(g, or_num) is None:
                ch.send("There is no object with that number.\r\n")
                return
            obj = nn(read_object(g, or_num))
            _do_stat_object(g, ch, obj)
            obj.extract()
        else:
            ch.send("That'll have to be either 'obj' or 'mob'.\r\n")


class CmdDate(Command):
    names = (Name("date", "da"),)
    priority = 10
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        self.ch.send("Current machine time: {}\r\n", asctime_text(game_now(self.g)))


class CmdUptime(Command):
    names = ("uptime",)
    priority = 10
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        g, ch = self.g, self.ch
        up = game_now(g) - g.boot_time
        d, h, m = up // 86400, up // 3600 % 24, up // 60 % 60
        ch.send("Up since {}: {:d} day{}, {:d}:{:02d}\r\n", asctime_text(g.boot_time), d, "" if d == 1 else "s", h, m)


class CmdLast(Command):
    names = ("last",)
    min_admin = ADMLVL_GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        if not arg:
            ch.send("For whom do you wish to search?\r\n")
            return

        vict = _new_player_specials(g)
        if load_char(g, arg, vict) < 0:
            ch.send("There is no such player.\r\n")
        elif vict.admlevel > ch.admlevel and ch.admlevel < ADMLVL_IMPL:
            ch.send("You are not sufficiently godly for that!\r\n")
        else:
            logon = vict.time.logon
            host = nn(vict.player_specials).host
            ch.send("[{:>5d}] [{:>2d} {} {}] {:<12} : {:<18} : {:<20}\r\n", vict.idnum, vict.total_level(), vict.race_abbreviation(), vict.sensei_abbreviation(), vict.display_name(), host if host else "(NOHOST)", asctime_text(logon) + "\n")  # fmt: skip
        vict.free()  # refused or not


def _zone_summary(g: GameWorld, zone: Zone, listall: bool) -> str:
    """single zone printing fn used by "show zone" so it's not repeated in the code 3 times ... -je, 4/6/93"""
    if listall:
        text = str_format("{:>3d} {:<30.30} By: {:<10.10} Age: {:>3d}; Reset: {:>3d} ({:>1d}); Range: {:>5d}-{:>5d}\r\n",
                          zone.number.value, zone.name, zone.builders, zone.age, zone.lifespan, zone.reset_mode,
                          zone.bot, zone.top)  # fmt: skip

        j = len(g.rooms.vnums_in(room_vnum(zone.bot), room_vnum(zone.top)))
        k = len(g.object_prototypes.vnums_in(obj_vnum(zone.bot), obj_vnum(zone.top)))
        l = len(g.mob_prototypes.vnums_in(mob_vnum(zone.bot), mob_vnum(zone.top)))  # noqa: E741 - the C++'s name

        m = count_shops(g, vnum_range(zone.bot, zone.top))

        n = len(g.trigger_prototypes.vnums_in(trig_vnum(zone.bot), trig_vnum(zone.top)))

        o = count_guilds(g, vnum_range(zone.bot, zone.top))

        text += str_format("       Zone stats:\r\n       ---------------\r\n         Rooms:    {:>2d}\r\n         Objects:  {:>2d}\r\n         Mobiles:  {:>2d}\r\n         Shops:    {:>2d}\r\n         Triggers: {:>2d}\r\n         Guilds:   {:>2d}\r\n",
                           j, k, l, m, n, o)  # fmt: skip
        return text

    return str_format("{:>3d} {} By: {:<10.10} Range: {:>5d}-{:>5d}\r\n", zone.number.value,
                      printf_width(zone.name, count_color_chars(zone.name) + 30, True), zone.builders, zone.bot, zone.top)  # fmt: skip


def _show_zones(g: GameWorld, ch: Character, value: str) -> None:
    buf = ""
    if value == ".":
        buf = _zone_summary(g, nn(room_get_zone(g, ch.in_room)), True)
    elif value and is_number(value):
        zone = find_zone(g, zone_vnum(parse_int(value)))
        if zone is None:
            ch.send("That is not a valid zone.\r\n")
            return
        buf = _zone_summary(g, zone, True)
    else:
        for zone in g.zones.all():
            buf += _zone_summary(g, zone, False)
    ch.send(buf)


def _show_player(g: GameWorld, ch: Character, value: str) -> None:
    if not value:
        ch.send("A name would help.\r\n")
        return
    vict = _new_player_specials(g)
    if load_char(g, value, vict) < 0:
        ch.send("There is no such player.\r\n")
        vict.free()
        return
    ch.send("Player: {:<12} ({}) [{:>2d} {} {}]\r\n", vict.display_name(), genders[vict.sex], vict.total_level(), vict.sensei_abbreviation(), vict.race_abbreviation())  # fmt: skip
    ch.send("Au: {:<8d}  Bal: {:<8d}  Exp: {:d}  Align: {:<5d}\r\n", vict.gold, vict.bank_gold, vict.exp, vict.alignment)  # fmt: skip
    if g.config_info.advance.allow_multiclass:
        ch.send("Class ranks: {}\r\n", class_desc_str(vict, 1, False))

    ch.send("Started: {:<20.16}  ", asctime_text(vict.time.created))
    ch.send("Last: {:<20.16}  Played: {:>3d}h {:>2d}m\r\n", asctime_text(vict.time.logon), vict.time.played // 3600, vict.time.played // 60 % 60)  # fmt: skip
    vict.free()


def _show_rent(g: GameWorld, ch: Character, value: str) -> None:
    if not value:
        ch.send("A name would help.\r\n")
        return
    Crash_listrent(g, ch, value)


def _show_stats(g: GameWorld, ch: Character, value: str) -> None:
    players = connected = mobiles = 0
    for tch in g.each_character():
        if tch.is_npc():
            mobiles += 1
        elif ch.can_see(tch):
            players += 1
            if tch.desc is not None:
                connected += 1
    objects = sum(1 for _ in g.each_object())
    ch.send("             @D---   @CCore Stats   @D---\r\n  @Y{:>5d}@W players in game  @y{:>5d}@W connected\r\n  @Y{:>5d}@W registered\r\n  @Y{:>5d}@W mobiles          @y{:>5d}@W prototypes\r\n  @Y{:>5d}@W objects          @y{:>5d}@W prototypes\r\n  @Y{:>5d}@W rooms            @y{:>5d}@W zones\r\n  @Y{:>5d}@W triggers\r\n  @Y{:>5d}@W large bufs\r\n  @Y{:>5d}@W buf switches     @y{:>5d}@W overflows\r\n             @D--- @CMiscellaneous  @D---\r\n  @Y{:>5}@W Mob ki attacks this boot\r\n  @Y{:>5}@W Asssassins Generated@n\r\n  @Y{:>5d}@W Wish Selfishness Meter@n\r\n", players, connected, g.top_of_p_table + 1, mobiles, len(g.mob_prototypes), objects, len(g.object_prototypes), len(g.rooms), len(g.zones), len(g.trigger_prototypes), g.buf_largecount, g.buf_switches, g.buf_overflows, add_commas(g.mob_specials_used), add_commas(g.number_of_assassins), g.SELFISHMETER)  # fmt: skip


def _show_errors(g: GameWorld, ch: Character, value: str) -> None:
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
            if ex.to_room is None and not ex.general_description:
                k += 1
                buf += str_format(
                    "{:>2d}: (Nowhere) [{:>5d}] {}{} ({})\r\n",
                    k,
                    r.value,
                    printf_width(name, count_color_chars(name) + 40, True),
                    CCNRM(g, ch, C_BRI),
                    dirs[dir_],
                )
    ch.send(buf)


def _show_flagged_rooms(title: str, flag: RoomFlag) -> Callable[[GameWorld, Character, str], None]:
    def show(g: GameWorld, ch: Character, value: str) -> None:
        buf = title
        count = 0
        for r in g.rooms.vnums():
            if has_flag(room_of(g, r), flag):
                count += 1
                buf += str_format("{:>2d}: [{:>5d}] {}\r\n", count, r.value, room_get_name(g, r))
        ch.send(buf)

    return show


def _show_houses(g: GameWorld, ch: Character, value: str) -> None:
    hcontrol_list_houses(g, ch)


def _show_snoop(g: GameWorld, ch: Character, value: str) -> None:
    count = 0
    ch.send("People currently snooping:\r\n--------------------------\r\n")
    for d in g.each_connection():
        if d.snooping is None or d.character is None:
            continue
        if d.connected != CON_PLAYING or ch.admlevel < d.character.admlevel:
            continue
        if not ch.can_see(d.character) or d.character.in_room is None:
            continue
        count += 1
        ch.send("{:<10} - snooped by {}.\r\n", nn(d.snooping.character).display_name(), d.character.display_name())
    if count == 0:
        ch.send("No one is currently snooping.\r\n")


def _show_assemblies(g: GameWorld, ch: Character, value: str) -> None:
    assemblyListToChar(g, ch)


def _show_levels(g: GameWorld, ch: Character, value: str) -> None:
    ch.send("This is not used currently.\r\n")


def _show_uniques(g: GameWorld, ch: Character, value: str) -> None:
    low, high = -1, 9999999  # a range of vnums: -1 takes those with no prototype too
    if value:
        read, low, high = scan_range(value, low, high)
        if read != 2:
            first = [low]
            if scan_ints(until_nul(value), first) != 1:
                ch.send("Usage: show uniques, show uniques [vnum], or show uniques [low-high]\r\n")
                return
            low = first[0]
            high = low
    ch.send(sprintuniques(g, obj_vnum(low), obj_vnum(high)))


def _show_affects(unit: str) -> Callable[[GameWorld, Character, str], None]:
    """Everyone affected, newest first, or the one asked about; durations in unit."""

    def show(g: GameWorld, ch: Character, value: str) -> None:
        victs: list[Character] = []
        if not value:
            victs.extend(affected for _, affected in g.affect_list.visit())
        else:
            vict = get_char_world_vis(g, ch, search_target(value))
            if vict is None:
                ch.send("Cannot find that character.\r\n")
                return
            victs.append(vict)
        if not victs:
            ch.send("None.\r\n")
            return
        text = ""
        for who in victs:
            text += str_format("Name: {}\r\n", who.display_name())
            for aff in who.affected:
                text += str_format("SPL: ({:>3d}{}) @c{:<21}@n ", aff.duration + 1, unit, skill_name(aff.type))
                if aff.modifier:
                    text += str_format("{:+d} to {}", aff.modifier, apply_types[aff.location])
                if aff.bitvector != AffFlag.DONTUSE:
                    if aff.modifier:
                        text += ", "
                    text += str_format("sets {}", AffFlag.labels()[aff.bitvector.bit])
                text += "\r\n"
        ch.send(text)

    return show


# Matched by prefix, in this order. "nothing" is there to be matched, and understood as nothing.
_SHOW_FIELDS: tuple[tuple[str, int, Callable[[GameWorld, Character, str], None] | None], ...] = (
    ("nothing", 0, None),
    ("zones", ADMLVL_IMMORT, _show_zones),
    ("player", ADMLVL_GOD, _show_player),
    ("rent", ADMLVL_GRGOD, _show_rent),
    ("stats", ADMLVL_IMMORT, _show_stats),
    ("errors", ADMLVL_IMPL, _show_errors),
    ("death", ADMLVL_GOD, _show_flagged_rooms("Death Traps\r\n-----------\r\n", RoomFlag.DEATH)),
    ("godrooms", ADMLVL_IMMORT, _show_flagged_rooms("Godrooms\r\n--------------------------\r\n", RoomFlag.GODROOM)),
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


class CmdGame(Command):
    names = (Name("game", "gam"),)
    min_position = POS_RESTING
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        rest = skip_spaces(argument)

        if not rest:
            ch.send("Game Info options:\r\n")
            shown = 0
            for name, level, _ in _SHOW_FIELDS[1:]:
                if level <= ch.admlevel:
                    shown += 1
                    ch.send("{:<15}{}", name, "\r\n" if not shown % 5 else "")
            ch.send("\r\n")
            return

        field, rest = take_arg(rest)
        value, _ = take_arg(rest)

        it = next((f for f in _SHOW_FIELDS if f[0].startswith(field)), None)
        if it is not None and ch.admlevel < it[1]:
            ch.send("You are not godly enough for that!\r\n")
            return
        if it is None or it[2] is None:
            ch.send("Sorry, I don't understand that.\r\n")
            return
        it[2](g, ch, value)


_PLIST_FORMAT = "players [minlev[-maxlev]] [-n name] [-d days] [-h hours] [-m]"


class CmdPlayers(Command):
    names = (Name("players", "play"),)
    min_admin = ADMLVL_IMPL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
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
                    ch.send("{}\r\n", _PLIST_FORMAT)
                    return
            else:
                ch.send("{}\r\n", _PLIST_FORMAT)
                return

        buf = str_format("@W[ Id] (Lv) Name         Last@n\r\n{}-----------------------------------------------{}\r\n",
                         CCCYN(g, ch, C_NRM), CCNRM(g, ch, C_NRM))  # fmt: skip

        for i in range(g.top_of_p_table + 1):
            p = g.player_table[i]
            if PindexFlag.DELETED in p.flags:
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
        ch.send(buf)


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


def _max_gold_allowed(mob: MobTemplate) -> int:
    return mob.total_level() * 3000


def _max_exp_allowed(mob: MobTemplate) -> int:
    return mob.total_level() * mob.total_level() * 120


def _obj_avg_dam(obj: ObjectTemplate) -> float:
    return ((obj.value[(2)] + 1) / 2.0) * obj.value[(1)]


# Armor class limits: the wear flag, the max. AC allowed for this body part, and a phrase for the error message
_TOTAL_WEAR_CHECKS = WearFlag.count() - 2  # minus Wield and Take
_ZARMOR = (
    (WearFlag.FINGER, 10, "Ring"), (WearFlag.NECK, 10, "Necklace"), (WearFlag.BODY, 10, "Body armor"),
    (WearFlag.HEAD, 10, "Head gear"), (WearFlag.LEGS, 10, "Legwear"), (WearFlag.FEET, 10, "Footwear"),
    (WearFlag.HANDS, 10, "Glove"), (WearFlag.ARMS, 10, "Armwear"), (WearFlag.SHIELD, 10, "Shield"),
    (WearFlag.ABOUT, 10, "Cloak"), (WearFlag.WAIST, 10, "Belt"), (WearFlag.WRIST, 10, "Wristwear"),
    (WearFlag.HOLD, 10, "Held item"), (WearFlag.PACK, 10, "Backpack item"), (WearFlag.EAR, 10, "Earring item"),
    (WearFlag.SH, 10, "Shoulder item"), (WearFlag.EYE, 10, "Eye item"),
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


class CmdZcheck(Command):
    names = ("zcheck",)
    min_admin = ADMLVL_GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        mob: MobPrototype | None = None
        found = False  # found is used as a 'send now' flag
        buf = ""

        zarg, _ = take_arg(argument)

        zrnum = room_get_zone(g, ch.in_room) if not zarg or zarg == "." else find_zone(g, zone_vnum(parse_int(zarg)))

        if zrnum is None:
            ch.send("Check what zone ?\r\n")
            return
        ch.send("Checking zone {:d}!\r\n", zrnum.number.value)

        # Check mobs
        ch.send("Checking Mobs for limits...\r\n")
        # check mobs first
        for mvnum in g.mob_prototypes.vnums():
            if find_zone_by_thing(g, nn(mob_proto_of(g, mvnum)).vnum) is zrnum:  # is mob in this zone?
                mob = nn(mob_proto_of(g, mvnum))
                if mob.name == "mob unfinished":
                    found = True
                    buf += "- Alias hasn't been set.\r\n"

                if mob.short_descr == "the unfinished mob":
                    found = True
                    buf += "- Short description hasn't been set.\r\n"

                if mob.long_descr.startswith("An unfinished mob stands here."):
                    found = True
                    buf += "- Long description hasn't been set.\r\n"

                if mob.description:
                    if mob.description.startswith("It looks unfinished."):
                        found = True
                        buf += "- Description hasn't been set.\r\n"
                    elif not mob.description.startswith("   "):
                        found = True
                        buf += "- Description hasn't been formatted. (/fi)\r\n"

                if mob.total_level() > _MAX_LEVEL_ALLOWED:
                    found = True
                    buf += str_format("- Is level {:d} (limit: 1-{:d})\r\n", mob.total_level(), _MAX_LEVEL_ALLOWED)

                # avg. dam per round of combat
                avg_dam = (mob.mob_specials.damsizedice / 2.0) * mob.mob_specials.damnodice
                if avg_dam > _MAX_MOB_DAM_ALLOWED:
                    found = True
                    buf += str_format(
                        "- average damage of {:>4.1f} is too high (limit: {:d})\r\n", avg_dam, _MAX_MOB_DAM_ALLOWED
                    )

                if mob.mob_specials.damsizedice == 1 and mob.mob_specials.damnodice == 1 and mob.total_level() == 0:
                    found = True
                    buf += str_format(
                        "- Needs to be fixed - {}Autogenerate!{}\r\n", CCYEL(g, ch, C_NRM), CCNRM(g, ch, C_NRM)
                    )

                # quirk: reads MEMORY (AGGR_GOOD | AGGR_EVIL | AGGR_NEUTRAL, 9 | 8 | 10), meant any of them
                if has_flag(mob, MobFlag.AGGRESSIVE) and has_flag(mob, MobFlag.MEMORY):
                    found = True
                    buf += "- Both aggresive and agressive to align.\r\n"

                if mob.gold > _max_gold_allowed(mob):
                    found = True
                    buf += str_format("- Set to {:d} Gold (limit : {:d}).\r\n", mob.gold, _max_gold_allowed(mob))

                if mob.exp > _max_exp_allowed(mob):
                    found = True
                    buf += str_format("- Has {:d} experience (limit: {:d})\r\n", mob.exp, _max_exp_allowed(mob))
                # quirk: reads aff_flag::tamed alone, meant aff_flag::group, aff_flag::charm or aff_flag::poison: their
                # numbers or-ed as bits, 9 | 22 | 12 is 31
                if has_flag(mob, AffFlag.TAMED):
                    found = True
                    buf += str_format("- Has illegal affection bits set ({} {} {})\r\n",
                                      "GROUP" if has_flag(mob, AffFlag.GROUP) else "",
                                      "CHARM" if has_flag(mob, AffFlag.CHARM) else "",
                                      "POISON" if has_flag(mob, AffFlag.POISON) else "")  # fmt: skip

                if has_flag(mob, MobFlag.SPEC):
                    found = True
                    buf += "- SPEC flag needs to be removed.\r\n"

                # ADDITIONAL MOB CHECKS HERE
                if found:
                    ch.send("{}[{:>5d}]{} {:<30}: {}\r\n{}", CCCYN(g, ch, C_NRM), raw_or_none(mob.mob_vnum()), CCYEL(g, ch, C_NRM), mob.display_name(), CCNRM(g, ch, C_NRM), buf)  # fmt: skip
                buf = ""
                found = False

        # Check objects
        ch.send("\r\nChecking Objects for limits...\r\n")
        for ovnum in g.object_prototypes.vnums():
            if find_zone_by_thing(g, nn(obj_proto_of(g, ovnum)).vnum) is zrnum:  # is object in this zone?
                obj = nn(obj_proto_of(g, ovnum))
                t = obj.type_flag
                if t == ITEM_MONEY:
                    value = obj.value[(1)]
                    if value > _max_gold_allowed(nn(mob)):  # quirk: the last mob checked's limit (none crashes the C++)
                        found = True
                        buf += str_format(
                            "- Is worth {:d} (money limit {:d} coins).\r\n", value, _max_gold_allowed(nn(mob))
                        )
                elif t == ITEM_WEAPON:
                    if obj.value[(3)] >= NUM_ATTACK_TYPES:
                        found = True
                        buf += str_format("- has out of range attack type {:d}.\r\n", obj.value[(3)])

                    if _obj_avg_dam(obj) > _MAX_DAM_ALLOWED:
                        found = True
                        buf += str_format("- Damroll is {:>2.1f} (limit {:d})\r\n", _obj_avg_dam(obj), _MAX_DAM_ALLOWED)
                elif t == ITEM_ARMOR:
                    ac = obj.value[(0)]
                    for j in range(_TOTAL_WEAR_CHECKS):
                        bit, ac_allowed, message = _ZARMOR[j]
                        if has_flag(obj, bit) and ac > ac_allowed:
                            found = True
                            buf += str_format("- Has AC {:d} ({} limit is {:d})\r\n", ac, message, ac_allowed)

                if not has_flag(obj, WearFlag.TAKE):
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

                if obj.action_description and obj.type_flag not in (ITEM_STAFF, ITEM_WAND, ITEM_SCROLL, ITEM_NOTE):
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
                        "- total accurcy mod {:d} out of range (limit +/-{:d}).\r\n",
                        tohit,
                        _MAX_APPLY_ACCURCY_MOD_TOTAL,
                    )

                if _unformatted(obj.ex_description):
                    found = True
                    buf += "- has unformatted extra description\r\n"
                # ADDITIONAL OBJ CHECKS HERE
                if found:
                    ch.send("[{:>5d}] {:<30}: \r\n{}", raw_or_none(obj_get_vnum(g, obj)), obj.short_description, buf)
                buf = ""
                found = False

        # Check rooms
        ch.send("\r\nChecking Rooms for limits...\r\n")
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
                if has_flag(room_of(g, i), RoomFlag.BFS_MARK):
                    buf += str_format("- Has illegal affection bits set ({} {} {} {} {})\r\n",
                                      "ATRIUM" if has_flag(room_of(g, i), RoomFlag.ATRIUM) else "",
                                      "HOUSE" if has_flag(room_of(g, i), RoomFlag.HOUSE) else "",
                                      "HCRSH" if has_flag(room_of(g, i), RoomFlag.HOUSE_CRASH) else "",
                                      "OLC" if has_flag(room_of(g, i), RoomFlag.OLC) else "",
                                      "*" if has_flag(room_of(g, i), RoomFlag.BFS_MARK) else "")  # fmt: skip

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
                    ch.send("[{:>5d}] {:<30}: \r\n{}", i.value, rm.name or "An unnamed room", buf)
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
            ch.send("More than 1/3 of the rooms are not linked.\r\n")


def _mob_checkload(g: GameWorld, ch: Character, mvnum: mob_vnum) -> None:
    count = 0
    mrnum = mvnum

    if mob_proto_of(g, mrnum) is None:
        ch.send("That mob does not exist.\r\n")
        return

    ch.send("Checking load info for the mob [{:d}] {}...\r\n", mvnum.value, nn(mob_proto_of(g, mrnum)).short_descr)

    for zone in g.zones.all():
        cmd_no = 0
        while chr((z := zone.cmd[cmd_no]).command.code) != "S":
            cmd_no += 1
            if chr(z.command.code) != "M":
                continue

            # read a mobile
            if mob_vnum(z.arg1) == mrnum:
                ch.send("  [{:>5d}] {} ({:d} MAX)\r\n", z.arg3, room_get_name(g, room_vnum(z.arg3)), z.arg2)
                count += 1
    if count > 0:
        ch.send("@D[@nTotal counted: {}.@D]@n\r\n", add_commas(count))


def _obj_checkload(g: GameWorld, ch: Character, ovnum: obj_vnum) -> None:
    count = 0
    ornum = ovnum
    lastroom_v = room_vnum(0)
    lastroom_r = room_vnum(0)
    lastmob_r = mob_vnum(0)

    if obj_proto_of(g, ornum) is None:
        ch.send("That object does not exist.\r\n")
        return

    ch.send(
        "Checking load info for the obj [{:d}] {}...\r\n", ovnum.value, nn(obj_proto_of(g, ornum)).short_description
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
                    ch.send("  [{:>5d}] {} ({:d} Max)\r\n", lastroom_v.value, room_get_name(g, lastroom_r), z.arg2)
                    count += 1
            elif c == "P":  # object to object
                if obj_vnum(z.arg1) == ornum:
                    ch.send(
                        "  [{:>5d}] {} (Put in another object [{:d} Max])\r\n",
                        lastroom_v.value,
                        room_get_name(g, lastroom_r),
                        z.arg2,
                    )
                    count += 1
            elif c == "G":  # obj_to_char
                if obj_vnum(z.arg1) == ornum:
                    ch.send("  [{:>5d}] {} (Given to {} [{:d}][{:d} Max])\r\n", lastroom_v.value, room_get_name(g, lastroom_r), nn(mob_proto_of(g, lastmob_r)).short_descr, nn(mob_proto_of(g, lastmob_r)).vnum.value, z.arg2)  # fmt: skip
                    count += 1
            elif c == "E":  # object to equipment list
                if obj_vnum(z.arg1) == ornum:
                    ch.send("  [{:>5d}] {} (Equipped to {} [{:d}][{:d} Max])\r\n", lastroom_v.value, room_get_name(g, lastroom_r), nn(mob_proto_of(g, lastmob_r)).short_descr, nn(mob_proto_of(g, lastmob_r)).vnum.value, z.arg2)  # fmt: skip
                    count += 1
            elif c == "R":  # rem obj from room
                lastroom_v = room_vnum(z.arg1)
                lastroom_r = room_vnum(z.arg1)
                if obj_vnum(z.arg2) == ornum:
                    ch.send("  [{:>5d}] {} (Removed from room)\r\n", lastroom_v.value, room_get_name(g, lastroom_r))
                    count += 1

    if count > 0:
        ch.send("@D[@nTotal counted: {}.@D]@n\r\n", add_commas(count))


def _trg_checkload(g: GameWorld, ch: Character, tvnum: trig_vnum) -> None:
    found = False
    trnum = g.trigger_prototypes.find(tvnum)
    lastroom_v = room_vnum(0)
    lastroom_r = room_vnum(0)
    lastmob_r = mob_vnum(0)
    lastobj_r = obj_vnum(0)

    if trnum is None:
        ch.send("That trigger does not exist.\r\n")
        return

    proto = trnum
    ch.send("Checking load info for the {} trigger [{:d}] '{}':\r\n", "mobile" if proto.attach_type == MOB_TRIGGER else ("object" if proto.attach_type == OBJ_TRIGGER else "room"), tvnum.value, proto.name)  # fmt: skip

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
                    ch.send("mob [{:>5d}] {:<60} (zedit room {:>5d})\r\n", nn(mob_proto_of(g, lastmob_r)).vnum.value, nn(mob_proto_of(g, lastmob_r)).short_descr, lastroom_v.value)  # fmt: skip
                    found = True
                elif z.arg1 == OBJ_TRIGGER:
                    ch.send("obj [{:>5d}] {:<60}  (zedit room {:d})\r\n", nn(obj_proto_of(g, lastobj_r)).vnum.value, nn(obj_proto_of(g, lastobj_r)).short_description, lastroom_v.value)  # fmt: skip
                    found = True
                elif z.arg1 == WLD_TRIGGER:
                    ch.send("room [{:>5d}] {:<60} (zedit)\r\n", lastroom_v.value, room_get_name(g, lastroom_r))
                    found = True

    for i in g.mob_prototypes.vnums():
        for vnum in nn(mob_proto_of(g, i)).proto_script:
            if vnum == tvnum:
                ch.send("mob [{:>5d}] {}\r\n", nn(mob_proto_of(g, i)).vnum.value, nn(mob_proto_of(g, i)).short_descr)
                found = True

    for j in g.object_prototypes.vnums():
        for vnum in nn(obj_proto_of(g, j)).proto_script:
            if vnum == tvnum:
                ch.send(
                    "obj [{:>5d}] {}\r\n", nn(obj_proto_of(g, j)).vnum.value, nn(obj_proto_of(g, j)).short_description
                )
                found = True

    for k in g.rooms.vnums():
        for vnum in nn(room_of(g, k)).proto_script:
            if vnum == tvnum:
                ch.send("room[{:>5d}] {}\r\n", k.value, room_get_name(g, k))
                found = True

    if not found:
        ch.send("This trigger is not attached to anything.\r\n")


class CmdCheckload(Command):
    names = (Name("checkload", "checkl"),)
    min_admin = ADMLVL_GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        kind, rest = take_arg(argument)
        number, _ = take_arg(rest)

        if not kind or not number or not is_digit(number[0]):
            ch.send("Checkload <M | O | T> <vnum>\r\n")
            return
        c = lower(kind[0])
        if c == "m":
            _mob_checkload(g, ch, mob_vnum(parse_int(number)))
        elif c == "o":
            _obj_checkload(g, ch, obj_vnum(parse_int(number)))
        elif c == "t":
            _trg_checkload(g, ch, trig_vnum(parse_int(number)))


# Zone Checker code above


class CmdFindkey(Command):
    """finds where the key to a door loads to using do_checkloadstatus()"""

    names = (Name("findkey", "findk"),)
    min_position = POS_SLEEPING
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_word(argument)  # not take_arg(): "in" is a valid direction

        if not arg:
            ch.send("Format: findkey <dir>\r\n")
        elif (dir_ := search_block(arg, dirs, False)) >= 0 or (dir_ := search_block(arg, abbr_dirs, False)) >= 0:
            ex = ch.exit(dir_)
            if ex is None:
                ch.send("There's no exit in that direction!\r\n")
            elif (key := ex.key) is None or key == obj_vnum(0):
                ch.send("There's no key for that exit.\r\n")
            else:
                buf = str_format("obj {:d}", key.value)
                CmdCheckload.run(ch, buf)
        else:
            ch.send("What direction is that?!?\r\n")


class CmdSpells(Command):
    names = (Name("spells", "spel"),)
    min_position = POS_RESTING
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        ch = self.ch
        ch.send("The following spells are in the game:\r\n")

        qend = 0
        for i in range(MAX_SPELLS):
            if label_of(i) == UNUSED_LABEL:  # This is valid.
                continue
            ch.send("{:>18}", label_of(i))
            if qend % 4 == 3:
                ch.send("\r\n")
            qend += 1
        if qend % 4 != 0:
            ch.send("\r\n")


class CmdAudit(Command):
    names = ("audit",)
    min_admin = ADMLVL_GOD

    def execute(self) -> None:
        g, ch = self.g, self.ch

        def report(problem: str) -> None:
            ch.send("{}\r\n", problem)

        problems = world_audit(g, report)

        ch.send("World audit: {:d} problem{} found.\r\n", problems, "" if problems == 1 else "s")
