"""Fighting, as libs/dbat/src/systems/fight.cpp: starting and stopping fights, the violence round (fight_stack()) and
what mobs do in it, dying (die(), raw_kill(), the corpses) and the gains of a kill. What hurts (combat.hit) and the
fighter's balance are combat.cpp's (systems/combat.py)."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

from functools import cache

from dbat.consts import (
    AffFlag,
    BonusTrait,
    Direction,
    FightPreference,
    Limb,
    MobFlag,
    Mutation,
    PlayerFlag,
    Position,
    WearSlot,
    act_to,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import (
    room_contents,
)
from dbat.entities.room_utils import room_get_dir_option
from dbat.net.messages import act_target
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill, Spell
from dbat.structs import GameWorld, mob_vnum
from dbat.systems.races import race_current_trans_tier
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas
lazy from dbat.combat.hit import Hit
lazy from dbat.commands.base import Command
lazy from dbat.commands.combat import (
    CmdSpiral,
    CmdThrow,
)
lazy from dbat.commands.misc.techniques import CmdEnsnare, CmdFireshield
lazy from dbat.commands.movement import CmdFly, CmdStand, CmdWake
lazy from dbat.commands.objects import CmdGet
lazy from dbat.commands.offense.areas import CmdHellspear, CmdKakusanha, CmdNova
lazy from dbat.commands.offense.attack import CmdAttack
lazy from dbat.commands.offense.barrages import CmdBarrage, CmdRenzokou, CmdScatter, CmdTsuihidan
lazy from dbat.commands.offense.beams import (
    CmdBeam,
    CmdDodonpa,
    CmdDualbeam,
    CmdFinalflash,
    CmdGalikgun,
    CmdKamehameha,
    CmdMasenko,
    CmdTribeam,
)
lazy from dbat.commands.offense.beasts import Breath, CmdBite, FangStrike, Ram
lazy from dbat.commands.offense.general import CmdFlee, CmdPowerup
lazy from dbat.commands.offense.kiballs import CmdCrusher, CmdDeathball, CmdKiball
lazy from dbat.commands.offense.kiblasts import (
    CmdBalefire,
    CmdBigbang,
    CmdEraser,
    CmdHellflash,
    CmdKiblast,
    CmdShogekiha,
    CmdStarbreaker,
)
lazy from dbat.commands.offense.melee import CmdElbow, CmdKick, CmdKnee, CmdPunch, CmdRoundhouse, CmdUppercut
lazy from dbat.commands.offense.melee_special import CmdHeadbutt, CmdHeeldrop, CmdSlam, CmdTailwhip
lazy from dbat.commands.offense.slashes import CmdDarkness, CmdKienzan, CmdPhoenix, CmdTwinslash
lazy from dbat.commands.offense.special_beams import (
    CmdDeathbeam,
    CmdHonoo,
    CmdKousengan,
    CmdPsychic,
    CmdSbc,
    CmdSeishou,
)
lazy from dbat.commands.offense.water import CmdKoteiru, CmdWaterrazor, CmdWaterspikes
lazy from dbat.commands.other.abilities import (
    CmdAbsorb,
    CmdBarrier,
    CmdHasshuken,
    CmdHeal,
    CmdKaioken,
    CmdRegenerate,
    CmdTransform,
    CmdZanzoken,
)
lazy from dbat.commands.other.grapple import CmdEscape, CmdTrip
lazy from dbat.commands.other.items import CmdRepair
lazy from dbat.dg import events
lazy from dbat.net.messages import act, send_to_room
lazy from dbat.systems.broadcast import send_to_scouter, send_to_sense, send_to_worlds
lazy from dbat.systems.combat import handle_spiral, roll_balance

__all__ = [
    "appear",
    "fight_stack",
    "impact_sound",
    "mutant_limb_regen",
    "set_fighting",
    "stop_fighting",
    "update_pos",
]


def update_pos(g: GameWorld, victim: Character) -> None:
    """victim's position as their PL has it: standing, stunned, incapacitated, mortally wounded or dead."""
    if has_flag(victim, AffFlag.KNOCKED):
        return
    if victim.current_power_level() > 0 and victim.position > Position.STUNNED:
        return
    if victim.position == Position.SITTING and victim.fighting is not None:
        return
    if victim.current_power_level() > 0:
        victim.position = Position.STANDING
    elif victim.current_power_level() <= -11:
        victim.position = Position.DEAD
    elif victim.current_power_level() <= -6:
        victim.position = Position.MORTALLY_WOUNDED
    elif victim.current_power_level() <= -3:
        victim.position = Position.INCAPACITATED
    else:
        victim.position = Position.STUNNED


def appear(g: GameWorld, ch: Character) -> None:
    from dbat.net.messages import act

    if ch.is_affected_by(Spell.INVISIBILITY):
        ch.remove_affects_of(Spell.INVISIBILITY)

    if has_flag(ch, AffFlag.INVISIBLE):
        set_flag(ch, AffFlag.INVISIBLE, False)

    if has_flag(ch, AffFlag.HIDE):
        set_flag(ch, AffFlag.HIDE, False)

    act(g, "$n slowly fades into existence.", False, ch, None, None, act_target(act_to.room))


def _check_killer(ch: Character, vict: Character) -> None:
    """Does nothing: what it once did (flag a player killer) is gone, and only its early returns are left."""
    return


def set_fighting(g: GameWorld, ch: Character, vict: Character) -> None:
    """start one char fighting another (yes, it is horrible, I know... )"""
    if ch is vict:
        return

    if ch.fighting is not None:  # they carry on with whoever they were already fighting
        return

    g.combat_list.add(ch.id, ch)

    ch.fighting = vict

    # (sitting and sleeping stay as they are: the C++ sets each to itself)

    if not g.config_info.play.pk_allowed:
        _check_killer(ch, vict)


