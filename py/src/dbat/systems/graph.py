"""Graph searches, as libs/dbat/src/systems/graph.cpp: so far find_first_step(), the first step of the shortest way
between two rooms. (The commands that use it, track and sradar, are ported with theirs.)"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterator

from dbat.consts import (
    PULSE_2SEC,
    AdminLevel,
    AffFlag,
    ConnectionState,
    Direction,
    ExitFlag,
    ExtraFlag,
    FindFlag,
    PlayerFlag,
    RoomFlag,
    SearchResult,
    Sector,
)
from dbat.entities import Character, Object, Room
from dbat.entities.character_utils import (
    planet_check,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.location import Location
from dbat.net.messages import To, act
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import obj_vnum, room_vnum
from dbat.systems.maputils import printmap
from dbat.systems.search import SearchTarget, get_char_vis
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.vnum import raw_or_none
lazy from dbat.storage.players import intro_known, remember_sensed, sensed
lazy from dbat.systems.vehicles import find_control

__all__ = ["do_radar", "do_sradar", "do_track", "find_first_step"]


def _ways(room: Room) -> Iterator[tuple[Direction, Room]]:
    """The exits a search can take from room, and where each leads: past no closed door (unless the game's settings say
    so), nor into a room that can't be tracked through, nor one it has been to already (its BFS_MARK)."""
    g = room.world
    for d in Direction:
        ex = room.exit(d)
        to = g.room(ex.to_room) if ex is not None else None
        if ex is None or to is None or RoomFlag.NOTRACK in to.room_flags or RoomFlag.BFS_MARK in to.room_flags:
            continue
        if g.config_info.play.track_through_doors or ExitFlag.CLOSED not in ex.exit_info:
            yield d, to


def find_first_step(src: Location, target: Location) -> Direction | SearchResult:
    """given a source room and a target room, find the first step on the shortest path from the source to the target.

    Intended usage: in mobile_activity, give a mob a dir to go if they're tracking another mob or a PC.  Or, a 'track'
    skill for PCs. (The rooms it passes through keep their bfs_mark, as the C++'s do.)"""
    start, goal = src.room, target.room
    if start is None or goal is None:
        mud_log(
            f"SYSERR: Illegal value {raw_or_none(src.vnum)} or {raw_or_none(target.vnum)} passed to find_first_step. "
            f"({'graph.cpp'})"
        )
        return SearchResult.ERROR
    if start is goal:
        return SearchResult.ALREADY_THERE

    # clear marks first, some OLC systems will save the mark.
    for _, room in src.world.rooms.visit():
        set_flag(room, RoomFlag.BFS_MARK, False)
    set_flag(start, RoomFlag.BFS_MARK, True)
    # first, enqueue the first steps, saving which direction we're going.
    queue: deque[tuple[Room, Direction]] = deque()
    for way, to in _ways(start):
        set_flag(to, RoomFlag.BFS_MARK, True)
        queue.append((to, way))
    # now, do the classic BFS.
    while queue:
        room, first = queue.popleft()
        if room is goal:
            return first
        for _, to in _ways(room):
            set_flag(to, RoomFlag.BFS_MARK, True)
            queue.append((to, first))
    return SearchResult.NO_PATH


# sradar's planets: (the name typed, what the radar calls it, the room it points to)
_PLANETS = (
    ("earth", "Earth", 40979),
    ("frigid", "Frigid", 30889),
    ("konack", "Konack", 27065),
    ("vegeta", "Vegeta", 32365),
    ("aether", "Aether", 41959),
    ("namek", "Namek", 42880),
)

# sradar's buoys: (the name typed, what the radar calls it, which of the character's buoys)
_BUOYS = (("buoy1", "Buoy One", 1), ("buoy2", "Buoy Two", 2), ("buoy3", "Buoy Three", 3))


def _launched(buoy: room_vnum | None) -> bool:
    """Whether a buoy's room is past 0 (none counts as below everything, as an empty optional does)."""
    return buoy is not None and buoy > room_vnum(0)


