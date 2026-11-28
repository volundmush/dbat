"""The barrages, as libs/dbat/src/commands/offense/barrages.cpp."""

# ruff: noqa: E501 - made from the C++ one for one


from __future__ import annotations

from dbat.commands.command import ported
from dbat.commands.offense.area import (
    area_attack,
    area_fair_game,
    area_fair_game_ungrouped,
    area_shot,
    perform_area_attack,
)
from dbat.commands.offense.ki_attack import ki_absorb, ki_act, ki_attack, ki_outcome, ki_shot, perform_ki_attack
from dbat.consts import (
    SKILL_KAKUSANHA,
    SKILL_PBARRAGE,
    SKILL_RENZO,
    SKILL_SCATTER,
    SKILL_STYLE,
    SKILL_TSUIHIDAN,
    act_to,
    aff_flag,
    room_flag,
)
from dbat.entities.accessors import char_get_in_room, char_get_master
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_aff_set,
    char_get_skill,
    char_get_skills_base,
    char_is_nail,
    char_is_npc,
    char_is_piccolo,
    decCurST,
    getCurPL,
    send_to_char,
)
from dbat.entities.room_utils import room_flagged, room_get_dmg, room_set_dmg
from dbat.net.messages import act, act_msgs, act_target, send_to_room
from dbat.structs import GameWorld, char_data
from dbat.systems.combat import hurt
from dbat.systems.techniques import tech_impact_scenery
from dbat.util.cint import cdiv, nn
from dbat.util.rng import rand_number

__all__ = ["do_kakusanha", "do_pbarrage", "do_renzo", "do_scatter", "do_tsuihidan"]


def psychic_barrage_mind(s: ki_shot) -> None:
    g = s.g
    vict = nn(s.vict)
    if (
        not char_aff_flagged(vict, aff_flag.mbreak)
        and rand_number(g, 1, 4) == 4
        and not char_aff_flagged(vict, aff_flag.sanctuary)
    ):
        act(
            g,
            "@mYour mind's eye has been shattered, you can't charge ki until you recover!@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@M$n@m's mind has been damaged by the attack!@n", True, vict, None, None, act_target(act_to.room))
        char_aff_set(vict, aff_flag.mbreak, True)
    elif (
        not char_aff_flagged(vict, aff_flag.shocked)
        and rand_number(g, 1, 4) == 4
        and not char_aff_flagged(vict, aff_flag.sanctuary)
    ):
        act(g, "@MYour mind has been shocked!@n", True, vict, None, None, act_target(act_to.actor))
        act(g, "@M$n@m's mind has been shocked!@n", True, vict, None, None, act_target(act_to.room))
        char_aff_set(vict, aff_flag.shocked, True)


def scatter_shot_cooldown(s: ki_shot) -> int:
    if not char_is_piccolo(s.ch):
        return 8
    style = char_get_skills_base(s.ch, SKILL_STYLE)
    return 5 if style >= 100 else (6 if style >= 75 else (7 if style >= 40 else 8))


def scatter_shot_spread(s: ki_shot, prob: int) -> int:
    prob += rand_number(s.g, 10, 20)
    return prob


def renzokou_mastery(s: ki_shot, prob: int) -> int:
    roll = rand_number(s.g, 1, 100)
    master_chance = 10 if s.skill >= 100 else (5 if s.skill >= 50 else 0)
    half_chance = 20 if s.skill >= 100 else (10 if s.skill >= 75 else (5 if s.skill >= 50 else 0))
    if master_chance >= roll:
        s.mastery = 1
    elif half_chance >= roll:
        s.mastery = 2
    if s.mastery == 1:
        send_to_char(s.g, s.ch, "@GYour mastery of the technique has made your use of energy more efficient!@n\r\n")
    elif s.mastery == 2:
        send_to_char(
            s.g, s.ch, "@GYour mastery of the technique has made your use of energy as efficient as possible!@n\r\n"
        )
    return prob


def renzokou_cost(s: ki_shot, how: ki_outcome) -> float:
    return s.attperc * 0.25 if s.mastery == 1 else (s.attperc * 0.5 if s.mastery == 2 else s.attperc)


