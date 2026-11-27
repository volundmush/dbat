"""The command interpreter, as libs/dbat/src/commands/command.cpp's command_interpreter() and special(): finding the
command a line names and running it, after the command triggers and the special procedures have had their say."""

from __future__ import annotations

from dbat.consts import (
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    MAX_INPUT_LENGTH,
    NUM_WEARS,
    POS_DEAD,
    POS_FIGHTING,
    POS_INCAP,
    POS_MORTALLYW,
    POS_SITTING,
    POS_STUNNED,
    act_to,
    aff_flag,
    mob_flag,
    player_flag,
)
from dbat.db.disabled import check_disabled
from dbat.dg.dg_triggers import command_mtrigger, command_otrigger, command_wtrigger
from dbat.entities.accessors import char_by_id, obj_by_id
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_get_level,
    char_get_mob_spec,
    char_is_dead,
    char_is_npc,
    char_mob_flagged,
    char_plr_flagged,
    send_to_char,
)
from dbat.entities.objects import obj_index_of
from dbat.entities.room_utils import room_of
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data, obj_data
from dbat.util.args import skip_spaces
from dbat.util.ctype import is_alpha, is_space, to_lower
from dbat.util.rng import rand_number
from dbat.util.stringutils import str_eq_nocase

__all__ = ["command_interpreter", "special"]

TOO_LOW = (
    "Lie still; you are DEAD!!! :-(\r\n",
    "You are in a pretty bad shape, unable to do anything!\r\n",
    "You are in a pretty bad shape, unable to do anything!\r\n",
    "All you can do right now is think about the stars!\r\n",
    "In your dreams, or what?\r\n",
    "Nah... You feel too relaxed to do that..\r\n",
    "Maybe you should get on your feet first?\r\n",
)

_ALWAYS = ("look", "score", "ooc", "osay", "emote", "smote", "status")
_LIQUEFIED_TOO = ("liquefy", "ingest")


def _allowed_while_restrained(cmd: str, liquefied: bool) -> bool:
    return any(str_eq_nocase(cmd, c) for c in _ALWAYS) or (
        liquefied and any(str_eq_nocase(cmd, c) for c in _LIQUEFIED_TOO)
    )


def _command_pass(g: GameWorld, cmd: str, ch: char_data) -> bool:
    """Whether ch's condition lets them do cmd: the liquefied, petrified or frozen can do only a few things, and
    paralysis can be overcome by a roll against one's intelligence."""
    liquefied = char_aff_flagged(ch, aff_flag.liquefied)
    held = (
        "liquefied"
        if liquefied
        else "petrified"
        if char_aff_flagged(ch, aff_flag.paralyze)
        else "a frozen block of ice"
        if char_aff_flagged(ch, aff_flag.frozen)
        else ""
    )
    if held:
        if _allowed_while_restrained(cmd, liquefied):
            return True
        send_to_char(g, ch, "You are not capable of performing that action while {}!\r\n", held)
        return False
    if (
        char_aff_flagged(ch, aff_flag.para)
        and ch.aff_abils.intel < rand_number(g, 1, 60)
        and not _allowed_while_restrained(cmd, False)
    ):
        act(g, "@yYou fail to overcome your paralysis!@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@Y$n @ystruggles with $s paralysis!@n", True, ch, None, None, act_target(act_to.notvict))
        return False
    return True


def _obj_spec(g: GameWorld, obj: obj_data) -> object | None:
    index = obj_index_of(g, obj.item_number)
    return index.func if index is not None else None


def special(g: GameWorld, ch: char_data, cmd: int, arg: str) -> bool:
    """Whether a special procedure took the command: the room's, then those of what ch wears and carries, then the
    mobs' and objects' in the room."""
    in_a_room = ch.in_room is not None  # forced or scripted commands can come from between rooms
    room = room_of(g, ch.in_room)
    if in_a_room and room is not None and room.func is not None and room.func(g, ch, room, cmd, arg):  # type: ignore[operator]
        return True
    for j in range(NUM_WEARS):
        eq = ch.equipment[j]
        if eq is not None:
            func = _obj_spec(g, eq)
            if func is not None and func(g, ch, eq, cmd, arg):  # type: ignore[operator]
                return True
    for id_ in ch.carrying.ids():
        i = obj_by_id(g, id_)
        if i is not None:
            func = _obj_spec(g, i)
            if func is not None and func(g, ch, i, cmd, arg):  # type: ignore[operator]
                return True
    if not in_a_room or room is None:
        return False
    for id_ in room.people.ids():
        k = char_by_id(g, id_)
        if k is None or char_mob_flagged(k, mob_flag.notdeadyet):
            continue
        func = char_get_mob_spec(g, k)
        if func is not None and func(g, ch, k, cmd, arg):  # type: ignore[operator]
            return True
    for id_ in room.contents.ids():
        i = obj_by_id(g, id_)
        if i is not None:
            func = _obj_spec(g, i)
            if func is not None and func(g, ch, i, cmd, arg):  # type: ignore[operator]
                return True
    return False


