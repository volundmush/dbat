"""What one pass of the game does (game_loop.cpp's game_loop(), its game parts): each session's next command run, the
end of the pass (prompts, and those leaving closed), the pulses the heartbeat beats, and the signals heard. The driver
decides when a pass happens and does the input and output around it: net/async_driver.py's on asyncio, or the
test harness's own (harness/th.py)."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import AdminLevel, ConnectionState, LogLevel
from dbat.entities.relocate import char_to_room
from dbat.loop.heartbeat import HEARTBEAT
from dbat.net.colour import finish_codes
from dbat.net.messages import act
from dbat.systems.aliases import perform_alias
from dbat.util.asserts import nn
from dbat.util.log import mudlog
lazy from dbat.net.platform import SignalFlags
lazy from dbat.net.session import GameSession, QueuedLine
lazy from dbat.structs import GameWorld
lazy from dbat.systems.bans import free_ban_list
lazy from dbat.systems.text_pages import reboot_wizlists

__all__ = ["GameLoop"]


def _next_command(d: GameSession) -> QueuedLine | None:
    """The line d is to run this pass, if any: none while the session waits for work of its own, or its character waits
    out a command (each pass takes a pulse off the wait). A character who runs one is pulled back from the void, if it
    idled there, and waits a pulse."""
    if d.busy:
        return None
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
            act("$n has returned.", ch)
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
    nn(d.character).execute_command(finish_codes(comm))  # Send it to interpreter


@dataclass(slots=True, eq=False)
class GameLoop:
    """The game's side of the main loop, for the world g. passes counts the passes finished, for the deadlock check."""

    g: GameWorld
    passes: int = 0

    def run_commands(self) -> None:
        """Each session runs the next line it has queued, if it isn't waiting."""
        g = self.g
        for _, d in list(g.descriptors.visit()):
            line = _next_command(d)
            if line is not None:
                _run_command(d, line)

    def finish_sessions(self) -> None:
        """The end of a pass over the input: prompts anyone left without output, closes anyone who is leaving."""
        g = self.g
        # Print prompts for other descriptors who had no other output
        for d in g.each_connection():
            if not d.has_prompt and not d.busy:
                d.send("@n")
                d.has_prompt = True
        # Kick out folks in the CON_CLOSE or CON_DISCONNECT state
        for d in g.each_connection():
            if d.state in (ConnectionState.CLOSE, ConnectionState.DISCONNECT):
                d.close()

    def pulses(self, n: int) -> None:
        """n pulses: the heartbeat at each."""
        g = self.g
        for _ in range(n):
            g.pulse += 1
            HEARTBEAT.run(g, g.pulse)

    def handle_signals(self, heard: SignalFlags) -> None:
        """What the signals asked for since the last pass: SIGUSR1 rereads the wizlists, SIGUSR2 lifts every
        restriction (the emergency unban)."""
        g = self.g
        if heard.reread_wizlist:
            heard.reread_wizlist = False
            mudlog(g, LogLevel.COMPLETE, AdminLevel.IMMORTAL, True, "Signal received - rereading wizlists.")
            reboot_wizlists(g)
        if heard.emergency_unban:
            heard.emergency_unban = False
            text = "Received SIGUSR2 - completely unrestricting game (emergent)"
            mudlog(g, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, text)
            free_ban_list(g)
            g.circle_restrict = 0
            g.invalid_list.clear()

    def finish_pass(self) -> None:
        """A pass is done (deadlock protection)."""
        self.passes += 1
