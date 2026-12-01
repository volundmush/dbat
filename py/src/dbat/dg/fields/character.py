"""A character's script fields, as %actor.gold% (fields_char.cpp): Character.SCRIPT_FIELDS."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import (
    DRUNK,
    HUNGER,
    MOB_TRIGGER,
    NUM_WEARS,
    POS_SLEEPING,
    POS_STANDING,
    ROOM_ID_BASE,
    SEX_MALE,
    THIRST,
    AffFlag,
    PlayerFlag,
    PrefFlag,
    genders,
    position_types,
    size_names,
)
from dbat.dg.diagnostics import script_log
from dbat.dg.fields import FieldQuery, FieldTable
from dbat.dg.fields import number as _number
from dbat.dg.fields import yes_no as _yes_no
from dbat.dg.uids import count_items, get_object_in_equip, uid_text, wear_position
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.flags import GameFlag
from dbat.io.reader import c_atoll
from dbat.name_table import type_name
from dbat.net.messages import send_to_room
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.systems.class_ import level_exp
from dbat.systems.fight import update_pos
from dbat.systems.races import get_size
from dbat.util.args import skip_spaces, take_quoted
from dbat.util.formatting import str_format
from dbat.util.stringutils import compare_nocase_n, is_number, parse_int, search_block, str_eq_nocase
from dbat.vnum import raw_or_none

__all__ = ["fields"]


def _ability(q: FieldQuery, c: Character, name: str) -> str:
    """One of the six abilities, raised or lowered by the argument and kept between 3 and 100."""
    a = c.aff_abils
    if q.has_arg():
        setattr(a, name, getattr(a, name) + parse_int(q.subfield))
        if getattr(a, name) > 100:
            setattr(a, name, 100)
        if getattr(a, name) < 3:
            setattr(a, name, 3)
    return _number(getattr(a, name))


def _condition(q: FieldQuery, c: Character, which: int) -> str:
    """Hunger, thirst or drunkenness, which the argument sets, between -1 and 24."""
    if q.has_arg():
        c.set_condition(which, max(-1, min(parse_int(q.subfield), 24)))
    return _number(c.condition(which))


def _named_flag[E: GameFlag](q: FieldQuery, family: type[E], flagged: Callable[[E], bool]) -> str:
    """Whether c has the flag of the family the argument names; "0" without an argument."""
    if not q.has_arg():
        return "0"
    flag = family.by_label(q.subfield)
    return _yes_no(flag is not None and flagged(flag))


def _player_flag_field(q: FieldQuery, c: Character, flag: PlayerFlag) -> str:
    """A player flag, which an argument of "on" or "off" sets."""
    if str_eq_nocase(q.subfield, "on"):
        set_flag(c, flag, True)
    elif str_eq_nocase(q.subfield, "off"):
        set_flag(c, flag, False)
    return _yes_no(has_flag(c, flag))


def _uid_or_none(c: Character | None) -> str:
    return uid_text(c.id) if c is not None else ""


def _points(q: FieldQuery, c: Character, inc: Callable[[Character, int, bool], int],
            dec: Callable[[Character, int, int], int]) -> None:  # fmt: skip
    """Raising (or, for nothing or less, lowering) health, ki or stamina by the argument."""
    if q.has_arg():
        addition = c_atoll(q.subfield)
        if addition > 0:
            inc(c, addition, True)
        else:
            dec(c, addition, 0)


def _char_has_item(g: GameWorld, item: str, ch: Character) -> bool:
    """Whether ch has item, worn or carried, by UID, vnum or name, looking in containers too."""
    if get_object_in_equip(g, ch, item) is not None:
        return True
    return count_items(g, item, ch.carrying) != 0


def _eq(q: FieldQuery, c: Character) -> str:
    if not q.has_arg():
        return ""
    if q.subfield[0] == "*":  # whether anything is worn
        return "1" if any(e is not None for e in c.worn[:NUM_WEARS]) else ""
    pos = wear_position(q.subfield)
    if pos < 0 or c.worn[pos] is None:
        return ""
    eq = c.worn[pos]
    assert eq is not None
    return uid_text(eq.id)


def _inventory(q: FieldQuery, c: Character) -> str:
    if not q.has_arg():  # the newest thing carried
        return uid_text(c.carrying.newest()) if c.carrying else ""
    for id_ in c.carrying.ids():
        obj = q.g.objects.find(id_)
        if obj is not None and raw_or_none(obj.item_number) == parse_int(q.subfield):  # quirk: -1 matches unique ones
            return uid_text(obj.id)
    return ""


def _pos(q: FieldQuery, c: Character) -> str:
    if q.has_arg():  # sleeping, resting, sitting, fighting or standing, or the start of one
        for i in range(POS_SLEEPING, POS_STANDING + 1):
            if not compare_nocase_n(q.subfield, position_types[i], len(q.subfield)):
                c.position = i
                break
    return str_format("{}", position_types[c.position])


def _prac(q: FieldQuery, c: Character) -> str:
    if c.is_npc() and c.in_room is not None:
        send_to_room(q.g, c.in_room, "Error!: Report this trigger error to the coding authorities!\r\n")
    if q.has_arg():
        points = c.practice_points + parse_int(q.subfield)
        if points >= 0:  # quirk: read again, as the MAX macro did, which an NPC logs a second time
            points = c.practice_points + parse_int(q.subfield)
        c.practice_points = max(0, points)
    return _number(c.practice_points)


def _size(q: FieldQuery, c: Character) -> str:
    if q.has_arg():
        ns = search_block(q.subfield, size_names, False)
        if ns > -1:
            c.size = ns
    return type_name(size_names, get_size(c))


def _skillset(q: FieldQuery, c: Character) -> str:
    """skillset("<skill name>" <amount>): a field, which gives nothing."""
    if not c.is_npc() and q.has_arg():
        skillname, rest = take_quoted(q.subfield)
        rest = skip_spaces(rest)
        if rest and is_number(rest):
            skillnum = Skill.find(skillname)
            if skillnum is not None:
                c.set_skill_base(skillnum, max(0, min(100, parse_int(rest))))
    return ""


def _skill_percent(g: GameWorld, ch: Character, skill: str) -> str:
    """What a skill is at, by name."""
    skillnum = Skill.find(skill)
    if skillnum is None:
        return "unknown skill"
    return _number(ch.skill(skillnum))


def _vnum_char(q: FieldQuery, c: Character) -> str:
    if q.has_arg():
        return _number(int(raw_or_none(c.mob_vnum()) == parse_int(q.subfield)) if c.is_npc() else -1)
    # -1 for a player, which is deprecated: %actor.is_pc% says so --Welcor 09/03
    return _number(raw_or_none(c.mob_vnum())) if c.is_npc() else "-1"


def _global_char(q: FieldQuery, c: Character) -> str:
    """A global variable of a mob, by name. quirk: the owner's command names, as %send%, are a mob's whatever the
    owner is."""
    from dbat.dg.variables import plain_value

    if not c.is_npc() or c.script is None:
        return ""
    return plain_value(q.g, q.go, c.script, None, MOB_TRIGGER, q.subfield)


def _carrying(q: FieldQuery, c: Character) -> bool:
    ps = c.player_specials
    return ps is not None and bool(ps.carrying_uid) and q.g.characters.find(ps.carrying_uid) is not None


def _canbeseen(q: FieldQuery, c: Character) -> str:
    self_ = q.go if isinstance(q.go, Character) else None
    return _yes_no(not (q.type == MOB_TRIGGER and self_ is not None and not self_.can_see(c)))


def _next_in_room(q: FieldQuery, c: Character) -> str:
    room = q.g.rooms.find(c.in_room) if c.in_room is not None else None
    nxt = room.people.after(c.id) if room is not None else 0
    return _uid_or_none(q.g.characters.find(nxt) if nxt else None)


def _pronoun(c: Character, he: str, she: str, it: str) -> str:
    return (he if c.sex == SEX_MALE else she) if c.sex else it


def _plus(q: FieldQuery, get: Callable[[], int], set_: Callable[[int], None]) -> None:
    if q.has_arg():
        set_(get() + parse_int(q.subfield))


def _zenni(q: FieldQuery, c: Character) -> str:
    _plus(q, lambda: c.gold, lambda v: setattr(c, "gold", v))
    return _number(c.gold)


def _bank(q: FieldQuery, c: Character) -> str:
    _plus(q, lambda: c.bank_gold, lambda v: setattr(c, "bank_gold", v))
    return _number(c.gold)  # quirk: what's on hand, not in the bank


def _align(q: FieldQuery, c: Character) -> str:
    if q.has_arg():
        c.alignment = max(-1000, min(parse_int(q.subfield), 1000))
    return _number(c.alignment)


def _rpp(q: FieldQuery, c: Character) -> str:
    _plus(q, lambda: c.rp, lambda v: setattr(c, "rp", v))
    return _number(c.rp)


def _hitp(q: FieldQuery, c: Character) -> str:
    _points(q, c, Character.gain_health, Character.lose_health)
    if q.has_arg():
        update_pos(q.g, c)
    return _number(c.current_power_level())


def _mana(q: FieldQuery, c: Character) -> str:
    _points(q, c, Character.gain_ki, Character.lose_ki)
    return _number(c.current_ki())


def _move(q: FieldQuery, c: Character) -> str:
    _points(q, c, Character.gain_stamina, Character.lose_stamina)
    return _number(c.current_stamina())


def _exp(q: FieldQuery, c: Character) -> str:
    if q.has_arg():
        from dbat.io.reader import c_atoll
        from dbat.systems.local_limits import gain_exp

        gain_exp(q.g, c, min(c_atoll(q.subfield), 2100000000))
    return _number(c.exp)


def _deathtime(q: FieldQuery, c: Character) -> str:

    return _number(c.deathtime)


def _unknown(q: FieldQuery, c: Character, in_table: bool) -> str:
    """Not a field: one of c's global variables, or logged."""
    if c.script is not None:
        vd = c.script.global_vars.find(q.field)
        if vd is not None:
            return vd.value
    assert q.trig is not None
    script_log(q.g, "Trigger: {}, VNum {:d}. unknown char field: '{}'", q.trig.name, q.trig.vnum(),
               q.field)  # fmt: skip
    return ""


