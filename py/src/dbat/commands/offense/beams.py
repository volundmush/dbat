"""The beams, as libs/dbat/src/commands/offense/beams.cpp."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.act_movement import do_simple_move
from dbat.commands.command import ported
from dbat.commands.offense.ki_attack import ki_absorb, ki_attack, ki_outcome, ki_refund, ki_shot, perform_ki_attack
from dbat.consts import (
    NUM_OF_DIRS,
    PULSE_2SEC,
    PULSE_3SEC,
    SKILL_BEAM,
    SKILL_DODONPA,
    SKILL_DUALBEAM,
    SKILL_FINALFLASH,
    SKILL_GALIKGUN,
    SKILL_KAMEHAMEHA,
    SKILL_MASENKO,
    SKILL_STYLE,
    SKILL_TRIBEAM,
    AffFlag,
    act_to,
)
from dbat.entities.accessors import char_set_wait
from dbat.entities.character_utils import (
    char_can_go,
    char_get_skill,
    char_get_skills_base,
    char_get_skills_perf,
    char_is_npc,
    decCurKI,
    decCurST,
    getCurPL,
    getEffMaxPL,
    getMaxKI,
    getMaxLF,
    send_to_char,
)
from dbat.entities.flags import has_flag
from dbat.net.messages import act, act_msgs, act_target
from dbat.senseis import Sensei
from dbat.structs import GameWorld, char_data
from dbat.systems.combat import hurt
from dbat.util.asserts import nn
from dbat.util.rng import rand_number

__all__ = [
    "do_beam",
    "do_dodonpa",
    "do_dualbeam",
    "do_final",
    "do_galikgun",
    "do_kamehameha",
    "do_masenko",
    "do_tribeam",
]


def tribeam_life_force(s: ki_shot) -> None:
    if char_get_skill(s.ch, SKILL_TRIBEAM) >= 100:
        s.dmg = int(s.dmg + (getMaxLF(s.g, s.ch)) * 0.20)
    elif char_get_skill(s.ch, SKILL_TRIBEAM) >= 60:
        s.dmg = int(s.dmg + (getMaxLF(s.g, s.ch)) * 0.10)
    elif char_get_skill(s.ch, SKILL_TRIBEAM) >= 40:
        s.dmg = int(s.dmg + (getMaxLF(s.g, s.ch)) * 0.05)


def tribeam_stun(s: ki_shot) -> None:
    if not char_is_npc(nn(s.vict)):
        char_set_wait(nn(s.vict), PULSE_2SEC)


def dodonpa_drain_ki(s: ki_shot) -> None:
    if rand_number(s.g, 1, 3) == 2:
        decCurKI(s.g, nn(s.vict), s.dmg // 4, 0)
        send_to_char(s.g, nn(s.vict), "@RYou feel some of your ki drained away by the attack!@n\r\n")


def dodonpa_wait(s: ki_shot, how: ki_outcome) -> None:
    if how != ki_outcome.object and char_get_skills_perf(s.ch, SKILL_DODONPA) == 3:
        char_set_wait(s.ch, PULSE_3SEC)


def masenko_bonus(s: ki_shot) -> None:
    if char_get_skill(s.ch, SKILL_MASENKO) >= 100:
        s.dmg = int(s.dmg + s.dmg * 0.08)
    if s.ch.sensei is Sensei.PICCOLO:
        if char_get_skills_base(s.ch, SKILL_STYLE) >= 100:
            s.dmg = int(s.dmg + (getMaxKI(s.g, s.ch) * 0.08))
        elif char_get_skills_base(s.ch, SKILL_STYLE) >= 60:
            s.dmg = int(s.dmg + (getMaxKI(s.g, s.ch) * 0.05))
        elif char_get_skills_base(s.ch, SKILL_STYLE) >= 40:
            s.dmg = int(s.dmg + (getMaxKI(s.g, s.ch) * 0.03))


def masenko_drain_stamina(s: ki_shot) -> None:
    if rand_number(s.g, 1, 2) == 2 and not has_flag(nn(s.vict), AffFlag.SANCTUARY):
        send_to_char(s.g, nn(s.vict), "@RThe attack seems to have taken a toll on your stamina!@n\r\n")
        decCurST(s.g, nn(s.vict), s.dmg // 4, 0)


def kamehameha_refund(s: ki_shot, how: ki_outcome) -> None:
    if how == ki_outcome.absorbed:
        return
    ki_refund(s, 0.25)
    if char_get_skills_perf(s.ch, SKILL_KAMEHAMEHA) == 3:
        char_set_wait(s.ch, PULSE_3SEC)


GALIKGUN = ki_attack(
    skill=SKILL_GALIKGUN,
    name="Galik Gun",
    damtype=16,
    attperc=0.15,
    minimum=0.1,
    cooldown=6,
    perfection=True,
    absorb=ki_absorb.costs_one,
    block_improves=True,
    multihit=True,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your Galik Gun!@n",
        "@WYou move quickly and block @C$n's@W Galik Gun!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Galik Gun!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your Galik Gun, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Galik Gun, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Galik Gun, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Galik Gun misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Galik Gun at you, but misses!@n ",
        "@c$n@W fires a Galik Gun at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Galik Gun misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Galik Gun at you, but misses!@n",
        "@c$n@W fires a Galik Gun at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou take your charged ki and form a sparkling purple shroud of energy around your body! You swing your arms towards @c$N@W with your palms flatly facing $M and shout '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around your body forms into a beam and crashes into $S body!@n",
            "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s arms towards you with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around $s body forms into a beam and crashes into your body!@n",
            "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s arms towards @c$N@W with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around $s body forms into a beam and crashes into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou take your charged ki and form a sparkling purple shroud of energy around your body! You swing your arms towards @c$N@W with your palms flatly facing $M and shout '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around your body forms into a beam and crashes into $S face!@n",
            "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s arms towards you with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around $s body forms into a beam and crashes into your face!@n",
            "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s arms towards @c$N@W with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around $s body forms into a beam and crashes into @c$N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou take your charged ki and form a sparkling purple shroud of energy around your body! You swing your arms towards @c$N@W with your palms flatly facing $M and shout '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around your body forms into a beam and crashes into $S gut!@n",
            "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s arms towards you with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around $s body forms into a beam and crashes into your gut!@n",
            "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s arms towards @c$N@W with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around $s body forms into a beam and crashes into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou take your charged ki and form a sparkling purple shroud of energy around your body! You swing your arms towards @c$N@W with your palms flatly facing $M and shout '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around your body forms into a beam and crashes into $S arm!@n",
            "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s arms towards you with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around $s body forms into a beam and crashes into your arm!@n",
            "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s arms towards @c$N@W with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around $s body forms into a beam and crashes into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou take your charged ki and form a sparkling purple shroud of energy around your body! You swing your arms towards @c$N@W with your palms flatly facing $M and shout '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around your body forms into a beam and crashes into $S leg!@n",
            "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s arms towards you with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around $s body forms into a beam and crashes into your leg!@n",
            "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s arms towards @c$N@W with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy around $s body forms into a beam and crashes into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a Galik Gun at $p@W!@n",
    obj_to_room="@C$n@W fires a Galik Gun at $p@W!@n",
)

FINAL_FLASH = ki_attack(
    skill=SKILL_FINALFLASH,
    name="Final Flash",
    damtype=28,
    attperc=0.2,
    minimum=0.10,
    cooldown=7,
    dodge_dmg_cap=90,
    dodge_dmg=10,
    limb_hurt=180,
    powerhit_crit=True,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your final flash!@n",
        "@WYou move quickly and block @C$n's@W final flash!@n",
        "@C$N@W moves quickly and blocks @c$n's@W final flash!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your final flash, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W final flash, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W final flash, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your final flash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a final flash at you, but misses!@n ",
        "@c$n@W fires a final flash at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your final flash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a final flash at you, but misses!@n",
        "@c$n@W fires a final flash at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou grin as you bring either hand to the sides of your body. Your charged ki begins to pool there as @bblue@W orbs of energy form in your palms. You quickly bring both hands forward slamming your wrists together with the palms flat out facing @c$N@W! You shout '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's body!@n",
            "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming $s wrists together with the palms flat out facing YOU! @C$n@W shouts '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over YOUR body!@n",
            "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming $s wrists together with the palms flat out facing @c$N@W! @C$n@W shouts '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou grin as you bring either hand to the sides of your body. Your charged ki begins to pool there as @bblue@W orbs of energy form in your palms. You quickly bring both hands forward slamming your wrists together with the palms flat out facing @c$N@W! You shout '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's face!@n",
            "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming $s wrists together with the palms flat out facing YOU! @C$n@W shouts '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over YOUR face!@n",
            "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming $s wrists together with the palms flat out facing @c$N@W! @C$n@W shouts '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou grin as you bring either hand to the sides of your body. Your charged ki begins to pool there as @bblue@W orbs of energy form in your palms. You quickly bring both hands forward slamming your wrists together with the palms flat out facing @c$N@W! You shout '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's gut!@n",
            "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming $s wrists together with the palms flat out facing YOU! @C$n@W shouts '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over YOUR gut!@n",
            "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming $s wrists together with the palms flat out facing @c$N@W! @C$n@W shouts '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou grin as you bring either hand to the sides of your body. Your charged ki begins to pool there as @bblue@W orbs of energy form in your palms. You quickly bring both hands forward slamming your wrists together with the palms flat out facing @c$N@W! You shout '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's arm!@n",
            "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming $s wrists together with the palms flat out facing YOU! @C$n@W shouts '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over YOUR arm!@n",
            "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming $s wrists together with the palms flat out facing @c$N@W! @C$n@W shouts '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou grin as you bring either hand to the sides of your body. Your charged ki begins to pool there as @bblue@W orbs of energy form in your palms. You quickly bring both hands forward slamming your wrists together with the palms flat out facing @c$N@W! You shout '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's leg!@n",
            "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming $s wrists together with the palms flat out facing YOU! @C$n@W shouts '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over YOUR leg!@n",
            "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming $s wrists together with the palms flat out facing @c$N@W! @C$n@W shouts '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a final flash at $p@W!@n",
    obj_to_room="@C$n@W fires a final flash at $p@W!@n",
)

TRIBEAM = ki_attack(
    skill=SKILL_TRIBEAM,
    name="Tribeam",
    damtype=26,
    attperc=0.2,
    minimum=0.10,
    cooldown=7,
    dodge_dmg_cap=90,
    dodge_dmg=10,
    limb_hurt=180,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your tribeam!@n",
        "@WYou move quickly and block @C$n's@W tribeam!@n",
        "@C$N@W moves quickly and blocks @c$n's@W tribeam!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your tribeam, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W tribeam, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W tribeam, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your tribeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a tribeam at you, but misses!@n ",
        "@c$n@W fires a tribeam at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your tribeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a tribeam at you, but misses!@n",
        "@c$n@W fires a tribeam at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou gather your charged ki as you form a triangle with your hands. You aim the gap between your hands at @c$N@W and shout '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from your hands and slams into $S body!@n",
            "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s hands at YOU and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands and slams into YOUR body!@n",
            "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s hands at @c$N@W and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands and slams into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki as you form a triangle with your hands. You aim the gap between your hands at @c$N@W and shout '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from your hands and slams into $S head!@n",
            "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s hands at YOU and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands and slams into YOUR head!@n",
            "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s hands at @c$N@W and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands and slams into @c$N@W's head!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki as you form a triangle with your hands. You aim the gap between your hands at @c$N@W and shout '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from your hands and slams into $S gut!@n",
            "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s hands at YOU and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands and slams into YOUR gut!@n",
            "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s hands at @c$N@W and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands and slams into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki as you form a triangle with your hands. You aim the gap between your hands at @c$N@W and shout '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from your hands and slams into $S arm!@n",
            "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s hands at YOU and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands and slams into YOUR arm!@n",
            "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s hands at @c$N@W and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands and slams into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki as you form a triangle with your hands. You aim the gap between your hands at @c$N@W and shout '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from your hands and slams into $S leg!@n",
            "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s hands at YOU and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands and slams into YOUR leg!@n",
            "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s hands at @c$N@W and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands and slams into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a tribeam at $p@W!@n",
    obj_to_room="@C$n@W fires a tribeam at $p@W!@n",
    bonus_damage=tribeam_life_force,
    after_hit=tribeam_stun,
)

DODONPA = ki_attack(
    skill=SKILL_DODONPA,
    name="Dodonpa",
    damtype=15,
    attperc=0.1,
    minimum=0.05,
    cooldown=6,
    perfection=True,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your dodonpa!@n",
        "@WYou move quickly and block @C$n's@W dodonpa!@n",
        "@C$N@W moves quickly and blocks @c$n's@W dodonpa!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your dodonpa, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W dodonpa, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W dodonpa, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your dodonpa misses, flying through the air harmlessly!@n",
        "@C$n@W fires a dodonpa at you, but misses!@n ",
        "@c$n@W fires a dodonpa at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your dodonpa misses, flying through the air harmlessly!@n",
        "@C$n@W fires a dodonpa at you, but misses!@n",
        "@c$n@W fires a dodonpa at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou gather your charged ki into your index finger and point at @c$N@W. A @Ygolden@W glow forms around your finger tip right before you shout '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fire a large golden beam! The beam slams into $S body and explodes!@n",
            "@C$n@W gathers $s charged ki into $s index finger and points at you. A @Ygolden@W glow forms around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The beam slams into your body and explodes!@n",
            "@C$n@W gathers $s charged ki into $s index finger and points at @c$N@W. A @Ygolden@W glow forms around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The beam slams into @c$N@W's body and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki into your index finger and point at @c$N@W. A @Ygolden@W glow forms around your finger tip right before you shout '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fire a large golden beam! The beam slams into $S face and explodes!@n",
            "@C$n@W gathers $s charged ki into $s index finger and points at you. A @Ygolden@W glow forms around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The beam slams into your face and explodes!@n",
            "@C$n@W gathers $s charged ki into $s index finger and points at @c$N@W. A @Ygolden@W glow forms around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The beam slams into @c$N@W's face and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki into your index finger and point at @c$N@W. A @Ygolden@W glow forms around your finger tip right before you shout '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fire a large golden beam! The beam slams into $S gut and explodes!@n",
            "@C$n@W gathers $s charged ki into $s index finger and points at you. A @Ygolden@W glow forms around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The beam slams into your gut and explodes!@n",
            "@C$n@W gathers $s charged ki into $s index finger and points at @c$N@W. A @Ygolden@W glow forms around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The beam slams into @c$N@W's gut and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki into your index finger and point at @c$N@W. A @Ygolden@W glow forms around your finger tip right before you shout '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fire a large golden beam! The beam slams into $S arm and explodes!@n",
            "@C$n@W gathers $s charged ki into $s index finger and points at you. A @Ygolden@W glow forms around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The beam slams into your arm and explodes!@n",
            "@C$n@W gathers $s charged ki into $s index finger and points at @c$N@W. A @Ygolden@W glow forms around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The beam slams into @c$N@W's arm and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged ki into your index finger and point at @c$N@W. A @Ygolden@W glow forms around your finger tip right before you shout '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fire a large golden beam! The beam slams into $S leg and explodes!@n",
            "@C$n@W gathers $s charged ki into $s index finger and points at you. A @Ygolden@W glow forms around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The beam slams into your leg and explodes!@n",
            "@C$n@W gathers $s charged ki into $s index finger and points at @c$N@W. A @Ygolden@W glow forms around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The beam slams into @c$N@W's leg and explodes!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a dodonpa at $p@W!@n",
    obj_to_room="@C$n@W fires a dodonpa at $p@W!@n",
    after_hit=dodonpa_drain_ki,
    after_paying=dodonpa_wait,
)

MASENKO = ki_attack(
    skill=SKILL_MASENKO,
    name="Masenko",
    damtype=14,
    attperc=0.15,
    minimum=0.05,
    cooldown=6,
    perfection=True,
    absorb=ki_absorb.costs_all,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your masenko!@n",
        "@WYou move quickly and block @C$n's@W masenko!@n",
        "@C$N@W moves quickly and blocks @c$n's@W masenko!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your masenko, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W masenko, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W masenko, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your masenko misses, flying through the air harmlessly!@n",
        "@C$n@W fires a masenko at you, but misses!@n ",
        "@c$n@W fires a masenko at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your masenko misses, flying through the air harmlessly!@n",
        "@C$n@W fires a masenko at you, but misses!@n",
        "@c$n@W fires a masenko at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou place your hands on top of each other and raise them over your head. Energy that you have charged gathers into your palms just before you bring them down aimed at @c$N@W! You scream '@RMasenko @rHa!@W' as you release your attack. A bright red wave of energy flows from your hands and slams into $S body!@n",
            "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged gathers into $s palms just before $e brings them down aimed at you! $e screams '@RMasenko @rHa!@W' as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into YOUR body!@n",
            "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged gathers into $s palms just before $e brings them down aimed at @c$N@W! $e screams '@RMasenko @rHa!@W' as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou place your hands on top of each other and raise them over your head. Energy that you have charged gathers into your palms just before you bring them down aimed at @c$N@W! You scream '@RMasenko @rHa!@W' as you release your attack. A bright red wave of energy flows from your hands and slams into $S face!@n",
            "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged gathers into $s palms just before $e brings them down aimed at you! $e screams '@RMasenko @rHa!@W' as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into YOUR face!@n",
            "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged gathers into $s palms just before $e brings them down aimed at @c$N@W! $e screams '@RMasenko @rHa!@W' as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into @c$N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou place your hands on top of each other and raise them over your head. Energy that you have charged gathers into your palms just before you bring them down aimed at @c$N@W! You scream '@RMasenko @rHa!@W' as you release your attack. A bright red wave of energy flows from your hands and slams into $S gut!@n",
            "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged gathers into $s palms just before $e brings them down aimed at you! $e screams '@RMasenko @rHa!@W' as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into YOUR gut!@n",
            "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged gathers into $s palms just before $e brings them down aimed at @c$N@W! $e screams '@RMasenko @rHa!@W' as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou place your hands on top of each other and raise them over your head. Energy that you have charged gathers into your palms just before you bring them down aimed at @c$N@W! You scream '@RMasenko @rHa!@W' as you release your attack. A bright red wave of energy flows from your hands and slams into $S arm!@n",
            "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged gathers into $s palms just before $e brings them down aimed at you! $e screams '@RMasenko @rHa!@W' as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into YOUR arm!@n",
            "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged gathers into $s palms just before $e brings them down aimed at @c$N@W! $e screams '@RMasenko @rHa!@W' as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou place your hands on top of each other and raise them over your head. Energy that you have charged gathers into your palms just before you bring them down aimed at @c$N@W! You scream '@RMasenko @rHa!@W' as you release your attack. A bright red wave of energy flows from your hands and slams into $S leg!@n",
            "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged gathers into $s palms just before $e brings them down aimed at you! $e screams '@RMasenko @rHa!@W' as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into YOUR leg!@n",
            "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged gathers into $s palms just before $e brings them down aimed at @c$N@W! $e screams '@RMasenko @rHa!@W' as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a masenko at $p@W!@n",
    obj_to_room="@C$n@W fires a masenko at $p@W!@n",
    bonus_damage=masenko_bonus,
    after_hit=masenko_drain_stamina,
)

KAMEHAMEHA = ki_attack(
    skill=SKILL_KAMEHAMEHA,
    name="KameHameHa Wave",
    damtype=13,
    attperc=0.15,
    minimum=0.05,
    cooldown=6,
    perfection=True,
    absorb=ki_absorb.costs_all,
    block_improves=True,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your kamehameha!@n",
        "@WYou move quickly and block @C$n's@W kamehameha!@n",
        "@C$N@W moves quickly and blocks @c$n's@W kamehameha!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your kamehameha, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W kamehameha, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W kamehameha, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your kamehameha misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kamehameha at you, but misses!@n ",
        "@c$n@W fires a kamehameha at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your kamehameha misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kamehameha at you, but misses!@n",
        "@c$n@W fires a kamehameha at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou cup your hands at your side and begin to pool your charged ki there. As the ki pools there you begin to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly you bring your hands forward facing @c$N@W and shout '@BHAAAA!!!@W' while releasing a bright blue kamehameha at $M! It slams into $S body and explodes!@n",
            "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing you and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into your body and explodes!@n",
            "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing @c$N@W and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into $S body and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou cup your hands at your side and begin to pool your charged ki there. As the ki pools there you begin to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly you bring your hands forward facing @c$N@W and shout '@BHAAAA!!!@W' while releasing a bright blue kamehameha at $M! It slams into $S face and explodes!@n",
            "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing you and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into your face and explodes!@n",
            "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing @c$N@W and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into $S face and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou cup your hands at your side and begin to pool your charged ki there. As the ki pools there you begin to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly you bring your hands forward facing @c$N@W and shout '@BHAAAA!!!@W' while releasing a bright blue kamehameha at $M! It slams into $S gut and explodes!@n",
            "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing you and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into your gut and explodes!@n",
            "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing @c$N@W and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into $S gut and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou cup your hands at your side and begin to pool your charged ki there. As the ki pools there you begin to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly you bring your hands forward facing @c$N@W and shout '@BHAAAA!!!@W' while releasing a bright blue kamehameha at $M! It slams into $S arm and explodes!@n",
            "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing you and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into your arm and explodes!@n",
            "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing @c$N@W and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into $S arm and explodes!@n",
            True,
        ),
        act_msgs(
            "@WYou cup your hands at your side and begin to pool your charged ki there. As the ki pools there you begin to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly you bring your hands forward facing @c$N@W and shout '@BHAAAA!!!@W' while releasing a bright blue kamehameha at $M! It slams into $S leg and explodes!@n",
            "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing you and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into your leg and explodes!@n",
            "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing @c$N@W and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into $S leg and explodes!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a kamehameha at $p@W!@n",
    obj_to_room="@C$n@W fires a kamehameha at $p@W!@n",
    after_paying=kamehameha_refund,
)


def dualbeam_aim(s: ki_shot, hitspot: int) -> int:
    if char_get_skill(s.ch, SKILL_DUALBEAM) >= 100:
        if rand_number(s.g, 1, 100) >= 60:
            hitspot = 2
    elif char_get_skill(s.ch, SKILL_DUALBEAM) >= 60:
        if rand_number(s.g, 1, 100) >= 80:
            hitspot = 2
    elif char_get_skill(s.ch, SKILL_DUALBEAM) >= 40:
        if rand_number(s.g, 1, 100) >= 95:
            hitspot = 2
    return hitspot


def beam_knockback(s: ki_shot, how: ki_outcome) -> None:
    if how != ki_outcome.hit:
        return
    g = s.g
    ch = s.ch
    vict = nn(s.vict)
    master_roll = rand_number(g, 1, 100)
    master_chance = 0
    master_pass = False
    if s.skill >= 100:
        master_chance = 20
    elif s.skill >= 75:
        master_chance = 10
    elif s.skill >= 50:
        master_chance = 5
    if master_chance >= master_roll:
        master_pass = True
    if getCurPL(g, vict) > 0 and s.dmg > getEffMaxPL(g, vict) // 4 and master_pass:
        attempt = rand_number(g, 0, NUM_OF_DIRS)
        count = 0
        while count < 12:
            attempt = count
            if char_can_go(g, vict, attempt):
                count = 12
            else:
                count += 1
        if char_can_go(g, vict, attempt):
            act(g, "$N@W is pushed away by the blast!@n", True, ch, None, vict, act_target(act_to.actor))
            act(g, "@WYou are pushed away by the blast!@n", True, ch, None, vict, act_target(act_to.vict))
            act(g, "$N@W is pushed away by the blast!@n", True, ch, None, vict, act_target(act_to.notvict))
            do_simple_move(g, vict, attempt, True)
        else:
            act(
                g,
                "$N@W is pushed away by the blast, but is slammed into an obstruction!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WYou are pushed away by the blast, but are slammed into an obstruction!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "$N@W is pushed away by the blast, but is slammed into an obstruction!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            s.dmg *= 2
            hurt(g, 1, 195, ch, vict, None, s.dmg, 1)


DUALBEAM = ki_attack(
    skill=SKILL_DUALBEAM,
    name="Dualbeam",
    damtype=22,
    attperc=0.1,
    minimum=0.05,
    cooldown=6,
    shots=2,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your dualbeam!@n",
        "@WYou move quickly and block @C$n's@W dualbeam!@n",
        "@C$N@W moves quickly and blocks @c$n's@W dualbeam!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your dualbeam, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W dualbeam, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W dualbeam, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your dualbeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a dualbeam at you, but misses!@n ",
        "@c$n@W fires a dualbeam at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your dualbeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a dualbeam at you, but misses!@n",
        "@c$n@W fires a dualbeam at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou gather your charged energy up through the circuits in your arms. A @gg@Gr@We@wen @Wglow appears around your hand right as you aim it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S body in that instant!@n",
            "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears around $s hand right as $e aims it at YOU. A @gg@Gr@We@wen @Wbeam blasts out and slams into YOUR body in that instant!@n",
            "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears around $s hand right as $e aims it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S body in that instant!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged energy up through the circuits in your arms. A @gg@Gr@We@wen @Wglow appears around your hand right as you aim it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S face in that instant!@n",
            "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears around $s hand right as $e aims it at YOU. A @gg@Gr@We@wen @Wbeam blasts out and slams into YOUR face in that instant!@n",
            "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears around $s hand right as $e aims it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S face in that instant!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged energy up through the circuits in your arms. A @gg@Gr@We@wen @Wglow appears around your hand right as you aim it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S gut in that instant!@n",
            "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears around $s hand right as $e aims it at YOU. A @gg@Gr@We@wen @Wbeam blasts out and slams into YOUR gut in that instant!@n",
            "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears around $s hand right as $e aims it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S gut in that instant!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged energy up through the circuits in your arms. A @gg@Gr@We@wen @Wglow appears around your hand right as you aim it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S arm in that instant!@n",
            "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears around $s hand right as $e aims it at YOU. A @gg@Gr@We@wen @Wbeam blasts out and slams into YOUR arm in that instant!@n",
            "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears around $s hand right as $e aims it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S arm in that instant!@n",
            True,
        ),
        act_msgs(
            "@WYou gather your charged energy up through the circuits in your arms. A @gg@Gr@We@wen @Wglow appears around your hand right as you aim it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S leg in that instant!@n",
            "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears around $s hand right as $e aims it at YOU. A @gg@Gr@We@wen @Wbeam blasts out and slams into YOUR leg in that instant!@n",
            "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears around $s hand right as $e aims it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S leg in that instant!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a dualbeam at $p@W!@n",
    obj_to_room="@C$n@W fires a dualbeam at $p@W!@n",
    aim=dualbeam_aim,
)

BEAM = ki_attack(
    skill=SKILL_BEAM,
    name="beam",
    damtype=10,
    attperc=0.1,
    minimum=0.01,
    cooldown=5,
    absorb=ki_absorb.costs_one,
    block_improves=True,
    limb_hurt=195,
    needs_free_hand=True,
    dodge_explosion="",
    parry=act_msgs(
        "@C$N@W deflects your beam, sending it flying away!@n",
        "@WYou deflect @C$n's@W beam sending it flying away!@n",
        "@C$N@W deflects @c$n's@W beam sending it flying away!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks beam!@n",
        "@WYou move quickly and block @C$n's@W beam!@n",
        "@C$N@W moves quickly and blocks @c$n's@W beam!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your beam, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W beam, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W beam, letting it slam into the surroundings!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your beam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow beam at you, but misses!@n ",
        "@c$n@W fires a bright yellow beam at @C$N@W, but somehow misses!@n ",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your beam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow beam at you, but misses!@n",
        "@c$n@W fires a bright yellow beam at @C$N@W, but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large beam that slams into $S chest!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large beam that slams into your chest!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large beam that slams into $N@W's chest!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large beam that slams into $S face!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large beam that slams into your face!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large beam that slams into $N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large beam that slams into $S gut!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large beam that slams into your gut!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large beam that slams into $N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large beam that slams into $S arm!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large beam that slams into your arm!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large beam that slams into $N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large beam that slams into $S leg!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large beam that slams into your leg!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large beam that slams into $N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a beam at $p@W!@n",
    obj_to_room="@C$n@W fires a beam at $p@W!@n",
    obj_hide=True,
    after_paying=beam_knockback,
)


@ported("do_galikgun")
def do_galikgun(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, GALIKGUN)


@ported("do_final")
def do_final(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, FINAL_FLASH)


@ported("do_tribeam")
def do_tribeam(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, TRIBEAM)


@ported("do_dualbeam")
def do_dualbeam(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, DUALBEAM)


@ported("do_dodonpa")
def do_dodonpa(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, DODONPA)


@ported("do_masenko")
def do_masenko(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, MASENKO)


@ported("do_kamehameha")
def do_kamehameha(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, KAMEHAMEHA)


@ported("do_beam")
def do_beam(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, BEAM)
