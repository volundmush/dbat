"""God commands that move and change things, as libs/dbat/src/commands/wizard/world.cpp: transobj, recall, at, goto,
trans, teleport, snoop, switch, return, load, purge, force, zreset, peace, raise and zpurge; find_target_room() and
snoop_check()."""

from __future__ import annotations

from dbat.commands.base import Command, Name
from dbat.commands.informative.look import look_at_room
from dbat.commands.other.rp import log_imm_action
from dbat.consts import (
    AdminFlag,
    AdminLevel,
    AffFlag,
    ConnectionState,
    FindFlag,
    LogLevel,
    PlayerFlag,
    Position,
    RoomFlag,
    WearSlot,
    ZoneFlag,
    act_to,
)
from dbat.db.objsave import delete_inv_backup
from dbat.entities import Character
from dbat.entities.character_utils import (
    find_zone,
    mob_proto_of,
    send_to_imm,
)
from dbat.entities.characters import desc_is_playing, read_mobile
from dbat.entities.flags import has_flag
from dbat.entities.iterate import first_obj, room_contents, room_people
from dbat.entities.objects import obj_get_vnum, obj_proto_of, read_object
from dbat.entities.relocate import char_to_room, obj_to_room
from dbat.entities.room_utils import room_contents_slot, room_get_zone, room_of
from dbat.net.messages import act, act_target, send_to_all, send_to_room
from dbat.olc.genolc import can_edit_zone, genolc_zone_bottom
from dbat.structs import GameWorld, id_list, mob_vnum, obj_vnum, zone_vnum
from dbat.systems.fight import stop_fighting
from dbat.systems.search import get_char_vis, get_number, get_obj_in_list_vis, get_obj_vis, search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.ctype import is_digit
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import is_abbrev, is_number, parse_int, str_eq_nocase
from dbat.vnum import raw_or_none, room_vnum
lazy from dbat.dg import events

__all__ = [
    "CmdAt",
    "CmdForce",
    "CmdGoto",
    "CmdLoad",
    "CmdPeace",
    "CmdPurge",
    "CmdRaise",
    "CmdRecall",
    "CmdReturn",
    "CmdSnoop",
    "CmdSwitch",
    "CmdTeleport",
    "CmdTransfer",
    "CmdTranso",
    "CmdZpurge",
    "CmdZreset",
    "find_target_room",
    "snoop_check",
]


def find_target_room(g: GameWorld, ch: Character, rawroomstr: str) -> room_vnum | None:
    """The room a wizard command names: by number, or where a character or object of that name is; None, having
    told ch why, if there's none they may go to."""
    roomstr, _ = take_arg(rawroomstr)
    if not roomstr:
        ch.send("You must supply a room number or name.\r\n")
        return None

    location: room_vnum | None = None
    if is_digit(roomstr[0]) and "." not in roomstr:
        location = room_vnum(parse_int(roomstr))
        if room_of(g, location) is None:
            ch.send("No room exists with that number.\r\n")
            return None
    else:
        t = search_target(roomstr)
        t.number = get_number(t)
        target_mob = get_char_vis(g, ch, t, FindFlag.CHAR_WORLD)
        if target_mob is not None:
            location = target_mob.in_room
            if location is None:
                ch.send("That character is currently lost.\r\n")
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
                    ch.send("That object is currently not in a room.\r\n")
                    return None
        if location is None:
            ch.send("Nothing exists by that name.\r\n")
            return None

    # a location has been found -- if you're >= GRGOD, no restrictions.
    if ch.admlevel >= AdminLevel.VICE_ADMIN:
        return location
    rm = room_of(g, location)
    assert rm is not None
    zone = rm.zone
    assert zone is not None
    if not can_edit_zone(g, ch, zone) and ch.admlevel < AdminLevel.GOD and ZoneFlag.QUEST in zone.zone_flags:
        ch.send("This target is in a quest zone.\r\n")
        return None
    if ch.admlevel < AdminLevel.VICE_ADMIN and ZoneFlag.NOIMMORT in zone.zone_flags:
        ch.send("This target is in a zone closed to all.\r\n")
        return None
    if has_flag(room_of(g, location), RoomFlag.GODROOM):
        ch.send("You are not godly enough to use that room!\r\n")
        return None
    return location


