"""Script variables (PYTHON_PORT.md §8.9): the store of named values, each with its context (as
libs/dbat/src/dg/vars.cpp), and %variable% substitution (as dg_variables.cpp).

The two parts follow in that order."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dbat.consts import MAX_DG_VAR_LENGTH
from dbat.util.log import mud_log
from dbat.util.stringutils import compare_nocase_n

__all__ = ["Variable", "Variables", "add_var", "plain_value", "render", "replacement", "substitute"]


@dataclass(slots=True, eq=False)
class Variable:
    name: str = ""
    value: str = ""
    context: int = 0  # 0: seen from any context


def _same_name(a: str, b: str) -> bool:
    return len(a) == len(b) and compare_nocase_n(a, b, len(a)) == 0


class Variables:
    """Variables, oldest first inside, visited newest first."""

    __slots__ = ("_vars",)

    def __init__(self) -> None:
        self._vars: list[Variable] = []

    def find(self, name: str) -> Variable | None:
        """The newest variable called name, or None."""
        for v in reversed(self._vars):
            if _same_name(name, v.name):
                return v
        return None

    def find_in(self, name: str, context: int) -> Variable | None:
        """The newest called name that is seen from context: its own, or 0's."""
        for v in reversed(self._vars):
            if _same_name(name, v.name) and (v.context == 0 or v.context == context):
                return v
        return None

    def set(self, name: str, value: str, context: int) -> None:
        """Sets name to value. The newest variable of that name takes it, unless it belongs to another context than
        context; then a new variable does, as the newest."""
        v = self.find(name)
        if v is None or (v.context and v.context != context):
            v = Variable(name, "", context)
            self._vars.append(v)
        v.value = value

    def erase(self, name: str) -> bool:
        """Removes the newest variable called name; False if there is none."""
        v = self.find(name)
        if v is None:
            return False
        self._vars.remove(v)
        return True

    def erase_variable(self, v: Variable) -> None:
        """Removes this one, which find() gave."""
        for i, mine in enumerate(self._vars):
            if mine is v:
                del self._vars[i]
                return

    def empty(self) -> bool:
        return not self._vars

    def clear(self) -> None:
        self._vars.clear()

    def __iter__(self) -> Iterator[Variable]:
        """Newest first."""
        return reversed(self._vars)


if TYPE_CHECKING:
    from dbat.dg.expressions import Template, VariableRef
    from dbat.dg.triggers import owner_ptr
    from dbat.entities import Character, Object, Room
    from dbat.structs import GameWorld, Trigger, script_data


def add_var(store: Variables, name: str, value: str, id_: int) -> None:
    """Adds a variable with the name and value to the store (a trigger's, or a script's globals)."""
    if "." in name:
        mud_log("add_var() : Attempt to add illegal var: {}", name)
        return
    if len(value) > MAX_DG_VAR_LENGTH:
        mud_log("SYSERR: Script variable {} is longer than {:d} characters; cutting it there.", name, MAX_DG_VAR_LENGTH)
        value = value[:MAX_DG_VAR_LENGTH]
    store.set(name, value, id_)


# ---- the fields of any variable's text, as in %arg.car%, which work on the text and not on what it names ----------


def _until_nul(s: str) -> str:
    return s.split("\0", 1)[0]


def _trim(text: str, arg: str) -> str:
    """Without whitespace at either end."""
    return text.strip(" \t\n\v\f\r")


def _car(text: str, arg: str) -> str:
    """The first word."""
    from dbat.util.ctype import is_space

    car = _until_nul(text)
    end = next((i for i, c in enumerate(car) if is_space(c)), len(car))
    return car[:end]


def _cdr(text: str, arg: str) -> str:
    """All but the first word."""
    from dbat.util.ctype import is_space

    cdr = _until_nul(text)
    i = next((k for k, c in enumerate(cdr) if is_space(c)), len(cdr))
    cdr = cdr[i:]
    j = next((k for k, c in enumerate(cdr) if not is_space(c)), len(cdr))
    return cdr[j:]


def _charat(text: str, arg: str) -> str:
    """The character at a place, from 1."""
    from dbat.util.stringutils import parse_int

    n, at = len(_until_nul(text)), parse_int(arg)
    return "" if at > n or at < 1 else text[at - 1]


