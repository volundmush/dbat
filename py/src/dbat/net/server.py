"""The server: the command line (apps/server/src/main.cpp), and booting the game and running its loop (init_game(),
libs/dbat/src/net/game_loop.cpp), with the signals (net/signals.cpp). The loop is loop/game_loop.py's GameLoop, driven
by net/poll_driver.py's PollDriver: one synchronous poll a pass, PASSES_PER_SEC passes a second ([DECIDED] for Step 1,
PYTHON_PORT.md).

    python -m dbat [-c] [-m] [-q] [-r] [-s] [-x] [-d dir] [-f config] [-o logfile] [port]
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from dataclasses import dataclass

from dbat.boot import boot_db, boot_world
from dbat.consts import (
    CONFIG_FILE,
    KILLSCRIPT_FILE,
    MAP_COLS,
    MAP_ROWS,
)
from dbat.entities.game_world import game_world_create
from dbat.entities.world_audit import world_audit
from dbat.loop.game_loop import GameLoop
from dbat.net import platform
from dbat.net.connection import close_all, get_max_players
from dbat.net.copyover import copyover_recover
from dbat.net.poll_driver import PollDriver
from dbat.storage.etc import load_config, load_toplist, save_time
from dbat.storage.files import read as read_text
from dbat.storage.paths import remove_file, touch
from dbat.structs import GameWorld, room_vnum
from dbat.systems.rent import Crash_save_all
from dbat.util.cscan import c_atol
from dbat.util.log import mud_log, setup_log
from dbat.util.rng import circle_srandom

__all__ = ["init_game", "main"]

signals_received = platform.signal_flags()


@dataclass(slots=True, eq=False)
class _Checkpoint:
    """The deadlock timer's check: unless the game loop has finished a pass since the last time it ran out, it is
    stuck. Dying anyway..."""

    loop: GameLoop
    passes: int = 0

    def check(self) -> None:
        if self.loop.passes == self.passes:
            mud_log("SYSERR: CHECKPOINT shutdown: tics not updated. (Infinite loop suspected)")
            os.abort()
        self.passes = self.loop.passes


def signal_setup(loop: GameLoop) -> None:
    platform.install_signals(signals_received)
    # the MUD aborts itself if it gets caught in an infinite loop for more than 3 minutes
    platform.start_deadlock_timer(180, _Checkpoint(loop).check)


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
                if g.room(room_vnum(n)) is not None:
                    v = room_vnum(n)
            else:
                at = len(words)  # from the first that isn't a number on, none
            g.mapnums[row][col] = v


def init_game(g: GameWorld, cmport: int) -> None:
    # We don't want to restart if we crash before we get up.
    touch(KILLSCRIPT_FILE)
    circle_srandom(g, g.now())
    mud_log("Finding player limit.")
    g.max_players = get_max_players(g)
    if not g.fCopyOver:  # After a copyover, the listener came across with the -C option
        mud_log("Opening mother connection.")
        g.listener = platform.listen_on(g.config_info.operation.DFLT_IP, cmport)
    g.scheduler.clear()
    boot_db(g)
    loop = GameLoop(g)
    mud_log("Signal trapping.")
    signal_setup(loop)
    mud_log("Loading Space Map. ")
    _load_surface_map(g)
    load_toplist(g)  # Load the toplist
    # If we made it this far, we will be able to restart without problem.
    remove_file(KILLSCRIPT_FILE)
    if g.fCopyOver:  # reload players
        copyover_recover(g)
    mud_log("Entering game loop.")
    PollDriver(loop, signals_received).run()

    Crash_save_all(g)
    mud_log("Closing all sockets.")
    close_all(g)
    if isinstance(g.listener, int):
        platform.close(g.listener)
    if g.circle_reboot != 2:
        g.save_all()
    mud_log("Saving current MUD time.")
    save_time(g, g.time_info)
    if g.circle_reboot:
        mud_log("Rebooting.")
        sys.exit(52)  # what's so great about HHGTTG, anyhow?
    mud_log("Normal termination of game.")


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
