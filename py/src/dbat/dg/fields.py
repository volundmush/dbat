"""The fields a script reads off a character, object or room, as in %actor.gold% or %self.room%, as
libs/dbat/src/dg/fields_char.cpp, fields_obj.cpp and fields_room.cpp (see fields.hpp).

Each kind of entity has a table of its field names, each with the function that works the field out. A field given an
argument in brackets, as in %actor.gold(10)%, may change the entity as well. A field not in the table is looked for
among the entity's global variables, and failing that it gives nothing and is logged. A field's function gives None
when the field turns out not to be one after all (a few take an argument that makes them so).

The fields that reach the game's own rules (experience, health, ki and stamina, skills by name) raise until those come
with the commands (P5).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    DOWN,
    DRUNK,
    EAST,
    HUNGER,
    INDIR,
    ITEM_CONTAINER,
    MOB_TRIGGER,
    NORTH,
    NORTHEAST,
    NORTHWEST,
    NUM_WEARS,
    OUTDIR,
    POS_SLEEPING,
    POS_STANDING,
    ROOM_ID_BASE,
    SEX_MALE,
    SOUTH,
    SOUTHEAST,
    SOUTHWEST,
    THIRST,
    UP,
    VAL_ALL_HEALTH,
    WEST,
    aff_flag,
    extra_flag,
    genders,
    item_types,
    pc_class_types,
    pc_race_types,
    player_flag,
    position_types,
    pref_flag,
    room_flag,
    sector_types,
    size_names,
    skill_kind,
)
from dbat.dg.dg_db_scripts import owner_ptr
from dbat.dg.dg_find import find_eq_pos_script, get_object_in_equip, item_in_list, uid_text
from dbat.dg.dg_scripts import trig_get_vnum
from dbat.dg.errors import obj_room, script_log
from dbat.entities.accessors import (
    char_by_id,
    char_get_conditions,
    char_get_drag,
    char_get_fighting,
    char_get_master,
    char_get_practice_points,
    char_set_conditions,
    char_set_practice_points,
    obj_by_id,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_can_see,
    char_get_level,
    char_get_mob_vnum,
    char_get_name,
    char_get_skill,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    char_set_skills_base,
    decCurHealth,
    decCurKI,
    decCurST,
    getCurKI,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxKI,
    getMaxST,
    incCurHealth,
    incCurKI,
    incCurST,
)
from dbat.entities.relocate import obj_weight_changed
from dbat.flag_set import flag_by_name, flag_mask_names, flag_names, flag_set
from dbat.io.reader import c_atoll
from dbat.name_table import type_name
from dbat.net.messages import send_to_room
from dbat.structs import GameWorld, char_data, obj_data, room_data, trig_data
from dbat.systems.class_ import level_exp
from dbat.systems.fight import update_pos
from dbat.systems.races import get_size
from dbat.systems.spell_parser import find_skill_num
from dbat.util.args import skip_spaces, take_quoted
from dbat.util.formatting import str_format
from dbat.util.stringutils import compare_nocase_n, is_number, parse_int, search_block, str_eq_nocase
from dbat.vnum import raw_or_none, room_vnum

__all__ = ["char_field", "field_query", "obj_field", "room_field"]


@dataclass(slots=True)
class field_query:
    """One field being read: who asks, the field's name, and its argument in brackets ("" if none)."""

    g: GameWorld
    go: owner_ptr  # whose script reads it
    trig: trig_data | None
    type: int  # go's trigger type, for the logs
    field: str
    subfield: str

    def has_arg(self) -> bool:
        return bool(self.subfield)


def _number(n: int) -> str:
    return str_format("{:d}", n)


def _yes_no(b: bool) -> str:
    return "1" if b else "0"


# ---- characters --------------------------------------------------------------------------------------------------


def _ability(q: field_query, c: char_data, name: str) -> str:
    """One of the six abilities, raised or lowered by the argument and kept between 3 and 100."""
    a = c.aff_abils
    if q.has_arg():
        setattr(a, name, getattr(a, name) + parse_int(q.subfield))
        if getattr(a, name) > 100:
            setattr(a, name, 100)
        if getattr(a, name) < 3:
            setattr(a, name, 3)
    return _number(getattr(a, name))


