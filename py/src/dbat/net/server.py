"""The server: the command line (apps/server/src/main.cpp), and booting the game and running its loop (init_game() and
game_loop(), libs/dbat/src/net/game_loop.cpp), with the signals (net/signals.cpp). Step 1's loop is the C++'s: one
synchronous poll a pass, PASSES_PER_SEC passes a second ([DECIDED], PYTHON_PORT.md).

    python -m dbat [-c] [-m] [-q] [-r] [-s] [-x] [-d dir] [-f config] [-o logfile] [port]
"""

from __future__ import annotations

import contextlib
import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    CONFIG_FILE,
    KILLSCRIPT_FILE,
    MAP_COLS,
    MAP_ROWS,
    OPT_USEC,
    PASSES_PER_SEC,
    AdminLevel,
    LogLevel,
)
from dbat.db.db import boot_db, boot_world
from dbat.db.etc.bans import free_ban_list
from dbat.db.etc.config_file import load_config
from dbat.db.etc.time_file import save_mud_time
from dbat.db.etc.toplist import topLoad
from dbat.db.objsave import Crash_save_all
from dbat.db.text.textfiles import reboot_wizlists
from dbat.entities.game_world import game_now, game_world_create
from dbat.entities.room_utils import room_of
from dbat.entities.world_audit import world_audit
from dbat.io.files import read_text
from dbat.io.paths import touch
from dbat.io.reader import c_atol
from dbat.net import platform
from dbat.net.connection import close_all_sockets, close_socket, get_max_players, new_descriptor
from dbat.net.copyover import copyover_recover
from dbat.net.game_loop import game_finish_descriptors, game_heartbeat, game_process_commands
from dbat.net.input import process_input
from dbat.net.output import process_output
from dbat.olc.genolc import save_all
from dbat.structs import GameWorld, room_vnum
from dbat.util.log import mud_log, mudlog, setup_log
from dbat.util.rng import circle_srandom

__all__ = ["init_game", "main"]

PULSE_TIME = OPT_USEC / 1_000_000  # one pass of the game loop, in seconds

tics_passed = 0  # for checkpointing
signals_received = platform.signal_flags()


def _checkpointing() -> None:
    """The deadlock timer ran out: unless the game loop has finished a pass since last time, it is stuck. Dying
    anyway..."""
    global tics_passed
    if not tics_passed:
        mud_log("SYSERR: CHECKPOINT shutdown: tics not updated. (Infinite loop suspected)")
        os.abort()
    tics_passed = 0


def signal_setup() -> None:
    platform.install_signals(signals_received)
    # the MUD aborts itself if it gets caught in an infinite loop for more than 3 minutes
    platform.start_deadlock_timer(180, _checkpointing)


def _load_surface_map(g: GameWorld) -> None:
    """The map's room vnums, row by row: from the first that isn't a number on (or the end of the file), NOWHERE."""
    try:
        # in the world directory, whatever it is called (the C++ opens ../data/surface.map: changed on purpose)
        words = read_text("surface.map").split()
    except OSError as e:
        mud_log("SYSERR: Unable to open surface.map: {}", e.strerror or "")
        sys.exit(1)
    at = 0
    for row in range(MAP_ROWS + 1):
        for col in range(MAP_COLS + 1):
            v: room_vnum | None = None
            if at < len(words) and words[at].lstrip("+-").isdigit():
                n = int(words[at])
                at += 1
                if room_of(g, room_vnum(n)) is not None:
                    v = room_vnum(n)
            else:
                at = len(words)  # from the first that isn't a number on, none
            g.mapnums[row][col] = v


