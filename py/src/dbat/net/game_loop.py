"""The main loop, as libs/dbat/src/net/game_loop.cpp: so far running the commands queued on each connection, as the
test harness does. (The loop, its pulses and the sockets are P6.)"""

from __future__ import annotations

from dbat.commands.command_interpreter import command_interpreter
from dbat.consts import CON_PLAYING, act_to
from dbat.entities.character_utils import char_aliases
from dbat.entities.relocate import char_from_room, char_to_room
from dbat.net.input import get_from_q
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, descriptor_data

__all__ = ["game_process_commands", "perform_alias"]


def perform_alias(g: GameWorld, d: descriptor_data, line: str) -> tuple[bool, str]:
    """(alias.cpp) The line through the character's aliases: whether a complex one queued its lines, and the line."""
    ch = d.character
    assert ch is not None
    if ch.player_specials is None:  # Mobs don't have aliases.
        return False, line
    aliases = char_aliases(g, ch)
    if not aliases:  # bail out immediately if the guy doesn't have any aliases
        return False, line
    raise NotImplementedError("a player's aliases (find_alias(), perform_complex_alias()): P5")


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
            raise NotImplementedError("the text editor (string_add()): P5")
        if d.connected != CON_PLAYING:  # In menus, etc.
            raise NotImplementedError("the menus (nanny()): P6")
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
