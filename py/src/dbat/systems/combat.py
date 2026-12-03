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
    BonusTrait,
    DeathType,
    ExtraFlag,
    Limb,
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
from dbat.entities import Character, Object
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
    room_sunken,
)
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, obj_vnum, room_vnum
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas
lazy from dbat.combat.hit import Hit
lazy from dbat.commands.base import Command
lazy from dbat.commands.combat import CmdBash, CmdHeadbutt
lazy from dbat.commands.objects import CmdGet, perform_remove
lazy from dbat.commands.offense.attack import CmdAttack
lazy from dbat.commands.offense.melee import CmdElbow, CmdKick, CmdKnee, CmdPunch, CmdRoundhouse, CmdUppercut
lazy from dbat.commands.offense.melee_special import CmdHeeldrop, CmdSlam, CmdTailwhip
lazy from dbat.db.players.pfile import save_char
lazy from dbat.dg.messages import send_to_zone
lazy from dbat.entities.objects import obj_get_vnum, read_object
lazy from dbat.entities.relocate import obj_to_room
lazy from dbat.net.messages import act, act_target, send_to_room
lazy from dbat.olc.genzon import find_zone_by_thing
lazy from dbat.systems.fight import (
    die,
    group_gain,
    impact_sound,
    remove_limb,
    solo_gain,
)
lazy from dbat.systems.techniques import (
    tech_handle_burn,
    tech_handle_zanzoken,
    tech_impact_scenery,
)

__all__ = [
    "backstab",
    "boom_headshot",
    "check_ruby",
    "club_stamina",
    "combine_attacks",
    "cut_limb",
    "dam_eq_loc",
    "damage_weapon",
    "dodge_ki",
    "gun_dam",
    "handle_death_msg",
    "handle_disarm",
    "handle_knockdown",
    "handle_multihit",
    "handle_spiral",
    "homing_update",
    "huge_update",
    "parry_ki",
    "roll_balance",
]


# The PLs at which a victim's body ranks for breaking weapons, highest first
_PL_RANKS = (
    (2000000000 * 5, 10), (2000000000 * 4, 9), (2000000000 * 2, 8), (2000000000, 7), (500000000, 6), (250000000, 5),
    (100000000, 4), (50000000, 3), (25000000, 2), (1000000, 1),
)  # fmt: skip

# How hard each material is, for breaking weapons (1 for the rest)
_MATERIAL_HARDNESS: dict[Material | None, int] = {
    Material.STEEL: 4, Material.IRON: 2, Material.COPPER: 2, Material.BRASS: 2, Material.METAL: 2, Material.SILVER: 5,
    Material.KACHIN: 9, Material.CRYSTAL: 7, Material.DIAMOND: 8, Material.PAPER: 0, Material.COTTON: 0,
    Material.SATIN: 0, Material.SILK: 0, Material.BURLAP: 0, Material.VELVET: 0, Material.HEMP: 0, Material.WAX: 0,
}  # fmt: skip