def command_interpreter(g: GameWorld, ch: char_data, argument: str) -> None:
    """Runs a line of input as ch's command."""
    if ch.position in (POS_DEAD, POS_INCAP, POS_MORTALLYW, POS_STUNNED):
        ch.position = POS_SITTING

    # just drop to next line for hitting CR
    argument = skip_spaces(argument)
    if not argument:
        return

    # special case to handle one-character, non-alphanumeric commands; requested by many people so "'hi" or
    # ";godnet test" is possible. Patch sent by Eric Green and Stefan Wasilewski.
    if not is_alpha(argument[0]):
        arg = argument[0].split("\0", 1)[0]
        line = argument[1:]
    else:  # the command word, lowercased; forced and scripted lines can be longer than typed ones
        length = 0
        word: list[str] = []
        while length < len(argument) and not is_space(argument[length]) and length < MAX_INPUT_LENGTH - 1:
            word.append(to_lower(argument[length]))
            length += 1
        arg = "".join(word).split("\0", 1)[0]
        line = argument[length:]
        while line and not is_space(line[0]):  # any part of an over-long word that didn't fit is dropped
            line = line[1:]

    if arg == "-":
        return
    # Since all command triggers check for valid_dg_target before acting, the levelcheck here has been removed.
    cont = command_wtrigger(g, ch, arg, line)  # any world triggers ?
    if not cont and not char_is_dead(ch):
        cont = command_mtrigger(g, ch, arg, line)  # any mobile triggers ?
    if not cont and not char_is_dead(ch):
        cont = command_otrigger(g, ch, arg, line)  # any object triggers ?
    if cont or char_is_dead(ch):
        return  # yes, command trigger took over, or forced them away

    cmds = g.complete_cmd_info
    cmd = 0
    while cmds[cmd].command != "\n":
        c = cmds[cmd]
        if c.command.startswith(arg) and char_get_level(ch) >= c.minimum_level and ch.admlevel >= c.minimum_admlevel:
            break
        cmd += 1
    info = cmds[cmd]

    if info.command == "\n":
        send_to_char(g, ch, "Huh!?!\r\n")
    # immortals ignore their condition, so don't even test it (it has messages and a die roll)
    elif ch.admlevel < 1 and not _command_pass(g, info.command, ch):
        send_to_char(g, ch, "It's unfortunate...\r\n")
    elif check_disabled(g, info):  # is it disabled?
        send_to_char(g, ch, "This command has been temporarily disabled.\r\n")
    elif not char_is_npc(ch) and char_plr_flagged(ch, player_flag.goop) and ch.admlevel < ADMLVL_IMPL:
        send_to_char(g, ch, "You only have your internal thoughts until your body has finished regenerating!\r\n")
    elif not char_is_npc(ch) and char_plr_flagged(ch, player_flag.frozen) and ch.admlevel < ADMLVL_IMPL:
        send_to_char(g, ch, "You try, but the mind-numbing cold prevents you...\r\n")
    elif not char_is_npc(ch) and char_plr_flagged(ch, player_flag.spiral):
        send_to_char(g, ch, "You are occupied with your Spiral Comet attack!\r\n")
    elif info.command_pointer is None:
        send_to_char(g, ch, "Sorry, that command hasn't been implemented yet.\r\n")
    elif char_is_npc(ch) and info.minimum_admlevel >= ADMLVL_IMMORT:
        send_to_char(g, ch, "You can't use immortal commands while switched.\r\n")
    elif ch.position < info.minimum_position and ch.position != POS_FIGHTING:
        pos = ch.position
        if 0 <= pos < len(TOO_LOW):
            send_to_char(g, ch, TOO_LOW[pos])
    elif g.no_specials or not special(g, ch, cmd, line):
        info.command_pointer(g, ch, line, cmd, info.subcmd)  # type: ignore[operator]
