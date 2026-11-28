"""The basic strikes, as libs/dbat/src/commands/offense/melee.cpp: uppercut, roundhouse, elbow, kick, knee, punch."""


from __future__ import annotations

from dbat.commands.command import ported
from dbat.commands.offense.strike import LEG_THEN_ARM, perform_strike, strike_attack, strike_needs, strike_shot
from dbat.consts import (
    POS_STANDING,
    SKILL_ELBOW,
    SKILL_KICK,
    SKILL_KNEE,
    SKILL_PUNCH,
    SKILL_ROUNDHOUSE,
    SKILL_STYLE,
    SKILL_UPPERCUT,
    aff_flag,
)
from dbat.entities.accessors import char_get_position
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_get_skills_base,
    char_is_frieza,
    char_is_nail,
    getCurPL,
    setStatusKnockedOut,
)
from dbat.net.messages import act_msgs, act_triple
from dbat.structs import GameWorld, char_data
from dbat.systems.combat import handle_knockdown
from dbat.util.cint import cdiv, nn
from dbat.util.rng import rand_number

__all__ = ["do_elbow", "do_kick", "do_knee", "do_punch", "do_roundhouse", "do_uppercut"]


def uppercut_cooldown(s: strike_shot) -> int:
    return 5 if char_is_frieza(s.ch) and char_get_skills_base(s.ch, SKILL_STYLE) >= 75 else 7


def uppercut_knockout(s: strike_shot, where: int) -> None:
    vict = nn(s.vict)
    if where != 2:
        return
    if not char_aff_flagged(vict, aff_flag.knocked) and (
        rand_number(s.g, 1, 8) >= 7
        and (getCurPL(s.g, vict) > cdiv(getCurPL(s.g, s.ch), 5))
        and not char_aff_flagged(vict, aff_flag.sanctuary)
    ):
        act_triple(
            s.g,
            act_msgs("@C$N@W is knocked out!@n", "@WYou are knocked out!@n", "@C$N@W is knocked out!@n", True),
            s.ch,
            None,
            vict,
        )
        setStatusKnockedOut(vict)


def roundhouse_cooldown(s: strike_shot) -> int:
    return 5 if char_is_nail(s.ch) and char_get_skills_base(s.ch, SKILL_STYLE) >= 75 else 7


def roundhouse_knockdown(s: strike_shot, where: int) -> None:
    if (
        where == 2
        and not char_aff_flagged(nn(s.vict), aff_flag.flying)
        and char_get_position(nn(s.vict)) == POS_STANDING
        and rand_number(s.g, 1, 8) >= 7
    ):
        handle_knockdown(s.g, nn(s.vict))


