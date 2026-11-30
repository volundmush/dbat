"""Taking things out of the game, as libs/dbat/src/entities/extract.cpp: objects, and characters as far as a mob
just loaded needs. The relations a character can have in play (followers, grapples, drags, carrying, fights, a
player's descriptor) raise until the systems that make them are ported (P5, P6)."""

from __future__ import annotations

from dbat.consts import CON_CLOSE, CON_MENU, NUM_WEARS, act_to, aff_flag, mob_flag, player_flag
from dbat.db.objsave import Crash_delete_crashfile
from dbat.db.players.pfile import save_char
from dbat.dg.dg_handler import extract_script, free_extracted_triggers
from dbat.dg.dg_lookup import char_unregister, obj_unregister
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_absorbing,
    char_get_blocked,
    char_get_blocks,
    char_get_defender,
    char_get_defending,
    char_get_drag,
    char_get_dragged,
    char_get_fighting,
    char_get_grappled,
    char_get_grappling,
    char_get_idnum,
    char_get_in_room,
    char_get_master,
    char_get_mindlink,
    char_get_poisonby,
    char_get_sits,
    char_set_absorbby,
    char_set_absorbing,
    char_set_blocked,
    char_set_blocks,
    char_set_defender,
    char_set_defending,
    char_set_drag,
    char_set_dragged,
    char_set_grap,
    char_set_grappled,
    char_set_grappling,
    char_set_mindlink,
    char_set_poisonby,
    char_set_sits,
    obj_get_fellow_wall,
    obj_get_sitting,
    obj_get_target,
    obj_get_user,
    obj_set_fellow_wall,
    obj_set_posttype,
    obj_set_sitting,
    obj_set_target,
    obj_set_user,
)
from dbat.entities.affect import affect_remove
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_get_carried_by,
    char_get_carrying,
    char_get_mob_vnum,
    char_get_name,
    char_get_original,
    char_is_npc,
    char_mob_flagged,
    char_mob_set,
    char_plr_flagged,
    char_plr_set,
    char_unlink_from_affect_list,
    die_follower,
    mob_index_of,
)
from dbat.entities.iterate import char_followers, each_char, each_desc, each_fighting, first_obj
from dbat.entities.objects import obj_get_vnum, obj_index_of, obj_retire, remove_unique_id
from dbat.entities.relocate import (
    char_from_room,
    obj_from_char,
    obj_from_obj,
    obj_from_room,
    obj_get_posted_to,
    obj_set_posted_to,
    obj_to_char,
    obj_to_room,
    unequip_char,
)
from dbat.entities.room_utils import room_of
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data, obj_data, room_vnum
from dbat.systems.fight import stop_fighting
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.vnum import mob_vnum, obj_vnum
lazy from dbat.commands.misc.techniques import handle_multi_merge
lazy from dbat.commands.wizard.world import do_return
lazy from dbat.net.output import write_to_output

__all__ = ["extract_char", "extract_char_final", "extract_obj", "finish_extractions", "free_char", "free_obj"]


