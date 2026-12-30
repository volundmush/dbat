"""Graph searches, as libs/dbat/src/systems/graph.cpp: so far find_first_step(), the first step of the shortest way
between two rooms. (The commands that use it, track and sradar, are ported with theirs.)"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterator

from dbat.consts import (
    PULSE_2SEC,
    VAL_CONTROL_VEHICLE,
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
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    planet_check,
)
from dbat.entities.flags import has_flag
from dbat.entities.location import Location
from dbat.entities.room import Exit
from dbat.entities.structures import Structure
from dbat.net.messages import To, act
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import obj_vnum
from dbat.systems.maputils import printmap
from dbat.systems.search import SearchTarget, get_char_vis
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
lazy from dbat.storage.players import intro_known, remember_sensed, sensed
lazy from dbat.systems import landing
lazy from dbat.systems.vehicles import find_control, vehicle_at_controls

__all__ = ["do_radar", "do_sradar", "do_track", "find_first_step"]


def _flags(where: Location) -> RoomFlag:
    """A place's flags, without making its tile: the tile's in play (a script may have changed them), else its Grid's
    look."""
    if where.grid is None or where.at is None:
        room = where.room
        return room.room_flags if room is not None else RoomFlag(0)
    grid = where.world.grid(where.grid)
    if grid is None:
        return RoomFlag(0)
    tile = grid.tiles.get(where.at)
    if tile is not None:
        return tile.room_flags
    look = grid.look(where.at)
    return look.flags if look is not None else RoomFlag(0)


def _exits(where: Location) -> Iterator[tuple[Direction, Exit | None, Location]]:
    """A place's ways out, in Direction order: each exit (None for a tile's worked-out step to the one next door) and
    where it leads; without making tiles."""
    if where.grid is None or where.at is None:
        room = where.room
        if room is None:
            return
        for d in Direction:
            ex = room.exit(d)
            if ex is not None:
                yield d, ex, ex.to_room
        return
    grid = where.world.grid(where.grid)
    if grid is None:
        return
    for d in Direction:
        out = grid.way(where.at, d)
        if isinstance(out, Exit):
            yield d, out, out.to_room
        elif out is not None:
            yield d, None, where.world.grid_tile(where.grid, out)


def _ways(where: Location, seen: set[Location]) -> Iterator[tuple[Direction, Location]]:
    """The ways a search can take from a room or tile, and where each leads: past no closed door (unless the game's
    settings say so), nor into a place that isn't there or can't be tracked through, nor one it has been to already
    (in seen)."""
    through_doors = where.world.config_info.play.track_through_doors
    for d, ex, to in _exits(where):
        if to in seen or not to.exists() or RoomFlag.NOTRACK in _flags(to):
            continue
        if ex is None or through_doors or ExitFlag.CLOSED not in ex.exit_info:
            yield d, to


def find_first_step(src: Location, target: Location) -> Direction | SearchResult:
    """given a source room and a target room, find the first step on the shortest path from the source to the target.

    Intended usage: in mobile_activity, give a mob a dir to go if they're tracking another mob or a PC.  Or, a 'track'
    skill for PCs. Rooms and tiles alike, by their ways (into and out of Areas, Structures and Vehicles, and around a
    wrap); the places it has been to are kept by the search, not marked (the C++'s BFS_MARK, which OLC then saved)."""
    if not src.exists() or not target.exists():
        mud_log(f"SYSERR: Illegal value {src.shown} or {target.shown} passed to find_first_step. ({'graph.cpp'})")
        return SearchResult.ERROR
    if src == target:
        return SearchResult.ALREADY_THERE

    seen: set[Location] = {src}
    # first, enqueue the first steps, saving which direction we're going.
    queue: deque[tuple[Location, Direction]] = deque()
    for way, to in _ways(src, seen):
        seen.add(to)
        queue.append((to, way))
    # now, do the classic BFS.
    while queue:
        where, first = queue.popleft()
        if where == target:
            return first
        for _, to in _ways(where, seen):
            seen.add(to)
            queue.append((to, first))
    return SearchResult.NO_PATH


# sradar's buoys: (the name typed, what the radar calls it, which of the character's buoys)
_BUOYS = (("buoy1", "Buoy One", 1), ("buoy2", "Buoy Two", 2), ("buoy3", "Buoy Three", 3))


def _bearing(origin: Location, target: Location) -> Direction | SearchResult:
    """The compass way from one tile to another of the same Grid, as the crow flies: straight along an axis within
    about 22 degrees of it, else the diagonal; up or down above or below. Where the Grid wraps, the shorter way
    round."""
    a, b = nn(origin.at), nn(target.at)
    dx, dy = b.x - a.x, b.y - a.y
    grid = origin.world.grid(nn(origin.grid))
    width, height = grid.wrap if grid is not None else (0, 0)
    if width:
        dx = (dx + width // 2) % width - width // 2
    if height:
        dy = (dy + height // 2) % height - height // 2
    if dx == 0 and dy == 0:
        return SearchResult.ALREADY_THERE if a.z == b.z else Direction.UP if b.z > a.z else Direction.DOWN
    ns = Direction.NORTH if dy > 0 else Direction.SOUTH
    ew = Direction.EAST if dx > 0 else Direction.WEST
    if abs(dx) > 2 * abs(dy):
        return ew
    if abs(dy) > 2 * abs(dx):
        return ns
    return {
        (Direction.NORTH, Direction.EAST): Direction.NORTHEAST,
        (Direction.NORTH, Direction.WEST): Direction.NORTHWEST,
        (Direction.SOUTH, Direction.EAST): Direction.SOUTHEAST,
        (Direction.SOUTH, Direction.WEST): Direction.SOUTHWEST,
    }[ns, ew]


def _way_to(origin: Location, target: Location) -> Direction | SearchResult:
    """The radar's way: by the rooms' exits, or as the crow flies between tiles of one Grid."""
    if origin.grid is not None and origin.grid == target.grid:
        return _bearing(origin, target)
    return find_first_step(origin, target)


def do_sradar(ch: Character, argument: str) -> None:
    """radar: the map around the ship being piloted (a ship object's or a Vehicle's), or around staff in space; with a
    planet's name or a buoy's, which way it is."""
    g = ch.world
    vehicle: Object | Structure | None = None
    noship = False
    arg, _ = take_arg(argument)

    if not has_flag(ch, PlayerFlag.PILOTING) and ch.admlevel < AdminLevel.IMMORTAL:
        ch.send("You are not flying a ship, maybe you want detect?\r\n")
        return
    driven = vehicle_at_controls(ch) if has_flag(ch, PlayerFlag.PILOTING) else None
    controls = find_control(ch) if driven is None else None
    if driven is None and controls is None and ch.admlevel < AdminLevel.IMMORTAL:
        ch.send("@wYou have nothing to control here!\r\n")
        return
    if not has_flag(ch, PlayerFlag.PILOTING) and ch.admlevel >= AdminLevel.IMMORTAL:
        noship = True
    elif driven is not None:
        vehicle = driven
    else:
        vehicle = g.vehicle(obj_vnum(nn(controls).value[VAL_CONTROL_VEHICLE]))
        if vehicle is None:
            ch.send("@wYou can't find anything to pilot.\r\n")
            return
    origin = (
        ch.location if vehicle is None else vehicle.standing if isinstance(vehicle, Structure) else vehicle.location
    )

    if not noship and origin.sector_type != Sector.SPACE:
        ch.send("@wYour ship is not in space!\r\n")
        return
    if noship and origin.sector_type != Sector.SPACE:
        ch.send("@wYou are not even in space!\r\n")
        return

    if not arg:
        printmap(origin, ch, 0, vehicle)
        return

    if ch.ping > 0:
        ch.send("@wYou need to wait a few more seconds before pinging a destination again.\r\n")
        return

    planet = ""
    dir_: Direction | SearchResult = Direction.NORTH
    for p in landing.planets(g):
        if p.warp_point and arg.lower() == nn(p.planet).lower():
            dir_ = _way_to(origin, p.warp_point)
            planet = nn(p.planet).capitalize()  # (as it was: its planet_name is coloured)
            break
    else:
        for typed, _, n in _BUOYS:
            if arg.lower() == typed.lower() and not ch.buoy(n):
                ch.send("@wYou haven't launched that buoy.\r\n")
                return
        for typed, name, n in _BUOYS:
            if arg.lower() == typed.lower() and ch.buoy(n):
                dir_ = _way_to(origin, ch.buoy(n))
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


# track's planets for a master of sense, by key: what it says
_SENSE_PLANETS = {
    "yardrat": "@YYardrat",
    "earth": "@GEarth",
    "vegeta": "@YVegeta",
    "namek": "@gNamek",
    "frigid": "@CFrigid",
    "aether": "@mAetherh",
    "konack": "@MKonack",
    "kanassa": "@cKanassa",
    "arlia": "@yArlia",
    "zenith": "@CZenith",
}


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
    if master and there.planet != here.planet:
        elsewhere = _SENSE_PLANETS.get(there.planet or "")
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