UPPERCUT = strike_attack(
    skill=SKILL_UPPERCUT,
    name="uppercut",
    damtype=5,
    stamina_share=200,
    improve_mode=1,
    limb_hurt=195,
    leg_flag=1,
    fireshield="hand",
    parry=act_msgs(
        "@C$N@W parries your uppercut with a punch of $S own!@n",
        "@WYou parry @C$n's@W uppercut with a punch of your own!@n",
        "@C$N@W parries @c$n's@W uppercut with a punch of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks your uppercut!@n",
        "@WYou move quickly and block @C$n's@W uppercut!@n",
        "@C$N@W moves quickly and blocks @c$n's@W uppercut!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your uppercut!@n",
        "@WYou dodge @C$n's@W uppercut!@n",
        "@C$N@W manages to dodge @c$n's@W uppercut!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your uppercut misses!@n",
        "@C$n@W throws an uppercut at you but somehow misses!@n",
        "@c$n@W throws an uppercut at @C$N@W but somehow misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your uppercut misses!@n",
        "@C$n@W throws an uppercut at you but somehow misses!@n",
        "@c$n@W throws an uppercut at @C$N@W but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou leap up and launch an uppercut into @C$N's@W body!@n",
            "@C$n@W leaps up and launches an uppercut into your body!@n",
            "@c$n@W leaps up and launches an uppercut into @C$N's@W body!@n",
            True,
        ),
        act_msgs(
            "@WYou smash an uppercut into @C$N's@W chin!@n",
            "@C$n@W smashes an uppercut into your chin!@n",
            "@c$n@W smashes an uppercut into @C$N's@W chin!@n",
            True,
        ),
        act_msgs(
            "@WYou uppercut @C$N@W, hitting $M directly in chest!@n",
            "@C$n@W uppercuts you, hitting you directly in the chest!@n",
            "@c$n@W uppercuts @C$N@W, hitting $M directly in the chest!@n",
            True,
        ),
        act_msgs(
            "@WYour poorly aimed uppercut hits @C$N@W in the arm!@n",
            "@C$n@W poorly aims an uppercut and hits you in the arm!@n",
            "@c$n@W poorly aims an uppercut and hits @C$N@W in the arm!@n",
            True,
        ),
        act_msgs(
            "@WYou slam an uppercut into @C$N's@W leg!@n",
            "@C$n@W slams an uppercut into your leg!@n",
            "@c$n@W slams an uppercut into @C$N's@W leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou uppercut $p@W as hard as you can!@n",
    obj_to_room="@C$n@W uppercuts $p@W extremely hard!@n",
    obj_hide=True,
    cooldown_for=uppercut_cooldown,
    on_spot=uppercut_knockout,
)

ROUNDHOUSE = strike_attack(
    skill=SKILL_ROUNDHOUSE,
    name="roundhouse",
    damtype=4,
    stamina_share=180,
    improve_mode=1,
    needs=strike_needs.legs,
    limb_hurt=195,
    leg_flag=1,
    fireshield="leg",
    parry=act_msgs(
        "@C$N@W parries your roundhouse with a punch of $S own!@n",
        "@WYou parry @C$n's@W roundhouse with a punch of your own!@n",
        "@C$N@W parries @c$n's@W roundhouse with a punch of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks your roundhouse!@n",
        "@WYou move quickly and block @C$n's@W roundhouse!@n",
        "@C$N@W moves quickly and blocks @c$n's@W roundhouse!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your roundhouse!@n",
        "@WYou dodge @C$n's@W roundhouse!@n",
        "@C$N@W manages to dodge @c$n's@W roundhouse!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your roundhouse misses!@n",
        "@C$n@W throws a roundhouse at you but somehow misses!@n",
        "@c$n@W throws a roundhouse at @C$N@W but somehow misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your roundhouse misses!@n",
        "@C$n@W throws a roundhouse at you but somehow misses!@n",
        "@c$n@W throws a roundhouse at @C$N@W but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou spin in mid air and land a kick into @C$N's@W body!@n",
            "@C$n@W spins in mid air and lands a kick into your body!@n",
            "@c$n@W spins in mid air and lands a kick into @C$N's@W body!@n",
            True,
        ),
        act_msgs(
            "@WYou spin a fierce roundhouse into @C$N's@W gut!@n",
            "@C$n@W spins a fierce roundhouse into your gut!@n",
            "@c$n@W spins a fierce roundhouse into @C$N's@W gut!@n",
            True,
        ),
        act_msgs(
            "@WYou throw a roundhouse at @C$N@W, hitting $M directly in the neck!@n",
            "@C$n@W throws a roundhouse at you, hitting YOU directly in the neck!@n",
            "@c$n@W throws a roundhouse at @C$N@W, hitting $M directly in the face!@n",
            True,
        ),
        act_msgs(
            "@WYour poorly aimed roundhouse hits @C$N@W in the arm!@n",
            "@C$n@W poorly aims a roundhouse and hits you in the arm!@n",
            "@c$n@W poorly aims a roundhouse and hits @C$N@W in the arm!@n",
            True,
        ),
        act_msgs(
            "@WYou slam a roundhouse into @C$N's@W leg!@n",
            "@C$n@W slams a roundhouse into your leg!@n",
            "@c$n@W slams a roundhouse into @C$N's@W leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou roundhouse $p@W as hard as you can!@n",
    obj_to_room="@C$n@W roundhouses $p@W extremely hard!@n",
    obj_hide=True,
    cooldown_for=roundhouse_cooldown,
    on_spot=roundhouse_knockdown,
)

ELBOW = strike_attack(
    skill=SKILL_ELBOW,
    name="elbow",
    damtype=2,
    cooldown=6,
    stamina_share=300,
    fireshield="elbow",
    spent_hurts_first=True,
    spent_free=True,
    parry=act_msgs(
        "@C$N@W parries your elbow with an elbow of $S own!@n",
        "@WYou parry @C$n's@W elbow with one of your own!@n",
        "@C$N@W parries @c$n's@W elbow with an elbow of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W blocks your elbow strike!@n",
        "@WYou block @C$n's@W elbow strike!@n",
        "@C$N@W blocks @c$n's@W elbow strike!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W dodges your elbow strike!@n",
        "@WYou dodge @C$n's@W elbow strike!@n",
        "@C$N@W dodges @c$n's@W elbow strike!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it, your elbow strike misses!@n",
        "@C$n@W throws an elbow strike at you, but thankfully misses!@n",
        "@c$n@W throws an elbow strike at @C$N@W, but misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it, your elbow strike misses!@n",
        "@C$n@W throws an elbow stike at you, but thankfully misses!@n",
        "@c$n@W throws an elbow strike at @C$N@W, but misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou slam your elbow into @C$N's@W body!@n",
            "@C$n@W slams $s elbow into your body!@n",
            "@c$n@W slams $s elbow into @C$N's@W body!@n",
            True,
        ),
        act_msgs(
            "@WYou slam your elbow into @C$N's@W face!@n",
            "@C$n@W slams $s elbow into your face!@n",
            "@c$n@W slams $s elbow into @C$N's@W face!@n",
            True,
        ),
        act_msgs(
            "@WYou land your elbow against @C$N's@W gut!@n",
            "@C$n@W lands $s elbow against your gut!@n",
            "@C$n@W lands $s elbow against @C$N's@W gut!@n",
            True,
        ),
        act_msgs(
            "@WYou land your elbow against @C$N's@W leg!@n",
            "@C$n@W lands $s elbow against your leg!@n",
            "@C$n@W lands $s elbow against @C$N's@W leg!@n",
            True,
        ),
        act_msgs(
            "@WYou land your elbow against @C$N's@W arm!@n",
            "@C$n@W lands $s elbow against your arm!@n",
            "@C$n@W lands $s elbow against @C$N's@W arm!@n",
            True,
        ),
    ),
    spots=LEG_THEN_ARM,
    obj_to_char="@WYou elbow stike $p@W as hard as you can!@n",
    obj_to_room="@C$n@W elbow strikes $p@W extremely hard!@n",
    obj_hide=True,
)

KICK = strike_attack(
    skill=SKILL_KICK,
    name="kick",
    damtype=1,
    cooldown=5,
    stamina_share=400,
    needs=strike_needs.legs,
    fireshield="leg",
    spent_hurts_first=True,
    parry=act_msgs(
        "@C$N@W parries your kick with a kick of $S own!@n",
        "@WYou parry @C$n's@W kick with one of your own!@n",
        "@C$N@W parries @c$n's@W kick with a kick of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W blocks your kick!@n", "@WYou block @C$n's@W kick!@n", "@C$N@W blocks @c$n's@W kick!@n", True
    ),
    dodge=act_msgs(
        "@C$N@W dodges your kick!@n", "@WYou dodge @C$n's@W kick!@n", "@C$N@W dodges @c$n's@W kick!@n", True
    ),
    miss=act_msgs(
        "@WYou can't believe it, your kick misses!@n",
        "@C$n@W throws a kick at you, but thankfully misses!@n",
        "@c$n@W throws a kick at @C$N@W, but misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it, your kick misses!@n",
        "@C$n@W throws a kick at you, but thankfully misses!@n",
        "@c$n@W throws a kick at @C$N@W, but misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou slam your foot into @C$N's@W body!@n",
            "@C$n@W slams $s foot into your body!@n",
            "@c$n@W slams $s foot into @C$N's@W body!@n",
            True,
        ),
        act_msgs(
            "@WYou slam your foot into @C$N's@W face!@n",
            "@C$n@W slams $s foot into your face!@n",
            "@c$n@W slams $s foot into @C$N's@W face!@n",
            True,
        ),
        act_msgs(
            "@WYou land your foot against @C$N's@W gut!@n",
            "@C$n@W lands $s foot against your gut!@n",
            "@C$n@W lands $s foot against @C$N's@W gut!@n",
            True,
        ),
        act_msgs(
            "@WYou land your foot against @C$N's@W leg!@n",
            "@C$n@W lands $s foot against your leg!@n",
            "@C$n@W lands $s foot against @C$N's@W leg!@n",
            True,
        ),
        act_msgs(
            "@WYou land your foot against @C$N's@W arm!@n",
            "@C$n@W lands $s foot against your arm!@n",
            "@C$n@W lands $s foot against @C$N's@W arm!@n",
            True,
        ),
    ),
    spots=LEG_THEN_ARM,
    obj_to_char="@WYou kick $p@W as hard as you can!@n",
    obj_to_room="@C$n@W kicks $p@W extremely hard!@n",
    obj_hide=True,
)

