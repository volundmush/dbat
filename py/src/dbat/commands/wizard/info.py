"""The god commands that inspect the world, as libs/dbat/src/commands/wizard/info.cpp: finddoor, vnum, stat, varstat,
vstat, date, last, show, plist, zcheck, checkload, findkey, spells and audit."""

from __future__ import annotations

from collections.abc import Callable

from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import find_char, find_player, reject
from dbat.commands.objects import check_insidebag
from dbat.consts import (
    AEDIT_PERMISSION,
    C_BRI,
    C_NRM,
    HEDIT_PERMISSION,
    MAX_SPELLS,
    ROOM_ID_BASE,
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
    AdminLevel,
    AffFlag,
    Apply,
    AttackType,
    BodyPart,
    BonusTrait,
    Condition,
    ConnectionState,
    Direction,
    FindFlag,
    ItemType,
    Liquid,
    Material,
    MobFlag,
    PindexFlag,
    Position,
    RoomFlag,
    ScriptType,
    WeaponType,
    WearFlag,
    WearSlot,
    armor_type,
    crit_type,
)
from dbat.dg import uids as dg_find
from dbat.dg.wizard import name_of_uid, stat_character_scripts, stat_object_scripts, stat_room_scripts
from dbat.entities import Character, MobPrototype, MobTemplate, Object, ObjectPrototype, ObjectTemplate, Room, Zone
from dbat.entities.assemblies import assemblyListToChar
from dbat.entities.character import PlayerSpecials
from dbat.entities.characters import clear_char, vnum_mobile
from dbat.entities.flags import has_flag
from dbat.entities.objects import (
    sprintuniques,
    vnum_armortype,
    vnum_material,
    vnum_object,
    vnum_weapontype,
)
from dbat.entities.relocate import char_to_room
from dbat.entities.room_utils import (
    room_get_dir_option,
    room_get_name,
    room_get_zone,
)
from dbat.entities.world_audit import world_audit
from dbat.entities.zone import ResetCommand
from dbat.name_table import type_name
from dbat.skills import UNUSED_LABEL, label_of
from dbat.storage.players import load_player
from dbat.storage.rent import list_rent
from dbat.structs import ExtraDescription, GameWorld, IdList
from dbat.systems.class_ import ability_mod_value, class_desc_str
from dbat.systems.guild import show_guild
from dbat.systems.houses import hcontrol_list_houses
from dbat.systems.search import (
    SearchTarget,
    generic_find,
    get_char_vis,
    get_char_world_vis,
    get_number,
    get_obj_in_equip_vis,
    get_obj_in_list_vis,
    get_obj_vis,
    get_player_vis,
)
from dbat.systems.shop import show_shops
from dbat.systems.spell_parser import skill_name
from dbat.systems.time import real_time_passed
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.cscan import scan_ints, scan_range
from dbat.util.ctype import is_digit, lower
from dbat.util.formatting import printf_digits
from dbat.util.screen import CCCYN, CCNRM, CCYEL
from dbat.util.stringutils import (
    CAP,
    add_commas,
    asctime_text,
    is_abbrev,
    is_number,
    pad_coloured,
    parse_int,
)
from dbat.vnum import mob_vnum, obj_vnum, raw_or_none, room_vnum, trig_vnum, vnum_range, zone_vnum
lazy from dbat.commands.olc import print_zone


def _yesno(a: int) -> str:
    return "YES" if a else "NO"


def _send_counted(ch: Character, text: str) -> int:
    """Sends the text, and says how long it is (colour codes and all), for a list wrapped at a column."""
    ch.send(text)
    return len(text)


def _next_char_in_room(room: Room, k: Character) -> bool:
    """Whether someone follows k among the people in its room, as char_next_in_room() finds them."""
    g = room.world
    nxt = room.people.after(k.id)
    return nxt != 0 and g.characters.find(nxt) is not None


def _next_obj_in(lst: IdList, j: Object) -> bool:
    """Whether something follows j in the list it's in, as obj_next_in_list() finds it."""
    g = j.world
    nxt = lst.after(j.id)
    return nxt != 0 and g.objects.find(nxt) is not None


class CmdFinddoor(Command):
    """finds the door(s) that a key goes to"""

    names = (Name("finddoor", "findd"),)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL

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
            if g.obj_proto(vnum) is None:
                ch.send("There is no object with that vnum.\r\n")
                return
            obj = g.obj_proto(vnum)
        else:
            _, _, obj = generic_find(
                arg, FindFlag.OBJ_INV | FindFlag.OBJ_ROOM | FindFlag.OBJ_WORLD | FindFlag.OBJ_EQUIP, ch
            )
            if obj is None:
                ch.send("What key do you want to find a door for?\r\n")
            else:
                vnum = obj.item_number
        if vnum is not None:
            assert obj is not None
            buf = f"Doors unlocked by key [{vnum.value}] {obj.short_description} are:\r\n"
            for i in g.rooms.vnums():
                for d in Direction:
                    ex = room_get_dir_option(g, i, d)
                    if ex is not None and ex.key != obj_vnum(0) and ex.key == vnum:  # a key of 0 is passed over
                        num += 1
                        buf += f"[{num:>3}] Room {i.value}, {d.label} ({ex.keyword})\r\n"
            if num > 0:
                ch.send(buf)
            else:
                ch.send(f"No doors were found for key [{vnum.value}] {obj.short_description}.\r\n")


# What vnum lists, by the word for it: every kind the word abbreviates is listed
_VNUM_KINDS: tuple[tuple[str, Callable[[str, Character], int], str], ...] = (
    ("mob", vnum_mobile, "No mobiles by that name.\r\n"),
    ("obj", vnum_object, "No objects by that name.\r\n"),
    ("mat", vnum_material, "No materials by that name.\r\n"),
    ("wtype", vnum_weapontype, "No weapon types by that name.\r\n"),
    ("atype", vnum_armortype, "No armor types by that name.\r\n"),
)


class CmdVnum(Command):
    names = ("vnum",)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        kind, rest = take_word(argument)
        name = skip_spaces(rest)

        named = [k for k in _VNUM_KINDS if is_abbrev(kind, k[0])]
        if not kind or not name or not named:
            ch.send("Usage: vnum { atype | material | mob | obj | wtype } <name>\r\n")
            return
        for _, list_, none in named:
            if not list_(name, ch):
                ch.send(none)


def _trigger_target(arg1: int) -> str:
    return (
        "mobile"
        if arg1 == ScriptType.MOB.id
        else ("object" if arg1 == ScriptType.OBJECT.id else ("room" if arg1 == ScriptType.ROOM.id else "????"))
    )


def _list_zone_commands_room(ch: Character, rvnum: room_vnum) -> None:
    g = ch.world
    zrnum = g.zone_holding(rvnum)
    rrnum: room_vnum | None = rvnum
    cmd_room: room_vnum | None = None
    count = 0

    if zrnum is None or g.room(rrnum) is None:
        ch.send("No zone information available.\r\n")
        return

    ch.send("Zone commands in this room:@y\r\n")
    subcmd = 0
    while (z := zrnum.cmd[subcmd]).command != "S":
        c = z.command
        if c in ("M", "O", "T", "V"):
            cmd_room = room_vnum(z.arg3)
        elif c in ("D", "R"):
            cmd_room = room_vnum(z.arg1)
        if cmd_room == rrnum:
            count += 1
            then = " then " if z.if_flag else ""
            line = _zone_command_line(g, z)
            ch.send("<Unknown Command>\r\n" if line is None else then + line)
        subcmd += 1
    ch.send("@n")
    if not count:
        ch.send("None!\r\n")


def _zone_command_line(g: GameWorld, z: ResetCommand) -> str | None:
    """How a zone command reads in the room's list (after its " then ", if it has one); None for an unknown one."""

    def mob(arg: int) -> str:
        proto = nn(g.mob_proto(mob_vnum(arg)))
        return f"{proto.short_descr}@y [@c{proto.vnum.value}@y]"

    def obj(arg: int) -> str:
        proto = nn(g.obj_proto(obj_vnum(arg)))
        return f"{proto.short_description}@y [@c{proto.vnum.value}@y]"

    match z.command:
        case "M":
            return f"Load {mob(z.arg1)}, MaxMud : {z.arg2}, MaxR : {z.arg4}, Chance : {z.arg5}\r\n"
        case "G":
            return f"Give it {obj(z.arg1)}, Max : {z.arg2}, Chance : {z.arg5}\r\n"
        case "O":
            return f"Load {obj(z.arg1)}, Max : {z.arg2}, MaxR : {z.arg4}, Chance : {z.arg5}\r\n"
        case "E":
            return f"Equip with {obj(z.arg1)}, {BodyPart.labels()[z.arg3]}, Max : {z.arg2}, Chance : {z.arg5}\r\n"
        case "P":
            return f"Put {obj(z.arg1)} in {obj(z.arg3)}, Max : {z.arg2}, Chance : {z.arg5}\r\n"
        case "R":
            return f"Remove {obj(z.arg2)} from room.\r\n"
        case "D":
            state = ("closed" if z.arg3 == 1 else "locked") if z.arg3 else "open"
            return f"Set door {Direction.label_of(z.arg2)} as {state}.\r\n"
        case "T":
            name = nn(g.trigger_prototypes.find(trig_vnum(z.arg2))).name
            return f"Attach trigger @c{name}@y [@c{z.arg2}@y] to {_trigger_target(z.arg1)}\r\n"
        case "V":
            return f"Assign global {z.sarg1}:{z.arg2} to {_trigger_target(z.arg1)} = {z.sarg2}\r\n"
        case _:
            return None


