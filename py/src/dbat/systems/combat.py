"""The Real Dragonball Battle System's utilities, as libs/dbat/src/systems/combat.cpp: what attacks share (hitting,
defending, damage and its types, hurting and dying, cooldowns, combos), and the area attacks' upkeep (huge_update,
homing_update)."""

# ruff: noqa: E501, SIM102, SIM108 - made from the C++ one for one

from __future__ import annotations

from functools import cache

from dbat.combat.accuracy import speed_edge
from dbat.combat.damage import attack_damage
from dbat.combat.defence import Defences, defences, dodge_roll, evasion, parry_roll
from dbat.combat.kinds import AttackKind, DamageSort, Flight, GroupAttack, HitSpot
from dbat.consts import (
    VAL_ALL_HEALTH,
    AffFlag,
    ExtraFlag,
    Material,
    MobFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    Sector,
    WearSlot,
    act_to,
)
from dbat.entities import Character
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.entities.iterate import room_contents, room_people
from dbat.entities.room_utils import (
    room_get_dmg,
    room_get_geffect,
    room_of,
    room_sect,
    room_set_dmg,
    room_set_geffect,
)
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, obj_vnum, room_vnum
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
lazy from dbat.combat.death import die
lazy from dbat.combat.hit import Hit
lazy from dbat.combat.rewards import kill_gain
lazy from dbat.commands.base import Command
lazy from dbat.commands.objects import CmdGet, perform_remove
lazy from dbat.commands.offense.attack import CmdAttack
lazy from dbat.commands.offense.melee import CmdElbow, CmdKick, CmdKnee, CmdPunch, CmdRoundhouse, CmdUppercut
lazy from dbat.commands.offense.melee_special import CmdBash, CmdHeadbutt, CmdHeeldrop, CmdSlam, CmdTailwhip
lazy from dbat.db.players.pfile import save_char
lazy from dbat.dg.messages import send_to_zone
lazy from dbat.entities.objects import obj_get_vnum, read_object
lazy from dbat.entities.relocate import obj_to_room
lazy from dbat.net.messages import act, act_target, send_to_room
lazy from dbat.olc.genzon import find_zone_by_thing
lazy from dbat.systems.fight import (
    impact_sound,
)
lazy from dbat.systems.techniques import (
    tech_handle_burn,
    tech_handle_zanzoken,
    tech_impact_scenery,
)

__all__ = [
    "check_ruby",
    "combine_attacks",
    "dam_eq_loc",
    "dodge_ki",
    "handle_knockdown",
    "handle_multihit",
    "handle_spiral",
    "homing_update",
    "huge_update",
    "parry_ki",
    "roll_balance",
]


# The physical attacks a combo or the last attack repeats, by number: (command, whether it counts as a second throw in
# a combo)
@cache
def _physical_attacks() -> dict[AttackKind | None, tuple[type[Command], bool]]:
    return {
        AttackKind.PUNCH: (CmdPunch, False), AttackKind.KICK: (CmdKick, False), AttackKind.ELBOW: (CmdElbow, False), AttackKind.KNEE: (CmdKnee, False),
        AttackKind.ROUNDHOUSE: (CmdRoundhouse, False), AttackKind.UPPERCUT: (CmdUppercut, False), AttackKind.SLAM: (CmdSlam, True), AttackKind.HEELDROP: (CmdHeeldrop, True),
        AttackKind.BASH: (CmdBash, True), AttackKind.HEADBUTT: (CmdHeadbutt, False), AttackKind.TAILWHIP: (CmdTailwhip, True),
    }  # fmt: skip