def renzokou_count(s: ki_shot, prob: int, perc: int) -> bool:
    count = 0
    if prob + 20 < perc:
        count = 0
    elif prob + 15 < perc:
        count = 10
    elif prob + 10 < perc:
        count = 25
    elif prob + 5 < perc:
        count = 50
    elif prob > perc:
        count = 100
    if count > 0:
        if char_is_nail(s.ch):
            skill = char_get_skill(s.ch, SKILL_RENZO)
            count += 200 if skill >= 100 else (100 if skill >= 60 else (40 if skill >= 40 else 0))
        if rand_number(s.g, 1, 5) >= 5:
            count += rand_number(s.g, -15, 25)
    s.tally = count
    return count != 0


def renzokou_locate(s: ki_shot) -> int:
    return (
        1
        if s.tally >= 100
        else (2 if s.tally >= 75 else (3 if s.tally >= 50 else (4 if s.tally >= 25 else (5 if s.tally >= 10 else 0))))
    )


def renzokou_strike(s: ki_shot, where: int) -> bool:
    if where == 5:
        s.dmg = cdiv(s.dmg, 100)
        s.dmg *= s.tally
    else:
        s.dmg = int(s.dmg * 0.01)
        s.dmg *= s.tally
    hurt(s.g, 0, 0, s.ch, nn(s.vict), None, s.dmg, 1)
    return True


def tsuihidan_mastery(s: ki_shot, prob: int) -> int:
    roll = rand_number(s.g, 1, 100)
    chance = 20 if s.skill >= 100 else (10 if s.skill >= 75 else (5 if s.skill >= 50 else 0))
    s.mastery = chance >= roll
    return prob


def tsuihidan_sap(s: ki_shot) -> None:
    if not s.mastery:
        return
    decCurST(s.g, nn(s.vict), s.dmg, 0)
    ki_act(
        s,
        act_msgs(
            "@CYour tsuihidan hits a vital spot and seems to sap some of @c$N's@C stamina!@n",
            "@C$n's@C tsuihidan hits a vital spot and saps some of your stamina!@n",
            "@C$n's@C tsuihidan hits a vital spot and saps some of @c$N's@C stamina!",
            True,
        ),
    )


PSYCHIC_BARRAGE = ki_attack(
    skill=SKILL_PBARRAGE,
    name="Psychic Barrage",
    damtype=31,
    attperc=0.2,
    minimum=0.15,
    cooldown=7,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your psychic barrage!@n",
        "@WYou move quickly and block @C$n's@W psychic barrage!@n",
        "@C$N@W moves quickly and blocks @c$n's@W psychic barrage!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your psychic barrage, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W psychic barrage, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W psychic barrage, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your psychic barrage misses, flying through the air harmlessly!@n",
        "@C$n@W fires a psychic barrage at you, but misses!@n ",
        "@c$n@W fires a psychic barrage at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your psychic barrage misses, flying through the air harmlessly!@n",
        "@C$n@W fires a psychic barrage at you, but misses!@n",
        "@c$n@W fires a psychic barrage at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou close your eyes for a moment as your charged ki is pooled into your brain. Your eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and look at @c$N@W intensly. Invisible waves of psychic energy slam into $S body!@n",
            "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at YOU intensly. Invisible waves of psychic energy slam into YOUR body!@n",
            "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at @c$N@W intensly. Invisible waves of psychic energy slam into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou close your eyes for a moment as your charged ki is pooled into your brain. Your eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and look at @c$N@W intensly. Invisible waves of psychic energy slam into $S head!@n",
            "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at YOU intensly. Invisible waves of psychic energy slam into YOUR head!@n",
            "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at @c$N@W intensly. Invisible waves of psychic energy slam into @c$N@W's head!@n",
            True,
        ),
        act_msgs(
            "@WYou close your eyes for a moment as your charged ki is pooled into your brain. Your eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and look at @c$N@W intensly. Invisible waves of psychic energy slam into $S gut!@n",
            "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at YOU intensly. Invisible waves of psychic energy slam into YOUR gut!@n",
            "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at @c$N@W intensly. Invisible waves of psychic energy slam into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou close your eyes for a moment as your charged ki is pooled into your brain. Your eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and look at @c$N@W intensly. Invisible waves of psychic energy slam into $S arm!@n",
            "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at YOU intensly. Invisible waves of psychic energy slam into YOUR arm!@n",
            "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at @c$N@W intensly. Invisible waves of psychic energy slam into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou close your eyes for a moment as your charged ki is pooled into your brain. Your eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and look at @c$N@W intensly. Invisible waves of psychic energy slam into $S leg!@n",
            "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at YOU intensly. Invisible waves of psychic energy slam into YOUR leg!@n",
            "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at @c$N@W intensly. Invisible waves of psychic energy slam into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a psychic barrage at $p@W!@n",
    obj_to_room="@C$n@W fires a psychic barrage at $p@W!@n",
    after_hit=psychic_barrage_mind,
)