def _do_stat_room(ch: Character) -> None:
    g = ch.world
    rm = nn(g.room(ch.in_room))

    ch.send(f"Room name: @c{rm.name}@n\r\n")

    buf2 = rm.sector_type.label
    ch.send(
        f"Zone: [{nn(rm.zone).number.value:>3}], VNum: [@g{rm.number.value:>5}@n], RNum: "
        f"[{raw_or_none(ch.in_room):>5}], IDNum: [{rm.number.value + ROOM_ID_BASE:>5}], Type: {buf2}\r\n"
    )

    buf2 = rm.room_flags.label_list() or "None "
    ch.send(f"Room Damage: {rm.dmg}, Room Effect: {rm.geffect}\r\n")
    ch.send(f"SpecProc: {'None' if rm.func is None else 'Exists'}, Flags: {buf2}\r\n")

    ch.send(f"Description:\r\n{rm.description or '  None.\r\n'}")

    if rm.ex_description:
        ch.send("Extra descs:")
        for desc in rm.ex_description:
            ch.send(f" [@c{desc.keyword}@n]")
        ch.send("\r\n")

    ch.send("Chars present:")
    column = 14  # ^^^ strlen ^^^
    found = 0
    for k in g.room_people(rm):
        if not ch.can_see(k):
            continue

        column += _send_counted(
            ch,
            f"{',' if found else ''} "
            f"@y{k.display_name()}@n({'PC' if not k.is_npc() else ('NPC' if not k.is_mob() else 'MOB')})",
        )
        found += 1
        if column >= 62:
            ch.send(f"{',' if _next_char_in_room(rm, k) else ''}\r\n")
            found = 0
            column = 0
    if column:  # the last line, not wrapped
        ch.send("\r\n")

    if rm.contents:
        ch.send("Contents:@g")
        column = 9  # ^^^ strlen ^^^

        found = 0
        for j in g.room_contents(rm):
            if not ch.can_see_object(j):
                continue

            column += _send_counted(ch, f"{',' if found else ''} {j.short_description}")
            found += 1
            if column >= 62:
                ch.send(f"{',' if _next_obj_in(rm.contents, j) else ''}\r\n")
                found = 0
                column = 0
        if column:
            ch.send("\r\n")
        ch.send("@n")

    for i in Direction:
        ex = rm.exit(i)
        if ex is None:
            continue

        buf1 = " @cNONE@n" if ex.to_room is None else f"@c{raw_or_none(ex.to_room):>5}@n"

        buf2 = ex.exit_info.mask_label_list() or "None "

        ch.send(
            f"Exit @c{i.label:<5}@n:  To: [{buf1}], Key: [{raw_or_none(ex.key):>5}], Keywrd: {ex.keyword or 'None'}, "
            f"Type: {buf2}\r\n  DC Lock: [{ex.dclock:>2}], DC Hide: [{ex.dchide:>2}], DC Skill: "
            f"[{'None' if ex.dcskill is None else ex.dcskill.label:>4}], DC Move: [{ex.dcmove:>2}]\r\n"
            f"{ex.general_description or '  No exit description.\r\n'}"
        )

    # check the room for a script
    stat_room_scripts(ch, rm)

    _list_zone_commands_room(ch, rm.number)


def _do_stat_object(ch: Character, j: Object) -> None:
    g = ch.world
    vnum = raw_or_none(j.item_number)  # printed: -1 for one with no prototype
    if j.lload > 0:
        ch.send(f"LOADED DROPPED: [{asctime_text(j.lload)}]\r\n")
    if j.item_number == obj_vnum(65):
        ch.send(f"Healing Tank Charge Level: [{j.healcharge}]\r\n")
    ch.send(f"Name: '{j.short_description or '<None>'}', Keywords: {j.name}, Size: {j.size.label}\r\n")

    buf = j.type_flag.label
    ch.send(
        f"VNum: [@g{vnum:>5}@n], RNum: [{raw_or_none(j.item_number):>5}], Idnum: [{j.id:>5}], Type: {buf}, SpecProc: "
        f"{'Exists' if j.special_procedure() else 'None'}\r\n"
    )

    generation = j.generation
    ch.send(f"Generation time: @g{asctime_text(generation) + '\n'}@nUnique ID: @g{j.unique_id}@n\r\n")

    ch.send(f"Object Hit Points: [ @g{j.value[VAL_ALL_HEALTH]:>3}@n/@g{j.value[VAL_ALL_MAXHEALTH]:>3}@n]\r\n")

    ch.send(f"Object loaded in room: @y{raw_or_none(j.room_loaded)}@n\r\n")

    ch.send(f"Object Material: @y{Material.label_of(j.value[7])}@n\r\n")

    sitter = j.sitting
    if sitter is not None:
        ch.send(f"HOLDING: {sitter.display_name()}\r\n")

    if j.ex_description:
        ch.send("Extra descs:")
        for desc in j.ex_description:
            ch.send(f" [@g{desc.keyword}@n]")
        ch.send("\r\n")

    buf = j.wear_flags.label_list() or "None "
    ch.send(f"Can be worn on: {buf}\r\n")

    buf = j.bitvector.label_list() or "None "
    ch.send(f"Set char bits : {buf}\r\n")

    buf = j.extra_flags.label_list() or "None "
    ch.send(f"Extra flags   : {buf}\r\n")

    ch.send(
        f"Weight: {j.weight}, Value: {j.cost}, Cost/day: {j.cost_per_day}, Timer: {j.timer}, Min Level: {j.level}\r\n"
    )

    ch.send(f"In room: {raw_or_none(j.in_room)} ({'Nowhere' if j.in_room is None else room_get_name(g, j.in_room)}), ")

    # NOTE: In order to make it this far, we must already be able to see the character holding the object. Therefore,
    # we do not need CAN_SEE().
    ch.send(f"In object: {j.in_obj.short_description if j.in_obj is not None else 'None'}, ")
    ch.send(f"Carried by: {j.carried_by.display_name() if j.carried_by is not None else 'Nobody'}, ")
    ch.send(f"Worn by: {j.worn_by.display_name() if j.worn_by is not None else 'Nobody'}\r\n")
    _stat_object_values(ch, j)
    _stat_object_contents(ch, j)
    _stat_object_affects(ch, j)
    stat_object_scripts(ch, j)


def _stat_object_values(ch: Character, j: Object) -> None:
    """What j's values mean, by its kind."""
    match j.type_flag:
        case ItemType.LIGHT:
            if j.value[VAL_LIGHT_HOURS] == -1:
                ch.send("Hours left: Infinite\r\n")
            else:
                ch.send(f"Hours left: [{j.value[VAL_LIGHT_HOURS]}]\r\n")
        case ItemType.SCROLL:
            ch.send(f"Spell: (Level {j.value[VAL_SCROLL_LEVEL]}) {skill_name(j.value[VAL_SCROLL_SPELL1])}\r\n")
        case ItemType.SENSU:
            ch.send(
                f"Spells: (Level {j.value[VAL_POTION_LEVEL]}) {skill_name(j.value[VAL_POTION_SPELL1])}, "
                f"{skill_name(j.value[VAL_POTION_SPELL2])}, {skill_name(j.value[VAL_POTION_SPELL3])}\r\n"
            )
        case ItemType.WAND | ItemType.STAFF:
            ch.send(
                f"Spell: {skill_name(j.value[VAL_STAFF_SPELL])} at level {j.value[VAL_STAFF_LEVEL]}, "
                f"{j.value[VAL_STAFF_CHARGES]} (of {j.value[VAL_STAFF_MAXCHARGES]}) charges remaining\r\n"
            )
        case ItemType.WEAPON:
            ch.send(
                f"Weapon Type: {WeaponType.label_of(j.value[VAL_WEAPON_SKILL])}, Todam: "
                f"{j.value[VAL_WEAPON_DAMDICE]}d{j.value[VAL_WEAPON_DAMSIZE]}, Message type: "
                f"{j.value[VAL_WEAPON_DAMTYPE]}\r\n"
            )
            ch.send(
                "Average damage per round "
                f"{((j.value[VAL_WEAPON_DAMSIZE] + 1) / 2.0) * j.value[VAL_WEAPON_DAMDICE]:.1f}\r\n"
            )
            ch.send(f"Crit type: {crit_type[j.value[6]]}, Crit range: {20 - j.value[8]}-20\r\n")
        case ItemType.ARMOR:
            ch.send(f"Armor Type: {armor_type[j.value[VAL_ARMOR_SKILL]]}, AC-apply: [{j.value[VAL_ARMOR_APPLYAC]}]\r\n")
            ch.send(
                f"Max dex bonus: {j.value[VAL_ARMOR_MAXDEXMOD]}, Armor penalty: {j.value[VAL_ARMOR_CHECK]}, Spell "
                f"failure: {j.value[VAL_ARMOR_SPELLFAIL]}\r\n"
            )
        case ItemType.TRAP:
            ch.send(f"Spell: {j.value[VAL_TRAP_SPELL]}, - Hitpoints: {j.value[VAL_TRAP_HITPOINTS]}\r\n")
        case ItemType.CONTAINER:
            buf = j.container_flags().mask_label_list() or "None "
            ch.send(
                f"Weight capacity: {j.value[VAL_CONTAINER_CAPACITY]}, Lock Type: {buf}, Key Num: "
                f"{j.value[VAL_CONTAINER_KEY]}, Corpse: {_yesno(j.value[VAL_CONTAINER_CORPSE])}\r\n"
            )
        case ItemType.DRINK_CONTAINER | ItemType.FOUNTAIN:
            buf = type_name(Liquid.labels(), j.value[VAL_DRINKCON_LIQUID])
            ch.send(
                f"Capacity: {j.value[VAL_DRINKCON_CAPACITY]}, Contains: {j.value[VAL_DRINKCON_HOWFULL]}, Poisoned: "
                f"{_yesno(j.value[VAL_DRINKCON_POISON])}, Liquid: {buf}\r\n"
            )
        case ItemType.NOTE:
            ch.send(f"Tongue: {j.value[VAL_NOTE_LANGUAGE]}\r\n")
        case ItemType.KEY:
            pass  # Nothing
        case ItemType.FOOD:
            ch.send(f"Makes full: {j.value[VAL_FOOD_FOODVAL]}, Poisoned: {_yesno(j.value[VAL_FOOD_POISON])}\r\n")
        case ItemType.MONEY:
            ch.send(f"Coins: {j.value[VAL_MONEY_SIZE]}\r\n")
        case _:
            ch.send(f"Values 0-12: {' '.join(f'[{j.value[n]}]' for n in range(12))}\r\n")

        # I deleted the "equipment status" code from here because it seemed more or less useless and just takes up
        # valuable screen space.


