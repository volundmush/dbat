"""The special beams, as libs/dbat/src/commands/offense/special_beams.cpp."""

# ruff: noqa: E501 - made from the C++ one for one


from __future__ import annotations

from dbat.commands.command import ported
from dbat.commands.offense.ki_attack import ki_absorb, ki_attack, ki_outcome, ki_shot, perform_ki_attack
from dbat.consts import (
    BONUS_FIREPRONE,
    BONUS_FIREPROOF,
    PULSE_3SEC,
    SKILL_DEATHBEAM,
    SKILL_HONOO,
    SKILL_KOUSENGAN,
    SKILL_PSYBLAST,
    SKILL_SBC,
    act_to,
    aff_flag,
)
from dbat.entities.accessors import char_get_bonuses, char_get_charge, char_get_in_room, char_set_charge, char_set_wait
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_aff_set,
    char_get_skill,
    char_get_skills_perf,
    char_is_demon,
    decCurLF,
    getCurPL,
    pcost,
    send_to_char,
)
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import room_get_geffect, room_set_geffect
from dbat.net.messages import act, act_msgs, act_target, send_to_room
from dbat.structs import GameWorld, char_data, obj_vnum
from dbat.systems.combat import calc_critical, check_ruby, damtype, hurt
from dbat.systems.techniques import tech_handle_burn
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, nn
from dbat.util.rng import rand_number

__all__ = ["do_deathbeam", "do_honoo", "do_kousengan", "do_psyblast", "do_sbc"]


def honoo_flames(s: ki_shot, hitspot: int) -> int:
    if check_ruby(s.g, s.ch):
        s.dmg = int(s.dmg + s.dmg * 0.2)
    if char_get_bonuses(nn(s.vict), BONUS_FIREPROOF):
        s.dmg = int(s.dmg - s.dmg * 0.4)
    elif char_get_bonuses(nn(s.vict), BONUS_FIREPRONE):
        s.dmg = int(s.dmg + s.dmg * 0.4)
    char_aff_set(nn(s.vict), aff_flag.ashed, True)
    return hitspot


def honoo_burn(s: ki_shot) -> None:
    tech_handle_burn(s.g, s.ch, nn(s.vict), 3)


def honoo_evaporate(s: ki_shot) -> None:
    here = char_get_in_room(s.ch)
    if room_get_geffect(s.g, here) < -1:
        send_to_room(s.g, here, "The water surrounding the area evaporates some!\r\n")
        room_set_geffect(s.g, here, room_get_geffect(s.g, here) + 1)
    elif room_get_geffect(s.g, here) == -1:
        send_to_room(s.g, here, "The water surrounding the area evaporates completely away!\r\n")
        room_set_geffect(s.g, here, 0)


def honoo_paid(s: ki_shot, how: ki_outcome) -> None:
    if how == ki_outcome.spent:
        honoo_evaporate(s)
    elif how == ki_outcome.hit:
        honoo_evaporate(s)
        char_aff_set(nn(s.vict), aff_flag.ashed, False)


def honoo_finish(s: ki_shot, how: ki_outcome) -> None:
    if how != ki_outcome.spent and how != ki_outcome.hit:
        honoo_evaporate(s)


def honoo_at_object(s: ki_shot) -> bool:
    g = s.g
    s.dmg = cdiv(damtype(g, s.ch, 21, s.skill, s.attperc), 10)
    if obj_get_vnum(g, s.obj) == obj_vnum(79):
        s.dmg *= 3
    act(g, s.attack.obj_to_char, False, s.ch, s.obj, None, act_target(act_to.actor))
    act(g, s.attack.obj_to_room, False, s.ch, s.obj, None, act_target(act_to.room))
    hurt(g, 0, 0, s.ch, None, s.obj, s.dmg, 0)
    pcost(g, s.ch, s.attperc, 0)
    return True


