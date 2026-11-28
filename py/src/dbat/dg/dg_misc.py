"""What the script commands share, as libs/dbat/src/dg/dg_misc.cpp: dg_cast, dg_affect, script damage, and the door
fields of mdoor, odoor and wdoor. (valid_dg_target() is in dg_triggers, which needed it first.)"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.consts import LOG_BRF
from dbat.entities.character_utils import char_get_name, char_is_npc
from dbat.entities.room_utils import room_get_name
from dbat.structs import GameWorld, char_data, obj_data, room_data, script_data, trig_data
from dbat.systems.fight import die
from dbat.util.log import mudlog

if TYPE_CHECKING:
    from dbat.dg.dg_db_scripts import owner_ptr

__all__ = ["dg_door_apply", "dg_room_of_obj", "do_dg_affect", "do_dg_cast", "script_damage"]


def dg_room_of_obj(g: GameWorld, obj: obj_data) -> room_data | None:
    """The room obj is in, or that its carrier, wearer or container is in."""
    from dbat.entities.room_utils import room_of

    if obj.in_room is not None:
        return room_of(g, obj.in_room)
    if obj.carried_by is not None:
        return room_of(g, obj.carried_by.in_room)
    if obj.worn_by is not None:
        return room_of(g, obj.worn_by.in_room)
    if obj.in_obj is not None:
        return dg_room_of_obj(g, obj.in_obj)
    return None


def _take_quote_piece(rest: str) -> tuple[str | None, str]:
    """The next piece of text between single quotes, as strtok(text, "'") reads it: past any quotes, up to the next
    quote or the end, which the following piece starts after."""
    start = next((i for i, c in enumerate(rest) if c != "'"), -1)
    if start == -1:
        return None, ""
    stop = rest.find("'", start)
    if stop == -1:
        return rest[start:], ""
    return rest[start:stop], rest[stop + 1 :]


def do_dg_cast(g: GameWorld, go: owner_ptr, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """Casts a spell; can be called by mobiles, objects and rooms, and no level check is required. A target must
    exist for the spell unless the spell is set to spell_target.ignore; group spells are not permitted. (Code
    borrowed from do_cast().)"""
    from dbat.consts import (
        CAST_SPELL,
        DG_CASTER_PROXY,
        DG_SPELL_LEVEL,
        SKILL_TABLE_SIZE,
        mag_routine,
        skill_kind,
        spell_target,
    )
    from dbat.dg.dg_find import get_char, get_obj
    from dbat.dg.dg_scripts import trig_get_vnum
    from dbat.dg.errors import script_log
    from dbat.entities.character_utils import char_get_level
    from dbat.entities.characters import read_mobile
    from dbat.entities.extract import extract_char
    from dbat.flag_set import flag_set
    from dbat.systems.spell_parser import call_magic, find_skill_num, skill_type
    from dbat.util.args import take_arg

    caster: char_data | None = None
    tch: char_data | None = None
    tobj: obj_data | None = None
    caster_room: room_data | None = None
    target = False
    victim: str | None = None  # the target's name, if anything follows the spell

    # need to get the caster or the room of the temporary caster
    if isinstance(go, char_data):
        caster = go
    elif isinstance(go, room_data):
        caster_room = go
    else:
        caster_room = dg_room_of_obj(g, go)
        if caster_room is None:
            script_log(g, "dg_do_cast: unknown room for object-caster!")
            return

    # get: blank, spell name, target name
    blank, rest = _take_quote_piece(cmd)
    if blank is None:
        script_log(g, "Trigger: {}, VNum {:d}. dg_cast needs spell name.", trig.name, trig_get_vnum(g, trig))
        return
    spell, rest = _take_quote_piece(rest)
    if spell is None:
        script_log(g, "Trigger: {}, VNum {:d}. dg_cast needs spell name in `'s.", trig.name, trig_get_vnum(g, trig))
        return

    spellnum = find_skill_num(g, spell, flag_set(skill_kind, [skill_kind.spell]))
    if spellnum < 0 or spellnum >= SKILL_TABLE_SIZE or not skill_type(g, spellnum).test(skill_kind.spell):
        script_log(g, "Trigger: {}, VNum {:d}. dg_cast: invalid spell name ({})", trig.name, trig_get_vnum(g, trig),
                   cmd)  # fmt: skip
        return
    sinfo = g.spell_info[spellnum]

    # Find the target
    if rest:
        victim, _ = take_arg(rest)
    if sinfo.targets.test(spell_target.ignore):
        target = True
    elif victim:
        if not target and (sinfo.targets.test(spell_target.char_room) or sinfo.targets.test(spell_target.char_world)):
            tch = get_char(g, victim)
            if tch is not None:
                target = True
        if not target and (
            sinfo.targets.test(spell_target.obj_inv)
            or sinfo.targets.test(spell_target.obj_equip)
            or sinfo.targets.test(spell_target.obj_room)
            or sinfo.targets.test(spell_target.obj_world)
        ):
            tobj = get_obj(g, victim)
            if tobj is not None:
                target = True
        if not target:
            script_log(g, "Trigger: {}, VNum {:d}. dg_cast: target not found ({})", trig.name,
                       trig_get_vnum(g, trig), cmd)  # fmt: skip
            return

    if sinfo.routines.test(mag_routine.groups):
        script_log(g, "Trigger: {}, VNum {:d}. dg_cast: group spells not permitted ({})", trig.name,
                   trig_get_vnum(g, trig), cmd)  # fmt: skip
        return

    arg = victim if victim is not None else ""
    if caster is None:
        caster = read_mobile(g, DG_CASTER_PROXY)
        if caster is None:
            script_log(g, "dg_cast: Cannot load the caster mob!")
            return
        # set the caster's name to that of the object, or the gods....
        if isinstance(go, obj_data):
            caster.short_descr = go.short_description
        elif isinstance(go, room_data):
            caster.short_descr = "The gods"
        assert caster_room is not None
        caster_room.people.add(caster.id)  # there, without char_to_room()'s side effects
        caster.in_room = caster_room.number
        call_magic(g, caster, tch, tobj, spellnum, DG_SPELL_LEVEL, CAST_SPELL, arg)
        extract_char(g, caster)
    else:
        call_magic(g, caster, tch, tobj, spellnum, char_get_level(caster), CAST_SPELL, arg)


_APPLY_TYPE = 1
_AFFECT_TYPE = 2


def do_dg_affect(g: GameWorld, go: owner_ptr, sc: script_data | None, trig: trig_data, cmd: str) -> None:
    """Modifies an affection on the target: dg_affect <target> <property> <value> <duration>. An APPLY_x has an
    integer value, an AFF_x a boolean one; either way the duration must be positive."""
    from dbat.consts import NUM_APPLIES, SPELL_DG_AFFECT, aff_flag, affected_bits, apply_types
    from dbat.dg.dg_find import get_char
    from dbat.dg.dg_scripts import trig_get_vnum
    from dbat.dg.errors import script_log
    from dbat.entities.affect import affect_from_char, affect_to_char
    from dbat.flag_set import flag_count, flag_from_index
    from dbat.structs import affected_type
    from dbat.util.args import skip_spaces, take_word
    from dbat.util.stringutils import parse_int, str_eq_nocase

    _, rest = take_word(cmd)  # "dg_affect"
    charname, rest = take_word(rest)
    property_, rest = take_word(rest)
    value_p, rest = take_word(rest)
    duration_p = skip_spaces(rest)  # the rest, as it is

    # make sure all parameters are present
    if not charname or not property_ or not value_p or not duration_p:
        script_log(g, "Trigger: {}, VNum {:d}. dg_affect usage: <target> <property> <value> <duration>", trig.name,
                   trig_get_vnum(g, trig))  # fmt: skip
        return

    value = parse_int(value_p)
    duration = parse_int(duration_p)
    if duration <= 0:
        script_log(g, "Trigger: {}, VNum {:d}. dg_affect: need positive duration!", trig.name, trig_get_vnum(g, trig))
        script_log(g, "Line was: dg_affect {} {} {} {} ({:d})", charname, property_, value_p, duration_p, duration)
        return

    # find the property -- first search apply_types
    type_ = 0
    i = 0
    while i < NUM_APPLIES:
        if str_eq_nocase(apply_types[i], property_):
            type_ = _APPLY_TYPE
            break
        i += 1
    if not type_:  # search affect_types now
        i = 0
        while i < flag_count(aff_flag):
            if str_eq_nocase(affected_bits[i], property_):
                type_ = _AFFECT_TYPE
                break
            i += 1
    if not type_:  # property not found
        script_log(g, "Trigger: {}, VNum {:d}. dg_affect: unknown property '{}'!", trig.name, trig_get_vnum(g, trig),
                   property_)  # fmt: skip
        return

    # locate the target
    ch = get_char(g, charname)
    if ch is None:
        script_log(g, "Trigger: {}, VNum {:d}. dg_affect: cannot locate target!", trig.name, trig_get_vnum(g, trig))
        return

    if str_eq_nocase(value_p, "off"):
        affect_from_char(g, ch, SPELL_DG_AFFECT)
        return

    # add the affect
    af = affected_type()
    af.type = SPELL_DG_AFFECT
    af.duration = duration - 1
    af.modifier = value
    if type_ == _APPLY_TYPE:
        af.location = i
        af.bitvector = aff_flag.dontuse
    else:
        af.location = 0
        found = flag_from_index(aff_flag, i)  # found among the affects' names above
        assert found is not None
        af.bitvector = found
    affect_to_char(g, ch, af)


def _send_char_pos(g: GameWorld, ch: char_data, dam: int) -> None:
    from dbat.consts import POS_DEAD, POS_INCAP, POS_MORTALLYW, POS_STUNNED, act_to
    from dbat.entities.character_utils import getCurPL, getEffMaxPL, send_to_char
    from dbat.net.messages import act, act_target

    room = act_target(act_to.room)
    if ch.position == POS_MORTALLYW:
        act(g, "$n is mortally wounded, and will die soon, if not aided.", True, ch, None, None, room)
        send_to_char(g, ch, "You are mortally wounded, and will die soon, if not aided.\r\n")
    elif ch.position == POS_INCAP:
        act(g, "$n is incapacitated and will slowly die, if not aided.", True, ch, None, None, room)
        send_to_char(g, ch, "You are incapacitated and will slowly die, if not aided.\r\n")
    elif ch.position == POS_STUNNED:
        act(g, "$n is stunned, but will probably regain consciousness again.", True, ch, None, None, room)
        send_to_char(g, ch, "You're stunned, but will probably regain consciousness again.\r\n")
    elif ch.position == POS_DEAD:
        act(g, "$n is dead!  R.I.P.", False, ch, None, None, room)
        send_to_char(g, ch, "You are dead!  Sorry...\r\n")
    else:  # >= POSITION SLEEPING
        if dam > (getEffMaxPL(g, ch) >> 2):
            act(g, "That really did HURT!", False, ch, None, None, act_target(act_to.actor))
        if getCurPL(g, ch) < (getEffMaxPL(g, ch) >> 2):
            send_to_char(g, ch, "@rYou wish that your wounds would stop BLEEDING so much!@n\r\n")


def script_damage(g: GameWorld, vict: char_data, dam: int) -> None:
    from dbat.consts import POS_DEAD, admin_flag
    from dbat.entities.character_utils import char_adm_flagged, decCurHealth, send_to_char
    from dbat.systems.fight import update_pos

    if char_adm_flagged(vict, admin_flag.nodamage) and dam > 0:
        send_to_char(g, vict, "Being the cool immortal you are, you sidestep a trap, obviously placed to kill you.\r\n")
        return
    decCurHealth(g, vict, dam, 0)
    update_pos(g, vict)
    _send_char_pos(g, vict, dam)
    if vict.position == POS_DEAD:
        if not char_is_npc(vict):
            mudlog(
                g, LOG_BRF, 0, True, "{} killed by script at {}", char_get_name(vict), room_get_name(g, vict.in_room)
            )
        die(g, vict, None)


def dg_door_apply(g: GameWorld, rm: room_data, dir_: int, field: int, value: str) -> bool:
    """Sets field (an index into dg_door_fields) of exit dir_ of room rm to value, creating the exit first if needed;
    "purge" removes the exit. False if field is "room" and value is not a room vnum, so the caller can log it."""
    from dbat.entities.room_utils import room_of
    from dbat.io.reader import ascii_flags
    from dbat.structs import room_direction_data
    from dbat.util.cint import int16, uint32
    from dbat.util.stringutils import parse_int
    from dbat.vnum import obj_vnum, room_vnum, vnum_or_none

    newexit = rm.dir_option[dir_]
    if field == 0:  # purge exit
        if newexit is not None:
            rm.dir_option[dir_] = None
        return True

    if newexit is None:
        newexit = room_direction_data()
        rm.dir_option[dir_] = newexit

    if field == 1:  # description
        newexit.general_description = value + "\r\n"
    elif field == 2:  # flags
        # quirk: the field was 16 bits, so a letter past p is dropped and p (bit 15) reads as every bit from 15 up
        word = int16(ascii_flags(value, 0, "asciiflag_conv"))
        newexit.exit_info.set_word(0, uint32(word))
    elif field == 3:  # key
        newexit.key = vnum_or_none(obj_vnum, parse_int(value))
    elif field == 4:  # name
        newexit.keyword = value
    elif field == 5:  # room
        to_room = room_vnum(parse_int(value))
        if room_of(g, to_room) is not None:
            newexit.to_room = to_room
        else:
            return False
    return True
