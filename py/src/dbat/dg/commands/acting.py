"""Script commands that act on people: force and damage (damage is one command for every kind; force is one for
objects and rooms, and a mob's is its own), and a mob's mkill, mheal, mremember and mforget (dg_mobcmd.cpp,
dg_objcmd.cpp and dg_wldcmd.cpp)."""

from __future__ import annotations

from dbat.commands.command import acmd, ported
from dbat.consts import UID_CHAR, FindFlag, PrefFlag
from dbat.dg.commands.runner import AnyRunner, MobRunner, ObjectRunner, RoomRunner, first_char, mob_cmd_allowed
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.iterate import room_people
from dbat.structs import GameWorld, script_memory
from dbat.systems.search import search_target
from dbat.util.args import take_arg
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import parse_int, str_eq_nocase
lazy from dbat.commands.command_interpreter import command_interpreter
lazy from dbat.dg.dispatch import Gods, is_valid_target

__all__ = ["damage", "do_mdamage", "do_mforce", "do_mforget", "do_mheal", "do_mkill", "do_mremember", "force"]

_UID = chr(UID_CHAR)


def damage(r: AnyRunner, argument: str) -> None:
    """mdamage, odamage, wdamage <who> <amount>: hurts them (a negative amount heals)."""
    from dbat.dg.effects import damage as hurt

    name, rest = take_arg(argument)
    amount, rest = take_arg(rest)
    # who cares if it's a number ? if not it'll just be 0
    if not name or not amount:
        r.log(str_format("{}damage: bad syntax", r.letter))
        return
    dam = parse_int(amount)
    victim, shown = r.target(name)
    if victim is None:
        r.log(r.choose(str_format("mdamage: victim ({}) does not exist", shown), "odamage: target not found",
                       "wdamage: target not found"))  # fmt: skip
        return
    hurt(r.g, victim, dam)


def force(r: ObjectRunner | RoomRunner, argument: str) -> None:
    """oforce, wforce <who | all> <command>: they do it (gods excepted)."""
    g = r.g
    arg1, line = take_arg(argument)  # the command, as it is, spaces and all
    if not arg1 or not line:
        r.log(str_format("{}force called with too few args", r.letter))
        return
    if str_eq_nocase(arg1, "all"):
        room = r.room()
        if room is None:
            r.log("oforce called by object in NOWHERE")
            return
        for tch in room_people(g, room):
            if is_valid_target(g, tch, Gods.refuse):
                command_interpreter(g, tch, line)
        return
    ch, _ = r.target(arg1)
    if ch is None:
        r.log(str_format("{}force: no target found", r.letter))
    elif is_valid_target(g, ch, Gods.refuse):
        command_interpreter(g, ch, line)


# ---- a mob's --------------------------------------------------------------------------------------------------------


@ported("do_mdamage")
def do_mdamage(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    if mob_cmd_allowed(g, ch, True):
        damage(MobRunner(ch), argument)


@ported("do_mforce")
def do_mforce(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile force someone to do something. Must be mortal level, and the all argument only affects those
    in the room with the mobile."""
    if not mob_cmd_allowed(g, ch, True):
        return
    r = MobRunner(ch)
    arg, rest = take_arg(argument)
    if not arg or not rest:
        r.log("mforce: bad syntax")
        return
    if str_eq_nocase(arg, "all"):
        for i in g.each_connection():
            vch = i.character
            if vch is None:
                continue
            if (
                vch is not ch
                and not i.connected
                and vch.in_room == ch.in_room
                and vch.total_level() < ch.total_level()
                and ch.can_see(vch)
                and is_valid_target(g, vch, Gods.refuse)
            ):
                command_interpreter(g, vch, rest)
        return
    t = search_target(arg)
    by_uid = first_char(t.name) == _UID
    victim = r.victim(t)
    if victim is None:
        r.log(str_format("mforce: victim ({}) does not exist", t.name) if by_uid else "mforce: no such victim")
        return
    if victim is ch:
        r.log("mforce: forcing self")
        return
    if is_valid_target(g, victim, Gods.refuse):
        command_interpreter(g, victim, rest)


@ported("do_mkill")
def do_mkill(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """Lets the mobile kill any player or mobile without murder."""
    if not mob_cmd_allowed(g, ch, True):
        return
    r = MobRunner(ch)
    arg, _ = take_arg(argument)
    if not arg:
        r.log("mkill called with no argument")
        return
    t = search_target(arg)
    victim = r.victim(t)
    if victim is None:
        r.log(str_format("mkill: victim ({}) not found", t.name))
        return
    if victim is ch:
        r.log("mkill: victim is self")
        return
    if not victim.is_npc() and has_flag(victim, PrefFlag.NOHASSLE):
        r.log("mkill: target has nohassle on")
        return
    buf = victim.display_name()
    if ch.is_humanoid():
        attack = ("do_punch", "do_kick", "do_elbow", "do_knee", "do_kick", "do_punch", "do_punch")[
            rand_number(g, 1, 7) - 1
        ]
    else:
        attack = "do_bite"
    acmd(attack)(g, ch, buf, 0, 0)


@ported("do_mheal")
def do_mheal(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """Heals a stat of the mob."""
    if not mob_cmd_allowed(g, ch, False):
        return
    r = MobRunner(ch)
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg or not arg2:
        r.log("mheal called without an argument")
        return
    num = float(parse_int(arg2))
    if str_eq_nocase(arg, "pl"):
        ch.gain_health_percent(num, True)
    elif str_eq_nocase(arg, "ki"):
        ch.gain_ki_percent(num, True)
    elif str_eq_nocase(arg, "st"):
        ch.gain_stamina_percent(num, True)
    else:
        r.log("mheal called with wrong argument [pl | ki | st]")


@ported("do_mremember")
def do_mremember(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """Places someone into the mob's memory list."""
    if not mob_cmd_allowed(g, ch, True):
        return
    r = MobRunner(ch)
    arg, rest = take_arg(argument)
    if not arg:
        r.log("mremember: bad syntax")
        return
    t = search_target(arg)
    victim = r.victim(t, FindFlag.CHAR_WORLD)
    if victim is None:
        r.log(str_format("mremember: victim ({}) does not exist", t.name))
        return
    # create a structure and add it to the list
    mem = script_memory()
    ch.memory.append(mem)
    # fill in the structure
    mem.id = victim.id
    if rest:
        mem.cmd = rest


@ported("do_mforget")
def do_mforget(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    """Removes someone from the list."""
    if not mob_cmd_allowed(g, ch, True):
        return
    r = MobRunner(ch)
    arg, _ = take_arg(argument)
    if not arg:
        r.log("mforget: bad syntax")
        return
    t = search_target(arg)
    victim = r.victim(t, FindFlag.CHAR_WORLD)
    if victim is None:
        r.log(str_format("mforget: victim ({}) does not exist", t.name))
        return
    ch.memory[:] = [m for m in ch.memory if m.id != victim.id]