def _stat_object_contents(ch: Character, j: Object) -> None:
    """What j holds."""
    if j.contains:
        ch.send("\r\nContents:@g")
        column = 9  # ^^^ strlen ^^^

        found = 0
        for j2 in j.inventory:
            column += _send_counted(ch, f"{',' if found else ''} {j2.short_description}")
            found += 1
            if column >= 62:
                ch.send(f"{',' if _next_obj_in(j.contains, j2) else ''}\r\n")
                found = 0
                column = 0
        if column:
            ch.send("\r\n")
        ch.send("@n")


def _stat_object_affects(ch: Character, j: Object) -> None:
    """What j's affects change."""
    g = ch.world
    found = 0
    ch.send("Affections:")
    for aff in j.affected:
        if aff.modifier:
            buf = aff.location.label
            ch.send(f"{',' if found else ''} {aff.modifier:+} to {buf}")
            found += 1
            if aff.location == Apply.FEAT:
                ch.send(f" ({g.feat_list[aff.specific].name})")
            elif aff.location == Apply.SKILL:
                ch.send(f" ({label_of(aff.specific)})")
    if not found:
        ch.send(" None")

    ch.send("\r\n")


def _do_stat_character(ch: Character, k: Character) -> None:
    g = ch.world

    if k.is_npc():
        ch.send(f"LOADED AT: [{asctime_text(k.lastpl)}]\r\n")
    buf = k.sex.label
    ch.send(
        f"{buf} {'PC' if not k.is_npc() else ('NPC' if not k.is_mob() else 'MOB')} '{k.display_name()}'  IDNum: "
        f"[{k.id if k.is_npc() else k.idnum:>5}], In room [{raw_or_none(k.in_room):>5}], Loadroom : "
        f"[{raw_or_none(k.hometown) if k.is_npc() else raw_or_none(k.load_room):>5}]\r\n"
    )

    ch.send(f"DROOM: [{raw_or_none(k.droom):>5}]\r\n")
    if k.is_mob():
        # none: "(null)", once
        buf = f", Master: {g.player_name_or(k.master_id, '')}" if k.master_id > -1 else ""
        ch.send(f"Keyword: {k.name}, VNum: [{raw_or_none(k.mob_vnum()):>5}], RNum: [{raw_or_none(k.nr):>5}]{buf}\r\n")
    else:
        ch.send(f"Title: {k.title or '<None>'}\r\n")

    ch.send(f"L-Des: {k.long_descr or '<None>\r\n'}@n")
    buf = class_desc_str(k, 1, False) if g.config_info.advance.allow_multiclass else f"{k.sensei_name()}"
    buf2 = f"{k.true_race_name()}"
    ch.send(
        f"Class: {buf}, Race: {buf2}, Lev: [@y{k.total_level():>2}({k.race_level}HD+{k.level}cl+{k.level_adj})@n], XP: "
        f"[@y{k.exp}@n]\r\n"
    )

    if not k.is_npc():
        created = asctime_text(k.time.created)[:10]
        logon = asctime_text(k.time.logon)[:10]

        ch.send(
            f"Created: [{created}], Last Logon: [{logon}], Played [{k.time.played // 3600}h "
            f"{k.time.played % 3600 // 60}m], Age [{k.age().year}]\r\n"
        )

        if k.desc is not None:
            ch.send(f"@YOwned by User@D: [@C{k.account_name()}@D]@n\r\n")
        else:
            ch.send(f"@YOwned by User@D: [@C{k.loguser}@D]@n\r\n")
        if not k.is_npc():
            ch.send(f"@RCharacter Deaths@D: @r{k.dcount}@n\r\n")

        ch.send(f"Hometown: [{raw_or_none(k.hometown)}], Align: [{k.alignment:>4}]")

        # Display OLC zone for immorts
        if k.admlevel >= AdminLevel.BUILDER:
            olc_zone = k.olc_zone
            if olc_zone == AEDIT_PERMISSION:
                ch.send(", OLC[@cActions@n]")
            elif olc_zone == HEDIT_PERMISSION:
                ch.send(", OLC[@cHedit@n]")
            elif olc_zone is None:
                ch.send(", OLC[@cOFF@n]")
            else:
                ch.send(f", OLC: [@c{olc_zone.value}@n]")
        ch.send("\r\n")
    _stat_char_points(ch, k)
    _stat_char_state(ch, k)
    _stat_char_belongings(ch, k)
    _stat_char_affects(ch, k)
    _stat_char_extras(ch, k)


def _stat_char_points(ch: Character, k: Character) -> None:
    """k's abilities, points, admin level, money and armor."""
    ch.send(
        f"Str: [@c{k.aff_abils.str}@n]  Int: [@c{k.aff_abils.intel}@n]  Wis: [@c{k.aff_abils.wis}@n]  Dex: "
        f"[@c{k.aff_abils.dex}@n]  Con: [@c{k.aff_abils.con}@n]  Cha: [@c{k.aff_abils.cha}@n]\r\n"
    )

    ch.send(
        f"PL :[@g{add_commas(k.current_power_level()):>12}@n]  KI :[@g{add_commas(k.current_ki()):>12}@n]  ST "
        f":[@g{add_commas(k.current_stamina()):>12}@n]\r\n"
    )
    ch.send(
        f"MPL:[@g{add_commas(k.effective_maximum_power_level()):>12}@n]  MKI:[@g{add_commas(k.maximum_ki()):>12}@n]  "
        f"MST:[@g{add_commas(k.maximum_stamina()):>12}@n]\r\n"
    )
    ch.send(
        f"BPL:[@g{add_commas(k.basepl):>12}@n]  BKI:[@g{add_commas(k.baseki):>12}@n]  "
        f"BST:[@g{add_commas(k.basest):>12}@n]\r\n"
    )
    ch.send(
        f"LF :[@g{add_commas(k.current_life_force()):>12}@n]  MLF:[@g{add_commas(k.maximum_life_force()):>12}@n]  "
        f"LFP:[@g{k.lifeperc:>3}@n]\r\n"
    )

    if k.admlevel:
        ch.send(f"Admin Level: [@y{k.admlevel} - {k.admlevel.label}@n]\r\n")

    ch.send(f"Coins: [{k.gold:>9}], Bank: [{k.bank_gold:>9}] (Total: {k.gold + k.bank_gold})\r\n")

    ch.send(f"Armor: [{k.armor} ]\r\n")


def _stat_char_state(ch: Character, k: Character) -> None:
    """k's position, connection, flags and bare-handed damage."""
    g = ch.world
    buf = k.position.label
    fighting = k.fighting
    ch.send(f"Pos: {buf}, Fighting: {fighting.display_name() if fighting is not None else 'Nobody'}")

    desc = k.desc
    if desc is not None:
        buf = desc.state.label
        ch.send(f", Connected: {buf}")

    if k.is_npc():
        buf = k.mob_specials.default_pos.label
        ch.send(f", Default position: {buf}\r\n")
        buf = k.mob_flags.label_list() or "None "
        ch.send(f"NPC flags: @c{buf}@n\r\n")
    else:
        ch.send(f", Idle Timer (in tics) [{k.timer}]\r\n")

        buf = k.player_flags().label_list() or "None "
        ch.send(f"PLR: @c{buf}@n\r\n")

        buf = k.preferences().label_list() or "None "
        ch.send(f"PRF: @g{buf}@n\r\n")

    if k.is_mob():
        damsize = k.mob_specials.damsizedice
        damno = k.mob_specials.damnodice
        ch.send(
            f"Mob Spec-Proc: {'Exists' if nn(g.mob_proto(k.nr)).func else 'None'}, NPC Bare Hand Dam: "
            f"{damno}d{damsize}\r\n"
        )
        ch.send(
            f"Average damage per round {((damsize + 1) / 2.0) * damno + ability_mod_value(k.aff_abils.str):.1f} "
            f"({((damsize + 1) / 2.0) * damno:.1f} [BHD] + {ability_mod_value(k.aff_abils.str)} [STR MOD])\r\n"
        )