KNEE = strike_attack(
    skill=SKILL_KNEE,
    name="knee strike",
    damtype=3,
    cooldown=6,
    stamina_share=250,
    needs=strike_needs.legs,
    fireshield="knee",
    spent_hurts_first=True,
    spent_free=True,
    parry=act_msgs(
        "@C$N@W parries your knee with a knee of $S own!@n",
        "@WYou parry @C$n's@W knee with one of your own!@n",
        "@C$N@W parries @c$n's@W knee with a knee of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W blocks your knee strike!@n",
        "@WYou block @C$n's@W knee strike!@n",
        "@C$N@W blocks @c$n's@W knee strike!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W dodges your knee strike!@n",
        "@WYou dodge @C$n's@W knee strike!@n",
        "@C$N@W dodges @c$n's@W knee strike!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it, your knee strike misses!@n",
        "@C$n@W throws a knee strike at you, but thankfully misses!@n",
        "@c$n@W throws a knee strike at @C$N@W, but misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it, your  knee strike misses!@n",
        "@C$n@W throws a knee stike at you, but thankfully misses!@n",
        "@c$n@W throws a knee strike at @C$N@W, but misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou slam your knee into @C$N's@W body!@n",
            "@C$n@W slams $s knee into your body!@n",
            "@c$n@W slams $s knee into @C$N's@W body!@n",
            True,
        ),
        act_msgs(
            "@WYou slam your knee into @C$N's@W face!@n",
            "@C$n@W slams $s knee into your face!@n",
            "@c$n@W slams $s knee into @C$N's@W face!@n",
            True,
        ),
        act_msgs(
            "@WYou land your knee against @C$N's@W gut!@n",
            "@C$n@W lands $s knee against your gut!@n",
            "@C$n@W lands $s knee against @C$N's@W gut!@n",
            True,
        ),
        act_msgs(
            "@WYou land your knee against @C$N's@W leg!@n",
            "@C$n@W lands $s knee against your leg!@n",
            "@C$n@W lands $s knee against @C$N's@W leg!@n",
            True,
        ),
        act_msgs(
            "@WYou land your knee against @C$N's@W arm!@n",
            "@C$n@W lands $s knee against your arm!@n",
            "@C$n@W lands $s knee against @C$N's@W arm!@n",
            True,
        ),
    ),
    spots=LEG_THEN_ARM,
    obj_to_char="@WYou knee stike $p@W as hard as you can!@n",
    obj_to_room="@C$n@W knee strikes $p@W extremely hard!@n",
    obj_hide=True,
)

