"""Casting, as libs/dbat/src/systems/spell_parser.cpp: call_magic(), mag_objectmagic() for the magic items, and
skill_name() for numbers from files. (The skills and spells themselves are dbat.skills' enums, PYTHON_PORT.md §8.7.)"""

from __future__ import annotations

from dbat.consts import (
    ADMLVL_IMPL,
    CAST_POTION,
    CAST_SCROLL,
    CAST_STAFF,
    CAST_STRIKE,
    CAST_WAND,
    DEFAULT_STAFF_LVL,
    DEFAULT_WAND_LVL,
    ITEM_POTION,
    ITEM_SCROLL,
    ITEM_STAFF,
    ITEM_WAND,
    SKILL_TABLE_SIZE,
    VAL_POTION_LEVEL,
    VAL_SCROLL_LEVEL,
    VAL_STAFF_CHARGES,
    VAL_STAFF_LEVEL,
    VAL_STAFF_SPELL,
    VAL_WAND_CHARGES,
    VAL_WAND_LEVEL,
    VAL_WAND_SPELL,
    AffFlag,
    FindFlag,
    MagRoutine,
    RoomFlag,
    act_to,
    consume_cmd,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import room_of
from dbat.skills import UNUSED_LABEL, Ability, Skill, Spell, ability_by_id
from dbat.structs import GameWorld
from dbat.util.args import take_arg
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
lazy from dbat.dg.dg_triggers import consume_otrigger
lazy from dbat.entities.accessors import (
    char_get_in_room,
    obj_get_action_description,
    obj_get_type_flag,
    obj_get_value,
    obj_set_value,
)
lazy from dbat.entities.character_utils import send_to_char
lazy from dbat.entities.extract import extract_obj
lazy from dbat.entities.iterate import room_people
lazy from dbat.net.messages import act, act_target
lazy from dbat.systems.search import generic_find

__all__ = [
    "call_magic",
    "mag_objectmagic",
    "skill_name",
    "spell_has_routine",
]


def _mag_nextstrike(level: int, caster: Character, spell: Spell) -> None:
    pass


def skill_name(num: Ability | int | None) -> str:
    """The label of a skill or spell, or of the one numbered num in a file or script, for when it may be none:
    "!UNUSED!" for a number the old table never filled, "UNUSED" for -1, else (0 and None too) "UNDEFINED"."""
    if isinstance(num, Skill | Spell):
        return num.label
    if num is None:
        return "UNDEFINED"
    if 0 < num < SKILL_TABLE_SIZE:
        m = ability_by_id(num)
        return m.label if m is not None else UNUSED_LABEL
    if num == -1:
        return "UNUSED"
    return "UNDEFINED"


def call_magic(g: GameWorld, caster: Character, cvict: Character | None, ovict: Object | None,
               spell: Spell | int, level: int, casttype: int, arg: str = "") -> int:  # fmt: skip
    """The very heart of the entire magic system: all invocations of all types of magic come through here. A magic
    item's number (an int, from its values) may be no spell: past the old table, nothing happens (0); within it, the
    cast triggers still fire, and then nothing (as for 0, legal but silently ignored, to make callers simpler)."""
    from dbat.dg.dg_find import find_obj
    from dbat.dg.dg_triggers import cast_mtrigger, cast_otrigger, cast_wtrigger
    from dbat.entities.character_utils import char_is_dead, send_to_char
    from dbat.net.messages import act, act_target
    from dbat.systems import magic as m

    spellnum = spell.id if isinstance(spell, Spell) else spell  # what the triggers' %spell% shows
    if spellnum < 0 or spellnum >= SKILL_TABLE_SIZE:
        return 0
    sinfo = spell if isinstance(spell, Spell) else Spell.by_id(spellnum)

    # Any of these scripts can purge the object or force the caster away.
    ovict_id = ovict.id if ovict is not None else 0
    if (
        not cast_wtrigger(g, caster, cvict, ovict, spellnum)
        or char_is_dead(caster)
        or (ovict is not None and find_obj(g, ovict_id) is None)
    ):
        return 0
    if not cast_otrigger(g, caster, ovict, spellnum):
        return 0
    if (
        not cast_mtrigger(g, caster, cvict, spellnum)
        or char_is_dead(caster)
        or (ovict is not None and find_obj(g, ovict_id) is None)
    ):
        return 0

    if sinfo is None:  # no spell (an unfilled number, or a skill's): it has no routines
        return 1
    if (
        has_flag(room_of(g, caster.in_room), RoomFlag.PEACEFUL)
        and caster.admlevel < ADMLVL_IMPL
        and (sinfo.violent or MagRoutine.DAMAGE in sinfo.routines)
    ):
        send_to_char(g, caster, "A flash of white light fills the room, dispelling your violent magic!\r\n")
        act(g, "White light from no particular source suddenly fills the room, then vanishes.", False, caster, None,
            None, act_target(act_to.room))  # fmt: skip
        return 0

    if MagRoutine.NEXTSTRIKE in sinfo.routines and casttype != CAST_STRIKE:
        _mag_nextstrike(level, caster, sinfo)
        return 1
    if MagRoutine.DAMAGE in sinfo.routines and m.mag_damage(level, caster, cvict, sinfo) == -1:
        return -1  # Successful and target died, don't cast again.
    if MagRoutine.AFFECTS in sinfo.routines:
        m.mag_affects(g, level, caster, cvict, sinfo)
    if MagRoutine.UNAFFECTS in sinfo.routines:
        m.mag_unaffects(g, level, caster, cvict, sinfo)
    if MagRoutine.POINTS in sinfo.routines:
        m.mag_points(g, level, caster, cvict, sinfo)
    if MagRoutine.ALTER_OBJS in sinfo.routines:
        m.mag_alter_objs(g, level, caster, ovict, sinfo)
    if MagRoutine.GROUPS in sinfo.routines:
        m.mag_groups(g, level, caster, sinfo)
    if MagRoutine.MASSES in sinfo.routines:
        m.mag_masses(g, level, caster, sinfo)
    if MagRoutine.AREAS in sinfo.routines:
        m.mag_areas(g, level, caster, sinfo)
    if MagRoutine.CREATIONS in sinfo.routines:
        m.mag_creations(g, level, caster, sinfo)
    if MagRoutine.MANUAL in sinfo.routines:
        from dbat.systems import spells as sp

        manual = {Spell.CHARM_PERSON: sp.spell_charm, Spell.CREATE_WATER: sp.spell_create_water,
                  Spell.DETECT_POISON: sp.spell_detect_poison, Spell.ENCHANT_WEAPON: sp.spell_enchant_weapon,
                  Spell.IDENTIFY: sp.spell_identify, Spell.LOCATE_OBJECT: sp.spell_locate_object,
                  Spell.SUMMON: sp.spell_summon, Spell.WORD_OF_RECALL: sp.spell_recall,
                  Spell.TELEPORT: sp.spell_teleport, Spell.PORTAL: sp.spell_portal}  # fmt: skip
        # (the C++ also listed ART_ABUNDANT_STEP, 1002: past the table, so never reached)
        manual_spell = manual.get(sinfo)
        if manual_spell is not None:
            manual_spell(g, level, caster, cvict, ovict, arg)
    if MagRoutine.AFFECTSV in sinfo.routines:
        m.mag_affectsv(g, level, caster, cvict, sinfo)
    return 1


def mag_objectmagic(g: GameWorld, ch: Character, obj: Object, argument: str) -> None:
    """The entry-point for all magic items: called by the 'quaff', 'use', 'recite', etc. routines.

    For reference, object values 0-3:
    staff  - [0] level  [1] max charges  [2] num charges  [3] spell num
    wand   - [0] level  [1] max charges  [2] num charges  [3] spell num
    scroll - [0] level  [1] spell num    [2] spell num    [3] spell num
    potion - [0] level  [1] spell num    [2] spell num    [3] spell num

    Staves and wands will default to level 14 if the level is not specified; the DikuMUD format did not specify staff
    and wand levels in the world files (this is a CircleMUD enhancement)."""
    arg, _ = take_arg(argument)
    k, tch, tobj = generic_find(
        g, arg, FindFlag.CHAR_ROOM | FindFlag.OBJ_INV | FindFlag.OBJ_ROOM | FindFlag.OBJ_EQUIP, ch
    )
    kind = obj_get_type_flag(obj)

    if kind == ITEM_STAFF:
        act(g, "You tap $p three times on the ground.", False, ch, obj, None, act_target(act_to.actor))
        if obj_get_action_description(obj):
            act(g, obj_get_action_description(obj), False, ch, obj, None, act_target(act_to.room))
        else:
            act(g, "$n taps $p three times on the ground.", False, ch, obj, None, act_target(act_to.room))

        if obj_get_value(obj, VAL_STAFF_CHARGES) <= 0:
            send_to_char(g, ch, "It seems powerless.\r\n")
            act(g, "Nothing seems to happen.", False, ch, obj, None, act_target(act_to.room))
        else:
            obj_set_value(obj, VAL_STAFF_CHARGES, obj_get_value(obj, VAL_STAFF_CHARGES) - 1)
            set_flag(ch, AffFlag.NEXTNOACTION, True)
            # Level to cast spell at.
            level = obj_get_value(obj, VAL_STAFF_LEVEL) or DEFAULT_STAFF_LVL
            # Problem : Area/mass spells on staves can cause crashes.
            # Solution: Remove the special nature of area/mass spells on staves.
            # Problem : People like that behavior.
            # Solution: We special case the area/mass spells here.
            staff_spell = Spell.by_id(obj_get_value(obj, VAL_STAFF_SPELL))
            if staff_spell is not None and spell_has_routine(staff_spell, MagRoutine.MASSES | MagRoutine.AREAS):
                i = sum(1 for _ in room_people(g, char_get_in_room(ch)))
                while i > 0:
                    i -= 1
                    call_magic(g, ch, None, None, obj_get_value(obj, VAL_STAFF_SPELL), level, CAST_STAFF)
            else:
                for vict in room_people(g, char_get_in_room(ch)):
                    if ch is not vict:
                        call_magic(g, ch, vict, None, obj_get_value(obj, VAL_STAFF_SPELL), level, CAST_STAFF)
    elif kind == ITEM_WAND:
        if k == FindFlag.CHAR_ROOM:
            if tch is ch:
                act(g, "You point $p at yourself.", False, ch, obj, None, act_target(act_to.actor))
                act(g, "$n points $p at $mself.", False, ch, obj, None, act_target(act_to.room))
            else:
                act(g, "You point $p at $N.", False, ch, obj, tch, act_target(act_to.actor))
                if obj_get_action_description(obj):
                    act(g, obj_get_action_description(obj), False, ch, obj, tch, act_target(act_to.room))
                else:
                    act(g, "$n points $p at $N.", True, ch, obj, tch, act_target(act_to.room))
        elif tobj is not None:
            act(g, "You point $p at $P.", False, ch, obj, tobj, act_target(act_to.actor))
            if obj_get_action_description(obj):
                act(g, obj_get_action_description(obj), False, ch, obj, tobj, act_target(act_to.room))
            else:
                act(g, "$n points $p at $P.", True, ch, obj, tobj, act_target(act_to.room))
        elif (wand_spell := Spell.by_id(obj_get_value(obj, VAL_WAND_SPELL))) is not None and bool(
            wand_spell.routines & MagRoutine.AREAS | MagRoutine.MASSES
        ):
            # Wands with area spells don't need to be pointed.
            act(g, "You point $p outward.", False, ch, obj, None, act_target(act_to.actor))
            act(g, "$n points $p outward.", True, ch, obj, None, act_target(act_to.room))
        else:
            act(g, "At what should $p be pointed?", False, ch, obj, None, act_target(act_to.actor))
            return

        if obj_get_value(obj, VAL_WAND_CHARGES) <= 0:
            send_to_char(g, ch, "It seems powerless.\r\n")
            act(g, "Nothing seems to happen.", False, ch, obj, None, act_target(act_to.room))
            return
        obj_set_value(obj, VAL_WAND_CHARGES, obj_get_value(obj, VAL_WAND_CHARGES) - 1)
        set_flag(ch, AffFlag.NEXTNOACTION, True)
        if obj_get_value(obj, VAL_WAND_LEVEL):
            call_magic(g, ch, tch, tobj, obj_get_value(obj, VAL_WAND_SPELL), obj_get_value(obj, VAL_WAND_LEVEL),
                       CAST_WAND)  # fmt: skip
        else:
            call_magic(g, ch, tch, tobj, obj_get_value(obj, VAL_WAND_SPELL), DEFAULT_WAND_LVL, CAST_WAND)
    elif kind == ITEM_SCROLL:
        if arg:
            if k is None:
                act(g, "There is nothing to here to affect with $p.", False, ch, obj, None, act_target(act_to.actor))
                return
        else:
            tch = ch

        act(g, "You recite $p which dissolves.", True, ch, obj, None, act_target(act_to.actor))
        if obj_get_action_description(obj):
            act(g, obj_get_action_description(obj), False, ch, obj, tch, act_target(act_to.room))
        else:
            act(g, "$n recites $p.", False, ch, obj, None, act_target(act_to.room))

        set_flag(ch, AffFlag.NEXTNOACTION, True)
        for i in range(1, 4):
            if call_magic(g, ch, tch, tobj, obj_get_value(obj, i), obj_get_value(obj, VAL_SCROLL_LEVEL),
                          CAST_SCROLL) <= 0:  # fmt: skip
                break
        extract_obj(g, obj)
    elif kind == ITEM_POTION:
        if not consume_otrigger(g, obj, ch, consume_cmd.quaff):  # check trigger
            return

        act(g, "You swallow $p.", False, ch, obj, None, act_target(act_to.actor))
        if obj_get_action_description(obj):
            act(g, obj_get_action_description(obj), False, ch, obj, None, act_target(act_to.room))
        else:
            act(g, "$n swallows $p.", True, ch, obj, None, act_target(act_to.room))

        set_flag(ch, AffFlag.NEXTNOACTION, True)
        for i in range(1, 4):
            if call_magic(g, ch, ch, None, obj_get_value(obj, i), obj_get_value(obj, VAL_POTION_LEVEL),
                          CAST_POTION) <= 0:  # fmt: skip
                break
        extract_obj(g, obj)
    else:
        mud_log(str_format("SYSERR: Unknown object_type {:d} in mag_objectmagic.", kind))


def spell_has_routine(spell: Spell, routines: MagRoutine) -> bool:
    return bool(spell.routines & routines)