def _stat_char_belongings(ch: Character, k: Character) -> None:
    """What k carries, k's conditions, master and followers."""
    found = 0
    counts = 0
    i = 0
    for item in k.inventory:
        counts += check_insidebag(item, 0.5)
        counts += 1
        i += 1
    total = counts
    total += i
    i2 = 0
    for i in WearSlot:
        eq = k.equipment[i]
        if eq is not None:
            i2 += 1
            total += check_insidebag(eq, 0.5) + 1
    ch.send(f"Carried: weight: {k.carry_weight}, Total Items (includes bagged items): {total}, EQ: {i2}\r\n")

    if not k.is_npc():
        ch.send(
            f"Hunger: {k.condition(Condition.HUNGER)}, Thirst: {k.condition(Condition.THIRST)}, Drunk: "
            f"{k.condition(Condition.DRUNK)}\r\n"
        )

    master = k.master
    column = _send_counted(
        ch, f"Master is: {master.display_name() if master is not None else '<none>'}, Followers are:"
    )
    if not k.follower_ids:
        ch.send(" <none>\r\n")
    else:
        followers = list(k.followers)
        for n, f in enumerate(followers):
            column += _send_counted(ch, f"{',' if found else ''} {f.name_seen_by(ch)}")
            found += 1
            if column >= 62:
                ch.send(f"{',' if n + 1 < len(followers) else ''}\r\n")
                found = 0
                column = 0
        if column != 0:
            ch.send("\r\n")


def _stat_char_affects(ch: Character, k: Character) -> None:
    """What k sits on, and k's affects."""
    chair = k.sits
    if chair is not None:
        ch.send(f"Is on: {chair.short_description}@n\r\n")

    # Showing the bitvector
    buf = k.affected_by.label_list() or "None "
    ch.send(f"AFF: @y{buf}@n\r\n")

    # Routine to show what spells a char is affected by
    for aff in k.affected:
        ch.send(f"SPL: ({aff.duration + 1:>3}hr) @c{skill_name(aff.type):<21}@n ")

        if aff.modifier:
            ch.send(f"{aff.modifier:+} to {aff.location.label}")

        if aff.bitvector != AffFlag.DONTUSE:
            if aff.modifier:
                ch.send(", ")

            buf = AffFlag.labels()[aff.bitvector.bit]
            ch.send(f"sets {buf}")
        ch.send("\r\n")


def _stat_char_extras(ch: Character, k: Character) -> None:
    """A mob's scripts and memory, or a player's bonuses and negatives."""
    g = ch.world
    # check mobiles for a script
    if k.is_npc():
        stat_character_scripts(ch, k)
        if k.memory:
            ch.send("Script memory:\r\n  Remember             Command\r\n")
            for mem in k.memory:
                mc = g.character_by_uid(dg_find.Uid(dg_find.UidKind.CHARACTER, mem.id))
                if mc is None:
                    ch.send("  ** Corrupted!\r\n")
                elif mem.cmd:
                    ch.send(f"  {mc.display_name():<20.20}{mem.cmd}\r\n")
                else:
                    ch.send(f"  {mc.display_name():<20.20} <default>\r\n")
    else:
        track = 0

        ch.send("Bonuses/Negatives:\r\n")

        for trait in list(BonusTrait)[:30]:
            if k.has_bonus(trait):
                ch.send(f"{'@c' if trait.id < 15 else '@r'}{trait.label}@n\n")
                track += 1
        if track <= 0:
            ch.send("@wNone.@n\r\n")
        ch.send("To see player variables use varstat now.\r\n")


class CmdVarstat(Command):
    names = (Name("varstat", "varst"),)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        vict = get_char_vis(ch, SearchTarget(arg), FindFlag.CHAR_WORLD)
        if vict is None:
            ch.send("That player is not in the game.\r\n")
            return
        if vict.is_npc():
            ch.send("Just use stat for an NPC\r\n")
            return
        # Display their global variables
        sc = vict.script
        if sc is not None and not sc.global_vars.empty():
            ch.send(f"{vict.display_name()}'s Global Variables:\r\n")

            # currently, variable context for players is always 0, so it is not displayed here. in the future, this
            # might change
            for tv in sc.global_vars:
                if tv.value[:1] == chr(UID_CHAR):
                    ch.send(f"    {tv.name:>10}:  [UID]: {name_of_uid(g, tv.value)}\r\n")
                else:
                    ch.send(f"    {tv.name:>10}:  {tv.value}\r\n")


# stat <kind> <name>, kind by kind
def _stat_mob(ch: Character, name: str) -> None:
    if not name:
        ch.send("Stats on which mobile?\r\n")
        return
    found = find_char(ch, SearchTarget(name), FindFlag.CHAR_WORLD, "No such mobile around.\r\n")
    if not reject(found, ch):
        assert isinstance(found, Character)
        _do_stat_character(ch, found)


def _stat_player(ch: Character, name: str) -> None:
    if not name:
        ch.send("Stats on which player?\r\n")
        return
    found = find_player(ch, SearchTarget(name), FindFlag.CHAR_WORLD, "No such player around.\r\n")
    if not reject(found, ch):
        assert isinstance(found, Character)
        _do_stat_character(ch, found)


def _new_player_specials(g: GameWorld) -> Character:
    """A blank character with player specials, for load_player()."""
    victim = Character(g)
    clear_char(victim)
    victim.player_specials = PlayerSpecials()
    return victim


def _stat_file(ch: Character, name: str) -> None:
    g = ch.world
    if not name:
        ch.send("Stats on which player?\r\n")
        return
    victim = get_player_vis(ch, SearchTarget(name), FindFlag.CHAR_WORLD)
    if victim is not None:
        _do_stat_character(ch, victim)
        return
    victim = _new_player_specials(g)
    if load_player(name, victim) < 0:
        ch.send("There is no such player.\r\n")
        victim.free()
        return
    char_to_room(victim, room_vnum(0))
    if victim.admlevel > ch.admlevel:
        ch.send("Sorry, you can't do that.\r\n")
    else:
        _do_stat_character(ch, victim)
    victim.extract_final()


def _stat_object(ch: Character, name: str) -> None:
    if not name:
        ch.send("Stats on which object?\r\n")
        return
    obj = get_obj_vis(ch, SearchTarget(name))
    if obj is not None:
        _do_stat_object(ch, obj)
    else:
        ch.send("No such object around.\r\n")


def _stat_zone(ch: Character, name: str) -> None:
    if not name:
        ch.send("Stats on which zone?\r\n")
    else:
        print_zone(ch, zone_vnum(parse_int(name)))


def _stat_room(ch: Character, name: str) -> None:
    _do_stat_room(ch)


def _stat_anything(ch: Character, name: str) -> None:
    """Anything by that name: worn, carried, here, then anywhere"""
    g = ch.world
    t = SearchTarget(name)
    t.number = get_number(t)

    if (obj := get_obj_in_equip_vis(ch, t, ch.equipment)) is not None or (
        obj := get_obj_in_list_vis(ch, t, ch.carrying)
    ) is not None:
        _do_stat_object(ch, obj)
    elif (victim := get_char_vis(ch, t, FindFlag.CHAR_ROOM)) is not None:
        _do_stat_character(ch, victim)
    elif (obj := get_obj_in_list_vis(ch, t, g.room_contents_slot(ch.in_room) or IdList())) is not None:
        _do_stat_object(ch, obj)
    elif (victim := get_char_vis(ch, t, FindFlag.CHAR_WORLD)) is not None:
        _do_stat_character(ch, victim)
    elif (obj := get_obj_vis(ch, t)) is not None:
        _do_stat_object(ch, obj)
    else:
        ch.send("Nothing around by that name.\r\n")


_STAT_KINDS: tuple[tuple[str, Callable[[Character, str], None]], ...] = (
    ("room", _stat_room),
    ("mob", _stat_mob),
    ("player", _stat_player),
    ("file", _stat_file),
    ("object", _stat_object),
    ("zone", _stat_zone),
)


class CmdStat(Command):
    names = ("stat",)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        kind, rest = take_word(argument)
        name = skip_spaces(rest)

        if not kind:
            ch.send("Stats on who or what or where?\r\n")
            return
        for word, stat in _STAT_KINDS:
            if is_abbrev(kind, word):
                stat(ch, name)
                return
        _stat_anything(ch, kind)


class CmdVstat(Command):
    names = ("vstat",)
    min_admin = AdminLevel.IMMORTAL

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
            if g.mob_proto(mr_num) is None:
                ch.send("There is no monster with that number.\r\n")
                return
            mob = nn(g.read_mobile(mr_num))
            char_to_room(mob, room_vnum(0))
            _do_stat_character(ch, mob)
            mob.extract()
        elif is_abbrev(buf, "obj"):
            or_num = obj_vnum(parse_int(buf2))
            if g.obj_proto(or_num) is None:
                ch.send("There is no object with that number.\r\n")
                return
            obj = nn(g.read_object(or_num))
            _do_stat_object(ch, obj)
            obj.extract()
        else:
            ch.send("That'll have to be either 'obj' or 'mob'.\r\n")


class CmdDate(Command):
    names = (Name("date", "da"),)
    priority = 10
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        self.ch.send(f"Current machine time: {asctime_text(self.g.now())}\r\n")


class CmdUptime(Command):
    names = ("uptime",)
    priority = 10
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch = self.g, self.ch
        up = g.now() - g.boot_time
        d, h, m = up // 86400, up // 3600 % 24, up // 60 % 60
        ch.send(f"Up since {asctime_text(g.boot_time)}: {d} day{'' if d == 1 else 's'}, {h}:{m:02}\r\n")