def do_sradar(ch: Character, argument: str) -> None:
    g = ch.world
    vehicle: Object | None = None
    noship = False
    arg, _ = take_arg(argument)

    if not has_flag(ch, PlayerFlag.PILOTING) and ch.admlevel < AdminLevel.IMMORTAL:
        ch.send("You are not flying a ship, maybe you want detect?\r\n")
        return
    controls = find_control(ch)
    if controls is None and ch.admlevel < AdminLevel.IMMORTAL:
        ch.send("@wYou have nothing to control here!\r\n")
        return
    if not has_flag(ch, PlayerFlag.PILOTING) and ch.admlevel >= AdminLevel.IMMORTAL:
        noship = True
    else:
        vehicle = g.vehicle(obj_vnum(nn(controls).value[0]))
        if vehicle is None:
            ch.send("@wYou can't find anything to pilot.\r\n")
            return

    if not noship and nn(vehicle).location.sector_type != Sector.SPACE:
        ch.send("@wYour ship is not in space!\r\n")
        return
    if noship and ch.location.sector_type != Sector.SPACE:
        ch.send("@wYou are not even in space!\r\n")
        return

    if not arg:
        if ch.admlevel >= AdminLevel.IMMORTAL and noship:
            printmap(ch.location.vnum, ch, 0, None)
        else:
            printmap(nn(vehicle).location.vnum, ch, 0, nn(vehicle).item_number)
        return

    if ch.ping > 0:
        ch.send("@wYou need to wait a few more seconds before pinging a destination again.\r\n")
        return

    origin = ch.location if noship else nn(vehicle).location
    planet = ""
    dir_: Direction | SearchResult = Direction.NORTH
    for typed, name, room in _PLANETS:
        if arg.lower() == typed.lower():
            dir_ = find_first_step(origin, g.at(room))
            planet = name
            break
    else:
        for typed, _, n in _BUOYS:
            if arg.lower() == typed.lower() and not _launched(ch.buoy(n)):
                ch.send("@wYou haven't launched that buoy.\r\n")
                return
        for typed, name, n in _BUOYS:
            if arg.lower() == typed.lower() and _launched(ch.buoy(n)):
                dir_ = find_first_step(origin, g.at(ch.buoy(n)))
                planet = name
                break
        else:
            ch.send("@wThat is not an existing planet.@n\r\n")
            return

    if dir_ is SearchResult.ERROR:
        ch.send("Hmm.. something seems to be wrong.\r\n")
    elif dir_ is SearchResult.ALREADY_THERE:
        ch.send("@wThe radar shows that your are already there.@n\r\n")
    elif dir_ is SearchResult.NO_PATH:
        ch.send("@wYou should be in space to use the radar.@n\r\n")
    else:
        ch.send(f"@wYour radar detects @C{planet}@w to the @G{dir_.label}@n\r\n")
    ch.ping = 5


_DRAGONBALLS = tuple(obj_vnum(v) for v in range(20, 27))


def _radar_report(ch: Character, dir_: Direction | SearchResult, fcount: int) -> None:
    if dir_ is SearchResult.ERROR:
        ch.send("Hmm.. something seems to be wrong.\r\n")
    elif dir_ is SearchResult.ALREADY_THERE:
        ch.send(f"@D<@G{fcount}@D>@w The radar detects a dragonball right here!\r\n")
    elif dir_ is SearchResult.NO_PATH:
        ch.send(f"@D<@G{fcount}@D>@w The radar detects a faint dragonball signal, but can not direct you further.\r\n")
    else:
        ch.send(f"@D<@G{fcount}@D>@w The radar detects a dragonball {dir_.label} of here.\r\n")


def do_radar(ch: Character, argument: str) -> None:
    g = ch.world
    found2 = any(
        o.item_number == obj_vnum(12) and not has_flag(o, ExtraFlag.BROKEN) and not has_flag(o, ExtraFlag.FORGED)
        for o in ch.inventory
    )
    if not found2:
        ch.send("You do not even have a dragon radar!\r\n")
        return
    if ch.is_npc():
        ch.send("You are a freaking mob!\r\n")
        return

    ch.wait = PULSE_2SEC
    act("$n holds up a dragon radar and pushes its button.", ch, hide_invisible=False)
    found = False
    fcount = 0
    for num in range(20000):
        there = g.at(num)
        if there.room is None:
            continue
        for obj in there.contents:
            if has_flag(obj, ExtraFlag.FORGED):
                continue
            if obj.item_number in _DRAGONBALLS:
                dir_ = find_first_step(ch.location, obj.location)
                fcount += 1
                _radar_report(ch, dir_, fcount)
                found = True
        for tch in there.people:
            if tch is ch:
                continue
            for obj in tch.inventory:
                if has_flag(obj, ExtraFlag.FORGED):
                    continue
                if obj.item_number in _DRAGONBALLS:
                    dir_ = find_first_step(ch.location, tch.location)
                    fcount += 1
                    _radar_report(ch, dir_, fcount)
                    found = True
    if not found:
        ch.send("The radar didn't detect any dragonballs on the planet.\r\n")