def _condition(q: field_query, c: char_data, which: int) -> str:
    """Hunger, thirst or drunkenness, which the argument sets, between -1 and 24."""
    if q.has_arg():
        char_set_conditions(q.g, c, which, max(-1, min(parse_int(q.subfield), 24)))
    return _number(char_get_conditions(q.g, c, which))


def _named_flag[E](q: field_query, family: type[E], flagged: Callable[[E], bool]) -> str:
    """Whether c has the flag of the family the argument names; "0" without an argument."""
    if not q.has_arg():
        return "0"
    flag = flag_by_name(family, q.subfield)  # type: ignore[type-var]
    return _yes_no(flag is not None and flagged(flag))  # type: ignore[arg-type]


def _player_flag_field(q: field_query, c: char_data, flag: player_flag) -> str:
    """A player flag, which an argument of "on" or "off" sets."""
    if str_eq_nocase(q.subfield, "on"):
        char_plr_set(c, flag, True)
    elif str_eq_nocase(q.subfield, "off"):
        char_plr_set(c, flag, False)
    return _yes_no(char_plr_flagged(c, flag))


def _uid_or_none(c: char_data | None) -> str:
    return uid_text(c.id) if c is not None else ""


def _points(q: field_query, c: char_data, inc: Callable[[GameWorld, char_data, int, bool], int],
            dec: Callable[[GameWorld, char_data, int, int], int]) -> None:  # fmt: skip
    """Raising (or, for nothing or less, lowering) health, ki or stamina by the argument."""
    if q.has_arg():
        addition = c_atoll(q.subfield)
        if addition > 0:
            inc(q.g, c, addition, True)
        else:
            dec(q.g, c, addition, 0)


def _char_has_item(g: GameWorld, item: str, ch: char_data) -> bool:
    """Whether ch has item, worn or carried, by UID, vnum or name, looking in containers too."""
    if get_object_in_equip(g, ch, item) is not None:
        return True
    return item_in_list(g, item, ch.carrying) != 0


def _eq(q: field_query, c: char_data) -> str:
    if not q.has_arg():
        return ""
    if q.subfield[0] == "*":  # whether anything is worn
        return "1" if any(e is not None for e in c.equipment[:NUM_WEARS]) else ""
    pos = find_eq_pos_script(q.subfield)
    if pos < 0 or c.equipment[pos] is None:
        return ""
    eq = c.equipment[pos]
    assert eq is not None
    return uid_text(eq.id)


def _inventory(q: field_query, c: char_data) -> str:
    if not q.has_arg():  # the newest thing carried
        return uid_text(c.carrying.newest()) if c.carrying else ""
    for id_ in c.carrying.ids():
        obj = obj_by_id(q.g, id_)
        if obj is not None and raw_or_none(obj.item_number) == parse_int(q.subfield):  # quirk: -1 matches unique ones
            return uid_text(obj.id)
    return ""


def _pos(q: field_query, c: char_data) -> str:
    if q.has_arg():  # sleeping, resting, sitting, fighting or standing, or the start of one
        for i in range(POS_SLEEPING, POS_STANDING + 1):
            if not compare_nocase_n(q.subfield, position_types[i], len(q.subfield)):
                c.position = i
                break
    return str_format("{}", position_types[c.position])


def _prac(q: field_query, c: char_data) -> str:
    if char_is_npc(c) and c.in_room is not None:
        send_to_room(q.g, c.in_room, "Error!: Report this trigger error to the coding authorities!\r\n")
    if q.has_arg():
        points = char_get_practice_points(q.g, c) + parse_int(q.subfield)
        if points >= 0:  # quirk: read again, as the MAX macro did, which an NPC logs a second time
            points = char_get_practice_points(q.g, c) + parse_int(q.subfield)
        char_set_practice_points(q.g, c, max(0, points))
    return _number(char_get_practice_points(q.g, c))


def _size(q: field_query, c: char_data) -> str:
    if q.has_arg():
        ns = search_block(q.subfield, size_names, False)
        if ns > -1:
            c.size = ns
    return type_name(size_names, get_size(c))


def _skillset(q: field_query, c: char_data) -> str:
    """skillset("<skill name>" <amount>): a field, which gives nothing."""
    if not char_is_npc(c) and q.has_arg():
        skillname, rest = take_quoted(q.subfield)
        rest = skip_spaces(rest)
        if rest and is_number(rest):
            skillnum = find_skill_num(q.g, skillname, flag_set(skill_kind, [skill_kind.skill]))
            if skillnum > 0:
                char_set_skills_base(c, skillnum, max(0, min(100, parse_int(rest))))
    return ""