class CmdLast(Command):
    names = ("last",)
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        if not arg:
            ch.send("For whom do you wish to search?\r\n")
            return

        vict = _new_player_specials(g)
        if load_player(arg, vict) < 0:
            ch.send("There is no such player.\r\n")
        elif vict.admlevel > ch.admlevel and ch.admlevel < AdminLevel.IMPLEMENTOR:
            ch.send("You are not sufficiently godly for that!\r\n")
        else:
            logon = vict.time.logon
            host = nn(vict.player_specials).host
            ch.send(
                f"[{vict.idnum:>5}] [{vict.total_level():>2} {vict.race_abbreviation()} {vict.sensei_abbreviation()}] "
                f"{vict.display_name():<12} : {host if host else '(NOHOST)':<18} : {asctime_text(logon) + '\n':<20}\r\n"
            )
        vict.free()  # refused or not


def _zone_summary(zone: Zone, listall: bool) -> str:
    """single zone printing fn used by "show zone" so it's not repeated in the code 3 times ... -je, 4/6/93"""
    g = zone.world
    if listall:
        text = (
            f"{zone.number.value:>3} {zone.name:<30.30} By: {zone.builders:<10.10} Age: {zone.age:>3}; Reset: "
            f"{zone.lifespan:>3} ({zone.reset_mode:>1}); Range: {zone.bot:>5}-{zone.top:>5}\r\n"
        )

        j = len(g.rooms.vnums_in(room_vnum(zone.bot), room_vnum(zone.top)))
        k = len(g.object_prototypes.vnums_in(obj_vnum(zone.bot), obj_vnum(zone.top)))
        l = len(g.mob_prototypes.vnums_in(mob_vnum(zone.bot), mob_vnum(zone.top)))  # noqa: E741 - the C++'s name

        m = g.shop_count(vnum_range(zone.bot, zone.top))

        n = len(g.trigger_prototypes.vnums_in(trig_vnum(zone.bot), trig_vnum(zone.top)))

        o = g.guild_count(vnum_range(zone.bot, zone.top))

        counts = (("Rooms:", j), ("Objects:", k), ("Mobiles:", l), ("Shops:", m), ("Triggers:", n), ("Guilds:", o))
        text += "       Zone stats:\r\n       ---------------\r\n"
        text += "".join(f"         {label:<10}{count:>2}\r\n" for label, count in counts)
        return text

    return (
        f"{zone.number.value:>3} {pad_coloured(zone.name, 30)} By: {zone.builders:<10.10} Range: "
        f"{zone.bot:>5}-{zone.top:>5}\r\n"
    )


def _show_zones(ch: Character, value: str) -> None:
    g = ch.world
    buf = ""
    if value == ".":
        buf = _zone_summary(nn(room_get_zone(g, ch.in_room)), True)
    elif value and is_number(value):
        zone = g.zone(zone_vnum(parse_int(value)))
        if zone is None:
            ch.send("That is not a valid zone.\r\n")
            return
        buf = _zone_summary(zone, True)
    else:
        for zone in g.zones.all():
            buf += _zone_summary(zone, False)
    ch.send(buf)


def _show_player(ch: Character, value: str) -> None:
    g = ch.world
    if not value:
        ch.send("A name would help.\r\n")
        return
    vict = _new_player_specials(g)
    if load_player(value, vict) < 0:
        ch.send("There is no such player.\r\n")
        vict.free()
        return
    ch.send(
        f"Player: {vict.display_name():<12} ({vict.sex.label}) [{vict.total_level():>2} {vict.sensei_abbreviation()} "
        f"{vict.race_abbreviation()}]\r\n"
    )
    ch.send(f"Au: {vict.gold:<8}  Bal: {vict.bank_gold:<8}  Exp: {vict.exp}  Align: {vict.alignment:<5}\r\n")
    if g.config_info.advance.allow_multiclass:
        ch.send(f"Class ranks: {class_desc_str(vict, 1, False)}\r\n")

    ch.send(f"Started: {asctime_text(vict.time.created):<20.16}  ")
    ch.send(
        f"Last: {asctime_text(vict.time.logon):<20.16}  Played: {vict.time.played // 3600:>3}h "
        f"{vict.time.played // 60 % 60:>2}m\r\n"
    )
    vict.free()


def _show_rent(ch: Character, value: str) -> None:
    if not value:
        ch.send("A name would help.\r\n")
        return
    list_rent(ch, value)


def _show_stats(ch: Character, value: str) -> None:
    g = ch.world
    players = connected = mobiles = 0
    for tch in g.each_character():
        if tch.is_npc():
            mobiles += 1
        elif ch.can_see(tch):
            players += 1
            if tch.desc is not None:
                connected += 1
    objects = sum(1 for _ in g.each_object())
    ch.send(
        f"             @D---   @CCore Stats   @D---\r\n  @Y{players:>5}@W players in game  @y{connected:>5}@W "
        f"connected\r\n  @Y{g.top_of_p_table + 1:>5}@W registered\r\n  @Y{mobiles:>5}@W mobiles          "
        f"@y{len(g.mob_prototypes):>5}@W prototypes\r\n  @Y{objects:>5}@W objects          "
        f"@y{len(g.object_prototypes):>5}@W prototypes\r\n  @Y{len(g.rooms):>5}@W rooms            "
        f"@y{len(g.zones):>5}@W zones\r\n  @Y{len(g.trigger_prototypes):>5}@W triggers\r\n  @Y{g.buf_largecount:>5}@W "
        f"large bufs\r\n  @Y{g.buf_switches:>5}@W buf switches     @y{g.buf_overflows:>5}@W overflows\r\n             "
        f"@D--- @CMiscellaneous  @D---\r\n  @Y{add_commas(g.mob_specials_used):>5}@W Mob ki attacks this boot\r\n  "
        f"@Y{add_commas(g.number_of_assassins):>5}@W Asssassins Generated@n\r\n  @Y{g.SELFISHMETER:>5}@W Wish "
        "Selfishness Meter@n\r\n"
    )


def _show_errors(ch: Character, value: str) -> None:
    g = ch.world
    buf = "Errant Rooms\r\n------------\r\n"
    k = 0
    for r in g.rooms.vnums():
        for dir_ in Direction:
            ex = room_get_dir_option(g, r, dir_)
            if ex is None:
                continue
            name = room_get_name(g, r)
            if ex.to_room == room_vnum(0):
                k += 1
                buf += f"{k:>2}: (void   ) [{r.value:>5}] {pad_coloured(name, 40)}{CCNRM(ch, C_BRI)} ({dir_.label})\r\n"
            if ex.to_room is None and not ex.general_description:
                k += 1
                buf += f"{k:>2}: (Nowhere) [{r.value:>5}] {pad_coloured(name, 40)}{CCNRM(ch, C_BRI)} ({dir_.label})\r\n"
    ch.send(buf)


def _show_flagged_rooms(title: str, flag: RoomFlag) -> Callable[[Character, str], None]:
    def show(ch: Character, value: str) -> None:
        g = ch.world
        buf = title
        count = 0
        for r in g.rooms.vnums():
            if has_flag(g.room(r), flag):
                count += 1
                buf += f"{count:>2}: [{r.value:>5}] {room_get_name(g, r)}\r\n"
        ch.send(buf)

    return show


def _show_houses(ch: Character, value: str) -> None:
    hcontrol_list_houses(ch)


def _show_snoop(ch: Character, value: str) -> None:
    g = ch.world
    count = 0
    ch.send("People currently snooping:\r\n--------------------------\r\n")
    for d in g.each_connection():
        if d.snooping is None or d.character is None:
            continue
        if d.state != ConnectionState.PLAYING or ch.admlevel < d.character.admlevel:
            continue
        if not ch.can_see(d.character) or d.character.in_room is None:
            continue
        count += 1
        ch.send(f"{nn(d.snooping.character).display_name():<10} - snooped by {d.character.display_name()}.\r\n")
    if count == 0:
        ch.send("No one is currently snooping.\r\n")


def _show_assemblies(ch: Character, value: str) -> None:
    g = ch.world
    assemblyListToChar(g, ch)


def _show_levels(ch: Character, value: str) -> None:
    ch.send("This is not used currently.\r\n")


def _show_uniques(ch: Character, value: str) -> None:
    g = ch.world
    low, high = -1, 9999999  # a range of vnums: -1 takes those with no prototype too
    if value:
        read, low, high = scan_range(value, low, high)
        if read != 2:
            first = [low]
            if scan_ints(value, first) != 1:
                ch.send("Usage: show uniques, show uniques [vnum], or show uniques [low-high]\r\n")
                return
            low = first[0]
            high = low
    ch.send(sprintuniques(g, obj_vnum(low), obj_vnum(high)))


def _show_affects(unit: str) -> Callable[[Character, str], None]:
    """Everyone affected, newest first, or the one asked about; durations in unit."""

    def show(ch: Character, value: str) -> None:
        g = ch.world
        victs: list[Character] = []
        if not value:
            victs.extend(affected for _, affected in g.affect_list.visit())
        else:
            vict = get_char_world_vis(ch, SearchTarget(value))
            if vict is None:
                ch.send("Cannot find that character.\r\n")
                return
            victs.append(vict)
        if not victs:
            ch.send("None.\r\n")
            return
        text = ""
        for who in victs:
            text += f"Name: {who.display_name()}\r\n"
            for aff in who.affected:
                text += f"SPL: ({aff.duration + 1:>3}{unit}) @c{skill_name(aff.type):<21}@n "
                if aff.modifier:
                    text += f"{aff.modifier:+} to {aff.location.label}"
                if aff.bitvector != AffFlag.DONTUSE:
                    if aff.modifier:
                        text += ", "
                    text += f"sets {AffFlag.labels()[aff.bitvector.bit]}"
                text += "\r\n"
        ch.send(text)

    return show


