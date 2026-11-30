"""The world audit, as libs/dbat/src/entities/world_audit.cpp: whether every reference between the game's entities
holds both ways, and the counts agree. The test drivers run it after each case; each problem is reported (up to 50),
and the number of them returned."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import CON_PLAYING, NUM_OF_DIRS, NUM_WEARS, POS_STANDING
from dbat.entities import Character, Object
from dbat.entities import accessors as acc
from dbat.entities.accessors import char_by_id, obj_by_id
from dbat.entities.character_utils import char_get_carried_by, char_get_carrying, char_get_name, char_is_npc
from dbat.entities.objects import obj_get_vnum
from dbat.registry import id_list
from dbat.structs import GameWorld, descriptor_data
from dbat.util.formatting import Formattable, str_format
from dbat.vnum import raw_or_none, room_vnum

__all__ = ["world_audit"]

MAX_REPORTED = 50


class _audit:
    __slots__ = ("characters", "g", "objects", "problems", "report")

    def __init__(self, g: GameWorld, report: Callable[[str], None]) -> None:
        self.g = g
        self.report = report
        self.problems = 0
        self.characters: set[int] = set()  # id() of each, as the C++ keeps their pointers
        self.objects: set[int] = set()

    def problem(self, fmt: str, *args: Formattable) -> None:
        """Reports one problem, up to MAX_REPORTED of them."""
        if self.problems >= MAX_REPORTED:  # counted, but not worth formatting
            self.problems += 1
            return
        self.problems += 1
        text = str_format(fmt, *args) if args else fmt
        self.report(text.split("\0", 1)[0])  # as the C string it was reported as

    def has_char(self, ch: Character | None) -> bool:
        return ch is not None and id(ch) in self.characters

    def has_obj(self, obj: Object | None) -> bool:
        return obj is not None and id(obj) in self.objects


def _valid_room(g: GameWorld, room: room_vnum | None) -> bool:
    return room is not None and g.rooms.find(room) is not None


def _audit_rooms(g: GameWorld, a: _audit) -> None:
    for vnum, room in g.rooms.visit():
        for dir_ in range(NUM_OF_DIRS):
            exit_ = room.dir_option[dir_]
            if exit_ is not None and exit_.to_room is not None and not _valid_room(g, exit_.to_room):
                a.problem("room {:d}: exit {:d} leads to room {:d}, which doesn't exist", vnum.value, dir_,
                          raw_or_none(exit_.to_room))  # fmt: skip

        missing = False
        if room.people.has_duplicates():
            a.problem("room {:d}: someone is listed here twice", vnum.value)
        for id_ in room.people.ids():
            ch = char_by_id(g, id_)
            if ch is None:
                missing = True
            elif ch.in_room != vnum:
                a.problem("room {:d}: {} is listed here, but says room {:d}", vnum.value, char_get_name(ch),
                          raw_or_none(ch.in_room))  # fmt: skip
        if missing:
            a.problem("room {:d}: a person here isn't in the game", vnum.value)

        missing = False
        if room.contents.has_duplicates():
            a.problem("room {:d}: an object is listed here twice", vnum.value)
        for id_ in room.contents.ids():
            obj = obj_by_id(g, id_)
            if obj is None:
                missing = True
            elif obj.in_room != vnum:
                a.problem("room {:d}: object {:d} is listed here, but says room {:d}", vnum.value,
                          raw_or_none(obj_get_vnum(g, obj)), raw_or_none(obj.in_room))  # fmt: skip
        if missing:
            a.problem("room {:d}: an object here isn't in the game", vnum.value)


type _get = Callable[[GameWorld, Character], Character | None]

# Pairs that always point at each other: if I'm grappling you, you're grappled by me.
_PAIRS: tuple[tuple[str, str, str, _get, _get], ...] = (
    ("grappling_uid", "grappling", "grappled", acc.char_get_grappling, acc.char_get_grappled),
    ("grappled_uid", "grappled", "grappling", acc.char_get_grappled, acc.char_get_grappling),
    ("drag_uid", "drag", "dragged", acc.char_get_drag, acc.char_get_dragged),
    ("dragged_uid", "dragged", "drag", acc.char_get_dragged, acc.char_get_drag),
    ("absorbing_uid", "absorbing", "absorbby", acc.char_get_absorbing, acc.char_get_absorbby),
    ("absorbby_uid", "absorbby", "absorbing", acc.char_get_absorbby, acc.char_get_absorbing),
    ("defender_uid", "defender", "defending", acc.char_get_defender, acc.char_get_defending),
    ("defending_uid", "defending", "defender", acc.char_get_defending, acc.char_get_defender),
    ("blocks_uid", "blocks", "blocked", acc.char_get_blocks, acc.char_get_blocked),
    ("blocked_uid", "blocked", "blocks", acc.char_get_blocked, acc.char_get_blocks),
)


def _pair(g: GameWorld, a: _audit, ch: Character, name: str, uid: int, mine: str, theirs: str, get_mine: _get,
          get_theirs: _get) -> None:  # fmt: skip
    if uid:
        partner = get_mine(g, ch)
        if partner is None or not a.has_char(partner):
            a.problem("{}: {} someone who isn't in the game", name, mine)
        elif get_theirs(g, partner) is not ch:
            a.problem("{}: {} {}, whose {} says otherwise", name, mine, char_get_name(partner), theirs)


def _audit_character_links(g: GameWorld, a: _audit, ch: Character) -> None:
    name = char_get_name(ch)
    ps = ch.player_specials
    for field, mine, theirs, get_mine, get_theirs in _PAIRS:
        _pair(g, a, ch, name, getattr(ch, field), mine, theirs, get_mine, get_theirs)
    _pair(g, a, ch, name, ps.carrying_uid if ps is not None else 0, "carrying", "carried_by", char_get_carrying,
          char_get_carried_by)  # fmt: skip
    _pair(g, a, ch, name, ps.carried_by_uid if ps is not None else 0, "carried_by", "carrying", char_get_carried_by,
          char_get_carrying)  # fmt: skip

    # a mind link can be one-way, and a poisoner can poison many
    if ch.mindlink_uid and not a.has_char(acc.char_get_mindlink(g, ch)):
        a.problem("{}: mind-linked to someone who isn't in the game", name)
    if ch.poisonby_uid and not a.has_char(acc.char_get_poisonby(g, ch)):
        a.problem("{}: poisoned by someone who isn't in the game", name)
    if ch.master_uid and not a.has_char(acc.char_get_master(g, ch)):
        a.problem("{}: follows someone who isn't in the game", name)
    if ch.fighting_uid and not a.has_char(acc.char_get_fighting(g, ch)):
        a.problem("{}: fighting someone who isn't in the game", name)

    if ch.sits_uid:
        seat = acc.char_get_sits(g, ch)
        if seat is None or not a.has_obj(seat):
            a.problem("{}: sits on an object that isn't in the game", name)
        elif acc.obj_get_sitting(g, seat) is not ch:
            a.problem("{}: sits on object {:d}, which says otherwise", name, raw_or_none(seat.item_number))


def _audit_character_values(g: GameWorld, a: _audit, ch: Character) -> None:
    from dbat.entities.accessors import char_get_bank_gold

    name = char_get_name(ch)
    if ch.position < 0 or ch.position > POS_STANDING:
        a.problem("{}: position {:d} doesn't exist", name, ch.position)
    if ch.gold < 0:
        a.problem("{}: has negative gold", name)
    if char_get_bank_gold(ch) < 0:
        a.problem("{}: has negative gold in the bank", name)
    if ch.exp < 0:
        a.problem("{}: has negative experience", name)

    weight = items = 0
    for id_ in ch.carrying.ids():
        obj = obj_by_id(g, id_)
        if obj is not None:
            weight += obj.weight
            items += 1
    if items != ch.carry_items:
        a.problem("{}: carries {:d} items, but counts {:d}", name, items, ch.carry_items)
    if weight != ch.carry_weight:
        a.problem("{}: carries a weight of {:d}, but counts {:d}", name, weight, ch.carry_weight)


def _audit_character(g: GameWorld, a: _audit, ch: Character) -> None:
    from dbat.entities.room_utils import room_of

    name = char_get_name(ch)
    room = ch.in_room
    if room is not None and not _valid_room(g, room):
        a.problem("{}: in room index {:d}, which doesn't exist", name, raw_or_none(room))
    elif room is not None:
        r = room_of(g, room)
        assert r is not None
        if not r.people.contains(ch.id):
            a.problem("{}: says room {:d}, but isn't listed there", name, raw_or_none(room))

    missing = False
    if ch.carrying.has_duplicates():
        a.problem("{}: carries an object twice", name)
    for id_ in ch.carrying.ids():
        obj = obj_by_id(g, id_)
        if obj is None:
            missing = True
        elif obj.carried_by is not ch:
            a.problem("{}: carries object {:d}, which doesn't say so", name, raw_or_none(obj_get_vnum(g, obj)))
    if missing:
        a.problem("{}: carries an object that isn't in the game", name)

    for slot in range(NUM_WEARS):
        obj = ch.equipment[slot]
        if obj is None:
            continue
        if not a.has_obj(obj):
            a.problem("{}: wears an object that isn't in the game", name)
        elif obj.worn_by is not ch or obj.worn_on != slot:
            a.problem("{}: wears object {:d} in slot {:d}, which doesn't say so", name,
                      raw_or_none(obj_get_vnum(g, obj)), slot)  # fmt: skip

    other = acc.char_get_fighting(g, ch)
    if other is not None and not a.has_char(other):
        a.problem("{}: is fighting someone who isn't in the game", name)
    other = acc.char_get_master(g, ch)
    if other is not None and not a.has_char(other):
        a.problem("{}: follows someone who isn't in the game", name)
    _audit_character_links(g, a, ch)
    _audit_character_values(g, a, ch)
    if ch.followers.has_duplicates():
        a.problem("{}: lists a follower twice", name)
    for id_ in ch.followers.ids():
        f = char_by_id(g, id_)
        if f is None:
            a.problem("{}: is followed by someone who isn't in the game", name)
        elif acc.char_get_master(g, f) is not ch:
            a.problem("{}: lists {} as a follower, who says otherwise", name, char_get_name(f))


def _list_has_object(list_: id_list, obj: Object) -> bool:
    return list_.contains(obj.id)


def _audit_object_is_listed(g: GameWorld, a: _audit, obj: Object) -> None:
    """The other direction from the room and character checks: an object must be listed where it says it is."""
    from dbat.entities.room_utils import room_of

    vnum = raw_or_none(obj_get_vnum(g, obj))  # for the messages
    room = obj.in_room
    owner, wearer, outer = obj.carried_by, obj.worn_by, obj.in_obj
    if room is not None and _valid_room(g, room):
        r = room_of(g, room)
        assert r is not None
        if not _list_has_object(r.contents, obj):
            a.problem("object {:d}: says room {:d}, but isn't listed there", vnum, raw_or_none(room))
    if owner is not None and a.has_char(owner) and not _list_has_object(owner.carrying, obj):
        a.problem("object {:d}: says {} carries it, but isn't in the inventory", vnum, char_get_name(owner))
    if (
        wearer is not None
        and a.has_char(wearer)
        and (obj.worn_on < 0 or obj.worn_on >= NUM_WEARS or wearer.equipment[obj.worn_on] is not obj)
    ):
        a.problem("object {:d}: says {} wears it, but isn't in that slot", vnum, char_get_name(wearer))
    if outer is not None and a.has_obj(outer) and not _list_has_object(outer.contains, obj):
        a.problem("object {:d}: says it's inside object {:d}, but isn't listed there", vnum,
                  raw_or_none(obj_get_vnum(g, outer)))  # fmt: skip


def _audit_object(g: GameWorld, a: _audit, obj: Object) -> None:
    vnum = raw_or_none(obj_get_vnum(g, obj))  # for the messages: -1 for one with no prototype
    places = ((obj.in_room is not None) + (obj.carried_by is not None) + (obj.worn_by is not None)
              + (obj.in_obj is not None))  # fmt: skip
    if places > 1:
        a.problem("object {:d}: is in {:d} places at once", vnum, places)
    if obj.in_room is not None and not _valid_room(g, obj.in_room):
        a.problem("object {:d}: in room index {:d}, which doesn't exist", vnum, raw_or_none(obj.in_room))
    if obj.carried_by is not None and not a.has_char(obj.carried_by):
        a.problem("object {:d}: carried by someone who isn't in the game", vnum)
    if obj.worn_by is not None and not a.has_char(obj.worn_by):
        a.problem("object {:d}: worn by someone who isn't in the game", vnum)
    if obj.in_obj is not None and not a.has_obj(obj.in_obj):
        a.problem("object {:d}: inside an object that isn't in the game", vnum)

    _audit_object_is_listed(g, a, obj)

    if obj.sitting_uid:
        sitter = acc.obj_get_sitting(g, obj)
        if sitter is None or not a.has_char(sitter):
            a.problem("object {:d}: sat on by someone who isn't in the game", vnum)
        elif acc.char_get_sits(g, sitter) is not obj:
            a.problem("object {:d}: sat on by {}, who says otherwise", vnum, char_get_name(sitter))
    if obj.user_uid and not a.has_char(acc.obj_get_user(g, obj)):
        a.problem("object {:d}: used by someone who isn't in the game", vnum)
    if obj.target_uid and not a.has_char(acc.obj_get_target(g, obj)):
        a.problem("object {:d}: targets someone who isn't in the game", vnum)
    if obj.posted_to_uid and not a.has_obj(acc.obj_get_posted_to(g, obj)):
        a.problem("object {:d}: posted to an object that isn't in the game", vnum)
    if obj.fellow_wall_uid and not a.has_obj(acc.obj_get_fellow_wall(g, obj)):
        a.problem("object {:d}: joined to a wall that isn't in the game", vnum)

    missing = False
    if obj.contains.has_duplicates():
        a.problem("object {:d}: contains an object twice", vnum)
    for id_ in obj.contains.ids():
        inner = obj_by_id(g, id_)
        if inner is None:
            missing = True
        elif inner.in_obj is not obj:
            a.problem("object {:d}: contains object {:d}, which doesn't say so", vnum,
                      raw_or_none(obj_get_vnum(g, inner)))  # fmt: skip
    if missing:
        a.problem("object {:d}: contains an object that isn't in the game", vnum)


def _is_open(g: GameWorld, d: descriptor_data) -> bool:
    """Is d an open connection?"""
    return any(other is d for _, other in g.descriptors.visit())


def _audit_connections(g: GameWorld, a: _audit) -> None:
    for _, d in g.descriptors.visit():
        if d.snooping is not None and not _is_open(g, d.snooping):
            a.problem("a connection is snooping one that has closed")
        elif d.snooping is not None and d.snooping.snoop_by is not d:
            a.problem("a connection is snooping one that says otherwise")
        if d.snoop_by is not None and not _is_open(g, d.snoop_by):
            a.problem("a connection is snooped on by one that has closed")


def _audit_index_counts(g: GameWorld, a: _audit) -> None:
    """The index counts how many of each thing exist, and zone resets and limits go by it."""
    vnums = sorted(obj.item_number.value for _, obj in g.objects.visit() if obj.item_number is not None)
    i = 0
    for r, index in g.object_prototypes.visit():
        found = 0
        while i < len(vnums) and vnums[i] < r.value:
            a.problem("object: prototype {:d} doesn't exist", vnums[i])
            i += 1
        while i < len(vnums) and vnums[i] == r.value:
            found += 1
            i += 1
        if found != index.number:
            a.problem("object {:d}: {:d} exist, but the index counts {:d}", r.value, found, index.number)
    while i < len(vnums):
        a.problem("object: prototype {:d} doesn't exist", vnums[i])
        i += 1

    mobs = sorted(ch.nr.value for _, ch in g.characters.visit() if char_is_npc(ch) and ch.nr is not None)
    i = 0
    for r, mindex in g.mob_prototypes.visit():
        found = 0
        while i < len(mobs) and mobs[i] < r.value:
            a.problem("mob: prototype {:d} doesn't exist", mobs[i])
            i += 1
        while i < len(mobs) and mobs[i] == r.value:
            found += 1
            i += 1
        if found != mindex.number:
            a.problem("mob {:d}: {:d} exist, but the index counts {:d}", r.value, found, mindex.number)
    while i < len(mobs):
        a.problem("mob: prototype {:d} doesn't exist", mobs[i])
        i += 1


def _held_by_a_connection(g: GameWorld, ch: Character) -> bool:
    return any(d.character is ch or d.original is ch for _, d in g.descriptors.visit())


def world_audit(g: GameWorld, report: Callable[[str], None]) -> int:
    a = _audit(g, report)
    a.characters = {id(ch) for _, ch in g.characters.visit()}
    a.objects = {id(obj) for _, obj in g.objects.visit()}
    _audit_rooms(g, a)
    # Loops over entities find each one again by the id it is registered under
    for id_, ch in g.characters.visit():
        _audit_character(g, a, ch)
        if ch.id != id_:
            a.problem("{}: registered as id {:d}, but says id {:d}", char_get_name(ch), id_, ch.id)
    for id_, obj in g.objects.visit():
        _audit_object(g, a, obj)
        if obj.id != id_:
            a.problem("{}: registered as id {:d}, but says id {:d}", obj.short_description, id_, obj.id)

    stray = False
    for id_, ch in g.combat_list.visit():
        if not a.has_char(ch):
            stray = True
        elif ch.id != id_:
            a.problem("{}: in the combat list as id {:d}, but says id {:d}", char_get_name(ch), id_, ch.id)
        elif acc.char_get_fighting(g, ch) is None:
            a.problem("{}: is in the combat list, but isn't fighting", char_get_name(ch))
    if stray:
        a.problem("the combat list holds someone who isn't in the game")

    stray = False
    for _, ch in g.affect_list.visit():
        # someone who has just quit stays attached to their connection, affects and all, at the menu
        if not a.has_char(ch) and not _held_by_a_connection(g, ch):
            stray = True
    if stray:
        a.problem("the affect list holds someone who isn't in the game")

    for _, d in g.descriptors.visit():
        if d.character is not None and d.connected == CON_PLAYING and not a.has_char(d.character):
            a.problem("a connection is playing a character who isn't in the game")

    _audit_connections(g, a)
    _audit_index_counts(g, a)
    return a.problems
