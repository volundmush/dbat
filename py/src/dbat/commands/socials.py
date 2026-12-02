"""Socials as commands, as libs/dbat/src/commands/act.social.cpp: the command list, the socials (Social), gmote and
insult."""

from __future__ import annotations

from typing import Any

from dbat.commands.base import Command, Match, load
from dbat.commands.command import ported
from dbat.commands.table import CommandTable
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import room_of
from dbat.structs import GameWorld, social_messg
from dbat.util.args import take_arg
from dbat.util.ctype import lower
from dbat.util.formatting import str_format
from dbat.util.log import mud_log

__all__ = ["Social", "create_command_list", "do_gmote", "do_insult"]


def create_command_list(g: GameWorld) -> None:
    """The command table, g.commands: the commands, then the socials, each social's act_nr its number there (counting
    from 1, as the old list counted with its RESERVED first)."""
    # re check the sort on the socials, ignoring case (stable, as glibc's qsort() sorted them)
    socials = g.soc_mess_list[: g.top_of_socialt + 1]
    socials.sort(key=lambda s: lower(s.sort_as))
    g.soc_mess_list[: g.top_of_socialt + 1] = socials

    table = CommandTable(load(), socials, Social)
    for i, e in enumerate(table.entries):
        if isinstance(e.data, social_messg):
            e.data.act_nr = i + 1
    g.commands = table
    mud_log("Command info rebuilt, {:d} total commands.", len(table.entries) + 1)  # (the old count had RESERVED)


def _message_text(m: str | None) -> str:
    """(social.hpp) A social's message, or nothing if it has none."""
    return m if m is not None else ""


def _find_action(g: GameWorld, cmd: Match | None) -> int:
    """The place in soc_mess_list of the social the command was picked as, or -1."""
    import bisect

    social = cmd.data if cmd else None
    if not isinstance(social, social_messg) or g.top_of_socialt < 0:
        return -1
    socials = g.soc_mess_list[: g.top_of_socialt + 1]
    i = bisect.bisect_left(socials, social.act_nr, key=lambda s: s.act_nr)
    return i if i < len(socials) and socials[i].act_nr == social.act_nr else -1


class Social(Command):
    """A social: one class for them all, each social's entry in the table holding its messages."""

    @classmethod
    def key(cls) -> str:
        return ""  # it has no name of its own, only each social's

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        from dbat.consts import FindFlag, act_to
        from dbat.entities.room_utils import room_of
        from dbat.net.messages import act, act_target
        from dbat.systems.search import get_char_vis, get_obj_in_list_vis, search_target

        act_nr = _find_action(g, self.match)
        if act_nr < 0:
            ch.send("That action is not supported.\r\n")
            return
        action = g.soc_mess_list[act_nr]
        hide = bool(action.hide)
        if not argument:
            ch.send("{}\r\n", _message_text(action.char_no_arg))
            act(g, _message_text(action.others_no_arg), hide, ch, None, None, act_target(act_to.room))
            return

        arg, rest = take_arg(argument)
        part, rest = take_arg(rest)
        if not action.char_body_found and part:
            ch.send("Sorry, this social does not support body parts.\r\n")
            return
        if not action.char_found:  # the target word only counts for socials that take one
            arg = ""

        t = search_target(arg)
        vict = get_char_vis(g, ch, t, FindFlag.CHAR_ROOM)
        if vict is None:
            if action.char_obj_found:
                t.number = None
                targ = get_obj_in_list_vis(g, ch, t, ch.carrying)
                if targ is None:
                    room = room_of(g, ch.in_room)
                    if room is not None:
                        t.number = None
                        targ = get_obj_in_list_vis(g, ch, t, room.contents)
                if targ is not None:
                    act(g, _message_text(action.char_obj_found), hide, ch, targ, None, act_target(act_to.actor))
                    act(g, _message_text(action.others_obj_found), hide, ch, targ, None, act_target(act_to.room))
                    return
            if action.not_found:
                ch.send("{}\r\n", _message_text(action.not_found))
            else:
                ch.send("I don't see anything by that name here.\r\n")
            return

        if vict is ch:
            if action.char_auto:
                ch.send("{}\r\n", _message_text(action.char_auto))
            else:
                ch.send("Erm, no.\r\n")
            act(g, _message_text(action.others_auto), hide, ch, None, None, act_target(act_to.room))
            return

        if vict.position < action.min_victim_position:
            act(g, "$N is not in a proper position for that.", False, ch, None, vict,
                act_target(act_to.actor, even_asleep=True))  # fmt: skip
            return
        # The body part, if one is named, which act() reads as $t text
        to_part = bool(part)
        as_t: Any = part if to_part else None
        act(g, _message_text(action.char_body_found if to_part else action.char_found), False, ch, as_t, vict,
            act_target(act_to.actor, even_asleep=True))  # fmt: skip
        act(g, _message_text(action.others_body_found if to_part else action.others_found), hide, ch, as_t, vict,
            act_target(act_to.notvict))  # fmt: skip
        act(g, _message_text(action.vict_body_found if to_part else action.vict_found), hide, ch, as_t, vict,
            act_target(act_to.vict))  # fmt: skip