PUNCH = strike_attack(
    skill=SKILL_PUNCH,
    name="punch",
    damtype=0,
    cooldown=4,
    stamina_share=500,
    fireshield="hand",
    parry=act_msgs(
        "@C$N@W parries your punch with a punch of $S own!@n",
        "@WYou parry @C$n's@W punch with a punch of your own!@n",
        "@C$N@W parries @c$n's@W punch with a punch of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks your punch!@n",
        "@WYou move quickly and block @C$n's@W punch!@n",
        "@C$N@W moves quickly and blocks @c$n's@W punch!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your punch!@n",
        "@WYou dodge @C$n's@W punch!@n",
        "@C$N@W manages to dodge @c$n's@W punch!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your punch misses!@n",
        "@C$n@W throws a punch at you but somehow misses!@n",
        "@c$n@W throws a punch at @C$N@W but somehow misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your punch misses!@n",
        "@C$n@W throws a punch at you but somehow misses!@n",
        "@c$n@W throws a punch at @C$N@W but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou slam your fist into @C$N's@W body!@n",
            "@C$n@W slams $s fist into your body!@n",
            "@c$n@W slams $s fist into @C$N's@W body!@n",
            True,
        ),
        act_msgs(
            "@WYou slam your fist into @C$N's@W face!@n",
            "@C$n@W slams $s fist into your face!@n",
            "@c$n@W slams $s fist into @C$N's@W face!@n",
            True,
        ),
        act_msgs(
            "@WYou punch @C$N@W directly in the gut!@n",
            "@C$n@W punches you directly in the gut!@n",
            "@c$n@W punches @C$N@W directly in the gut!@n",
            True,
        ),
        act_msgs(
            "@WYou punch @C$N@W in the arm!@n",
            "@C$n@W punches you in the arm!@n",
            "@c$n@W punches @C$N@W in the arm!@n",
            True,
        ),
        act_msgs(
            "@WYou punch @C$N@W in the leg!@n",
            "@C$n@W punches you in the leg!@n",
            "@c$n@W punches @C$N@W in the arm!@n",
            True,
        ),
    ),
    obj_to_char="@WYou punch $p@W as hard as you can!@n",
    obj_to_room="@C$n@W punches $p@W extremely hard!@n",
    obj_hide=True,
)


@ported("do_uppercut")
def do_uppercut(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_strike(g, ch, argument, UPPERCUT)


@ported("do_roundhouse")
def do_roundhouse(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_strike(g, ch, argument, ROUNDHOUSE)


@ported("do_elbow")
def do_elbow(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_strike(g, ch, argument, ELBOW)


@ported("do_kick")
def do_kick(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_strike(g, ch, argument, KICK)


@ported("do_knee")
def do_knee(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_strike(g, ch, argument, KNEE)


@ported("do_punch")
def do_punch(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_strike(g, ch, argument, PUNCH)