def init_game(g: GameWorld, cmport: int) -> None:
    # We don't want to restart if we crash before we get up.
    touch(KILLSCRIPT_FILE)
    circle_srandom(g, game_now(g))
    mud_log("Finding player limit.")
    g.max_players = get_max_players(g)
    if not g.fCopyOver:  # After a copyover, the listener came across with the -C option
        mud_log("Opening mother connection.")
        g.listener = platform.listen_on(g.config_info.operation.DFLT_IP, cmport)
    g.scheduler.clear()
    boot_db(g)
    mud_log("Signal trapping.")
    signal_setup()
    mud_log("Loading Space Map. ")
    _load_surface_map(g)
    topLoad(g)  # Load the toplist
    # If we made it this far, we will be able to restart without problem.
    with contextlib.suppress(OSError):
        os.remove(KILLSCRIPT_FILE)
    if g.fCopyOver:  # reload players
        copyover_recover(g)
    mud_log("Entering game loop.")
    _game_loop(g)

    Crash_save_all(g)
    mud_log("Closing all sockets.")
    close_all_sockets(g)
    if isinstance(g.listener, int):
        platform.close(g.listener)
    if g.circle_reboot != 2:
        save_all(g)
    mud_log("Saving current MUD time.")
    save_mud_time(g, g.time_info)
    if g.circle_reboot:
        mud_log("Rebooting.")
        sys.exit(52)  # what's so great about HHGTTG, anyhow?
    mud_log("Normal termination of game.")


