"""The mobs' script commands, as libs/dbat/src/dg/dg_mobcmd.cpp: mecho, msend, mload, mpurge, mtransform and the rest
(the MOBprograms, contributed by N'Atas-ha). They are game commands, in the command table; dbat.commands.ported
imports this module so that they register.

The C++ finders take the name by reference and change it (search.py's docstring): each name given to them is one
search_target here, its count reset before each search (the C++ passes no count), and what is logged afterwards is
the name as the searches left it."""

from __future__ import annotations

from dbat.commands.command import acmd, ported
from dbat.consts import (
    ADMLVL_IMPL,
    ITEM_CONTAINER,
    NUM_OF_DIRS,
    NUM_WEARS,
    UID_CHAR,
    act_to,
    aff_flag,
    find_dots,
    find_flag,
    pref_flag,
    wear_flag,
)
from dbat.dg.dg_find import can_wear_on_pos, find_eq_pos_script, get_char, get_obj, get_room
from dbat.dg.errors import script_log
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_get_mob_vnum,
    char_get_name,
    char_is_humanoid,
    char_is_npc,
    send_to_char,
)
from dbat.entities.iterate import char_inventory, each_desc, room_contents, room_people
from dbat.entities.room_utils import room_of
from dbat.structs import GameWorld, char_data, script_memory
from dbat.systems.search import (
    get_char_room_vis,
    get_char_vis,
    get_obj_in_list_vis,
    get_obj_pos_in_equip_vis,
    get_obj_vis,
    isname,
    search_target,
)
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.ctype import is_digit
from dbat.util.formatting import Char, str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import is_abbrev, is_number, parse_int, search_block, str_eq_nocase
from dbat.vnum import mob_vnum, obj_vnum, raw_or_none, room_vnum

__all__ = [
    "do_masound",
    "do_mat",
    "do_mdamage",
    "do_mdoor",
    "do_mecho",
    "do_mechoaround",
    "do_mfollow",
    "do_mforce",
    "do_mforget",
    "do_mgoto",
    "do_mheal",
    "do_mjunk",
    "do_mkill",
    "do_mload",
    "do_mpurge",
    "do_mrecho",
    "do_mremember",
    "do_msend",
    "do_mteleport",
    "do_mtransform",
    "do_mzoneecho",
]

_UID = chr(UID_CHAR)


def _mob_log(g: GameWorld, mob: char_data, text: str) -> None:
    """Attaches mob's name and vnum to msg and sends it to script_log."""
    script_log(g, "Mob ({}, VNum {:d}):: {}", mob.short_descr, raw_or_none(char_get_mob_vnum(g, mob)), text)


def _mob_cmd_allowed(g: GameWorld, ch: char_data, check_charm: bool) -> bool:
    """The check every mob command starts with: only NPCs may use them, and a player switched into one only if an
    implementor. check_charm also refuses a charmed mob, so players can't order their followers to run these."""
    desc = ch.desc
    mob_or_impl = char_is_npc(ch) and (
        desc is None or (desc.original is not None and desc.original.admlevel >= ADMLVL_IMPL)
    )
    if not mob_or_impl:
        send_to_char(g, ch, "Huh?!?\r\n")
        return False
    return not (check_charm and char_aff_flagged(ch, aff_flag.charm))


def _search(t: search_target) -> search_target:
    """t for a search the C++ gives no count: the count worked out from the name again."""
    t.number = None
    return t


def _first(s: str) -> str:
    """s[0] as a std::string gives it: '\\0' for an empty one."""
    return s[0] if s else "\0"


def _victim(g: GameWorld, ch: char_data, t: search_target, where: find_flag | None = None) -> char_data | None:
    """By UID, or as ch sees them in the room (or where)."""
    if _first(t.name) == _UID:
        return get_char(g, t.name)
    if where is None:
        return get_char_room_vis(g, ch, _search(t))
    return get_char_vis(g, ch, _search(t), where)


# ---- mob commands -------------------------------------------------------------------------------------------------


