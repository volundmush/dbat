"""The main loop, as libs/dbat/src/net/game_loop.cpp: so far running the commands queued on each connection, the end
of a pass (finish_sessions()), and the heartbeat's table, as the test harness drives them. A beat that isn't
ported raises when it comes due. (The loop itself and the sockets are P6.)"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    ALIAS_SIMPLE,
    MAX_INPUT_LENGTH,
    PASSES_PER_SEC,
    PULSE_1SEC,
    PULSE_2SEC,
    PULSE_AUCTION,
    PULSE_DG_SCRIPT,
    SECS_PER_MUD_HOUR,
    ConnectionState,
    act_to,
)
from dbat.entities.characters import desc_is_playing
from dbat.entities.object_utils import broken_update
from dbat.entities.relocate import char_to_room
from dbat.net.connection import time_out_menus, time_out_passwords
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld
from dbat.systems.aliases import find_alias, perform_complex_alias
from dbat.util.args import take_word
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
lazy from dbat.net.session import GameSession, QueuedLine

__all__ = [
    "finish_sessions",
    "game_heartbeat",
    "perform_alias",
    "run_commands",
]


def perform_alias(d: GameSession, line: str) -> tuple[bool, str]:
    """(alias.cpp) The line through the character's aliases: whether a complex one queued its lines, and the line."""
    ch = d.character
    assert ch is not None
    if ch.player_specials is None:  # Mobs don't have aliases.
        return False, line
    aliases = ch.aliases()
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
    perform_complex_alias(d.commands, rest, a)
    return True, line


def _next_command(d: GameSession) -> QueuedLine | None:
    """The line d is to run this pass, if any: none while its character waits out a command (each pass takes a pulse
    off the wait). A character who runs one is pulled back from the void, if it idled there, and waits a pulse."""
    ch = d.character
    if ch is not None:
        # Not combined to retain --(d->wait) behavior. -gg 2/20/98. If no wait state, no subtraction. If there is a
        # wait state then 1 is subtracted. Therefore we don't go less than 0 ever and don't require an 'if' bracket.
        ch.wait = ch.wait - (1 if ch.wait > 0 else 0)
        if ch.wait:
            return None

    line = d.commands.get()
    if line is None:
        return None

    if ch is not None:
        # Reset the idle timer & pull char back from void if necessary
        ch.timer = 0
        if d.state == ConnectionState.PLAYING and ch.was_in_room is not None:
            if ch.in_room is not None:
                ch.leave()
            char_to_room(ch, ch.was_in_room)
            ch.was_in_room = None
            act("$n has returned.", True, ch, None, None, act_target(act_to.room))
        ch.wait = 1
    d.has_prompt = False
    return line


def _run_command(d: GameSession, line: QueuedLine) -> None:
    """A line to the text being written, the menu d is in, or (through the aliases) the command interpreter."""
    comm = line.text
    if d.text_editor is not None:  # Writing boards, mail, etc.
        d.text_editor.add_line(comm)
        return
    if d.state != ConnectionState.PLAYING:  # In menus, etc.
        d.parse(comm)
        return
    if line.aliased:  # To prevent recursive aliases.
        d.has_prompt = True  # To get newline before next cmd output.
    else:
        queued, comm = perform_alias(d, comm)  # Run it through aliasing system
        if queued:
            nxt = d.commands.get()
            if nxt is not None:
                comm = nxt.text
    nn(d.character).execute_command(comm)  # Send it to interpreter


def run_commands(g: GameWorld) -> None:
    """Each session runs the next line it has queued, if it isn't waiting."""
    for _, d in list(g.descriptors.visit()):
        line = _next_command(d)
        if line is not None:
            _run_command(d, line)


def finish_sessions(g: GameWorld) -> None:
    """Marks the end of a pass over the input: prompts anyone left without output, closes anyone who is leaving."""

    # Print prompts for other descriptors who had no other output
    for d in g.each_connection():
        if not d.has_prompt:
            d.send("@n")
            d.has_prompt = True
    # Kick out folks in the CON_CLOSE or CON_DISCONNECT state
    for d in g.each_connection():
        if d.state in (ConnectionState.CLOSE, ConnectionState.DISCONNECT):
            d.close()


def _event_process(g: GameWorld) -> None:
    g.scheduler.process(g)


def _script_trigger_check(g: GameWorld) -> None:
    from dbat.dg.language import check_random_triggers

    check_random_triggers(g)


def _zone_update(g: GameWorld) -> None:
    from dbat.systems.zone_reset import zone_update

    zone_update(g)


def _dg_log_uid_stats(g: GameWorld) -> None:
    from dbat.dg.registry import log_id_stats

    log_id_stats(g)


def _record_usage(g: GameWorld) -> None:
    sockets_connected = sockets_playing = 0
    for d in g.each_connection():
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
    from dbat.combat.rounds import fight_rounds

    fight_rounds(g)