def extract_obj(g: GameWorld, obj: obj_data) -> None:
    """obj, and what it holds, out of the game: gone from where it was and from the lists, and kept (in
    extracted_objects) until the pulse ends, so that whoever still holds it this pulse holds something."""
    if obj.worn_by is not None and unequip_char(g, obj.worn_by, obj.worn_on) is not obj:
        mud_log("SYSERR: Inconsistent worn_by and worn_on pointers!!")
    if obj.in_room is not None:
        obj_from_room(g, obj)
    elif obj.carried_by is not None:
        obj_from_char(g, obj)
    elif obj.in_obj is not None:
        obj_from_obj(g, obj)

    # Get rid of the contents of the object, as well.
    wall = obj_get_fellow_wall(g, obj)
    if wall is not None and obj_get_vnum(g, obj) == obj_vnum(79):
        obj_set_fellow_wall(obj, None)
        obj_set_fellow_wall(wall, None)
        extract_obj(g, wall)
    ch = obj_get_sitting(g, obj)
    if ch is not None:
        obj_set_sitting(obj, None)
        char_set_sits(ch, None)
    obj2 = obj_get_posted_to(g, obj)
    if obj2 is not None and obj.in_obj is None:
        obj_set_posted_to(obj2, None)
        obj_set_posttype(obj2, 0)
        obj_set_posted_to(obj, None)
    if obj_get_target(g, obj) is not None:
        obj_set_target(obj, None)
    if obj_get_user(g, obj) is not None:
        obj_set_user(obj, None)

    while obj.contains:
        inner = g.objects.find(obj.contains.newest())
        assert inner is not None
        extract_obj(g, inner)

    obj_unregister(g, obj)

    if obj.item_number is not None:
        index = obj_index_of(g, obj.item_number)
        assert index is not None
        index.number -= 1

    if obj.script is not None:
        extract_script(g, obj)

    # Gone from the game now, but freed later, so that whoever still holds a pointer to it this pulse holds memory.
    obj_retire(g, obj)
    g.extracted_objects.append(obj)


def free_obj(g: GameWorld, obj: obj_data) -> None:
    """(objects.cpp) What is left of an extracted object, released."""
    remove_unique_id(g, obj)
    if obj.script is not None:
        extract_script(g, obj)
    obj_unregister(g, obj)


def free_extracted_objects(g: GameWorld, vnum: obj_vnum | None) -> None:
    """Releases the objects extracted (of vnum, or all of them)."""
    now = [o for o in g.extracted_objects if o is not None and (vnum is None or o.item_number == vnum)]
    g.extracted_objects = [
        o for o in g.extracted_objects if o is not None and not (vnum is None or o.item_number == vnum)
    ]
    for obj in now:
        free_obj(g, obj)


def free_char(g: GameWorld, ch: char_data) -> None:
    """(characters.cpp) What is left of an extracted character, released."""
    # first: removing an affect can change skills, which live in the player data freed below
    while ch.affected:
        affect_remove(g, ch, ch.affected[0])
    if ch.script is not None:
        extract_script(g, ch)
    if ch.desc is not None:
        ch.desc.character = None
    char_unregister(g, ch)  # if it is the one registered under its id
    g.combat_list.remove(ch.id, ch)
    char_unlink_from_affect_list(g, ch)


def _purge_homing(g: GameWorld, ch: char_data) -> None:
    """(character_utils.cpp) The homing attacks in ch's room that were after ch, or ch's, fly off."""
    r = room_of(g, ch.in_room)
    if r is None:
        return
    for id_ in r.contents.ids():
        obj = g.objects.find(id_)
        if obj is None or obj_get_vnum(g, obj) not in (obj_vnum(80), obj_vnum(81)):
            continue
        if obj_get_target(g, obj) is ch or obj_get_user(g, obj) is ch:
            act(g, "$p @wloses its target and flies off into the distance.@n", True, None, obj, None,
                act_target(act_to.room))  # fmt: skip
            extract_obj(g, obj)