def damage_weapon(g: GameWorld, ch: Character, obj: Object, vict: Character) -> None:
    if has_flag(obj, ExtraFlag.UNBREAKABLE):
        return

    pl = vict.current_power_level()
    ranking = next((rank for least, rank in _PL_RANKS if pl >= least), 0)
    material = _MATERIAL_HARDNESS.get(obj.material(), 1)

    result = ranking - material

    if has_flag(ch, AffFlag.CURSE):
        result += 3
    elif has_flag(ch, AffFlag.BLESS) and rand_number(g, 1, 3) == 3:
        if result > 1:
            result = 1
    elif has_flag(ch, AffFlag.BLESS):
        result = 0

    if ch.skill(Skill.HANDLING) >= axion_dice(g, 10):
        act(
            g,
            "@GYour superior handling prevents @C$p@G from being damaged.@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@g$n's@G superior handling prevents @C$p@G from being damaged.@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        result = 0

    if result > 0:
        obj.value[VAL_ALL_HEALTH] = obj.value[VAL_ALL_HEALTH] - result
        if obj.value[VAL_ALL_HEALTH] <= 0:
            act(g, "@RYour @C$p@R shatters on @r$N's@R body!@n", True, ch, obj, vict, act_target(act_to.actor))
            act(g, "@r$n's@R @C$p@R shatters on YOUR body!@n", True, ch, obj, vict, act_target(act_to.vict))
            act(g, "@r$n's@R @C$p@R shatters on @r$N's@R body!@n", True, ch, obj, vict, act_target(act_to.notvict))
            set_flag(obj, ExtraFlag.BROKEN, True)
            perform_remove(g, vict, WearSlot.WIELD)
            perform_remove(g, vict, WearSlot.OFFHAND)
        elif result >= 8:
            act(
                g,
                "@RYour @C$p@R cracks loudly from striking @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n's@R @C$p@R cracks loudly from striking YOUR body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@r$n's@R @C$p@R cracks loudly from striking @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
        elif result >= 6:
            act(g, "@RYour @C$p@R chips from striking @r$N's@R body!@n", True, ch, obj, vict, act_target(act_to.actor))
            act(g, "@r$n's@R @C$p@R cracks from striking YOUR body!@n", True, ch, obj, vict, act_target(act_to.vict))
            act(
                g,
                "@r$n's@R @C$p@R cracks from striking @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
        elif result >= 3:
            act(
                g,
                "@RYour @C$p@R loses a piece from striking @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n's@R @C$p@R loses a piece from striking YOUR body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@r$n's@R @C$p@R loses a piece from striking @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
        elif result >= 1:
            act(
                g,
                "@RYour @C$p@R has a nick in it from hitting @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n's@R @C$p@R has a nick in it from hitting YOUR body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@r$n's@R @C$p@R has a nick in it from hitting @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )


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


def boom_headshot(g: GameWorld, ch: Character) -> bool:
    skill = ch.skill_base(Skill.TWOHAND)

    if skill >= 100 and rand_number(g, 1, 5) >= 3:
        return True
    if 75 <= skill < 100 and rand_number(g, 1, 5) == 5:
        return True
    return 50 <= skill < 75 and rand_number(g, 1, 6) == 6


def gun_dam(g: GameWorld, ch: Character, wlvl: int) -> int:
    dmg = {1: 50, 2: 200, 3: 750, 4: 2000, 5: 7500}.get(wlvl, 100)

    if ch.skill(Skill.GUN) >= 100:
        dmg *= 2
    elif ch.skill(Skill.GUN) >= 50:
        dmg = int(dmg + dmg * 0.5)

    dmg_prior = dmg * ch.aff_abils.dex * (ch.total_level() // 5 + 1)

    if dmg_prior <= ch.effective_maximum_power_level() * 0.4:
        dmg = dmg_prior
    else:
        dmg = int(ch.effective_maximum_power_level() * 0.4)

    return dmg


def club_stamina(g: GameWorld, ch: Character, vict: Character, wlvl: int, dmg: int) -> None:
    drain = {1: 0.05, 2: 0.1, 3: 0.15, 4: 0.2, 5: 0.25}.get(wlvl, 0.0)

    if ch.skill(Skill.CLUB) >= 100:
        drain += 0.1
    elif ch.skill(Skill.CLUB) >= 50:
        drain += 0.05

    drained = int(dmg * drain)
    vict.lose_stamina(drained, 0)

    ch.send("@D[@YVictim's @GStamina @cLoss@W: @g{}@D]@n\r\n", add_commas(drained))
    vict.send("@D[@rYour @GStamina @cLoss@W: @g{}@D]@n\r\n", add_commas(drained))


def backstab(g: GameWorld, ch: Character, vict: Character, wlvl: int, dmg: int) -> bool:
    roll_to_beat = rand_number(g, 1, 100)

    if ch.backstabcool > 0:
        return False

    chance, bonus = {1: (10, 0.5), 2: (15, 2.0), 3: (20, 3.0), 4: (25, 4.0), 5: (30, 4.0)}.get(wlvl, (0, 0.0))

    if ch.has_bonus(BonusTrait.POWER_HIT):
        bonus += 2

    if ch.skill(Skill.DAGGER) >= 100:
        chance += 20
    elif ch.skill(Skill.DAGGER) >= 50:
        chance += 10

    ch.backstabcool = 10

    if chance >= roll_to_beat:
        attacker_roll = ch.skill(Skill.MOVE_SILENTLY) + ch.skill(Skill.SPOT) + ch.aff_abils.dex + rand_number(g, -5, 5)
        defender_roll = vict.skill(Skill.SPOT) + vict.skill(Skill.LISTEN) + ch.aff_abils.dex + rand_number(g, -5, 5)

        if attacker_roll > defender_roll:
            act(
                g,
                "@RYou manage to sneak behind @r$N@R and stab $M in the back!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@RYou feel @r$n's@R dagger thrust into your back unexpectantly!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@r$n@R sneaks up behind @r$N@R and stabs $M in the back!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            dmg = int(dmg + dmg * bonus)
            Hit(ch, vict, dmg).deal()
            return True
        return False
    return False


def _loses(g: GameWorld, ch: Character, vict: Character, limb: str) -> None:
    act(g, str_format("@R$N@r loses $s {}!@n", limb), True, ch, None, vict, act_target(act_to.actor))
    act(g, str_format("@RYOU lose your {}!@n", limb), True, ch, None, vict, act_target(act_to.vict))
    act(g, str_format("@R$N@r loses $s {}!@n", limb), True, ch, None, vict, act_target(act_to.notvict))


def _auto_loot(g: GameWorld, ch: Character, vict: Character) -> None:
    """A player's autogold and autoloot, after a kill."""
    if not ch.is_npc() and ch is not vict and has_flag(ch, PrefFlag.AUTOGOLD):
        CmdGet.run(ch, "all.zenni corpse")
    if not ch.is_npc() and ch is not vict and has_flag(ch, PrefFlag.AUTOLOOT):
        CmdGet.run(ch, "all corpse")


def cut_limb(g: GameWorld, ch: Character, vict: Character, wlvl: int, hitspot: int) -> None:
    decapitate = False
    roll_to_beat = rand_number(g, 1, 10000)

    chance, decap = {1: (25, 0), 2: (50, 0), 3: (100, 5), 4: (200, 10), 5: (200, 50)}.get(wlvl, (0, 0))

    if ch.skill(Skill.SWORD) >= 100:
        chance += 100
    elif ch.skill(Skill.SWORD) >= 50:
        chance += 50

    if decap >= roll_to_beat and hitspot == 4:
        decapitate = True
    elif chance < roll_to_beat:
        return

    if vict.current_power_level() <= 1:
        return

    if decapitate:
        act(g, "@R$N's@r head is cut off in the attack!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@RYOUR head is cut off in the attack!@n", True, ch, None, vict, act_target(act_to.vict))
        act(g, "@R$N's@rhead is cut off in the attack!@n", True, ch, None, vict, act_target(act_to.notvict))

        remove_limb(g, vict, 0)
        die(g, vict, ch)
        if has_flag(ch, AffFlag.GROUP):
            group_gain(g, ch, vict)
        else:
            solo_gain(g, ch, vict)
        _auto_loot(g, ch, vict)
        return
    # We've only succeeded in removing a limb.
    if not vict.is_npc():
        # (losing a right arm or a leg sets its condition to 100, quirk: only the left arm's goes to 0)
        if vict.has_arms() and rand_number(g, 1, 2) == 2:
            if vict.limb(Limb.LEFT_ARM) > 0:
                vict.set_limb(Limb.LEFT_ARM, 0)
                if has_flag(vict, PlayerFlag.CLARM):
                    set_flag(vict, PlayerFlag.CLARM, False)
                _loses(g, ch, vict, "left arm")
                remove_limb(g, vict, 2)
            elif vict.limb(Limb.RIGHT_ARM) > 0:
                vict.set_limb(Limb.RIGHT_ARM, 100)
                if has_flag(vict, PlayerFlag.CRARM):
                    set_flag(vict, PlayerFlag.CRARM, False)
                _loses(g, ch, vict, "right arm")
                remove_limb(g, vict, 1)
        else:  # It's a leg
            if vict.limb(Limb.LEFT_LEG) > 0:
                vict.set_limb(Limb.LEFT_LEG, 100)
                if has_flag(vict, PlayerFlag.CLLEG):
                    set_flag(vict, PlayerFlag.CLLEG, False)
                _loses(g, ch, vict, "left leg")
                remove_limb(g, vict, 4)
            elif vict.limb(Limb.RIGHT_LEG) > 0:
                vict.set_limb(Limb.RIGHT_LEG, 100)
                if has_flag(vict, PlayerFlag.CRLEG):
                    set_flag(vict, PlayerFlag.CRLEG, False)
                _loses(g, ch, vict, "right leg")
                remove_limb(g, vict, 3)
    else:  # It's a npc
        if vict.has_arms() and rand_number(g, 1, 2) == 2:
            if has_flag(vict, MobFlag.LARM):
                set_flag(vict, MobFlag.LARM, False)
                remove_limb(g, vict, 2)
                _loses(g, ch, vict, "left arm")
            elif has_flag(vict, MobFlag.RARM):
                set_flag(vict, MobFlag.RARM, False)
                remove_limb(g, vict, 1)
                _loses(g, ch, vict, "right arm")
        else:
            if has_flag(vict, MobFlag.LLEG):
                set_flag(vict, MobFlag.LLEG, False)
                remove_limb(g, vict, 4)
                _loses(g, ch, vict, "left leg")
            elif has_flag(vict, MobFlag.RLEG):
                set_flag(vict, MobFlag.RLEG, False)
                remove_limb(g, vict, 3)
                _loses(g, ch, vict, "right leg")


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
                            die(g, vict, ch)
                            if has_flag(ch, AffFlag.GROUP):
                                group_gain(g, ch, vict)
                            else:
                                solo_gain(g, ch, vict)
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
                                    die(g, vict, ch)
                                    if has_flag(ch, AffFlag.GROUP):
                                        group_gain(g, ch, vict)
                                    else:
                                        solo_gain(g, ch, vict)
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


def handle_death_msg(g: GameWorld, ch: Character, vict: Character, type_: int) -> None:
    if type_ == 0:
        if (
            not room_sunken(g, vict.in_room)
            and room_sect(g, vict.in_room) != Sector.SHALLOWS
            and room_sect(g, vict.in_room) != Sector.WATER
            and not has_flag(room_of(g, vict.in_room), RoomFlag.SPACE)
            and room_sect(g, vict.in_room) != Sector.FLYING
        ):
            _sw37 = rand_number(g, 1, 5)
            if _sw37 == 1:
                act(
                    g,
                    "@R$N@r coughs up blood before falling to the ground dead.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou cough up blood before falling to the ground dead.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r coughs up blood before falling down dead.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw37 == 2:
                act(g, "@R$N@r crumples to the ground dead.@n", True, ch, None, vict, act_target(act_to.actor))
                act(g, "@rYou crumple to the ground dead.@n", True, ch, None, vict, act_target(act_to.vict))
                act(g, "@R$N@r crumples to the ground dead.@n", True, ch, None, vict, act_target(act_to.notvict))
            elif _sw37 == 3:
                act(
                    g, "@R$N@r cries out $S last breath before dying.@n", True, ch, None, vict, act_target(act_to.actor)
                )
                act(g, "@rYou cry out your last breath before dying.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw37 == 4:
                act(
                    g,
                    "@R$N@r writhes on the ground screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou writhe on the ground screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r writhes on the ground screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if vict.death_type != DeathType.HEAD:
                    vict.death_type = DeathType.PULP
            elif _sw37 == 5:
                act(
                    g,
                    "@R$N@r hits the ground dead with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou hit the ground dead with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r hits the ground dead with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if vict.death_type != DeathType.HEAD:
                    vict.death_type = DeathType.PULP
        elif room_sect(g, vict.in_room) == Sector.SHALLOWS or room_sect(g, vict.in_room) == Sector.WATER:
            _sw38 = rand_number(g, 1, 5)
            if _sw38 == 1:
                act(
                    g,
                    "@R$N@r coughs up blood and dies before falling down to the water. A large splash accompanies $S body hitting the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou cough up blood and die before falling down to the water. A large splash accompanies your body hitting the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r coughs up blood and dies before falling down to the water. A large splash accompanies $S body hitting the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw38 == 2:
                act(
                    g,
                    "@R$N@r crumples down to the water, with the signs of life leaving $S eyes as $E floats in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou crumple down to the water and die.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r crumples down to the water, with the signs of life leaving $S eyes as $E floats in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw38 == 3:
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying and leaving a floating corpse behind.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou cry out your last breath before dying.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying and leaving a floating corpse behind.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw38 == 4:
                act(
                    g,
                    "@R$N@r writhes in the water screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou writhe in the water screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r writhes in the water screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if vict.death_type != DeathType.HEAD:
                    vict.death_type = DeathType.PULP
            elif _sw38 == 5:
                act(
                    g,
                    "@R$N@r hits the water dead with such force that blood mixed with water flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou hit the water dead with such force that blood mixed with water flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r hits the water dead with such force that blood mixed with water flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if vict.death_type != DeathType.HEAD:
                    vict.death_type = DeathType.PULP
        elif has_flag(room_of(g, vict.in_room), RoomFlag.SPACE):
            _sw39 = rand_number(g, 1, 5)
            if _sw39 == 1:
                act(
                    g,
                    "@R$N@r coughs up blood and dies. The blood freezes and floats freely through space...@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou cough up blood and die. The blood freezes and floats freely through space...@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r coughs up blood and dies. The blood freezes and floats freely through space...@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw39 == 2:
                act(
                    g,
                    "@R$N@r dies and leaves $S corpse floating freely in space.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou die and leave your corpse floating freely in space.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r dies and leaves $S corpse floating freely in space.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw39 == 3:
                act(
                    g, "@R$N@r cries out $S last breath before dying.@n", True, ch, None, vict, act_target(act_to.actor)
                )
                act(g, "@rYou cry out your last breath before dying.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw39 == 4:
                act(
                    g,
                    "@R$N@r writhes in space trying to scream in pain before $e finally dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou writhe in space trying to scream in pain before you finally die!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r writhes in space trying to scream in pain before $e finally dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if vict.death_type != DeathType.HEAD:
                    vict.death_type = DeathType.PULP
            elif _sw39 == 5:
                act(
                    g,
                    "@R$N@r dies suddenly leaving behind a badly damaged corpse floating in space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou die suddenly leaving behind a badly damaged corpse floating in space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r dies suddenly leaving behind a badly damaged corpse floating in space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if vict.death_type != DeathType.HEAD:
                    vict.death_type = DeathType.PULP
        elif room_sect(g, vict.in_room) == Sector.FLYING:
            _sw40 = rand_number(g, 1, 5)
            if _sw40 == 1:
                act(
                    g,
                    "@R$N@r coughs up blood before $s corpse starts to fall to the ground far below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou coughs up blood before your corpse starts to fall to the ground far below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r coughs up blood before $s corpse starts to fall to the ground far below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw40 == 2:
                act(
                    g,
                    "@R$N@r dies and $S corpse begins to fall to the ground below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou die and your corpse begins to fall to the ground below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r dies and $S corpse begins to fall to the ground below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw40 == 3:
                act(
                    g, "@R$N@r cries out $S last breath before dying.@n", True, ch, None, vict, act_target(act_to.actor)
                )
                act(g, "@rYou cry out your last breath before dying.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw40 == 4:
                act(
                    g,
                    "@R$N@r writhes in midair screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou writhe in midair screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r writhes in midair screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if vict.death_type != DeathType.HEAD:
                    vict.death_type = DeathType.PULP
            elif _sw40 == 5:
                act(
                    g,
                    "@R$N@r snaps back and dies with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou snap back and die with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r hits the ground dead with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if vict.death_type != DeathType.HEAD:
                    vict.death_type = DeathType.PULP
        else:
            _sw41 = rand_number(g, 1, 5)
            if _sw41 == 1:
                act(
                    g,
                    "@R$N@r coughs up blood before $s corpse starts to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou coughs up blood before your corpse starts to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r coughs up blood before $s corpse starts to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw41 == 2:
                act(
                    g,
                    "@R$N@r dies and $S corpse begins to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou die and your corpse begins to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r dies and $S corpse begins to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw41 == 3:
                act(
                    g, "@R$N@r cries out $S last breath before dying.@n", True, ch, None, vict, act_target(act_to.actor)
                )
                act(g, "@rYou cry out your last breath before dying.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw41 == 4:
                act(
                    g,
                    "@R$N@r writhes and thrases in the water trying to scream before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou writhe and thrash in the water trying to scream before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r writhes and thrashes in the water trying to scream before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if vict.death_type != DeathType.HEAD:
                    vict.death_type = DeathType.PULP
            elif _sw41 == 5:
                act(
                    g,
                    "@R$N@r snaps back and dies with such force that blood floods out of $S body into the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou snap back and die with such force that blood floods out of your body into the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r hits the ground dead with such force that blood floods out of $S body into the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if vict.death_type != DeathType.HEAD:
                    vict.death_type = DeathType.PULP
    else:
        if (
            not room_sunken(g, vict.in_room)
            and room_sect(g, vict.in_room) != Sector.SHALLOWS
            and room_sect(g, vict.in_room) != Sector.WATER
            and not has_flag(room_of(g, vict.in_room), RoomFlag.SPACE)
            and room_sect(g, vict.in_room) != Sector.FLYING
        ):
            _sw42 = rand_number(g, 1, 5)
            if _sw42 == 1:
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower to the ground.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou explode leaving only chunks behind.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower to the ground.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.VAPOR
            elif _sw42 == 2:
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rThe bottom half of your body is all that remains as you die.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.HALF
            elif _sw42 == 3:
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body completely disintegrates in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.VAPOR
            elif _sw42 == 4:
                act(g, "@R$N@r falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.actor))
                act(
                    g, "@rYour body falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.vict)
                )
                act(g, "@R$N@r falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.notvict))
            elif _sw42 == 5:
                act(
                    g,
                    "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rWhat's left of your body slams into the ground as you die!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
        elif room_sect(g, vict.in_room) == Sector.SHALLOWS or room_sect(g, vict.in_room) == Sector.WATER:
            _sw43 = rand_number(g, 1, 5)
            if _sw43 == 1:
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower to the ground.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou explode leaving only chunks behind.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower to the ground.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.VAPOR
            elif _sw43 == 2:
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rThe bottom half of your body is all that remains as you die.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.HALF
            elif _sw43 == 3:
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body completely disintegrates in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.VAPOR
            elif _sw43 == 4:
                act(g, "@R$N@r falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.actor))
                act(
                    g, "@rYour body falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.vict)
                )
                act(g, "@R$N@r falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.notvict))
            elif _sw43 == 5:
                act(
                    g,
                    "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rWhat's left of your body slams into the ground as you die!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
        elif has_flag(room_of(g, vict.in_room), RoomFlag.SPACE):
            _sw44 = rand_number(g, 1, 5)
            if _sw44 == 1:
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower out into every direction of space.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou explode leaving only chunks behind.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower out into every direction of space.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.VAPOR
            elif _sw44 == 2:
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rThe bottom half of your body is all that remains as you die.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.HALF
            elif _sw44 == 3:
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body completely disintegrates in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.VAPOR
            elif _sw44 == 4:
                act(g, "@R$N@r floats away as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.actor))
                act(
                    g,
                    "@rYour body floats away as a smoldering corpse!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(g, "@R$N@r floats away as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.notvict))
            elif _sw44 == 5:
                act(
                    g,
                    "@rWhat's left of @R$N@r's body floats away through space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rWhat's left of your body floats away through space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rWhat's left of @R$N@r's body floats away through space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
        elif room_sect(g, vict.in_room) == Sector.FLYING:
            _sw45 = rand_number(g, 1, 5)
            if _sw45 == 1:
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower towards the ground far below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou explode leaving only chunks behind.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower toward the ground far below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.VAPOR
            elif _sw45 == 2:
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rThe bottom half of your body is all that remains as you die.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.HALF
            elif _sw45 == 3:
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body completely disintegrates in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.VAPOR
            elif _sw45 == 4:
                act(
                    g,
                    "@R$N@r falls down toward the ground as a smoldering corpse!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body falls down toward the ground as a smoldering corpse!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r falls down toward the ground as a smoldering corpse!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw45 == 5:
                act(
                    g,
                    "@rWhat's left of @R$N@r's body falls toward the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rWhat's left of yor body falls toward the ground as you die!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rWhat's left of @R$N@r's body falls toward the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
        else:
            _sw46 = rand_number(g, 1, 5)
            if _sw46 == 1:
                act(
                    g,
                    "@R$N@r explodes and chunks of $M float freely through the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou explode leaving only chunks behind.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r explodes and chunks of $M float freely through the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.VAPOR
            elif _sw46 == 2:
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rThe bottom half of your body is all that remains as you die.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.HALF
            elif _sw46 == 3:
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body completely disintegrates in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                vict.death_type = DeathType.VAPOR
            elif _sw46 == 4:
                act(g, "@R$N@r falls back as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.actor))
                act(
                    g, "@rYour body falls back as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.vict)
                )
                act(g, "@R$N@r falls back as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.notvict))
            elif _sw46 == 5:
                act(
                    g,
                    "@rWhat's left of @R$N@r's body floats limply as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rWhat's left of yor body floats limply as you die!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rWhat's left of @R$N@r's body floats limply as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )


def handle_disarm(g: GameWorld, ch: Character, vict: Character) -> None:
    roll1 = rand_number(g, -10, 10)
    roll2 = rand_number(g, -10, 10)
    handled = False
    roll1 += ch.aff_abils.str + ch.aff_abils.dex
    roll2 += vict.aff_abils.str + vict.aff_abils.dex

    if not ch.is_npc() and has_flag(ch, PlayerFlag.THANDW):
        roll1 += 5

    if rand_number(g, 1, 100) <= 50 and ch.race is not Race.KONATSU:
        roll1 = -500
    elif rand_number(g, 1, 100) <= 75:
        roll1 = int(roll1 * 1.5)

    if vict.race is Race.KONATSU:
        roll1 = int(roll1 * 0.75)

    if ch.skill(Skill.HANDLING) >= axion_dice(g, 10):
        handled = True

    if roll1 < roll2:
        wield1 = ch.equipment[WearSlot.WIELD]
        wield2 = ch.equipment[WearSlot.OFFHAND]
        if wield1 is not None and not handled:
            obj = wield1
            act(
                g,
                "@y$N@Y manages to disarm you! The @w$p@Y falls from your grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$N@Y manages to disarm @R$n@Y! The @w$p@Y falls from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
            act(
                g,
                "@YYou manage to disarm @R$n@Y! The @w$p@Y falls from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            perform_remove(g, ch, WearSlot.WIELD)
            if obj_get_vnum(g, obj) != obj_vnum(20098):
                obj.leave()
                obj_to_room(g, obj, ch.in_room)
        elif wield1 is not None and handled:
            obj = wield1
            act(
                g,
                "@y$N@Y almosts disarms you, but your handling of @w$p@Y saves it from slipping from your grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$N@Y almost disarms @R$n@Y, but $s handling of @w$p@Y saves it from slipping from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
            act(
                g,
                "@YYou almost disarm @R$n@Y, but $s handling of @w$p@Y saves it from slipping from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
        elif wield2 is not None and handled:
            obj = wield2
            act(
                g,
                "@y$N@Y almosts disarms you, but your handling of @w$p@Y saves it from slipping from your grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$N@Y almost disarms @R$n@Y, but $s handling of @w$p@Y saves it from slipping from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
            act(
                g,
                "@YYou almost disarm @R$n@Y, but $s handling of @w$p@Y saves it from slipping from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
        elif wield2 is not None:
            obj = wield2
            act(
                g,
                "@y$N@Y manages to disarm you! The @w$p@Y falls from your grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$N@Y manages to disarm @R$n@Y! The @w$p@Y falls from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
            act(
                g,
                "@YYou manage to disarm @R$n@Y! The @w$p@Y falls from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            perform_remove(g, ch, WearSlot.OFFHAND)
            if obj_get_vnum(g, obj) != obj_vnum(20098):
                obj.leave()
                obj_to_room(g, obj, ch.in_room)