def _mudcommand(text: str, arg: str) -> str:
    """The command the text is the start of."""
    from dbat.commands.command import CMD_INFO

    start = _until_nul(text)  # as strncmp() read it
    for c in CMD_INFO:
        if c.command == "\n":
            break
        if c.command.startswith(start):
            return c.command
    return ""


def _contains(text: str, arg: str) -> str:
    from dbat.dg.registry import contains_nocase

    return "1" if contains_nocase(text, arg) else "0"


def _strlen(text: str, arg: str) -> str:
    return str(len(_until_nul(text)))


_TEXT_FIELDS: tuple[tuple[str, Callable[[str, str], str]], ...] = (
    ("strlen", _strlen),
    ("trim", _trim),
    ("contains", _contains),
    ("car", _car),
    ("cdr", _cdr),
    ("charat", _charat),
    ("mudcommand", _mudcommand),
)

# The names %send%, %echo% and the rest stand for: the command of that name for each kind of owner (a mob, an object,
# a room)
_COMMAND_NAMES = (
    ("door", ("mdoor ", "odoor ", "wdoor ")),
    ("force", ("mforce ", "oforce ", "wforce ")),
    ("load", ("mload ", "oload ", "wload ")),
    ("purge", ("mpurge ", "opurge ", "wpurge ")),
    ("teleport", ("mteleport ", "oteleport ", "wteleport ")),
    ("damage", ("mdamage ", "odamage ", "wdamage ")),
    ("send", ("msend ", "osend ", "wsend ")),
    ("echo", ("mecho ", "oecho ", "wecho ")),
    ("echoaround", ("mechoaround ", "oechoaround ", "wechoaround ")),
    ("zoneecho", ("mzoneecho ", "ozoneecho ", "wzoneecho ")),
    ("asound", ("masound ", "oasound ", "wasound ")),
    ("at", ("mat ", "oat ", "wat ")),
    ("transform", ("mtransform ", "otransform ", "wecho ")),  # there is no wtransform
    ("recho", ("mrecho ", "orecho ", "wrecho ")),
)


def _find_variable(sc: script_data | None, trig: Trigger | None, var: str) -> Variable | None:
    """The variable var: the trigger's own, or else the script's global seen from its context."""
    vd = trig.var_list.find(var) if trig is not None else None  # X.global() has no trigger
    if vd is None and sc is not None:  # some waits once came here with no script
        vd = sc.global_vars.find_in(var, sc.context)
    return vd


def _owner_room(g: GameWorld, go: owner_ptr):
    from dbat.dg.diagnostics import obj_room
    from dbat.entities import Character, Object

    if isinstance(go, Character):
        return go.in_room
    if isinstance(go, Object):
        return obj_room(go)
    return go.number


def _random_char(g: GameWorld, go: owner_ptr) -> str:
    """%random.char%: someone in the owner's room, a mob choosing only among those it sees."""
    from dbat.dg.events import Gods, is_valid_target
    from dbat.dg.uids import uid_text
    from dbat.entities import Character
    from dbat.util.rng import rand_number

    chosen: Character | None = None
    count = 0
    room = g.rooms.find(r) if (r := _owner_room(g, go)) is not None else None
    for id_ in room.people.ids() if room is not None else []:
        who = g.characters.find(id_)
        if who is None:
            continue
        if isinstance(go, Character):
            if who is go or not is_valid_target(g, who, Gods.allow) or not go.can_see(who):
                continue
        elif not is_valid_target(g, who, Gods.allow):
            continue
        if not rand_number(g, 0, count):
            chosen = who
        count += 1
    return uid_text(chosen.id) if chosen is not None else ""


def _random_dir(g: GameWorld, go: owner_ptr) -> str:
    """%random.dir%: an exit of the owner's room."""
    from dbat.consts import NUM_OF_DIRS, dirs
    from dbat.util.rng import rand_number

    r = _owner_room(g, go)
    room = g.rooms.find(r) if r is not None else None
    if room is None:
        return ""
    if not any(room.dir_option[i] is not None for i in range(NUM_OF_DIRS)):
        return ""
    while True:
        dir_ = rand_number(g, 0, NUM_OF_DIRS - 1)
        if room.dir_option[dir_] is not None:
            return dirs[dir_]


