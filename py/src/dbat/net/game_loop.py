"""The main loop, as libs/dbat/src/net/game_loop.cpp: so far running the commands queued on each connection, the end
of a pass (game_finish_descriptors()), and the heartbeat's table, as the test harness drives them. A beat that isn't
ported raises when it comes due. (The loop itself and the sockets are P6.)"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.command_interpreter import command_interpreter
from dbat.consts import (
    ALIAS_SIMPLE,
    CON_PLAYING,
    MAX_INPUT_LENGTH,
    PASSES_PER_SEC,
    PULSE_1SEC,
    PULSE_2SEC,
    PULSE_AUCTION,
    PULSE_DG_SCRIPT,
    SECS_PER_MUD_HOUR,
    act_to,
)
from dbat.db.players.aliases import find_alias, perform_complex_alias
from dbat.entities.character_utils import char_aliases
from dbat.entities.characters import desc_is_playing
from dbat.entities.iterate import each_desc
from dbat.entities.object_utils import broken_update
from dbat.entities.relocate import char_from_room, char_to_room
from dbat.net.connection import check_idle_menu, check_idle_passwords, close_socket
from dbat.net.input import get_from_q, process_input
from dbat.net.messages import act, act_target
from dbat.net.nanny import nanny
from dbat.net.output import process_output
from dbat.structs import GameWorld, descriptor_data
from dbat.util.args import take_word
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
lazy from dbat.olc.modify import string_add

__all__ = [
    "game_finish_descriptors",
    "game_heartbeat",
    "game_process_commands",
    "game_read_input",
    "game_send_output",
    "perform_alias",
]


def perform_alias(g: GameWorld, d: descriptor_data, line: str) -> tuple[bool, str]:
    """(alias.cpp) The line through the character's aliases: whether a complex one queued its lines, and the line."""
    ch = d.character
    assert ch is not None
    if ch.player_specials is None:  # Mobs don't have aliases.
        return False, line
    aliases = char_aliases(g, ch)
    if not aliases:  # bail out immediately if the guy doesn't have any aliases
        return False, line
    # find the alias we're supposed to match
    first_arg, rest = take_word(line)
    # bail out if it's null
    if not first_arg:
        return False, line
    # if the first arg is not an alias, return without doing anything
    a = find_alias(aliases, first_arg)
    if a is None:
        return False, line
    if a.type == ALIAS_SIMPLE:
        return False, a.replacement[: MAX_INPUT_LENGTH - 1]
    perform_complex_alias(d.input, rest, a)
    return True, line


def game_read_input(g: GameWorld, d: descriptor_data) -> int:
    """Reads what d has sent, queueing its lines: as process_input()."""
    return process_input(g, d)


def game_send_output(g: GameWorld, d: descriptor_data) -> int:
    return process_output(g, d)


def game_process_commands(g: GameWorld) -> None:
    for _, d in list(g.descriptors.visit()):
        # Not combined to retain --(d->wait) behavior. -gg 2/20/98. If no wait state, no subtraction. If there is a
        # wait state then 1 is subtracted. Therefore we don't go less than 0 ever and don't require an 'if' bracket.
        ch = d.character
        if ch is not None:
            ch.wait = ch.wait - (1 if ch.wait > 0 else 0)
            if ch.wait:
                continue

        nxt = get_from_q(d.input)
        if nxt is None:
            continue
        comm, aliased = nxt.text, nxt.aliased

        if ch is not None:
            # Reset the idle timer & pull char back from void if necessary
            ch.timer = 0
            if d.connected == CON_PLAYING and ch.was_in_room is not None:
                if ch.in_room is not None:
                    char_from_room(g, ch)
                char_to_room(g, ch, ch.was_in_room)
                ch.was_in_room = None
                act(g, "$n has returned.", True, ch, None, None, act_target(act_to.room))
            ch.wait = 1
        d.has_prompt = False

        if d.str is not None:  # Writing boards, mail, etc.
            string_add(g, d, comm)
            continue
        if d.connected != CON_PLAYING:  # In menus, etc.
            nanny(g, d, comm)
            continue
        if aliased:  # To prevent recursive aliases.
            d.has_prompt = True  # To get newline before next cmd output.
        else:
            queued, comm = perform_alias(g, d, comm)  # Run it through aliasing system
            if queued:
                nxt = get_from_q(d.input)
                if nxt is not None:
                    comm = nxt.text
        assert ch is not None
        command_interpreter(g, ch, comm)  # Send it to interpreter


def game_finish_descriptors(g: GameWorld) -> None:
    """Marks the end of a pass over the input: prompts anyone left without output, closes anyone who is leaving."""
    from dbat.consts import CON_CLOSE, CON_DISCONNECT
    from dbat.entities.iterate import each_desc
    from dbat.net.output import write_to_output

    # Print prompts for other descriptors who had no other output
    for d in each_desc(g):
        if not d.has_prompt:
            write_to_output(g, d, "@n")
            d.has_prompt = True
    # Kick out folks in the CON_CLOSE or CON_DISCONNECT state
    for d in each_desc(g):
        if d.connected in (CON_CLOSE, CON_DISCONNECT):
            close_socket(g, d)


def _event_process(g: GameWorld) -> None:
    from dbat.dg.dg_event import event_process

    event_process(g)


def _script_trigger_check(g: GameWorld) -> None:
    from dbat.dg.dg_scripts import script_trigger_check

    script_trigger_check(g)


def _zone_update(g: GameWorld) -> None:
    from dbat.db.reset import zone_update

    zone_update(g)


def _dg_log_uid_stats(g: GameWorld) -> None:
    from dbat.dg.dg_lookup import dg_log_uid_stats

    dg_log_uid_stats(g)


