"""Songs and their effects, as libs/dbat/src/commands/misc/songs.cpp: song (the ocarina's mystic music), and
handle_songs, the heartbeat's verse of each song being played; grouped_with."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass

from dbat.commands.command import ported
from dbat.consts import (
    PULSE_2SEC,
    SONG_SAFETY,
    SONG_SHADOW_STITCH,
    SONG_SHIELDING,
    SONG_TELEPORT_AETHER,
    SONG_TELEPORT_ARLIA,
    SONG_TELEPORT_EARTH,
    SONG_TELEPORT_FRIGID,
    SONG_TELEPORT_KANASSA,
    SONG_TELEPORT_KONACK,
    SONG_TELEPORT_NAMEK,
    SONG_TELEPORT_VEGETA,
    AffFlag,
    act_to,
)
from dbat.entities import Character
from dbat.entities.accessors import (
    char_get_barrier,
    char_get_in_room,
    char_get_limb_condition,
    char_get_master,
    char_get_powerattack,
    char_set_barrier,
    char_set_limb_condition,
    char_set_powerattack,
    char_set_wait,
)
from dbat.entities.character_utils import (
    assign_affect,
    char_get_skill,
    char_is_npc,
    decCurKI,
    getCurKI,
    getMaxKI,
    getPercentOfMaxKI,
    improve_skill,
    incCurHealth,
    incCurST,
    send_to_char,
)
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import char_inventory, each_desc, room_people
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import char_from_room, char_to_room
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.skills import Skill
from dbat.structs import GameWorld, obj_vnum, room_vnum
from dbat.util.args import take_arg
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice
from dbat.util.stringutils import str_eq_nocase

__all__ = ["do_song", "grouped_with", "handle_songs"]


def grouped_with(g: GameWorld, ch: Character, vict: Character) -> bool:
    """Whether ch and vict are in a group together."""
    if not has_flag(ch, AffFlag.GROUP) or not has_flag(vict, AffFlag.GROUP):
        return False
    return (
        ch is char_get_master(g, vict)
        or char_get_master(g, ch) is vict
        or char_get_master(g, ch) is char_get_master(g, vict)
    )


_OUT_OF_KI = "You no longer have the ki necessary to play your song.\r\n"
_STOPS = "@c$n@C stops playing $s song.@n"
_NO_KI = "@wYou do not have enough ki to power the instrument for that song!@n\r\n"
_UNSKILLED = "You do not posess the skill to play such a song!\r\n"


@dataclass(frozen=True, slots=True)
class _destination:
    """Where each Teleportation Melody takes its listeners"""

    song: int
    planet: str
    room: int


_DESTINATIONS = (
    _destination(SONG_TELEPORT_EARTH, "Earth", 300),
    _destination(SONG_TELEPORT_FRIGID, "Frigid", 4047),
    _destination(SONG_TELEPORT_VEGETA, "Vegeta", 2234),
    _destination(SONG_TELEPORT_NAMEK, "Namek", 10182),
    _destination(SONG_TELEPORT_ARLIA, "Arlia", 16087),
    _destination(SONG_TELEPORT_KANASSA, "Kanassa", 14910),
    _destination(SONG_TELEPORT_KONACK, "Konack", 8003),
    _destination(SONG_TELEPORT_AETHER, "Aether", 12025),
)


def _destination_of(song: int) -> _destination | None:
    return next((d for d in _DESTINATIONS if d.song == song), None)


def _song_name(song: int) -> str:
    return {
        SONG_SAFETY: "Song of Safety",
        SONG_SHIELDING: "Song of Shielding",
        SONG_SHADOW_STITCH: "Shadow Stitch Minuet",
    }.get(song, "Teleportation Melody")


def _held_instrument(g: GameWorld, ch: Character) -> obj_vnum | None:
    """The vnum of the last ocarina ch carries, if any"""
    instrument = None
    for obj in char_inventory(g, ch):
        v = obj_get_vnum(g, obj)
        if v in (obj_vnum(8802), obj_vnum(8807)):
            instrument = v
    return instrument


def _out_of_ki(g: GameWorld, ch: Character) -> bool:
    """The song stops when ch's ki runs out"""
    if getCurKI(g, ch) > 0:
        return False
    send_to_char(g, ch, _OUT_OF_KI)
    act(g, _STOPS, True, ch, None, None, act_target(act_to.room))
    char_set_powerattack(ch, 0)
    return True