# How strong someone sensed is, as the endings of "Their power is ..." and of scan's "a power that is ...", strongest
# first; the comparisons are in _power_line()
_POWER_THEIR = (
    "so huge it boggles your mind and crushes your spirit to fight!\n",
    "so much larger than you that you would die like an insect.\n",
    "many times larger than your own.\n",
    "a great deal larger than your own.\n",
    "more than twice as large as your own.\n",
    "about twice as large as your own.\n",
    "exactly as strong as you.\n",
    "about a quarter of your own or larger.\n",
    "about half of your own or larger.\n",
    "about a quarter of your own or larger.\n",
    "about a tenth of your own or larger.\n",
    "less than a tenth of your own.\n",
    "less than 1 percent of your own. What a weakling...\n",
)
_POWER_SCAN = (
    "a power so huge it boggles your mind and crushes your spirit to fight!\n",
    "a power so much larger than you that you would die like an insect.\n",
    "a power that is many times larger than your own.\n",
    "a power that is a great deal larger than your own.\n",
    "a power that is more than twice as large as your own.\n",
    "a power that is about twice as large as your own.\n",
    "a power that is exactly as strong as you.\n",
    "a power that is about a quarter of your own or larger.\n",
    "a power that is about half of your own or larger.\n",
    "a power that is about a quarter of your own or larger.\n",
    "a power that is about a tenth of your own or larger.\n",
    "a power that is less than a tenth of your own.\n",
    "a power that is less than 1 percent of your own. What a weakling...\n",
)


def _power_line(vict_pl: int, ch_pl: int) -> int | None:
    """Which line says how vict_pl compares with ch_pl, or None (only for a NaN, which can't happen)."""
    tests = (
        vict_pl > ch_pl * 50,
        vict_pl > ch_pl * 25,
        vict_pl > ch_pl * 10,
        vict_pl > ch_pl * 5,
        vict_pl > ch_pl * 2,
        vict_pl > ch_pl,
        vict_pl == ch_pl,
        vict_pl >= ch_pl * 0.75,
        vict_pl >= ch_pl * 0.5,
        vict_pl >= ch_pl * 0.25,
        vict_pl >= ch_pl * 0.1,
        vict_pl >= ch_pl * 0.01,
        vict_pl < ch_pl * 0.01,
    )
    return next((i for i, t in enumerate(tests) if t), None)


def _sense_power(ch: Character, vict: Character) -> None:
    line = _power_line(vict.current_power_level(), ch.current_power_level())
    if line is not None:
        ch.send("Their power is " + _POWER_THEIR[line])


def _sense_alignment(ch: Character, vict: Character) -> None:
    a = vict.alignment
    if 50 <= a < 200:
        ch.send("You sense slightly pure and good ki from them.\r\n")
    elif 200 <= a < 500:
        ch.send("You sense a pure and good ki from them.\r\n")
    elif a >= 500:
        ch.send("You sense an extremely pure and good ki from them.\r\n")
    elif -200 < a <= -50:
        ch.send("You sense slightly sour and evil ki from them.\r\n")
    elif -500 < a <= -200:
        ch.send("You sense a sour and evil ki from them.\r\n")
    elif a <= -500:
        ch.send("You sense an extremely evil ki from them.\r\n")
    elif -50 < a < 50:
        ch.send("You sense slightly mild indefinable ki from them.\r\n")


