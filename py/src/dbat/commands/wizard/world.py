"""God commands that move and change things, as libs/dbat/src/commands/wizard/world.cpp: transobj, recall, at, goto,
trans, teleport, snoop, switch, return, load, purge, force, zreset, peace, raise and zpurge; find_target_room() and
snoop_check()."""

from __future__ import annotations

from dbat.commands.cmdargs import find_carried, find_char, find_player, reject
from dbat.commands.command import ported
from dbat.commands.command_interpreter import command_interpreter
from dbat.commands.informative.look import look_at_room
from dbat.commands.other.rp import log_imm_action
from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_GOD,
    ADMLVL_GRGOD,
    ADMLVL_IMMORT,
    ADMLVL_VICE,
    CON_CLOSE,
    CON_DISCONNECT,
    CON_PLAYING,
    LOG_BRF,
    LOG_NRM,
    NUM_WEARS,
    POS_SITTING,
    POS_STANDING,
    act_to,
    admin_flag,
    aff_flag,
    find_flag,
    player_flag,
    room_flag,
    zone_flag,
)
from dbat.db.objsave import delete_inv_backup
from dbat.db.reset import reset_zone
from dbat.dg.dg_triggers import enter_wtrigger, load_mtrigger, load_otrigger
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_desc,
    char_get_equipment,
    char_get_in_room,
    char_get_inventory,
    char_get_invis_level,
    char_get_olc_zone,
    char_get_poofin,
    char_get_poofout,
    char_set_desc,
    char_set_load_room,
    char_set_position,
    obj_get_short_description,
)
from dbat.entities.character_utils import (
    char_adm_flagged,
    char_aff_flagged,
    char_get_name,
    char_is_npc,
    char_plr_flagged,
    find_zone,
    mob_proto_of,
    resurrect,
    send_to_char,
    send_to_imm,
)
from dbat.entities.characters import desc_is_playing, read_mobile
from dbat.entities.extract import extract_char, extract_obj
from dbat.entities.iterate import each_desc, first_obj, room_contents, room_people
from dbat.entities.objects import add_unique_id, obj_get_vnum, obj_proto_of, read_object
from dbat.entities.relocate import char_from_room, char_to_room, obj_from_char, obj_to_char, obj_to_room
from dbat.entities.room_utils import room_contents_slot, room_flagged, room_get_zone, room_of
from dbat.net.messages import act, act_target, send_to_all, send_to_room
from dbat.olc.genolc import can_edit_zone, genolc_zone_bottom
from dbat.structs import GameWorld, char_data, id_list, mob_vnum, obj_vnum, zone_vnum
from dbat.systems.fight import stop_fighting
from dbat.systems.search import get_char_vis, get_number, get_obj_in_list_vis, get_obj_vis, search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.ctype import is_digit
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import is_abbrev, is_number, parse_int, str_eq_nocase
from dbat.vnum import raw_or_none, room_vnum

__all__ = [
    "do_at",
    "do_force",
    "do_goto",
    "do_load",
    "do_peace",
    "do_purge",
    "do_raise",
    "do_recall",
    "do_return",
    "do_snoop",
    "do_switch",
    "do_teleport",
    "do_trans",
    "do_transobj",
    "do_zpurge",
    "do_zreset",
    "find_target_room",
    "snoop_check",
]