def handle_multihit(g: GameWorld, ch: Character, vict: Character) -> None:
    perc = ch.aff_abils.dex
    prob = vict.aff_abils.dex

    # Let's give the victim a bit of automatic favor due to "luck"
    prob += rand_number(g, 1, 15)
    # Some otherwise inclined "luck" for the attacker
    perc += rand_number(g, -5, 5)

    if ch.throws >= 3:
        ch.throws = 0
        return
    if ch.throws == -1:
        ch.throws = 0

    # Racial bonuses
    if ch.race is Race.KONATSU:
        perc = int(perc * 1.5)
    if ch.has_genome(Race.KONATSU):
        perc = int(perc * 1.4)

    if ch.is_npc():
        perc = int(perc - perc * 0.3)

    # Weapons have less chance to multihit
    if ch.last_blow is AttackKind.WEAPON:
        perc = int(perc * 0.75)

    amt = 70

    style = ch.skill(Skill.FIGHTING_ARTS)
    for least, cut in ((100, 0.1), (80, 0.08), (60, 0.06), (40, 0.04), (20, 0.02)):
        if style >= least:
            amt = int(amt - amt * cut)
            break

    # Critical Failure
    if axion_dice(g, 0) < amt:
        prob += 500

    # Success!
    if perc >= prob:
        act(
            g,
            "@Y...in a lightning flash of speed you attack @y$N@Y again!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        act(
            g,
            "@Y...in a lightning flash of speed @y$n@Y attacks YOU again!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
        act(
            g,
            "@Y...in a lightning flash of speed @y$n@Y attacks @y$N@Y again!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.notvict),
        )
        ch.throws += 1
        set_flag(ch, PlayerFlag.MULTIHIT, True)
        buf = str_format("{}", vict.display_name())
        if ch.combo is not None:
            attack = _physical_attacks().get(ch.combo)
            if attack is not None:
                attack[0].run(ch, buf)
                if attack[1]:
                    ch.throws += 1
        elif ch.last_blow is AttackKind.WEAPON:
            CmdAttack.run(ch, buf)
        else:
            # Repeat the last physical attack command that was issued instead of always falling back to punch/kick.
            # (unknown / weapon attack: fall back to punch)
            _physical_attacks().get(ch.last_blow, (CmdPunch, False))[0].run(ch, buf)


def combine_attacks(g: GameWorld, ch: Character, vict: Character) -> None:
    bonus = 0
    maxki = 0.0
    totalmem = 1
    attspd = 0
    blockable = True
    same = True
    attsk = 0
    joint = nn(ch.combine)
    attavg = ch.skill(joint.skill)
    burn = False
    shocked = False
    if joint is GroupAttack.KAMEHAMEHA:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You cup your hands at your sides and a ball of @Benergy@W forms there. You chant @B'@CKaaaaameeeehaaaameeee@B'@W and then fire a @RKamehameha@W wave at @r$N@W while screaming @B'@CHAAAAAAAAAAAAAAAAAAAAA!@B'@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W cups $s hands be $s side and chants @B'@CKaaaameeeehaaaameee@B'@W. A ball of energy forms in $s hands and he quickly brings them forward and fires a @RKamehameha @Wat @rYOU@W while screaming @B'@CHAAAAAAAAAAAAAAAAAAAAA!@B'@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W cups $s hands be $s side and chants @B'@CKaaaameeeehaaaameee@B'@W. A ball of energy forms in $s hands and he quickly brings them forward and fires a @RKamehameha @Wat @r$N@W while screaming @B'@CHAAAAAAAAAAAAAAAAAAAAA!@B'@n@n"
        maxki = 0.15
        attspd += 2
        bonus = int(bonus + ch.maximum_stamina() * 0.02)
    elif joint is GroupAttack.GALIK_GUN:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You throw your hands forward and launch a purple beam of energy at @r$N@n while shouting @B'@mGalik Gun!@B'@W"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W throws $s arms forward and launches a purple beam at @rYOU@W while shouting @B'@mGalik Gun!@B'@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W throws $s arms forward and launches a purple beam at @r$N@W while shouting @B'@mGalik Gun!@B'@n"
        maxki = 0.15
        attspd += 1
        bonus = int(bonus + ch.maximum_ki() * 0.5)
    elif joint is GroupAttack.MASENKO:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You raise your hands above your head with one resting atop the other and begin to pour your charged energy to that point. As soon as the energy is ready you shout @B'@RMasenko Ha!@B'@W and bringing your hands down you launch a bright reddish orange beam at @r$N@W!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W raises $s hands above $s head and energy quicly pools there. Suddenly $e brings $s hands down and shouts @B'@RMasenko Ha!@B'@W as a bright reddish orange beam launches toward @rYOU!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W raises $s hands above $s head and energy quicly pools there. Suddenly $e brings $s hands down and shouts @B'@RMasenko Ha!@B'@W as a bright reddish orange beam launches toward @r$N!@n"
        maxki = 0.15
        attspd += 1
        bonus = int(bonus + ch.maximum_ki() * 0.5)
    elif joint is GroupAttack.DEATHBEAM:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! With a quick motion you point at @r$N@W and launch a lightning fast @MDeathbeam@W!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! With a quick motion $e points $s finger at @rYOU@W and launches a lightning fast @MDeathbeam@W!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! With a quick motion $e points $s finger at @r$N@W and launches a lightning fast @MDeathbeam@W!@n"
        maxki = 0.1
        attspd += 4
    elif joint is GroupAttack.HONOO:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! With your energy ready you breath out toward @r$N@W jets of incredibly hot flames in the form of a deadly @rHonoo@W!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! Sudden jets of flame burst forth from $s mouth at @RYOU@W in the form of a deadly @rHonoo@W!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! Sudden jets of flame burst forth from $s mouth at @R$N@W in the form of a deadly @rHonoo@W!@n"
        maxki = 0.125
        attspd += 2
        burn = True
    elif joint is GroupAttack.TWIN_SLASH:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! With your energy prepared you poor it into your blade and accelerate your body to incredible speeds toward @r$N! You leave two glowing green marks behind on $S body in a single instant as your @GTwin Slash@W hits!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! Raising $s sword @Y$n@W accelerates toward @rYOU@W with incredible speed! Two glowing green slashes are left on YOUR body from $s successful @GTwin Slash@W!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! Raising $s sword @Y$n@W accelerates toward @r$N@W with incredible speed! Two glowing green slashes are left on @R$N's@W body from the successful @GTwin Slash@W!@n"
        maxki = 0.125
        attspd += 2
        blockable = False
    elif joint is GroupAttack.HELL_FLASH:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You stick one of each of your hands in your armpits and detach them. With your hands detached your point the exposed arm cannons at @r$N@W and launch a massive @RHell Flash@W at $M!"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W sticks one of each of $s hands in $s armpits and detaches them there. With the hands detached $e aims $s exposed arm cannons at @RYOU@W and launches a massive @RHell Flash@W!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W sticks one of each of $s hands in $s armpits and detaches them there. With the hands detached $e aims $s exposed arm cannons at @R$N@W and launches a massive @RHell Flash@W!@n"
        maxki = 0.2
        attspd += 1
    elif joint is GroupAttack.PSYCHIC_BLAST:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! With your energy ready you look at @R$N@W as the blue light of your @CPsychic Blast@W launches from your head toward $S!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! A blue light, identifying a @CPsychic Blast@W, launches from @Y$n's@W toward @RYOUR HEAD@W!"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! A blue light, identifying a @CPsychic Blast@W, launches from @Y$n's@W toward @R$N's@W head!"
        maxki = 0.125
        attspd += 1
        shocked = True
    elif joint is GroupAttack.CRUSHER_BALL:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! Pooling your energy you form a large ball of red energy above an upraised palm. Slamming your other hand into it you launch it toward @r$N@W while shouting @B'@RCrusher Ball@B'@W!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W raises a palm above his head and red energy begins to pool there. As the energy completes the formation of a ball @Y$n@W slams $s other hand into it and launches it at @rYOU@W while shouting @B'@RCrusher Ball@B'@W!"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W raises a palm above his head and red energy begins to pool there. As the energy completes the formation of a ball @Y$n@W slams $s other hand into it and launches it at @r$N@W while shouting @B'@RCrusher Ball@B'@W!"
        maxki = 0.2
    elif joint is GroupAttack.WATER_SPIKES:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! Using your energy to form a ball of water between your hands you then raise the ball above your head. Several spiked of ice form from the ball of water and you hurl them at @r$N@W!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! Forming a ball of water between $s palms with $s energy @Y$n@W then raises the ball of water above $s head. Suddenly several spikes of ice form from the water and $e launches them at @rYOU@W!"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! Forming a ball of water between $s palms with $s energy @Y$n@W then raises the ball of water above $s head. Suddenly several spikes of ice form from the water and $e launches them at @r$N@W!"
        maxki = 0.14
    elif joint is GroupAttack.TRIBEAM:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You form a triangle with your hands and aim the center of the triangle at @r$N@W. With the sudden shout @B'@YTribeam@B'@W you release your prepared energy at $M in the form of a beam!"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W forms a triangle with $s hands and aims the center at @rYOU@W! With the sudden shout @B'@YTribeam@B'@W a large beam of energy flashes toward @rYOU!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W forms a triangle with $s hands and aims the center at @r$N@W! With the sudden shout @B'@YTribeam@B'@W a large beam of energy flashes toward @r$N!@n"
        maxki = 0.2
        attspd += 2
        bonus = int(bonus + ch.effective_maximum_power_level() * 0.5)
    elif joint is GroupAttack.STAR_BREAKER:
        chbuf = "@WPositioning yourself in the center of your group, you call out to your allies to launch a group attack! You raise your right hand above your head as dark red energy begins to pool in your slightly cupped hand, while purple arcs of electricity flow up your left arm. Slamming both hands together, you shout @B'@YStarbreaker@B'@W and release your prepared energy at $M in the form of a ball!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W raises $s right hand, pooling dark red energy in the palm. @Y$n@W slams both their hands together, shouting @B'@YStarbreaker@B'@W, a ball of energy flashes toward @rYOU!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W raises their right hand above their head, pooling dark red energy. @Y$n@W slams both their hands together, shouting @B'@YStarbreaker@B'@W, a ball of energy flashes toward @r$N!@n"
        maxki = 0.2
        bonus = int(bonus + ch.maximum_ki() * 0.6)
    elif joint is GroupAttack.SEISHOU_ENKO:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You open your mouth and aim at @r$N@W. You grunt as you release your prepared energy at $M in the form of a beam!"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W opens $s mouth and aims at @rYOUW! With the sudden grunt, a large beam flashes towards @rYOU@n!"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W opens $s mouth and aims at @rYOUW! With the sudden grunt, a large beam flashes toward @r$N@n!"
        maxki = 0.125
        attspd += 35
    elif joint is GroupAttack.RENZOKOU_ENERGY_DAN:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You slam your hands together and aim at @r$n@W. With the sudden shout @B'@YRenzoku Energy Dan@B'@W you release your prepared energy in the form of hundreds of ki blasts!"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W slams both $s hands together and aims at @rYOUW! With the sudden shout @B'@YRenzoku Energy Dan@B'@W hundreds of ki blasts flash towards @rYOU!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W slams $s hands together and aims at @r$N@W! With the sudden shout @B'@YRenzoku Energy Dan@B'@W hundreds of ki blasts flash towards @r$N!@n"
        maxki = 0.125
        attspd += 6
    else:
        send_to_imm(g, str_format("ERROR: Combine attacks failure for: {}", ch.display_name()))
        ch.send("An error has been logged. Be patient while waiting for Iovan's response.\r\n")
        return
    totki = 0
    act(g, chbuf, True, ch, None, vict, act_target(act_to.actor))
    act(g, victbuf, True, ch, None, vict, act_target(act_to.vict))
    act(g, rmbuf, True, ch, None, vict, act_target(act_to.notvict))
    if ch.charge >= ch.maximum_ki() * maxki:
        totki = int(totki + ch.maximum_ki() * maxki)
        ch.charge = int(ch.charge - ch.maximum_ki() * maxki)
    else:
        totki += ch.charge
        ch.charge = 0
    for fol in ch.followers:
        if not has_flag(fol, AffFlag.GROUP):
            continue
        if fol.combine is not joint:
            same = False
        if fol.charge >= fol.maximum_ki() * maxki:
            totki = int(totki + fol.maximum_ki() * maxki)
            fol.charge = int(fol.charge - fol.maximum_ki() * maxki)
        else:
            totki += fol.charge
            fol.charge = 0
        totalmem += 1
        # quirk: one who has readied nothing joins with the last of them, and a blank name
        attavg += fol.skill(fol.combine.skill if fol.combine is not None else GroupAttack.RENZOKOU_ENERGY_DAN.skill)
        called = fol.combine.label if fol.combine is not None else "\n"
        folbuf = str_format("@Y$n@W times and merges $s @B'@R{}@B'@W into the group attack!@n", called)
        folbuf2 = str_format("@WYou time and merge your @B'@R{}@B'@W into the group attack!@n", called)
        act(g, folbuf, True, fol, None, None, act_target(act_to.room))
        act(g, folbuf2, True, fol, None, None, act_target(act_to.actor))
    totki += bonus
    if same:
        totki += bonus
    attsk = attavg // totalmem
    if joint is not GroupAttack.TWIN_SLASH:
        if attspd + attsk < vict.skill(Skill.DODGE) + ch.aff_abils.cha // 10:
            act(
                g,
                "@GYou manage to dodge nimbly through the combined attack of your enemies!@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n@G manages to dodge nimbly through the combined attack!@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.room),
            )
            return
        if blockable and attspd + attsk < vict.skill(Skill.BLOCK) + ch.aff_abils.str // 10:
            act(
                g,
                "@GYou manage to effectivly block the combined attack of your enemies with the help of your great strength!@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n@G manages to dodge nimbly through the combined attack!@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.room),
            )
            return
    if burn:
        tech_handle_burn(g, ch, vict, 3)
    if shocked:
        if not has_flag(vict, AffFlag.SHOCKED) and rand_number(g, 1, 4) == 4 and not has_flag(vict, AffFlag.SANCTUARY):
            act(g, "@MYour mind has been shocked!@n", True, vict, None, None, act_target(act_to.actor))
            act(g, "@M$n@m's mind has been shocked!@n", True, vict, None, None, act_target(act_to.room))
            set_flag(vict, AffFlag.SHOCKED, True)
    Hit(ch, vict, totki, DamageSort.KI).deal()
    if same:
        for foll in ch.followers:
            foll.send("@YS@yy@Yn@ye@Yr@yg@Yi@ys@Yt@yi@Yc @yB@Yo@yn@Yu@ys@Y!@n\r\n")
        ch.send("@YS@yy@Yn@ye@Yr@yg@Yi@ys@Yt@yi@Yc @yB@Yo@yn@Yu@ys@Y!@n\r\n")


def check_ruby(g: GameWorld, ch: Character) -> bool:
    ruby = None
    for obj in ch.inventory:
        if ruby is None and obj_get_vnum(g, obj) == obj_vnum(6600) and has_flag(obj, ExtraFlag.HOT):
            ruby = obj

    if ruby is not None:
        act(
            g,
            "@RYour $p@R flares up and disappears. Your fire attack has been aided!@n",
            True,
            ch,
            ruby,
            None,
            act_target(act_to.actor),
        )
        act(g, "@R$n's@R $p@R flares up and disappears!@n", True, ch, ruby, None, act_target(act_to.room))
        ruby.extract()
        return True
    return False


def roll_balance(g: GameWorld, ch: Character) -> int:
    """For getting into a better combat position"""
    chance = 0

    if ch.is_npc():
        level = ch.total_level()
        for least, lo, hi in ((100, 80, 100), (80, 75, 90), (70, 70, 80), (60, 65, 75), (50, 50, 60)):
            if level >= least:
                chance = rand_number(g, lo, hi)
                break
    elif ch.skill(Skill.BALANCE) > 50:
        chance = ch.skill(Skill.BALANCE)

    return chance


def handle_knockdown(g: GameWorld, ch: Character) -> None:
    chance = 0

    if ch.is_npc():
        level = ch.total_level()
        for least, lo, hi in ((100, 35, 45), (90, 25, 35), (70, 15, 25), (50, 10, 15), (30, 5, 10)):
            if level >= least:
                chance = rand_number(g, lo, hi)
                break
    else:
        chance = int(ch.skill(Skill.BALANCE) * 0.5)

    if chance > axion_dice(g, 0):
        act(
            g,
            "@mYou are @GALMOST@m knocked off your feet, but your great balance helps you keep your footing!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@W$n@m is @GALMOST@m knocked off $s feet, but $s great balance helps $m keep $s footing!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        act(g, "@mYou are knocked off your feet!@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@W$n@m is knocked off $s feet!@n", True, ch, None, None, act_target(act_to.room))
        ch.position = Position.SITTING


def dam_eq_loc(g: GameWorld, vict: Character | None, area: HitSpot) -> None:
    """Damages what vict wears where a hit landed."""
    if vict is None or vict.current_power_level() <= 0:
        return

    places = area.worn
    location = places[rand_number(g, 1, len(places)) - 1]
    _damage_eq(g, vict, location)


def _eq_damage_aftermath(g: GameWorld, vict: Character) -> None:
    if has_flag(vict, AffFlag.BLESS):
        vict.send("@c...But your blessing seems to have partly mended this damage.@n\r\n")
        act(
            g,
            "@c...but @C$N's@c body glows blue for a moment and the damage mends a little.@n",
            True,
            None,
            None,
            vict,
            act_target(act_to.notvict),
        )
    elif has_flag(vict, AffFlag.CURSE):
        vict.send("@r...and your curse seems to have made the damage three times worse!@n\r\n")
        act(
            g,
            "@c...but @C$N's@c body glows red for a moment and the damage grow three times worse!@n",
            True,
            None,
            None,
            vict,
            act_target(act_to.notvict),
        )


def _damage_eq(g: GameWorld, vict: Character, location: WearSlot) -> None:
    eq = vict.equipment[location]
    if eq is not None and rand_number(g, 1, 20) >= 19 and not has_flag(vict, AffFlag.SANCTUARY):
        if has_flag(eq, ExtraFlag.UNBREAKABLE):
            return

        loss = rand_number(g, 2, 5)

        if obj_get_vnum(g, eq) in (obj_vnum(20099), obj_vnum(20098)):
            loss = 1

        if has_flag(vict, AffFlag.CURSE):
            loss *= 3
        elif has_flag(vict, AffFlag.BLESS) and rand_number(g, 1, 3) == 3:
            loss = 1
        elif has_flag(vict, AffFlag.BLESS):
            return

        eq.value[VAL_ALL_HEALTH] = eq.value[VAL_ALL_HEALTH] - loss
        if eq.value[VAL_ALL_HEALTH] <= 0:
            eq.value[VAL_ALL_HEALTH] = 0
            set_flag(eq, ExtraFlag.BROKEN, True)
            act(g, "@WYour $p@W completely breaks!@n", False, None, eq, vict, act_target(act_to.vict))
            act(g, "@C$N's@W $p@W completely breaks!@n", False, None, eq, vict, act_target(act_to.notvict))
            perform_remove(g, vict, location)
            if not vict.is_npc():
                save_char(g, vict)
        elif eq.material() in (Material.LEATHER, Material.COTTON, Material.SILK):
            act(g, "@WYour $p@W rips a little!@n", False, None, eq, vict, act_target(act_to.vict))
            act(g, "@C$N's@W $p@W rips a little!@n", False, None, eq, vict, act_target(act_to.notvict))
            _eq_damage_aftermath(g, vict)
        else:
            act(g, "@WYour $p@W cracks a little!@n", False, None, eq, vict, act_target(act_to.vict))
            act(g, "@C$N's@W $p@W cracks a little!@n", False, None, eq, vict, act_target(act_to.notvict))
            _eq_damage_aftermath(g, vict)


def huge_update(g: GameWorld) -> None:
    dge = 0
    skill = 0
    bonus = 1
    count = 0
    dmg = 0
    ch = None
    for k in g.each_object():
        if k.aucter > 0 and k.aucTime + 604800 <= game_now(g):
            if k.in_room != room_vnum(0) and k.in_room == room_vnum(80):
                inroom = k.in_room
                set_flag(room_of(g, inroom), RoomFlag.HOUSE_CRASH, False)
                k.extract()
                continue
        if k.kicharge <= 0:
            continue
        if obj_get_vnum(g, k) != obj_vnum(82) and obj_get_vnum(g, k) != obj_vnum(83):
            continue
        if k.distance <= 0:
            if k.kitype is Skill.GENKI_DAMA:
                if nn(k.target).in_room == k.in_room:
                    ch = nn(k.user)
                    if ch.in_room == k.in_room:
                        bonus = 2
                    act(
                        g,
                        "@WThe large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W descends on YOU! It eclipses everything above you as it crushes down into you! You struggle against it with all your might!@n",
                        True,
                        nn(k.target),
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@WThe large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W descends on @C$n@W! It completely obscures $m from view as it crushes into $s body! It appears to be facing some resistance from $m!@n",
                        True,
                        nn(k.target),
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    send_to_room(g, k.in_room, "\r\n")
                    if nn(k.target).current_power_level() * bonus < k.kicharge * 5:
                        act(
                            g,
                            "@WYour strength is no match for the power of the attack! It slowly grinds into you before exploding into a massive blast!@n",
                            True,
                            nn(k.target),
                            None,
                            None,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@C$n@W's strength is no match for the power of the attack! It slowly grinds into $m before exploding into a massive blast!@n",
                            True,
                            nn(k.target),
                            None,
                            None,
                            act_target(act_to.room),
                        )
                        skill = ch.skill_for_attempt(Skill.GENKI_DAMA)
                        dmg = int(k.kicharge * 1.25)
                        Hit(ch, nn(k.target), dmg, DamageSort.KI).deal()
                        dmg = dmg // 2
                        for vict in room_people(g, k.in_room):
                            if vict == ch:
                                continue
                            if has_flag(vict, AffFlag.SPIRIT) and not vict.is_npc():
                                continue
                            if vict == nn(k.target):
                                continue
                            if has_flag(vict, AffFlag.GROUP):
                                if vict.master == ch:
                                    continue
                                if ch.master == vict:
                                    continue
                                if vict.master == ch.master:
                                    continue
                            if vict.total_level() <= 8 and not vict.is_npc():
                                continue
                            if has_flag(vict, MobFlag.NOKILL):
                                continue
                            dge = dodge_roll(vict)
                            if (
                                (
                                    (not vict.is_npc() and vict.race is Race.ICER and rand_number(g, 1, 30) >= 28)
                                    or has_flag(vict, AffFlag.ZANZOKEN)
                                )
                                and (vict.current_stamina()) >= 1
                                and vict.position != Position.SLEEPING
                            ):
                                act(
                                    g,
                                    "@C$N@c disappears, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.actor),
                                )
                                act(
                                    g,
                                    "@cYou disappear, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.vict),
                                )
                                act(
                                    g,
                                    "@C$N@c disappears, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.notvict),
                                )
                                set_flag(vict, AffFlag.ZANZOKEN, False)
                                vict.pay_points(0, vict.effective_maximum_power_level() // 200)
                                Hit(ch, vict, 0, DamageSort.KI).deal()
                                continue
                            if dge + rand_number(g, -10, 5) > skill:
                                act(
                                    g,
                                    "@c$N@W manages to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.actor),
                                )
                                act(
                                    g,
                                    "@WYou manage to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.vict),
                                )
                                act(
                                    g,
                                    "@c$N@W manages to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.notvict),
                                )
                                Hit(ch, vict, 0, DamageSort.KI).deal()
                                vict.improve_skill(Skill.DODGE, 0)
                                continue
                            count += 1
                            if vict.is_npc() and count > 10:
                                if vict.current_power_level() < dmg:
                                    loss = 0.0
                                    if count >= 30:
                                        loss = 0.80
                                    elif count >= 20:
                                        loss = 0.6
                                    elif count >= 15:
                                        loss = 0.4
                                    elif count >= 10:
                                        loss = 0.25
                                    vict.exp = int(vict.exp - vict.exp * loss)
                            act(
                                g,
                                "@R$N@r is caught by the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g, "@RYou are caught by the explosion!@n", True, ch, None, vict, act_target(act_to.vict)
                            )
                            act(
                                g,
                                "@R$N@r is caught by the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            Hit(ch, vict, dmg, DamageSort.KI).deal()
                            continue
                        room_set_dmg(g, k.in_room, 100)
                        if (zone := find_zone_by_thing(g, ch.in_room)) is not None:
                            send_to_zone(g, "A MASSIVE explosion shakes the entire area!\r\n", zone)
                        k.extract()
                        continue
                    else:
                        act(
                            g,
                            "@WYou manage to overpower the attack! You lift up into the sky slowly with it and toss it up and away out of sight!@n",
                            True,
                            nn(k.target),
                            None,
                            None,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@C$n@W manages to unbelievably overpower the attack! It is lifted up into the sky and tossed away dramaticly!@n",
                            True,
                            nn(k.target),
                            None,
                            None,
                            act_target(act_to.room),
                        )
                        Hit(ch, nn(k.target), 0, DamageSort.KI).deal()
                        nn(k.target).lose_stamina(k.kicharge // 4, 0)
                        k.extract()
                        continue
                elif nn(k.target).in_room != k.in_room:
                    ch = nn(k.user)
                    send_to_room(
                        g,
                        k.in_room,
                        "@WThe large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W descends on the area! It slowly burns into the ground before exploding magnificently!@n\r\n",
                    )
                    skill = ch.skill_for_attempt(Skill.GENKI_DAMA)
                    dmg = k.kicharge
                    dmg = dmg // 2
                    for vict in room_people(g, k.in_room):
                        if vict == ch:
                            continue
                        if has_flag(vict, AffFlag.SPIRIT) and not vict.is_npc():
                            continue
                        if has_flag(vict, AffFlag.GROUP) and (vict.master == ch or ch.master == vict):
                            continue
                        if vict.total_level() <= 8 and not vict.is_npc():
                            continue
                        if has_flag(vict, MobFlag.NOKILL):
                            continue
                        dge = dodge_roll(vict)
                        if (
                            (
                                (not vict.is_npc() and vict.race is Race.ICER and rand_number(g, 1, 30) >= 28)
                                or has_flag(vict, AffFlag.ZANZOKEN)
                            )
                            and (vict.current_stamina()) >= 1
                            and vict.position != Position.SLEEPING
                        ):
                            act(
                                g,
                                "@C$N@c disappears, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@cYou disappear, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.vict),
                            )
                            act(
                                g,
                                "@C$N@c disappears, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            set_flag(vict, AffFlag.ZANZOKEN, False)
                            vict.pay_points(0, vict.effective_maximum_power_level() // 200)
                            Hit(ch, vict, 0, DamageSort.KI).deal()
                            continue
                        if dge + rand_number(g, -10, 5) > skill:
                            act(
                                g,
                                "@c$N@W manages to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@WYou manage to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.vict),
                            )
                            act(
                                g,
                                "@c$N@W manages to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            Hit(ch, vict, 0, DamageSort.KI).deal()
                            vict.improve_skill(Skill.DODGE, 0)
                            continue
                        act(g, "@R$N@r is caught by the explosion!@n", True, ch, None, vict, act_target(act_to.actor))
                        act(g, "@RYou are caught by the explosion!@n", True, ch, None, vict, act_target(act_to.vict))
                        act(g, "@R$N@r is caught by the explosion!@n", True, ch, None, vict, act_target(act_to.notvict))
                        Hit(ch, vict, dmg, DamageSort.KI).deal()
                        continue
                    room_set_dmg(g, k.in_room, 100)
                    if (zone := find_zone_by_thing(g, ch.in_room)) is not None:
                        send_to_zone(g, "A MASSIVE explosion shakes the entire area!\r\n", zone)
                    k.extract()
                    continue
                continue
            if k.kitype is Skill.GENOCIDE:
                if nn(k.target).in_room == k.in_room:
                    ch = nn(k.user)
                    if ch.in_room == k.in_room:
                        bonus = 2
                    act(
                        g,
                        "@WThe large @mG@Me@wn@mo@Mc@wi@md@Me@W descends on YOU! It eclipses everything above you as it crushes down into you! You struggle against it with all your might!@n",
                        True,
                        nn(k.target),
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@WThe large @mG@Me@wn@mo@Mc@wi@md@Me@W descends on @C$n@W! It completely obscures $m from view as it crushes into $s body! It appears to be facing some resistance from $m!@n",
                        True,
                        nn(k.target),
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    send_to_room(g, k.in_room, "\r\n")
                    if nn(k.target).current_power_level() * bonus < k.kicharge * 10:
                        act(
                            g,
                            "@WYour strength is no match for the power of the attack! It slowly grinds into you before exploding into a massive blast!@n",
                            True,
                            nn(k.target),
                            None,
                            None,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@C$n@W's strength is no match for the power of the attack! It slowly grinds into $m before exploding into a massive blast!@n",
                            True,
                            nn(k.target),
                            None,
                            None,
                            act_target(act_to.room),
                        )
                        skill = ch.skill_for_attempt(Skill.GENOCIDE)
                        dmg = k.kicharge
                        Hit(ch, nn(k.target), dmg, DamageSort.KI).deal()
                        dmg = dmg // 2
                        for vict in room_people(g, k.in_room):
                            if vict == ch:
                                continue
                            if has_flag(vict, AffFlag.SPIRIT) and not vict.is_npc():
                                continue
                            if vict == nn(k.target):
                                continue
                            if has_flag(vict, AffFlag.GROUP):
                                if vict.master == ch:
                                    continue
                                if ch.master == vict:
                                    continue
                                if vict.master == ch.master:
                                    continue
                            if vict.total_level() <= 8 and not vict.is_npc():
                                continue
                            if has_flag(vict, MobFlag.NOKILL):
                                continue
                            dge = dodge_roll(vict)
                            if (
                                (
                                    (not vict.is_npc() and vict.race is Race.ICER and rand_number(g, 1, 30) >= 28)
                                    or has_flag(vict, AffFlag.ZANZOKEN)
                                )
                                and (vict.current_stamina()) >= 1
                                and vict.position != Position.SLEEPING
                            ):
                                act(
                                    g,
                                    "@C$N@c disappears, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.actor),
                                )
                                act(
                                    g,
                                    "@cYou disappear, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.vict),
                                )
                                act(
                                    g,
                                    "@C$N@c disappears, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.notvict),
                                )
                                set_flag(vict, AffFlag.ZANZOKEN, False)
                                vict.pay_points(0, vict.effective_maximum_power_level() // 200)
                                continue
                            if dge + rand_number(g, -10, 5) > skill:
                                act(
                                    g,
                                    "@c$N@W manages to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.actor),
                                )
                                act(
                                    g,
                                    "@WYou manage to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.vict),
                                )
                                act(
                                    g,
                                    "@c$N@W manages to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.notvict),
                                )
                                Hit(ch, vict, 0, DamageSort.KI).deal()
                                vict.improve_skill(Skill.DODGE, 0)
                                continue
                            count += 1
                            if vict.is_npc() and count > 10:
                                if vict.current_power_level() < dmg:
                                    loss = 0.0
                                    if count >= 30:
                                        loss = 0.80
                                    elif count >= 20:
                                        loss = 0.6
                                    elif count >= 15:
                                        loss = 0.4
                                    elif count >= 10:
                                        loss = 0.25
                                    vict.exp = int(vict.exp - vict.exp * loss)
                            act(
                                g,
                                "@R$N@r is caught by the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g, "@RYou are caught by the explosion!@n", True, ch, None, vict, act_target(act_to.vict)
                            )
                            act(
                                g,
                                "@R$N@r is caught by the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            Hit(ch, vict, dmg, DamageSort.KI).deal()
                            continue
                        room_set_dmg(g, k.in_room, 100)
                        if (zone := find_zone_by_thing(g, ch.in_room)) is not None:
                            send_to_zone(g, "A MASSIVE explosion shakes the entire area!\r\n", zone)
                        k.extract()
                        continue
                    else:
                        act(
                            g,
                            "@WYou manage to overpower the attack! You lift up into the sky slowly with it and toss it up and away out of sight!@n",
                            True,
                            nn(k.target),
                            None,
                            None,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@C$n@W manages to unbelievably overpower the attack! It is lifted up into the sky and tossed away dramaticly!@n",
                            True,
                            nn(k.target),
                            None,
                            None,
                            act_target(act_to.room),
                        )
                        Hit(ch, nn(k.target), 0, DamageSort.KI).deal()
                        nn(k.target).lose_stamina(k.kicharge // 4, 0)
                        k.extract()
                        continue
                elif nn(k.target).in_room != k.in_room:
                    ch = nn(k.user)
                    send_to_room(
                        g,
                        k.in_room,
                        "@WThe large @mG@Me@wn@mo@Mc@wi@md@Me@W descends on the area! It slowly burns into the ground before exploding magnificantly!@n\r\n",
                    )
                    skill = ch.skill_for_attempt(Skill.GENOCIDE)
                    dmg = k.kicharge
                    dmg = dmg // 2
                    for vict in room_people(g, k.in_room):
                        if vict == ch:
                            continue
                        if has_flag(vict, AffFlag.SPIRIT) and not vict.is_npc():
                            continue
                        if has_flag(vict, AffFlag.GROUP) and (vict.master == ch or ch.master == vict):
                            continue
                        if vict.total_level() <= 8 and not vict.is_npc():
                            continue
                        if has_flag(vict, MobFlag.NOKILL):
                            continue
                        dge = dodge_roll(vict)
                        if (
                            (
                                (not vict.is_npc() and vict.race is Race.ICER and rand_number(g, 1, 30) >= 28)
                                or has_flag(vict, AffFlag.ZANZOKEN)
                            )
                            and (vict.current_stamina()) >= 1
                            and vict.position != Position.SLEEPING
                        ):
                            act(
                                g,
                                "@C$N@c disappears, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@cYou disappear, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.vict),
                            )
                            act(
                                g,
                                "@C$N@c disappears, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            set_flag(vict, AffFlag.ZANZOKEN, False)
                            vict.pay_points(0, vict.effective_maximum_power_level() // 200)
                            continue
                        if dge + rand_number(g, -10, 5) > skill:
                            act(
                                g,
                                "@c$N@W manages to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@WYou manage to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.vict),
                            )
                            act(
                                g,
                                "@c$N@W manages to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            Hit(ch, vict, 0, DamageSort.KI).deal()
                            vict.improve_skill(Skill.DODGE, 0)
                            continue
                        act(g, "@R$N@r is caught by the explosion!@n", True, ch, None, vict, act_target(act_to.actor))
                        act(g, "@RYou are caught by the explosion!@n", True, ch, None, vict, act_target(act_to.vict))
                        act(g, "@R$N@r is caught by the explosion!@n", True, ch, None, vict, act_target(act_to.notvict))
                        Hit(ch, vict, dmg, DamageSort.KI).deal()
                        continue
                    room_set_dmg(g, k.in_room, 100)
                    if (zone := find_zone_by_thing(g, ch.in_room)) is not None:
                        send_to_zone(g, "A MASSIVE explosion shakes the entire area!\r\n", zone)
                    k.extract()
                    continue
                continue
            k.extract()
            continue
        act(g, "$p@W descends slowly towards the ground!@n", True, None, k, None, act_target(act_to.room))
        k.distance = k.distance - 1


def homing_update(g: GameWorld) -> None:
    for k in g.each_object():
        if k.kicharge <= 0:
            continue
        if (
            obj_get_vnum(g, k) != obj_vnum(80)
            and obj_get_vnum(g, k) != obj_vnum(81)
            and obj_get_vnum(g, k) != obj_vnum(84)
        ):
            continue
        if k.target is not None and k.user is not None:
            ch = nn(k.user)
            vict = nn(k.target)
            if obj_get_vnum(g, k) == obj_vnum(80):
                if not k.in_room:
                    continue
                if k.in_room != vict.in_room:
                    act(g, "@wThe $p@w pursues after you!@n", True, vict, k, None, act_target(act_to.actor))
                    act(g, "@wThe $p@W pursues after @C$n@w!@n", True, vict, k, None, act_target(act_to.room))
                    k.leave()
                    obj_to_room(g, k, vict.in_room)
                    continue
                act(
                    g,
                    "@RThe $p@R makes a tight turn and rockets straight for you!@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@RThe $p@R makes a tight turn and rockets straight for @r$n@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.room),
                )
                if parry_roll(vict) < rand_number(g, 1, 140):
                    act(
                        g,
                        "@rThe $p@r slams into your body, exploding in a flash of bright light!@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@rThe $p@r slams into @R$n's@r body, exploding in a flash of bright light!@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.room),
                    )
                    dmg = k.kicharge
                    k.extract()
                    Hit(ch, vict, dmg, DamageSort.KI).deal()
                    continue
                if rand_number(g, 1, 3) > 1:
                    act(
                        g,
                        "@wYou manage to deflect the $p@W sending it flying away and depleting some of its energy.@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@C$n @wmanages to deflect the $p@w sending it flying away and depleting some of its energy.@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.room),
                    )
                    k.kicharge = k.kicharge - (k.kicharge // 10)
                    if k.kicharge <= 0:
                        send_to_room(
                            g,
                            k.in_room,
                            str_format("{} has lost all its energy and disappears.\r\n", k.short_description),
                        )
                        k.extract()
                    continue
                act(
                    g,
                    "@wYou manage to deflect the $p@w sending it flying away into the nearby surroundings!@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@C$n @wmanages to deflect the $p@w sending it flying away into the nearby surroundings!@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.room),
                )
                if room_get_dmg(g, vict.in_room) <= 95:
                    room_set_dmg(g, vict.in_room, room_get_dmg(g, vict.in_room) + (5))
                k.extract()
                continue
                continue
            elif obj_get_vnum(g, k) == obj_vnum(81) or obj_get_vnum(g, k) == obj_vnum(84):
                if k.in_room != vict.in_room:
                    act(
                        g,
                        "@wYou lose sight of @C$N@W and let $p@W fly away!@n",
                        True,
                        ch,
                        k,
                        vict,
                        act_target(act_to.actor),
                    )
                    act(g, "@wYou manage to escape @C$n's@W $p@W!@n", True, ch, k, vict, act_target(act_to.vict))
                    act(
                        g,
                        "@C$n@W loses sight of @c$N@W and lets $s $p@W fly away!@n",
                        True,
                        ch,
                        k,
                        vict,
                        act_target(act_to.notvict),
                    )
                    k.extract()
                    continue
                act(
                    g,
                    "@RYou move your hand and direct $p@R after @r$N@R!@n",
                    True,
                    ch,
                    k,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@r$n@R moves $s hand and directs $p@R after YOU!@n", True, ch, k, vict, act_target(act_to.vict))
                act(
                    g,
                    "@r$n@R moves $s hand and directs $p@R after @r$N@R!@n",
                    True,
                    ch,
                    k,
                    vict,
                    act_target(act_to.notvict),
                )
                if parry_roll(vict) < rand_number(g, 1, 140):
                    if obj_get_vnum(g, k) != obj_vnum(84):
                        act(
                            g,
                            "@rThe $p@r slams into your body, exploding in a flash of bright light!@n",
                            True,
                            vict,
                            k,
                            None,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@rThe $p@r slams into @R$n's@r body, exploding in a flash of bright light!@n",
                            True,
                            vict,
                            k,
                            None,
                            act_target(act_to.room),
                        )
                        dmg = k.kicharge
                        k.extract()
                        Hit(ch, vict, dmg, DamageSort.KI).deal()
                    elif obj_get_vnum(g, k) == obj_vnum(84):
                        dmg = k.kicharge
                        if dmg > vict.effective_maximum_power_level() // 5 and (
                            vict.race is not Race.MAJIN and vict.race is not Race.BIO
                        ):
                            act(
                                g,
                                "@R$N@r is cut in half by the attack!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@rYou are cut in half by the attack!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.vict),
                            )
                            act(
                                g,
                                "@R$N@r is cut in half by the attack!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            die(vict, ch)
                            kill_gain(ch, vict)
                            if not ch.is_npc() and (ch != vict) and has_flag(ch, PrefFlag.AUTOGOLD):
                                CmdGet.run(ch, "all.zenni corpse")
                            if not ch.is_npc() and (ch != vict) and has_flag(ch, PrefFlag.AUTOLOOT):
                                CmdGet.run(ch, "all corpse")
                        elif dmg > vict.effective_maximum_power_level() // 5 and (
                            vict.race is Race.MAJIN or vict.race is Race.BIO
                        ):
                            if (
                                vict.skill(Skill.REGENERATE) > rand_number(g, 1, 101)
                                and (vict.current_ki()) >= vict.maximum_ki() // 40
                            ):
                                act(
                                    g,
                                    "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.actor),
                                )
                                act(
                                    g,
                                    "@rYou are cut in half by the attack but regenerate a moment later!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.vict),
                                )
                                act(
                                    g,
                                    "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.notvict),
                                )
                                vict.lose_ki(vict.maximum_ki() // 40, 0)
                                Hit(ch, vict, dmg, DamageSort.KI).deal()
                            elif dmg > vict.effective_maximum_power_level() // 5 and (
                                vict.race is Race.MAJIN or vict.race is Race.BIO
                            ):
                                if (
                                    vict.skill(Skill.REGENERATE) > rand_number(g, 1, 101)
                                    and (vict.current_ki()) >= vict.maximum_ki() // 40
                                ):
                                    act(
                                        g,
                                        "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.actor),
                                    )
                                    act(
                                        g,
                                        "@rYou are cut in half by the attack but regenerate a moment later!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.vict),
                                    )
                                    act(
                                        g,
                                        "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.notvict),
                                    )
                                    vict.lose_ki(vict.maximum_ki() // 40, 0)
                                    Hit(ch, vict, dmg, DamageSort.KI).deal()
                                else:
                                    act(
                                        g,
                                        "@R$N@r is cut in half by the attack!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.actor),
                                    )
                                    act(
                                        g,
                                        "@rYou are cut in half by the attack!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.vict),
                                    )
                                    act(
                                        g,
                                        "@R$N@r is cut in half by the attack!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.notvict),
                                    )
                                    die(vict, ch)
                                    kill_gain(ch, vict)
                                    if not ch.is_npc() and (ch != vict) and has_flag(ch, PrefFlag.AUTOGOLD):
                                        CmdGet.run(ch, "all.zenni corpse")
                                    if not ch.is_npc() and (ch != vict) and has_flag(ch, PrefFlag.AUTOLOOT):
                                        CmdGet.run(ch, "all corpse")
                        else:
                            act(
                                g,
                                "@rThe $p@r slams into your body, exploding in a flash of bright light!@n",
                                True,
                                vict,
                                k,
                                None,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@rThe $p@r slams into @R$n's@r body, exploding in a flash of bright light!@n",
                                True,
                                vict,
                                k,
                                None,
                                act_target(act_to.room),
                            )
                            Hit(ch, vict, dmg, DamageSort.KI).deal()
                        k.extract()
                    continue
                if rand_number(g, 1, 3) > 1:
                    act(
                        g,
                        "@wYou manage to deflect the $p@W sending it flying away and depleting some of its energy.@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@C$n @wmanages to deflect the $p@w sending it flying away and depleting some of its energy.@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.room),
                    )
                    k.kicharge = k.kicharge - (k.kicharge // 10)
                    if k.kicharge <= 0:
                        send_to_room(
                            g,
                            k.in_room,
                            str_format("{} has lost all its energy and disappears.\r\n", k.short_description),
                        )
                        k.extract()
                    continue
                act(
                    g,
                    "@wYou manage to deflect the $p@w sending it flying away into the nearby surroundings!@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@C$n @wmanages to deflect the $p@w sending it flying away into the nearby surroundings!@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.room),
                )
                if room_get_dmg(g, vict.in_room) <= 95:
                    room_set_dmg(g, vict.in_room, room_get_dmg(g, vict.in_room) + (5))
                k.extract()
                continue


def parry_ki(
    g: GameWorld,
    attperc: float,
    ch: Character,
    vict: Character,
    sname: str,
    prob: int,
    perc: int,
    skill: int,
    kind: AttackKind,
) -> None:
    foundv = False
    foundo = False

    for tch in room_people(g, ch.in_room):
        if tch is ch or tch is vict:
            continue
        if not ch.can_kill(tch, None, 1):
            continue

        if rand_number(g, 1, 101) >= 90 and not foundv:
            if parry_roll(tch) > rand_number(g, 1, 140):
                act(
                    g,
                    str_format("@C$N@W deflects your {}, sending it flying away!@n", sname),
                    True,
                    ch,
                    None,
                    tch,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    str_format("@WYou deflect @C$n's@W {} sending it flying away!@n", sname),
                    True,
                    ch,
                    None,
                    tch,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    str_format("@C$N@W deflects @c$n's@W {} sending it flying away!@n", sname),
                    True,
                    ch,
                    None,
                    tch,
                    act_target(act_to.notvict),
                )
                foundv = False
            else:
                foundv = True
                act(
                    g,
                    str_format(
                        "@WYou watch as the deflected {} slams into @C$N@W, exploding with a roar of blinding light!@n",
                        sname,
                    ),
                    True,
                    vict,
                    None,
                    tch,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    str_format(
                        "@c$n@W watches as the deflected {} slams into you! The {} explodes with a roar of blinding light!@n",
                        sname,
                        sname,
                    ),
                    True,
                    vict,
                    None,
                    tch,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    str_format(
                        "@c$n@W watches as the deflected {} slams into @C$N@W! The {} explodes with a roar of blinding light!@n",
                        sname,
                        sname,
                    ),
                    True,
                    vict,
                    None,
                    tch,
                    act_target(act_to.notvict),
                )
                dmg = attack_damage(ch, kind, skill, attperc)
                Hit(ch, tch, dmg, DamageSort.KI).deal()
                return

    for tob in room_contents(g, ch.in_room):
        if has_flag(tob, ExtraFlag.UNBREAKABLE):
            continue
        if foundo:
            continue
        if rand_number(g, 1, 101) >= 80:
            foundo = True
            act(
                g,
                str_format(
                    "@WYou watch as the deflected {} slams into @g$p@W, exploding with a roar of blinding light!@n",
                    sname,
                ),
                True,
                vict,
                tob,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                str_format(
                    "@c$n@W watches as the deflected {} slams into @g$p@W, exploding with a roar of blinding light!@n",
                    sname,
                ),
                True,
                vict,
                tob,
                None,
                act_target(act_to.room),
            )
            Hit(ch, tob, 25, DamageSort.KI).deal()
            return

    if (not foundo or not foundv) and not has_flag(room_of(g, vict.in_room), RoomFlag.SPACE):
        act(
            g,
            str_format(
                "@WYou watch as the deflected {} slams into the ground, exploding with a roar of blinding light!@n",
                sname,
            ),
            True,
            vict,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            str_format("@WThe deflected {} slams into the ground, exploding with a roar of blinding light!@n", sname),
            True,
            vict,
            None,
            None,
            act_target(act_to.room),
        )
        tech_impact_scenery(g, ch, vict, vict.in_room, 1)
        if room_get_dmg(g, ch.in_room) <= 95:
            room_set_dmg(g, ch.in_room, room_get_dmg(g, ch.in_room) + 5)
        if (zone := find_zone_by_thing(g, ch.in_room)) is not None:
            send_to_zone(g, "An explosion shakes the entire area!\r\n", zone)


def _both(g: GameWorld, ch: Character, vict: Character, text: str, room_text: str | None = None) -> None:
    """The same message to ch and the room."""
    act(g, text, True, ch, None, vict, act_target(act_to.actor))
    act(g, text if room_text is None else room_text, True, ch, None, vict, act_target(act_to.room))


# What a dodged ki attack does to the scenery, by roll from 1 (none past the list): outside, and inside
_SCENERY_OUTSIDE = (
    "Debris is thrown into the air and showers down thunderously!", None, "A cloud of dust envelopes the entire area!",
    "The surrounding area roars and shudders from the impact!", "The ground shatters apart from the stress of the impact!",
    "The explosion continues to burn spreading out and devouring some more of the ground before dying out.",
)  # fmt: skip
_SCENERY_INSIDE = (
    "Debris is thrown into the air and showers down thunderously!",
    "The structure of the surrounding room cracks and quakes from the blast!",
    "Parts of the ceiling collapse, crushing into the floor!", "The surrounding area roars and shudders from the impact!",
    "The ground shatters apart from the stress of the impact!", "The walls of the surrounding room crack in the same instant!",
)  # fmt: skip
_WATER_SURFACE = (
    "A huge column of water erupts from the impact!", "The impact briefly causes a swirling vortex of water!",
    "A huge depression forms in the water and erupts into a wave from the impact!",
)  # fmt: skip


def dodge_ki(
    g: GameWorld, ch: Character, vict: Character, flight: Flight, kind: AttackKind, skill: int, skill2: Skill
) -> None:
    if flight is Flight.STRAIGHT and not has_flag(room_of(g, vict.in_room), RoomFlag.SPACE):
        if room_sect(g, ch.in_room) != Sector.INSIDE:
            impact_sound(g, ch, "@wA loud roar is heard nearby!@n\r\n")
            r = rand_number(g, 1, 8)
            if r == 2:
                if rand_number(g, 1, 4) == 4 and room_get_geffect(g, vict.in_room) == 0:
                    room_set_geffect(g, vict.in_room, 1)
                    _both(
                        g,
                        ch,
                        vict,
                        "Lava spews up through cracks in the ground, roaring into the sky as a large column of molten rock!",
                    )
            elif r <= 6:
                _both(g, ch, vict, nn(_SCENERY_OUTSIDE[r - 1]))
        if room_sect(g, vict.in_room) == Sector.UNDERWATER:
            r = rand_number(g, 1, 3)
            if r == 1:
                _both(g, ch, vict, "The water churns violently!")
            elif r == 2:
                _both(g, ch, vict, "Large bubbles rise from the movement!")
            else:
                _both(
                    g,
                    ch,
                    vict,
                    "The water collapses in on the hole created!",
                    "The water collapses in on the hole create!",
                )
        if room_sect(g, vict.in_room) in (Sector.SHALLOWS, Sector.WATER):
            _both(g, ch, vict, _WATER_SURFACE[rand_number(g, 1, 3) - 1])
        if room_sect(g, ch.in_room) == Sector.INSIDE:
            impact_sound(g, ch, "@wA loud roar is heard nearby!@n\r\n")
            r = rand_number(g, 1, 8)
            if r <= 6:
                _both(g, ch, vict, _SCENERY_INSIDE[r - 1])
        if room_get_dmg(g, ch.in_room) <= 95:
            room_set_dmg(g, ch.in_room, room_get_dmg(g, ch.in_room) + 5)
        if (zone := find_zone_by_thing(g, ch.in_room)) is not None:
            send_to_zone(g, "An explosion shakes the entire area!\r\n", zone)
    if flight is Flight.HOMING:
        if rand_number(g, 1, 3) != 2:
            act(
                g,
                "@RIt turns around at the last second and begins to pursue @r$N@R!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@RIt turns around at the last second and begins to pursue YOU!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@RIt turns around at the last second and begins to pursue @r$N@R!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )

            obj = read_object(g, obj_vnum(80))  # (every skill's is 80)
            if obj is None:  # a builder deleted it
                return
            obj_to_room(g, obj, ch.in_room)

            obj.target = vict
            obj.kicharge = attack_damage(ch, kind, skill, 0.2)
            obj.kitype = skill2
            obj.user = ch
        else:
            act(g, "@RIt fails to follow after @r$N@R!@n", True, ch, None, vict, act_target(act_to.actor))
            act(g, "@RIt fails to follow after YOU!@n", True, ch, None, vict, act_target(act_to.vict))
            act(g, "@RIt fails to follow after @r$N@R!@n", True, ch, None, vict, act_target(act_to.notvict))
    if flight is Flight.GUIDED and (skill2 is not Skill.KIENZAN or ch.sensei is Sensei.FRIEZA):
        if skill2 is Skill.KIENZAN:
            chance = rand_number(g, 25, 50)
            prob = axion_dice(g, 0)
            if ch.skill(Skill.KIENZAN) >= 100:
                chance = int(chance + chance * 0.8)
            elif ch.skill(Skill.KIENZAN) >= 60:
                chance = int(chance + chance * 0.5)
            elif ch.skill(Skill.KIENZAN) >= 40:
                chance = int(chance + chance * 0.25)
            if chance < prob:
                return
        act(g, "@RYou turn it around and send it back after @r$N@R!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@W$n @Rturns it around and sends it back after YOU!@n", True, ch, None, vict, act_target(act_to.vict))
        act(
            g,
            "@W$n @Rturns it around and sends it back after @r$N@R!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.notvict),
        )

        obj = read_object(g, obj_vnum(84) if skill2 is Skill.KIENZAN else obj_vnum(81))
        if obj is None:  # a builder deleted it
            return
        obj_to_room(g, obj, ch.in_room)

        obj.target = vict
        obj.kicharge = attack_damage(ch, kind, skill, 0.3)
        obj.kitype = skill2
        obj.user = ch


def handle_spiral(g: GameWorld, ch: Character, vict: Character | None, skill: int, first: bool) -> None:
    prob = 0
    perc = 0
    avo = 0
    index = 0
    pry = 2
    dge = 2
    blk = 2
    dmg = 0
    amount = 0.0
    if not first:
        amount = 0.05
    else:
        amount = 0.5
    if vict is None and ch.fighting:
        vict = ch.fighting
    elif vict is None:
        act(
            g,
            "@WHaving lost your target you slow down until your vortex disappears, and end your attack.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@C$n@W slows down until $s vortex disappears.@n", True, ch, None, None, act_target(act_to.room))
        set_flag(ch, PlayerFlag.SPIRAL, False)
        return
    if ch.charge <= 0:
        act(
            g,
            "@WHaving no more charged ki you slow down until your vortex disappears, and end your attack.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@C$n@W slows down until $s vortex disappears.@n", True, ch, None, None, act_target(act_to.room))
        set_flag(ch, PlayerFlag.SPIRAL, False)
        return
    if vict:
        index = evasion(vict)
        prob = skill
        perc = axion_dice(g, 0)
        index -= speed_edge(ch, vict)
        avo = index // 4
        pry, blk, dge = defences(vict)
        if avo > 0 and avo < 70:
            prob -= avo
        elif avo >= 70:
            prob -= 69
        (pry, blk, dge), prob = Defences(pry, blk, dge).placed(vict, prob)
        if not tech_handle_zanzoken(g, ch, vict, "Spiral Comet Blast"):
            ch.pay_points(amount, 0)
            vict.pay_points(0, vict.effective_maximum_power_level() // 200)
            return
        if prob < perc:
            if (vict.current_stamina()) > 0:
                if blk > rand_number(g, 1, 130):
                    act(
                        g,
                        "@C$N@W moves quickly and blocks your Spiral Comet blast!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@WYou move quickly and block @C$n's@W Spiral Comet blast!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.vict),
                    )
                    act(
                        g,
                        "@C$N@W moves quickly and blocks @c$n's@W Spiral Comet blast!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.notvict),
                    )
                    ch.pay_points(amount, 0)
                    dmg = attack_damage(ch, AttackKind.BEAM, skill, 0.05)
                    dmg = dmg // 4
                    Hit(ch, vict, dmg, DamageSort.KI).deal()
                    return
                if dge > rand_number(g, 1, 130):
                    act(
                        g,
                        "@C$N@W manages to dodge your Spiral Comet blast, letting it slam into the surroundings!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@WYou dodge @C$n's@W Spiral Comet blast, letting it slam into the surroundings!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.vict),
                    )
                    act(
                        g,
                        "@C$N@W manages to dodge @c$n's@W Spiral Comet blast, letting it slam into the surroundings!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.notvict),
                    )
                    send_to_room(g, vict.in_room, "@wA bright explosion erupts from the impact!\r\n")
                    dodge_ki(g, ch, vict, Flight.STRAIGHT, AttackKind.SPIRAL_BLAST, skill, Skill.SPIRAL_COMET)
                    if room_get_dmg(g, ch.in_room) <= 95:
                        room_set_dmg(g, ch.in_room, room_get_dmg(g, ch.in_room) + (5))
                    ch.pay_points(amount, 0)
                    Hit(ch, vict, 0, DamageSort.KI).deal()
                    return
                act(
                    g,
                    "@WYou can't believe it but your Spiral Comet blast misses, flying through the air harmlessly!@n",
                    False,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@C$n@W fires a Spiral Comet blast at you, but misses!@n ",
                    False,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@c$n@W fires a Spiral Comet blast at @C$N@W, but somehow misses!@n ",
                    False,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                ch.pay_points(amount, 0)
                Hit(ch, vict, 0, DamageSort.KI).deal()
                return
            act(
                g,
                "@WYou can't believe it but your Spiral Comet blast misses, flying through the air harmlessly!@n",
                False,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W fires a Spiral Comet blast at you, but misses!@n",
                False,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@c$n@W fires a Spiral Comet blast at @C$N@W, but somehow misses!@n",
                False,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            ch.pay_points(amount, 0)
            Hit(ch, vict, 0, DamageSort.KI).deal()
            return
        if first:
            dmg = attack_damage(ch, AttackKind.SPIRAL_COMET, skill, 0.5)
        else:
            dmg = attack_damage(ch, AttackKind.SPIRAL_BLAST, skill, 0.01)
        _sw36 = rand_number(g, 1, 5)
        if _sw36 == 1:
            act(
                g,
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S chest and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR chest and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S chest and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            Hit(ch, vict, dmg, DamageSort.KI).deal()
            dam_eq_loc(g, vict, HitSpot.BODY)
        elif _sw36 == 2:
            act(
                g,
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S head and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR head and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S head and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            dmg *= 2
            Hit(ch, vict, dmg, DamageSort.KI).deal()
            dam_eq_loc(g, vict, HitSpot.HEAD)
        elif _sw36 == 3:
            act(
                g,
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S body and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR body and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S body and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            Hit(ch, vict, dmg, DamageSort.KI).deal()
            dam_eq_loc(g, vict, HitSpot.BODY)
        elif _sw36 == 4:
            act(
                g,
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S arm and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR arm and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S arm and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            dmg = dmg // 2
            dam_eq_loc(g, vict, HitSpot.ARM)
            Hit(ch, vict, dmg, DamageSort.KI, limb_chance=190).deal()
        elif _sw36 == 5:
            act(
                g,
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S leg and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR leg and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S leg and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            dmg = dmg // 2
            dam_eq_loc(g, vict, HitSpot.LEG)
            Hit(ch, vict, dmg, DamageSort.KI, limb_chance=190, leg=True).deal()
        ch.pay_points(amount, 0)
        return
    return