def _skill_percent(g: GameWorld, ch: char_data, skill: str) -> str:
    """What a skill is at, by name."""
    skillnum = find_skill_num(g, skill, flag_set(skill_kind, [skill_kind.skill]))
    if skillnum <= 0:
        return "unknown skill"
    return _number(char_get_skill(ch, skillnum))


def _vnum_char(q: field_query, c: char_data) -> str:
    if q.has_arg():
        return _number(int(raw_or_none(char_get_mob_vnum(q.g, c)) == parse_int(q.subfield)) if char_is_npc(c) else -1)
    # -1 for a player, which is deprecated: %actor.is_pc% says so --Welcor 09/03
    return _number(raw_or_none(char_get_mob_vnum(q.g, c))) if char_is_npc(c) else "-1"


def _global_char(q: field_query, c: char_data) -> str:
    """A global variable of a mob, by name. quirk: the owner's command names, as %send%, are a mob's whatever the
    owner is."""
    from dbat.dg.dg_variables import plain_variable

    if not char_is_npc(c) or c.script is None:
        return ""
    return plain_variable(q.g, q.go, c.script, None, MOB_TRIGGER, q.subfield)


def _carrying(q: field_query, c: char_data) -> bool:
    ps = c.player_specials
    return ps is not None and bool(ps.carrying_uid) and char_by_id(q.g, ps.carrying_uid) is not None


def _canbeseen(q: field_query, c: char_data) -> str:
    self_ = q.go if isinstance(q.go, char_data) else None
    return _yes_no(not (q.type == MOB_TRIGGER and self_ is not None and not char_can_see(q.g, self_, c)))


def _next_in_room(q: field_query, c: char_data) -> str:
    room = q.g.rooms.find(c.in_room) if c.in_room is not None else None
    nxt = room.people.after(c.id) if room is not None else 0
    return _uid_or_none(char_by_id(q.g, nxt) if nxt else None)


def _pronoun(c: char_data, he: str, she: str, it: str) -> str:
    return (he if c.sex == SEX_MALE else she) if c.sex else it


def _plus(q: field_query, get: Callable[[], int], set_: Callable[[int], None]) -> None:
    if q.has_arg():
        set_(get() + parse_int(q.subfield))


def _zenni(q: field_query, c: char_data) -> str:
    _plus(q, lambda: c.gold, lambda v: setattr(c, "gold", v))
    return _number(c.gold)


def _bank(q: field_query, c: char_data) -> str:
    _plus(q, lambda: c.bank_gold, lambda v: setattr(c, "bank_gold", v))
    return _number(c.gold)  # quirk: what's on hand, not in the bank


def _align(q: field_query, c: char_data) -> str:
    if q.has_arg():
        c.alignment = max(-1000, min(parse_int(q.subfield), 1000))
    return _number(c.alignment)


def _rpp(q: field_query, c: char_data) -> str:
    _plus(q, lambda: c.rp, lambda v: setattr(c, "rp", v))
    return _number(c.rp)


def _hitp(q: field_query, c: char_data) -> str:
    _points(q, c, incCurHealth, decCurHealth)
    if q.has_arg():
        update_pos(q.g, c)
    return _number(getCurPL(q.g, c))


def _mana(q: field_query, c: char_data) -> str:
    _points(q, c, incCurKI, decCurKI)
    return _number(getCurKI(q.g, c))


def _move(q: field_query, c: char_data) -> str:
    _points(q, c, incCurST, decCurST)
    return _number(getCurST(q.g, c))


def _exp(q: field_query, c: char_data) -> str:
    if q.has_arg():
        from dbat.io.reader import c_atoll
        from dbat.systems.local_limits import gain_exp

        gain_exp(q.g, c, min(c_atoll(q.subfield), 2100000000))
    return _number(c.exp)


def _deathtime(q: field_query, c: char_data) -> str:
    from dbat.entities.accessors import char_get_deathtime

    return _number(char_get_deathtime(c))


type _char_get = Callable[[field_query, char_data], str | None]