@ported("do_masound")
def do_masound(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Prints the argument to all the rooms aroud the mobile."""
    from dbat.dg.dg_comm import sub_write

    if not _mob_cmd_allowed(g, ch, True):
        return
    if not argument:
        _mob_log(g, ch, "masound called with no argument")
        return
    text = skip_spaces(argument)
    was_in_room = ch.in_room
    r = room_of(g, was_in_room)
    for door in range(NUM_OF_DIRS):
        newexit = r.dir_option[door] if r is not None else None
        if newexit is not None and newexit.to_room is not None and newexit.to_room != was_in_room:
            ch.in_room = newexit.to_room
            sub_write(g, text, ch, act_to.room)
    ch.in_room = was_in_room


@ported("do_mheal")
def do_mheal(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Heals a stat of the mob."""
    from dbat.entities.character_utils import incCurHealthPercent, incCurKIPercent, incCurSTPercent

    if not _mob_cmd_allowed(g, ch, False):
        return
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg or not arg2:
        _mob_log(g, ch, "mheal called without an argument")
        return
    num = float(parse_int(arg2))
    if str_eq_nocase(arg, "pl"):
        incCurHealthPercent(g, ch, num, True)
    elif str_eq_nocase(arg, "ki"):
        incCurKIPercent(g, ch, num, True)
    elif str_eq_nocase(arg, "st"):
        incCurSTPercent(g, ch, num, True)
    else:
        _mob_log(g, ch, "mheal called with wrong argument [pl | ki | st]")


@ported("do_mkill")
def do_mkill(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile kill any player or mobile without murder."""
    from dbat.entities.character_utils import char_prf_flagged

    if not _mob_cmd_allowed(g, ch, True):
        return
    arg, _ = take_arg(argument)
    if not arg:
        _mob_log(g, ch, "mkill called with no argument")
        return
    t = search_target(arg)
    victim = _victim(g, ch, t)
    if victim is None:
        _mob_log(g, ch, str_format("mkill: victim ({}) not found", t.name))
        return
    if victim is ch:
        _mob_log(g, ch, "mkill: victim is self")
        return
    if not char_is_npc(victim) and char_prf_flagged(g, victim, pref_flag.nohassle):
        _mob_log(g, ch, "mkill: target has nohassle on")
        return
    buf = char_get_name(victim)
    if char_is_humanoid(ch):
        attack = ("do_punch", "do_kick", "do_elbow", "do_knee", "do_kick", "do_punch", "do_punch")[
            rand_number(g, 1, 7) - 1
        ]
    else:
        attack = "do_bite"
    acmd(attack)(g, ch, buf, 0, 0)


@ported("do_mjunk")
def do_mjunk(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile destroy an object in its inventory; it can also destroy a worn object, and items using
    all.xxxxx or just plain all of them."""
    from dbat.entities.extract import extract_obj
    from dbat.entities.relocate import unequip_char
    from dbat.systems.search import find_all_dots

    if not _mob_cmd_allowed(g, ch, True):
        return
    arg, _ = take_arg(argument)
    if not arg:
        _mob_log(g, ch, "mjunk called with no argument")
        return
    dotmode, arg = find_all_dots(arg)  # takes "all." off arg
    t = search_target(arg)

    if dotmode == find_dots.indiv:
        # Thanks to Carlos Myers for fixing the line below
        pos = get_obj_pos_in_equip_vis(g, ch, _search(t), ch.equipment)
        if pos >= 0:
            extract_obj(g, unequip_char(g, ch, pos))
            return
        obj = get_obj_in_list_vis(g, ch, _search(t), ch.carrying)
        if obj is not None:
            extract_obj(g, obj)
        return
    for item in char_inventory(g, ch):
        if dotmode == find_dots.all or isname(t.name, item.name):
            extract_obj(g, item)
    # Thanks to Carlos Myers for fixing the line below
    while (pos := get_obj_pos_in_equip_vis(g, ch, _search(t), ch.equipment)) >= 0:
        extract_obj(g, unequip_char(g, ch, pos))


@ported("do_mechoaround")
def do_mechoaround(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Prints the message to everyone in the room other than the mob and victim."""
    from dbat.entities.character_utils import char_get_name
    from dbat.net.messages import act, act_target
    from dbat.util.stringutils import search_replace

    if not _mob_cmd_allowed(g, ch, True):
        return
    arg, rest = take_arg(argument)
    p = skip_spaces(rest)
    if not arg:
        _mob_log(g, ch, "mechoaround called with no argument")
        return
    t = search_target(arg)
    victim = _victim(g, ch, t)
    if victim is None:
        _mob_log(g, ch, str_format("mechoaround: victim ({}) does not exist", t.name))
        return
    name = char_get_name(victim)
    if name:  # empty for a mob with no short description
        p = search_replace(p, name, "$n")
    act(g, p, True, victim, None, None, act_target(act_to.room))


@ported("do_msend")
def do_msend(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Sends the message to only the victim."""
    from dbat.dg.dg_comm import sub_write

    if not _mob_cmd_allowed(g, ch, True):
        return
    arg, rest = take_arg(argument)
    p = skip_spaces(rest)
    if not arg:
        _mob_log(g, ch, "msend called with no argument")
        return
    t = search_target(arg)
    victim = _victim(g, ch, t)
    if victim is None:
        _mob_log(g, ch, str_format("msend: victim ({}) does not exist", t.name))
        return
    sub_write(g, p, victim, act_to.actor)


@ported("do_mecho")
def do_mecho(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Prints the message to the room at large."""
    from dbat.dg.dg_comm import sub_write

    if not _mob_cmd_allowed(g, ch, True):
        return
    if not argument:
        _mob_log(g, ch, "mecho called with no arguments")
        return
    sub_write(g, skip_spaces(argument), ch, act_to.room)


@ported("do_mzoneecho")
def do_mzoneecho(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_comm import send_to_zone
    from dbat.olc.genzon import find_zone_by_thing

    if not _mob_cmd_allowed(g, ch, True):
        return
    room_number, rest = take_word(argument)
    msg = skip_spaces(rest)
    if not room_number or not msg:
        _mob_log(g, ch, "mzoneecho called with too few args")
        return
    zone = find_zone_by_thing(g, parse_int(room_number))
    if zone is None:
        _mob_log(g, ch, "mzoneecho called for nonexistant zone")
    else:
        send_to_zone(g, msg + "\r\n", zone)


@ported("do_mload")
def do_mload(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile load an item or mobile. All items are loaded into inventory, unless it is NO-TAKE."""
    from dbat.dg.dg_triggers import load_mtrigger, load_otrigger
    from dbat.dg.dg_variables import add_var
    from dbat.entities.characters import read_mobile
    from dbat.entities.object_utils import randomize_eq
    from dbat.entities.objects import add_unique_id, read_object
    from dbat.entities.relocate import char_to_room, equip_char, obj_to_char, obj_to_obj, obj_to_room

    if not _mob_cmd_allowed(g, ch, True):
        return
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    target = skip_spaces(rest)  # where to load it
    number = parse_int(arg2) if arg2 and is_number(arg2) else 0
    if not arg1 or not arg2 or not is_number(arg2) or number < 0:
        _mob_log(g, ch, "mload: bad syntax")
        return

    if is_abbrev(arg1, "mob"):  # load mob to target room - Jamie Nelson, April 13 2004
        if not target:
            rnum = ch.in_room
        else:
            rnum = room_vnum(parse_int(target)) if is_digit(target[0]) else None
            if rnum is None or room_of(g, rnum) is None:
                _mob_log(g, ch, str_format("mload: room target vnum doesn't exist (loading mob vnum {:d} to room {})",
                                           number, target))  # fmt: skip
                return
        mob = read_mobile(g, mob_vnum(number))
        if mob is None:
            _mob_log(g, ch, "mload: bad mob vnum")
            return
        char_to_room(g, mob, rnum)
        if ch.script is not None:  # It _should_ have, but it might be detached.
            add_var(ch.script.global_vars, "lastloaded", str_format("{:c}{:d}", Char(UID_CHAR), mob.id), 0)
        load_mtrigger(g, mob)
    elif is_abbrev(arg1, "obj"):
        object_ = read_object(g, obj_vnum(number))
        if object_ is None:
            _mob_log(g, ch, "mload: bad object vnum")
            return
        if ch.script is not None:  # It _should_ have, but it might be detached.
            add_var(ch.script.global_vars, "lastloaded", str_format("{:c}{:d}", Char(UID_CHAR), object_.id), 0)
        randomize_eq(g, object_)
        # special handling to make objects able to load on a person/in a container/worn etc.
        if not target:
            add_unique_id(g, object_)
            if object_.wear_flags.test(wear_flag.take):
                obj_to_char(g, object_, ch)
            else:
                obj_to_room(g, object_, ch.in_room)
            load_otrigger(g, object_)
            return
        arg1, trest = take_arg(target)  # recycling ...
        arg2, trest = take_arg(trest)
        t = search_target(arg1)
        tch = get_char(g, t.name) if _first(t.name) == _UID else get_char_room_vis(g, ch, _search(t))
        if tch is not None:
            if arg2:
                pos = find_eq_pos_script(arg2)
                if pos >= 0 and tch.equipment[pos] is None and can_wear_on_pos(object_, pos):
                    equip_char(g, tch, object_, pos)
                    load_otrigger(g, object_)
                    return
            obj_to_char(g, object_, tch)
            load_otrigger(g, object_)
            return
        cnt = get_obj(g, t.name) if _first(t.name) == _UID else get_obj_vis(g, ch, _search(t))
        if cnt is not None and cnt.type_flag == ITEM_CONTAINER:
            obj_to_obj(g, object_, cnt)
            load_otrigger(g, object_)
            return
        # neither char nor container found - just dump it in room
        add_unique_id(g, object_)
        obj_to_room(g, object_, ch.in_room)
        load_otrigger(g, object_)
    else:
        _mob_log(g, ch, "mload: bad type")


@ported("do_mpurge")
def do_mpurge(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile purge all objects and other npcs in the room, or a specified object or mob in the room. It can
    purge itself, but this will be the last command it does."""
    from dbat.entities.extract import extract_char, extract_obj

    if not _mob_cmd_allowed(g, ch, True):
        return
    arg, _ = take_arg(argument)
    if not arg:  # 'purge'
        for tch in room_people(g, ch.in_room):
            if char_is_npc(tch) and tch is not ch:
                extract_char(g, tch)
        for item in room_contents(g, ch.in_room):
            extract_obj(g, item)
        return

    t = search_target(arg)
    victim = get_char(g, t.name) if _first(t.name) == _UID else get_char_room_vis(g, ch, _search(t))
    if victim is None:
        obj = get_obj(g, t.name) if _first(t.name) == _UID else get_obj_vis(g, ch, _search(t))
        if obj is not None:
            extract_obj(g, obj)
        else:
            _mob_log(g, ch, "mpurge: bad argument")
        return
    if not char_is_npc(victim):
        _mob_log(g, ch, "mpurge: purging a PC")
        return
    if victim is ch:
        g.dg_owner_purged = True
    extract_char(g, victim)


@ported("do_mgoto")
def do_mgoto(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile goto any location it wishes that is not private."""
    from dbat.commands.wizard.world import find_target_room
    from dbat.dg.dg_triggers import enter_wtrigger
    from dbat.entities.accessors import char_get_fighting
    from dbat.entities.relocate import char_from_room, char_to_room
    from dbat.systems.fight import stop_fighting

    if not _mob_cmd_allowed(g, ch, True):
        return
    arg, _ = take_arg(argument)
    if not arg:
        _mob_log(g, ch, "mgoto called with no argument")
        return
    location = find_target_room(g, ch, arg)
    if location is None and char_get_mob_vnum(g, ch) != mob_vnum(3):
        _mob_log(g, ch, "mgoto: invalid location")
        return
    location = find_target_room(g, ch, arg)
    if location is None:
        return
    if char_get_fighting(g, ch) is not None:
        stop_fighting(g, ch)
    char_from_room(g, ch)
    char_to_room(g, ch, location)
    to = room_of(g, ch.in_room)
    assert to is not None
    enter_wtrigger(g, to, ch, -1)


@ported("do_mat")
def do_mat(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile do a command at another location. Very useful."""
    from dbat.commands.command_interpreter import command_interpreter
    from dbat.commands.wizard.world import find_target_room
    from dbat.entities.relocate import char_from_room, char_to_room

    if not _mob_cmd_allowed(g, ch, True):
        return
    arg, rest = take_arg(argument)
    if not arg or not rest:
        _mob_log(g, ch, "mat: bad argument")
        return
    location = find_target_room(g, ch, arg)
    if location is None:
        _mob_log(g, ch, "mat: invalid location")
        return
    original = ch.in_room
    char_from_room(g, ch)
    char_to_room(g, ch, location)
    command_interpreter(g, ch, rest)
    # See if 'ch' still exists before continuing! Handles 'at XXXX quit' case.
    if ch.in_room == location:
        char_from_room(g, ch)
        char_to_room(g, ch, original)


@ported("do_mteleport")
def do_mteleport(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile transfer people. The all argument transfers everyone in the current room to the specified
    location."""
    from dbat.commands.wizard.world import find_target_room
    from dbat.dg.dg_triggers import dg_gods, enter_wtrigger, valid_dg_target
    from dbat.entities.relocate import char_from_room, char_to_room

    if not _mob_cmd_allowed(g, ch, True):
        return
    arg1, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg1 or not arg2:
        _mob_log(g, ch, "mteleport: bad syntax")
        return
    target = find_target_room(g, ch, arg2)
    if target is None:
        _mob_log(g, ch, "mteleport target is an invalid room")
        return
    if str_eq_nocase(arg1, "all"):
        if target == ch.in_room:
            _mob_log(g, ch, "mteleport all target is itself")
            return
        for tch in room_people(g, ch.in_room):
            if valid_dg_target(g, tch, dg_gods.allow):
                char_from_room(g, tch)
                char_to_room(g, tch, target)
                to = room_of(g, ch.in_room)  # quirk: the mob's room, and the mob, not the one teleported
                assert to is not None
                enter_wtrigger(g, to, ch, -1)
    else:
        t = search_target(arg1)
        vict = _victim(g, ch, t, find_flag.char_world)
        if vict is None:
            _mob_log(g, ch, str_format("mteleport: victim ({}) does not exist", t.name))
            return
        if valid_dg_target(g, vict, dg_gods.allow):
            char_from_room(g, vict)
            char_to_room(g, vict, target)
            to = room_of(g, vict.in_room)
            assert to is not None
            enter_wtrigger(g, to, vict, -1)


@ported("do_mdamage")
def do_mdamage(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.dg.dg_misc import script_damage

    if not _mob_cmd_allowed(g, ch, True):
        return
    name, rest = take_arg(argument)
    amount, rest = take_arg(rest)
    # who cares if it's a number ? if not it'll just be 0
    if not name or not amount:
        _mob_log(g, ch, "mdamage: bad syntax")
        return
    dam = parse_int(amount)
    t = search_target(name)
    vict = _victim(g, ch, t)
    if vict is None:
        _mob_log(g, ch, str_format("mdamage: victim ({}) does not exist", t.name))
        return
    script_damage(g, vict, dam)


@ported("do_mforce")
def do_mforce(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile force someone to do something. Must be mortal level, and the all argument only affects those
    in the room with the mobile."""
    from dbat.commands.command_interpreter import command_interpreter
    from dbat.dg.dg_triggers import dg_gods, valid_dg_target
    from dbat.entities.character_utils import char_can_see, char_get_level

    if not _mob_cmd_allowed(g, ch, True):
        return
    arg, rest = take_arg(argument)
    if not arg or not rest:
        _mob_log(g, ch, "mforce: bad syntax")
        return
    if str_eq_nocase(arg, "all"):
        for i in each_desc(g):
            vch = i.character
            if vch is None:
                continue
            if (
                vch is not ch
                and not i.connected
                and vch.in_room == ch.in_room
                and char_get_level(vch) < char_get_level(ch)
                and char_can_see(g, ch, vch)
                and valid_dg_target(g, vch, dg_gods.refuse)
            ):
                command_interpreter(g, vch, rest)
    else:
        t = search_target(arg)
        if _first(t.name) == _UID:
            victim = get_char(g, t.name)
            if victim is None:
                _mob_log(g, ch, str_format("mforce: victim ({}) does not exist", t.name))
                return
        else:
            victim = get_char_room_vis(g, ch, _search(t))
            if victim is None:
                _mob_log(g, ch, "mforce: no such victim")
                return
        if victim is ch:
            _mob_log(g, ch, "mforce: forcing self")
            return
        if valid_dg_target(g, victim, dg_gods.refuse):
            command_interpreter(g, victim, rest)


@ported("do_mremember")
def do_mremember(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Places someone into the mob's memory list."""
    if not _mob_cmd_allowed(g, ch, True):
        return
    arg, rest = take_arg(argument)
    if not arg:
        _mob_log(g, ch, "mremember: bad syntax")
        return
    t = search_target(arg)
    victim = _victim(g, ch, t, find_flag.char_world)
    if victim is None:
        _mob_log(g, ch, str_format("mremember: victim ({}) does not exist", t.name))
        return
    # create a structure and add it to the list
    mem = script_memory()
    if ch.memory is None:
        ch.memory = mem
    else:
        tmpmem = ch.memory
        while tmpmem.next is not None:
            tmpmem = tmpmem.next
        tmpmem.next = mem
    # fill in the structure
    mem.id = victim.id
    if rest:
        mem.cmd = rest


@ported("do_mforget")
def do_mforget(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Removes someone from the list."""
    if not _mob_cmd_allowed(g, ch, True):
        return
    arg, _ = take_arg(argument)
    if not arg:
        _mob_log(g, ch, "mforget: bad syntax")
        return
    t = search_target(arg)
    victim = _victim(g, ch, t, find_flag.char_world)
    if victim is None:
        _mob_log(g, ch, str_format("mforget: victim ({}) does not exist", t.name))
        return
    mem = ch.memory
    prev: script_memory | None = None
    while mem is not None:
        if mem.id == victim.id:
            if prev is None:
                ch.memory = mem.next
                mem = ch.memory
            else:
                prev.next = mem.next
                mem = prev.next
        else:
            prev = mem
            mem = mem.next


@ported("do_mtransform")
def do_mtransform(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Transforms into a different mobile."""
    from dbat.entities.accessors import char_get_fighting, char_get_master
    from dbat.entities.characters import char_assign, read_mobile
    from dbat.entities.extract import extract_char
    from dbat.entities.relocate import char_to_room, equip_char, unequip_char
    from dbat.structs import obj_data

    this_rnum = ch.nr
    if not _mob_cmd_allowed(g, ch, True):
        return
    if ch.desc is not None:
        send_to_char(g, ch, "You've got no VNUM to return to, dummy! try 'switch'\r\n")
        return
    arg, _ = take_arg(argument)
    if not arg:
        _mob_log(g, ch, "mtransform: missing argument")
        return
    if not is_digit(arg[0]) and arg[0] != "-":
        _mob_log(g, ch, "mtransform: bad argument")
        return
    m = read_mobile(g, mob_vnum(parse_int(arg)) if is_digit(arg[0]) else mob_vnum(parse_int(arg[1:])))
    if m is None:
        _mob_log(g, ch, "mtransform: bad mobile vnum")
        return

    # move new obj info over to old object and delete new obj
    obj: list[obj_data | None] = [None] * NUM_WEARS
    for pos in range(NUM_WEARS):
        if ch.equipment[pos] is not None:
            obj[pos] = unequip_char(g, ch, pos)

    # put the mob in the same room as ch so extract will work
    char_to_room(g, m, ch.in_room)

    tmpmob = char_data()
    char_assign(tmpmob, m)
    # tmpmob has copies of m's strings, so extracting m leaves them be
    tmpmob.id = ch.id
    tmpmob.affected = ch.affected  # copied into ch below, as the C++ copies them twice
    tmpmob.carrying = ch.carrying
    tmpmob.proto_script = ch.proto_script
    tmpmob.script = ch.script
    tmpmob.memory = ch.memory
    tmpmob.followers = ch.followers
    master = char_get_master(g, ch)
    tmpmob.master_uid = master.id if master is not None else 0
    tmpmob.was_in_room = ch.was_in_room
    tmpmob.gold = ch.gold
    tmpmob.position = ch.position
    tmpmob.carry_weight = ch.carry_weight
    tmpmob.carry_items = ch.carry_items
    fighting = char_get_fighting(g, ch)
    tmpmob.fighting_uid = fighting.id if fighting is not None else 0
    char_assign(ch, tmpmob)

    for pos in range(NUM_WEARS):
        o = obj[pos]
        if o is not None:
            equip_char(g, ch, o, pos)
    ch.nr = this_rnum
    extract_char(g, m)


@ported("do_mdoor")
def do_mdoor(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.consts import dg_door_fields, dirs
    from dbat.dg.dg_misc import dg_door_apply

    if not _mob_cmd_allowed(g, ch, True):
        return
    target, rest = take_arg(argument)
    direction, rest = take_arg(rest)
    field, rest = take_arg(rest)
    value = skip_spaces(rest)
    if not target or not direction or not field:
        _mob_log(g, ch, "mdoor called with too few args")
        return
    rm = get_room(g, target)
    if rm is None:
        _mob_log(g, ch, "mdoor: invalid target")
        return
    dir_ = search_block(direction, dirs, False)
    if dir_ == -1:
        _mob_log(g, ch, "mdoor: invalid direction")
        return
    fd = search_block(field, dg_door_fields, False)
    if fd == -1:
        _mob_log(g, ch, "odoor: invalid field")
        return
    if not dg_door_apply(g, rm, dir_, fd, value):
        _mob_log(g, ch, "mdoor: invalid door target")


@ported("do_mfollow")
def do_mfollow(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.entities.accessors import char_get_master
    from dbat.entities.character_utils import circle_follow

    if not _mob_cmd_allowed(g, ch, True):
        return
    buf, _ = take_arg(argument)
    if not buf:
        _mob_log(g, ch, "mfollow: bad syntax")
        return
    t = search_target(buf)
    if _first(t.name) == _UID:
        leader = get_char(g, t.name)
        if leader is None:
            _mob_log(g, ch, str_format("mfollow: victim ({}) does not exist", t.name))
            return
    else:
        leader = get_char_vis(g, ch, _search(t), find_flag.char_room)
        if leader is None:
            _mob_log(g, ch, str_format("mfollow: victim ({}) not found", t.name))
            return
    if char_get_master(g, ch) is leader:  # already following
        return
    if char_aff_flagged(ch, aff_flag.charm) and char_get_master(g, ch) is not None:  # can't override charm
        return
    # stop following someone else first
    master = char_get_master(g, ch)
    if master is not None:
        master.followers.remove(ch.id)
        ch.master_uid = 0
    if ch is leader:
        return
    if circle_follow(g, ch, leader):
        _mob_log(g, ch, "mfollow: Following in circles.")
        return
    ch.master_uid = leader.id
    leader.followers.add(ch.id)


@ported("do_mrecho")
def do_mrecho(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Prints the message to everyone in the range of numbers (Thx to Jamie Nelson of 4D for this contribution)."""
    from dbat.net.messages import send_to_range

    if not _mob_cmd_allowed(g, ch, False):
        return
    start, rest = take_arg(argument)
    finish, rest = take_arg(rest)
    msg = skip_spaces(rest)
    if not msg or not start or not finish or not is_number(start) or not is_number(finish):
        _mob_log(g, ch, "mrecho called with too few args")
    else:
        send_to_range(g, room_vnum(parse_int(start)), room_vnum(parse_int(finish)), str_format("{}\r\n", msg))