def _special(name: str, g: GameWorld, go: owner_ptr, field: str, subfield: str) -> str | None:
    """The special variables that take a field, when no variable of the name hides them: %global.<name>%,
    %people.<room vnum>%, %time.<hour|day|month|year>%, %findmob.<room vnum>(<mob vnum>)% (players have the vnum -1),
    %findobj.<room vnum>(<object vnum/id/name>)%, %random.<char|dir|number>%. None if name isn't one."""
    from dbat.dg.diagnostics import script_log
    from dbat.dg.uids import count_items, players_in_room
    from dbat.util.rng import rand_number
    from dbat.util.stringutils import parse_int, str_eq_nocase
    from dbat.vnum import raw_or_none, room_vnum

    if str_eq_nocase(name, "global"):
        void = g.rooms.find(room_vnum(0))
        thescript = void.script if void is not None else None
        if thescript is None:
            script_log(g, "Attempt to find global var. Apparently the void has no script.")
            return ""
        vd = thescript.global_vars.find(field)
        return vd.value if vd is not None else ""
    if str_eq_nocase(name, "people"):
        num = parse_int(field)
        return str(players_in_room(g, room_vnum(num)) if num > 0 else 0)
    if str_eq_nocase(name, "time"):
        t = g.time_info
        for what, value in (("hour", t.hours), ("day", t.day + 1), ("month", t.month + 1), ("year", t.year)):
            if str_eq_nocase(field, what):
                return str(value)
        return ""
    if str_eq_nocase(name, "findmob") or str_eq_nocase(name, "findobj"):
        mob = str_eq_nocase(name, "findmob")
        if not subfield:
            script_log(g, "findmob.vnum(mvnum) - illegal syntax" if mob else "findobj.vnum(ovnum) - illegal syntax")
            return "0"
        rrnum = room_vnum(parse_int(field))
        room = g.rooms.find(rrnum)
        if room is None:
            script_log(g, "findmob.vnum(ovnum): No room with vnum {:d}" if mob else
                       "findobj.vnum(ovnum): No room with vnum {:d}", rrnum)  # fmt: skip
            return "0"
        if not mob:  # item_in_list looks within containers as well
            return str(count_items(g, subfield, room.contents))
        mvnum = parse_int(subfield)
        count = 0
        for id_ in room.people.ids():
            vict = g.characters.find(id_)
            if vict is not None and raw_or_none(vict.mob_vnum()) == mvnum:  # quirk: -1 counts players
                count += 1
        return str(count)
    if str_eq_nocase(name, "random"):
        if str_eq_nocase(field, "char"):
            return _random_char(g, go)
        if str_eq_nocase(field, "dir"):
            return _random_dir(g, go)
        num = parse_int(field)
        return str(rand_number(g, 1, num) if num > 0 else 0)
    return None


def _find_by_name(g: GameWorld, go: owner_ptr, name: str) -> Character | Object | Room | None:
    """What a script owned by go finds by name: as a mob would, as an object would, or as a room would."""
    from dbat.dg import uids as F
    from dbat.entities import Character, Object

    if isinstance(go, Character):
        room = g.rooms.find(go.in_room) if go.in_room is not None else None
        for found in (
            lambda: F.get_object_in_equip(g, go, name),
            lambda: F.find_in_list(g, name, go.carrying),
            lambda: F.get_char_in_room(g, room, name) if go.in_room is not None else None,
            lambda: F.find_in_list(g, name, room.contents) if room is not None else None,
            lambda: F.find_character_anywhere(g, name),
            lambda: F.find_object_anywhere(g, name),
            lambda: F.find_room(g, name),
        ):
            what = found()
            if what is not None:
                return what
        return None
    if isinstance(go, Object):
        return F.get_char_by_obj(g, go, name) or F.get_obj_by_obj(g, go, name) or F.find_room(g, name)
    return F.get_char_by_room(g, go, name) or F.get_obj_by_room(g, go, name) or F.find_room(g, name)