# The first of the insults, by whether the insulter is male, then the insulted
_SEXED_INSULTS = (
    (
        "$n tells you that you'd lose a beauty contest against a troll.",
        "$n accuses you of having the smallest... (brain?)",
    ),
    ("$n says that women can't fight.", "$n accuses you of fighting like a woman!"),
)


@ported("do_insult")
def do_insult(g: GameWorld, ch: Character, argument: str, cmd: Match | None, subcmd: int) -> None:
    """No command calls this any more: insult is out of the command table."""
    from dbat.consts import SEX_MALE, FindFlag, act_to
    from dbat.net.messages import act, act_target
    from dbat.systems.search import get_char_vis, search_target
    from dbat.util.rng import rand_number

    arg, _ = take_arg(argument)
    if not arg:
        ch.send("I'm sure you don't want to insult *everybody*...\r\n")
        return
    victim = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)
    if victim is None:
        ch.send("Can't hear you!\r\n")
        return
    if victim is ch:
        ch.send("You feel insulted.\r\n")
        return
    ch.send("You insult {}.\r\n", victim.display_name())
    roll = rand_number(g, 0, 2)
    insult = (_SEXED_INSULTS[int(ch.sex == SEX_MALE)][int(victim.sex == SEX_MALE)] if roll == 0
              else "$n calls your mother a bitch!" if roll == 1 else "$n tells you to get lost!")  # fmt: skip
    act(g, insult, False, ch, None, victim, act_target(act_to.vict))
    act(g, "$n insults $N.", True, ch, None, victim, act_target(act_to.notvict))


@ported("do_gmote")
def do_gmote(g: GameWorld, ch: Character, argument: str, cmd: Match | None, subcmd: int) -> None:
    from dbat.consts import FindFlag, RoomFlag, act_to
    from dbat.net.messages import act, act_target
    from dbat.systems.search import get_char_vis, search_target
    from dbat.util.args import skip_spaces, take_word

    buf, rest = take_word(argument)
    arg = skip_spaces(rest)
    vict: Character | None = None

    if subcmd:  # the first command or social the word starts, whatever its limits
        cmd = g.commands.find(None, buf)

    act_nr = _find_action(g, cmd)
    if act_nr < 0:
        out = str_format("@D[@BOOC@D: @g{} {}@n@D]", ch.account_name() if ch.admlevel < 1 else ch.display_name(),
                         argument)  # fmt: skip
        act(g, out, False, ch, None, vict, act_target(act_to.gmote))
        return
    if has_flag(room_of(g, ch.in_room), RoomFlag.SOUNDPROOF):
        ch.send("The walls seem to absorb your actions.\r\n")
        return
    action = g.soc_mess_list[act_nr]
    if not action.char_found:
        arg = ""
    if not arg:
        if not _message_text(action.others_no_arg):
            ch.send("Who are you going to do that to?\r\n")
            return
        seen = _message_text(action.others_no_arg)
    else:
        vict = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_WORLD)
        if vict is None:
            ch.send("{}\r\n", _message_text(action.not_found))
            return
        if vict is ch:
            if not _message_text(action.others_auto):
                ch.send("{}\r\n", _message_text(action.char_auto))
                return
            seen = _message_text(action.others_auto)
        elif vict.position < action.min_victim_position:
            act(g, "$N is not in a proper position for that.", False, ch, None, vict,
                act_target(act_to.actor, even_asleep=True))  # fmt: skip
            return
        else:
            seen = _message_text(action.others_found)
    act(g, str_format("@D[@BOOC@D: @g{}@D]@n", seen), False, ch, None, vict, act_target(act_to.gmote))
