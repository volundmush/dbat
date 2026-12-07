"""Mystic music being played (songs.cpp): each song's verse the heartbeat plays every 15 seconds (handle_songs), its
effect on those who hear it, and the songs, instruments and destinations the song command (commands/misc/songs.py)
offers."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import (
    PULSE_2SEC,
    AffFlag,
    Limb,
    Song,
    act_to,
)
from dbat.entities import Character
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import char_to_room
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.skills import Skill
from dbat.structs import GameWorld, obj_vnum, room_vnum
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice

__all__ = ["DESTINATIONS", "NO_KI", "TUNES", "UNSKILLED", "grouped_with", "handle_songs", "held_instrument"]


def grouped_with(ch: Character, vict: Character) -> bool:
    """Whether ch and vict are in a group together."""
    if not has_flag(ch, AffFlag.GROUP) or not has_flag(vict, AffFlag.GROUP):
        return False
    return ch is vict.master or ch.master is vict or ch.master is vict.master


_OUT_OF_KI = "You no longer have the ki necessary to play your song.\r\n"


_STOPS = "@c$n@C stops playing $s song.@n"


NO_KI = "@wYou do not have enough ki to power the instrument for that song!@n\r\n"


UNSKILLED = "You do not posess the skill to play such a song!\r\n"


@dataclass(frozen=True, slots=True)
class _destination:
    """Where each Teleportation Melody takes its listeners"""

    song: Song
    planet: str
    room: int


DESTINATIONS = (
    _destination(Song.TELEPORT_EARTH, "Earth", 300),
    _destination(Song.TELEPORT_FRIGID, "Frigid", 4047),
    _destination(Song.TELEPORT_VEGETA, "Vegeta", 2234),
    _destination(Song.TELEPORT_NAMEK, "Namek", 10182),
    _destination(Song.TELEPORT_ARLIA, "Arlia", 16087),
    _destination(Song.TELEPORT_KANASSA, "Kanassa", 14910),
    _destination(Song.TELEPORT_KONACK, "Konack", 8003),
    _destination(Song.TELEPORT_AETHER, "Aether", 12025),
)


def _destination_of(song: Song | None) -> _destination | None:
    return next((d for d in DESTINATIONS if d.song == song), None)


def _song_name(song: Song | None) -> str:
    names: dict[Song | None, str] = {
        Song.SAFETY: "Song of Safety",
        Song.SHIELDING: "Song of Shielding",
        Song.SHADOW_STITCH: "Shadow Stitch Minuet",
    }
    return names.get(song, "Teleportation Melody")


def held_instrument(ch: Character) -> obj_vnum | None:
    """The vnum of the last ocarina ch carries, if any"""
    instrument = None
    for obj in ch.inventory:
        v = obj_get_vnum(obj)
        if v in (obj_vnum(8802), obj_vnum(8807)):
            instrument = v
    return instrument


def _out_of_ki(ch: Character) -> bool:
    """The song stops when ch's ki runs out"""
    if ch.current_ki() > 0:
        return False
    ch.send(_OUT_OF_KI)
    act(_STOPS, True, ch, None, None, act_target(act_to.room))
    ch.song = None
    return True


# The Song of Safety mends each limb a little: (the limb whose condition decides whether... this one mends, what's said)
_LIMBS = (
    (Limb.RIGHT_ARM, Limb.RIGHT_ARM, "Your right arm is no longer broken!@n\r\n"),
    (Limb.LEFT_ARM, Limb.LEFT_ARM, "Your left arm is no longer broken!@n\r\n"),
    (Limb.RIGHT_LEG, Limb.RIGHT_LEG, "Your right leg is no longer broken!@n\r\n"),
    (
        Limb.RIGHT_ARM,
        Limb.LEFT_LEG,
        "Your left leg is no longer broken!@n\r\n",
    ),  # quirk: the left leg mends while the right arm is hurt
)


