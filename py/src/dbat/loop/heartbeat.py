"""The heartbeat (libs/dbat/src/net/game_loop.cpp's HEARTBEAT): what the game does on its own as the pulses pass, each
beat every so many pulses, in a fixed order. The order is part of the game: the beats draw on the one random
generator, so moving one changes every roll after it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import PASSES_PER_SEC, PULSE_1SEC, PULSE_2SEC, PULSE_AUCTION, PULSE_DG_SCRIPT, SECS_PER_MUD_HOUR
from dbat.entities.characters import desc_is_playing
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
lazy from dbat.combat.flight import charged_balls_tick, homing_balls_tick
lazy from dbat.combat.rounds import fight_rounds
lazy from dbat.commands.misc.crafting import fish_update
lazy from dbat.commands.misc.songs import handle_songs
lazy from dbat.commands.objects import check_auction
lazy from dbat.commands.other.dragonballs import wishSYS
lazy from dbat.commands.other.training import base_update
lazy from dbat.dg.language import check_hour_triggers, check_random_triggers
lazy from dbat.dg.registry import log_id_stats
lazy from dbat.entities.extract import finish_extractions
lazy from dbat.entities.object_utils import broken_update
lazy from dbat.net.connection import time_out_menus, time_out_passwords
lazy from dbat.net.copyover import copyover_check
lazy from dbat.storage.etc import save_time
lazy from dbat.storage.houses import save_all_houses
lazy from dbat.structs import GameWorld
lazy from dbat.systems.local_limits import point_update, timed_dt
lazy from dbat.systems.magic import affect_update
lazy from dbat.systems.mobact import mobile_activity
lazy from dbat.systems.rent import Crash_save_all
lazy from dbat.systems.spec_procs import expire_auction_lots
lazy from dbat.systems.weather import weather_and_time
lazy from dbat.systems.zone_reset import zone_update

__all__ = ["HEARTBEAT", "Beat", "Heartbeat"]


@dataclass(frozen=True, slots=True)
class Beat:
    """What the heartbeat does, every how many pulses (some of the periods are the configuration's), and only when
    `when` says so, if there is a `when`."""

    name: str
    every: Callable[[GameWorld], int]
    run: Callable[[GameWorld], None]
    when: Callable[[GameWorld], bool] | None = None

    def due(self, g: GameWorld, pulse: int) -> bool:
        return (self.when is None or self.when(g)) and not pulse % self.every(g)


@dataclass(frozen=True, slots=True)
class Heartbeat:
    beats: tuple[Beat, ...]

    def run(self, g: GameWorld, pulse: int) -> None:
        """The beats due at this pulse, in order (pulse 0: every beat)."""
        for b in self.beats:
            if b.due(g, pulse):
                b.run(g)


# ---- what some beats do together (game_loop.cpp's lambdas) ----


def _record_usage(g: GameWorld) -> None:
    connected = playing = 0
    for d in g.each_connection():
        connected += 1
        if desc_is_playing(d):
            playing += 1
    mud_log("nusage: {:<3d} sockets connected, {:<3d} sockets playing", connected, playing)


def _base_and_fish(g: GameWorld) -> None:
    base_update(g)
    fish_update(g)


def _balls_and_broken(g: GameWorld) -> None:
    if rand_number(g, 1, 2) == 2:
        homing_balls_tick(g)
    expire_auction_lots(g)
    charged_balls_tick(g)
    broken_update(g)


def _hourly(g: GameWorld) -> None:
    weather_and_time(g, True)
    check_hour_triggers(g)
    affect_update(g)


def _autosave(g: GameWorld) -> None:
    """Each minute, and everyone and every house saved once the configured minutes have passed."""
    g.mins_since_crashsave += 1
    if g.mins_since_crashsave >= g.config_info.csd.autosave_time:
        g.mins_since_crashsave = 0
        Crash_save_all(g)
        save_all_houses(g)


def _ticks(g: GameWorld):
    return g.config_info.ticks


def _seconds(n: int) -> Callable[[GameWorld], int]:
    return lambda g: n * PASSES_PER_SEC


# In the order the heartbeat does them (game_loop.cpp's HEARTBEAT)
HEARTBEAT = Heartbeat((
    Beat("scheduled events", lambda g: 1, lambda g: g.scheduler.process(g)),
    Beat("random triggers", lambda g: PULSE_DG_SCRIPT, check_random_triggers),
    Beat("zone resets", lambda g: _ticks(g).pulse_zone * PASSES_PER_SEC, zone_update),
    Beat("idle at a password", lambda g: _ticks(g).pulse_idlepwd * PASSES_PER_SEC, time_out_passwords),  # 15 seconds
    Beat("idle in a menu", lambda g: PULSE_1SEC * 60, time_out_menus),
    Beat("DG id statistics", lambda g: PULSE_1SEC * 60 * 60, log_id_stats),  # 1 hour
    Beat("player ticks and fishing", lambda g: PULSE_2SEC, _base_and_fish),
    Beat("songs", lambda g: PULSE_1SEC * 15, handle_songs),
    Beat("wishes", lambda g: PULSE_1SEC, wishSYS),
    Beat("mobs", lambda g: _ticks(g).pulse_mobile * PASSES_PER_SEC, mobile_activity),
    Beat("auction", lambda g: PULSE_AUCTION, check_auction),
    Beat("fights", lambda g: _ticks(g).pulse_idlepwd * PASSES_PER_SEC // 15, fight_rounds),  # 1 second
    Beat("balls in flight, broken machines", lambda g: (_ticks(g).pulse_idlepwd * PASSES_PER_SEC // 15) * 2,
         _balls_and_broken),
    Beat("copyover countdown", _seconds(1), copyover_check),  # EVERY second
    Beat("the hour", lambda g: SECS_PER_MUD_HOUR * PASSES_PER_SEC, _hourly),
    Beat("regeneration", lambda g: (SECS_PER_MUD_HOUR // 3) * PASSES_PER_SEC, point_update),
    Beat("autosave", lambda g: _ticks(g).pulse_autosave * PASSES_PER_SEC, _autosave,
         lambda g: g.config_info.csd.auto_save),
    Beat("usage", lambda g: _ticks(g).pulse_sanity * 300 * PASSES_PER_SEC, _record_usage),  # quirk: pulse_sanity (L9)
    Beat("the time saved", lambda g: _ticks(g).pulse_timesave * 900 * PASSES_PER_SEC,
         lambda g: save_time(g, g.time_info)),
    Beat("timed death traps", _seconds(30), lambda g: timed_dt(g, None)),
    Beat("extractions", lambda g: 1, finish_extractions),  # Every pulse! Don't want them to stink the place up...
))  # fmt: skip