# Matched by prefix, in this order. "nothing" is there to be matched, and understood as nothing.
_SHOW_FIELDS: tuple[tuple[str, int, Callable[[Character, str], None] | None], ...] = (
    ("nothing", 0, None),
    ("zones", AdminLevel.IMMORTAL, _show_zones),
    ("player", AdminLevel.GOD, _show_player),
    ("rent", AdminLevel.GREATER_GOD, _show_rent),
    ("stats", AdminLevel.IMMORTAL, _show_stats),
    ("errors", AdminLevel.IMPLEMENTOR, _show_errors),
    ("death", AdminLevel.GOD, _show_flagged_rooms("Death Traps\r\n-----------\r\n", RoomFlag.DEATH)),
    (
        "godrooms",
        AdminLevel.IMMORTAL,
        _show_flagged_rooms("Godrooms\r\n--------------------------\r\n", RoomFlag.GODROOM),
    ),
    ("shops", AdminLevel.IMMORTAL, show_shops),
    ("houses", AdminLevel.GOD, _show_houses),
    ("snoop", AdminLevel.GREATER_GOD, _show_snoop),
    ("assemblies", AdminLevel.IMMORTAL, _show_assemblies),
    ("guilds", AdminLevel.GOD, show_guild),
    ("levels", AdminLevel.GREATER_GOD, _show_levels),
    ("uniques", AdminLevel.GREATER_GOD, _show_uniques),
    ("affect", AdminLevel.GREATER_GOD, _show_affects("hr")),
    ("affectv", AdminLevel.GREATER_GOD, _show_affects("rd")),
)


class CmdGame(Command):
    names = (Name("game", "gam"),)
    min_position = Position.RESTING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        rest = skip_spaces(argument)

        if not rest:
            ch.send("Game Info options:\r\n")
            shown = 0
            for name, level, _ in _SHOW_FIELDS[1:]:
                if level <= ch.admlevel:
                    shown += 1
                    ch.send(f"{name:<15}{'\r\n' if not shown % 5 else ''}")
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
        it[2](ch, value)


_PLIST_FORMAT = "players [minlev[-maxlev]] [-n name] [-d days] [-h hours] [-m]"


class CmdPlayers(Command):
    names = (Name("players", "play"),)
    min_admin = AdminLevel.IMPLEMENTOR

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
                    ch.send(f"{_PLIST_FORMAT}\r\n")
                    return
            else:
                ch.send(f"{_PLIST_FORMAT}\r\n")
                return

        buf = (
            "@W[ Id] (Lv) Name         Last@n\r\n"
            f"{CCCYN(ch, C_NRM)}-----------------------------------------------{CCNRM(ch, C_NRM)}\r\n"
        )

        for i in range(g.top_of_p_table + 1):
            p = g.player_table[i]
            if PindexFlag.DELETED in p.flags:
                buf += f"[{p.id:>3}] <DELETED> --Will be removed next boot.\r\n"
                continue

            if p.level < low or p.level > high:
                continue

            time_away = real_time_passed(g.now(), p.last)

            if name_search and name_search.lower() != p.name.lower():
                continue

            if time_away.day > high_day or time_away.day < low_day:
                continue
            if time_away.hours > high_hr or time_away.hours < low_hr:
                continue

            time_str = asctime_text(p.last)

            buf += f"[{p.id:>3}] ({p.level:>2}) {CAP(p.name):<12} {time_str}\r\n"
            count += 1
        buf += (
            f"{CCCYN(ch, C_NRM)}-----------------------------------------------{CCNRM(ch, C_NRM)}\r\n{count} "
            "players listed.\r\n"
        )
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
    return ((obj.value[2] + 1) / 2.0) * obj.value[1]


# Armor class limits: the wear flag, the max. AC allowed for this body part, and a phrase for the error message
_TOTAL_WEAR_CHECKS = WearFlag.count() - 2  # minus Wield and Take
_ZARMOR = (
    (WearFlag.FINGER, 10, "Ring"),
    (WearFlag.NECK, 10, "Necklace"),
    (WearFlag.BODY, 10, "Body armor"),
    (WearFlag.HEAD, 10, "Head gear"),
    (WearFlag.LEGS, 10, "Legwear"),
    (WearFlag.FEET, 10, "Footwear"),
    (WearFlag.HANDS, 10, "Glove"),
    (WearFlag.ARMS, 10, "Armwear"),
    (WearFlag.SHIELD, 10, "Shield"),
    (WearFlag.ABOUT, 10, "Cloak"),
    (WearFlag.WAIST, 10, "Belt"),
    (WearFlag.WRIST, 10, "Wristwear"),
    (WearFlag.HOLD, 10, "Held item"),
    (WearFlag.PACK, 10, "Backpack item"),
    (WearFlag.EAR, 10, "Earring item"),
    (WearFlag.SH, 10, "Shoulder item"),
    (WearFlag.EYE, 10, "Eye item"),
)

# Applies limits, by apply (in their order): min. allowed value, max. allowed value (-99 to ignore it), and a phrase
# for the error message
_ZAFFS = (
    (0, -99, "unused0"),
    (-6, 6, "strength"),
    (-6, 6, "dexterity"),
    (-6, 6, "intelligence"),
    (-6, 6, "wisdom"),
    (-6, 6, "constitution"),
    (-6, 6, "charisma"),
    (0, 0, "class"),
    (0, 0, "level"),
    (-10, 10, "age"),
    (-50, 50, "character weight"),
    (-50, 50, "character height"),
    (-50, 50, "mana"),
    (-50, 50, "hit points"),
    (-50, 50, "movement"),
    (0, 0, "gold"),
    (0, 0, "experience"),
    (-10, 10, "magical AC"),
    (0, -99, "accuracy"),
    (0, -99, "damage"),
    (0, 0, "regen"),
    (0, 0, "train"),
    (0, 0, "lifemax"),
    (0, 0, "unused"),
    (0, 0, "unused"),
    (0, 0, "race"),
    (-6, 6, "turn level"),
    (0, 0, "spell level 0"),
    (0, 0, "spell level 1"),
    (0, 0, "spell level 2"),
    (0, 0, "spell level 3"),
    (0, 0, "spell level 4"),
    (0, 0, "spell level 5"),
    (0, 0, "spell level 6"),
    (0, 0, "spell level 7"),
    (0, 0, "spell level 8"),
    (0, 0, "spell level 9"),
    (0, 0, "ki"),
    (-4, 4, "fortitude"),
    (-4, 4, "reflex"),
    (-4, 4, "will"),
    (-10, 10, "skill"),
    (-10, 10, "feat"),
    (-4, 4, "all 3 save types"),
    (-4, 4, "resistance"),
    (-6, 6, "all stats"),
)

# These are ABS() values.
_MAX_APPLY_ACCURCY_MOD_TOTAL = 5
_MAX_APPLY_DAMAGE_MOD_TOTAL = 5

# room limits
# Off limit zones are any zones a player should NOT be able to walk to (ex. Limbo)
_OFFLIMIT_ZONES = (0, 12, 13, 14)  # what zones can no room connect to (virtual num)
_MIN_ROOM_DESC_LENGTH = 80  # at least one line - set to 0 to not care.
_MAX_COLOUMN_WIDTH = 80  # at most 80 chars per line


def _unformatted(descs: list[ExtraDescription]) -> bool:
    return any(not ext.description.startswith("   ") for ext in descs)


class CmdZcheck(Command):
    names = ("zcheck",)
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        zarg, _ = take_arg(argument)
        zone = room_get_zone(g, ch.in_room) if not zarg or zarg == "." else g.zone(zone_vnum(parse_int(zarg)))
        if zone is None:
            ch.send("Check what zone ?\r\n")
            return
        ch.send(f"Checking zone {zone.number.value}!\r\n")
        ch.send("Checking Mobs for limits...\r\n")
        last_mob = _zcheck_mobs(ch, zone)
        ch.send("\r\nChecking Objects for limits...\r\n")
        _zcheck_objects(ch, zone, last_mob)
        ch.send("\r\nChecking Rooms for limits...\r\n")
        _zcheck_rooms(ch, zone)
        rooms = [i for i in g.rooms.vnums() if room_get_zone(g, i) is zone]
        unlinked = sum(1 for i in rooms if all(room_get_dir_option(g, i, d) is None for d in Direction))
        if unlinked * 3 > len(rooms):
            ch.send("More than 1/3 of the rooms are not linked.\r\n")


def _zcheck_mobs(ch: Character, zone: Zone) -> MobPrototype | None:
    """Each of zone's mobs that breaks a limit, with how; the last mob checked."""
    g = ch.world
    mob: MobPrototype | None = None
    for mvnum in g.mob_prototypes.vnums():
        if g.zone_holding(nn(g.mob_proto(mvnum)).vnum) is not zone:
            continue
        mob = nn(g.mob_proto(mvnum))
        problems = _mob_problems(ch, mob)
        if problems:
            ch.send(
                f"{CCCYN(ch, C_NRM)}[{raw_or_none(mob.mob_vnum()):>5}]{CCYEL(ch, C_NRM)} {mob.display_name():<30}: "
                f"{CCNRM(ch, C_NRM)}\r\n{''.join(problems)}"
            )
    return mob