def _play_safety(ch: Character, vict: Character, skill: int) -> None:
    if vict is not ch:
        act(
            "@CYour skillfully playing of the Song of Safety has an effect on @c$N@C.@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
    else:
        act(
            "@CYour skillfully playing of the Song of Safety has an effect on your own body@C.@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
    restore = int((10 * skill) + ((ch.maximum_ki() * 0.0004) * skill))
    vict.gain_health(restore, True)
    vict.gain_stamina(int(restore * 0.5), True)
    for checked, mended, healed in _LIMBS:
        if vict.limb(checked) >= 100:
            continue
        vict.set_limb(mended, int(vict.limb(mended) + (1 + (skill * 0.1))))
        if vict.limb(mended) > 100:
            vict.send(healed)
            vict.set_limb(mended, 100)
    if vict is not ch:
        act(
            "@c$n's@C soothing Song of Safety has recovered some of your powerlevel, stamina, and limb condition.",
            True,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
    act("@c$n@C continues playing $s ocarina!@n", True, ch, None, vict, act_target(act_to.notvict))
    ch.improve_skill(Skill.MYSTIC_MUSIC, 2)
    ch.lose_ki(int((ch.maximum_ki() * 0.0003) + skill), 0)


def _play_shadow_stitch(ch: Character, vict: Character, skill: int) -> None:
    act_triple(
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
    ch.lose_ki(ch.percent_of_maximum_ki(0.001) + skill, 0)
    if not vict.is_npc():
        vict.wait = PULSE_2SEC
    else:
        vict.assign_affect(AffFlag.SHADOW_STITCH, Skill.MYSTIC_MUSIC, -1, 0, 0, 0, 0, 0, -2)


def _play_shielding(ch: Character, vict: Character, skill: int) -> None:
    if vict is not ch:
        act(
            "@CYour triumphant and soaring music has powered a barrier around @c$N@C!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        act(
            "@c$n's@C triumphant and soaring music has powered a barrier around you!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
    else:
        act(
            "@CYour triumphant and soaring music has powered a barrier around yourself@C!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
    act(
        "@c$n's@C triumphant and soaring music has powered a barrier around @c$N@C!@n",
        True,
        ch,
        None,
        vict,
        act_target(act_to.notvict),
    )
    vict.barrier = int(vict.barrier + (((ch.maximum_ki() * 0.005) * (skill * 0.25)) + skill))
    if vict.barrier >= vict.maximum_ki() * 0.75:
        vict.barrier = int(vict.maximum_ki() * 0.75)
    if not has_flag(vict, AffFlag.SANCTUARY):
        set_flag(vict, AffFlag.SANCTUARY, True)
    ch.lose_ki(ch.percent_of_maximum_ki(0.02) + skill, 0)


def _teleport_listener(ch: Character, vict: Character, to: _destination) -> None:
    act_triple(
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
    vict.leave()
    char_to_room(vict, room_vnum(to.room))


def _resolve_song(ch: Character) -> None:
    """One verse of ch's song, played to everyone in the room"""
    g = ch.world
    diceroll = axion_dice(g, 0)
    skill = ch.skill(Skill.MYSTIC_MUSIC)
    song = ch.song

    if held_instrument(ch) is None:
        ch.send("You do not have an instrument.\r\n")
        act(_STOPS, True, ch, None, None, act_target(act_to.room))
        ch.song = None
        return

    if skill <= diceroll:
        act(
            "@CYou mess up a portion of the song, but continue playing.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            "@c$n@C messes up a portion of $s song, but continues to play.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        return
    act("@CYou continue playing your song.@n", True, ch, None, None, act_target(act_to.actor))
    act(
        str_format("@c$n@C continues playing @y'@Y{}@y'@C.@n", _song_name(song)),
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )

    teleport = _destination_of(song)
    for vict in g.room_people(ch.in_room):
        if song == Song.SAFETY:
            if vict is ch or grouped_with(ch, vict):
                _play_safety(ch, vict, skill)
            if _out_of_ki(ch):
                return
        elif song == Song.SHADOW_STITCH:
            # quirk: only allies who have leaders are spared, so a leader's own music stitches them
            if ch.master and vict.master and grouped_with(ch, vict):
                continue
            if skill > diceroll + 10:
                _play_shadow_stitch(ch, vict, skill)
            if _out_of_ki(ch):
                return
        elif song == Song.SHIELDING:
            if vict is ch or grouped_with(ch, vict):
                _play_shielding(ch, vict, skill)
            if _out_of_ki(ch):
                return
        elif teleport is not None and vict is not ch and grouped_with(ch, vict):
            _teleport_listener(ch, vict, teleport)

    # The player goes last
    if teleport is None:
        return
    ch.leave()
    char_to_room(ch, room_vnum(teleport.room))
    ch.song = None
    act(
        str_format(
            "@CFinally as the last of your comrades has been teleported you teleport yourself to {} "
            "and stop your song.@n",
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
    song: Song | None  # None: the Teleportation Melody, which takes a destination
    to_char: str
    to_room: str


TUNES = (
    _tune(
        "shielding",
        20,
        99,
        Song.SHIELDING,
        "@CYou begin to play the Song of Shielding! Your fingers lightly glide over the ocarina "
        "and as you blow into it a triumphant series of notes issues forth.@n",
        "@c$n@C begins to play a song on $s ocarina. A triumphant song full of soaring sounds "
        "from the ocarina as it is played.@n",
    ),
    _tune(
        "teleport",
        50,
        80,
        None,
        "@CYou begin to play the Melody of Teleportation! Your fingers lightly glide over the "
        "ocarina and as you blow into it a repeating light hearted melody issues forth.@n",
        "@c$n@C begins to play a song on $s ocarina. A light hearted melody can be heard "
        "sounding from the ocarina as it is played.@n",
    ),
    _tune(
        "shadow",
        8,
        50,
        Song.SHADOW_STITCH,
        "@CYou begin to play the Shadow Stitch Minuet! Your fingers lightly glide over the "
        "ocarina and as you blow into it forboding low toned music issues forth.@n",
        "@c$n@C begins to play a song on $s ocarina. Depressing low toned music issues forth from the ocarina.@n",
    ),
    _tune(
        "safety",
        3,
        -(2**31),
        Song.SAFETY,
        "@CYou begin to play the Song of Safety! Your fingers lightly glide over the ocarina and "
        "as you blow into it sweet music similar to a lullaby issues forth from the intrument.@n",
        "@c$n@C begins to play a song on $s ocarina. The music seems to be some sort of lullaby.@n",
    ),
)


def handle_songs(g: GameWorld) -> None:
    """A verse of every song being played (the heartbeat's)."""
    for d in g.each_connection():
        if desc_is_playing(d) and d.character is not None and d.character.song is not None:
            _resolve_song(d.character)