SCATTER_SHOT = ki_attack(
    skill=SKILL_SCATTER,
    name="Scatter Shot",
    damtype=35,
    attperc=0.3,
    minimum=0.15,
    kill_mode=3,
    dodge_dmg_cap=80,
    dodge_dmg=20,
    limb_hurt=170,
    dodge_explosion="@wBright explosions erupts from the impacts!\r\n",
    block=act_msgs(
        "@C$N@W moves quickly and blocks every kiball of your scatter shot!@n",
        "@WYou move quickly and block every kiball of @C$n's@W scatter shot!@n",
        "@C$N@W moves quickly and blocks every kiball of @c$n's@W scatter shot!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your scatter shot kiballs, letting them slam into the surroundings!@n",
        "@WYou dodge @C$n's@W scatter shot kiballs, letting them slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W scatter shot kiballs, letting them slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but all the kiballs of your scatter shot miss, flying through the air harmlessly!@n",
        "@C$n@W fires scatter shot kiballs at you, but they miss!@n ",
        "@c$n@W fires scatter shot kiballs at @C$N@W, but somehow they miss!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but all the kiballs of your scatter shot miss, flying through the air harmlessly!@n",
        "@C$n@W fires scatter shot kiballs at you, but they miss!@n ",
        "@c$n@W fires scatter shot kiballs at @C$N@W, but somehow they miss!@n ",
    ),
    hits=(
        act_msgs(
            "@WYou bring your charged ki to your palms and furiously begin to throw hundreds of kiballs at @C$N@W! The kiballs surround $M from every direction in a sphere, preventing $S escape! You hold out your hand and clench it dramatically as your @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against @C$N@W's body!@n",
            "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at YOU! The kiballs surround you from every direction in a sphere, preventing your escape! @C$n@W holds out $s hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against YOUR body!@n",
            "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at @C$N@W! The kiballs surround $M from every direction in a sphere, preventing $S escape! @C$n@W holds out $s hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against @C$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou bring your charged ki to your palms and furiously begin to throw hundreds of kiballs at @C$N@W! The kiballs surround $M from every direction in a sphere, preventing $S escape! You hold out your hand and clench it dramatically as your @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against @C$N@W's head!@n",
            "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at YOU! The kiballs surround you from every direction in a sphere, preventing your escape! @C$n@W holds out $s hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against YOUR head!@n",
            "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at @C$N@W! The kiballs surround $M from every direction in a sphere, preventing $S escape! @C$n@W holds out $s hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against @C$N@W's head!@n",
            True,
        ),
        act_msgs(
            "@WYou bring your charged ki to your palms and furiously begin to throw hundreds of kiballs at @C$N@W! The kiballs surround $M from every direction in a sphere, preventing $S escape! You hold out your hand and clench it dramatically as your @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against @C$N@W's gut!@n",
            "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at YOU! The kiballs surround you from every direction in a sphere, preventing your escape! @C$n@W holds out $s hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against YOUR gut!@n",
            "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at @C$N@W! The kiballs surround $M from every direction in a sphere, preventing $S escape! @C$n@W holds out $s hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against @C$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou bring your charged ki to your palms and furiously begin to throw hundreds of kiballs at @C$N@W! The kiballs surround $M from every direction in a sphere, preventing $S escape! You hold out your hand and clench it dramatically as your @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against @C$N@W's arm!@n",
            "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at YOU! The kiballs surround you from every direction in a sphere, preventing your escape! @C$n@W holds out $s hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against YOUR arm!@n",
            "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at @C$N@W! The kiballs surround $M from every direction in a sphere, preventing $S escape! @C$n@W holds out $s hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against @C$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou bring your charged ki to your palms and furiously begin to throw hundreds of kiballs at @C$N@W! The kiballs surround $M from every direction in a sphere, preventing $S escape! You hold out your hand and clench it dramatically as your @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against @C$N@W's leg!@n",
            "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at YOU! The kiballs surround you from every direction in a sphere, preventing your escape! @C$n@W holds out $s hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against YOUR leg!@n",
            "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at @C$N@W! The kiballs surround $M from every direction in a sphere, preventing $S escape! @C$n@W holds out $s hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and explode against @C$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a scatter shot at $p@W!@n",
    obj_to_room="@C$n@W fires a scatter shot at $p@W!@n",
    cooldown_for=scatter_shot_cooldown,
    steady=scatter_shot_spread,
)

RENZOKOU = ki_attack(
    skill=SKILL_RENZO,
    name="Renzokou Energy Dan",
    damtype=12,
    attperc=0.125,
    minimum=0.05,
    cooldown=5,
    absorb=ki_absorb.costs_one,
    parry_returns=False,
    parry_scatters=False,
    targets_first=True,
    dodge_scatters=False,
    parry=act_msgs(
        "@C$N@W deflects every shot of your renzokou energy dan, sending them flying away!@n",
        "@WYou deflect every shot @C$n's@W renzokou energy dan sending them flying away!@n",
        "@C$N@W deflects every shot of @c$n's@W renzokou energy dan sending them flying away!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks every renzokou energy dan shot with $S arms!@n",
        "@WYou move quickly and block @C$n's@W renzokou energy dan!@n",
        "@C$N@W moves quickly and blocks @c$n's@W renzokou energy dan with $S arms!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge all your renzokou energy dan shots, letting them slam into the surroundings!@n",
        "@WYou dodge all of @C$n's @Wrenzokou energy dan shots, letting them slam into the surroundings!@n",
        "@C$N@W manages to dodge all @c$n's@W renzokou energy dan shots, letting them slam into the surroundings!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but all your renzokou energy dan shots miss, flying through the air harmlessly!@n",
        "@C$n@W fires hundreds of renzokou energy dan shots at you, but misses!@n ",
        "@c$n@W fires hundreds of renzokou energy dan shots at @C$N@W, but somehow misses!@n ",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but all your renzokou energy dan shots miss, flying through the air harmlessly!@n",
        "@C$n@W fires hundreds of renzokou energy dan shots at you, but misses!@n",
        "@c$n@W fires hundreds of renzokou energy dan shots at @C$N@W, but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou gather your charged energy into your hands as a golden glow appears around each. You slam your hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! All of the shots hit!",
            "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands forward rapidly firing hundreds of Renzokou Energy Dan shots at you! All of the shots hit!",
            "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! All of the shots hit!",
            True,
        ),
        act_msgs(
            "@WYou gather your charged energy into your hands as a golden glow appears around each. You slam your hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Most of the shots hit, but some of them are avoided by $M!",
            "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands forward rapidly firing hundreds of Renzokou Energy Dan shots at you! Most of the shots hit, but some of them you manage to avoid!",
            "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Most of the shots hit, but some of them are avoided by $M!",
            True,
        ),
        act_msgs(
            "@WYou gather your charged energy into your hands as a golden glow appears around each. You slam your hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! About half of the shots hit, the rest are avoided by $M!",
            "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands forward rapidly firing hundreds of Renzokou Energy Dan shots at you! About half of the shots hit, the rest you manage to avoid!",
            "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! About half of the shots hit, the rest are avoided by $M!",
            True,
        ),
        act_msgs(
            "@WYou gather your charged energy into your hands as a golden glow appears around each. You slam your hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Few of the shots hit, the rest are avoided by $M!",
            "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands forward rapidly firing hundreds of Renzokou Energy Dan shots at you! Few of the shots hit, the rest you manage to avoid!",
            "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Few of the shots hit, the rest are avoided by $M!",
            True,
        ),
        act_msgs(
            "@WYou gather your charged energy into your hands as a golden glow appears around each. You slam your hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Very few of the shots hit, the rest are avoided by $M!",
            "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands forward rapidly firing hundreds of Renzokou Energy Dan shots at you! Very few of the shots hit, the rest you manage to avoid!",
            "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Very few of the shots hit, the rest are avoided by $M!",
            True,
        ),
    ),
    obj_to_char="@WYou fire hundreds of renzokou energy dan shots at $p@W!@n",
    obj_to_room="@C$n@W fires hundreds of renzokou energy dan shots at $p@W!@n",
    obj_hide=True,
    cost=renzokou_cost,
    steady=renzokou_mastery,
    through=renzokou_count,
    locate=renzokou_locate,
    strike=renzokou_strike,
)

TSUIHIDAN = ki_attack(
    skill=SKILL_TSUIHIDAN,
    name="Tsuihidan",
    parry_name="tsuihidan",
    damtype=11,
    attperc=0.1,
    minimum=0.05,
    cooldown=5,
    absorb=ki_absorb.costs_one,
    limb_hurt=195,
    steers=1,
    homing=True,
    parry_scatters=False,
    soft_crit=False,
    dodge_scatters=False,
    parry=act_msgs(
        "@C$N@W deflects your tsuihidan, sending it flying away!@n",
        "@WYou deflect @C$n's@W tsuihidan sending it flying away!@n",
        "@C$N@W deflects @c$n's@W tsuihidan sending it flying away!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks tsuihidan!@n",
        "@WYou move quickly and block @C$n's@W tsuihidan!@n",
        "@C$N@W moves quickly and blocks @c$n's@W tsuihidan!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your tsuihidan, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W tsuihidan, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W tsuihidan, letting it slam into the surroundings!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your tsuihidan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a tsuihidan at you, but misses!@n ",
        "@c$n@W fires a tsuihidan at @C$N@W, but somehow misses!@n ",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your tsuihidan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a tsuihidan at you, but misses!@n",
        "@c$n@W fires a tsuihidan at @C$N@W, but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large tsuihidan that slams into $s chest!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large tsuihidan that slams into your chest!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large tsuihidan that slams into $N@W's chest!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large tsuihidan that slams into $s face!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large tsuihidan that slams into your face!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large tsuihidan that slams into $N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large tsuihidan that slams into $s gut!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large tsuihidan that slams into your gut!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large tsuihidan that slams into $N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large tsuihidan that slams into $s arm!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large tsuihidan that slams into your arm!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large tsuihidan that slams into $N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large tsuihidan that slams into $s leg!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large tsuihidan that slams into your leg!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large tsuihidan that slams into $N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a tsuihidan at $p@W!@n",
    obj_to_room="@C$n@W fires a tsuihidan at $p@W!@n",
    obj_hide=True,
    steady=tsuihidan_mastery,
    after_hit=tsuihidan_sap,
)


@ported("do_pbarrage")
def do_pbarrage(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, PSYCHIC_BARRAGE)


@ported("do_scatter")
def do_scatter(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, SCATTER_SHOT)


def kakusanha_worth(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    if getCurPL(g, vict) <= 0:
        return False
    if (
        char_aff_flagged(vict, aff_flag.group)
        and not char_is_npc(vict)
        and (
            char_get_master(g, vict) == ch
            or char_get_master(g, ch) == vict
            or char_get_master(g, vict) == char_get_master(g, ch)
        )
    ):
        return False
    return area_fair_game(g, ch, vict)


def kakusanha_caught(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    return area_fair_game_ungrouped(g, ch, vict) and getCurPL(g, vict) > 0


def kakusanha_damage(s: area_shot) -> None:
    if s.count >= 3:
        s.dmg = cdiv(s.dmg, 100) * 40
    elif s.count > 1:
        s.dmg = cdiv(s.dmg, 100) * 60


def kakusanha_impacts(s: area_shot) -> None:
    here = char_get_in_room(s.ch)
    missed = 5 - s.count
    if s.count >= 5 or room_flagged(s.g, here, room_flag.space):
        return
    send_to_room(s.g, here, "The rest of the beams slam into the ground!@n\r\n")
    send_to_room(s.g, here, "@wBright explosions erupt from the impacts!\r\n")
    tech_impact_scenery(s.g, s.ch, None, here, 5, True)
    if room_get_dmg(s.g, here) <= 100 - missed * 5:
        room_set_dmg(s.g, here, room_get_dmg(s.g, here) + missed * 5)


KAKUSANHA = area_attack(
    skill=SKILL_KAKUSANHA,
    damtype=34,
    attperc=0.3,
    minimum=0.10,
    in_peace=True,
    worth=kakusanha_worth,
    caught=kakusanha_caught,
    cooldown_first=5,
    cooldown_last=5,
    cooldown_first_early=True,
    dodge_low=-10,
    dodge_improves_first=True,
    vanish_hurts=True,
    max_hits=5,
    fail=act_msgs(
        "@WYou pour your charged ki into your hands and bring them both forward quickly. @yG@Yo@Wl@wden@W orbs of energy form at the extent of your palms. You fire one massive beam of @yg@Yo@Wl@wden @Wenergy from combining both orbs. The beam flies forward a short distance before you swing your arms upward and the beam follows suit. The beam flies off harmlessly through the air as you lose control over it!@n",
        "",
        "@C$n@W pours $s charged ki into $s hands and brings them both forward quickly. @yG@Yo@Wl@wden@W orbs of energy form at the extent of $s palms. @C$n@W fires one massive beam of @yg@Yo@Wl@wden @Wenergy from combining both orbs. The beam flies forward a short distance before $e swings $s arms upward and the beam follows suit. The beam flies off harmlessly through the air as $e loses control over it!@n",
    ),
    launch=act_msgs(
        "@WYou pour your charged ki into your hands and bring them both forward quickly. @yG@Yo@Wl@wden@W orbs of energy form at the extent of your palms. You fire one massive beam of @yg@Yo@Wl@wden @Wenergy from combining both orbs. The beam flies forward a short distance before you swing your arms upward and the beam follows suit. Above your targets the beam breaks apart into five seperate pieces that follow their victims!@n",
        "",
        "@C$n@W pours $s charged ki into $s hands and brings them both forward quickly. @yG@Yo@Wl@wden@W orbs of energy form at the extent of $s palms. @C$n@W fires one massive beam of @yg@Yo@Wl@wden @Wenergy from combining both orbs. The beam flies forward a short distance before $e swings $s arms upward and the beam follows suit. Above you the beam breaks apart into five seperate pieces that follow their victims!@n",
    ),
    vanish=act_msgs(
        "@C$N@c disappears, avoiding the beam chasing $M!@n",
        "@cYou disappear, avoiding the beam chasing you!@n",
        "@C$N@c disappears, avoiding the beam chasing $M!@n",
    ),
    escape=act_msgs(
        "@c$N@W manages to escape the attack!@n",
        "@WYou manage to escape the attack!@n",
        "@c$N@W manages to escape the attack!@n",
        True,
    ),
    hit=act_msgs(
        "@R$N@r is slammed by one of the beams!@n",
        "@RYou are slammed by one of the beams!@n",
        "@R$N@r is slammed by one of the beams!@n",
        True,
    ),
    damage=kakusanha_damage,
    after=kakusanha_impacts,
)


@ported("do_kakusanha")
def do_kakusanha(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_area_attack(g, ch, argument, KAKUSANHA)


@ported("do_renzo")
def do_renzo(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, RENZOKOU)


@ported("do_tsuihidan")
def do_tsuihidan(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, TSUIHIDAN)
