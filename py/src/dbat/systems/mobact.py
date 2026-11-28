"""What mobs do on their own, as libs/dbat/src/systems/mobact.cpp: mobile_activity() each mob pulse, the taunts mobs
make in a fight, and the mob memory routines."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.act_item import perform_get_from_room
from dbat.commands.act_movement import perform_move
from dbat.commands.command import acmd
from dbat.consts import (
    ITEM_BED,
    NUM_OF_DIRS,
    POS_SLEEPING,
    POS_STANDING,
    SKILL_HIDE,
    SKILL_MOVE_SILENTLY,
    SKILL_SLEIGHT_OF_HAND,
    act_to,
    aff_flag,
    extra_flag,
    mob_flag,
    player_flag,
    pref_flag,
    room_flag,
    shop_flag,
)
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_aggtimer,
    char_get_alias,
    char_get_alignment,
    char_get_fighting,
    char_get_gold,
    char_get_idnum,
    char_get_in_room,
    char_get_lastpl,
    char_get_mob_specials_memory,
    char_get_nr,
    char_get_position,
    char_set_aggtimer,
    char_set_gold,
    char_set_lastpl,
    obj_get_cost,
    obj_get_type_flag,
    obj_get_user,
    shop_get_keeper,
)
from dbat.entities.character_utils import (
    block_calc,
    char_aff_flagged,
    char_can_get_obj,
    char_can_go,
    char_can_see,
    char_get_exit,
    char_get_level,
    char_get_mob_spec,
    char_get_mob_vnum,
    char_get_name,
    char_get_original,
    char_get_skill,
    char_is_affected,
    char_is_android,
    char_is_awake,
    char_is_humanoid,
    char_is_kabito,
    char_is_mob,
    char_is_npc,
    char_mob_flagged,
    char_mob_set,
    char_plr_flagged,
    char_prf_flagged,
    getCurPL,
    getEffMaxPL,
    mob_index_of,
)
from dbat.entities.extract import extract_obj
from dbat.entities.game_world import game_now
from dbat.entities.iterate import char_inventory, each_char, room_contents, room_people
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import obj_get_posted_to
from dbat.entities.room_utils import room_contents_slot, room_flagged, room_get_zone, room_sunken
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data, obj_data, obj_vnum, shop_data
from dbat.systems.shop import ok_shop_room, shop_producing
from dbat.systems.spec_procs import npc_steal, shop_keeper
from dbat.systems.spells import roll_skill
from dbat.util.cint import cdiv, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import axion_dice, rand_number
from dbat.vnum import raw_or_none

__all__ = ["clearMemory", "mobile_activity", "remember"]


def _player_present(g: GameWorld, ch: char_data) -> bool:
    if not char_get_in_room(ch):
        return False
    found = False
    for vict in room_people(g, char_get_in_room(ch)):
        if not char_is_npc(vict):
            found = True
    return found


_SCAVENGE_LINES = (
    "$n@W says, '@CFinders keepers, losers weepers.@W'@n",
    "$n@W says, '@CPeople always leaving their garbage JUST LYING AROUND. The nerve....@W'@n",
    "$n@W says, '@CWho would leave this here? Oh well..@W'@n",
    "$n@W says, '@CI always wanted one of these.@W'@n",
    "$n@W looks around quickly to see if anyone is paying attention.@n",
)


def _do(g: GameWorld, ch: char_data, command: str, arg: str) -> None:
    acmd(command)(g, ch, arg, 0, 0)


def mobile_activity(g: GameWorld) -> None:
    for ch in each_char(g):
        if not char_is_mob(g, ch):
            continue

        # Examine call for special procedure
        if char_mob_flagged(ch, mob_flag.spec) and not g.no_specials:
            index = nn(mob_index_of(g, char_get_nr(ch)))
            if index.func is None:
                mud_log(str_format("SYSERR: {} (#{:d}): Attempting to call non-existing mob function.",
                                   char_get_name(ch), raw_or_none(char_get_mob_vnum(g, ch))))  # fmt: skip
                char_mob_set(ch, mob_flag.spec, False)
            elif index.func(g, ch, ch, 0, ""):  # type: ignore[operator]
                continue  # go to next char

        # If the mob has no specproc, do the default actions
        if not char_is_awake(ch):
            continue

        # Scavenger (picking up objects)
        if (
            char_is_humanoid(ch)
            and not char_get_fighting(g, ch)
            and char_is_awake(ch)
            and not char_mob_flagged(ch, mob_flag.noscavenger)
            and not char_mob_flagged(ch, mob_flag.nokill)
            and (not _player_present(g, ch) or axion_dice(g, 0) > 118)
            and room_contents_slot(g, char_get_in_room(ch))
            and rand_number(g, 1, 100) >= 95
        ):
            max_ = 1
            best_obj: obj_data | None = None
            for obj in room_contents(g, char_get_in_room(ch)):
                if char_can_get_obj(g, ch, obj) and obj_get_cost(obj) > max_:
                    best_obj = obj
                    max_ = obj_get_cost(obj)
            if (
                best_obj is not None
                and char_can_get_obj(g, ch, best_obj)
                and obj_get_type_flag(best_obj) != ITEM_BED
                and not obj_get_posted_to(g, best_obj)
                and not obj_extra_flagged(best_obj, extra_flag.nopickup)
            ):
                act(g, _SCAVENGE_LINES[rand_number(g, 1, 5) - 1], True, ch, None, None, act_target(act_to.room))
                perform_get_from_room(g, ch, best_obj)

        # Mob Movement
        if (
            not char_mob_flagged(ch, mob_flag.sentinel)
            and char_get_position(ch) == POS_STANDING
            and not char_get_fighting(g, ch)
            and not char_aff_flagged(ch, aff_flag.tamed)
            and not char_get_absorbby(g, ch)
        ):
            door = rand_number(g, 0, 18)
            if (
                door < NUM_OF_DIRS
                and char_can_go(g, ch, door)
                and not room_flagged(g, nn(char_get_exit(g, ch, door)).to_room, room_flag.nomob)
                and not room_flagged(g, nn(char_get_exit(g, ch, door)).to_room, room_flag.death)
                and (
                    not char_mob_flagged(ch, mob_flag.stay_zone)
                    or room_get_zone(g, nn(char_get_exit(g, ch, door)).to_room)
                    == room_get_zone(g, char_get_in_room(ch))
                )
                and rand_number(g, 1, 2) == 2
                and not char_is_affected(ch, aff_flag.paralyze)
                and block_calc(g, ch)
            ):
                perform_move(g, ch, door, True)

        # RESPOND TO A HUGE ATTACK
        for hugeatk in room_contents(g, char_get_in_room(ch)):
            if char_get_fighting(g, ch):
                continue
            if char_mob_flagged(ch, mob_flag.nokill):
                continue
            if obj_get_vnum(g, hugeatk) in (obj_vnum(82), obj_vnum(83)):
                user = obj_get_user(g, hugeatk)
                if user is not None:
                    act(g, "@W$n@R leaps at @C$N@R desperately!@n", True, ch, None, user, act_target(act_to.room))
                    act(g, "@W$n@R leaps at YOU desperately!@n", True, ch, None, user, act_target(act_to.vict))
                    _do(g, ch, "do_punch" if char_is_humanoid(ch) else "do_bite", char_get_name(user))

        # Aggressive Mobs
        if char_mob_flagged(ch, mob_flag.aggressive) and not char_is_affected(ch, aff_flag.paralyze):
            spot_roll = rand_number(g, 1, char_get_level(ch) + 10)
            for vict in room_people(g, char_get_in_room(ch)):
                if (
                    vict is ch
                    or char_get_fighting(g, ch)
                    or not char_can_see(g, ch, vict)
                    or char_is_npc(vict)
                    or char_prf_flagged(g, vict, pref_flag.nohassle)
                    or (char_mob_flagged(ch, mob_flag.aggr_evil) and char_get_alignment(vict) < 50)
                    or (char_mob_flagged(ch, mob_flag.aggr_good) and char_get_alignment(vict) > -50)
                    or char_get_level(vict) < 5
                    or (char_aff_flagged(vict, aff_flag.hide) and char_get_skill(vict, SKILL_HIDE) > spot_roll)
                    or (
                        char_aff_flagged(vict, aff_flag.sneak) and char_get_skill(vict, SKILL_MOVE_SILENTLY) > spot_roll
                    )
                ):
                    continue
                elif char_get_aggtimer(ch) < 8:
                    char_set_aggtimer(ch, char_get_aggtimer(ch) + 1)
                    continue

                char_set_aggtimer(ch, 0)
                tar = char_get_name(vict)
                unseen = char_aff_flagged(vict, aff_flag.hide) or char_aff_flagged(vict, aff_flag.sneak)
                if char_is_humanoid(ch):
                    if not unseen:
                        act(g, "@w'I am going to get you!' @C$n@w shouts at you!@n", True, ch, None, vict,
                            act_target(act_to.vict))  # fmt: skip
                        act(g, "@w'I am going to get you!' @C$n@w shouts at @c$N@w!@n", True, ch, None, vict,
                            act_target(act_to.notvict))  # fmt: skip
                    else:
                        act(g, "@C$n@w notices YOU.\n@w'I am going to get you!' @C$n@w shouts at you!@n", True, ch,
                            None, vict, act_target(act_to.vict))  # fmt: skip
                        act(g, "@C$n@w notices @c$N@w.\n@w'I am going to get you!' @C$n@w shouts at @c$N@w!@n", True,
                            ch, None, vict, act_target(act_to.notvict))  # fmt: skip
                    if (
                        char_aff_flagged(vict, aff_flag.flying)
                        and not char_aff_flagged(ch, aff_flag.flying)
                        and char_is_humanoid(ch)
                        and char_get_level(ch) > 10
                    ):
                        _do(g, ch, "do_fly", "")
                        continue
                    if not char_aff_flagged(vict, aff_flag.flying) and char_aff_flagged(ch, aff_flag.flying):
                        _do(g, ch, "do_fly", "")
                        continue
                    _do(g, ch, "do_punch", tar)
                if not char_is_humanoid(ch):
                    # quirk: the first test is for a humanoid, which this isn't, so it never passes
                    if (
                        char_aff_flagged(vict, aff_flag.flying)
                        and not char_aff_flagged(ch, aff_flag.flying)
                        and char_is_humanoid(ch)
                        and char_get_level(ch) > 10
                    ):
                        _do(g, ch, "do_fly", "")
                        continue
                    if not char_aff_flagged(vict, aff_flag.flying) and char_aff_flagged(ch, aff_flag.flying):
                        _do(g, ch, "do_fly", "")
                        continue
                    if not unseen:
                        act(g, "@C$n @wgrowls viciously at you!@n", True, ch, None, vict, act_target(act_to.vict))
                        act(g, "@C$n @wgrowls viciously at @c$N@w!@n", True, ch, None, vict,
                            act_target(act_to.notvict))  # fmt: skip
                    else:
                        act(g, "@C$n@w notices YOU.\n@C$n @wgrowls viciously at you!@n", True, ch, None, vict,
                            act_target(act_to.vict))  # fmt: skip
                        act(g, "@C$n@w notices @c$N@w.\n@C$n @wgrowls viciously at @c$N@w!@n", True, ch, None, vict,
                            act_target(act_to.notvict))  # fmt: skip
                    _do(g, ch, "do_bite", tar)
                break  # found

        original = char_get_original(g, ch)
        if original is not None and rand_number(g, 1, 5) >= 4:
            targ = char_get_fighting(g, original)
            if targ is not None and not char_get_fighting(g, ch):
                target = char_get_alias(targ)
                if rand_number(g, 1, 5) >= 4:
                    _do(g, ch, "do_kick", target)
                elif rand_number(g, 1, 5) >= 4:
                    _do(g, ch, "do_elbow", target)
                else:
                    _do(g, ch, "do_punch", target)

        # The C++'s "Be helpful" and "Help those under attack!" are here, both disabled by a false first test, so
        # neither does anything (not even roll a die).

        # Absorb protection
        if char_get_absorbby(g, ch) and rand_number(g, 1, 3) == 3:
            _do(g, ch, "do_escape", "")
        if char_get_position(ch) == POS_SLEEPING and rand_number(g, 1, 3) == 3:
            _do(g, ch, "do_wake", "")

        # Shopkeep 24-hour Purge
        if char_get_mob_spec(g, ch) is shop_keeper:
            diff = game_now(g) - char_get_lastpl(ch)
            if diff > 86400:
                shopnr: shop_data | None = None
                char_set_lastpl(ch, game_now(g))
                for shop in g.shops.all():
                    if shop_get_keeper(shop) == char_get_nr(ch):
                        shopnr = shop
                for sobj in char_inventory(g, ch):
                    if shopnr is not None and not shop_producing(
                        g, sobj, shopnr
                    ):  # a builder can take a keeper's shop away
                        char_set_gold(ch, char_get_gold(ch) + obj_get_cost(sobj))
                        extract_obj(g, sobj)

        # Mob Memory
        if (
            char_is_humanoid(ch)
            and char_get_mob_specials_memory(ch)
            and not char_mob_flagged(ch, mob_flag.dummy)
            and not char_is_affected(ch, aff_flag.paralyze)
        ):
            for vict in room_people(g, char_get_in_room(ch)):
                if char_is_npc(vict) or not char_can_see(g, ch, vict) or char_prf_flagged(g, vict, pref_flag.nohassle):
                    continue
                if char_get_fighting(g, ch):
                    continue
                if getCurPL(g, ch) <= cdiv(getEffMaxPL(g, ch), 100):
                    continue
                if char_get_mob_specials_memory(ch).contains(char_get_idnum(vict)):
                    act(g, "'Hey!  You're the fiend that attacked me!!!', exclaims $n.", False, ch, None, None,
                        act_target(act_to.room))  # fmt: skip
                    _do(g, ch, "do_punch", char_get_name(vict))
                    break  # found

        if char_get_fighting(g, ch) and rand_number(g, 1, 30) >= 25:
            _mob_taunt(g, ch)

        # Helper Mobs
        if (
            char_mob_flagged(ch, mob_flag.helper)
            and not char_aff_flagged(ch, aff_flag.blind)
            and not char_aff_flagged(ch, aff_flag.charm)
        ):
            for vict in room_people(g, char_get_in_room(ch)):
                foe = char_get_fighting(g, vict)
                if ch is vict or not char_is_npc(vict) or foe is None:
                    continue
                if char_is_npc(foe) or ch is foe:
                    continue
                if char_is_humanoid(vict):
                    act(g, "$n jumps to the aid of $N!", False, ch, None, vict, act_target(act_to.room))
                    _do(g, ch, "do_punch", char_get_name(foe))
                    break  # found

        # Add new mobile actions here

        if char_is_kabito(ch):
            found = False
            # Is there a shopkeeper around?
            for vict in room_people(g, char_get_in_room(ch)):
                if found:
                    break
                if char_get_mob_spec(g, vict) is shop_keeper:
                    # Ok, vict is a shop keeper. Which shop is his?
                    shop = next((s for s in g.shops.all() if shop_get_keeper(s) == char_get_nr(vict)), None)
                    # Is the shopkeeper in his shop? Does the shopkeeper prevent stealing?
                    if (
                        shop is not None
                        and ok_shop_room(g, shop, char_get_in_room(vict))
                        and not shop.bitvector.test(shop_flag.allow_steal)
                    ):
                        found = True
                # Note: found will be true if there the character is in a shop where the shopkeeper present who
                # doesn't allow stealing. Don't bother running the next loop, since we can't steal from anyone anyway.
            for vict in room_people(g, char_get_in_room(ch)):
                if found:
                    break
                if vict is ch:
                    continue
                if char_mob_flagged(ch, mob_flag.wimpy) and char_is_awake(vict):
                    continue
                if not char_is_humanoid(vict):
                    continue
                if char_is_npc(vict) and char_mob_flagged(vict, mob_flag.nokill):
                    continue
                if char_get_mob_vnum(g, ch) == char_get_mob_vnum(g, vict):
                    continue
                if char_get_level(ch) >= char_get_level(vict) and roll_skill(g, ch, SKILL_SLEIGHT_OF_HAND):
                    npc_steal(g, ch, vict)
                    found = True


# The taunts, as (what the room sees, what the victim sees), the last one each switch's default.
_ANIMAL_TAUNTS = (
    ("@C$n@W growls viciously at @c$N@W!@n", "@C$n@W growls viciously at you!@n"),
    ("@C$n@W snaps $s jaws at @c$N@W!@n", "@C$n@W snaps $s jaws at you!@n"),
    ("@C$n@W is panting heavily from $s struggle with @c$N@W!@n", "@C$n@W is panting heavily from $s struggle with you!@n"),
    ("@C$n@W circles around @c$N@W trying to get a better position!@n", "@C$n@W circles around you trying to find a weak spot!@n"),
    ("@C$n@W jumps up slightly in an attempt to threaten @c$N@W!@n", "@C$n@W jumps up slightly in an attempt to threaten you!@n"),
    ("@C$n@W turns sideways while facing @c$N@W in an attempt to appear larger and more threatening!@n",
     "@C$n@W turns sideways while facing you in an attempt to appear larger and more threatening!@n"),
    ("@C$n@W roars with the full power of its lungs at @c$N@W!@n", "@C$n@W roars with the full power of its lungs at you!@n"),
    ("@C$n@W staggers from the strain of fighting.@n", "@C$n@W staggers from the strain of fighting.@n"),
    ("@C$n@W slumps down for a moment before regaining $s guard against @c$N@W!@n",
     "@C$n@W slumps down for a moment before regaining $s guard against you!@n"),
    ("@C$n's@W eyes dart around as $e seems to look for safe places to run.@n",
     "@C$n's@W eyes dart around as $e seems to look for safe places to run.@n"),
    ("@C$n@W jumps past @c$N@W before turning and facing $M again!@n", "@C$n@W jumps past you before turning and facing you again!@n"),
    ("@C$n@W watches @c$N@W with a threatening gaze while $e looks for a weakness!@n",
     "@C$n@W watches you with a threatening gaze while $e looks for a weakness!@n"),
)  # fmt: skip

_UNDERWATER_TAUNTS = (
    ("@C$n@W snaps $s jaws at @c$N@W which causes a torrent of bubbles to float upward!@n",
     "@C$n@W snaps $s jaws at you which causes a torrent of bubbles to float upward!@n"),
    ("@C$n@W thrashes around in the water!@n", "@C$n@W thrashes around in the water!@n"),
    ("@C$n@W swims past @c$N@W before turning and facing $M again!@n", "@C$n@W swims past you before turning and facing you again!@n"),
    ("@C$n@W begins to slowly circle @c$N@W while looking for an opening!@n",
     "@C$n@W begins to slowly circle you while looking for an opening!@n"),
    ("@C$n@W swims backward in an attempt to gain a safe distance from @C$N's@W aggression.@n",
     "@C$n@W swims backward in an attempt to gain a safe distance from you.@n"),
    ("@C$n@W swims toward the side of @C$N@W in an attempt to flank $M!@n", "@C$n@W swims toward the side of you in an attempt to flank you!@n"),
    ("@C$n@W swims upward before darting down past @c$N@W!@n", "@C$n@W swims upward before darting down past you!@n"),
)  # fmt: skip

_FLYING_TAUNTS = (
    ("@C$n@W flies around @c$N@W slowly while looking for an opening!@n", "@C$n@W flies around you slowly while looking for an opening!@n"),
    ("@C$n@W floats slowly while scowling at @c$N@W!@n", "@C$n@W floats slowly while scowling at you!@n"),
    ("@C$n@W spits at @c$N@W!@n", "@C$n@W spits at you!@n"),
    ("@C$n@W looks at @c$N@W as if $e is weighing $s options.@n", "@C$n@W looks at you as if $e is weighing $s options.@n"),
    ("@C$n@W scowls at @c$N@W while changing $s position carefully!@n", "@C$n@W scowls at you while changing $s position carefully!@n"),
    ("@C$n@W flips backward a short way away from @c$N@W!@n", "@C$n@W flips backward a short way away from you!@n"),
    ("@C$n@W moves slowly to the side of @c$N@W while watching $M carefully.@n",
     "@C$n@W moves slowly to the side of you while watching you carefully.@n"),
    ("@C$n@W flexes $s arms in an attempt to threaten @C$N@W.@n", "@C$n@W flexes $s arms threaten in an attempt to threaten you@W.@n"),
    ("@C$n@W raises an arm in front of $s body as a defense.@n", "@C$n@W raises an arm in front of $s body as a defense.@n"),
    ("@C$n@W feints a punch toward @c$N@W that misses by a mile.@n", "@C$n@W feints a punch toward you that misses by a mile.@n"),
)  # fmt: skip

_ANDROID_SPARKS = (
    "@C$n@W has sparks come off them that land on @c$N@W!@n@n",
    "@C$n@W has sparks come off them that land on you!@n",
)

_STANDING_TAUNTS = (
    ("@C$n@W shuffles around @c$N@W slowly while looking for an opening!@n", "@C$n@W shuffles around you slowly while looking for an opening!@n"),
    ("@C$n@W scowls @c$N@W!@n", "@C$n@W scowls at you!@n"),
    ("@C$n@W spits at @c$N@W!@n", "@C$n@W spits at you!@n"),  # an android's are _ANDROID_SPARKS
    ("@C$n@W looks at @c$N@W as if $e is weighing $s options.@n", "@C$n@W looks at you as if $e is weighing $s options.@n"),
    ("@C$n@W scowls at @c$N@W while changing $s position carefully!@n", "@C$n@W scowls at you while changing $s position carefully!@n"),
    ("@C$n@W flips backward a short way away from @c$N@W!@n", "@C$n@W flips backward a short way away from you!@n"),
    ("@C$n@W moves slowly to the side of @c$N@W while watching $M carefully.@n",
     "@C$n@W moves slowly to the side of you while watching you carefully.@n"),
    ("@C$n@W crouches down cautiously.@n", "@C$n@W crouches down cautiously.@n"),
    ("@C$n@W moves $s feet slowly to achieve a better balance.@n", "@C$n@W moves $s feet slowly to achieve a better balance.@n"),
    ("@C$n@W leaps to a more defensible spot.@n", "@C$n@W leaps to a more defensible spot.@n"),
    ("@C$n@W runs a short distance away before skidding to a halt and resuming $s fighting stance.@n",
     "@C$n@W runs a short distance away before skidding to a halt and resuming $s fighting stance.@n"),
    ("@C$n@W stands up to $s full height and glares at @C$N@W with burning eyes.@n",
     "@C$n@W stands up to $s full height and glares at you with intense burning eyes.@n"),
    ("@C$n@W feints a punch toward @c$N@W that misses by a mile.@n", "@C$n@W feints a punch toward you that misses by a mile.@n"),
)  # fmt: skip


def _taunt(g: GameWorld, ch: char_data, vict: char_data, lines: tuple[str, str]) -> None:
    act(g, lines[0], True, ch, None, vict, act_target(act_to.notvict))
    act(g, lines[1], True, ch, None, vict, act_target(act_to.vict))


def _mob_taunt(g: GameWorld, ch: char_data) -> None:
    """This handles NPCs taunting opponents or reacting to combat."""
    if room_flagged(g, char_get_in_room(ch), room_flag.space):  # In space.... nobody cares.
        return
    vict = char_get_fighting(g, ch)
    if vict is None:  # The NPC is not fighting. Error. ABORT!
        return

    if not char_is_humanoid(ch) and not room_sunken(g, char_get_in_room(ch)):
        # They are an animal and they are not in the water.
        _taunt(g, ch, vict, _ANIMAL_TAUNTS[rand_number(g, 1, 12) - 1])
    elif not char_is_humanoid(ch):  # Animal under water
        _taunt(g, ch, vict, _UNDERWATER_TAUNTS[rand_number(g, 1, 7) - 1])
    elif not char_mob_flagged(ch, mob_flag.dummy):  # They are intelligent
        message = rand_number(g, 1, 10)
        if not room_sunken(g, char_get_in_room(ch)):
            if char_aff_flagged(ch, aff_flag.flying):  # They are flying
                _taunt(g, ch, vict, _FLYING_TAUNTS[message - 1])
            else:  # They are not flying.
                message = rand_number(g, 1, 13)
                if message == 3 and char_is_android(ch):
                    _taunt(g, ch, vict, _ANDROID_SPARKS)
                else:
                    _taunt(g, ch, vict, _STANDING_TAUNTS[message - 1])


# Mob Memory Routines


def remember(g: GameWorld, ch: char_data, victim: char_data) -> None:
    """make ch remember victim"""
    if not char_is_npc(ch) or char_is_npc(victim) or char_prf_flagged(g, victim, pref_flag.nohassle):
        return

    present = ch.mob_specials.memory.contains(char_get_idnum(victim))
    if not present and not char_mob_flagged(ch, mob_flag.spar) and not char_plr_flagged(victim, player_flag.spar):
        ch.mob_specials.memory.add(char_get_idnum(victim))


def clearMemory(ch: char_data) -> None:
    """erase ch's memory"""
    ch.mob_specials.memory.clear()