def extract_char_final(g: GameWorld, ch: char_data) -> None:
    """ch out of the world completely, leaving their things behind in their room."""
    if ch.in_room is None:
        mud_log("SYSERR: NOWHERE extracting char {}. ({}, extract_char_final)", char_get_name(ch), "extract.cpp")
        raise SystemExit(1)
    # We're booting the character of someone who has switched so first we need to stuff them back into their own
    # body. This will set ch.desc we're checking below this loop to the proper value.
    if not char_is_npc(ch) and ch.desc is None:
        for d in each_desc(g):
            if d.original is ch:
                do_return(g, nn(d.character), "", 0, 0)
                break

    if ch.desc is not None:
        # This time we're extracting the body someone has switched into (not the body of someone switching as above)
        # so we need to put the switcher back to their own body. If this body is not possessed, the owner won't have
        # a body after the removal so dump them to the main menu.
        if ch.desc.original is not None:
            do_return(g, ch, "", 0, 0)
        else:
            # Now we boot anybody trying to log in with the same character, to help guard against duping.
            # CON_DISCONNECT is used to close a descriptor without extracting the d.character associated with it, for
            # being link-dead, so we want CON_CLOSE to clean everything up.
            for d in each_desc(g):
                if d is ch.desc:
                    continue
                if d.character is not None and char_get_idnum(ch) == char_get_idnum(d.character):
                    d.connected = CON_CLOSE
            ch.desc.connected = CON_MENU
            write_to_output(g, ch.desc, g.config_info.operation.MENU)

    # On with the character's assets...
    if ch.followers or char_get_master(g, ch) is not None:
        die_follower(g, ch)

    chair = char_get_sits(g, ch)
    if chair is not None:
        obj_set_sitting(chair, None)
        char_set_sits(ch, None)

    if char_is_npc(ch) and char_get_mob_vnum(g, ch) == mob_vnum(25) and char_get_original(g, ch) is not None:
        handle_multi_merge(g, ch)
    if not char_is_npc(ch) and ch.clones > 0:
        for clone in each_char(g):
            if char_is_npc(clone) and char_get_mob_vnum(g, clone) == mob_vnum(25) and char_get_original(g, clone) is ch:
                handle_multi_merge(g, clone)

    _purge_homing(g, ch)

    mind = char_get_mindlink(g, ch)
    if mind is not None:
        char_set_mindlink(mind, None)
        char_set_mindlink(ch, None)

    from dbat.commands.act_movement import carry_drop
    from dbat.net.messages import act, act_target

    if (grappling := char_get_grappling(g, ch)) is not None:
        act(g, "@WYou stop grappling with @C$N@W!@n", True, ch, None, grappling, act_target(act_to.actor))
        act(g, "@C$n@W stops grappling with @c$N@W!@n", True, ch, None, grappling, act_target(act_to.room))
        char_set_grap(grappling, -1)
        char_set_grappled(grappling, None)
        char_set_grappling(ch, None)
        char_set_grap(ch, -1)
    if (grappled := char_get_grappled(g, ch)) is not None:
        act(g, "@WYou stop being grappled with by @C$N@W!@n", True, ch, None, grappled, act_target(act_to.actor))
        act(g, "@C$n@W stops being grappled with by @c$N@W!@n", True, ch, None, grappled, act_target(act_to.room))
        char_set_grap(grappled, -1)
        char_set_grappling(grappled, None)
        char_set_grappled(ch, None)
        char_set_grap(ch, -1)

    if char_get_carrying(g, ch) is not None:
        carry_drop(g, ch, 3)
    if (carrier := char_get_carried_by(g, ch)) is not None:
        carry_drop(g, carrier, 3)

    if char_get_poisonby(g, ch) is not None:
        char_set_poisonby(ch, None)

    if (drag := char_get_drag(g, ch)) is not None:
        act(g, "@WYou stop dragging @C$N@W!@n", True, ch, None, drag, act_target(act_to.actor))
        act(g, "@C$n@W stops dragging @c$N@W!@n", True, ch, None, drag, act_target(act_to.room))
        char_set_dragged(drag, None)
        char_set_drag(ch, None)
    if (dragger := char_get_dragged(g, ch)) is not None:
        act(g, "@WYou stop being dragged by @C$N@W!@n", True, ch, None, dragger, act_target(act_to.actor))
        act(g, "@C$n@W stops being dragged by @c$N@W!@n", True, ch, None, dragger, act_target(act_to.room))
        char_set_drag(dragger, None)
        char_set_dragged(ch, None)

    if (defender := char_get_defender(g, ch)) is not None:
        char_set_defending(defender, None)
        char_set_defender(ch, None)
    if (defending := char_get_defending(g, ch)) is not None:
        char_set_defender(defending, None)
        char_set_defending(ch, None)

    if (blocked := char_get_blocked(g, ch)) is not None:
        char_set_blocks(blocked, None)
        char_set_blocked(ch, None)
    if (blocks := char_get_blocks(g, ch)) is not None:
        char_set_blocked(blocks, None)
        char_set_blocks(ch, None)
    if (absorbing := char_get_absorbing(g, ch)) is not None:
        char_set_absorbby(absorbing, None)
        char_set_absorbing(ch, None)
    if (absorbby := char_get_absorbby(g, ch)) is not None:
        char_set_absorbing(absorbby, None)
        char_set_absorbby(ch, None)

    # transfer objects to room, if any
    while ch.carrying:
        obj = g.objects.find(ch.carrying.newest())
        assert obj is not None
        obj_from_char(g, obj)
        obj_to_room(g, obj, ch.in_room)

    # transfer equipment to room, if any
    for i in range(NUM_WEARS):
        if ch.equipment[i] is not None:
            obj_to_room(g, unequip_char(g, ch, i), ch.in_room)

    if char_get_fighting(g, ch) is not None:
        stop_fighting(g, ch)

    for k in each_fighting(g):
        if char_get_fighting(g, k) is ch:
            stop_fighting(g, k)

    char_from_room(g, ch)

    if char_is_npc(ch):
        index = mob_index_of(g, ch.nr) if ch.nr is not None else None
        if index is not None:  # prototyped, and still is
            index.number -= 1
        ch.mob_specials.memory.clear()  # clearMemory()
        if ch.script is not None:
            extract_script(g, ch)
        ch.memory = None  # extract_script_mem()
    else:
        save_char(g, ch)
        Crash_delete_crashfile(ch)

    # If there's a descriptor, they're in the menu now: out of the game, and not to be found by id, until they
    # enter it again.
    if char_is_npc(ch) or ch.desc is None:
        free_char(g, ch)
    else:
        char_unregister(g, ch)