# The Song of Safety mends each limb a little: (the limb whose condition decides whether... this one mends, what's said)
_LIMBS = (
    (0, 0, "Your right arm is no longer broken!@n\r\n"),
    (1, 1, "Your left arm is no longer broken!@n\r\n"),
    (2, 2, "Your right leg is no longer broken!@n\r\n"),
    (0, 3, "Your left leg is no longer broken!@n\r\n"),  # quirk: the left leg mends while the right arm is hurt
)


def _play_safety(g: GameWorld, ch: Character, vict: Character, skill: int) -> None:
    if vict is not ch:
        act(
            g,
            "@CYour skillfully playing of the Song of Safety has an effect on @c$N@C.@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
    else:
        act(
            g,
            "@CYour skillfully playing of the Song of Safety has an effect on your own body@C.@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
    restore = int((10 * skill) + ((getMaxKI(g, ch) * 0.0004) * skill))
    incCurHealth(g, vict, restore, True)
    incCurST(g, vict, int(restore * 0.5), True)
    for checked, mended, healed in _LIMBS:
        if char_get_limb_condition(vict, checked) >= 100:
            continue
        char_set_limb_condition(vict, mended, int(char_get_limb_condition(vict, mended) + (1 + (skill * 0.1))))
        if char_get_limb_condition(vict, mended) > 100:
            send_to_char(g, vict, healed)
            char_set_limb_condition(vict, mended, 100)
    if vict is not ch:
        act(
            g,
            "@c$n's@C soothing Song of Safety has recovered some of your powerlevel, stamina, and limb condition.",
            True,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
    act(g, "@c$n@C continues playing $s ocarina!@n", True, ch, None, vict, act_target(act_to.notvict))
    improve_skill(g, ch, Skill.MYSTIC_MUSIC, 2)
    decCurKI(g, ch, int((getMaxKI(g, ch) * 0.0003) + skill), 0)


def _play_shadow_stitch(g: GameWorld, ch: Character, vict: Character, skill: int) -> None:
    act_triple(
        g,
        act_msgs(
            "@CYour forboding music has caused @c$N's@C shadows to stitch into $S body, slowing $S actions!@n",
            "@c$n's@C forboding music has caused YOUR shadows to stitch into YOUR body, slow YOUR actions down!@n",
            "@c$n's@C forboding music has caused @c$N's@C shadows to stitch into $S body, slowing $S actions!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    decCurKI(g, ch, getPercentOfMaxKI(g, ch, 0.001) + skill, 0)
    if not char_is_npc(vict):
        char_set_wait(vict, PULSE_2SEC)
    else:
        assign_affect(g, vict, AffFlag.SHADOW_STITCH, Skill.MYSTIC_MUSIC, -1, 0, 0, 0, 0, 0, -2)


def _play_shielding(g: GameWorld, ch: Character, vict: Character, skill: int) -> None:
    if vict is not ch:
        act(
            g,
            "@CYour triumphant and soaring music has powered a barrier around @c$N@C!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n's@C triumphant and soaring music has powered a barrier around you!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
    else:
        act(
            g,
            "@CYour triumphant and soaring music has powered a barrier around yourself@C!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
    act(
        g,
        "@c$n's@C triumphant and soaring music has powered a barrier around @c$N@C!@n",
        True,
        ch,
        None,
        vict,
        act_target(act_to.notvict),
    )
    char_set_barrier(vict, int(char_get_barrier(vict) + (((getMaxKI(g, ch) * 0.005) * (skill * 0.25)) + skill)))
    if char_get_barrier(vict) >= getMaxKI(g, vict) * 0.75:
        char_set_barrier(vict, int(getMaxKI(g, vict) * 0.75))
    if not has_flag(vict, AffFlag.SANCTUARY):
        set_flag(vict, AffFlag.SANCTUARY, True)
    decCurKI(g, ch, getPercentOfMaxKI(g, ch, 0.02) + skill, 0)


def _teleport_listener(g: GameWorld, ch: Character, vict: Character, to: _destination) -> None:
    act_triple(
        g,
        act_msgs(
            str_format("@CYour Teleportation Melody has transported @c$N@C to {} in a flash!@n", to.planet),
            str_format("@c$n's@C Teleportation Melody has transported you to {} in a flash!@n", to.planet),
            "@c$n's@C Teleportation Melody has transported @c$N@C away in a flash!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    char_from_room(g, vict)
    char_to_room(g, vict, room_vnum(to.room))


def _resolve_song(g: GameWorld, ch: Character) -> None:
    """One verse of ch's song, played to everyone in the room"""
    diceroll = axion_dice(g, 0)
    skill = char_get_skill(ch, Skill.MYSTIC_MUSIC)
    song = char_get_powerattack(ch)

    if _held_instrument(g, ch) is None:
        send_to_char(g, ch, "You do not have an instrument.\r\n")
        act(g, _STOPS, True, ch, None, None, act_target(act_to.room))
        char_set_powerattack(ch, 0)
        return

    if skill <= diceroll:
        act(
            g,
            "@CYou mess up a portion of the song, but continue playing.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C messes up a portion of $s song, but continues to play.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        return
    act(g, "@CYou continue playing your song.@n", True, ch, None, None, act_target(act_to.actor))
    act(
        g,
        str_format("@c$n@C continues playing @y'@Y{}@y'@C.@n", _song_name(song)),
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )

    teleport = _destination_of(song)
    for vict in room_people(g, char_get_in_room(ch)):
        if song == SONG_SAFETY:
            if vict is ch or grouped_with(g, ch, vict):
                _play_safety(g, ch, vict, skill)
            if _out_of_ki(g, ch):
                return
        elif song == SONG_SHADOW_STITCH:
            # quirk: only allies who have leaders are spared, so a leader's own music stitches them
            if char_get_master(g, ch) and char_get_master(g, vict) and grouped_with(g, ch, vict):
                continue
            if skill > diceroll + 10:
                _play_shadow_stitch(g, ch, vict, skill)
            if _out_of_ki(g, ch):
                return
        elif song == SONG_SHIELDING:
            if vict is ch or grouped_with(g, ch, vict):
                _play_shielding(g, ch, vict, skill)
            if _out_of_ki(g, ch):
                return
        elif teleport is not None and vict is not ch and grouped_with(g, ch, vict):
            _teleport_listener(g, ch, vict, teleport)

    # The player goes last
    if teleport is None:
        return
    char_from_room(g, ch)
    char_to_room(g, ch, room_vnum(teleport.room))
    char_set_powerattack(ch, 0)
    act(
        g,
        str_format(
            "@CFinally as the last of your comrades has been teleported you teleport yourself to {} and stop your song.@n",
            teleport.planet,
        ),
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )


@dataclass(frozen=True, slots=True)
class _tune:
    """What song NAME plays"""

    name: str
    cost: int  # times 1% of max ki
    min_skill: int  # in mystic music
    song: int  # 0: the Teleportation Melody, which takes a destination
    to_char: str
    to_room: str


_TUNES = (
    _tune("shielding", 20, 99, SONG_SHIELDING,
          "@CYou begin to play the Song of Shielding! Your fingers lightly glide over the ocarina and as you blow into it a triumphant series of notes issues forth.@n",
          "@c$n@C begins to play a song on $s ocarina. A triumphant song full of soaring sounds from the ocarina as it is played.@n"),
    _tune("teleport", 50, 80, 0,
          "@CYou begin to play the Melody of Teleportation! Your fingers lightly glide over the ocarina and as you blow into it a repeating light hearted melody issues forth.@n",
          "@c$n@C begins to play a song on $s ocarina. A light hearted melody can be heard sounding from the ocarina as it is played.@n"),
    _tune("shadow", 8, 50, SONG_SHADOW_STITCH,
          "@CYou begin to play the Shadow Stitch Minuet! Your fingers lightly glide over the ocarina and as you blow into it forboding low toned music issues forth.@n",
          "@c$n@C begins to play a song on $s ocarina. Depressing low toned music issues forth from the ocarina.@n"),
    _tune("safety", 3, -(2**31), SONG_SAFETY,
          "@CYou begin to play the Song of Safety! Your fingers lightly glide over the ocarina and as you blow into it sweet music similar to a lullaby issues forth from the intrument.@n",
          "@c$n@C begins to play a song on $s ocarina. The music seems to be some sort of lullaby.@n"),
)  # fmt: skip


def handle_songs(g: GameWorld) -> None:
    """A verse of every song being played (the heartbeat's)."""
    for d in each_desc(g):
        if desc_is_playing(d) and d.character is not None and char_get_powerattack(d.character) > 0:
            _resolve_song(g, d.character)


@ported("do_song")
def do_song(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    if not char_get_skill(ch, Skill.MYSTIC_MUSIC):
        send_to_char(g, ch, "You do not know how to play mystical music.\r\n")
        return

    instrument = _held_instrument(g, ch)
    if instrument is None:
        send_to_char(g, ch, "You do not have an instrument.\r\n")
        return

    if char_get_powerattack(ch):
        act(g, "@cYou stop playing your ocarina.@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@c$n stops playing their ocarina.@n", True, ch, None, None, act_target(act_to.room))
        char_set_powerattack(ch, 0)
        return

    skill = char_get_skill(ch, Skill.MYSTIC_MUSIC)
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg:
        send_to_char(g, ch, "@YSongs Known\n@c-------------------@n\r\n")
        send_to_char(
            g,
            ch,
            "@W{}{}{}Song of Safety\r\n",
            "Song of Shielding\n" if skill > 99 else "",
            "Melody of Teleportation\n" if skill > 80 else "",
            "Shadow Stitch Minuet\n" if skill > 50 else "",
        )
        send_to_char(g, ch, "@wSyntax: song (shielding | safety | teleport | shadow )\r\n")
        return

    t = next((t for t in _TUNES if str_eq_nocase(arg, t.name)), None)
    if t is None:
        return  # quirk: an unknown song says nothing

    cost = int(getMaxKI(g, ch) * 0.01)
    cost *= t.cost
    if instrument == obj_vnum(8802):
        cost = int(cost - cost * 0.5)

    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, _NO_KI)
        return
    if skill < t.min_skill:
        send_to_char(g, ch, _UNSKILLED)
        return
    if not t.song:
        if not arg2:
            send_to_char(
                g,
                ch,
                "Where would you like to teleport to?\nSyntax: song teleport (earth | vegeta | kanassa | arlia | aether | namek | konack| frigid)\r\n",
            )
            return
        if has_flag(ch, AffFlag.SPIRIT):
            send_to_char(g, ch, "Not while you're dead!\r\n")
            return
        to = next((d for d in _DESTINATIONS if str_eq_nocase(arg2, d.planet)), None)
        if to is None:
            send_to_char(
                g, ch, "Syntax: song teleport (earth | vegeta | namek | aether | konack | kanassa | arlia | frigid)\r\n"
            )
            return
        char_set_powerattack(ch, to.song)
    act(g, t.to_char, True, ch, None, None, act_target(act_to.actor))
    act(g, t.to_room, True, ch, None, None, act_target(act_to.room))
    if t.song:
        char_set_powerattack(ch, t.song)
    decCurKI(g, ch, cost, 0)