def _mob_problems(ch: Character, mob: MobPrototype) -> list[str]:
    problems: list[str] = []
    if mob.name == "mob unfinished":
        problems.append("- Alias hasn't been set.\r\n")
    if mob.short_descr == "the unfinished mob":
        problems.append("- Short description hasn't been set.\r\n")
    if mob.long_descr.startswith("An unfinished mob stands here."):
        problems.append("- Long description hasn't been set.\r\n")
    if mob.description:
        if mob.description.startswith("It looks unfinished."):
            problems.append("- Description hasn't been set.\r\n")
        elif not mob.description.startswith("   "):
            problems.append("- Description hasn't been formatted. (/fi)\r\n")
    if mob.total_level() > _MAX_LEVEL_ALLOWED:
        problems.append(f"- Is level {mob.total_level()} (limit: 1-{_MAX_LEVEL_ALLOWED})\r\n")
    # avg. dam per round of combat
    avg_dam = (mob.mob_specials.damsizedice / 2.0) * mob.mob_specials.damnodice
    if avg_dam > _MAX_MOB_DAM_ALLOWED:
        problems.append(f"- average damage of {avg_dam:>4.1f} is too high (limit: {_MAX_MOB_DAM_ALLOWED})\r\n")
    if mob.mob_specials.damsizedice == 1 and mob.mob_specials.damnodice == 1 and mob.total_level() == 0:
        problems.append(f"- Needs to be fixed - {CCYEL(ch, C_NRM)}Autogenerate!{CCNRM(ch, C_NRM)}\r\n")
    # quirk: reads MEMORY (AGGR_GOOD | AGGR_EVIL | AGGR_NEUTRAL, 9 | 8 | 10), meant any of them
    if has_flag(mob, MobFlag.AGGRESSIVE) and has_flag(mob, MobFlag.MEMORY):
        problems.append("- Both aggresive and agressive to align.\r\n")
    if mob.gold > _max_gold_allowed(mob):
        problems.append(f"- Set to {mob.gold} Gold (limit : {_max_gold_allowed(mob)}).\r\n")
    if mob.exp > _max_exp_allowed(mob):
        problems.append(f"- Has {mob.exp} experience (limit: {_max_exp_allowed(mob)})\r\n")
    # quirk: reads aff_flag::tamed alone, meant aff_flag::group, aff_flag::charm or aff_flag::poison: their numbers
    # or-ed as bits, 9 | 22 | 12 is 31
    if has_flag(mob, AffFlag.TAMED):
        problems.append(
            f"- Has illegal affection bits set ({'GROUP' if has_flag(mob, AffFlag.GROUP) else ''} "
            f"{'CHARM' if has_flag(mob, AffFlag.CHARM) else ''} "
            f"{'POISON' if has_flag(mob, AffFlag.POISON) else ''})\r\n"
        )
    if has_flag(mob, MobFlag.SPEC):
        problems.append("- SPEC flag needs to be removed.\r\n")
    return problems


def _zcheck_objects(ch: Character, zone: Zone, last_mob: MobPrototype | None) -> None:
    """Each of zone's objects that breaks a limit, with how."""
    g = ch.world
    for ovnum in g.object_prototypes.vnums():
        if g.zone_holding(nn(g.obj_proto(ovnum)).vnum) is not zone:
            continue
        obj = nn(g.obj_proto(ovnum))
        problems = _obj_kind_problems(obj, last_mob) + _obj_problems(obj)
        if problems:
            ch.send(f"[{raw_or_none(obj.item_number):>5}] {obj.short_description:<30}: \r\n{''.join(problems)}")


def _obj_kind_problems(obj: ObjectPrototype, last_mob: MobPrototype | None) -> list[str]:
    """What breaks the limits of obj's kind: money's worth, a weapon's attack and damage, armor's AC."""
    problems: list[str] = []
    match obj.type_flag:
        case ItemType.MONEY:
            value = obj.value[1]
            # quirk: the last mob checked's limit (none crashes the C++)
            if value > _max_gold_allowed(nn(last_mob)):
                problems.append(f"- Is worth {value} (money limit {_max_gold_allowed(nn(last_mob))} coins).\r\n")
        case ItemType.WEAPON:
            if obj.value[3] >= len(AttackType.of_weapons()):
                problems.append(f"- has out of range attack type {obj.value[3]}.\r\n")
            if _obj_avg_dam(obj) > _MAX_DAM_ALLOWED:
                problems.append(f"- Damroll is {_obj_avg_dam(obj):>2.1f} (limit {_MAX_DAM_ALLOWED})\r\n")
        case ItemType.ARMOR:
            ac = obj.value[0]
            for bit, ac_allowed, message in _ZARMOR[:_TOTAL_WEAR_CHECKS]:
                if has_flag(obj, bit) and ac > ac_allowed:
                    problems.append(f"- Has AC {ac} ({message} limit is {ac_allowed})\r\n")
        case _:
            pass
    return problems


def _obj_problems(obj: ObjectPrototype) -> list[str]:
    """What breaks any object's limits: cost, weight, level, affects and descriptions."""
    problems: list[str] = []
    if not has_flag(obj, WearFlag.TAKE):
        if obj.cost or (obj.weight and obj.type_flag != ItemType.FOUNTAIN) or obj.cost_per_day:
            problems.append(
                f"- is NO_TAKE, but has cost ({obj.cost}) weight ({obj.weight}) or rent ({obj.cost_per_day}) set.\r\n"
            )
    else:
        if obj.cost == 0:
            problems.append("- has 0 cost (min. 1).\r\n")
        if obj.weight == 0:
            problems.append("- has 0 weight (min. 1).\r\n")
        if obj.weight > _MAX_OBJ_WEIGHT:
            problems.append(f"  Weight is too high: {obj.weight} (limit  {_MAX_OBJ_WEIGHT}).\r\n")
        if obj.cost > _MAX_OBJ_COST:
            problems.append(f"- has {obj.cost} cost (max {_MAX_OBJ_COST}).\r\n")
    if obj.level > AdminLevel.IMMORTAL - 1:
        problems.append(f"- has min level set to {obj.level} (max {AdminLevel.IMMORTAL - 1}).\r\n")
    if obj.action_description and obj.type_flag not in (
        ItemType.STAFF,
        ItemType.WAND,
        ItemType.SCROLL,
        ItemType.NOTE,
    ):
        problems.append("- has action_description set, but is inappropriate type.\r\n")
    affs = sum(1 for aff in obj.affected if aff.modifier)
    if affs > _MAX_AFFECTS_ALLOWED:
        problems.append(f"- has {affs} affects (limit {_MAX_AFFECTS_ALLOWED}).\r\n")
    for aff in obj.affected:  # out of range affects, where a range is set
        min_aff, max_aff, message = _ZAFFS[aff.location.id]
        if max_aff != -99 and (aff.modifier > max_aff or aff.modifier < min_aff or min_aff == max_aff):
            problems.append(f"- apply to {message} is {aff.modifier} (limit {min_aff} - {max_aff}).\r\n")
    todam = sum(aff.modifier for aff in obj.affected if aff.location is Apply.DAMAGE)
    tohit = 0  # (never added to)
    if abs(todam) > _MAX_APPLY_DAMAGE_MOD_TOTAL:
        problems.append(f"- total damage mod {todam} out of range (limit +/-{_MAX_APPLY_DAMAGE_MOD_TOTAL}.\r\n")
    if abs(tohit) > _MAX_APPLY_ACCURCY_MOD_TOTAL:
        problems.append(f"- total accurcy mod {tohit} out of range (limit +/-{_MAX_APPLY_ACCURCY_MOD_TOTAL}).\r\n")
    if _unformatted(obj.ex_description):
        problems.append("- has unformatted extra description\r\n")
    return problems


def _zcheck_rooms(ch: Character, zone: Zone) -> None:
    """Each of zone's rooms that breaks a limit, with how (quirk: a room with only illegal flags shows them with the
    next room that has a problem)."""
    g = ch.world
    pending: list[str] = []
    for i in g.rooms.vnums():
        if room_get_zone(g, i) is not zone:
            continue
        problems, found = _room_problems(g, i, zone)
        pending += problems
        if found:
            ch.send(f"[{i.value:>5}] {nn(g.room(i)).name or 'An unnamed room':<30}: \r\n{''.join(pending)}")
            pending = []