_CHAR_FIELDS: tuple[tuple[str, _char_get], ...] = (
    ("aaaaa", lambda q, c: "0"),
    ("affect", lambda q, c: _named_flag(q, aff_flag, lambda f: char_aff_flagged(c, f))),
    ("alias", lambda q, c: c.name),
    ("align", _align),
    ("bank", _bank),
    ("canbeseen", _canbeseen),
    ("carry", lambda q, c: _yes_no(not char_is_npc(c) and _carrying(q, c))),
    ("cha", lambda q, c: _ability(q, c, "cha")),
    ("clan", lambda q, c: "0"),
    ("class", lambda q, c: "blank" if char_is_npc(c) else pc_class_types[c.chclass]),
    ("con", lambda q, c: _ability(q, c, "con")),
    ("dead", lambda q, c: _yes_no(char_aff_flagged(c, aff_flag.spirit))),
    ("death", _deathtime),
    ("dex", lambda q, c: _ability(q, c, "dex")),
    ("drag", lambda q, c: _yes_no(not char_is_npc(c) and char_get_drag(q.g, c) is not None)),
    ("drunk", lambda q, c: _condition(q, c, DRUNK)),
    ("eq", _eq),
    ("exp", _exp),
    ("fighting", lambda q, c: _uid_or_none(char_get_fighting(q.g, c))),
    ("flying", lambda q, c: _yes_no(char_aff_flagged(c, aff_flag.flying))),
    ("follower", lambda q, c: uid_text(c.followers.newest()) if c.followers else ""),
    ("global", _global_char),
    ("gold", _zenni),
    ("has_item", lambda q, c: _number(int(_char_has_item(q.g, q.subfield, c))) if q.has_arg() else ""),
    ("heshe", lambda q, c: _pronoun(c, "he", "she", "it")),
    ("himher", lambda q, c: _pronoun(c, "him", "her", "it")),
    ("hisher", lambda q, c: _pronoun(c, "his", "her", "its")),
    ("hitp", _hitp),
    ("hunger", lambda q, c: _condition(q, c, HUNGER)),
    ("id", lambda q, c: _number(c.id)),
    ("int", lambda q, c: _ability(q, c, "intel")),
    ("inventory", _inventory),
    ("is_killer", lambda q, c: _player_flag_field(q, c, player_flag.killer)),
    ("is_pc", lambda q, c: _yes_no(not char_is_npc(c))),
    ("is_thief", lambda q, c: _player_flag_field(q, c, player_flag.thief)),
    ("level", lambda q, c: _number(char_get_level(c))),
    ("mana", _mana),
    ("master", lambda q, c: _uid_or_none(char_get_master(q.g, c))),
    # the maxima can't be changed by a script: an argument does nothing
    ("maxhitp", lambda q, c: _number(getEffMaxPL(q.g, c))),
    ("maxmana", lambda q, c: _number(getMaxKI(q.g, c))),
    ("maxmove", lambda q, c: _number(getMaxST(q.g, c))),
    ("move", _move),
    ("name", lambda q, c: char_get_name(c)),
    ("next_in_room", _next_in_room),
    ("plr", lambda q, c: _named_flag(q, player_flag, lambda f: char_plr_flagged(c, f))),
    ("pos", _pos),
    ("prac", _prac),
    ("pref", lambda q, c: _named_flag(q, pref_flag, lambda f: char_prf_flagged(q.g, c, f))),
    ("race", lambda q, c: pc_race_types[c.race]),
    ("room", lambda q, c: uid_text(c.in_room.value + ROOM_ID_BASE if c.in_room is not None else ROOM_ID_BASE)),
    ("rpp", _rpp),
    ("sex", lambda q, c: genders[c.sex]),
    ("size", _size),
    ("skill", lambda q, c: _skill_percent(q.g, c, q.subfield)),
    ("skillset", _skillset),
    ("str", lambda q, c: _ability(q, c, "str")),
    ("thirst", lambda q, c: _condition(q, c, THIRST)),
    ("tnl", lambda q, c: _number(level_exp(c, char_get_level(c) + 1))),
    ("varexists", lambda q, c: _yes_no(c.script is not None and c.script.global_vars.find(q.subfield) is not None)),
    ("vnum", _vnum_char),
    ("weight", lambda q, c: _number(c.weight)),
    ("wis", lambda q, c: _ability(q, c, "wis")),
    ("zenni", _zenni),
)


def _find_field[T](table: tuple[tuple[str, T], ...], name: str) -> T | None:
    """The entry for name in table, by the name without regard to case."""
    return next((get for n, get in table if str_eq_nocase(n, name)), None)