def _game_loop(g: GameWorld) -> None:
    global tics_passed
    listener = g.listener if isinstance(g.listener, int) else platform.no_handle
    last_time = time.monotonic()  # when the last pulse was due
    polled = platform.poll_set()  # [0] is the listener, then one per descriptor, in list order

    # The Main Loop. The Big Cheese. The Top Dog. The Head Honcho. The..
    while not g.circle_shutdown:
        # SIGHUP/SIGINT/SIGTERM: leave the loop so init_game() saves everyone and closes down properly
        if signals_received.shutdown:
            mud_log("Received signal {:d} (SIGHUP, SIGINT or SIGTERM).  Shutting down...", signals_received.shutdown)
            g.circle_shutdown = 1
            break

        # Sleep if we don't have any connections
        if not g.descriptors.size():
            alone = platform.poll_set()
            alone.add(listener, False)
            platform.drain_wakeup()
            alone.add(platform.wakeup_handle(), False)  # a signal, which the C++'s poll() woke for
            mud_log("No connections.  Going to sleep.")
            outcome = alone.wait(-1)
            if outcome == "interrupted" or (outcome == "ready" and alone.at(1).readable):
                platform.drain_wakeup()
                mud_log("Waking up to process signal.")
            elif outcome == "failed":
                platform.report_error("SYSERR: poll coma")
            else:
                mud_log("New connection.  Waking up.")
            last_time = time.monotonic()
            if signals_received.shutdown:
                continue

        # How long the previous pass took, and how many pulses were missed while asleep
        now = time.monotonic()
        process_time = max(now - last_time, 0.0)
        missed_pulses = int(process_time // PULSE_TIME)
        process_time %= PULSE_TIME

        # Sleep until the next pulse is due (through any signals)
        last_time = now - process_time + PULSE_TIME
        delay = last_time - time.monotonic()
        if delay > 0:
            time.sleep(delay)

        # Poll (without blocking) for new connections, input, output and hangups
        polled.clear()
        polled.add(listener, False)
        descs = list(g.each_connection())
        for d in descs:
            polled.add(d.sock if isinstance(d.sock, int) else platform.no_handle, True)
        while (waited := polled.wait(0)) != "ready":
            if waited == "failed":  # a signal arriving here is no reason to stop
                platform.report_error("SYSERR: poll")
                return
        for i, d in enumerate(descs, 1):
            d.ready = polled.at(i)

        # If there are new connections waiting, accept them. (They are polled from the next pulse on.)
        if polled.at(0).readable:
            new_descriptor(g)

        # Kick out sockets in an error state, and hung-up ones with nothing left to read
        for d in g.each_connection():
            r = d.ready
            if isinstance(r, platform.readiness) and (r.failed or (r.hung_up and not r.readable)):
                d.ready = platform.readiness()
                close_socket(g, d)

        # Process descriptors with input pending
        for d in g.each_connection():
            r = d.ready
            if isinstance(r, platform.readiness) and r.readable and process_input(g, d) < 0:
                close_socket(g, d)

        game_process_commands(g)

        # Send queued output out to the operating system (ultimately to user).
        for d in g.each_connection():
            r = d.ready
            if d.out.text and isinstance(r, platform.readiness) and r.writable:
                if process_output(g, d) < 0:
                    mud_log("ERROR: Tried to send output to dead socket!")
                else:
                    d.has_prompt = True

        game_finish_descriptors(g)

        # Now, we execute as many pulses as necessary--just one if we haven't missed any pulses, or make up for lost
        # time if we missed a few pulses by sleeping for too long.
        missed_pulses += 1
        if missed_pulses <= 0:
            mud_log("SYSERR: **BAD** MISSED_PULSES NONPOSITIVE ({:d}), TIME GOING BACKWARDS!!", missed_pulses)
            missed_pulses = 1
        # If we missed more than 30 seconds worth of pulses, just do 30 secs
        if missed_pulses > 30 * PASSES_PER_SEC:
            mud_log("SYSERR: Missed {:d} seconds worth of pulses.", missed_pulses // PASSES_PER_SEC)
            missed_pulses = 30 * PASSES_PER_SEC
        # Now execute the heartbeat functions
        while missed_pulses:
            missed_pulses -= 1
            g.pulse += 1
            game_heartbeat(g, g.pulse)

        # Check for any signals we may have received.
        if signals_received.reread_wizlist:
            signals_received.reread_wizlist = False
            mudlog(g, LogLevel.COMPLETE, AdminLevel.IMMORTAL, True, "Signal received - rereading wizlists.")
            reboot_wizlists(g)
        if signals_received.emergency_unban:
            signals_received.emergency_unban = False
            mudlog(
                g,
                LogLevel.BRIEF,
                AdminLevel.IMMORTAL,
                True,
                "Received SIGUSR2 - completely unrestricting game (emergent)",
            )
            free_ban_list(g)
            g.circle_restrict = 0
            g.invalid_list.clear()

        tics_passed += 1  # Update tics for deadlock protection


# ---- the command line ----


@dataclass(slots=True)
class _launch:
    """What the options decide that isn't kept on the game"""

    g: GameWorld
    program: str  # as it was run, for -h
    dir: str  # the data directory


def _print_usage(program: str) -> None:
    # From: Anil Mahajan <amahajan@proxicom.com>
    print(f"Usage: {program} [-c] [-m] [-x] [-q] [-r] [-s] [-d pathname] [port #]\n"
          "  -c             Enable syntax check mode.\n"
          "  -d <directory> Specify library directory (defaults to 'lib').\n"
          "  -f<file>       Use <file> for configuration.\n"
          "  -h             Print this command line argument help.\n"
          "  -m             Start in mini-MUD mode.\n"
          "  -o <file>      Write log to <file> instead of stderr.\n"
          "  -q             Quick boot (doesn't scan rent for object limits)\n"
          "  -r             Restrict MUD -- no new players allowed.\n"
          "  -s             Suppress special procedure assignments.\n"
          " Note:         These arguments are 'CaSe SeNsItIvE!!!'\n"
          "  -x             Load using secondary (ascii) files.")  # fmt: skip


def _set_logname(launch: _launch, value: str) -> None:
    launch.g.config_info.operation.LOGNAME = value


def _copyover(launch: _launch, value: str) -> None:
    """recover from copyover: this is the control socket"""
    launch.g.fCopyOver = True
    launch.g.listener = int(c_atol(value))


def _mini(launch: _launch, value: str) -> None:
    launch.g.mini_mud = 1
    launch.g.no_rent_check = 1
    print("Running in minimized mode & with no rent check.")


def _scheck(launch: _launch, value: str) -> None:
    launch.g.scheck = 1
    print("Syntax check mode enabled.")


def _quick(launch: _launch, value: str) -> None:
    launch.g.no_rent_check = 1
    print("Quick boot mode -- rent check supressed.")


def _restrict(launch: _launch, value: str) -> None:
    launch.g.circle_restrict = 1
    print("Restricting game -- no new players allowed.")


def _no_specials(launch: _launch, value: str) -> None:
    launch.g.no_specials = 1
    print("Suppressing assignment of special routines.")


def _xap(launch: _launch, value: str) -> None:
    """before there's a log, so this says only that it can't be logged (quirk)"""
    launch.g.xap_objs = True
    mud_log("Loading player objects from secondary (ascii) files.")


def _help(launch: _launch, value: str) -> None:
    _print_usage(launch.program)
    sys.exit(0)


def _set_dir(launch: _launch, value: str) -> None:
    launch.dir = value


_NOTHING, _VALUE, _ATTACHED = range(3)  # what an option takes: "-dlib" or "-d lib" for a value, only "-C5" attached

# An option: its letter, what it takes, what to say (and exit) if its value is missing, and what it does
_OPTIONS: dict[str, tuple[int, str, Callable[[_launch, str], None]]] = {
    "f": (_VALUE, "", lambda launch, value: None),  # read before the configuration is loaded
    "o": (_VALUE, "SYSERR: File name to log to expected after option -o.", _set_logname),
    "C": (_ATTACHED, "", _copyover),
    "d": (_VALUE, "SYSERR: Directory arg expected after option -d.", _set_dir),
    "m": (_NOTHING, "", _mini),
    "c": (_NOTHING, "", _scheck),
    "q": (_NOTHING, "", _quick),
    "r": (_NOTHING, "", _restrict),
    "s": (_NOTHING, "", _no_specials),
    "x": (_NOTHING, "", _xap),
    "h": (_NOTHING, "", _help),
}


def _read_config_option(g: GameWorld, args: list[str]) -> None:
    """-f is read first, from the options before the port. This pass knows no other option, so it takes the value of
    one such as "-d lib" for the port and stops there (quirk): "-d lib -f my.cfg" uses the default configuration."""
    pos = 1
    while pos < len(args) and args[pos].startswith("-"):
        arg = args[pos]
        if len(arg) > 1 and arg[1] == "f":
            if len(arg) > 2:
                g.config_info.CONFFILE = arg[2:]
            elif pos + 1 < len(args):
                pos += 1
                g.config_info.CONFFILE = args[pos]
            else:
                print("SYSERR: File name to read from expected after option -f.")
                sys.exit(1)
        pos += 1


def _read_options(args: list[str], launch: _launch) -> None:
    """The options, then the port if there is one"""
    pos = 1
    while pos < len(args) and args[pos].startswith("-"):
        arg = args[pos]
        letter = arg[1] if len(arg) > 1 else "\0"
        option = _OPTIONS.get(letter)
        if option is None:  # said, and passed over
            print(f"SYSERR: Unknown option -{letter} in argument string.")
            pos += 1
            continue
        takes, missing, apply = option
        value = ""
        if takes != _NOTHING:
            if len(arg) > 2 or takes == _ATTACHED:
                value = arg[2:]
            elif pos + 1 < len(args):
                pos += 1
                value = args[pos]
            elif missing:
                print(missing)
                sys.exit(1)
        apply(launch, value)
        pos += 1
    if pos < len(args):
        port = args[pos]
        if not port or not port[0].isdigit():
            print(f"Usage: {args[0]} [-c] [-m] [-q] [-r] [-s] [-d pathname] [port #]")
            sys.exit(1)
        launch.g.port = c_atol(port)
        if launch.g.port <= 1024:
            print(f"SYSERR: Illegal port number {launch.g.port:d}.")
            sys.exit(1)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    g = game_world_create()
    # Until signal_setup() runs. The deadlock timer outlives a copyover's exec, and an older server won't have stopped
    # it, so this process could otherwise die part way through booting.
    platform.stop_deadlock_timer()
    g.launch_args = args
    g.launch_dir = os.getcwd()

    _read_config_option(g, args)
    if not g.config_info.CONFFILE:
        g.config_info.CONFFILE = CONFIG_FILE
    load_config(g)

    g.port = g.config_info.operation.DFLT_PORT
    launch = _launch(g, args[0], g.config_info.operation.DFLT_DIR)
    _read_options(args, launch)

    # All arguments have been parsed, try to open log file.
    setup_log(g.config_info.operation.LOGNAME, g.fCopyOver)
    mud_log("Using {} for configuration.", g.config_info.CONFFILE)
    g.xap_objs = True
    try:
        os.chdir(launch.dir)
    except OSError as e:
        print(f"SYSERR: Fatal error changing to data directory: {e.strerror}", file=sys.stderr)
        sys.exit(1)
    mud_log("Using {} as data directory.", launch.dir)

    if g.scheck:
        boot_world(g)
        world_audit(g, lambda problem: mud_log("SYSERR: World audit: {}", problem))
    else:
        mud_log("Running game on port {:d}.", g.port)
        init_game(g, g.port)
    # game_world_free_contents() frees the world here, which the collector does for Python; only its log lines are
    # left (destroy_db() sends and writes nothing: every connection is closed by now)
    mud_log("Clearing game world.")
    mud_log("Freeing Assemblies.")  # the end of destroy_db()
    if not g.scheck:
        mud_log("Clearing other memory.")
    mud_log("Done.")
    return 0