def stop_fighting(g: GameWorld, ch: Character) -> None:

    if ch.is_npc():
        ch.combo = None
        ch.combhits = 0
    g.combat_list.remove(ch.id, ch)
    ch.fighting = None
    if has_flag(ch, AffFlag.POSITION):
        set_flag(ch, AffFlag.POSITION, False)
    update_pos(g, ch)


# The limbs mutant_limb_regen() mends: the bones' message, and whether its own name is in the regrowing one (only the
# right arm's: the others print the right arm's, quirk)


def mutant_limb_regen(g: GameWorld, ch: Character) -> None:
    for i in Limb:
        name = i.label
        if 0 < ch.limb(i) < 50:
            act(
                g,
                str_format("The bones in your {} have mended them selves.", name),
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                str_format("$n starts moving $s {} gingerly for a moment.", name),
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.set_limb(i, 100)
        elif ch.limb(i) <= 0:
            # quirk: every limb regrows as the right arm
            act(
                g,
                "Your right arm begins to grow back very quickly. Within moments it is whole again!",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "$n's right arm starts to regrow! Within moments the arm is whole again!.",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.set_limb(i, 100)


def _pick_n_throw(g: GameWorld, ch: Character, buf: str) -> bool:
    if rand_number(g, 1, 20) < 18:
        return False

    for cont in room_contents(g, ch.in_room):
        if cont.weight <= ch.maximum_carry_weight() + ch.carry_weight:
            buf2 = str_format("{}", cont.name)
            CmdGet.run(ch, buf2)
            buf3 = str_format("{} {}", buf2, buf)
            CmdThrow.run(ch, buf3)
            return True

    return False


# The special attack a mob of each sensei makes when fully charged, by how special the moment is: (at least, command,
# argument; None for the target's name)
@cache
def _class_specials() -> dict[Sensei, tuple[tuple[int, type[Command], str | None], ...]]:
    return {
        Sensei.ROSHI: (
            (100, CmdKakusanha, None),
            (80, CmdKienzan, None),
            (70, CmdKamehameha, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.FRIEZA: (
            (100, CmdDeathball, None),
            (80, CmdKienzan, None),
            (70, CmdDeathbeam, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.KRANE: (
            (100, CmdTribeam, None),
            (80, CmdHasshuken, ""),
            (70, CmdDodonpa, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.PICCOLO: (
            (100, CmdScatter, None),
            (80, CmdSbc, None),
            (70, CmdMasenko, None),
            (60, CmdBalefire, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.BARDOCK: (
            (100, CmdFinalflash, None),
            (80, CmdBigbang, None),
            (70, CmdGalikgun, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.ANDSIX: (
            (100, CmdHellflash, None),
            (80, CmdKousengan, None),
            (70, CmdDualbeam, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.NAIL: (
            (100, CmdRegenerate, "50"),
            (80, CmdHeal, "self"),
            (70, CmdMasenko, None),
            (-1, CmdZanzoken, ""),
        ),
        Sensei.KURZAK: (
            (100, CmdEnsnare, None),
            (80, CmdSeishou, None),
            (70, CmdRenzokou, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.JINTO: ((100, CmdNova, None), (80, CmdStarbreaker, None), (70, CmdTrip, None), (-1, CmdZanzoken, "40")),
        Sensei.TSUNA: (
            (100, CmdKoteiru, None),
            (80, CmdWaterrazor, None),
            (70, CmdWaterspikes, None),
            (-1, CmdBarrier, "20"),
        ),
        Sensei.TAPION: (
            (100, CmdPhoenix, None),
            (80, CmdDarkness, None),
            (70, CmdTwinslash, None),
            (-1, CmdZanzoken, "40"),
        ),
        Sensei.KABITO: (
            (100, CmdBarrage, None),
            (80, CmdPsychic, None),
            (70, CmdHeal, None),
            (-1, CmdZanzoken, "40"),
        ),
        Sensei.DABURA: (
            (100, CmdHellspear, None),
            (80, CmdHonoo, None),
            (70, CmdFireshield, None),
            (-1, CmdZanzoken, "40"),
        ),
        Sensei.GINYU: (
            (100, CmdSpiral, None),
            (80, CmdCrusher, None),
            (70, CmdEraser, None),
            (-1, CmdZanzoken, "40"),
        ),
    }


def _charged_attack(g: GameWorld, ch: Character, buf: str, cmd: type[Command]) -> None:
    """A fully charged mob lets go of what it charged: cmd at the target."""
    if ch.mobcharge == 7:
        ch.mobcharge = 0
        cmd.run(ch, buf)


def _mob_attack(g: GameWorld, ch: Character, buf: str) -> None:
    power = rand_number(g, 1, 5)
    bonus = int(ch.total_level() * 0.1)
    special = 0

    power += bonus

    if rand_number(g, 1, 4) == 4:
        power += 10

    if power > 20:
        power = 20

    if ch.sensei == Sensei.COMMONER:
        special = 0

    dragonpass = True

    if ch.race is Race.DRAGON:
        if ch.mob_vnum() in tuple(mob_vnum(v) for v in range(81, 88)):
            dragonpass = True
            special = rand_number(g, 40, 100)
        else:
            dragonpass = False

    if (
        axion_dice(g, -10) > 90 and ch.current_health_percent() <= 0.5 and not has_flag(ch, MobFlag.POWERUP)
        and ch.mob_vnum() != mob_vnum(25)
        and not (ch.race is Race.ANDROID or ch.race is Race.ANIMAL or ch.sensei == Sensei.COMMONER)
    ):  # fmt: skip
        CmdPowerup.run(ch)
        return

    if ch.current_ki() >= ch.maximum_ki() * 0.05 and ch.is_humanoid() and (ch.race is not Race.DRAGON or dragonpass):
        if ch.mobcharge <= 0 and rand_number(g, 1, 10) >= 8:
            act(g, "@wAn aura flares up around @R$n@w!@n", True, ch, None, None, act_target(act_to.room))
            ch.mobcharge += 1
            if ch.total_level() > 80:
                ch.mobcharge += 1
        elif ch.mobcharge <= 5:
            act(g, "@wThe aura burns brighter around @R$n@w!@n", True, ch, None, None, act_target(act_to.room))
            ch.mobcharge += 1
            if ch.total_level() > 80:
                ch.mobcharge += 1
        elif ch.mobcharge == 6:
            act(g, "@wThe aura around @R$n@w flashes!@n", True, ch, None, None, act_target(act_to.room))
            ch.mobcharge += 1
            special = 100

    if ch.is_humanoid() and dragonpass:  # Is a humanoid mob
        if has_flag(ch, AffFlag.PARALYZE):
            return
        if has_flag(ch, AffFlag.ENSNARED):
            return
        elif special < 100:  # Normal physical attack
            if (
                ch.race is Race.ANDROID
                and has_flag(ch, MobFlag.REPAIR)
                and ch.current_power_level() <= ch.effective_maximum_power_level() * 0.5
                and rand_number(g, 1, 20) >= 16
            ):
                CmdRepair.run(ch)
            elif ch.race is Race.ANDROID and has_flag(ch, MobFlag.ABSORB) and rand_number(g, 1, 20) >= 19:
                CmdAbsorb.run(ch)  # (the C++ passes its empty buf2)
            elif (
                (ch.race is Race.BIO or ch.race is Race.MAJIN)
                and ch.current_power_level() <= ch.effective_maximum_power_level() * 0.5
                and rand_number(g, 1, 20) >= 17
            ) or (
                ch.race is Race.NAMEK
                and ch.current_power_level() <= ch.effective_maximum_power_level() * 0.5
                and rand_number(g, 1, 20) == 20
            ):
                CmdRegenerate.run(ch, "25")
            elif _pick_n_throw(g, ch, buf):
                pass  # This determines if they throw and also handles it
            elif has_flag(ch, MobFlag.KNOWKAIO) and rand_number(g, 1, 50) >= 46:
                if rand_number(g, 1, 10) == 10:
                    CmdKaioken.run(ch, "20")
                elif rand_number(g, 1, 10) >= 8:
                    CmdKaioken.run(ch, "10")
                else:
                    CmdKaioken.run(ch, "5")
            elif power <= 5:
                if ch.equipment[WearSlot.WIELD] is not None:
                    CmdAttack.run(ch, buf)
                elif rand_number(g, 1, 5) == 5:
                    CmdKick.run(ch, buf)
                elif rand_number(g, 1, 10) == 10:
                    CmdElbow.run(ch, buf)
                else:
                    CmdPunch.run(ch, buf)
            elif power <= 8:
                if ch.equipment[WearSlot.WIELD] is not None:
                    CmdAttack.run(ch, buf)
                elif rand_number(g, 1, 5) == 5:
                    CmdPunch.run(ch, buf)
                elif rand_number(g, 1, 10) == 10:
                    CmdKnee.run(ch, buf)
                else:
                    CmdKick.run(ch, buf)
            elif power <= 10:
                if rand_number(g, 1, 5) == 5:
                    CmdKnee.run(ch, buf)
                elif rand_number(g, 1, 10) == 10:
                    CmdUppercut.run(ch, buf)
                else:
                    CmdElbow.run(ch, buf)
            elif power <= 12:
                if rand_number(g, 1, 5) == 5:
                    CmdElbow.run(ch, buf)
                elif rand_number(g, 1, 10) == 10:
                    CmdRoundhouse.run(ch, buf)
                elif rand_number(g, 1, 8) == 8:
                    CmdTrip.run(ch, buf)
                else:
                    CmdKnee.run(ch, buf)
            elif power <= 14:
                if (ch.sensei is Sensei.BARDOCK or ch.sensei is Sensei.KURZAK) and rand_number(g, 1, 2) == 2:
                    CmdHeadbutt.run(ch, buf)
                elif (ch.race is Race.ICER or ch.race is Race.BIO) and rand_number(g, 1, 2) == 2:
                    CmdTailwhip.run(ch, buf)
                elif rand_number(g, 1, 8) == 8:
                    CmdTrip.run(ch, buf)
                else:
                    CmdUppercut.run(ch, buf)
            elif power <= 16:
                if (ch.sensei is Sensei.BARDOCK or ch.sensei is Sensei.KURZAK) and rand_number(g, 1, 2) == 2:
                    CmdHeadbutt.run(ch, buf)
                elif (ch.race is Race.ICER or ch.race is Race.BIO) and rand_number(g, 1, 2) == 2:
                    CmdTailwhip.run(ch, buf)
                elif rand_number(g, 1, 8) >= 7:
                    CmdTrip.run(ch, buf)
                else:
                    CmdRoundhouse.run(ch, buf)
            elif power <= 18:
                CmdSlam.run(ch, buf)
            else:
                CmdHeeldrop.run(ch, buf)
        else:
            g.mob_specials_used += 1
            if power <= 4:
                if special > 80:
                    CmdZanzoken.run(ch, buf)
                _charged_attack(g, ch, buf, CmdKiball)
            elif power <= 8:
                if special > 80:
                    CmdZanzoken.run(ch, buf)
                _charged_attack(g, ch, buf, CmdKiblast)
            elif power <= 11:
                if special > 80:
                    CmdZanzoken.run(ch, buf)
                if ch.race is Race.DRAGON and rand_number(g, 1, 4) == 4:
                    Breath.run(ch, buf)
                else:
                    _charged_attack(g, ch, buf, CmdBeam)
            elif power <= 14:
                if special > 80:
                    CmdZanzoken.run(ch, buf)
                if ch.race is Race.DRAGON and rand_number(g, 1, 4) == 4:
                    Breath.run(ch, buf)
                else:
                    _charged_attack(g, ch, buf, CmdRenzokou)
            elif power <= 16:
                if ch.race is Race.DRAGON and rand_number(g, 1, 4) == 4:
                    Breath.run(ch, buf)
                else:
                    _charged_attack(g, ch, buf, CmdTsuihidan)
            elif power <= 18:
                if ch.race is Race.DRAGON and rand_number(g, 1, 4) == 4:
                    Breath.run(ch, buf)
                else:
                    _charged_attack(g, ch, buf, CmdShogekiha)
            else:
                if ch.race is Race.DRAGON:
                    Breath.run(ch, buf)
                if ch.mobcharge == 7:
                    ch.mobcharge = 0
                    for least, cmd, arg in _class_specials().get(ch.sensei, ()):
                        if special >= least:
                            cmd.run(ch, buf if arg is None else arg)
                            break
    else:  # Is not a humanoid mob
        if ch.race is Race.SERPENT and rand_number(g, 1, 5) == 5:
            FangStrike.run(ch, buf)
        elif ch.race is Race.DRAGON and rand_number(g, 1, 12) >= 10 and ch.mob_vnum() != mob_vnum(17917):
            Breath.run(ch, buf)
        elif rand_number(g, 1, 10) >= 7 and ch.total_level() >= 10:
            Ram.run(ch, buf)
        else:
            CmdBite.run(ch, buf)

    events.fight(ch)


def impact_sound(g: GameWorld, ch: Character, mssg: str) -> None:
    """For announcing the sounds of battle to nearby rooms"""
    for door in Direction:
        if ch.can_go(door):
            send_to_room(g, nn(room_get_dir_option(g, ch.in_room, door)).to_room, mssg)


def _aura_gone(g: GameWorld, ch: Character) -> None:
    """The room sees a charged aura let go."""
    r = rand_number(g, 1, 3)
    if r == 1:
        act(g, "$n@w's aura disappears.@n", True, ch, None, None, act_target(act_to.room))
    elif r == 2:
        act(g, "$n@w's aura fades.@n", True, ch, None, None, act_target(act_to.room))
    elif r == 3:
        act(g, "$n@w's aura flickers brightly before disappearing.@n", True, ch, None, None, act_target(act_to.room))
    else:
        act(g, "$n@w's aura disappears.@n", True, ch, None, None, act_target(act_to.room))


def _release_charge(g: GameWorld, ch: Character) -> None:
    set_flag(ch, PlayerFlag.CHARGE, False)
    ch.gain_ki(ch.charge, True)
    ch.charge = 0
    ch.chargeto = 0


def _powerup_final(g: GameWorld, ch: Character, why_actor: str) -> None:
    """ch stops powering up: the messages, and the scouters' last reading."""
    act(g, why_actor, True, ch, None, None, act_target(act_to.actor))
    act(g, "@R$n stops powering up in a flash of light!@n", True, ch, None, None, act_target(act_to.room))
    send_to_sense(g, 0, "You sense someone stop powering up", ch)
    buf3 = str_format("@D[@GBlip@D]@r Rising Powerlevel Final@D: [@Y{}@D]", add_commas(ch.current_power_level()))
    send_to_scouter(g, buf3, ch, 1, 0)
    set_flag(ch, PlayerFlag.POWERUP, False)


# The ground's answer to a powerup, by the max PL under which it comes
_POWERUP_SIGHTS = (
    (
        50000,
        "@RYou continue to powerup, as wind billows out from around you!@n",
        "@R$n continues to powerup, as wind billows out from around $m!@n",
    ),
    (
        500000,
        "@RYou continue to powerup, as the ground splits beneath you!@n",
        "@R$n continues to powerup, as the ground splits beneath $m!@n",
    ),
    (
        5000000,
        "@RYou continue to powerup, as the ground shudders and splits beneath you!@n",
        "@R$n continues to powerup, as the ground shudders and splits beneath $m!@n",
    ),
    (
        50000000,
        "@RYou continue to powerup, as a huge depression forms beneath you!@n",
        "@R$n continues to powerup, as a huge depression forms beneath $m!@n",
    ),
    (
        100000000,
        "@RYou continue to powerup, as the entire area quakes around you!@n",
        "@R$n continues to powerup, as the entire area quakes around $m!@n",
    ),
    (
        300000000,
        "@RYou continue to powerup, as huge chunks of ground are ripped apart beneath you!@n",
        "@R$n continues to powerup, as huge chunks of ground are ripped apart beanth $m!@n",
    ),
)


def _transformed_upkeep(g: GameWorld, ch: Character) -> None:
    """A transformed player's form costs stamina, and runs out with it."""
    tier = race_current_trans_tier(ch)

    if ch.current_stamina() < ch.maximum_stamina() // 60:
        if not (tier == 1 and has_flag(ch, PlayerFlag.FPSSJ)):
            act(
                g,
                "@mExhausted of stamina, your body forcibly reverts from its form.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n @wbreathing heavily, reverts from $s form, returning to normal.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            if ch.kaioken < 1:
                CmdKaioken.run(ch, "0")
            CmdTransform.run(ch, "revert")

    st, mst = ch.current_stamina(), ch.maximum_stamina()
    strong_saiyan = ch.race is Race.SAIYAN and ch.current_life_force() >= ch.maximum_life_force() * 0.7
    if st >= mst // 800 and has_flag(ch, PlayerFlag.TRANS1):
        if not has_flag(ch, PlayerFlag.FPSSJ):
            ch.lose_stamina(mst // 900 if strong_saiyan else mst // 800, 0)
    elif (
        st >= mst // 600
        and has_flag(ch, PlayerFlag.TRANS2)
        and ch.race is not Race.KONATSU
        and ch.race is not Race.KAI
        and ch.race is not Race.NAMEK
    ):
        ch.lose_stamina(mst // 700 if strong_saiyan else mst // 600, 0)
    elif st >= mst // 500 and has_flag(ch, PlayerFlag.TRANS2):
        ch.lose_stamina(mst // 500, 0)
    elif st >= mst // 400 and has_flag(ch, PlayerFlag.TRANS3) and ch.race is not Race.SAIYAN:
        ch.lose_stamina(mst // 400, 0)
    elif st >= mst // 250 and has_flag(ch, PlayerFlag.TRANS3):
        ch.lose_stamina(mst // 300 if strong_saiyan else mst // 250, 0)
    elif st >= mst // 200 and has_flag(ch, PlayerFlag.TRANS4) and ch.race is not Race.SAIYAN:
        ch.lose_stamina(mst // 200, 0)
    elif st >= mst // 170 and has_flag(ch, PlayerFlag.TRANS4):
        ch.lose_stamina(mst // 240 if strong_saiyan else mst // 170, 0)


def _powerup_round(g: GameWorld, ch: Character) -> None:
    """A round of powering up: PL up, ki down, and stopping at the top or when the ki runs out."""
    ghit = ch.current_power_level()
    gmaxhit = ch.effective_maximum_power_level()
    gki = ch.current_ki()
    gmaxki = ch.maximum_ki()
    ki_pref = ch.preference == FightPreference.KI

    if ghit >= gmaxhit and gki >= gmaxki // 20 and not ki_pref:
        if gki >= gmaxki * 0.5:
            ch.gain_stamina(int(ch.maximum_stamina() * 0.02), True)
        ch.restore_health(False)
        ch.lose_ki(ch.maximum_ki() // 20, 0)
        ch.dispel_ash()
        _powerup_final(g, ch, "@RYou have reached your maximum!@n")
    elif ghit >= gmaxhit and gki >= gmaxki * 0.0375 + 1 and ki_pref:
        if gki >= gmaxki * 0.0375 + 1:
            ch.gain_stamina(int(ch.maximum_stamina() * 0.02), True)
        ch.restore_health(False)
        ch.lose_ki(int(gmaxki * 0.0375 + 1), 0)
        ch.dispel_ash()
        _powerup_final(g, ch, "@RYou have reached your maximum!@n")

    gki = ch.current_ki()
    gmaxki = ch.maximum_ki()

    if gki < gmaxki // 20 and not ki_pref:
        ch.lose_ki(gmaxki // 20, 0)
        _powerup_final(g, ch, "@RYou have run out of ki.@n")
    elif gki < gmaxki * 0.0375 + 1 and ki_pref:
        ch.lose_ki(int(gmaxki * 0.0375 + 1), 0)
        _powerup_final(g, ch, "@RYou have run out of ki.@n")

    ghit = ch.current_power_level()
    gmaxhit = ch.effective_maximum_power_level()
    gki = ch.current_ki()
    gmaxki = ch.maximum_ki()

    if ghit < gmaxhit and ((not ki_pref and gki >= gmaxki // 20) or (ki_pref and gki >= gmaxki * 0.0375 + 1)):
        ch.gain_health_percent(0.1, True)
        if not ki_pref:
            ch.lose_ki(gmaxki // 20, 0)
        else:
            ch.lose_ki(int(gmaxki * 0.0375), 0)
        if ch.current_ki() >= ch.maximum_ki() * 0.5:
            ch.gain_stamina(int(ch.maximum_stamina() * 0.02), True)

        gmaxhit = ch.effective_maximum_power_level()
        actor, room = next(
            ((a, r) for under, a, r in _POWERUP_SIGHTS if gmaxhit < under),
            (
                "@RYou continue to powerup, as the very air around you crackles and burns!@n",
                "@R$n continues to powerup, as the very air around $m crackles and burns!@n",
            ),
        )
        act(g, actor, True, ch, None, None, act_target(act_to.actor))
        act(g, room, True, ch, None, None, act_target(act_to.room))
        send_to_sense(g, 0, "You sense someone powering up", ch)
        send_to_worlds(g, ch)
        buf3 = str_format("@D[@GBlip@D]@r Rising Powerlevel Detected@D: [@Y{}@D]", add_commas(ch.current_power_level()))
        send_to_scouter(g, buf3, ch, 1, 0)
        ch.dispel_ash()


def _charge_perc(ch: Character) -> int:
    """How much of their max ki (percent) one charging puts in a round, by their concentration."""
    skill = ch.skill(Skill.CONCENTRATION)
    if skill > 74:
        return 10
    if skill > 49:
        return 5
    if skill > 24:
        return 2
    return 1


def _charge_round(g: GameWorld, ch: Character) -> None:
    """A round of charging ki."""
    # (the C++ works perc out twice: the first time, with a truffle's bonus, is overwritten by the second)
    perc = _charge_perc(ch)
    if ch.race is Race.MUTANT and perc in (10, 5, 2):
        perc -= 1
    if perc > 1 and ch.preference == FightPreference.HAND_TO_HAND:
        perc = int(perc * 0.5)
    if ch.current_ki() <= 0:
        ch.send("You can not charge anymore, you have charged all your energy!\r\n")
        act(g, "$n@w's aura grows calm.@n", True, ch, None, None, act_target(act_to.room))
        set_flag(ch, PlayerFlag.CHARGE, False)
    elif (ch.maximum_ki() * 0.01) * perc >= ch.current_ki():
        ch.send("You have charged the last that you can.\r\n")
        act(
            g,
            "$n@w's aura @Yflashes@w spectacularly, rushing upwards in torrents!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.charge = ch.charge + ch.current_ki()
        ch.lose_ki_percent(1, 0)
        ch.chargeto = 0
        set_flag(ch, PlayerFlag.CHARGE, False)
    else:
        if ch.charge >= ch.chargeto:
            ch.send("You have already reached the maximum that you wished to charge.\r\n")
            act(g, "$n@w's aura burns steadily.@n", True, ch, None, None, act_target(act_to.room))
            ch.chargeto = 0
            set_flag(ch, PlayerFlag.CHARGE, False)
        elif ch.charge + ((ch.maximum_ki() * 0.01) * perc + 1) >= ch.chargeto:
            ch.lose_ki(ch.chargeto - ch.charge, 0)
            ch.charge = ch.chargeto
            ch.send("You stop charging as you reach the maximum that you wished to charge.\r\n")
            act(
                g,
                "$n@w's aura flares up brightly and then burns steadily.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.chargeto = 0
            set_flag(ch, PlayerFlag.CHARGE, False)
        else:
            ch.lose_ki(int((ch.maximum_ki() * 0.01) * perc + 1), 0)
            ch.charge = int(ch.charge + ((ch.maximum_ki() * 0.01) * perc + 1))
            r = rand_number(g, 1, 3)
            if r == 1:
                act(
                    g,
                    "$n@w's aura ripples magnificantly while growing brighter!@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
                ch.send("Your aura grows bright as you charge more ki.\r\n")
            elif r == 2:
                act(
                    g,
                    "$n@w's aura ripples with power as it grows larger!@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
                ch.send("Your aura ripples with power as you charge more ki.\r\n")
            elif r == 3:
                act(g, "$n@w's aura throws sparks off violently!.@n", True, ch, None, None, act_target(act_to.room))
                ch.send("Your aura throws sparks off violently as you charge more ki.\r\n")
            if ch.charge >= ch.chargeto:
                ch.charge = ch.chargeto
                ch.charge += ch.total_level()
                ch.send("You have finished charging!\r\n")
                act(
                    g, "$n@w's aura burns brightly and then evens out.@n", True, ch, None, None, act_target(act_to.room)
                )
                set_flag(ch, PlayerFlag.CHARGE, False)
                ch.chargeto = 0
        if ch.skill(Skill.CONCENTRATION):
            ch.improve_skill(Skill.CONCENTRATION, 1)


def _flee_from_flier(g: GameWorld, ch: Character, message: str) -> bool:
    """A mob that can't reach a flier may run off, and is gone: whether it did."""
    if rand_number(g, 1, 30) >= 22 and not ch.gets_past_blockers():
        act(g, message, True, ch, None, None, act_target(act_to.room))
        while ch.carrying:
            nn(ch.inventory.first()).extract()
        ch.extract()
        return True
    return False


def _mob_defense(g: GameWorld, ch: Character) -> bool:
    """Mobile Defense System: what a fighting mob does with its round. False when it attacked, and its round goes on;
    True when the round is over (the C++'s continue)."""
    foe = nn(ch.fighting)
    if (
        has_flag(foe, AffFlag.FLYING)
        and not has_flag(ch, AffFlag.FLYING)
        and ch.is_humanoid()
        and ch.total_level() > 10
    ):
        CmdFly.run(ch)
        return True
    if not has_flag(foe, AffFlag.FLYING) and has_flag(ch, AffFlag.FLYING):
        CmdFly.run(ch)
        return True
    if has_flag(foe, AffFlag.FLYING) and has_flag(ch, AffFlag.FLYING) and ch.altitude < foe.altitude:
        CmdFly.run(ch, "high")
        return True
    if (
        has_flag(foe, AffFlag.FLYING)
        and not ch.is_humanoid()
        and not has_flag(ch, AffFlag.FLYING)
        and ch.position > Position.RESTING
    ):
        if _flee_from_flier(g, ch, "$n@G flees in terror and you lose sight of $m!"):
            return True
    if has_flag(foe, AffFlag.FLYING) and ch.is_humanoid() and ch.total_level() <= 10:
        if _flee_from_flier(g, ch, "$n@G turns and runs away. You lose sight of $m!"):
            return True
    if ch.position == Position.SITTING and ch.second_roll_check():
        CmdStand.run(ch)
        return True
    if ch.position == Position.RESTING and ch.second_roll_check():
        CmdStand.run(ch)
        return True
    if has_flag(ch, AffFlag.PARA) and ch.is_npc() and ch.aff_abils.intel + 10 < rand_number(g, 1, 60):
        act(g, "@yYou fail to overcome your paralysis!@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@Y$n @ystruggles with $s paralysis!@n", True, ch, None, None, act_target(act_to.room))
        return True
    if ch.position == Position.SLEEPING and not has_flag(ch, AffFlag.KNOCKED) and ch.second_roll_check():
        CmdWake.run(ch)
        CmdStand.run(ch)
        return True

    vict = nn(ch.fighting)
    buf = str_format("{}", vict.display_name())
    if (
        ch.in_room == vict.in_room and not has_flag(ch, MobFlag.DUMMY) and not has_flag(ch, AffFlag.KNOCKED)
        and ch.position not in (Position.SITTING, Position.RESTING, Position.SLEEPING)
    ):  # fmt: skip
        if ch.is_npc() and rand_number(g, 1, 30) <= 12:
            return True

        _mob_attack(g, ch, buf)
        return False
    return True


def _fight_round(g: GameWorld, ch: Character) -> None:
    """One character's round of fight_stack(). A return is the C++'s continue."""
    if ch.position == Position.FIGHTING:
        ch.position = Position.STANDING
    if has_flag(ch, PlayerFlag.SPIRAL):
        handle_spiral(g, ch, None, ch.skill(Skill.SPIRAL_COMET), False)
    if ch.is_npc() and ch.cooldown > 0:
        ch.cooldown -= 1
        if rand_number(g, 1, 2) == 2 and ch.cooldown > 0:
            ch.cooldown -= 1
        if ch.cooldown > 0:
            return
    if ch.is_npc() and has_flag(ch, MobFlag.POWERUP) and axion_dice(g, 0) >= 90:
        if ch.current_power_level() >= ch.effective_maximum_power_level():
            act(
                g,
                "@g$n@ finishes powering up as $s aura flashes brightly filling the entire area briefly with its light!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.restore_health(False)
            set_flag(ch, MobFlag.POWERUP, False)
        elif ch.current_power_level() >= ch.effective_maximum_power_level() // 2:
            act(
                g,
                "@g$n@G continues powering up as torrents of energy crackle within $s aura.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.gain_health_percent(0.1, True)
        elif ch.current_power_level() > ch.effective_maximum_power_level() // 4:
            act(
                g,
                "@g$n@G powers up as a steady aura around $s body grow brighter.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.gain_health_percent(0.125, True)
        elif ch.current_power_level() > 0:
            act(
                g,
                "@g$n@G powers up, as a weak aura flickers around $s body.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.gain_health_percent(0.2, True)
    if ch.is_npc() and has_flag(ch, AffFlag.FROZEN):
        return
    if (
        ch.grappling is None and ch.grappled is None and ch.fighting is None
        and not has_flag(ch, PlayerFlag.CHARGE) and not has_flag(ch, PlayerFlag.POWERUP) and ch.charge <= 0
        and not ch.is_transformed()
    ):  # fmt: skip
        return
    foe = ch.fighting
    if foe is not None and foe.in_room != ch.in_room:
        stop_fighting(g, foe)
        stop_fighting(g, ch)
    dragged = ch.drag
    if ch.fighting is not None and dragged is not None:
        act(g, "@WYou are forced to stop dragging @C$N@W!@n", True, ch, None, dragged, act_target(act_to.actor))
        act(g, "@C$n@W is forced to stop dragging @c$N@W!@n", True, ch, None, dragged, act_target(act_to.room))
        dragged.dragged = None
        ch.drag = None

    if (
        ch.lifeperc > 0
        and ch.health < ch.lifeperc / 100
        and ch.current_life_force() > 0
        and ch.race is not Race.ANDROID
    ):
        if rand_number(g, 1, 15) >= 14:
            if (
                ch.current_life_force() >= ch.maximum_life_force() * 0.05
                or has_flag(ch, AffFlag.HEALGLOW)
                or (ch.race is Race.KANASSAN and ch.current_life_force() >= ch.maximum_life_force() * 0.03)
            ):
                lfcost = int(ch.maximum_life_force() * 0.05)
                genome2 = ch.has_mutation(Mutation.CELL_REGENERATION)
                if ch.has_bonus(BonusTrait.DIEHARD) and not genome2:
                    refill = int(ch.maximum_life_force() * 0.1)
                elif ch.has_bonus(BonusTrait.DIEHARD) and genome2:
                    refill = int(ch.maximum_life_force() * 0.17)
                elif genome2:
                    refill = int(ch.maximum_life_force() * 0.12)
                elif ch.race is Race.KANASSAN:
                    lfcost = int(ch.maximum_life_force() * 0.03)
                    refill = int(ch.maximum_life_force() * 0.03)
                else:
                    refill = int(ch.maximum_life_force() * 0.05)
                ch.gain_health(refill, True)
                if not has_flag(ch, AffFlag.HEALGLOW):
                    ch.lose_life_force(lfcost, 0)
            else:
                ch.gain_health(ch.current_life_force(), True)
                ch.lose_life_force_percent(2, -1)

            ch.send("@YYour life force has kept you strong@n!\r\n")

    if not has_flag(ch, AffFlag.POSITION):
        if roll_balance(g, ch) > axion_dice(g, 0) and rand_number(g, 1, 10) >= 7:
            vict = ch.fighting
            if vict is not None:
                if not has_flag(vict, AffFlag.POSITION):
                    act(
                        g,
                        "@YYou manage to move into an advantageous position!@n",
                        True,
                        ch,
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@y$n@Y manages to move into an advantageous position!@n",
                        True,
                        ch,
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    set_flag(ch, AffFlag.POSITION, True)
                elif roll_balance(g, ch) > roll_balance(g, vict):
                    act(
                        g,
                        "@YYou struggle to gain a better position than @y$N@Y and succeed!@n",
                        True,
                        ch,
                        None,
                        vict,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@y$n@Y struggles to gain a better position than you and succeeds!@n",
                        True,
                        ch,
                        None,
                        vict,
                        act_target(act_to.vict),
                    )
                    act(
                        g,
                        "@y$n@Y struggles to gain a better position than @y$N@Y and succeeds!@n",
                        True,
                        ch,
                        None,
                        vict,
                        act_target(act_to.notvict),
                    )
                    set_flag(vict, AffFlag.POSITION, False)
                    set_flag(ch, AffFlag.POSITION, True)
    elif roll_balance(g, ch) < axion_dice(g, -30) or ch.position < Position.STANDING:
        act(g, "@YYou are moved out of your position!@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@y$n@Y is moved out of $s position!@n", True, ch, None, None, act_target(act_to.room))
        set_flag(ch, AffFlag.POSITION, False)
    held = ch.grappling
    if held is not None and ch.grap == 2 and rand_number(g, 1, 11) >= 8:
        if held.current_stamina() >= held.maximum_stamina() // 8:
            act(g, "@WYou choke @C$N@W!@n", True, ch, None, held, act_target(act_to.actor))
            act(g, "@C$n@W chokes YOU@W!@n", True, ch, None, held, act_target(act_to.vict))
            act(g, "@C$n@W chokes @c$N@W!@n", True, ch, None, held, act_target(act_to.notvict))
            held.lose_stamina(held.maximum_stamina() // 8, 0)
        else:
            act(g, "@WYou choke @C$N@W, and $E passes out!@n", True, ch, None, held, act_target(act_to.actor))
            act(g, "@C$n@W chokes YOU@W, and you pass out!@n", True, ch, None, held, act_target(act_to.vict))
            act(g, "@C$n@W chokes @c$N@W, and $E passes out!@n", True, ch, None, held, act_target(act_to.notvict))
            set_flag(held, AffFlag.KNOCKED, True)
            held.position = Position.SLEEPING
            held.grap = -1
            held.grappled = None
            ch.grappling = None
            ch.grap = -1
    elif held is not None and ch.grap == 4 and rand_number(g, 1, 12) >= 8:
        act(g, "@WYou crush @C$N@W some more!@n", True, ch, None, held, act_target(act_to.actor))
        act(g, "@C$n@W crushes YOU@W some more!@n", True, ch, None, held, act_target(act_to.vict))
        act(g, "@C$n@W crushes @c$N@W some more!@n", True, ch, None, held, act_target(act_to.notvict))
        damg = int(ch.aff_abils.str * (10 + ch.effective_maximum_power_level() * 0.005))
        Hit(ch, held, damg).deal()
    if ch.grappled is not None and rand_number(g, 1, 2) == 2:
        ch.send("@CTry 'escape' to break free from the hold!@n\r\n")
    if ch.race is Race.HALFBREED and has_flag(ch, PlayerFlag.FURY):
        ch.rage_meter += 1
        if ch.rage_meter >= 1000:
            ch.gain_health_percent(0.15, True)
            ch.gain_ki_percent(0.15, True)
            ch.gain_stamina_percent(0.15, True)
            ch.send("Your fury has called forth more of your hidden power and you feel better!\r\n")

    if not ch.is_npc() and ch.is_transformed() and ch.race is not Race.ICER and ch.is_non_powerup_race():
        _transformed_upkeep(g, ch)

    if (
        not ch.is_npc() and ch.wimp_level and ch.current_power_level() < ch.wimp_level and ch.current_power_level() > 0
        and ch.fighting is not None
    ):  # fmt: skip
        ch.send("You wimp out, and attempt to flee!\r\n")
        CmdFlee.run(ch)
    if (
        ch.is_npc() and ch.current_power_level() < ch.effective_maximum_power_level() // 10 and ch.current_power_level() > 0
        and ch.fighting is not None and not has_flag(ch, MobFlag.SENTINEL)
    ):  # fmt: skip
        if rand_number(g, 1, 30) >= 25 and ch.position > Position.SITTING:
            CmdFlee.run(ch)
    if ch.has_mutation(Mutation.LIMB_REGENERATION) and rand_number(g, 1, 200) >= 175:
        mutant_limb_regen(g, ch)
    if not ch.is_npc() and has_flag(ch, PlayerFlag.DISGUISED) and ch.fighting is not None:
        if ch.skill(Skill.DISGUISE) < rand_number(g, 1, 125):
            ch.send("Your disguise comes off because of your swift movements!\r\n")
            set_flag(ch, PlayerFlag.DISGUISED, False)
            act(
                g,
                "@W$n's@W disguise comes off because of $s swift movements!@n",
                False,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
    if ch.is_npc() and has_flag(ch, AffFlag.BLIND) and rand_number(g, 1, 200) >= 190:
        act(g, "@W$n@W is no longer blind.@n", False, ch, None, None, act_target(act_to.room))
        set_flag(ch, AffFlag.BLIND, False)

    if has_flag(ch, AffFlag.KNOCKED) and rand_number(g, 1, 200) >= 195:
        ch.cure_knockout(True)
        if ch.is_npc() and rand_number(g, 1, 20) >= 12:
            act(g, "@W$n@W stands up.@n", False, ch, None, None, act_target(act_to.room))
            ch.position = Position.STANDING

    if not ch.is_npc() and ch.desc is None and ch.position > Position.STUNNED and not has_flag(ch, AffFlag.FROZEN):
        if ch.fighting is not None:
            CmdFlee.run(ch)
    # Mobile Defense System
    if ch.is_npc() and ch.grappled is not None and not has_flag(ch, MobFlag.DUMMY) and rand_number(g, 1, 5) >= 4:
        CmdEscape.run(ch)
        return
    if ch.fighting is not None and ch.is_npc() and not has_flag(ch, MobFlag.DUMMY):
        if _mob_defense(g, ch):
            return
    if ch.position <= Position.RESTING and has_flag(ch, PlayerFlag.POWERUP):
        set_flag(ch, PlayerFlag.POWERUP, False)

    if ch.barrier > 0:
        ch.improve_skill(Skill.BARRIER, 0)

    if has_flag(ch, PlayerFlag.POWERUP) and rand_number(g, 1, 3) == 3:
        _powerup_round(g, ch)
    if ch.position in (Position.SLEEPING, Position.RESTING) and (has_flag(ch, PlayerFlag.CHARGE) or ch.charge >= 1):
        ch.send("You stop charging and release all your pent up energy!\r\n")
        _aura_gone(g, ch)
        _release_charge(g, ch)
    if has_flag(ch, PlayerFlag.CHARGE) and ch.has_bonus(BonusTrait.UNFOCUSED) and rand_number(g, 1, 80) >= 70:
        ch.send("You lose concentration due to your unfocused mind and release your charged energy!\r\n")
        _aura_gone(g, ch)
        _release_charge(g, ch)
    if ch.charge >= ch.maximum_ki() // 2:
        ch.improve_skill(Skill.CONCENTRATION, 1)
    if (
        not has_flag(ch, PlayerFlag.CHARGE) and rand_number(g, 1, 40) >= 38 and ch.fighting is None
        and (ch.preference != FightPreference.KI or ch.charge > ch.maximum_ki() * 0.1)
    ):  # fmt: skip
        if ch.charge >= ch.maximum_ki() // 100:
            ch.send("You lose some of your energy slowly.\r\n")
            r = rand_number(g, 1, 3)
            if r == 1:
                act(g, "$n@w's aura flickers weakly.@n", True, ch, None, None, act_target(act_to.room))
            elif r == 2:
                act(g, "$n@w's aura sheds energy.@n", True, ch, None, None, act_target(act_to.room))
            elif r == 3:
                act(
                    g,
                    "$n@w's aura flickers brightly before growing dimmer.@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
            else:
                act(g, "$n@w's aura shrinks some.@n", True, ch, None, None, act_target(act_to.room))
            loss = ch.charge // 20
            ch.charge -= loss
        elif ch.charge < ch.maximum_ki() // 100 and ch.charge != 0:
            ch.send("Your charged energy is completely gone as your aura fades.\r\n")
            act(g, "$n@w's aura fades away dimmly.@n", True, ch, None, None, act_target(act_to.room))
            ch.charge = 0
    if has_flag(ch, PlayerFlag.CHARGE):
        _charge_round(g, ch)


def fight_stack(g: GameWorld) -> None:
    """The Fight related routines: everyone's round."""
    for ch in g.each_character():
        _fight_round(g, ch)