def char_field(q: field_query, c: char_data) -> str:
    get = _find_field(_CHAR_FIELDS, q.field)
    if get is not None:
        value = get(q, c)
        if value is not None:
            return value
    # not a field: one of c's global variables
    if c.script is not None:
        vd = c.script.global_vars.find(q.field)
        if vd is not None:
            return vd.value
    assert q.trig is not None
    script_log(q.g, "Trigger: {}, VNum {:d}. unknown char field: '{}'", q.trig.name, trig_get_vnum(q.g, q.trig),
               q.field)  # fmt: skip
    return ""


# ---- objects -----------------------------------------------------------------------------------------------------


def _has_flag[E](q: field_query, family: type[E], flags: flag_set[E]) -> str:  # type: ignore[type-var]
    """Whether the flag the argument names is set; "0" without an argument. quirk: the first flag never counts as
    set, as check_flags_by_name_ar gave its index."""
    if not q.has_arg():
        return "0"
    flag = flag_by_name(family, q.subfield)  # type: ignore[type-var]
    return "1" if flag is not None and int(flag) > 0 and flags.test(flag) else "0"  # type: ignore[arg-type]


def _toggle_flag[E](q: field_query, family: type[E], flags: flag_set[E]) -> str | None:  # type: ignore[type-var]
    """Turns the flag the argument names over, if it is set, giving "1"; otherwise it isn't a field after all."""
    if not q.has_arg():
        return None
    flag = flag_by_name(family, q.subfield)  # type: ignore[type-var]
    if flag is None or int(flag) == 0 or not flags.test(flag):  # type: ignore[arg-type]
        return None
    flags.toggle(flag)  # type: ignore[arg-type]
    return "1"


def _count_in(q: field_query, o: obj_data) -> int:
    return item_in_list(q.g, q.subfield, o.contains)


def _cost(q: field_query, o: obj_data) -> str:
    if q.has_arg():
        o.cost = max(0, parse_int(q.subfield) + o.cost)
    return _number(o.cost)


def _cost_per_day(q: field_query, o: obj_data) -> str:
    if q.has_arg():
        o.cost_per_day = max(0, parse_int(q.subfield) + o.cost_per_day)
    return _number(o.cost_per_day)


def _health(q: field_query, o: obj_data) -> str:
    if q.has_arg():
        o.value[VAL_ALL_HEALTH] = max(1, parse_int(q.subfield) + o.value[VAL_ALL_HEALTH])
        if o.extra_flags.test(extra_flag.broken) and o.value[VAL_ALL_HEALTH] >= 100:
            o.extra_flags.set(extra_flag.broken, False)
    return _number(o.value[VAL_ALL_HEALTH])


def _name_obj(q: field_query, o: obj_data) -> str | None:
    if not q.has_arg():
        return o.name
    o.name = str_format("{} {}", o.name, q.subfield)
    return None  # quirk: renaming gives the value of a global called "name", or logs


def _shortdesc(q: field_query, o: obj_data) -> str | None:
    if not q.has_arg():
        return o.short_description
    o.short_description = str_format("{} @wnicknamed @D(@C{}@D)@n", o.short_description, q.subfield)
    return None  # quirk: as for name


def _next_in_list(q: field_query, o: obj_data) -> str:
    if o.in_room is not None:
        room = q.g.rooms.find(o.in_room)
        lst = room.contents if room is not None else None
    elif o.carried_by is not None:
        lst = o.carried_by.carrying
    elif o.in_obj is not None:
        lst = o.in_obj.contains
    else:
        lst = None
    nxt = lst.after(o.id) if lst is not None else 0
    found = obj_by_id(q.g, nxt) if nxt else None
    return uid_text(found.id) if found is not None else ""


def _size_obj(q: field_query, o: obj_data) -> str:
    if q.has_arg():
        ns = search_block(q.subfield, size_names, False)
        if ns > -1:
            o.size = ns
    return type_name(size_names, o.size)


def _vnum_obj(q: field_query, o: obj_data) -> str:
    if q.has_arg():  # quirk: -1 matches an object with no prototype
        return _number(int(raw_or_none(o.item_number) == parse_int(q.subfield)))
    return _number(raw_or_none(o.item_number))