def _transfer(g: GameWorld, ch: Character, victim: Character) -> None:
    """victim, by ch's doing, to where ch is"""
    act(g, "$n disappears in a mushroom cloud.", False, victim, None, None, act_target(act_to.room))
    victim.leave()
    char_to_room(g, victim, ch.in_room)
    act(g, "$n arrives from a puff of smoke.", False, victim, None, None, act_target(act_to.room))
    act(g, "$n has transferred you!", False, ch, None, victim, act_target(act_to.vict))
    look_at_room(g, victim.in_room, victim, 0)
    events.enter(nn(room_of(g, victim.in_room)), victim, None)


def _stop_snooping(g: GameWorld, ch: Character) -> None:
    d = nn(ch.desc)
    if d.snooping is None:
        ch.send("You aren't snooping anyone.\r\n")
        return
    ch.send("You stop snooping.\r\n")
    d.snooping.snoop_by = None
    d.snooping = None


class CmdTranso(Command):
    names = (Name("transo", "trans"),)
    min_position = Position.STANDING
    min_admin = AdminLevel.GREATER_GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not ch.is_npc() and ch.admlevel < AdminLevel.IMMORTAL:
            ch.send("Huh!?")
            return
        if not arg or not arg2:
            ch.send("Syntax: transo (object) (target)\r\n")
            return
        obj = self.find_carried(search_target(arg), "You want to send what?\r\n")
        if self.reject(obj):
            return

        if not str_eq_nocase("all", arg2):
            to = self.find_char(search_target(arg2), FindFlag.CHAR_WORLD, "That player is not in the game.\r\n")
            if self.reject(to):
                return
            act(g, "You send $p to $N.", True, ch, obj, to, act_target(act_to.actor))
            act(g, "$n sends $p across the universe to you.", True, ch, obj, to, act_target(act_to.vict))
            obj.leave()
            to.inventory.add(obj)
            return

        # Everyone gets a copy, made from its prototype
        num = obj_get_vnum(g, obj) or obj_vnum(
            -1
        )  # quirk: for something with none, everyone is told of it but gets nothing
        act(g, "You send $p to everyone in the game.", True, ch, obj, None, act_target(act_to.actor))
        for d in g.each_connection():
            who = d.character
            if not desc_is_playing(d) or who is None or who.is_npc() or who is ch:
                continue
            act(g, "$N sends $p across the universe to you.", True, who, obj, ch, act_target(act_to.actor))
            who.inventory.add(read_object(g, num))


class CmdRecall(Command):
    names = (Name("recall", "reca"),)
    priority = 10
    min_position = Position.STANDING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.admlevel < AdminLevel.IMMORTAL:
            ch.send("You are not an immortal!\r\n")
            return
        ch.send("You disappear in a burst of light!\r\n")
        act(g, "$n disappears in a burst of light!", False, ch, None, None, act_target(act_to.room))
        if room_of(g, room_vnum(2)) is None:
            return
        ch.leave()
        char_to_room(g, ch, room_vnum(2))
        look_at_room(g, ch.in_room, ch, 0)
        ch.load_room = ch.in_room


class CmdAt(Command):
    names = ("at",)
    priority = 10
    min_admin = AdminLevel.BUILDER

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        buf, rest = take_word(argument)
        command = skip_spaces(rest)

        if not buf:
            ch.send("You must supply a room number or a name.\r\n")
            return
        if not command:
            ch.send("What do you want to do there?\r\n")
            return
        location = find_target_room(g, ch, buf)
        if location is None:
            return

        original_loc = ch.in_room
        ch.leave()
        char_to_room(g, ch, location)
        ch.execute_command(command)
        if ch.in_room == location:  # unless the command took them elsewhere
            ch.leave()
            char_to_room(g, ch, original_loc)