def _record_usage(g: GameWorld) -> None:
    sockets_connected = sockets_playing = 0
    for d in each_desc(g):
        sockets_connected += 1
        if desc_is_playing(d):
            sockets_playing += 1
    mud_log("nusage: {:<3d} sockets connected, {:<3d} sockets playing", sockets_connected, sockets_playing)


def _base_and_fish(g: GameWorld) -> None:
    from dbat.commands.misc.crafting import fish_update
    from dbat.commands.other.training import base_update

    base_update(g)
    fish_update(g)


def _point_update(g: GameWorld) -> None:
    from dbat.systems.local_limits import point_update

    point_update(g)


def _mobile_activity(g: GameWorld) -> None:
    from dbat.systems.mobact import mobile_activity

    mobile_activity(g)


def _fight_stack(g: GameWorld) -> None:
    from dbat.systems.fight import fight_stack

    fight_stack(g)


def _copyover_check(g: GameWorld) -> None:
    from dbat.net.copyover import copyover_check

    copyover_check(g)


def _homing_huge_broken(g: GameWorld) -> None:
    from dbat.systems.combat import homing_update, huge_update

    if rand_number(g, 1, 2) == 2:
        homing_update(g)
    huge_update(g)
    broken_update(g)


def _finish_extractions(g: GameWorld) -> None:
    from dbat.entities.extract import finish_extractions

    finish_extractions(g)


def _ticks(g: GameWorld):
    return g.config_info.ticks


@dataclass(frozen=True, slots=True)
class _beat:
    """What the heartbeat does, and every how many pulses (some of the periods are the configuration's)."""

    every: Callable[[GameWorld], int]
    run: Callable[[GameWorld], None]
    on: Callable[[GameWorld], bool] | None = None  # only when this is true, if there is one


def _hourly(g: GameWorld) -> None:
    from dbat.dg.dg_scripts import check_time_triggers
    from dbat.systems.magic import affect_update
    from dbat.systems.weather import weather_and_time

    weather_and_time(g, True)
    check_time_triggers(g)
    affect_update(g)


def _autosave(g: GameWorld) -> None:
    """1 minute."""
    g.mins_since_crashsave += 1
    if g.mins_since_crashsave >= g.config_info.csd.autosave_time:
        g.mins_since_crashsave = 0
        from dbat.db.house import House_save_all
        from dbat.db.objsave import Crash_save_all

        Crash_save_all(g)
        House_save_all(g)


def _wish_sys(g: GameWorld) -> None:
    from dbat.commands.other.dragonballs import wishSYS

    wishSYS(g)


def _handle_songs(g: GameWorld) -> None:
    from dbat.commands.misc.songs import handle_songs

    handle_songs(g)


def _check_auction(g: GameWorld) -> None:
    from dbat.commands.act_item import check_auction

    check_auction(g)


def _timed_dt(g: GameWorld) -> None:
    from dbat.systems.local_limits import timed_dt

    timed_dt(g, None)


def _timesave(g: GameWorld) -> None:
    from dbat.db.etc.time_file import save_mud_time

    save_mud_time(g, g.time_info)


# In the order the heartbeat does them (game_loop.cpp's HEARTBEAT)
_HEARTBEAT: tuple[_beat, ...] = (
    _beat(lambda g: 1, _event_process),
    _beat(lambda g: PULSE_DG_SCRIPT, _script_trigger_check),
    _beat(lambda g: _ticks(g).pulse_zone * PASSES_PER_SEC, _zone_update),
    _beat(lambda g: _ticks(g).pulse_idlepwd * PASSES_PER_SEC, check_idle_passwords),  # 15 seconds
    _beat(lambda g: PULSE_1SEC * 60, check_idle_menu),
    _beat(lambda g: PULSE_1SEC * 60 * 60, _dg_log_uid_stats),  # 1 hour
    _beat(lambda g: PULSE_2SEC, _base_and_fish),
    _beat(lambda g: PULSE_1SEC * 15, _handle_songs),
    _beat(lambda g: PULSE_1SEC, _wish_sys),
    _beat(lambda g: _ticks(g).pulse_mobile * PASSES_PER_SEC, _mobile_activity),
    _beat(lambda g: PULSE_AUCTION, _check_auction),
    _beat(lambda g: _ticks(g).pulse_idlepwd * PASSES_PER_SEC // 15, _fight_stack),  # 1 second
    _beat(
        lambda g: (_ticks(g).pulse_idlepwd * PASSES_PER_SEC // 15) * 2,
        _homing_huge_broken,
    ),
    _beat(lambda g: 1 * PASSES_PER_SEC, _copyover_check),  # EVERY second
    _beat(lambda g: SECS_PER_MUD_HOUR * PASSES_PER_SEC, _hourly),
    _beat(lambda g: (SECS_PER_MUD_HOUR // 3) * PASSES_PER_SEC, _point_update),
    _beat(lambda g: _ticks(g).pulse_autosave * PASSES_PER_SEC, _autosave, lambda g: g.config_info.csd.auto_save),
    _beat(lambda g: _ticks(g).pulse_sanity * 300 * PASSES_PER_SEC, _record_usage),
    _beat(lambda g: _ticks(g).pulse_timesave * 900 * PASSES_PER_SEC, _timesave),
    _beat(lambda g: 30 * PASSES_PER_SEC, _timed_dt),
    _beat(lambda g: 1, _finish_extractions),  # Every pulse! Don't want them to stink the place up...
)


def game_heartbeat(g: GameWorld, heart_pulse: int) -> None:
    for b in _HEARTBEAT:
        if (b.on is None or b.on(g)) and not (heart_pulse % b.every(g)):
            b.run(g)