def psychic_blast_mind(s: ki_shot) -> None:
    g = s.g
    vict = nn(s.vict)
    if char_get_charge(vict) > 0 and rand_number(g, 1, 3) == 2:
        char_set_charge(vict, char_get_charge(vict) - cdiv(s.dmg, 5))
        if char_get_charge(vict) < 0:
            char_set_charge(vict, 0)
        send_to_char(g, vict, "@RYou lose some of your charged ki!@n\r\n")
    if (
        not char_aff_flagged(vict, aff_flag.shocked)
        and rand_number(g, 1, 4) == 4
        and not char_aff_flagged(vict, aff_flag.sanctuary)
    ):
        act(g, "@MYour mind has been shocked!@n", True, vict, None, None, act_target(act_to.actor))
        act(g, "@M$n@m's mind has been shocked!@n", True, vict, None, None, act_target(act_to.room))
        char_aff_set(vict, aff_flag.shocked, True)


def sure_shot(s: ki_shot, prob: int) -> int:
    prob += 15
    return prob


def kousengan_sanctuary(s: ki_shot) -> None:
    if char_aff_flagged(nn(s.vict), aff_flag.sanctuary):
        s.dmg = int(long_double_times(s.dmg, calc_critical(s.g, s.ch, 1)))


def kousengan_burn(s: ki_shot) -> None:
    if (
        not char_aff_flagged(nn(s.vict), aff_flag.burned)
        and rand_number(s.g, 1, 4) == 3
        and not char_is_demon(nn(s.vict))
    ):
        send_to_char(s.g, nn(s.vict), "@RYou are burned by the attack!@n\r\n")
        send_to_char(s.g, s.ch, "@RThey are burned by the attack!@n\r\n")
        char_aff_set(nn(s.vict), aff_flag.burned, True)


def deathbeam_life_force(s: ki_shot) -> None:
    skill = char_get_skill(s.ch, SKILL_DEATHBEAM)
    if getCurPL(s.g, nn(s.vict)) < 2:
        return
    if skill >= 100:
        decCurLF(s.g, nn(s.vict), int(s.dmg * 0.4), -1)
    elif skill >= 60:
        decCurLF(s.g, nn(s.vict), int(s.dmg * 0.2), -1)
    elif skill >= 40:
        decCurLF(s.g, nn(s.vict), int(s.dmg * 0.05), -1)


def deathbeam_wait(s: ki_shot, how: ki_outcome) -> None:
    if char_get_skills_perf(s.ch, SKILL_DEATHBEAM) == 3:
        char_set_wait(s.ch, PULSE_3SEC)


HONOO = ki_attack(
    skill=SKILL_HONOO,
    name="Honoo",
    damtype=21,
    attperc=0.125,
    minimum=0.1,
    cooldown=6,
    needs_arms=False,
    perfection=True,
    absorb=ki_absorb.costs_one,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your honoo!@n",
        "@WYou move quickly and block @C$n's@W honoo!@n",
        "@C$N@W moves quickly and blocks @c$n's@W honoo!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your honoo, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W honoo, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W honoo, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your honoo misses, flying through the air harmlessly!@n",
        "@C$n@W fires a honoo at you, but misses!@n ",
        "@c$n@W fires a honoo at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your honoo misses, flying through the air harmlessly!@n",
        "@C$n@W fires a honoo at you, but misses!@n",
        "@c$n@W fires a honoo at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou gather your charged ki and bring it up into your throat while mixing it with the air in your lungs. You grin evily at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from your lips! @c$N@W's body is engulfed!@n",
            "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s lungs. $e grins evily at you before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! YOUR body is engulfed!@n",
            "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s lungs. $e grins evily at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! @c$N@W's body is engulfed!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki and bring it up into your throat while mixing it with the air in your lungs. You grin evily at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from your lips! @c$N@W's face is engulfed!@n",
            "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s lungs. $e grins evily at you before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! YOUR face is engulfed!@n",
            "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s lungs. $e grins evily at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! @c$N@W's face is engulfed!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki and bring it up into your throat while mixing it with the air in your lungs. You grin evily at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from your lips! @c$N@W's gut is engulfed!@n",
            "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s lungs. $e grins evily at you before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! YOUR gut is engulfed!@n",
            "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s lungs. $e grins evily at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! @c$N@W's gut is engulfed!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki and bring it up into your throat while mixing it with the air in your lungs. You grin evily at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from your lips! @c$N@W's arm is engulfed!@n",
            "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s lungs. $e grins evily at you before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! YOUR arm is engulfed!@n",
            "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s lungs. $e grins evily at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! @c$N@W's arm is engulfed!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki and bring it up into your throat while mixing it with the air in your lungs. You grin evily at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from your lips! @c$N@W's leg is engulfed!@n",
            "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s lungs. $e grins evily at you before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! YOUR leg is engulfed!@n",
            "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s lungs. $e grins evily at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! @c$N@W's leg is engulfed!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a honoo at $p@W!@n",
    obj_to_room="@C$n@W fires a honoo at $p@W!@n",
    aim=honoo_flames,
    after_hit=honoo_burn,
    after_paying=honoo_paid,
    on_object=honoo_at_object,
    finish=honoo_finish,
)

