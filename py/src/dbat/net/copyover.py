"""Copyover: the warnings before one, and the server started afresh in its own process, with everything saved.

It once handed telnet's sockets to the new process. Now every client is told that the server is restarting (its bye),
and takes its session up again when it's back (net/resume.py); the Portal does that for telnet players, who stay
connected to it. Unlike "shutdown reboot", it needs nothing to start the server again."""

from __future__ import annotations

import os
import sys

from dbat.consts import AdminLevel, ConnectionState, LogLevel
from dbat.net import platform
from dbat.net.resume import note_resume_rooms
from dbat.storage.etc import save_time
from dbat.storage.houses import save_all_houses
from dbat.storage.players import save_player
from dbat.storage.structures import save_changed_structures
from dbat.structs import GameWorld
from dbat.systems.rent import save_belongings
from dbat.util.log import mud_log, mudlog

__all__ = ["copyover_check", "dismiss_for_copyover", "execute_copyover", "finish_copyover", "game_info"]


def game_info(g: GameWorld, text: str) -> None:
    """A copyover notice to everyone playing (or editing rooms, objects or mobs)."""
    for i in g.each_connection():
        if i.state != ConnectionState.PLAYING and i.state not in (
            ConnectionState.REDIT,
            ConnectionState.OEDIT,
            ConnectionState.MEDIT,
        ):
            continue
        if i.character is None:
            continue
        i.send("@r-@R=@D<@GCOPYOVER@D>@R=@r- @W")
        i.send(text)
        i.send("@n\r\n@R>>>@GMake sure to pick up your bed items and save.@n\r\n")


def copyover_check(g: GameWorld) -> None:
    """Counts a timed copyover down a second, warning everyone as it goes, and runs it at the end."""
    if not g.copyover_timer:
        return
    g.copyover_timer -= 1
    left = g.copyover_timer
    if not left:
        execute_copyover(g)
        return  # only if it was aborted
    # Each minute, then every ten seconds of the last minute, then every five of the last thirty
    if left > 59:
        if left % 60 == 0:
            game_info(g, f"A copyover will be performed in {left // 60} minute{'s' if left // 60 > 1 else ''}.")
    elif left % (10 if left > 29 else 5) == 0:
        game_info(g, f"A copyover will be performed in {left} seconds.")


def _save_players(g: GameWorld) -> None:
    """Saves everyone in the game, who are all link-dead by now."""
    for ch in list(g.each_character()):
        if not ch.is_npc():
            save_belongings(ch)
            save_player(ch)


_FOLD = "\t@R \x07\x07\x07The universe stops for a moment as space and time fold.@n\r\n"


def _executable(g: GameWorld) -> str | None:
    """What a copyover runs; None, and the log says so, if it can't be run, while the game can simply carry on."""
    exe = platform.executable_path()
    if exe is None:
        why = "can't run the server binary: not executable"
        mudlog(g, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, f"SYSERR: Copyover aborted: {why}")
    return exe


def execute_copyover(g: GameWorld) -> None:
    """A copyover, once the pass is done: the driver sends everyone away, which takes its event loop, then calls
    finish_copyover()."""
    if _executable(g) is not None:
        g.copyover_due = True


def dismiss_for_copyover(g: GameWorld) -> None:
    """Sends every client away: what it hasn't been sent yet, and that it may come back."""
    note_resume_rooms(g)
    for d in g.each_connection():
        d.link.send_rest(d)
        d.send_now("\t@R \x07\x07\x07The universe stops for a moment as space and time fold.@n\r\n")
        d.close("restart")


def finish_copyover(g: GameWorld) -> None:
    """The copyover execute_copyover() asked for, everyone being gone."""
    g.copyover_due = False
    exe = _executable(g)
    if exe is None:
        return
    g.save_all()
    save_time(g, g.time_info)
    save_all_houses(g)
    save_changed_structures(g)
    _save_players(g)

    # Everything the game was started with, so that it comes back the same, and in the same place; and the wizlock
    given = [a for a in g.launch_args[1:] if not a.startswith(("-R", "-C"))]
    args = [exe, "-m", "dbat", f"-R{g.circle_restrict:d}", *given]
    try:
        os.chdir(g.launch_dir)
    except OSError as e:
        print(f"do_copyover: chdir: {e.strerror}", file=sys.stderr)

    # The deadlock timer outlives exec, and would kill the new process if it ran out during boot.
    platform.stop_deadlock_timer()
    platform.replace_process(exe, args)
    # Failed - successful exec will not return
    print("do_copyover: execv: failed", file=sys.stderr)
    mud_log("SYSERR: Copyover failed after saving everyone. Rebooting.")
    sys.exit(52)  # what autorun takes to mean reboot