# track's planets for a master of sense: (the room flag, what it says)
_SENSE_PLANETS = (
    (RoomFlag.YARDRAT, "@YYardrat"),
    (RoomFlag.EARTH, "@GEarth"),
    (RoomFlag.VEGETA, "@YVegeta"),
    (RoomFlag.NAMEK, "@gNamek"),
    (RoomFlag.FRIGID, "@CFrigid"),
    (RoomFlag.AETHER, "@mAetherh"),
    (RoomFlag.KONACK, "@MKonack"),
    (RoomFlag.KANASSA, "@cKanassa"),
    (RoomFlag.ARLIA, "@yArlia"),
)


def do_track(ch: Character, argument: str) -> None:
    # The character must have the track skill.
    g = ch.world
    if ch.is_npc() or not ch.skill(Skill.SENSE):
        ch.send("You have no idea how.\r\n")
        return
    if 0 < ch.suppression <= 20:
        ch.send("You are concentrating too hard on suppressing your powerlevel at this level of suppression.\r\n")
        return

    arg, _ = take_arg(argument)
    fighting = ch.fighting
    if not arg and fighting is None:
        ch.send("Whom are you trying to sense?\r\n")
        return
    if not arg and fighting is not None:
        _sense_foe(ch, fighting)
        return
    if arg.lower() == "scan":  # the entire planet
        _sense_scan(ch)
        return
    # The person can't see the victim.
    vict = get_char_vis(ch, SearchTarget(arg), FindFlag.CHAR_WORLD)
    if vict is None:
        ch.send("No one is around by that name.\r\n")
        return
    # We can't track the victim.
    if has_flag(vict, AffFlag.NOTRACK) or vict.race is Race.ANDROID:
        ch.send("You can't sense them.\r\n")
        return

    if float(vict.current_power_level()) < (ch.current_power_level() * 0.001) + 1:
        if ch.location == vict.location and not sensed(ch, vict):
            ch.send(
                "Their powerlevel is too weak for you to sense properly, but you will recognise their ki signal from "
                "now on.\r\n"
            )
            remember_sensed(ch, vict)
        else:
            ch.send("Their powerlevel is too weak for you to sense properly.\r\n")
        return

    if _sensed_elsewhere(ch, vict, arg):
        return
    if ch.skill(Skill.SENSE) < rand_number(g, 1, 101):
        _sense_unsure(ch)
        return
    _sense_way(ch, vict)


# What a scan senses of someone's alignment: the first it is above, else evil
_SCAN_ALIGNMENTS = (
    (499, "@wYou sense an extremely pure and good ki from them.@n\n"),
    (200, "@wYou sense a pure and good ki from them.@n\n"),
    (50, "@wYou sense slightly pure and good ki from them.@n\n"),
    (-50, "@wYou sense a slightly mild indefinable ki from them.@n\n"),
    (-200, "@wYou sense a slightly sour and evil ki from them.@n\n"),
    (-500, "@wYou sense a sour and evil ki from them.@n\n"),
)
_SCAN_EVIL = "@wYou sense an extremely evil ki from them.@n\n"


def _sense_foe(ch: Character, vict: Character) -> None:
    """ch sensing the one they fight, remembering their ki."""
    ch.send("You focus on the one your are fighting.\r\n")
    if has_flag(vict, AffFlag.NOTRACK) or vict.race is Race.ANDROID:
        ch.send("You can't sense them.\r\n")
        return
    if not sensed(ch, vict):
        ch.send("You will remember their ki signal from now on.\r\n")
        remember_sensed(ch, vict)
    act("You look at $N@n intently for a moment.", ch, vict=vict, to=To.ACTOR)
    act("$n looks at you intently for a moment.", ch, vict=vict, to=To.VICT)
    act("$n looks at $N@n intently for a moment.", ch, vict=vict, to=To.NOT_VICT)
    if vict.race is not Race.ANDROID:
        _sense_alignment(ch, vict)
        _sense_power(ch, vict)
    else:
        ch.send("You can't sense their powerlevel as they are a machine.\r\n")


