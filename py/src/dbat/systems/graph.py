"""Graph searches, as libs/dbat/src/systems/graph.cpp: so far find_first_step(), the first step of the shortest way
between two rooms. (The commands that use it, track and sradar, are ported with theirs.)"""

from __future__ import annotations

from collections import deque

from dbat.consts import BFS_ALREADY_THERE, BFS_ERROR, BFS_NO_PATH, NUM_OF_DIRS, exit_flag, room_flag
from dbat.entities.room_utils import room_exit_flagged, room_flagged, room_get_dir_option, room_of, room_set_flag
from dbat.structs import GameWorld, room_vnum
from dbat.util.log import mud_log
from dbat.vnum import raw_or_none

__all__ = ["find_first_step"]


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
