"""Songs and their effects, as libs/dbat/src/commands/misc/songs.cpp: song (the ocarina's mystic music), and
handle_songs, the heartbeat's verse of each song being played; grouped_with."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.base import Command, Name
from dbat.consts import (
    AffFlag,
    Position,
    act_to,
)
from dbat.entities.flags import has_flag
from dbat.net.messages import act, act_target
from dbat.skills import Skill
from dbat.structs import obj_vnum
from dbat.systems.songs import DESTINATIONS, NO_KI, TUNES, UNSKILLED, held_instrument
from dbat.util.args import take_arg
from dbat.util.stringutils import str_eq_nocase

__all__ = ["CmdSong"]


class CmdSong(Command):
    names = (Name("song", "son"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        if not ch.skill(Skill.MYSTIC_MUSIC):
            ch.send("You do not know how to play mystical music.\r\n")
            return

        instrument = held_instrument(ch)
        if instrument is None:
            ch.send("You do not have an instrument.\r\n")
            return

        if ch.song is not None:
            act("@cYou stop playing your ocarina.@n", True, ch, None, None, act_target(act_to.actor))
            act("@c$n stops playing their ocarina.@n", True, ch, None, None, act_target(act_to.room))
            ch.song = None
            return

        skill = ch.skill(Skill.MYSTIC_MUSIC)
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if not arg:
            ch.send("@YSongs Known\n@c-------------------@n\r\n")
            ch.send(
                "@W{}{}{}Song of Safety\r\n",
                "Song of Shielding\n" if skill > 99 else "",
                "Melody of Teleportation\n" if skill > 80 else "",
                "Shadow Stitch Minuet\n" if skill > 50 else "",
            )
            ch.send("@wSyntax: song (shielding | safety | teleport | shadow )\r\n")
            return

        t = next((t for t in TUNES if str_eq_nocase(arg, t.name)), None)
        if t is None:
            return  # quirk: an unknown song says nothing

        cost = int(ch.maximum_ki() * 0.01)
        cost *= t.cost
        if instrument == obj_vnum(8802):
            cost = int(cost - cost * 0.5)

        if ch.current_ki() < cost:
            ch.send(NO_KI)
            return
        if skill < t.min_skill:
            ch.send(UNSKILLED)
            return
        if t.song is None:
            if not arg2:
                ch.send(
                    "Where would you like to teleport to?\nSyntax: song teleport (earth | vegeta | kanassa | arlia | aether | namek | konack| frigid)\r\n"
                )
                return
            if has_flag(ch, AffFlag.SPIRIT):
                ch.send("Not while you're dead!\r\n")
                return
            to = next((d for d in DESTINATIONS if str_eq_nocase(arg2, d.planet)), None)
            if to is None:
                ch.send(
                    "Syntax: song teleport (earth | vegeta | namek | aether | konack | kanassa | arlia | frigid)\r\n"
                )
                return
            ch.song = to.song
        act(t.to_char, True, ch, None, None, act_target(act_to.actor))
        act(t.to_room, True, ch, None, None, act_target(act_to.room))
        if t.song is not None:
            ch.song = t.song
        ch.lose_ki(cost, 0)