def find_target_room(g: GameWorld, ch: char_data, rawroomstr: str) -> room_vnum | None:
    """The room a wizard command names: by number, or where a character or object of that name is; None, having
    told ch why, if there's none they may go to."""
    roomstr, _ = take_arg(rawroomstr)
    if not roomstr:
        send_to_char(g, ch, "You must supply a room number or name.\r\n")
        return None

    location: room_vnum | None = None
    if is_digit(roomstr[0]) and "." not in roomstr:
        location = room_vnum(parse_int(roomstr))
        if room_of(g, location) is None:
            send_to_char(g, ch, "No room exists with that number.\r\n")
            return None
    else:
        t = search_target(roomstr)
        t.number = get_number(t)
        target_mob = get_char_vis(g, ch, t, find_flag.char_world)
        if target_mob is not None:
            location = target_mob.in_room
            if location is None:
                send_to_char(g, ch, "That character is currently lost.\r\n")
                return None
        else:
            target_obj = get_obj_vis(g, ch, t)
            if target_obj is not None:
                if target_obj.in_room is not None:
                    location = target_obj.in_room
                elif target_obj.carried_by is not None and target_obj.carried_by.in_room is not None:
                    location = target_obj.carried_by.in_room
                elif target_obj.worn_by is not None and target_obj.worn_by.in_room is not None:
                    location = target_obj.worn_by.in_room
                if location is None:
                    send_to_char(g, ch, "That object is currently not in a room.\r\n")
                    return None
        if location is None:
            send_to_char(g, ch, "Nothing exists by that name.\r\n")
            return None

    # a location has been found -- if you're >= GRGOD, no restrictions.
    if ch.admlevel >= ADMLVL_VICE:
        return location
    rm = room_of(g, location)
    assert rm is not None
    zone = rm.zone
    assert zone is not None
    if not can_edit_zone(g, ch, zone) and ch.admlevel < ADMLVL_GOD and zone.zone_flags.test(zone_flag.quest):
        send_to_char(g, ch, "This target is in a quest zone.\r\n")
        return None
    if ch.admlevel < ADMLVL_VICE and zone.zone_flags.test(zone_flag.noimmort):
        send_to_char(g, ch, "This target is in a zone closed to all.\r\n")
        return None
    if room_flagged(g, location, room_flag.godroom):
        send_to_char(g, ch, "You are not godly enough to use that room!\r\n")
        return None
    return location


def _transfer(g: GameWorld, ch: char_data, victim: char_data) -> None:
    """victim, by ch's doing, to where ch is"""
    act(g, "$n disappears in a mushroom cloud.", False, victim, None, None, act_target(act_to.room))
    char_from_room(g, victim)
    char_to_room(g, victim, char_get_in_room(ch))
    act(g, "$n arrives from a puff of smoke.", False, victim, None, None, act_target(act_to.room))
    act(g, "$n has transferred you!", False, ch, None, victim, act_target(act_to.vict))
    look_at_room(g, char_get_in_room(victim), victim, 0)
    enter_wtrigger(g, nn(room_of(g, char_get_in_room(victim))), victim, -1)


def _stop_snooping(g: GameWorld, ch: char_data) -> None:
    d = nn(char_get_desc(ch))
    if d.snooping is None:
        send_to_char(g, ch, "You aren't snooping anyone.\r\n")
        return
    send_to_char(g, ch, "You stop snooping.\r\n")
    d.snooping.snoop_by = None
    d.snooping = None