def _weight(q: field_query, o: obj_data) -> str:
    if q.has_arg():
        addition = parse_int(q.subfield)
        before = o.weight
        # an argument of 0, or what isn't a number, makes it weigh nothing
        o.weight = max(0, addition + o.weight) if addition else 0
        obj_weight_changed(q.g, o, o.weight - before)
    return _number(o.weight)


def _itemflag(q: field_query, o: obj_data) -> str:
    if not q.has_arg():
        return "0"
    item = flag_by_name(extra_flag, q.subfield)
    return "1" if item is not None and o.extra_flags.test(item) else "0"


def _value(n: int) -> Callable[[field_query, obj_data], str]:
    return lambda q, o: _number(o.value[n])


type _obj_get = Callable[[field_query, obj_data], str | None]

_OBJ_FIELDS: tuple[tuple[str, _obj_get], ...] = (
    ("affects", lambda q, o: _has_flag(q, aff_flag, o.bitvector)),
    ("carried_by", lambda q, o: uid_text(o.carried_by.id) if o.carried_by is not None else ""),
    ("contents", lambda q, o: uid_text(o.contains.newest()) if o.contains else ""),
    ("cost", _cost),
    ("cost_per_day", _cost_per_day),
    ("count", lambda q, o: _number(_count_in(q, o)) if o.type_flag == ITEM_CONTAINER else "0"),
    ("extra", lambda q, o: _has_flag(q, extra_flag, o.extra_flags)),
    ("has_in", lambda q, o: "1" if o.type_flag == ITEM_CONTAINER and _count_in(q, o) else "0"),
    ("health", _health),
    ("id", lambda q, o: _number(o.id)),
    ("is_inroom", lambda q, o: uid_text(o.in_room.value + ROOM_ID_BASE) if o.in_room is not None else ""),
    ("is_pc", lambda q, o: "-1"),
    ("itemflag", _itemflag),
    ("level", lambda q, o: _number(o.level)),
    ("name", _name_obj),
    ("next_in_list", _next_in_list),
    ("room", lambda q, o: uid_text(r.value + ROOM_ID_BASE) if (r := obj_room(o)) is not None else ""),
    ("setaffects", lambda q, o: _toggle_flag(q, aff_flag, o.bitvector)),
    ("setextra", lambda q, o: _toggle_flag(q, extra_flag, o.extra_flags)),
    ("shortdesc", _shortdesc),
    ("size", _size_obj),
    ("timer", lambda q, o: _number(o.timer)),
    ("type", lambda q, o: type_name(item_types, o.type_flag)),
    *((f"val{n}", _value(n)) for n in range(8)),
    ("vnum", _vnum_obj),
    ("weight", _weight),
    ("worn_by", lambda q, o: uid_text(o.worn_by.id) if o.worn_by is not None else ""),
)

_RENAME_TRIGGER = "Rename Object"  # a trigger by this name renames objects with name(...), and isn't logged for it


def obj_field(q: field_query, o: obj_data) -> str:
    get = _find_field(_OBJ_FIELDS, q.field)
    if get is not None:
        value = get(q, o)
        if value is not None:
            return value
    elif q.field[:1].lower() == "e":  # quirk: any other field starting with e gives the extra flags
        return flag_names(o.extra_flags)  # type: ignore[arg-type]
    # not a field: one of o's global variables
    if o.script is not None:
        vd = o.script.global_vars.find(q.field)
        if vd is not None:
            return vd.value
    assert q.trig is not None
    if not str_eq_nocase(q.trig.name, _RENAME_TRIGGER):
        script_log(q.g, "Trigger: {}, VNum {:d}, type: {:d}. unknown object field: '{}'", q.trig.name,
                   trig_get_vnum(q.g, q.trig), q.type, q.field)  # fmt: skip
    return ""


# ---- rooms -------------------------------------------------------------------------------------------------------


def _exit_field(dir_: int) -> Callable[[field_query, room_data], str]:
    """%room.<exit>%: the exit's bits, or with an argument its vnum, key, bits or room; "" with no exit there."""

    def get(q: field_query, r: room_data) -> str:
        ex = r.dir_option[dir_]
        if ex is None:
            return ""
        if not q.has_arg() or str_eq_nocase(q.subfield, "bits"):
            return flag_mask_names(ex.exit_info)  # type: ignore[arg-type]
        if str_eq_nocase(q.subfield, "vnum"):
            return _number(raw_or_none(ex.to_room))
        if str_eq_nocase(q.subfield, "key"):
            return _number(raw_or_none(ex.key))
        if str_eq_nocase(q.subfield, "room"):
            return uid_text(ex.to_room.value + ROOM_ID_BASE) if ex.to_room is not None else ""
        return ""  # quirk: any other argument gives nothing, and no warning

    return get


