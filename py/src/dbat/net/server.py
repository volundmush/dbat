"""The server: the command line (apps/server/src/main.cpp), and booting the game and running its loop (init_game(),
libs/dbat/src/net/game_loop.cpp), with the signals (net/signals.cpp). The loop is loop/game_loop.py's GameLoop, driven
by net/async_driver.py's AsyncDriver on asyncio (PORT_HISTORY.md §8.21), PASSES_PER_SEC passes a second. Its clients
come over the web port (net/web.py), telnet's through the Portal (python -m dbat.portal).

    python -m dbat [-c] [-m] [-q] [-r] [-s] [-d dir] [-f config] [-o logfile]
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import NoReturn

from dbat.boot import boot_db, boot_world
from dbat.consts import (
    CONFIG_FILE,
    KILLSCRIPT_FILE,
    MAP_COLS,
    MAP_ROWS,
)
from dbat.entities.game_world import game_world_create
from dbat.entities.world_audit import world_audit
from dbat.load_error import LoadError
from dbat.loop.game_loop import GameLoop
from dbat.net import platform
from dbat.net.async_driver import AsyncDriver
from dbat.net.connection import close_all, get_max_players
from dbat.net.resume import start_resume_clock
from dbat.net.web_port import WebOptions, WebPort, WebPortError
from dbat.storage.etc import load_config, load_toplist, save_time
from dbat.storage.files import read as read_text
from dbat.storage.paths import remove_file, touch
from dbat.storage.structures import save_changed_structures
from dbat.structs import GameWorld, room_vnum
from dbat.systems.config import load_default_config
from dbat.systems.rent import save_changed_players
from dbat.util.log import add_json_log, mud_log, route_standard_logging, setup_log
from dbat.util.rng import circle_srandom
from dbat.util.stringutils import parse_int

# lazy: they bring SQLAlchemy, which the tests of the options can do without
lazy from dbat.database.accounts import SqlAccounts
lazy from dbat.database.changes import SqlChanges
lazy from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database
lazy from dbat.database.world import SqlWorld
lazy from dbat.net.staff import fill_superuser_levels

# lazy: it brings FastAPI and Weft, which only a server that boots needs
lazy from dbat.net.web import WebServer

# lazy: pydantic takes a tenth of a second to import, and only main() needs the settings
lazy from dbat.settings import ServerSettings, SettingsError, load_settings

__all__ = ["GameServer", "LaunchOptions", "launch_options", "main", "read_config_option", "read_options"]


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


def _load_surface_map(g: GameWorld) -> None:
    """The map's room vnums, row by row: from the first that isn't a number on (or the end of the file), NOWHERE."""
    try:
        # in the world directory, whatever it is called (the C++ opens ../data/surface.map: changed on purpose)
        words = read_text("surface.map").split()
    except OSError as e:
        mud_log(f"SYSERR: Unable to open surface.map: {e.strerror or ''}")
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


def _cant_load(why: LoadError | DatabaseError) -> NoReturn:
    """The server ends: the world can't be loaded, and trying again won't mend it."""
    mud_log(f"SYSERR: {why}")
    print(f"SYSERR: {why}", file=sys.stderr)
    sys.exit(1)


@dataclass(slots=True, eq=False)
class GameServer:
    """The game served on its web port (game_loop.cpp's init_game()): booted, run by its driver until it shuts down,
    then everyone and everything saved. heard is what the signal handlers were told, for the loop to act on."""

    g: GameWorld
    heard: platform.SignalFlags = field(default_factory=lambda: platform.SignalFlags())
    loop: GameLoop | None = None
    web: WebOptions = field(default_factory=lambda: WebOptions())
    _port: WebPort | None = None  # bound by boot()

    def serve(self) -> None:
        self.boot()
        self.run()
        self.shut_down()

    def _cant_listen(self, why: WebPortError) -> NoReturn:
        """The server ends, and autorun.sh with it: nobody could reach the game, and trying again won't mend it."""
        touch(KILLSCRIPT_FILE)
        mud_log(f"SYSERR: {why}")
        sys.exit(1)

    def boot(self) -> None:
        """The port taken (it isn't open until run()), the world, the signals and the deadlock timer, the space map and
        the top lists."""
        g = self.g
        # We don't want to restart if we crash before we get up.
        touch(KILLSCRIPT_FILE)
        circle_srandom(g, g.now())
        mud_log("Finding player limit.")
        g.max_players = get_max_players(g)
        self._port = WebServer(self.web)
        try:
            self._port.bind()  # first, as it may fail
        except WebPortError as e:
            self._cant_listen(e)
        g.scheduler.clear()
        try:
            boot_db(g)
        except LoadError as e:
            _cant_load(e)
        if staffed := fill_superuser_levels(g):
            mud_log(f"Admin panel levels set for {staffed} accounts, from their characters.")
        self.loop = loop = GameLoop(g)
        mud_log("Signal trapping.")
        platform.install_signals(self.heard)
        # the MUD aborts itself if it gets caught in an infinite loop for more than 3 minutes; not under a debugger,
        # where a pause at a breakpoint isn't one
        if platform.debugger_attached():
            mud_log("A debugger is attached: no deadlock timer.")
        else:
            platform.start_deadlock_timer(180, _Checkpoint(loop).check)
        mud_log("Loading Space Map. ")
        _load_surface_map(g)
        load_toplist(g)  # Load the toplist
        # If we made it this far, we will be able to restart without problem.
        remove_file(KILLSCRIPT_FILE)
        start_resume_clock(g)
        if g.fCopyOver:
            mud_log("Back after a copyover.")
            g.PCOUNTDAY = g.now() + 60

    def run(self) -> None:
        mud_log("Entering game loop.")
        assert self.loop is not None and self._port is not None
        try:
            AsyncDriver(self.loop, self.heard, web=self._port).run()
        except WebPortError as e:
            self._cant_listen(e)

    def shut_down(self) -> None:
        """Everyone saved and every connection closed; the world saved (unless it's a reboot without saving) and the
        time; then out, with 52 for a reboot (what autorun.sh restarts on)."""
        g = self.g
        save_changed_players(g)
        mud_log("Closing all sockets.")
        close_all(g)
        if g.circle_reboot != 2:
            g.save_all()
        save_changed_structures(g)  # (what lies in them: as players' things are saved, whatever the reboot)
        mud_log("Saving current MUD time.")
        save_time(g, g.time_info)
        if g.circle_reboot:
            mud_log("Rebooting.")
            sys.exit(52)  # what's so great about HHGTTG, anyhow?
        mud_log("Normal termination of game.")


# ---- the command line ----


@dataclass(slots=True)
class LaunchOptions:
    """What the options decide that isn't kept on the game"""

    g: GameWorld
    program: str  # as it was run, for -h
    dir: str  # the data directory
    poll_asked: bool = False  # -P, which does nothing now: the log says so
    port_given: str = ""  # a telnet port, which does nothing now either
    older_copyover: bool = False  # -C: a server from before telnet was the Portal's has handed its sockets across
    restrict: int | None = None  # -R: the wizlock before a copyover, which stays
    log_file: str = ""  # -o; empty: stderr


def launch_options(g: GameWorld, program: str, settings: ServerSettings) -> LaunchOptions:
    """What the settings say (dbat/settings.py), each falling back to the default configuration's (the database's
    is in the data folder, so it comes after); the command line comes after, over both. None of it is written into
    the configuration, which a cedit save would save."""
    op = g.config_info.operation
    return LaunchOptions(
        g,
        program,
        settings.data_dir if settings.data_dir is not None else op.DFLT_DIR,
        log_file=settings.log_file if settings.log_file is not None else op.LOGNAME,
    )


def _print_usage(program: str) -> None:
    # From: Anil Mahajan <amahajan@proxicom.com>
    print(
        f"Usage: {program} [-c] [-m] [-q] [-r] [-s] [-d pathname]\n"
        "  -c             Enable syntax check mode.\n"
        "  -d <directory> Specify library directory (defaults to 'lib').\n"
        "  -f<file>       Use <file> for configuration.\n"
        "  -h             Print this command line argument help.\n"
        "  -m             Start in mini-MUD mode.\n"
        "  -o <file>      Write log to <file> instead of stderr.\n"
        "  -q             Quick boot (doesn't scan rent for object limits)\n"
        "  -r             Restrict MUD -- no new players allowed.\n"
        "  -s             Suppress special procedure assignments.\n"
        " Note:         These arguments are 'CaSe SeNsItIvE!!!'"
    )


def _set_logname(launch: LaunchOptions, value: str) -> None:
    """-o: the log file, for this run only (never into etc/config, as a cedit save would have written it)"""
    launch.log_file = value


def _copyover(launch: LaunchOptions, value: str) -> None:
    """-R: back from a copyover, with the wizlock as it was"""
    launch.g.fCopyOver = True
    launch.restrict = parse_int(value)


def _older_copyover(launch: LaunchOptions, value: str) -> None:
    """-C: a copyover by a server that still had a telnet port, whose sockets nobody can take over now"""
    launch.g.fCopyOver = launch.older_copyover = True


def _asyncio(launch: LaunchOptions, value: str) -> None:
    """-A: nothing (the game loop always runs on asyncio). Kept, as -P is, for servers started with it, which a copyover
    starts again with it"""


def _poll(launch: LaunchOptions, value: str) -> None:
    """-P: nothing, but a word in the log. It ran the game loop with a synchronous poll, until Step 2's S4"""
    launch.poll_asked = True


def _mini(launch: LaunchOptions, value: str) -> None:
    launch.g.mini_mud = 1
    launch.g.no_rent_check = 1
    print("Running in minimized mode & with no rent check.")


def _scheck(launch: LaunchOptions, value: str) -> None:
    launch.g.scheck = 1
    print("Syntax check mode enabled.")


def _quick(launch: LaunchOptions, value: str) -> None:
    launch.g.no_rent_check = 1
    print("Quick boot mode -- rent check supressed.")


def _restrict(launch: LaunchOptions, value: str) -> None:
    launch.g.circle_restrict = 1
    print("Restricting game -- no new players allowed.")


def _no_specials(launch: LaunchOptions, value: str) -> None:
    launch.g.no_specials = 1
    print("Suppressing assignment of special routines.")


def _help(launch: LaunchOptions, value: str) -> None:
    _print_usage(launch.program)
    sys.exit(0)


def _set_dir(launch: LaunchOptions, value: str) -> None:
    launch.dir = value


def _read_later(launch: LaunchOptions, value: str) -> None:
    """-f: read before the configuration is loaded (read_config_option)"""


class Takes(Enum):
    """What an option takes."""

    NOTHING = auto()
    VALUE = auto()  # "-dlib" or "-d lib"
    ATTACHED = auto()  # only "-R5"


@dataclass(frozen=True, slots=True)
class Option:
    takes: Takes
    missing: str  # what to say (and exit) if its value is missing; nothing, to apply it with none
    apply: Callable[[LaunchOptions, str], None]


_OPTIONS: dict[str, Option] = {
    "A": Option(Takes.NOTHING, "", _asyncio),
    "P": Option(Takes.NOTHING, "", _poll),
    "f": Option(Takes.VALUE, "", _read_later),
    "o": Option(Takes.VALUE, "SYSERR: File name to log to expected after option -o.", _set_logname),
    "R": Option(Takes.ATTACHED, "", _copyover),
    "C": Option(Takes.ATTACHED, "", _older_copyover),
    "d": Option(Takes.VALUE, "SYSERR: Directory arg expected after option -d.", _set_dir),
    "m": Option(Takes.NOTHING, "", _mini),
    "c": Option(Takes.NOTHING, "", _scheck),
    "q": Option(Takes.NOTHING, "", _quick),
    "r": Option(Takes.NOTHING, "", _restrict),
    "s": Option(Takes.NOTHING, "", _no_specials),
    "h": Option(Takes.NOTHING, "", _help),
}


def read_config_option(g: GameWorld, args: list[str]) -> None:
    """-f is read first, from the options before anything else (the others' values passed over, as read_options() takes
    them)."""
    pos = 1
    while pos < len(args) and args[pos].startswith("-"):
        arg = args[pos]
        letter = arg[1] if len(arg) > 1 else "\0"
        if letter != "f":
            option = _OPTIONS.get(letter)
            if option is not None and option.takes is Takes.VALUE and len(arg) == 2:
                pos += 1  # its value
        else:
            if len(arg) > 2:
                g.config_info.CONFFILE = arg[2:]
            elif pos + 1 < len(args):
                pos += 1
                g.config_info.CONFFILE = args[pos]
            else:
                print("SYSERR: File name to read from expected after option -f.")
                sys.exit(1)
        pos += 1


def read_options(args: list[str], launch: LaunchOptions) -> None:
    """The options, then a telnet port if there is one, as autorun.sh still gives"""
    pos = 1
    while pos < len(args) and args[pos].startswith("-"):
        arg = args[pos]
        letter = arg[1] if len(arg) > 1 else "\0"
        option = _OPTIONS.get(letter)
        if option is None:  # said, and passed over
            print(f"SYSERR: Unknown option -{letter} in argument string.")
            pos += 1
            continue
        value = ""
        if option.takes is not Takes.NOTHING:
            if len(arg) > 2 or option.takes is Takes.ATTACHED:
                value = arg[2:]
            elif pos + 1 < len(args):
                pos += 1
                value = args[pos]
            elif option.missing:
                print(option.missing)
                sys.exit(1)
        option.apply(launch, value)
        pos += 1
    if pos < len(args):
        port = args[pos]
        if not port or not port[0].isdigit():
            print(f"Usage: {args[0]} [-c] [-m] [-q] [-r] [-s] [-d pathname]")
            sys.exit(1)
        launch.port_given = port
    if launch.restrict is not None:
        launch.g.circle_restrict = launch.restrict


def open_accounts(g: GameWorld, database: str | None) -> SqlAccounts:
    """The accounts, from the database: the file named, or the data folder's own (the current directory).
    DatabaseError if it can't be used, or has none while there are still account files, which it would go on without."""
    path = database or DATABASE_FILE
    engine = open_database(path)
    accounts = SqlAccounts(engine)
    if not accounts.count() and next(Path("user").glob("*/*.usr"), None) is not None:
        raise DatabaseError(
            f"there are account files in {os.path.abspath('user')}, and none of the accounts are in the database yet. "
            f"Run: python -m dbat.import_accounts {os.getcwd()}"
        )
    g.accounts = accounts
    g.changes = SqlChanges(engine)
    g.world_store = SqlWorld(engine)
    mud_log("Using the database's configuration.")
    load_config(g)
    return accounts


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    try:
        settings = load_settings()
    except SettingsError as e:
        print(f"SYSERR: {e}", file=sys.stderr)
        sys.exit(1)
    g = game_world_create()
    # Until the server's boot starts it again (it outlives a copyover's exec)
    platform.stop_deadlock_timer()
    g.launch_args = args
    g.launch_dir = os.getcwd()
    web = settings.web()  # here, as its paths are from this folder
    database = os.path.abspath(settings.database) if settings.database else None

    read_config_option(g, args)
    if not g.config_info.CONFFILE:
        g.config_info.CONFFILE = CONFIG_FILE
    load_default_config(g)  # (the database's, over them, once it's open: it's in the data folder)

    launch = launch_options(g, args[0], settings)
    read_options(args, launch)

    # All arguments have been parsed, try to open log file.
    setup_log(launch.log_file, g.fCopyOver)
    if launch.poll_asked:
        mud_log("-P does nothing now: the poll driver is gone, and the game loop runs on asyncio.")
    if launch.port_given:
        mud_log(f"Port {launch.port_given} isn't opened: telnet players connect to the Portal (python -m dbat.portal).")
    if launch.older_copyover:
        mud_log(f"The last server's telnet connections closed: {platform.close_inherited_sockets()}.")
    route_standard_logging()  # asyncio's messages, and any library's, into the same log
    if settings.log_json:
        add_json_log(settings.log_json)
    try:
        os.chdir(launch.dir)
    except OSError as e:
        print(f"SYSERR: Fatal error changing to data directory: {e.strerror}", file=sys.stderr)
        sys.exit(1)
    mud_log(f"Using {launch.dir} as data directory.")

    if g.scheck:
        try:
            g.world_store = SqlWorld(open_database(database or DATABASE_FILE))
            load_config(g)
            boot_world(g)
        except (LoadError, DatabaseError) as e:
            _cant_load(e)
        world_audit(g, lambda problem: mud_log(f"SYSERR: World audit: {problem}"))
    else:
        try:
            accounts = open_accounts(g, database)
        except DatabaseError as e:
            mud_log(f"SYSERR: {e}")
            print(f"SYSERR: {e}", file=sys.stderr)
            sys.exit(1)
        try:
            GameServer(g, web=web).serve()
        finally:
            accounts.close()
    # game_world_free_contents() frees the world here, which the collector does for Python; only its log lines are
    # left (destroy_db() sends and writes nothing: every connection is closed by now)
    mud_log("Clearing game world.")
    mud_log("Freeing Assemblies.")  # the end of destroy_db()
    if not g.scheck:
        mud_log("Clearing other memory.")
    mud_log("Done.")
    return 0