fields = FieldTable(Character, _unknown)

fields("aaaaa", lambda q, c: "0")
fields("affect", lambda q, c: _named_flag(q, AffFlag, lambda f: has_flag(c, f)))
fields.path("alias", "name")
fields("align", _align)
fields("bank", _bank)
fields("canbeseen", _canbeseen)
fields("carry", lambda q, c: _yes_no(not c.is_npc() and _carrying(q, c)))
fields("cha", lambda q, c: _ability(q, c, "cha"))
fields("clan", lambda q, c: "0")
fields("class", lambda q, c: "blank" if c.is_npc() else c.sensei.pc_name)
fields("con", lambda q, c: _ability(q, c, "con"))
fields("dead", lambda q, c: _yes_no(has_flag(c, AffFlag.SPIRIT)))
fields("death", _deathtime)
fields("dex", lambda q, c: _ability(q, c, "dex"))
fields("drag", lambda q, c: _yes_no(not c.is_npc() and c.drag is not None))
fields("drunk", lambda q, c: _condition(q, c, DRUNK))
fields("eq", _eq)
fields("exp", _exp)
fields("fighting", lambda q, c: _uid_or_none(c.fighting))
fields("flying", lambda q, c: _yes_no(has_flag(c, AffFlag.FLYING)))
fields("follower", lambda q, c: uid_text(c.follower_ids.newest()) if c.follower_ids else "")
fields("global", _global_char)
fields("gold", _zenni)
fields("has_item", lambda q, c: _number(int(_char_has_item(q.g, q.subfield, c))) if q.has_arg() else "")
fields("heshe", lambda q, c: _pronoun(c, "he", "she", "it"))
fields("himher", lambda q, c: _pronoun(c, "him", "her", "it"))
fields("hisher", lambda q, c: _pronoun(c, "his", "her", "its"))
fields("hitp", _hitp)
fields("hunger", lambda q, c: _condition(q, c, HUNGER))
fields.path("id", "id")
fields("int", lambda q, c: _ability(q, c, "intel"))
fields("inventory", _inventory)
fields("is_killer", lambda q, c: _player_flag_field(q, c, PlayerFlag.KILLER))
fields("is_pc", lambda q, c: _yes_no(not c.is_npc()))
fields("is_thief", lambda q, c: _player_flag_field(q, c, PlayerFlag.THIEF))
fields("level", lambda q, c: _number(c.total_level()))
fields("mana", _mana)
fields("master", lambda q, c: _uid_or_none(c.master))
# the maxima can't be changed by a script: an argument does nothing
fields("maxhitp", lambda q, c: _number(c.effective_maximum_power_level()))
fields("maxmana", lambda q, c: _number(c.maximum_ki()))
fields("maxmove", lambda q, c: _number(c.maximum_stamina()))
fields("move", _move)
fields("name", lambda q, c: c.display_name())
fields("next_in_room", _next_in_room)
fields("plr", lambda q, c: _named_flag(q, PlayerFlag, lambda f: has_flag(c, f)))
fields("pos", _pos)
fields("prac", _prac)
fields("pref", lambda q, c: _named_flag(q, PrefFlag, lambda f: has_flag(c, f)))
fields("race", lambda q, c: c.race.pc_name)
fields("room", lambda q, c: uid_text(c.in_room.value + ROOM_ID_BASE if c.in_room is not None else ROOM_ID_BASE))
fields("rpp", _rpp)
fields("sex", lambda q, c: genders[c.sex])
fields("size", _size)
fields("skill", lambda q, c: _skill_percent(q.g, c, q.subfield))
fields("skillset", _skillset)
fields("str", lambda q, c: _ability(q, c, "str"))
fields("thirst", lambda q, c: _condition(q, c, THIRST))
fields("tnl", lambda q, c: _number(level_exp(c, c.total_level() + 1)))
fields("varexists", lambda q, c: _yes_no(c.script is not None and c.script.global_vars.find(q.subfield) is not None))
fields("vnum", _vnum_char)
fields.path("weight", "weight")
fields("wis", lambda q, c: _ability(q, c, "wis"))
fields("zenni", _zenni)