def _copyover_check(g: GameWorld) -> None:
    from dbat.net.copyover import copyover_check

    copyover_check(g)


def _homing_huge_broken(g: GameWorld) -> None:
    from dbat.combat.flight import charged_balls_tick, homing_balls_tick
    from dbat.systems.spec_procs import expire_auction_lots

    if rand_number(g, 1, 2) == 2:
        homing_balls_tick(g)
    expire_auction_lots(g)
    charged_balls_tick(g)
    broken_update(g)


def _finish_extractions(g: GameWorld) -> None:
    from dbat.entities.extract import finish_extractions

    finish_extractions(g)


def _ticks(g: GameWorld):
    return g.config_info.ticks


@dataclass(frozen=True, slots=True)
class _Beat:
    """What the heartbeat does, and every how many pulses (some of the periods are the configuration's)."""

    every: Callable[[GameWorld], int]
    run: Callable[[GameWorld], None]
    on: Callable[[GameWorld], bool] | None = None  # only when this is true, if there is one


def _hourly(g: GameWorld) -> None:
    from dbat.dg.language import check_hour_triggers
    from dbat.systems.magic import affect_update
    from dbat.systems.weather import weather_and_time

    weather_and_time(g, True)
    check_hour_triggers(g)
    affect_update(g)


def _autosave(g: GameWorld) -> None:
    """1 minute."""
    g.mins_since_crashsave += 1
    if g.mins_since_crashsave >= g.config_info.csd.autosave_time:
        g.mins_since_crashsave = 0
        from dbat.storage.houses import save_all_houses
        from dbat.systems.rent import Crash_save_all

        Crash_save_all(g)
        save_all_houses(g)


def _wish_sys(g: GameWorld) -> None:
    from dbat.commands.other.dragonballs import wishSYS

    wishSYS(g)


def _handle_songs(g: GameWorld) -> None:
    from dbat.commands.misc.songs import handle_songs

    handle_songs(g)


def _check_auction(g: GameWorld) -> None:
    from dbat.commands.objects import check_auction

    check_auction(g)


def _timed_dt(g: GameWorld) -> None:
    from dbat.systems.local_limits import timed_dt

    timed_dt(g, None)


def _timesave(g: GameWorld) -> None:
    from dbat.storage.etc import save_time

    save_time(g, g.time_info)


# In the order the heartbeat does them (game_loop.cpp's HEARTBEAT)
_HEARTBEAT: tuple[_Beat, ...] = (
    _Beat(lambda g: 1, _event_process),
    _Beat(lambda g: PULSE_DG_SCRIPT, _script_trigger_check),
    _Beat(lambda g: _ticks(g).pulse_zone * PASSES_PER_SEC, _zone_update),
    _Beat(lambda g: _ticks(g).pulse_idlepwd * PASSES_PER_SEC, time_out_passwords),  # 15 seconds
    _Beat(lambda g: PULSE_1SEC * 60, time_out_menus),
    _Beat(lambda g: PULSE_1SEC * 60 * 60, _dg_log_uid_stats),  # 1 hour
    _Beat(lambda g: PULSE_2SEC, _base_and_fish),
    _Beat(lambda g: PULSE_1SEC * 15, _handle_songs),
    _Beat(lambda g: PULSE_1SEC, _wish_sys),
    _Beat(lambda g: _ticks(g).pulse_mobile * PASSES_PER_SEC, _mobile_activity),
    _Beat(lambda g: PULSE_AUCTION, _check_auction),
    _Beat(lambda g: _ticks(g).pulse_idlepwd * PASSES_PER_SEC // 15, _fight_stack),  # 1 second
    _Beat(
        lambda g: (_ticks(g).pulse_idlepwd * PASSES_PER_SEC // 15) * 2,
        _homing_huge_broken,
    ),
    _Beat(lambda g: 1 * PASSES_PER_SEC, _copyover_check),  # EVERY second
    _Beat(lambda g: SECS_PER_MUD_HOUR * PASSES_PER_SEC, _hourly),
    _Beat(lambda g: (SECS_PER_MUD_HOUR // 3) * PASSES_PER_SEC, _point_update),
    _Beat(lambda g: _ticks(g).pulse_autosave * PASSES_PER_SEC, _autosave, lambda g: g.config_info.csd.auto_save),
    _Beat(lambda g: _ticks(g).pulse_sanity * 300 * PASSES_PER_SEC, _record_usage),
    _Beat(lambda g: _ticks(g).pulse_timesave * 900 * PASSES_PER_SEC, _timesave),
    _Beat(lambda g: 30 * PASSES_PER_SEC, _timed_dt),
    _Beat(lambda g: 1, _finish_extractions),  # Every pulse! Don't want them to stink the place up...
)


def game_heartbeat(g: GameWorld, heart_pulse: int) -> None:
    for b in _HEARTBEAT:
        if (b.on is None or b.on(g)) and not (heart_pulse % b.every(g)):
            b.run(g)