class CmdGoto(Command):
    names = (Name("goto", "go"),)
    priority = 10
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        location = find_target_room(g, ch, argument)
        if location is None:
            return
        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("They are inside a healing tank!\r\n")
            return

        act(
            g,
            str_format("$n {}", ch.poofout or "disappears in a puff of smoke."),
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.leave()
        char_to_room(g, ch, location)
        act(
            g,
            str_format("$n {}", ch.poofin or "appears with an ear-splitting bang."),
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        look_at_room(g, ch.in_room, ch, 0)
        events.enter(nn(room_of(g, ch.in_room)), ch, None)


class CmdTransfer(Command):
    names = ("transfer",)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        buf, _ = take_arg(argument)

        if not buf:
            ch.send("Whom do you wish to transfer?\r\n")
            return
        if str_eq_nocase("all", buf):
            if not has_flag(ch, AdminFlag.TRANSALL):
                ch.send("I think not.\r\n")
                return
            for i in g.each_connection():
                if (
                    i.connected == ConnectionState.PLAYING
                    and i.character is not None
                    and i.character is not ch
                    and i.character.admlevel < ch.admlevel
                ):
                    _transfer(g, ch, i.character)
            ch.send(g.config_info.play.OK)
            return

        victim = self.find_char(search_target(buf), FindFlag.CHAR_WORLD, g.config_info.play.NOPERSON)
        if self.reject(victim):
            return
        if victim is ch:
            ch.send("That doesn't make much sense, does it?\r\n")
            return
        if ch.admlevel < victim.admlevel and not victim.is_npc():
            ch.send("Go transfer someone your own size.\r\n")
            return
        if has_flag(victim, PlayerFlag.HEALT):
            ch.send("They are inside a healing tank!\r\n")
            return
        _transfer(g, ch, victim)


class CmdTeleport(Command):
    names = (Name("teleport", "tele"),)
    priority = 10
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        buf, rest = take_arg(argument)
        buf2, rest = take_arg(rest)

        if not buf:
            ch.send("Whom do you wish to teleport?\r\n")
            return
        victim = self.find_char(search_target(buf), FindFlag.CHAR_WORLD, g.config_info.play.NOPERSON)
        if self.reject(victim):
            return
        refusal = ""
        if victim is ch:
            refusal = "Use 'goto' to teleport yourself.\r\n"
        elif victim.admlevel >= ch.admlevel:
            refusal = "Maybe you shouldn't do that.\r\n"
        elif not buf2:
            refusal = "Where do you wish to send this person?\r\n"
        if refusal:
            ch.send(refusal)
            return
        target = find_target_room(g, ch, buf2)
        if target is None:
            return
        if has_flag(victim, PlayerFlag.HEALT):
            ch.send("They are inside a healing tank!\r\n")
            return
        ch.send(g.config_info.play.OK)
        act(g, "$n disappears in a puff of smoke.", False, victim, None, None, act_target(act_to.room))
        victim.leave()
        char_to_room(g, victim, target)
        act(g, "$n arrives from a puff of smoke.", False, victim, None, None, act_target(act_to.room))
        act(g, "$n has teleported you!", False, ch, None, victim, act_target(act_to.vict))
        look_at_room(g, victim.in_room, victim, 0)
        events.enter(nn(room_of(g, victim.in_room)), victim, None)


def snoop_check(ch: Character | None) -> None:
    """A snooper who no longer outranks whom they snoop (after an advance or a demotion) stops, either way round."""
    if ch is None or ch.desc is None:
        return
    d = ch.desc
    if d.snooping is not None and nn(d.snooping.character).admlevel >= ch.admlevel:
        d.snooping.snoop_by = None
        d.snooping = None
    if d.snoop_by is not None and ch.admlevel >= nn(d.snoop_by.character).admlevel:
        d.snoop_by.snooping = None
        d.snoop_by = None


class CmdSnoop(Command):
    names = ("snoop",)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        d = ch.desc
        if d is None:
            return

        arg, _ = take_arg(argument)
        if not arg:
            _stop_snooping(g, ch)
            return
        victim = self.find_char(search_target(arg), FindFlag.CHAR_WORLD, "No such person around.\r\n")
        if self.reject(victim):
            return
        vd = victim.desc
        if vd is None:
            ch.send("There's no link.. nothing to snoop.\r\n")
            return
        if victim is ch:
            _stop_snooping(g, ch)
            return
        if vd.snoop_by is not None:
            ch.send("Busy already. \r\n")
            return
        if vd.snooping is d:
            ch.send("Don't be stupid.\r\n")
            return
        tch = vd.original if vd.original is not None else victim  # whoever is really playing
        if tch.admlevel >= ch.admlevel:
            ch.send("You can't.\r\n")
            return
        ch.send(g.config_info.play.OK)
        if d.snooping is not None:
            d.snooping.snoop_by = None
        d.snooping = vd
        vd.snoop_by = d


class CmdSwitch(Command):
    names = ("switch",)
    min_admin = AdminLevel.VICE_ADMIN

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        d = nn(ch.desc)

        if d.original is not None:
            ch.send("You're already switched.\r\n")
            return
        if not arg:
            ch.send("Switch with who?\r\n")
            return
        victim = self.find_char(search_target(arg), FindFlag.CHAR_WORLD, "No such character.\r\n")
        if self.reject(victim):
            return
        refusal = ""
        if ch is victim:
            refusal = "Hee hee... we are jolly funny today, eh?\r\n"
        elif victim.desc is not None:
            refusal = "You can't do that, the body is already in use!\r\n"
        elif not victim.is_npc() and not has_flag(ch, AdminFlag.SWITCHMORTAL):
            refusal = "You aren't holy enough to use a mortal's body.\r\n"
        elif ch.admlevel < AdminLevel.VICE_ADMIN and has_flag(room_of(g, victim.in_room), RoomFlag.GODROOM):
            refusal = "You are not godly enough to use that room!\r\n"
        if refusal:
            ch.send(refusal)
            return
        ch.send(g.config_info.play.OK)
        d.character = victim
        d.original = ch
        victim.desc = d
        ch.desc = None


class CmdReturn(Command):
    names = (Name("return", "retu"),)

    def execute(self) -> None:
        ch = self.ch
        d = ch.desc
        if d is None or d.original is None:
            return

        ch.send("You return to your original body.\r\n")
        # Whoever switched into the original body is disconnected, and let go of it, so that closing their connection
        # doesn't take the body's away (JE 2/22/95, Zmey 12/17/99)
        usurper = d.original.desc
        if usurper is not None:
            usurper.character = None
            usurper.connected = ConnectionState.DISCONNECT
        d.character = d.original
        d.original = None
        d.character.desc = d
        ch.desc = None


class CmdLoad(Command):
    names = ("load",)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        kind, rest = take_arg(argument)
        number, rest = take_arg(rest)
        amount, rest = take_arg(rest)

        if not kind or not number or not is_digit(number[0]):
            ch.send("Usage: load { obj | mob } <vnum> (amt)\r\n")
            return
        if not is_number(number) or not is_number(amount):
            ch.send("That is not a number.\r\n")
            return
        n = min(max(parse_int(amount), 1), 100)

        if is_abbrev(kind, "mob"):
            mvnum = mob_vnum(parse_int(number))
            if mob_proto_of(g, mvnum) is None:
                ch.send("There is no monster with that number.\r\n")
                return
            for _ in range(n):
                mob = nn(read_mobile(g, mvnum))
                char_to_room(g, mob, ch.in_room)
                act(
                    g,
                    "$n makes a quaint, magical gesture with one hand.",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
                act(g, "$n has created $N!", False, ch, None, mob, act_target(act_to.room))
                act(g, "You create $N.", False, ch, None, mob, act_target(act_to.actor))
                events.load(mob)
            return
        if not is_abbrev(kind, "obj"):
            ch.send("That'll have to be either 'obj' or 'mob'.\r\n")
            return
        ovnum = obj_vnum(parse_int(number))
        if obj_proto_of(g, ovnum) is None:
            ch.send("There is no object with that number.\r\n")
            return
        for _ in range(n):
            obj = nn(read_object(g, ovnum))
            obj.add_unique_id()
            if ch.admlevel >= AdminLevel.IMMORTAL:
                send_to_imm(g, str_format("LOAD: {} has loaded a {}", ch.display_name(), obj.short_description))
                log_imm_action(g, str_format("LOAD: {} has loaded a {}", ch.display_name(), obj.short_description))
            if g.config_info.play.load_into_inventory:
                ch.inventory.add(obj)
            else:
                obj_to_room(g, obj, ch.in_room)
            act(g, "$n makes a strange magical gesture.", True, ch, None, None, act_target(act_to.room))
            act(g, "$n has created $p!", False, ch, obj, None, act_target(act_to.room))
            act(g, "You create $p.", False, ch, obj, None, act_target(act_to.actor))
            events.load(obj)


class CmdPurge(Command):
    """clean a room of all mobiles and objects"""

    names = ("purge",)
    min_admin = AdminLevel.BUILDER

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        buf, _ = take_arg(argument)

        if not buf:
            act(
                g,
                "$n gestures... You are surrounded by scorching flames!",
                False,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            send_to_room(g, ch.in_room, "The world seems a little cleaner.\r\n")
            for tch in room_people(g, ch.in_room):
                if not tch.is_npc():
                    continue
                delete_inv_backup(tch)
                while inventory := tch.carrying:
                    nn(first_obj(g, inventory)).extract()
                for i in WearSlot:
                    worn = tch.equipment[i]
                    if worn is not None:
                        worn.extract()
                tch.extract()
            while contents := room_contents_slot(g, ch.in_room):
                nn(first_obj(g, contents)).extract()
            return

        vict = get_char_vis(g, ch, search_target(buf), FindFlag.CHAR_WORLD)
        if vict is not None:
            if not vict.is_npc() and ch.admlevel <= vict.admlevel:
                ch.send("Fuuuuuuuuu!\r\n")
                return
            act(g, "$n disintegrates $N.", False, ch, None, vict, act_target(act_to.notvict))
            if not vict.is_npc():
                send_to_all(
                    g,
                    str_format(
                        "@R{}@r purges @R{}'s@r sorry ass right off the MUD!@n\r\n",
                        ch.display_name(),
                        vict.display_name(),
                    ),
                )
                mudlog(
                    g,
                    LogLevel.BRIEF,
                    max(AdminLevel.GOD, ch.invis_level),
                    True,
                    "(GC) {} has purged {}.",
                    ch.display_name(),
                    vict.display_name(),
                )
                log_imm_action(
                    g,
                    str_format("PURGED: {} burned {}'s sorry ass off the MUD!", ch.display_name(), vict.display_name()),
                )
                d = vict.desc
                if d is not None:
                    d.connected = ConnectionState.CLOSE
                    d.character = None
                    vict.desc = None
            vict.extract()
        else:
            obj = get_obj_in_list_vis(g, ch, search_target(buf), room_contents_slot(g, ch.in_room) or id_list())
            if obj is None:
                ch.send("Nothing here by that name.\r\n")
                return
            act(g, "$n destroys $p.", False, ch, obj, None, act_target(act_to.room))
            obj.extract()
        ch.send(g.config_info.play.OK)


class CmdForce(Command):
    names = ("force",)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_word(argument)
        to_force = skip_spaces(rest)
        forced = str_format("$n has forced you to '{}'.", to_force)
        log_level = max(AdminLevel.GOD, ch.invis_level)

        if not arg or not to_force:
            ch.send("Whom do you wish to force do what?\r\n")
            return
        mass = has_flag(ch, AdminFlag.FORCEMASS) and (str_eq_nocase("all", arg) or str_eq_nocase("room", arg))
        if not mass:
            vict = self.find_char(search_target(arg), FindFlag.CHAR_WORLD, g.config_info.play.NOPERSON)
            if self.reject(vict):
                return
            if not vict.is_npc() and ch.admlevel <= vict.admlevel:
                ch.send("No, no, no!\r\n")
                return
            ch.send(g.config_info.play.OK)
            act(g, forced, True, ch, None, vict, act_target(act_to.vict))
            mudlog(
                g,
                LogLevel.NORMAL,
                log_level,
                True,
                "(GC) {} forced {} to {}",
                ch.display_name(),
                vict.display_name(),
                to_force,
            )
            vict.execute_command(to_force)
            return

        ch.send(g.config_info.play.OK)
        if str_eq_nocase("room", arg):
            mudlog(
                g,
                LogLevel.NORMAL,
                log_level,
                True,
                "(GC) {} forced room {:d} to {}",
                ch.display_name(),
                raw_or_none(ch.in_room),
                to_force,
            )
            for tch in room_people(g, ch.in_room):
                if not tch.is_npc() and tch.admlevel >= ch.admlevel:
                    continue
                act(g, forced, True, ch, None, tch, act_target(act_to.vict))
                tch.execute_command(to_force)
            return
        mudlog(g, LogLevel.NORMAL, log_level, True, "(GC) {} forced all to {}", ch.display_name(), to_force)
        for i in g.each_connection():
            vict = i.character
            if (
                i.connected != ConnectionState.PLAYING
                or vict is None
                or (not vict.is_npc() and vict.admlevel >= ch.admlevel)
            ):
                continue
            act(g, forced, True, ch, None, vict, act_target(act_to.vict))
            vict.execute_command(to_force)


class CmdZreset(Command):
    names = ("zreset",)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if arg[:1] == "*":
            if ch.admlevel < AdminLevel.VICE_ADMIN:
                ch.send("You do not have permission to reset the entire world.\r\n")
                return
            for place, zone in enumerate(
                g.zones.all()
            ):  # the first 200 zones in vnum order, as when zones were an array
                if place < 200:
                    zone.reset()
            ch.send("Reset world.\r\n")
            mudlog(
                g,
                LogLevel.NORMAL,
                max(AdminLevel.GREATER_GOD, ch.invis_level),
                True,
                "(GC) {} reset all MUD zones.",
                ch.display_name(),
            )
            log_imm_action(g, str_format("RESET: {} has reset all MUD zones.", ch.display_name()))
            return

        zone = room_get_zone(g, ch.in_room) if not arg or arg[0] == "." else find_zone(g, zone_vnum(parse_int(arg)))
        if zone is None or (not can_edit_zone(g, ch, zone) and ch.admlevel <= AdminLevel.IMMORTAL):
            ch.send("You do not have permission to reset this zone. Try {:d}.\r\n", raw_or_none(ch.olc_zone))
            return
        zone.reset()
        ch.send("Reset zone #{:d}: {}.\r\n", zone.number, zone.name)
        mudlog(
            g,
            LogLevel.NORMAL,
            max(AdminLevel.GREATER_GOD, ch.invis_level),
            True,
            "(GC) {} reset zone {:d} ({})",
            ch.display_name(),
            zone.number,
            zone.name,
        )
        log_imm_action(g, str_format("RESET: {} has reset zone #{:d}: {}.", ch.display_name(), zone.number, zone.name))


class CmdPeace(Command):
    names = (Name("peace", "pea"),)
    min_admin = AdminLevel.BUILDER

    def execute(self) -> None:
        g, ch = self.g, self.ch
        send_to_room(g, ch.in_room, "Everything is quite peaceful now.\r\n")
        for vict in room_people(g, ch.in_room):
            if vict.admlevel > ch.admlevel:
                continue
            stop_fighting(g, vict)
            vict.position = Position.SITTING
        stop_fighting(g, ch)
        ch.position = Position.STANDING


class CmdRaise(Command):
    names = (Name("raise", "rai"),)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        name, _ = take_arg(argument)

        if ch.admlevel < AdminLevel.BUILDER and not ch.is_npc():
            return
        vict = self.find_player(search_target(name), FindFlag.CHAR_WORLD, "There is no such player.\r\n")
        if self.reject(vict):
            return
        if vict.is_npc():
            ch.send("Sorry, only players get spirits.\r\n")
            return
        if not has_flag(vict, AffFlag.SPIRIT):
            ch.send("But they aren't even dead!\r\n")
            return

        vict.resurrect(1 if ch.admlevel >= AdminLevel.IMMORTAL else 0)
        ch.send("@wYou return {} from the @Bspirit@w world, to the world of the living!@n\r\n", vict.display_name())
        vict.send("@wYour @Bspirit@w has been returned to the world of the living by {}!@n\r\n", ch.display_name())
        send_to_imm(g, str_format("Log: {} has raised {} from the dead.", ch.display_name(), vict.display_name()))
        log_imm_action(g, str_format("RAISE: {} has raised {} from the dead.", ch.display_name(), vict.display_name()))


class CmdZpurge(Command):
    names = ("zpurge",)
    min_admin = AdminLevel.GREATER_GOD

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        zone = nn(room_get_zone(g, ch.in_room)).number if not arg else zone_vnum(parse_int(arg))
        stored = find_zone(g, zone)

        if stored is None or not can_edit_zone(g, ch, stored):
            ch.send("You cannot purge that zone. Try {:d}.\r\n", raw_or_none(ch.olc_zone))
            return
        room = genolc_zone_bottom(g, stored)
        while room <= stored.top:
            if room_of(g, room_vnum(room)) is not None:
                for mob in room_people(g, room_vnum(room)):
                    if mob.is_npc():
                        mob.extract()
                for obj in room_contents(g, room_vnum(room)):
                    obj.extract()
            room += 1
        ch.send("All mobiles and objects in zone {:d} purged.\r\n", raw_or_none(zone))
        mudlog(
            g,
            LogLevel.NORMAL,
            max(AdminLevel.GOD, ch.invis_level),
            True,
            "(GC) {} has purged zone {:d}.",
            ch.display_name(),
            raw_or_none(zone),
        )