PSYCHIC_BLAST = ki_attack(
    skill=SKILL_PSYBLAST,
    name="Psychic Blast",
    damtype=20,
    attperc=0.125,
    minimum=0.1,
    cooldown=6,
    perfection=True,
    absorb=ki_absorb.costs_one,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your psychic blast!@n",
        "@WYou move quickly and block @C$n's@W psychic blast!@n",
        "@C$N@W moves quickly and blocks @c$n's@W psychic blast!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your psychic blast, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W psychic blast, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W psychic blast, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your psychic blast misses, flying through the air harmlessly!@n",
        "@C$n@W fires a psychic blast at you, but misses!@n ",
        "@c$n@W fires a psychic blast at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your psychic blast misses, flying through the air harmlessly!@n",
        "@C$n@W fires a psychic blast at you, but misses!@n",
        "@c$n@W fires a psychic blast at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou gather your charged ki into your brain as a flash of @bb@Bl@wue@W light shoots from your forehead and slams into @c$N@W's body! $E screams for a moment as terrifying images sear through $S mind!@n",
            "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead and slams into YOUR body! You scream for a moment as terrifying images sear through your mind!@n",
            "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead and slams into @c$N@W's body! $E screams for a moment as terrifying images sear through $S mind!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki into your brain as a flash of @bb@Bl@wue@W light shoots from your forehead and slams into @c$N@W's head! $E screams for a moment as terrifying images sear through $S mind!@n",
            "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead and slams into YOUR head! You scream for a moment as terrifying images sear through your mind!@n",
            "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead and slams into @c$N@W's head! $E screams for a moment as terrifying images sear through $S mind!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki into your brain as a flash of @bb@Bl@wue@W light shoots from your forehead and slams into @c$N@W's gut! $E screams for a moment as terrifying images sear through $S mind!@n",
            "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead and slams into YOUR gut! You scream for a moment as terrifying images sear through your mind!@n",
            "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead and slams into @c$N@W's gut! $E screams for a moment as terrifying images sear through $S mind!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki into your brain as a flash of @bb@Bl@wue@W light shoots from your forehead and slams into @c$N@W's arm! $E screams for a moment as terrifying images sear through $S mind!@n",
            "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead and slams into YOUR arm! You scream for a moment as terrifying images sear through your mind!@n",
            "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead and slams into @c$N@W's arm! $E screams for a moment as terrifying images sear through $S mind!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki into your brain as a flash of @bb@Bl@wue@W light shoots from your forehead and slams into @c$N@W's leg! $E screams for a moment as terrifying images sear through $S mind!@n",
            "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead and slams into YOUR leg! You scream for a moment as terrifying images sear through your mind!@n",
            "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead and slams into @c$N@W's leg! $E screams for a moment as terrifying images sear through $S mind!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a psychic blast at $p@W!@n",
    obj_to_room="@C$n@W fires a psychic blast at $p@W!@n",
    after_hit=psychic_blast_mind,
)