def _room_problems(g: GameWorld, i: room_vnum, zone: Zone) -> tuple[list[str], bool]:
    """What's wrong with room i, and whether any of it counts as a problem (its illegal flags don't)."""
    problems: list[str] = []
    found = False
    for j in Direction:
        ex = room_get_dir_option(g, i, j)
        if ex is None or ex.to_room is None:
            continue
        there = room_get_zone(g, ex.to_room)
        if there is zone or there is room_get_zone(g, i):
            continue
        for off_limits in _OFFLIMIT_ZONES:
            if room_get_zone(g, ex.to_room) is g.zone(zone_vnum(off_limits)):
                found = True
                problems.append(f"- Exit {j.label} cannot connect to {raw_or_none(ex.to_room)} (zone off limits).\r\n")
    rm = nn(g.room(i))
    # quirk: reads room_flag::bfs_mark alone, meant any of the five: the flags' numbers were or-ed as if they were
    # bits, and 11 | 12 | 13 | 14 | 15 is 15
    if has_flag(rm, RoomFlag.BFS_MARK):
        problems.append(
            f"- Has illegal affection bits set ({'ATRIUM' if has_flag(rm, RoomFlag.ATRIUM) else ''} "
            f"{'HOUSE' if has_flag(rm, RoomFlag.HOUSE) else ''} "
            f"{'HCRSH' if has_flag(rm, RoomFlag.HOUSE_CRASH) else ''} {'OLC' if has_flag(rm, RoomFlag.OLC) else ''} "
            f"{'*' if has_flag(rm, RoomFlag.BFS_MARK) else ''})\r\n"
        )
    description = rm.description
    if len(description) < _MIN_ROOM_DESC_LENGTH:
        found = True
        problems.append(
            f"- Room description is too short. ({printf_digits(len(description), 4):>4} of min. "
            f"{_MIN_ROOM_DESC_LENGTH} characters).\r\n"
        )
    if not description.startswith("   "):
        found = True
        problems.append("- Room description not formatted with indent (/fi in the editor).\r\n")
    first_end = min((p for p in (description.find("\r"), description.find("\n")) if p != -1), default=len(description))
    if first_end > _MAX_COLOUMN_WIDTH:
        found = True
        problems.append(f"- Room description not wrapped at {_MAX_COLOUMN_WIDTH} chars (/fi in the editor).\r\n")
    if _unformatted(rm.ex_description):
        found = True
        problems.append("- has unformatted extra description\r\n")
    return problems, found


def _mob_checkload(ch: Character, mvnum: mob_vnum) -> None:
    g = ch.world
    count = 0
    mrnum = mvnum

    if g.mob_proto(mrnum) is None:
        ch.send("That mob does not exist.\r\n")
        return

    ch.send(f"Checking load info for the mob [{mvnum.value}] {nn(g.mob_proto(mrnum)).short_descr}...\r\n")

    for zone in g.zones.all():
        cmd_no = 0
        while (z := zone.cmd[cmd_no]).command != "S":
            cmd_no += 1
            if z.command != "M":
                continue

            # read a mobile
            if mob_vnum(z.arg1) == mrnum:
                ch.send(f"  [{z.arg3:>5}] {room_get_name(g, room_vnum(z.arg3))} ({z.arg2} MAX)\r\n")
                count += 1
    if count > 0:
        ch.send(f"@D[@nTotal counted: {add_commas(count)}.@D]@n\r\n")


def _obj_checkload(ch: Character, ovnum: obj_vnum) -> None:
    g = ch.world
    count = 0
    ornum = ovnum
    lastroom_v = room_vnum(0)
    lastroom_r = room_vnum(0)
    lastmob_r = mob_vnum(0)

    if g.obj_proto(ornum) is None:
        ch.send("That object does not exist.\r\n")
        return

    ch.send(f"Checking load info for the obj [{ovnum.value}] {nn(g.obj_proto(ornum)).short_description}...\r\n")

    for zone in g.zones.all():
        cmd_no = 0
        while (z := zone.cmd[cmd_no]).command != "S":
            cmd_no += 1
            c = z.command
            if c == "M":
                lastroom_v = room_vnum(z.arg3)
                lastroom_r = room_vnum(z.arg3)
                lastmob_r = mob_vnum(z.arg1)
            elif c == "O":  # read an object
                lastroom_v = room_vnum(z.arg3)
                lastroom_r = room_vnum(z.arg3)
                if obj_vnum(z.arg1) == ornum:
                    ch.send(f"  [{lastroom_v.value:>5}] {room_get_name(g, lastroom_r)} ({z.arg2} Max)\r\n")
                    count += 1
            elif c == "P":  # object to object
                if obj_vnum(z.arg1) == ornum:
                    ch.send(
                        f"  [{lastroom_v.value:>5}] {room_get_name(g, lastroom_r)} (Put in another object [{z.arg2} "
                        "Max])\r\n"
                    )
                    count += 1
            elif c == "G":  # obj_to_char
                if obj_vnum(z.arg1) == ornum:
                    ch.send(
                        f"  [{lastroom_v.value:>5}] {room_get_name(g, lastroom_r)} (Given to "
                        f"{nn(g.mob_proto(lastmob_r)).short_descr} [{nn(g.mob_proto(lastmob_r)).vnum.value}][{z.arg2} "
                        "Max])\r\n"
                    )
                    count += 1
            elif c == "E":  # object to equipment list
                if obj_vnum(z.arg1) == ornum:
                    ch.send(
                        f"  [{lastroom_v.value:>5}] {room_get_name(g, lastroom_r)} (Equipped to "
                        f"{nn(g.mob_proto(lastmob_r)).short_descr} [{nn(g.mob_proto(lastmob_r)).vnum.value}][{z.arg2} "
                        "Max])\r\n"
                    )
                    count += 1
            elif c == "R":  # rem obj from room
                lastroom_v = room_vnum(z.arg1)
                lastroom_r = room_vnum(z.arg1)
                if obj_vnum(z.arg2) == ornum:
                    ch.send(f"  [{lastroom_v.value:>5}] {room_get_name(g, lastroom_r)} (Removed from room)\r\n")
                    count += 1

    if count > 0:
        ch.send(f"@D[@nTotal counted: {add_commas(count)}.@D]@n\r\n")


def _trg_checkload(ch: Character, tvnum: trig_vnum) -> None:
    g = ch.world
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
    kind = {ScriptType.MOB: "mobile", ScriptType.OBJECT: "object"}.get(proto.attach_type, "room")
    ch.send(f"Checking load info for the {kind} trigger [{tvnum.value}] '{proto.name}':\r\n")

    for zone in g.zones.all():
        cmd_no = 0
        while (z := zone.cmd[cmd_no]).command != "S":
            cmd_no += 1
            c = z.command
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
                if z.arg1 == ScriptType.MOB.id:
                    ch.send(
                        f"mob [{nn(g.mob_proto(lastmob_r)).vnum.value:>5}] "
                        f"{nn(g.mob_proto(lastmob_r)).short_descr:<60} (zedit room {lastroom_v.value:>5})\r\n"
                    )
                    found = True
                elif z.arg1 == ScriptType.OBJECT.id:
                    ch.send(
                        f"obj [{nn(g.obj_proto(lastobj_r)).vnum.value:>5}] "
                        f"{nn(g.obj_proto(lastobj_r)).short_description:<60}  (zedit room {lastroom_v.value})\r\n"
                    )
                    found = True
                elif z.arg1 == ScriptType.ROOM.id:
                    ch.send(f"room [{lastroom_v.value:>5}] {room_get_name(g, lastroom_r):<60} (zedit)\r\n")
                    found = True

    for i in g.mob_prototypes.vnums():
        for vnum in nn(g.mob_proto(i)).proto_script:
            if vnum == tvnum:
                ch.send(f"mob [{nn(g.mob_proto(i)).vnum.value:>5}] {nn(g.mob_proto(i)).short_descr}\r\n")
                found = True

    for j in g.object_prototypes.vnums():
        for vnum in nn(g.obj_proto(j)).proto_script:
            if vnum == tvnum:
                ch.send(f"obj [{nn(g.obj_proto(j)).vnum.value:>5}] {nn(g.obj_proto(j)).short_description}\r\n")
                found = True

    for k in g.rooms.vnums():
        for vnum in nn(g.room(k)).proto_script:
            if vnum == tvnum:
                ch.send(f"room[{k.value:>5}] {room_get_name(g, k)}\r\n")
                found = True

    if not found:
        ch.send("This trigger is not attached to anything.\r\n")


class CmdCheckload(Command):
    names = (Name("checkload", "checkl"),)
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        kind, rest = take_arg(argument)
        number, _ = take_arg(rest)

        if not kind or not number or not is_digit(number[0]):
            ch.send("Checkload <M | O | T> <vnum>\r\n")
            return
        c = lower(kind[0])
        if c == "m":
            _mob_checkload(ch, mob_vnum(parse_int(number)))
        elif c == "o":
            _obj_checkload(ch, obj_vnum(parse_int(number)))
        elif c == "t":
            _trg_checkload(ch, trig_vnum(parse_int(number)))


# Zone Checker code above


class CmdFindkey(Command):
    """finds where the key to a door loads to using do_checkloadstatus()"""

    names = (Name("findkey", "findk"),)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_word(argument)  # not take_arg(): "in" is a valid direction

        if not arg:
            ch.send("Format: findkey <dir>\r\n")
        elif (dir_ := Direction.find(arg)) is not None:
            ex = ch.exit(dir_)
            if ex is None:
                ch.send("There's no exit in that direction!\r\n")
            elif (key := ex.key) is None or key == obj_vnum(0):
                ch.send("There's no key for that exit.\r\n")
            else:
                buf = f"obj {key.value}"
                CmdCheckload.run(ch, buf)
        else:
            ch.send("What direction is that?!?\r\n")


class CmdSpells(Command):
    names = (Name("spells", "spel"),)
    min_position = Position.RESTING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        ch = self.ch
        ch.send("The following spells are in the game:\r\n")

        qend = 0
        for i in range(MAX_SPELLS):
            if label_of(i) == UNUSED_LABEL:  # This is valid.
                continue
            ch.send(f"{label_of(i):>18}")
            if qend % 4 == 3:
                ch.send("\r\n")
            qend += 1
        if qend % 4 != 0:
            ch.send("\r\n")


class CmdAudit(Command):
    names = ("audit",)
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        g, ch = self.g, self.ch

        def report(problem: str) -> None:
            ch.send(f"{problem}\r\n")

        problems = world_audit(g, report)

        ch.send(f"World audit: {problems} problem{'' if problems == 1 else 's'} found.\r\n")
