"""Graph searches, as libs/dbat/src/systems/graph.cpp: so far find_first_step(), the first step of the shortest way
between two rooms. (The commands that use it, track and sradar, are ported with theirs.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections import deque

from dbat.consts import (
    BFS_ALREADY_THERE,
    BFS_ERROR,
    BFS_NO_PATH,
    BFS_TO_FAR,
    CON_PLAYING,
    NUM_OF_DIRS,
    PULSE_2SEC,
    SECT_SPACE,
    SKILL_SENSE,
    act_to,
    aff_flag,
    dirs,
    exit_flag,
    extra_flag,
    find_flag,
    player_flag,
    room_flag,
)
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_alignment,
    char_get_fighting,
    char_get_in_room,
    char_get_ping,
    char_get_radar1,
    char_get_radar2,
    char_get_radar3,
    char_get_suppression,
    char_set_ping,
    char_set_wait,
    obj_get_in_room,
    obj_get_value,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_can_go,
    char_get_skill,
    char_get_skills_base,
    char_hmhr,
    char_is_android,
    char_is_npc,
    char_plr_flagged,
    get_i_name,
    getCurPL,
    improve_skill,
    planet_check,
    read_sense_memory,
    room_planet_zenith,
    send_to_char,
    sense_location,
    sense_memory_write,
)
from dbat.entities.iterate import char_inventory, each_desc, room_contents, room_people
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import find_vehicle_by_vnum
from dbat.entities.room_utils import (
    room_exit_flagged,
    room_flagged,
    room_get_dir_option,
    room_of,
    room_sect,
    room_set_flag,
)
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data, obj_data, obj_vnum, room_vnum
from dbat.systems.maputils import printmap
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import take_arg
from dbat.util.cint import nn
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.util.stringutils import str_eq_nocase
from dbat.vnum import raw_or_none
lazy from dbat.commands.informative.rp import readIntro
lazy from dbat.systems.vehicles import find_control

__all__ = ["do_radar", "do_sradar", "do_track", "find_first_step"]


def _exit_to_room(g: GameWorld, x: room_vnum | None, y: int) -> room_vnum | None:
    """room_get_exit_to_room()"""
    ex = room_get_dir_option(g, x, y)
    return ex.to_room if ex is not None else None


def _valid_edge(g: GameWorld, x: room_vnum | None, y: int) -> bool:
    ex = room_get_dir_option(g, x, y)
    if ex is None or ex.to_room is None:
        return False
    if not g.config_info.play.track_through_doors and room_exit_flagged(ex, exit_flag.closed):
        return False
    return not (room_flagged(g, ex.to_room, room_flag.notrack) or room_flagged(g, ex.to_room, room_flag.bfs_mark))


def find_first_step(g: GameWorld, src: room_vnum | None, target: room_vnum | None) -> int:
    """given a source room and a target room, find the first step on the shortest path from the source to the target.

    Intended usage: in mobile_activity, give a mob a dir to go if they're tracking another mob or a PC.  Or, a 'track'
    skill for PCs. (The rooms it passes through keep their bfs_mark, as the C++'s do.)"""
    if room_of(g, src) is None or room_of(g, target) is None:
        mud_log(
            "SYSERR: Illegal value {:d} or {:d} passed to find_first_step. ({})",
            raw_or_none(src),
            raw_or_none(target),
            "graph.cpp",
        )
        return BFS_ERROR
    if src == target:
        return BFS_ALREADY_THERE

    # clear marks first, some OLC systems will save the mark.
    for _, room in g.rooms.visit():
        room.room_flags.set(room_flag.bfs_mark, False)
    room_set_flag(g, src, room_flag.bfs_mark, True)
    # first, enqueue the first steps, saving which direction we're going.
    queue: deque[tuple[room_vnum | None, int]] = deque()
    for curr_dir in range(NUM_OF_DIRS):
        if _valid_edge(g, src, curr_dir):
            room_set_flag(g, _exit_to_room(g, src, curr_dir), room_flag.bfs_mark, True)
            queue.append((_exit_to_room(g, src, curr_dir), curr_dir))
    # now, do the classic BFS.
    while queue:
        room, first = queue[0]
        if room == target:
            return first
        for curr_dir in range(NUM_OF_DIRS):
            if _valid_edge(g, room, curr_dir):
                room_set_flag(g, _exit_to_room(g, room, curr_dir), room_flag.bfs_mark, True)
                queue.append((_exit_to_room(g, room, curr_dir), first))
        queue.popleft()
    return BFS_NO_PATH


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


def _buoy(ch: char_data, n: int) -> room_vnum | None:
    return char_get_radar1(ch) if n == 1 else char_get_radar2(ch) if n == 2 else char_get_radar3(ch)


def _launched(buoy: room_vnum | None) -> bool:
    """Whether a buoy's room is past 0 (none counts as below everything, as an empty optional does)."""
    return buoy is not None and buoy > room_vnum(0)


def do_sradar(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    vehicle: obj_data | None = None
    noship = False
    arg, _ = take_arg(argument)

    if not char_plr_flagged(ch, player_flag.piloting) and char_get_admlevel(ch) < 1:
        send_to_char(g, ch, "You are not flying a ship, maybe you want detect?\r\n")
        return
    controls = find_control(g, ch)
    if controls is None and char_get_admlevel(ch) < 1:
        send_to_char(g, ch, "@wYou have nothing to control here!\r\n")
        return
    if not char_plr_flagged(ch, player_flag.piloting) and char_get_admlevel(ch) >= 1:
        noship = True
    else:
        vehicle = find_vehicle_by_vnum(g, obj_vnum(obj_get_value(nn(controls), 0)))
        if vehicle is None:
            send_to_char(g, ch, "@wYou can't find anything to pilot.\r\n")
            return

    if not noship and room_sect(g, obj_get_in_room(nn(vehicle))) != SECT_SPACE:
        send_to_char(g, ch, "@wYour ship is not in space!\r\n")
        return
    if noship and room_sect(g, char_get_in_room(ch)) != SECT_SPACE:
        send_to_char(g, ch, "@wYou are not even in space!\r\n")
        return

    if not arg:
        if char_get_admlevel(ch) >= 1 and noship:
            printmap(g, char_get_in_room(ch), ch, 0, None)
        else:
            printmap(g, obj_get_in_room(nn(vehicle)), ch, 0, obj_get_vnum(g, nn(vehicle)))
        return

    if char_get_ping(ch) > 0:
        send_to_char(g, ch, "@wYou need to wait a few more seconds before pinging a destination again.\r\n")
        return

    origin = char_get_in_room(ch) if noship else obj_get_in_room(nn(vehicle))
    planet = ""
    dir_ = 0
    for typed, name, room in _PLANETS:
        if str_eq_nocase(arg, typed):
            dir_ = find_first_step(g, origin, room_vnum(room))
            planet = name
            break
    else:
        for typed, _, n in _BUOYS:
            if str_eq_nocase(arg, typed) and not _launched(_buoy(ch, n)):
                send_to_char(g, ch, "@wYou haven't launched that buoy.\r\n")
                return
        for typed, name, n in _BUOYS:
            if str_eq_nocase(arg, typed) and _launched(_buoy(ch, n)):
                dir_ = find_first_step(g, origin, _buoy(ch, n))
                planet = name
                break
        else:
            send_to_char(g, ch, "@wThat is not an existing planet.@n\r\n")
            return

    if dir_ == BFS_ERROR:
        send_to_char(g, ch, "Hmm.. something seems to be wrong.\r\n")
    elif dir_ == BFS_ALREADY_THERE:
        send_to_char(g, ch, "@wThe radar shows that your are already there.@n\r\n")
    elif dir_ == BFS_NO_PATH:
        send_to_char(g, ch, "@wYou should be in space to use the radar.@n\r\n")
    else:
        send_to_char(g, ch, "@wYour radar detects @C{}@w to the @G{}@n\r\n", planet, dirs[dir_])
    char_set_ping(ch, 5)


_DRAGONBALLS = tuple(obj_vnum(v) for v in range(20, 27))


def _radar_report(g: GameWorld, ch: char_data, dir_: int, fcount: int) -> None:
    if dir_ == BFS_ERROR:
        send_to_char(g, ch, "Hmm.. something seems to be wrong.\r\n")
    elif dir_ == BFS_ALREADY_THERE:
        send_to_char(g, ch, "@D<@G{:d}@D>@w The radar detects a dragonball right here!\r\n", fcount)
    elif dir_ == BFS_NO_PATH:
        send_to_char(g, ch, "@D<@G{:d}@D>@w The radar detects a faint dragonball signal, but can not direct you further.\r\n", fcount)  # fmt: skip
    else:
        send_to_char(g, ch, "@D<@G{:d}@D>@w The radar detects a dragonball {} of here.\r\n", fcount, dirs[dir_])


def do_radar(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    found2 = any(
        obj_get_vnum(g, o) == obj_vnum(12)
        and not obj_extra_flagged(o, extra_flag.broken)
        and not obj_extra_flagged(o, extra_flag.forged)
        for o in char_inventory(g, ch)
    )
    if not found2:
        send_to_char(g, ch, "You do not even have a dragon radar!\r\n")
        return
    if char_is_npc(ch):
        send_to_char(g, ch, "You are a freaking mob!\r\n")
        return

    char_set_wait(ch, PULSE_2SEC)
    act(g, "$n holds up a dragon radar and pushes its button.", False, ch, None, None, act_target(act_to.room))
    found = False
    fcount = 0
    for num in range(20000):
        room = room_vnum(num)
        if room_of(g, room) is None:
            continue
        for obj in room_contents(g, room):
            if obj_extra_flagged(obj, extra_flag.forged):
                continue
            if obj_get_vnum(g, obj) in _DRAGONBALLS:
                dir_ = find_first_step(g, char_get_in_room(ch), obj_get_in_room(obj))
                fcount += 1
                _radar_report(g, ch, dir_, fcount)
                found = True
        for tch in room_people(g, room):
            if tch is ch:
                continue
            for obj in char_inventory(g, tch):
                if obj_extra_flagged(obj, extra_flag.forged):
                    continue
                if obj_get_vnum(g, obj) in _DRAGONBALLS:
                    dir_ = find_first_step(g, char_get_in_room(ch), char_get_in_room(tch))
                    fcount += 1
                    _radar_report(g, ch, dir_, fcount)
                    found = True
    if not found:
        send_to_char(g, ch, "The radar didn't detect any dragonballs on the planet.\r\n")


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
    v = float(vict_pl)  # as the C++ compares an int64_t with a double
    tests = (
        vict_pl > ch_pl * 50,
        vict_pl > ch_pl * 25,
        vict_pl > ch_pl * 10,
        vict_pl > ch_pl * 5,
        vict_pl > ch_pl * 2,
        vict_pl > ch_pl,
        vict_pl == ch_pl,
        v >= ch_pl * 0.75,
        v >= ch_pl * 0.5,
        v >= ch_pl * 0.25,
        v >= ch_pl * 0.1,
        v >= ch_pl * 0.01,
        v < ch_pl * 0.01,
    )
    return next((i for i, t in enumerate(tests) if t), None)


def _sense_power(g: GameWorld, ch: char_data, vict: char_data) -> None:
    line = _power_line(getCurPL(g, vict), getCurPL(g, ch))
    if line is not None:
        send_to_char(g, ch, "Their power is " + _POWER_THEIR[line])


def _sense_alignment(g: GameWorld, ch: char_data, vict: char_data) -> None:
    """quirk: an alignment of exactly 200, -200, 50 or -50 says nothing"""
    a = char_get_alignment(vict)
    if 50 < a < 200:
        send_to_char(g, ch, "You sense slightly pure and good ki from them.\r\n")
    elif 200 < a < 500:
        send_to_char(g, ch, "You sense a pure and good ki from them.\r\n")
    elif a >= 500:
        send_to_char(g, ch, "You sense an extremely pure and good ki from them.\r\n")
    elif -200 < a < -50:
        send_to_char(g, ch, "You sense slightly sour and evil ki from them.\r\n")
    elif -500 < a < -200:
        send_to_char(g, ch, "You sense a sour and evil ki from them.\r\n")
    elif a <= -500:
        send_to_char(g, ch, "You sense an extremely evil ki from them.\r\n")
    elif -50 < a < 50:
        send_to_char(g, ch, "You sense slightly mild indefinable ki from them.\r\n")


# track's planets for a master of sense: (the room flag, what it says)
_SENSE_PLANETS = (
    (room_flag.yardrat, "@YYardrat"),
    (room_flag.earth, "@GEarth"),
    (room_flag.vegeta, "@YVegeta"),
    (room_flag.namek, "@gNamek"),
    (room_flag.frigid, "@CFrigid"),
    (room_flag.aether, "@mAetherh"),
    (room_flag.konack, "@MKonack"),
    (room_flag.kanassa, "@cKanassa"),
    (room_flag.arlia, "@yArlia"),
)


def do_track(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    # The character must have the track skill.
    if char_is_npc(ch) or not char_get_skill(ch, SKILL_SENSE):
        send_to_char(g, ch, "You have no idea how.\r\n")
        return
    if 0 < char_get_suppression(ch) <= 20:
        send_to_char(g, ch, "You are concentrating too hard on suppressing your powerlevel at this level of suppression.\r\n")  # fmt: skip
        return

    arg, _ = take_arg(argument)
    fighting = char_get_fighting(g, ch)
    if not arg and fighting is None:
        send_to_char(g, ch, "Whom are you trying to sense?\r\n")
        return
    if not arg and fighting is not None:
        vict = fighting
        send_to_char(g, ch, "You focus on the one your are fighting.\r\n")
        if char_aff_flagged(vict, aff_flag.notrack) or char_is_android(vict):
            send_to_char(g, ch, "You can't sense them.\r\n")
            return
        if not read_sense_memory(g, ch, vict):
            send_to_char(g, ch, "You will remember their ki signal from now on.\r\n")
            sense_memory_write(g, ch, vict)
        act(g, "You look at $N@n intently for a moment.", True, ch, None, vict, act_target(act_to.actor))
        act(g, "$n looks at you intently for a moment.", True, ch, None, vict, act_target(act_to.vict))
        act(g, "$n looks at $N@n intently for a moment.", True, ch, None, vict, act_target(act_to.notvict))
        if not char_is_android(vict):
            _sense_alignment(g, ch, vict)
            _sense_power(g, ch, vict)
        else:
            send_to_char(g, ch, "You can't sense their powerlevel as they are a machine.\r\n")
        return

    # Scanning the entire planet.
    if str_eq_nocase(arg, "scan"):
        count = 0
        for i in each_desc(g):
            if i.connected != CON_PLAYING:
                continue
            other = nn(i.character)
            if char_is_android(other):
                continue
            if other is ch:
                continue
            if float(getCurPL(g, other)) < (getCurPL(g, ch) * 0.001) + 1:
                continue
            if planet_check(g, ch, other):
                if readIntro(ch, other) == 1:
                    send_to_char(g, ch, "@D[@Y{:d}@D] @CYou sense @c{}@C with ", count + 1, get_i_name(ch, other))
                else:
                    send_to_char(g, ch, "@D[@Y{:d}@D] @CYou sense ", count + 1)
                # How strong is the one we sense?
                line = _power_line(getCurPL(g, other), getCurPL(g, ch))
                if line is not None:
                    send_to_char(g, ch, _POWER_SCAN[line])
                # What's their alignment?
                a = char_get_alignment(other)
                if a >= 500:
                    send_to_char(g, ch, "@wYou sense an extremely pure and good ki from them.@n\n")
                elif a > 200:
                    send_to_char(g, ch, "@wYou sense a pure and good ki from them.@n\n")
                elif a > 50:
                    send_to_char(g, ch, "@wYou sense slightly pure and good ki from them.@n\n")
                elif a > -50:
                    send_to_char(g, ch, "@wYou sense a slightly mild indefinable ki from them.@n\n")
                elif a > -200:
                    send_to_char(g, ch, "@wYou sense a slightly sour and evil ki from them.@n\n")
                elif a > -500:
                    send_to_char(g, ch, "@wYou sense a sour and evil ki from them.@n\n")
                else:
                    send_to_char(g, ch, "@wYou sense an extremely evil ki from them.@n\n")
                send_to_char(g, ch, "@wLastly you sense that they are at... @C{}@n\n", sense_location(g, other))
                count += 1
        if count == 0:
            send_to_char(g, ch, "You sense that there is no one important around.@n\n")
        return

    # The person can't see the victim.
    vict = get_char_vis(g, ch, search_target(arg), find_flag.char_world)
    if vict is None:
        send_to_char(g, ch, "No one is around by that name.\r\n")
        return
    # We can't track the victim.
    if char_aff_flagged(vict, aff_flag.notrack) or char_is_android(vict):
        send_to_char(g, ch, "You can't sense them.\r\n")
        return

    if float(getCurPL(g, vict)) < (getCurPL(g, ch) * 0.001) + 1:
        if char_get_in_room(ch) == char_get_in_room(vict) and not read_sense_memory(g, ch, vict):
            send_to_char(g, ch, "Their powerlevel is too weak for you to sense properly, but you will recognise their ki signal from now on.\r\n")  # fmt: skip
            sense_memory_write(g, ch, vict)
        else:
            send_to_char(g, ch, "Their powerlevel is too weak for you to sense properly.\r\n")
        return

    master = char_get_skills_base(ch, SKILL_SENSE) == 100
    here = char_get_in_room(ch)
    there = char_get_in_room(vict)
    elsewhere: str | None = None
    if master:
        for flag, said in _SENSE_PLANETS:
            if not room_flagged(g, here, flag) and room_flagged(g, there, flag):
                elsewhere = said
                break
        else:
            if not room_planet_zenith(g, here) and room_planet_zenith(g, there):
                elsewhere = "@CZenith"
    if elsewhere is not None:
        send_to_char(g, ch, "@WSense@D: " + elsewhere + "@n\r\n")
        vict = get_char_vis(g, ch, search_target(arg), find_flag.char_world)
        if vict is not None:
            send_to_char(g, ch, "@WSense@D: @Y{}@n\r\n", sense_location(g, vict))
        return

    if char_get_skill(ch, SKILL_SENSE) < rand_number(g, 1, 101):
        tries = 10
        # Find a random direction. :)
        while True:
            dir_ = rand_number(g, 0, NUM_OF_DIRS - 1)
            if char_can_go(g, ch, dir_):
                break
            tries -= 1
            if not tries:
                break
        send_to_char(g, ch, "You sense them {} faintly from here, but are unsure....\r\n", dirs[dir_])
        improve_skill(g, ch, SKILL_SENSE, 1)
        improve_skill(g, ch, SKILL_SENSE, 1)
        improve_skill(g, ch, SKILL_SENSE, 1)
        return

    # They passed the skill check.
    dir_ = find_first_step(g, char_get_in_room(ch), char_get_in_room(vict))
    if dir_ == BFS_ERROR:
        send_to_char(g, ch, "Hmm.. something seems to be wrong.\r\n")
    elif dir_ == BFS_ALREADY_THERE:
        act(g, "You look at $N@n intently for a moment.", True, ch, None, vict, act_target(act_to.actor))
        act(g, "$n looks at you intently for a moment.", True, ch, None, vict, act_target(act_to.vict))
        act(g, "$n looks at $N intently for a moment.", True, ch, None, vict, act_target(act_to.notvict))
        if not char_is_android(vict):
            _sense_alignment(g, ch, vict)
            _sense_power(g, ch, vict)
            if not read_sense_memory(g, ch, vict):
                send_to_char(g, ch, "You will remember their ki signal from now on.\r\n")
                sense_memory_write(g, ch, vict)
        else:
            send_to_char(g, ch, "You can't sense their powerlevel as they are a machine.\r\n")
    elif dir_ == BFS_TO_FAR:
        send_to_char(g, ch, "You are too far to sense {} accurately from here.\r\n", char_hmhr(vict))
    elif dir_ == BFS_NO_PATH:
        send_to_char(g, ch, "You can't sense {} from here.\r\n", char_hmhr(vict))
    else:  # Success!
        send_to_char(g, ch, "You sense them {} from here!\r\n", dirs[dir_])
        if char_get_skills_base(ch, SKILL_SENSE) >= 75:
            send_to_char(g, ch, "@WSense@D: @Y{}@n\r\n", sense_location(g, vict))
            char_set_wait(ch, PULSE_2SEC)
            improve_skill(g, ch, SKILL_SENSE, 1)
            improve_skill(g, ch, SKILL_SENSE, 1)
            improve_skill(g, ch, SKILL_SENSE, 1)