def _contents_room(q: field_query, r: room_data) -> str:
    if not q.has_arg():  # the newest thing there
        return uid_text(r.contents.newest()) if r.contents else ""
    for id_ in r.contents.ids():
        obj = obj_by_id(q.g, id_)
        if obj is not None and raw_or_none(obj.item_number) == parse_int(q.subfield):  # quirk: -1 matches unique ones
            return uid_text(obj.id)
    return ""


def _roomflag(q: field_query, r: room_data) -> str:
    """quirk: the first flag (DARK) never counts as set, as check_flags_by_name_ar gave its index."""
    if not q.has_arg():
        return "0"
    flag = flag_by_name(room_flag, q.subfield)
    return "1" if flag is not None and flag != room_flag.dark and r.room_flags.test(flag) else "0"


def _vnum_room(q: field_query, r: room_data) -> str:
    if q.has_arg():
        return _number(int(r.number == room_vnum(parse_int(q.subfield))))
    return _number(r.number.value)


_SKY_LOOK = ("sunny", "cloudy", "rainy", "lightning")


def _weather(q: field_query, r: room_data) -> str:
    return "" if r.room_flags.test(room_flag.indoors) else _SKY_LOOK[q.g.weather_info.sky]


def _zone(r: room_data):
    assert r.zone is not None
    return r.zone


type _room_get = Callable[[field_query, room_data], str | None]

_ROOM_FIELDS: tuple[tuple[str, _room_get], ...] = (
    ("contents", _contents_room),
    ("fishing", lambda q, r: "1" if r.room_flags.test(room_flag.fishing) else "0"),
    ("gravity", lambda q, r: _number(r.gravity)),
    ("id", lambda q, r: _number(r.number.value + ROOM_ID_BASE) if q.g.rooms.find(r.number) is not None else ""),
    ("name", lambda q, r: r.name),
    ("people", lambda q, r: uid_text(r.people.newest()) if r.people else ""),
    ("roomflag", _roomflag),
    ("sector", lambda q, r: type_name(sector_types, r.sector_type)),
    ("vnum", _vnum_room),
    ("weather", _weather),
    ("zonename", lambda q, r: _zone(r).name),
    ("zonenumber", lambda q, r: _number(_zone(r).number.value)),
    ("north", _exit_field(NORTH)),
    ("east", _exit_field(EAST)),
    ("south", _exit_field(SOUTH)),
    ("west", _exit_field(WEST)),
    ("up", _exit_field(UP)),
    ("down", _exit_field(DOWN)),
    ("northwest", _exit_field(NORTHWEST)),
    ("northeast", _exit_field(NORTHEAST)),
    ("southwest", _exit_field(SOUTHWEST)),
    ("southeast", _exit_field(SOUTHEAST)),
    ("inside", _exit_field(INDIR)),
    ("outside", _exit_field(OUTDIR)),
)


def room_field(q: field_query, r: room_data) -> str:
    # the void's fields are its global variables, which are the whole game's
    if r.number == room_vnum(0):
        if r.script is None:
            script_log(q.g, "Trigger: {}, Vnum {:d}, type {:d}. Trying to access Global var list of void. Apparently "
                       "this has not been set up!", q.trig.name if q.trig is not None else "none",
                       trig_get_vnum(q.g, q.trig).value if q.trig is not None else -1, q.type)  # fmt: skip
            return ""
        vd = r.script.global_vars.find(q.field)
        return vd.value if vd is not None else ""
    get = _find_field(_ROOM_FIELDS, q.field)
    if get is not None:
        value = get(q, r)
        if value is not None:
            return value
    # not a field: one of r's global variables
    if r.script is not None:
        vd = r.script.global_vars.find(q.field)
        if vd is not None:
            return vd.value
    assert q.trig is not None
    script_log(q.g, "Trigger: {}, VNum {:d}, type: {:d}. unknown room field: '{}'", q.trig.name,
               trig_get_vnum(q.g, q.trig), q.type, q.field)  # fmt: skip
    return ""