SPECIAL_BEAM_CANNON = ki_attack(
    skill=SKILL_SBC,
    name="Special Beam Cannon",
    damtype=27,
    attperc=0.15,
    minimum=0.05,
    cooldown=7,
    dodge_dmg_cap=90,
    dodge_dmg=10,
    limb_hurt=180,
    blockable=False,
    dodge=act_msgs(
        "@C$N@W manages to dodge your special beam cannon, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W special beam cannon, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W special beam cannon, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your special beam cannon misses, flying through the air harmlessly!@n",
        "@C$n@W fires a special beam cannon at you, but misses!@n ",
        "@c$n@W fires a special beam cannon at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your special beam cannon misses, flying through the air harmlessly!@n",
        "@C$n@W fires a special beam cannon at you, but misses!@n",
        "@c$n@W fires a special beam cannon at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou place your index and middle fingers against your forehead and pool your charged ki there. Sparks and light surround your fingertips as the technique becomes ready. You point your fingers at @c$N@W and yell '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from your fingers and slams into $S body!@n",
            "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at YOU and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from the fingers and slams into YOUR body!@n",
            "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at @c$N@W and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from the fingers and slams into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou place your index and middle fingers against your forehead and pool your charged ki there. Sparks and light surround your fingertips as the technique becomes ready. You point your fingers at @c$N@W and yell '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from your fingers and slams into $S head!@n",
            "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at YOU and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from the fingers and slams into YOUR head!@n",
            "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at @c$N@W and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from the fingers and slams into @c$N@W's head!@n",
            True,
        ),
        act_msgs(
            "@WYou place your index and middle fingers against your forehead and pool your charged ki there. Sparks and light surround your fingertips as the technique becomes ready. You point your fingers at @c$N@W and yell '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from your fingers and slams into $S gut!@n",
            "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at YOU and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from the fingers and slams into YOUR gut!@n",
            "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at @c$N@W and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from the fingers and slams into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou place your index and middle fingers against your forehead and pool your charged ki there. Sparks and light surround your fingertips as the technique becomes ready. You point your fingers at @c$N@W and yell '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from your fingers and slams into $S arm!@n",
            "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at YOU and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from the fingers and slams into YOUR arm!@n",
            "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at @c$N@W and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from the fingers and slams into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou place your index and middle fingers against your forehead and pool your charged ki there. Sparks and light surround your fingertips as the technique becomes ready. You point your fingers at @c$N@W and yell '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from your fingers and slams into $S leg!@n",
            "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at YOU and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from the fingers and slams into YOUR leg!@n",
            "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at @c$N@W and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires from the fingers and slams into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a special beam cannon at $p@W!@n",
    obj_to_room="@C$n@W fires a special beam cannon at $p@W!@n",
)

KOUSENGAN = ki_attack(
    skill=SKILL_KOUSENGAN,
    name="kousengan",
    damtype=42,
    attperc=0.05,
    minimum=0.01,
    cooldown=5,
    not_while_singing=True,
    needs_arms=False,
    powerhit_crit=True,
    dodge_damtype=17,
    targets_first=True,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your kousengan!@n",
        "@WYou move quickly and block @C$n's@W kousengan!@n",
        "@C$N@W moves quickly and blocks @c$n's@W kousengan!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your kousengan, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W kousengan, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W kousengan, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your kousengan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kousengan at you, but misses!@n ",
        "@c$n@W fires a kousengan at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your kousengan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kousengan at you, but misses!@n",
        "@c$n@W fires a kousengan at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou look at @c$N@W and grin. Then bright @Mpink@W lasers shoot from your eyes and slam into $S chest!@n",
            "@C$n@W looks at YOU and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into YOUR chest!@n",
            "@C$n@W looks at @c$N@W and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into @c$N@W's chest!@n",
            True,
        ),
        act_msgs(
            "@WYou look at @c$N@W and grin. Then bright @Mpink@W lasers shoot from your eyes and slam into $S face!@n",
            "@C$n@W looks at YOU and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into YOUR face!@n",
            "@C$n@W looks at @c$N@W and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into @c$N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou look at @c$N@W and grin. Then bright @Mpink@W lasers shoot from your eyes and slam into $S gut!@n",
            "@C$n@W looks at YOU and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into YOUR gut!@n",
            "@C$n@W looks at @c$N@W and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou look at @c$N@W and grin. Then bright @Mpink@W lasers shoot from your eyes and slam into $S arm!@n",
            "@C$n@W looks at YOU and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into YOUR arm!@n",
            "@C$n@W looks at @c$N@W and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou look at @c$N@W and grin. Then bright @Mpink@W lasers shoot from your eyes and slam into $S leg!@n",
            "@C$n@W looks at YOU and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into YOUR leg!@n",
            "@C$n@W looks at @c$N@W and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a kousengan at $p@W!@n",
    obj_to_room="@C$n@W fires a kousengan at $p@W!@n",
    steady=sure_shot,
    bonus_damage=kousengan_sanctuary,
    after_hit=kousengan_burn,
)

DEATHBEAM = ki_attack(
    skill=SKILL_DEATHBEAM,
    name="Deathbeam",
    damtype=17,
    attperc=0.1,
    minimum=0.05,
    cooldown=5,
    perfection=True,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your deathbeam!@n",
        "@WYou move quickly and block @C$n's@W deathbeam!@n",
        "@C$N@W moves quickly and blocks @c$n's@W deathbeam!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your deathbeam, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W deathbeam, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W deathbeam, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your deathbeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a deathbeam at you, but misses!@n ",
        "@c$n@W fires a deathbeam at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your deathbeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a deathbeam at you, but misses!@n",
        "@c$n@W fires a deathbeam at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou move swiftly, drawing your charged ki to your index finger, and point at @c$N@W! You fire a @Rred@W Deathbeam from your finger which slams into $S body and explodes!@n",
            "@C$n@W moves swiftly, drawing charged ki to $s index finger, and point at you@W! $e fires a @Rred@W Deathbeam from $s finger which slams into your body and explodes!@n",
            "@C$n@W moves swiftly, drawing charged ki to $s index finger, and point at @c$N@W! $e fires a @Rred@W Deathbeam from $s finger which slams into @c$N@W's body and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou move swiftly, drawing your charged ki to your index finger, and point at @c$N@W! You fire a @Rred@W Deathbeam from your finger which slams into $S face and explodes!@n",
            "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at you@W! $e fires a @Rred@W Deathbeam from $s finger which slams into your face and explodes!@n",
            "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at @c$N@W! $e fires a @Rred@W Deathbeam from $s finger which slams into @c$N@W's face and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou move swiftly, drawing your charged ki to your index finger, and point at @c$N@W! You fire a @Rred@W Deathbeam from your finger which slams into $S gut and explodes!@n",
            "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at you@W! $e fires a @Rred@W Deathbeam from $s finger which slams into your gut and explodes!@n",
            "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at @c$N@W! $e fires a @Rred@W Deathbeam from $s finger which slams into @c$N@W's gut and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou move swiftly, drawing your charged ki to your index finger, and point at @c$N@W! You fire a @Rred@W Deathbeam from your finger which slams into $S arm and explodes!@n",
            "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at you@W! $e fires a @Rred@W Deathbeam from $s finger which slams into your arm and explodes!@n",
            "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at @c$N@W! $e fires a @Rred@W Deathbeam from $s finger which slams into @c$N@W's arm and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou move swiftly, drawing your charged ki to your index finger, and point at @c$N@W! You fire a @Rred@W Deathbeam from your finger which slams into $S leg and explodes!@n",
            "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at you@W! $e fires a @Rred@W Deathbeam from $s finger which slams into your leg and explodes!@n",
            "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at @c$N@W! $e fires a @Rred@W Deathbeam from $s finger which slams into @c$N@W's leg and explodes!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a deathbeam at $p@W!@n",
    obj_to_room="@C$n@W fires a deathbeam at $p@W!@n",
    steady=sure_shot,
    after_hit=deathbeam_life_force,
    after_paying=deathbeam_wait,
)


@ported("do_honoo")
def do_honoo(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, HONOO)


@ported("do_psyblast")
def do_psyblast(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, PSYCHIC_BLAST)


@ported("do_sbc")
def do_sbc(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, SPECIAL_BEAM_CANNON)


@ported("do_kousengan")
def do_kousengan(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, KOUSENGAN)


@ported("do_deathbeam")
def do_deathbeam(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, DEATHBEAM)
