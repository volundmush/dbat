"""Messages to players, as libs/dbat/src/net/messages.cpp: so far send_to_room() and act() as far as a zone reset
uses them. send_to_room() writes to descriptors' output buffers (sending them is networking, P6). act()'s message
itself (perform_act(): the $ codes, act triggers) comes with the commands (P5): until then an act() that would reach
someone raises, and one that reaches nobody (as at boot, where only mobs without act triggers are about) does
nothing, as in the C++."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import CON_PLAYING, POS_SLEEPING, SKILL_EAVESDROP, act_to, mob_trig, player_flag, pref_flag
from dbat.entities.accessors import char_by_id
from dbat.entities.character_utils import char_get_skill
from dbat.entities.room_utils import room_of
from dbat.flag_set import flag_set
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, char_data, obj_data
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.vnum import room_vnum

__all__ = ["act", "act_target", "send_to_room", "sendok"]


def send_to_room(g: GameWorld, room: room_vnum | None, text: str) -> None:
    """text to everyone in room with a descriptor, and to the players watching it (the arena) or listening in."""
    if room is None:
        return
    r = room_of(g, room)
    if r is not None:
        for id_ in r.people.ids():
            i = char_by_id(g, id_)
            if i is not None and i.desc is not None:
                write_to_output(g, i.desc, text)
    for _, d in g.descriptors.visit():
        if d.connected != CON_PLAYING or d.character is None:
            continue
        ch = d.character
        if ch.player_specials is not None and ch.player_specials.pref.test(pref_flag.arenawatch):
            raise NotImplementedError("send_to_room() with an arena watcher (arena_watch()): P5")
        if ch.listenroom is not None and ch.listenroom.value > 0:
            roll = rand_number(g, 1, 101)
            if ch.listenroom == room and char_get_skill(ch, SKILL_EAVESDROP) > roll:
                write_to_output(g, d, str_format("-----Eavesdrop-----\r\n{}\r\n-----Eavesdrop-----\r\n", text))


@dataclass(frozen=True, slots=True)
class act_target:
    """Whom act() tells, and how (comm.hpp): act_target(act_to.room, even_asleep=True)."""

    to: act_to
    even_asleep: bool = False  # even if they sleep
    no_trig: bool = False  # don't check act triggers
    sneak_resist: bool = False  # each roll their spot against the actor's move silently, if it sneaks
    hide_resist: bool = False  # ... or against its hide, if it hides


_ACT_BIT = flag_set(mob_trig, [mob_trig.act]).word(0)


def sendok(ch: char_data, to_sleeping: bool) -> bool:
    """act()/sub_write(): should ch receive this message? (to_sleeping: deliver even to sleeping characters)"""
    listens = ch.desc is not None or (ch.script is not None and bool(ch.script.types & _ACT_BIT))
    writing = ch.player_specials is not None and ch.player_specials.player_flags.test(player_flag.writing)
    return listens and (to_sleeping or ch.position > POS_SLEEPING) and not writing


def _perform_act(g: GameWorld, orig: str, ch: char_data | None, obj: obj_data | None, to: char_data) -> None:
    raise NotImplementedError("act() reaching someone (perform_act(): the $ codes, act triggers): P5")


def act(
    g: GameWorld,
    str_: str,
    hide_invisible: bool,
    ch: char_data | None,
    obj: obj_data | None,
    vict_obj: object | None,
    target: act_target,
) -> str | None:
    """Tells whom target says about something ch did, with obj and vict_obj; the message the last act() made (quirk:
    even when it sent nothing this time), or None if there has been none."""
    str_ = str_.split("\0", 1)[0]  # the message ends at a '\0', as a C string did
    if not str_:
        return None
    if (target.sneak_resist or target.hide_resist) and ch is not None:
        raise NotImplementedError("act() resisted by spotting a sneaking or hiding actor (roll_skill()): P5")

    g.dg_act_check = int(not target.no_trig)
    last = g.last_act_message or None
    type_ = target.to

    if type_ == act_to.actor:
        if ch is not None and sendok(ch, target.even_asleep):
            _perform_act(g, str_, ch, obj, ch)
        return None
    if type_ == act_to.vict:
        if isinstance(vict_obj, char_data) and sendok(vict_obj, target.even_asleep):
            _perform_act(g, str_, ch, obj, vict_obj)
        return None
    if type_ == act_to.gmote:
        if g.descriptors.size():
            raise NotImplementedError("a gmote with players connected: P5")
        return last

    # at this point type_ must be act_to.notvict or act_to.room
    if ch is not None and ch.in_room is not None:
        room = ch.in_room
    elif obj is not None and obj.in_room is not None:
        room = obj.in_room
    else:
        return None

    for _, d in g.descriptors.visit():  # the arena's watchers and the eavesdroppers
        if d.connected == CON_PLAYING:
            raise NotImplementedError("act() to a room with players connected (arena watchers, eavesdroppers): P5")

    r = room_of(g, room)
    assert r is not None
    for id_ in r.people.ids():
        to = char_by_id(g, id_)
        if to is None or not sendok(to, target.even_asleep) or to is ch:
            continue
        if type_ != act_to.room and to is vict_obj:
            continue
        _perform_act(g, str_, ch, obj, to)
    return last