def _sense_scan(ch: Character) -> None:
    """ch scanning the planet: each player strong enough, their power, alignment and place."""
    g = ch.world
    count = 0
    for i in g.each_connection():
        if i.state != ConnectionState.PLAYING:
            continue
        other = nn(i.character)
        if other.race is Race.ANDROID:
            continue
        if other is ch:
            continue
        if float(other.current_power_level()) < (ch.current_power_level() * 0.001) + 1:
            continue
        if planet_check(ch, other):
            if intro_known(ch, other) == 1:
                ch.send(f"@D[@Y{count + 1}@D] @CYou sense @c{ch.introduced_name(other)}@C with ")
            else:
                ch.send(f"@D[@Y{count + 1}@D] @CYou sense ")
            # How strong is the one we sense?
            line = _power_line(other.current_power_level(), ch.current_power_level())
            if line is not None:
                ch.send(_POWER_SCAN[line])
            # What's their alignment?
            ch.send(next((said for above, said in _SCAN_ALIGNMENTS if other.alignment > above), _SCAN_EVIL))
            ch.send(f"@wLastly you sense that they are at... @C{other.sense_location()}@n\n")
            count += 1
    if count == 0:
        ch.send("You sense that there is no one important around.@n\n")


def _sensed_elsewhere(ch: Character, vict: Character, arg: str) -> bool:
    """Whether a master of sensing senses vict on another planet (or Zenith), and where."""
    master = ch.skill_base(Skill.SENSE) == 100
    here = ch.location
    there = vict.location
    elsewhere: str | None = None
    if master:
        for flag, said in _SENSE_PLANETS:
            if flag not in here.room_flags and flag in there.room_flags:
                elsewhere = said
                break
        else:
            if not here.on_zenith() and there.on_zenith():
                elsewhere = "@CZenith"
    if elsewhere is not None:
        ch.send("@WSense@D: " + elsewhere + "@n\r\n")
        again = get_char_vis(ch, SearchTarget(arg), FindFlag.CHAR_WORLD)
        if again is not None:
            ch.send(f"@WSense@D: @Y{again.sense_location()}@n\r\n")
        return True
    return False


def _sense_unsure(ch: Character) -> None:
    """ch failing to sense the way: a random way out, faintly."""
    g = ch.world
    tries = 10
    # Find a random direction. :)
    while True:
        dir_ = Direction.random(g)
        if ch.can_go(dir_):
            break
        tries -= 1
        if not tries:
            break
    ch.send(f"You sense them {dir_.label} faintly from here, but are unsure....\r\n")
    ch.improve_skill(Skill.SENSE, 1)
    ch.improve_skill(Skill.SENSE, 1)
    ch.improve_skill(Skill.SENSE, 1)


def _sense_way(ch: Character, vict: Character) -> None:
    """ch sensing the first step toward vict, or vict if here."""
    # They passed the skill check.
    dir_ = find_first_step(ch.location, vict.location)
    if dir_ is SearchResult.ERROR:
        ch.send("Hmm.. something seems to be wrong.\r\n")
    elif dir_ is SearchResult.ALREADY_THERE:
        act("You look at $N@n intently for a moment.", ch, vict=vict, to=To.ACTOR)
        act("$n looks at you intently for a moment.", ch, vict=vict, to=To.VICT)
        act("$n looks at $N intently for a moment.", ch, vict=vict, to=To.NOT_VICT)
        if vict.race is not Race.ANDROID:
            _sense_alignment(ch, vict)
            _sense_power(ch, vict)
            if not sensed(ch, vict):
                ch.send("You will remember their ki signal from now on.\r\n")
                remember_sensed(ch, vict)
        else:
            ch.send("You can't sense their powerlevel as they are a machine.\r\n")
    elif dir_ is SearchResult.TOO_FAR:
        ch.send(f"You are too far to sense {vict.him_her()} accurately from here.\r\n")
    elif dir_ is SearchResult.NO_PATH:
        ch.send(f"You can't sense {vict.him_her()} from here.\r\n")
    else:  # Success!
        ch.send(f"You sense them {dir_.label} from here!\r\n")
        if ch.skill_base(Skill.SENSE) >= 75:
            ch.send(f"@WSense@D: @Y{vict.sense_location()}@n\r\n")
            ch.wait = PULSE_2SEC
            ch.improve_skill(Skill.SENSE, 1)
            ch.improve_skill(Skill.SENSE, 1)
            ch.improve_skill(Skill.SENSE, 1)