def extract_char(g: GameWorld, ch: char_data) -> None:
    """Marks ch to be taken out of the world when the pulse's extractions are finished (finish_extractions()), with
    their charmed followers in the room, whose things they take. Characters stay on the list until then, so that
    loops over it aren't confused."""
    if char_is_npc(ch):
        if char_mob_flagged(ch, mob_flag.notdeadyet):
            return
        char_mob_set(ch, mob_flag.notdeadyet, True)
    else:
        if char_plr_flagged(ch, player_flag.notdeadyet):
            return
        char_plr_set(ch, player_flag.notdeadyet, True)

    for fol in char_followers(g, ch):
        if (
            char_is_npc(fol)
            and char_aff_flagged(fol, aff_flag.charm)
            and (char_get_in_room(fol) == char_get_in_room(ch) or char_get_in_room(ch) == room_vnum(1))
        ):
            # transfer objects to char, if any
            while (obj := first_obj(g, fol.carrying)) is not None:
                obj_from_char(g, obj)
                obj_to_char(g, obj, ch)
            # transfer equipment to char, if any
            for i in range(NUM_WEARS):
                if fol.equipment[i] is not None:
                    obj_to_char(g, nn(unequip_char(g, fol, i)), ch)
            extract_char(g, fol)

    g.extractions_pending += 1


def finish_extractions(g: GameWorld) -> None:
    free_extracted_triggers(g)
    _finish_character_extractions(g)
    free_extracted_objects(g, None)


def _finish_character_extractions(g: GameWorld) -> None:
    if g.extractions_pending < 0:
        mud_log("SYSERR: Negative ({:d}) extractions pending.", g.extractions_pending)

    for _, vict in list(g.characters.visit()):
        if not g.extractions_pending:
            break
        if char_mob_flagged(vict, mob_flag.notdeadyet):
            char_mob_set(vict, mob_flag.notdeadyet, False)
        elif char_plr_flagged(vict, player_flag.notdeadyet):
            char_plr_set(vict, player_flag.notdeadyet, False)
        else:
            continue
        char_unlink_from_affect_list(g, vict)
        extract_char_final(g, vict)  # which frees it, unregistering it
        g.extractions_pending -= 1

    if g.extractions_pending > 0:
        mud_log("SYSERR: Couldn't find {:d} extractions as counted.", g.extractions_pending)
    g.extractions_pending = 0