def replacement(g: GameWorld, go: owner_ptr, sc: script_data | None, trig: Trigger | None, type_: int,
                     var: str, field: str, subfield: str) -> str:  # fmt: skip
    """The value of var.field(subfield); type_ is go's trigger type."""
    from dbat.dg.fields import FieldQuery, char_field, obj_field, room_field
    from dbat.entities import Character, Object
    from dbat.util.stringutils import str_eq_nocase

    if not field:
        return plain_value(g, go, sc, trig, type_, var)

    q = FieldQuery(g, go, trig, type_, field, subfield)
    vd = _find_variable(sc, trig, var)
    what: Character | Object | Room | None = None
    if vd is not None:
        what = _find_by_name(g, go, _until_nul(vd.value))
    elif str_eq_nocase(var, "self"):
        what = go
    else:
        special = next((n for n in ("global", "people", "time", "findmob", "findobj", "random")
                        if str_eq_nocase(var, n)), None)  # fmt: skip
        if special is not None:
            value = _special(special, g, go, field, subfield)
            assert value is not None
            return value

    if what is None:
        return ""  # quirk: even the fields of the text, as strlen, need the text to name something

    if vd is not None:
        for name, get in _TEXT_FIELDS:
            if str_eq_nocase(field, name):
                return get(vd.value, subfield)

    if isinstance(what, Character):
        return char_field(q, what)
    if isinstance(what, Object):
        return obj_field(q, what)
    return room_field(q, what)


def plain_value(g: GameWorld, go: owner_ptr, sc: script_data | None, trig: Trigger | None, type_: int,
                   var: str) -> str:  # fmt: skip
    """The value of a variable named var that has no field, as the script sc, of trigger type type_, sees it."""
    from dbat.consts import ROOM_ID_BASE
    from dbat.dg.uids import uid_text
    from dbat.entities.game_world import game_now
    from dbat.util.stringutils import str_eq_nocase

    vd = _find_variable(sc, trig, var)
    if vd is not None:
        return vd.value
    if str_eq_nocase(var, "self"):  # the owner's own, even for X.global(self)
        return uid_text(go.uid)
    if str_eq_nocase(var, "global"):  # so "remote varname %global%" will work
        return str(ROOM_ID_BASE)
    if str_eq_nocase(var, "ctime"):
        return str(game_now(g))
    for name, per_kind in _COMMAND_NAMES:
        if str_eq_nocase(var, name):
            return per_kind[type_]
    return ""


def _look_up(g: GameWorld, r: VariableRef, go: owner_ptr, sc: script_data | None, trig: Trigger | None) -> str:
    """The value of the variable r names, looking up a chain (%x.y.z%) a link at a time (see dbat.dg.expressions)."""
    from dbat.dg.language import evaluate_command
    from dbat.dg.triggers import owner_type

    var, field = r.name, r.field
    for link in r.chain:
        value = replacement(g, go, sc, trig, owner_type(go), var, field, link.subfield_so_far)
        if not value:
            continue
        assert trig is not None
        evaluate_command(g, go, sc, trig, "eval tmpvr " + value)  # quirk: the value is worked out as an expression
        var = "tmpvr"
        field = link.next_field
    # Now also lets subfields have variables parsed inside of them, so that %actor.gold(%actor.gold%)% will double
    # the actor's gold every time it's called. - Jamie Nelson 31st Oct 2003
    subfield = render(g, r.subfield, go, sc, trig)
    return replacement(g, go, sc, trig, owner_type(go), var, field, subfield)


def render(g: GameWorld, t: Template, go: owner_ptr, sc: script_data | None, trig: Trigger | None) -> str:
    """t with its variables' values, up to the length of a command line: once that is full, nothing more is looked
    up."""
    from dbat.consts import MAX_INPUT_LENGTH

    max_len = MAX_INPUT_LENGTH - 1
    out = ""
    for piece in t.pieces:
        if len(out) >= max_len:
            break
        if isinstance(piece, str):
            out += piece[: max_len - len(out)]
        else:
            out += _look_up(g, piece, go, sc, trig)
    return out[:max_len]


def substitute(g: GameWorld, go: owner_ptr, sc: script_data | None, trig: Trigger | None, text: str) -> str:
    """text with its variables' values, compiled and substituted as a command line is."""
    from dbat.dg.expressions import compile_template

    return render(g, compile_template(text), go, sc, trig)
