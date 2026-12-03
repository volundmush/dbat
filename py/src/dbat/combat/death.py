"""Dying: die(), what can save a player from it, and where it takes them."""

from __future__ import annotations

from enum import Enum, auto
from typing import Final

from dbat.combat.corpse import make_corpse, make_player_corpse
from dbat.combat.groups import comrades_incensed
from dbat.consts import (
    PASSES_PER_SEC,
    AffFlag,
    Condition,
    ConnectionState,
    Direction,
    MobFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    act_to,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.entities.objects import read_object
from dbat.entities.relocate import char_to_room, obj_to_room
from dbat.entities.room_utils import room_get_dir_option, room_of
from dbat.net.messages import act, act_target, send_to_all, send_to_room
from dbat.races import Race
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import mob_vnum, obj_vnum, room_vnum
lazy from dbat.combat.rewards import kill_points
lazy from dbat.commands.informative.look import look_at_room
lazy from dbat.commands.misc.techniques import handle_multi_merge
lazy from dbat.commands.movement import carry_drop
lazy from dbat.db.etc.time_file import save_mud_time
lazy from dbat.db.objsave import Crash_delete_crashfile
lazy from dbat.db.players.pfile import save_char
lazy from dbat.dg import events
lazy from dbat.systems.fight import stop_fighting, update_pos

__all__ = ["death_cry", "die", "raw_kill"]

ARENA_LOBBY: Final = room_vnum(17875)
SNAKE_WAY: Final = room_vnum(6000)
NORTHRAN: Final = room_vnum(17900)
MIND: Final = room_vnum(1561)
MAP: Final = obj_vnum(17)
CLONE: Final = mob_vnum(25)

# The shadow dragons, with their dragon balls: (its number, the GameWorld field, the ball's name, the ball's vnum)
_SHADOW_DRAGONS: Final = (
    (1, "SHADOW_DRAGON1", "one", obj_vnum(20)), (2, "SHADOW_DRAGON2", "two", obj_vnum(21)),
    (3, "SHADOW_DRAGON3", "three", obj_vnum(22)), (4, "SHADOW_DRAGON4", "four", obj_vnum(23)),
    (5, "SHADOW_DRAGON5", "five", obj_vnum(24)), (6, "SHADOW_DRAGON6", "six", obj_vnum(25)),
    (7, "SHADOW_DRAGON7", "seven", obj_vnum(26)),
)  # fmt: skip


class Afterwards(Enum):
    """What becomes of a player who has died."""

    AFTERLIFE = auto()
    NORTHRAN = auto()
    PAST = auto()
    NEWBIE = auto()

    @classmethod
    def of(cls, ch: Character) -> Afterwards:
        if ch.in_past():
            return cls.PAST
        if ch.in_northran():
            return cls.NORTHRAN
        return cls.NEWBIE if ch.is_newbie() else cls.AFTERLIFE


def die(ch: Character, killer: Character | None) -> None:
    """ch dies, if nothing saves them."""
    if ch.is_npc():
        raw_kill(ch, killer)
        return
    set_flag(ch, PlayerFlag.HEALT, False)
    if _zenkai(ch) or _regenerates(ch) or _wished_immortal(ch):
        return
    for flag in (PlayerFlag.KILLER, PlayerFlag.THIEF):
        set_flag(ch, flag, False)
    for flag in (AffFlag.KNOCKED, AffFlag.SLEEP, AffFlag.PARALYZE):
        set_flag(ch, flag, False)
    if ch.in_arena():
        _out_of_the_arena(ch, killer)
        return
    if (
        not has_flag(ch, AffFlag.SPIRIT)
        and not has_flag(room_of(ch.world, ch.in_room), RoomFlag.PAST)
        and ch.total_level() > 8
    ):
        _mark_death(ch, killer)
    raw_kill(ch, killer)


# ---- what saves a player ----


def _zenkai(ch: Character) -> bool:
    """A saiyan full of life may come back from it."""
    if ch.race is not Race.SAIYAN or has_flag(ch, AffFlag.SPIRIT) or ch.life < 0.75 or rand_number(ch.world, 1, 4) != 4:
        return False
    set_flag(ch, PlayerFlag.GOOP, True)
    ch.gooptime = 0
    ch.lose_life_force_percent(0.5, 0)
    return True


def _regenerates(ch: Character) -> bool:
    """A majin or a bio-android full of life can pull their goop together again."""
    if ch.race is not Race.MAJIN and ch.race is not Race.BIO:
        return False
    life, most = ch.current_life_force(), ch.maximum_life_force()
    if life < most * 0.75 and not (has_flag(ch, PlayerFlag.SELFD2) and life >= most * 0.5):
        return False
    ch.lose_life_force_percent(2, -1)
    ch.lose_health_percent(1, 1)
    set_flag(ch, PlayerFlag.GOOP, True)
    ch.gooptime = 32
    return True


def _fed(ch: Character) -> None:
    for condition in (Condition.HUNGER, Condition.THIRST):
        if ch.condition(condition) >= 0:
            ch.set_condition(condition, 48)


def _wished_immortal(ch: Character) -> bool:
    if not has_flag(ch, PlayerFlag.IMMORTAL):
        return False
    g = ch.world
    act(g, "@c$n@w disappears right before dying. $n appears to be immortal.@n", True, ch, None, None,
        act_target(act_to.actor))  # fmt: skip
    act(g, "@c$n@w disappears right before dying. $n appears to be immortal.@n.", True, ch, None, None,
        act_target(act_to.room))  # fmt: skip
    ch.lose_health_percent(1, 1)
    ch.lose_ki_percent(1, 1)
    ch.lose_stamina_percent(1, 1)
    ch.remove_empty_affects_setting(AffFlag.POISON)
    _fed(ch)
    if ch.fighting is not None:
        stop_fighting(g, ch)
    ch.position = Position.SITTING
    ch.teleport_to(ch.sensei.start_room())
    return True


def _out_of_the_arena(ch: Character, killer: Character | None) -> None:
    """Nobody dies in the arena: they go back to its lobby, and so does who beat them."""
    g = ch.world
    _unwatch(ch)
    if killer is not None:
        _unwatch(killer)
        send_to_all(
            g,
            str_format("@R{}@r manages to defeat @R{}@r in the Arena!@n\r\n", killer.display_name(), ch.display_name()),
        )
        _let_go(killer)
        _let_go(ch)
        killer.teleport_to(ARENA_LOBBY)
    else:
        send_to_all(
            g, str_format("@R{}@r dies in the water of the Arena and is disqualified!@n\r\n", ch.display_name())
        )
    ch.leave()
    char_to_room(g, ch, ARENA_LOBBY)
    ch.lose_health_percent(1, 1)
    look_at_room(g, ch.in_room, ch, 0)
    _let_go(ch)


def _unwatch(ch: Character) -> None:
    """Nobody watches ch in the arena any more."""
    for d in ch.world.each_connection():
        if d.connected != ConnectionState.PLAYING:
            continue
        watcher = nn(d.character)
        if has_flag(watcher, PrefFlag.ARENAWATCH) and watcher.arenawatch == ch.idnum:
            set_flag(watcher, PrefFlag.ARENAWATCH, False)
            watcher.arenawatch = -1


# ---- death ----


def _mark_death(ch: Character, killer: Character | None) -> None:
    """How long until they can be brought back, by who killed them."""
    room = room_of(ch.world, ch.in_room)
    now = game_now(ch.world)
    if room_vnum(2002) <= nn(ch.in_room) <= room_vnum(2011):
        ch.deathtime = now
    elif has_flag(room, RoomFlag.AL) or has_flag(room, RoomFlag.HELL):
        ch.send("Your soul is saved from destruction by King Yemma. Why? Who knows.\r\n")
    else:
        if killer is not None and not killer.is_npc():
            ch.deathtime = now + 345600
            set_flag(ch, PlayerFlag.PDEATH, True)
        else:
            ch.deathtime = now + 7200
        ch.dcount += 1
    _fed(ch)


def death_cry(ch: Character) -> None:
    """The rooms around ch hear them die."""
    g = ch.world
    for door in Direction:
        if ch.can_go(door):
            send_to_room(
                g,
                nn(room_get_dir_option(g, ch.in_room, door)).to_room,
                "Your blood freezes as you hear someone's death cry.\r\n",
            )


def raw_kill(ch: Character, killer: Character | None) -> None:
    """ch is dead: nothing saves them now."""
    g = ch.world
    if ch.fighting is not None:
        stop_fighting(g, ch)
    while ch.affected:
        ch.remove_affect(ch.affected[0])
    # To make ordinary commands work in scripts.  welcor
    if ch.position not in (Position.SITTING, Position.SLEEPING, Position.RESTING):
        ch.position = Position.STANDING
    if killer is not None and not killer.is_npc():
        kill_points(ch, killer)
        if events.death(ch, killer):
            death_cry(ch)
    else:
        death_cry(ch)
    update_pos(g, ch)
    if ch.is_npc():
        _mob_dies(ch, killer)
    else:
        _player_dies(ch)


def _mob_dies(ch: Character, killer: Character | None) -> None:
    g = ch.world
    ch.lose_health_percent(1, 0)
    if has_flag(ch, MobFlag.DUMMY):
        ch.extract()
        return
    dragon = next((d for d in _SHADOW_DRAGONS if ch.is_shadow_dragon(d[0])), None)
    if dragon is not None:
        _, home, ball, vnum = dragon
        setattr(g, home, None)
        send_to_room(g, ch.in_room, str_format("@YThe {} star dragon ball falls to the ground!@n\r\n", ball))
        obj_to_room(g, nn(read_object(g, vnum)), ch.in_room)
    make_corpse(ch, killer)
    ch.purge_homing()
    ch.extract()
    if dragon is not None:
        _shadow_dragons_gone(g)


def _shadow_dragons_gone(g: GameWorld) -> None:
    """With the last of them dead, wishes aren't selfish any more."""
    if all(getattr(g, home) is None for _, home, _, _ in _SHADOW_DRAGONS):
        g.SELFISHMETER = 0
        save_mud_time(g, g.time_info)


def _player_dies(ch: Character) -> None:
    g = ch.world
    if (
        not has_flag(ch, AffFlag.SPIRIT)
        and not has_flag(room_of(g, ch.in_room), RoomFlag.PAST)
        and not room_vnum(17900) <= nn(ch.in_room) <= room_vnum(17999)
    ):
        if has_flag(ch, PlayerFlag.ABSORBED):
            set_flag(ch, PlayerFlag.ABSORBED, False)
        else:
            make_player_corpse(ch)
            ch.inventory.add(nn(read_object(g, MAP)))
    _let_go(ch)
    if ch.fighting is not None:
        stop_fighting(g, ch)
    for other in g.each_fighting():
        if other.fighting is ch:
            stop_fighting(g, other)
    afterwards = Afterwards.of(ch)
    match afterwards:
        case Afterwards.AFTERLIFE:
            ch.ghostify()
            ch.purge_homing()
            if ch.total_level() > 0 and ch.has_group():
                comrades_incensed(ch)
            ch.teleport_to(SNAKE_WAY)
        case Afterwards.NORTHRAN:
            ch.restore(False)
            ch.teleport_to(NORTHRAN)
            ch.send("You wake up and realise that you didn't die, how or why are a mystery.\r\n")
        case Afterwards.PAST:
            ch.restore(False)
            ch.teleport_to(MIND)
            ch.send("You wake up and realise that you died, but only in your mind.\r\n")
        case Afterwards.NEWBIE:
            ch.restore(False)
            ch.teleport_to(ch.sensei.start_room())
            ch.send(
                "\r\n@RYou should beware, when you reach level 9, you will actually die. So you\r\nshould learn to be more careful. Since when you die past that point and\r\nactually reach the afterlife you need to realise that being revived will\r\nnot be very easy. So treat your character's dying with as much care as\r\npossible.@n\r\n"  # noqa: E501
            )
    if (
        afterwards in (Afterwards.AFTERLIFE, Afterwards.NEWBIE)
        and ch.race is Race.ANDROID
        and not has_flag(ch, PlayerFlag.ABSORB)
        and ch.upgrade > 5
    ):
        loss = ch.upgrade // 5
        ch.upgrade -= loss
        ch.send("@rYou lose @R{}@r upgrade points!@n\r\n", add_commas(loss))
    Crash_delete_crashfile(ch)
    save_char(g, ch)
    ch.wait = g.config_info.ticks.pulse_violence * PASSES_PER_SEC


def _let_go(ch: Character) -> None:
    """Whatever ch had to do with anyone or anything is over."""
    chair = ch.sits
    if chair is not None:
        ch.sits = None
        chair.sitting = None
    if not ch.is_npc() and ch.clones > 0:
        for clone in ch.world.each_character():
            if clone.is_npc() and clone.mob_vnum() == CLONE and clone.original is ch:
                handle_multi_merge(ch.world, clone)
    if ch.carried_character() is not None:
        carry_drop(ch.world, ch, 2)
    carrier = ch.carrier()
    if carrier is not None:
        carry_drop(ch.world, carrier, 2)
    if (other := ch.drag) is not None:
        other.dragged = None
        ch.drag = None
    if (other := ch.dragged) is not None:
        other.drag = None
        ch.dragged = None
    if (other := ch.grappling) is not None:
        other.grap = -1
        other.grappled = None
        ch.grappling = None
        ch.grap = -1
    if (other := ch.grappled) is not None:
        other.grap = -1
        other.grappling = None
        ch.grappled = None
        ch.grap = -1
    if (other := ch.blocked) is not None:
        other.blocks = None
        ch.blocked = None
    if (other := ch.blocks) is not None:
        other.blocked = None
        ch.blocks = None
    if (other := ch.absorbing) is not None:
        other.absorbby = None
        ch.absorbing = None
    if (other := ch.absorbby) is not None:
        other.absorbing = None
        ch.absorbby = None