@ported("do_transobj")
def do_transobj(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not char_is_npc(ch) and char_get_admlevel(ch) < 1:
        send_to_char(g, ch, "Huh!?")
        return
    if not arg or not arg2:
        send_to_char(g, ch, "Syntax: transo (object) (target)\r\n")
        return
    obj = find_carried(g, ch, search_target(arg), "You want to send what?\r\n")
    if reject(obj, g, ch):
        return

    if not str_eq_nocase("all", arg2):
        to = find_char(g, ch, search_target(arg2), find_flag.char_world, "That player is not in the game.\r\n")
        if reject(to, g, ch):
            return
        act(g, "You send $p to $N.", True, ch, obj, to, act_target(act_to.actor))
        act(g, "$n sends $p across the universe to you.", True, ch, obj, to, act_target(act_to.vict))
        obj_from_char(g, obj)
        obj_to_char(g, obj, to)
        return

    # Everyone gets a copy, made from its prototype
    num = obj_get_vnum(g, obj) or obj_vnum(
        -1
    )  # quirk: for something with none, everyone is told of it but gets nothing
    act(g, "You send $p to everyone in the game.", True, ch, obj, None, act_target(act_to.actor))
    for d in each_desc(g):
        who = d.character
        if not desc_is_playing(d) or who is None or char_is_npc(who) or who is ch:
            continue
        act(g, "$N sends $p across the universe to you.", True, who, obj, ch, act_target(act_to.actor))
        obj_to_char(g, read_object(g, num), who)


@ported("do_recall")
def do_recall(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_get_admlevel(ch) < 1:
        send_to_char(g, ch, "You are not an immortal!\r\n")
        return
    send_to_char(g, ch, "You disappear in a burst of light!\r\n")
    act(g, "$n disappears in a burst of light!", False, ch, None, None, act_target(act_to.room))
    if room_of(g, room_vnum(2)) is None:
        return
    char_from_room(g, ch)
    char_to_room(g, ch, room_vnum(2))
    look_at_room(g, char_get_in_room(ch), ch, 0)
    char_set_load_room(g, ch, char_get_in_room(ch))


@ported("do_at")
def do_at(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf, rest = take_word(argument)
    command = skip_spaces(rest)

    if not buf:
        send_to_char(g, ch, "You must supply a room number or a name.\r\n")
        return
    if not command:
        send_to_char(g, ch, "What do you want to do there?\r\n")
        return
    location = find_target_room(g, ch, buf)
    if location is None:
        return

    original_loc = char_get_in_room(ch)
    char_from_room(g, ch)
    char_to_room(g, ch, location)
    command_interpreter(g, ch, command)
    if char_get_in_room(ch) == location:  # unless the command took them elsewhere
        char_from_room(g, ch)
        char_to_room(g, ch, original_loc)


@ported("do_goto")
def do_goto(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    location = find_target_room(g, ch, argument)
    if location is None:
        return
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "They are inside a healing tank!\r\n")
        return

    act(
        g,
        str_format("$n {}", char_get_poofout(g, ch) or "disappears in a puff of smoke."),
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    char_from_room(g, ch)
    char_to_room(g, ch, location)
    act(
        g,
        str_format("$n {}", char_get_poofin(g, ch) or "appears with an ear-splitting bang."),
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    look_at_room(g, char_get_in_room(ch), ch, 0)
    enter_wtrigger(g, nn(room_of(g, char_get_in_room(ch))), ch, -1)


@ported("do_trans")
def do_trans(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf, _ = take_arg(argument)

    if not buf:
        send_to_char(g, ch, "Whom do you wish to transfer?\r\n")
        return
    if str_eq_nocase("all", buf):
        if not char_adm_flagged(ch, admin_flag.transall):
            send_to_char(g, ch, "I think not.\r\n")
            return
        for i in each_desc(g):
            if (
                i.connected == CON_PLAYING
                and i.character is not None
                and i.character is not ch
                and char_get_admlevel(i.character) < char_get_admlevel(ch)
            ):
                _transfer(g, ch, i.character)
        send_to_char(g, ch, g.config_info.play.OK)
        return

    victim = find_char(g, ch, search_target(buf), find_flag.char_world, g.config_info.play.NOPERSON)
    if reject(victim, g, ch):
        return
    if victim is ch:
        send_to_char(g, ch, "That doesn't make much sense, does it?\r\n")
        return
    if char_get_admlevel(ch) < char_get_admlevel(victim) and not char_is_npc(victim):
        send_to_char(g, ch, "Go transfer someone your own size.\r\n")
        return
    if char_plr_flagged(victim, player_flag.healt):
        send_to_char(g, ch, "They are inside a healing tank!\r\n")
        return
    _transfer(g, ch, victim)


@ported("do_teleport")
def do_teleport(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    if not buf:
        send_to_char(g, ch, "Whom do you wish to teleport?\r\n")
        return
    victim = find_char(g, ch, search_target(buf), find_flag.char_world, g.config_info.play.NOPERSON)
    if reject(victim, g, ch):
        return
    refusal = ""
    if victim is ch:
        refusal = "Use 'goto' to teleport yourself.\r\n"
    elif char_get_admlevel(victim) >= char_get_admlevel(ch):
        refusal = "Maybe you shouldn't do that.\r\n"
    elif not buf2:
        refusal = "Where do you wish to send this person?\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    target = find_target_room(g, ch, buf2)
    if target is None:
        return
    if char_plr_flagged(victim, player_flag.healt):
        send_to_char(g, ch, "They are inside a healing tank!\r\n")
        return
    send_to_char(g, ch, g.config_info.play.OK)
    act(g, "$n disappears in a puff of smoke.", False, victim, None, None, act_target(act_to.room))
    char_from_room(g, victim)
    char_to_room(g, victim, target)
    act(g, "$n arrives from a puff of smoke.", False, victim, None, None, act_target(act_to.room))
    act(g, "$n has teleported you!", False, ch, None, victim, act_target(act_to.vict))
    look_at_room(g, char_get_in_room(victim), victim, 0)
    enter_wtrigger(g, nn(room_of(g, char_get_in_room(victim))), victim, -1)


def snoop_check(ch: char_data | None) -> None:
    """A snooper who no longer outranks whom they snoop (after an advance or a demotion) stops, either way round."""
    if ch is None or ch.desc is None:
        return
    d = ch.desc
    if d.snooping is not None and char_get_admlevel(nn(d.snooping.character)) >= char_get_admlevel(ch):
        d.snooping.snoop_by = None
        d.snooping = None
    if d.snoop_by is not None and char_get_admlevel(ch) >= char_get_admlevel(nn(d.snoop_by.character)):
        d.snoop_by.snooping = None
        d.snoop_by = None


@ported("do_snoop")
def do_snoop(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    d = char_get_desc(ch)
    if d is None:
        return

    arg, _ = take_arg(argument)
    if not arg:
        _stop_snooping(g, ch)
        return
    victim = find_char(g, ch, search_target(arg), find_flag.char_world, "No such person around.\r\n")
    if reject(victim, g, ch):
        return
    vd = char_get_desc(victim)
    if vd is None:
        send_to_char(g, ch, "There's no link.. nothing to snoop.\r\n")
        return
    if victim is ch:
        _stop_snooping(g, ch)
        return
    if vd.snoop_by is not None:
        send_to_char(g, ch, "Busy already. \r\n")
        return
    if vd.snooping is d:
        send_to_char(g, ch, "Don't be stupid.\r\n")
        return
    tch = vd.original if vd.original is not None else victim  # whoever is really playing
    if char_get_admlevel(tch) >= char_get_admlevel(ch):
        send_to_char(g, ch, "You can't.\r\n")
        return
    send_to_char(g, ch, g.config_info.play.OK)
    if d.snooping is not None:
        d.snooping.snoop_by = None
    d.snooping = vd
    vd.snoop_by = d


@ported("do_switch")
def do_switch(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    d = nn(char_get_desc(ch))

    if d.original is not None:
        send_to_char(g, ch, "You're already switched.\r\n")
        return
    if not arg:
        send_to_char(g, ch, "Switch with who?\r\n")
        return
    victim = find_char(g, ch, search_target(arg), find_flag.char_world, "No such character.\r\n")
    if reject(victim, g, ch):
        return
    refusal = ""
    if ch is victim:
        refusal = "Hee hee... we are jolly funny today, eh?\r\n"
    elif char_get_desc(victim) is not None:
        refusal = "You can't do that, the body is already in use!\r\n"
    elif not char_is_npc(victim) and not char_adm_flagged(ch, admin_flag.switchmortal):
        refusal = "You aren't holy enough to use a mortal's body.\r\n"
    elif char_get_admlevel(ch) < ADMLVL_VICE and room_flagged(g, char_get_in_room(victim), room_flag.godroom):
        refusal = "You are not godly enough to use that room!\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    send_to_char(g, ch, g.config_info.play.OK)
    d.character = victim
    d.original = ch
    char_set_desc(victim, d)
    char_set_desc(ch, None)


@ported("do_return")
def do_return(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    d = char_get_desc(ch)
    if d is None or d.original is None:
        return

    send_to_char(g, ch, "You return to your original body.\r\n")
    # Whoever switched into the original body is disconnected, and let go of it, so that closing their connection
    # doesn't take the body's away (JE 2/22/95, Zmey 12/17/99)
    usurper = char_get_desc(d.original)
    if usurper is not None:
        usurper.character = None
        usurper.connected = CON_DISCONNECT
    d.character = d.original
    d.original = None
    char_set_desc(d.character, d)
    char_set_desc(ch, None)


@ported("do_load")
def do_load(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    kind, rest = take_arg(argument)
    number, rest = take_arg(rest)
    amount, rest = take_arg(rest)

    if not kind or not number or not is_digit(number[0]):
        send_to_char(g, ch, "Usage: load { obj | mob } <vnum> (amt)\r\n")
        return
    if not is_number(number) or not is_number(amount):
        send_to_char(g, ch, "That is not a number.\r\n")
        return
    n = min(max(parse_int(amount), 1), 100)

    if is_abbrev(kind, "mob"):
        mvnum = mob_vnum(parse_int(number))
        if mob_proto_of(g, mvnum) is None:
            send_to_char(g, ch, "There is no monster with that number.\r\n")
            return
        for _ in range(n):
            mob = nn(read_mobile(g, mvnum))
            char_to_room(g, mob, char_get_in_room(ch))
            act(g, "$n makes a quaint, magical gesture with one hand.", True, ch, None, None, act_target(act_to.room))
            act(g, "$n has created $N!", False, ch, None, mob, act_target(act_to.room))
            act(g, "You create $N.", False, ch, None, mob, act_target(act_to.actor))
            load_mtrigger(g, mob)
        return
    if not is_abbrev(kind, "obj"):
        send_to_char(g, ch, "That'll have to be either 'obj' or 'mob'.\r\n")
        return
    ovnum = obj_vnum(parse_int(number))
    if obj_proto_of(g, ovnum) is None:
        send_to_char(g, ch, "There is no object with that number.\r\n")
        return
    for _ in range(n):
        obj = nn(read_object(g, ovnum))
        add_unique_id(g, obj)
        if char_get_admlevel(ch) > 0:
            send_to_imm(g, str_format("LOAD: {} has loaded a {}", char_get_name(ch), obj_get_short_description(obj)))
            log_imm_action(g, str_format("LOAD: {} has loaded a {}", char_get_name(ch), obj_get_short_description(obj)))
        if g.config_info.play.load_into_inventory:
            obj_to_char(g, obj, ch)
        else:
            obj_to_room(g, obj, char_get_in_room(ch))
        act(g, "$n makes a strange magical gesture.", True, ch, None, None, act_target(act_to.room))
        act(g, "$n has created $p!", False, ch, obj, None, act_target(act_to.room))
        act(g, "You create $p.", False, ch, obj, None, act_target(act_to.actor))
        load_otrigger(g, obj)


@ported("do_purge")
def do_purge(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """clean a room of all mobiles and objects"""
    buf, _ = take_arg(argument)

    if not buf:
        act(g, "$n gestures... You are surrounded by scorching flames!", False, ch, None, None, act_target(act_to.room))
        send_to_room(g, char_get_in_room(ch), "The world seems a little cleaner.\r\n")
        for tch in room_people(g, char_get_in_room(ch)):
            if not char_is_npc(tch):
                continue
            delete_inv_backup(tch)
            while inventory := char_get_inventory(tch):
                extract_obj(g, nn(first_obj(g, inventory)))
            for i in range(NUM_WEARS):
                worn = char_get_equipment(tch, i)
                if worn is not None:
                    extract_obj(g, worn)
            extract_char(g, tch)
        while contents := room_contents_slot(g, char_get_in_room(ch)):
            extract_obj(g, nn(first_obj(g, contents)))
        return

    vict = get_char_vis(g, ch, search_target(buf), find_flag.char_world)
    if vict is not None:
        if not char_is_npc(vict) and char_get_admlevel(ch) <= char_get_admlevel(vict):
            send_to_char(g, ch, "Fuuuuuuuuu!\r\n")
            return
        act(g, "$n disintegrates $N.", False, ch, None, vict, act_target(act_to.notvict))
        if not char_is_npc(vict):
            send_to_all(
                g,
                str_format(
                    "@R{}@r purges @R{}'s@r sorry ass right off the MUD!@n\r\n", char_get_name(ch), char_get_name(vict)
                ),
            )
            mudlog(
                g,
                LOG_BRF,
                max(ADMLVL_GOD, char_get_invis_level(g, ch)),
                True,
                "(GC) {} has purged {}.",
                char_get_name(ch),
                char_get_name(vict),
            )
            log_imm_action(
                g, str_format("PURGED: {} burned {}'s sorry ass off the MUD!", char_get_name(ch), char_get_name(vict))
            )
            d = char_get_desc(vict)
            if d is not None:
                d.connected = CON_CLOSE
                d.character = None
                char_set_desc(vict, None)
        extract_char(g, vict)
    else:
        obj = get_obj_in_list_vis(g, ch, search_target(buf), room_contents_slot(g, char_get_in_room(ch)) or id_list())
        if obj is None:
            send_to_char(g, ch, "Nothing here by that name.\r\n")
            return
        act(g, "$n destroys $p.", False, ch, obj, None, act_target(act_to.room))
        extract_obj(g, obj)
    send_to_char(g, ch, g.config_info.play.OK)


@ported("do_force")
def do_force(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_word(argument)
    to_force = skip_spaces(rest)
    forced = str_format("$n has forced you to '{}'.", to_force)
    log_level = max(ADMLVL_GOD, char_get_invis_level(g, ch))

    if not arg or not to_force:
        send_to_char(g, ch, "Whom do you wish to force do what?\r\n")
        return
    mass = char_adm_flagged(ch, admin_flag.forcemass) and (str_eq_nocase("all", arg) or str_eq_nocase("room", arg))
    if not mass:
        vict = find_char(g, ch, search_target(arg), find_flag.char_world, g.config_info.play.NOPERSON)
        if reject(vict, g, ch):
            return
        if not char_is_npc(vict) and char_get_admlevel(ch) <= char_get_admlevel(vict):
            send_to_char(g, ch, "No, no, no!\r\n")
            return
        send_to_char(g, ch, g.config_info.play.OK)
        act(g, forced, True, ch, None, vict, act_target(act_to.vict))
        mudlog(g, LOG_NRM, log_level, True, "(GC) {} forced {} to {}", char_get_name(ch), char_get_name(vict), to_force)
        command_interpreter(g, vict, to_force)
        return

    send_to_char(g, ch, g.config_info.play.OK)
    if str_eq_nocase("room", arg):
        mudlog(
            g,
            LOG_NRM,
            log_level,
            True,
            "(GC) {} forced room {:d} to {}",
            char_get_name(ch),
            raw_or_none(char_get_in_room(ch)),
            to_force,
        )
        for tch in room_people(g, char_get_in_room(ch)):
            if not char_is_npc(tch) and char_get_admlevel(tch) >= char_get_admlevel(ch):
                continue
            act(g, forced, True, ch, None, tch, act_target(act_to.vict))
            command_interpreter(g, tch, to_force)
        return
    mudlog(g, LOG_NRM, log_level, True, "(GC) {} forced all to {}", char_get_name(ch), to_force)
    for i in each_desc(g):
        vict = i.character
        if (
            i.connected != CON_PLAYING
            or vict is None
            or (not char_is_npc(vict) and char_get_admlevel(vict) >= char_get_admlevel(ch))
        ):
            continue
        act(g, forced, True, ch, None, vict, act_target(act_to.vict))
        command_interpreter(g, vict, to_force)


@ported("do_zreset")
def do_zreset(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if arg[:1] == "*":
        if char_get_admlevel(ch) < ADMLVL_VICE:
            send_to_char(g, ch, "You do not have permission to reset the entire world.\r\n")
            return
        for place, zone in enumerate(g.zones.all()):  # the first 200 zones in vnum order, as when zones were an array
            if place < 200:
                reset_zone(g, zone)
        send_to_char(g, ch, "Reset world.\r\n")
        mudlog(
            g,
            LOG_NRM,
            max(ADMLVL_GRGOD, char_get_invis_level(g, ch)),
            True,
            "(GC) {} reset all MUD zones.",
            char_get_name(ch),
        )
        log_imm_action(g, str_format("RESET: {} has reset all MUD zones.", char_get_name(ch)))
        return

    zone = (
        room_get_zone(g, char_get_in_room(ch)) if not arg or arg[0] == "." else find_zone(g, zone_vnum(parse_int(arg)))
    )
    if zone is None or (not can_edit_zone(g, ch, zone) and char_get_admlevel(ch) <= ADMLVL_IMMORT):
        send_to_char(
            g, ch, "You do not have permission to reset this zone. Try {:d}.\r\n", raw_or_none(char_get_olc_zone(g, ch))
        )
        return
    reset_zone(g, zone)
    send_to_char(g, ch, "Reset zone #{:d}: {}.\r\n", zone.number, zone.name)
    mudlog(
        g,
        LOG_NRM,
        max(ADMLVL_GRGOD, char_get_invis_level(g, ch)),
        True,
        "(GC) {} reset zone {:d} ({})",
        char_get_name(ch),
        zone.number,
        zone.name,
    )
    log_imm_action(g, str_format("RESET: {} has reset zone #{:d}: {}.", char_get_name(ch), zone.number, zone.name))


@ported("do_peace")
def do_peace(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    send_to_room(g, char_get_in_room(ch), "Everything is quite peaceful now.\r\n")
    for vict in room_people(g, char_get_in_room(ch)):
        if char_get_admlevel(vict) > char_get_admlevel(ch):
            continue
        stop_fighting(g, vict)
        char_set_position(vict, POS_SITTING)
    stop_fighting(g, ch)
    char_set_position(ch, POS_STANDING)


@ported("do_raise")
def do_raise(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    name, _ = take_arg(argument)

    if char_get_admlevel(ch) < ADMLVL_BUILDER and not char_is_npc(ch):
        return
    vict = find_player(g, ch, search_target(name), find_flag.char_world, "There is no such player.\r\n")
    if reject(vict, g, ch):
        return
    if char_is_npc(vict):
        send_to_char(g, ch, "Sorry, only players get spirits.\r\n")
        return
    if not char_aff_flagged(vict, aff_flag.spirit):
        send_to_char(g, ch, "But they aren't even dead!\r\n")
        return

    resurrect(g, vict, 1 if char_get_admlevel(ch) > 0 else 0)
    send_to_char(
        g, ch, "@wYou return {} from the @Bspirit@w world, to the world of the living!@n\r\n", char_get_name(vict)
    )
    send_to_char(
        g, vict, "@wYour @Bspirit@w has been returned to the world of the living by {}!@n\r\n", char_get_name(ch)
    )
    send_to_imm(g, str_format("Log: {} has raised {} from the dead.", char_get_name(ch), char_get_name(vict)))
    log_imm_action(g, str_format("RAISE: {} has raised {} from the dead.", char_get_name(ch), char_get_name(vict)))


@ported("do_zpurge")
def do_zpurge(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    zone = nn(room_get_zone(g, char_get_in_room(ch))).number if not arg else zone_vnum(parse_int(arg))
    stored = find_zone(g, zone)

    if stored is None or not can_edit_zone(g, ch, stored):
        send_to_char(g, ch, "You cannot purge that zone. Try {:d}.\r\n", raw_or_none(char_get_olc_zone(g, ch)))
        return
    room = genolc_zone_bottom(g, stored)
    while room <= stored.top:
        if room_of(g, room_vnum(room)) is not None:
            for mob in room_people(g, room_vnum(room)):
                if char_is_npc(mob):
                    extract_char(g, mob)
            for obj in room_contents(g, room_vnum(room)):
                extract_obj(g, obj)
        room += 1
    send_to_char(g, ch, "All mobiles and objects in zone {:d} purged.\r\n", raw_or_none(zone))
    mudlog(
        g,
        LOG_NRM,
        max(ADMLVL_GOD, char_get_invis_level(g, ch)),
        True,
        "(GC) {} has purged zone {:d}.",
        char_get_name(ch),
        raw_or_none(zone),
    )
