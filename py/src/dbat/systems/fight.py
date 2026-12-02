"""Fighting, as libs/dbat/src/systems/fight.cpp: starting and stopping fights, the violence round (fight_stack()) and
what mobs do in it, dying (die(), raw_kill(), the corpses) and the gains of a kill. What hurts (hurt()) and the
fighter's balance are combat.cpp's (systems/combat.py)."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from functools import cache

from dbat.consts import (
    BONUS_DIEHARD,
    BONUS_LOYAL,
    BONUS_PRODIGY,
    BONUS_UNFOCUSED,
    CON_PLAYING,
    DTYPE_HALF,
    DTYPE_HEAD,
    DTYPE_PULP,
    DTYPE_VAPOR,
    HUNGER,
    PASSES_PER_SEC,
    PREFERENCE_H2H,
    PREFERENCE_KI,
    THIRST,
    VAL_CONTAINER_CAPACITY,
    VAL_CONTAINER_CORPSE,
    VAL_CONTAINER_OWNER,
    VAL_CORPSE_HEAD,
    VAL_CORPSE_LARM,
    VAL_CORPSE_LLEG,
    VAL_CORPSE_RARM,
    VAL_CORPSE_RLEG,
    AffFlag,
    Direction,
    ExtraFlag,
    ItemType,
    Material,
    MobFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    WearFlag,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.entities.iterate import (
    room_contents,
)
from dbat.entities.object_utils import create_money
from dbat.entities.objects import create_obj, obj_get_vnum, read_object
from dbat.entities.relocate import (
    char_to_room,
    obj_to_room,
    object_list_new_owner,
)
from dbat.entities.room_utils import room_get_dir_option, room_of
from dbat.net.messages import act_target
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill, Spell
from dbat.structs import GameWorld, attack_hit_type, mob_vnum, obj_vnum, room_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.races import get_size, race_current_trans_tier
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import raw_or_none
lazy from dbat.commands.base import Command
lazy from dbat.commands.combat import (
    CmdHeadbutt,
    CmdKoteiru,
    CmdNova,
    CmdSeishou,
    CmdSpiral,
    CmdStarbreaker,
    CmdThrow,
    CmdWaterrazor,
    CmdWaterspikes,
    do_breath,
    do_ram,
    do_strike,
)
lazy from dbat.commands.informative.look import look_at_room
lazy from dbat.commands.misc.techniques import CmdEnsnare, CmdFireshield, handle_multi_merge
lazy from dbat.commands.movement import CmdFly, CmdStand, CmdWake, carry_drop
lazy from dbat.commands.objects import CmdGet
lazy from dbat.commands.offense.attack import CmdAttack
lazy from dbat.commands.offense.barrages import CmdBarrage, CmdKakusanha, CmdRenzokou, CmdScatter, CmdTsuihidan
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
lazy from dbat.commands.offense.general import CmdFlee, CmdPowerup
lazy from dbat.commands.offense.kiballs import CmdCrusher, CmdDeathball, CmdHellspear, CmdKiball
lazy from dbat.commands.offense.kiblasts import (
    CmdBalefire,
    CmdBigbang,
    CmdEraser,
    CmdHellflash,
    CmdKiblast,
    CmdShogekiha,
)
lazy from dbat.commands.offense.melee import CmdElbow, CmdKick, CmdKnee, CmdPunch, CmdRoundhouse, CmdUppercut
lazy from dbat.commands.offense.melee_special import CmdBite, CmdHeeldrop, CmdSlam, CmdTailwhip
lazy from dbat.commands.offense.slashes import CmdDarkness, CmdKienzan, CmdPhoenix, CmdTwinslash
lazy from dbat.commands.offense.special_beams import CmdDeathbeam, CmdHonoo, CmdKousengan, CmdPsychic, CmdSbc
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
lazy from dbat.db.etc.time_file import save_mud_time
lazy from dbat.db.objsave import Crash_delete_crashfile, Crash_rentsave
lazy from dbat.db.players.pfile import save_char
lazy from dbat.dg import events
lazy from dbat.net.messages import act, send_to_all, send_to_room
lazy from dbat.systems.broadcast import send_to_scouter, send_to_sense, send_to_worlds
lazy from dbat.systems.combat import handle_spiral, hurt, roll_balance
lazy from dbat.systems.local_limits import gain_exp

__all__ = [
    "appear",
    "attack_hit_text",
    "death_cry",
    "die",
    "fight_stack",
    "group_bonus",
    "group_gain",
    "impact_sound",
    "mutant_limb_regen",
    "raw_kill",
    "remove_limb",
    "set_fighting",
    "solo_gain",
    "stop_fighting",
    "update_pos",
]


# The attacks' words, by type (TYPE_HIT and on): what one does, and does to you
attack_hit_text = tuple(attack_hit_type(s, p) for s, p in (
    ("hit", "hits"), ("sting", "stings"), ("whip", "whips"), ("slash", "slashes"), ("bite", "bites"),
    ("bludgeon", "bludgeons"), ("crush", "crushes"), ("pound", "pounds"), ("claw", "claws"), ("maul", "mauls"),
    ("thrash", "thrashes"), ("pierce", "pierces"), ("blast", "blasts"), ("punch", "punches"), ("stab", "stabs"),
))  # fmt: skip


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
        ch.combo = -1
        ch.combhits = 0
    g.combat_list.remove(ch.id, ch)
    ch.fighting_uid = 0
    if has_flag(ch, AffFlag.POSITION):
        set_flag(ch, AffFlag.POSITION, False)
    update_pos(g, ch)


# The senseis whose group bonus each number is (2 up), as group_bonus() of type 2 tells them
_SENSEI_BONUSES: tuple[Callable[[Character], bool], ...] = (
    Sensei.ROSHI.matches, Sensei.KRANE.matches, Sensei.BARDOCK.matches, Sensei.NAIL.matches, Sensei.KABITO.matches, Sensei.ANDSIX.matches, Sensei.TAPION.matches,
    Sensei.FRIEZA.matches, Sensei.TSUNA.matches, Sensei.PICCOLO.matches, Sensei.KURZAK.matches, Sensei.JINTO.matches, Sensei.DABURA.matches,
)  # fmt: skip


def _sensei_bonus(ch: Character) -> int:
    return next((n for n, is_ in enumerate(_SENSEI_BONUSES, 2) if is_(ch)), 0)


def group_bonus(g: GameWorld, ch: Character, type_: int) -> int:
    """What being in a group gives ch: type 0 or 1, a follower's life force swelling at a comrade's death; type 2, the
    number of the leader's sensei's bonus (1 for none, 0 out of a group)."""

    if not has_flag(ch, AffFlag.GROUP):
        return 0

    if ch.follower_ids:
        for fol in ch.followers:
            if not has_flag(fol, AffFlag.GROUP):
                continue
            if type_ in (0, 1):
                fol.gain_life_force_percent(0.25 if type_ == 0 else 0.4, True)
                fol.send("@CIncensed by the death of your comrade your life force swells!@n")
                return 1
            if type_ == 2:
                bonus = _sensei_bonus(ch)
                if bonus:
                    return bonus
            return 0
        return 0
    master = ch.master
    if master is not None:
        if not has_flag(master, AffFlag.GROUP):
            return 0
        if type_ == 0:
            group_bonus(g, master, 0)
        elif type_ == 2:
            bonus = _sensei_bonus(master)
            if bonus:
                return bonus
        return 1
    return 0


def death_cry(g: GameWorld, ch: Character) -> None:
    """The rooms around ch hear them die."""
    from dbat.net.messages import send_to_room

    for door in Direction:
        if ch.can_go(door):
            send_to_room(
                g,
                nn(room_get_dir_option(g, ch.in_room, door)).to_room,
                "Your blood freezes as you hear someone's death cry.\r\n",
            )


def remove_limb(g: GameWorld, vict: Character, num: int) -> None:
    """A body part of vict's (0 head, 1-4 arms and legs, 5 and 6 tails) left lying in their room."""
    BodyPart = create_obj(g)
    BodyPart.item_number = None
    BodyPart.in_room = None
    match num:
        case 0:
            part = str_format("@C{}@w's bloody head@n", vict.display_name())
            buf = str_format("{} bloody head", vict.display_name())
        case 1:
            part = str_format("@w{} right arm@n", vict.true_race_name())
            buf = "right arm"
            if has_flag(vict, PlayerFlag.CRARM):
                set_flag(vict, PlayerFlag.CRARM, False)
        case 2:
            part = str_format("@w{} left arm@n", vict.true_race_name())
            buf = "left arm"
            if has_flag(vict, PlayerFlag.CLARM):
                set_flag(vict, PlayerFlag.CLARM, False)
        case 3:
            part = str_format("@w{} right leg@n", vict.true_race_name())
            buf = "right leg"
            if has_flag(vict, PlayerFlag.CRLEG):
                set_flag(vict, PlayerFlag.CRLEG, False)
        case 4:
            part = str_format("@w{} left leg@n", vict.true_race_name())
            buf = "left leg"
            if has_flag(vict, PlayerFlag.CLLEG):
                set_flag(vict, PlayerFlag.CLLEG, False)
        case 5 | 6:
            part = str_format("@wA {} tail@n", vict.true_race_name())
            buf = "tail"
        case _:
            part = str_format("@w{} body part@n", vict.true_race_name())
            buf = "body part"
    BodyPart.name = buf
    buf2 = str_format("@wA {} is lying here@n", part) if num > 0 else str_format("{}@w is lying here@n", part)
    BodyPart.description = buf2
    BodyPart.short_description = part
    BodyPart.type_flag = ItemType.OTHER
    set_flag(BodyPart, WearFlag.TAKE, True)
    set_flag(BodyPart, ExtraFlag.UNIQUE_SAVE, True)
    BodyPart.value[(0)] = 0
    BodyPart.value[(1)] = 0
    BodyPart.value[(2)] = 0
    BodyPart.value[(3)] = 0
    BodyPart.value[(4)] = 1
    BodyPart.value[(5)] = 1
    BodyPart.weight = rand_number(g, 4, 10)
    BodyPart.cost_per_day = 0
    BodyPart.add_unique_id()
    obj_to_room(g, BodyPart, vict.in_room)


# The limbs mutant_limb_regen() mends: the bones' message, and whether its own name is in the regrowing one (only the
# right arm's: the others print the right arm's, quirk)
_LIMB_NAMES = ("right arm", "left arm", "right leg", "left leg")


def mutant_limb_regen(g: GameWorld, ch: Character) -> None:
    for i, name in enumerate(_LIMB_NAMES):
        if 0 < ch.limb_condition[i] < 50:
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
            ch.limb_condition[i] = 100
        elif ch.limb_condition[i] <= 0:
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
            ch.limb_condition[i] = 100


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
                    do_breath(g, ch, buf)
                else:
                    _charged_attack(g, ch, buf, CmdBeam)
            elif power <= 14:
                if special > 80:
                    CmdZanzoken.run(ch, buf)
                if ch.race is Race.DRAGON and rand_number(g, 1, 4) == 4:
                    do_breath(g, ch, buf)
                else:
                    _charged_attack(g, ch, buf, CmdRenzokou)
            elif power <= 16:
                if ch.race is Race.DRAGON and rand_number(g, 1, 4) == 4:
                    do_breath(g, ch, buf)
                else:
                    _charged_attack(g, ch, buf, CmdTsuihidan)
            elif power <= 18:
                if ch.race is Race.DRAGON and rand_number(g, 1, 4) == 4:
                    do_breath(g, ch, buf)
                else:
                    _charged_attack(g, ch, buf, CmdShogekiha)
            else:
                if ch.race is Race.DRAGON:
                    do_breath(g, ch, buf)
                if ch.mobcharge == 7:
                    ch.mobcharge = 0
                    for least, cmd, arg in _class_specials().get(ch.sensei, ()):
                        if special >= least:
                            cmd.run(ch, buf if arg is None else arg)
                            break
    else:  # Is not a humanoid mob
        if ch.race is Race.SERPENT and rand_number(g, 1, 5) == 5:
            do_strike(g, ch, buf)
        elif ch.race is Race.DRAGON and rand_number(g, 1, 12) >= 10 and ch.mob_vnum() != mob_vnum(17917):
            do_breath(g, ch, buf)
        elif rand_number(g, 1, 10) >= 7 and ch.total_level() >= 10:
            do_ram(g, ch, buf)
        else:
            CmdBite.run(ch, buf)

    events.fight(ch)


def _cleanup_arena_watch(g: GameWorld, ch: Character) -> None:
    for d in g.each_connection():
        if d.connected != CON_PLAYING:
            continue

        watcher = nn(d.character)
        if has_flag(watcher, PrefFlag.ARENAWATCH):
            if watcher.arenawatch == ch.idnum:
                set_flag(watcher, PrefFlag.ARENAWATCH, False)
                watcher.arenawatch = -1


def _shadow_dragons_live(g: GameWorld) -> None:
    value = any(
        d is not None
        for d in (
            g.SHADOW_DRAGON1,
            g.SHADOW_DRAGON2,
            g.SHADOW_DRAGON3,
            g.SHADOW_DRAGON4,
            g.SHADOW_DRAGON5,
            g.SHADOW_DRAGON6,
            g.SHADOW_DRAGON7,
        )
    )

    if not value:
        g.SELFISHMETER = 0
        save_mud_time(g, g.time_info)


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
    ki_pref = ch.preference == PREFERENCE_KI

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
    if perc > 1 and ch.preference == PREFERENCE_H2H:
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
                genome2 = ch.race is Race.MUTANT and (ch.genome[(0)] == 2 or ch.genome[(1)] == 2)
                if ch.bonuses[BONUS_DIEHARD] > 0 and not genome2:
                    refill = int(ch.maximum_life_force() * 0.1)
                elif ch.bonuses[BONUS_DIEHARD] > 0 and genome2:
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
        hurt(g, 0, 0, ch, held, None, damg, 0)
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
    if ch.race is Race.MUTANT and (ch.genome[(0)] == 6 or ch.genome[(1)] == 6) and rand_number(g, 1, 200) >= 175:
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
    if has_flag(ch, PlayerFlag.CHARGE) and ch.bonuses[BONUS_UNFOCUSED] > 0 and rand_number(g, 1, 80) >= 70:
        ch.send("You lose concentration due to your unfocused mind and release your charged energy!\r\n")
        _aura_gone(g, ch)
        _release_charge(g, ch)
    if ch.charge >= ch.maximum_ki() // 2:
        ch.improve_skill(Skill.CONCENTRATION, 1)
    if (
        not has_flag(ch, PlayerFlag.CHARGE) and rand_number(g, 1, 40) >= 38 and ch.fighting is None
        and (ch.preference != PREFERENCE_KI or ch.charge > ch.maximum_ki() * 0.1)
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


def _corpse_ashes(g: GameWorld, ch: Character) -> None:
    """Some ashes fall off an ashed corpse: one to three."""
    if has_flag(ch, AffFlag.ASHED):
        act(g, "@WSome ashes fall off the corpse.@n", True, ch, None, None, act_target(act_to.room))
        if rand_number(g, 1, 3) == 2:
            n = 3
        elif rand_number(g, 1, 2) == 2:
            n = 2
        else:
            n = 1
        for _ in range(n):
            obj_to_room(g, nn(read_object(g, obj_vnum(1305))), ch.in_room)


def _corpse_basics(g: GameWorld, corpse: Object, ch: Character) -> None:
    """What every corpse is: a container that can't hold anything, owned by the dead."""
    corpse.type_flag = ItemType.CONTAINER
    corpse.size = get_size(ch)
    corpse.extra_flags = ExtraFlag(0)
    corpse.wear_flags = WearFlag(0)

    set_flag(corpse, WearFlag.TAKE, True)
    set_flag(corpse, ExtraFlag.NODONATE, True)
    corpse.value[VAL_CONTAINER_CAPACITY] = 0  # You can't store stuff in a corpse
    corpse.value[VAL_CONTAINER_CORPSE] = 1  # corpse identifier
    corpse.value[VAL_CONTAINER_OWNER] = ch.pfilepos  # corpse identifier
    corpse.weight = ch.pc_weight() + ch.carry_weight
    corpse.cost_per_day = 100000


def _transfer_gold(g: GameWorld, ch: Character, corpse: Object) -> None:
    if ch.is_npc() or ch.desc is not None:
        money = nn(create_money(g, ch.gold))
        corpse.inventory.add(money)
    ch.gold = 0


def _make_pcorpse(g: GameWorld, ch: Character) -> None:
    corpse = create_obj(g)

    corpse.item_number = None
    corpse.in_room = None

    # This handles how the corpse is viewed - Iovan
    _handle_corpse_condition(corpse, ch)

    _corpse_ashes(g, ch)

    _corpse_basics(g, corpse, ch)
    corpse.timer = g.config_info.play.max_pc_corpse_time
    set_flag(corpse, ExtraFlag.UNIQUE_SAVE, True)

    for obj in ch.inventory:
        v = obj_get_vnum(g, obj)
        if (
            v is not None and v < obj_vnum(19900) and v != obj_vnum(17998)
        ):  # (no prototype: the C++'s nullopt sorts first)
            if obj_vnum(18800) <= v <= obj_vnum(18999) or obj_vnum(19100) <= v <= obj_vnum(19199):
                continue
            obj.leave()
            corpse.inventory.add(obj)
        elif v is None:
            obj.leave()
            corpse.inventory.add(obj)

    # transfer gold
    if ch.gold > 0:
        # following 'if' clause added to fix gold duplication loophole -gg 3/3/2002
        _transfer_gold(g, ch, corpse)

    obj_to_room(g, corpse, ch.in_room)


# How a corpse looks by how its owner died: (keywords, long description, short description), each taking the name
_CORPSE_LOOKS = {
    DTYPE_HEAD: (
        "headless corpse {}",
        "The headless corpse of {} is lying here",
        "The headless remains of {}'s corpse",
    ),
    DTYPE_HALF: ("half corpse {}", "Half of {}'s corpse is lying here", "Half of {}'s corpse"),
    DTYPE_VAPOR: (
        "burnt chunks corpse {}",
        "The burnt chunks of {}'s corpse are scattered here",
        "The burnt chunks of {}'s corpse",
    ),
    DTYPE_PULP: (
        "beaten bloody corpse {}",
        "The bloody and beaten corpse of {} is lying here",
        "The bloody and beaten remains of {}'s corpse",
    ),
}
_CORPSE_LOOK = ("corpse {}", "The corpse of {} is lying here", "the remains of {}'s corpse")


def _handle_corpse_condition(corpse: Object, ch: Character) -> None:
    """This handles how corpses are viewed. How many limbs they have. If they were disintergrated, blown in half, beat
    to a pulp, etc. - Iovan 3/2/2011"""
    corpse.value[VAL_CORPSE_HEAD] = 1
    corpse.value[VAL_CORPSE_RARM] = 1
    corpse.value[VAL_CORPSE_LARM] = 1
    corpse.value[VAL_CORPSE_RLEG] = 1
    corpse.value[VAL_CORPSE_LLEG] = 1

    name, description, short = _CORPSE_LOOKS.get(ch.death_type, _CORPSE_LOOK)
    corpse.name = str_format(name, ch.display_name())
    corpse.description = str_format(description, ch.display_name())
    corpse.short_description = str_format(short, ch.display_name())
    if ch.death_type == DTYPE_HEAD:
        corpse.value[VAL_CORPSE_HEAD] = 0

    if not ch.is_npc():  # Let's set the corpse's limbs
        for i, val in enumerate((VAL_CORPSE_RARM, VAL_CORPSE_LARM, VAL_CORPSE_RLEG, VAL_CORPSE_LLEG)):
            if ch.limb_condition[i] <= 0:
                corpse.value[val] = 0
            elif ch.limb_condition[i] < 50:
                corpse.value[val] = 2


def _make_corpse(g: GameWorld, ch: Character, tch: Character | None) -> None:
    corpse = create_obj(g)

    corpse.item_number = None
    corpse.in_room = None

    # This handles how the corpse is viewed - Iovan
    _handle_corpse_condition(corpse, ch)

    _corpse_ashes(g, ch)

    # Let's have a chance to give animals meat
    if tch is not None:
        if not tch.is_npc() and tch.skill(Skill.SURVIVAL):
            skill = tch.skill(Skill.SURVIVAL)
            if not ch.is_humanoid() and has_flag(tch, PrefFlag.CARVE) and axion_dice(g, 0) < skill:
                tch.send("The choice edible meat is preserved because of your skill.\r\n")
                meat = nn(read_object(g, obj_vnum(1612)))
                ch.inventory.add(meat)
                meat.short_description = str_format("@RRaw {}@R Steak@n", ch.display_name())
                meat.name = str_format("Raw {} Steak", ch.name)
                meat.description = str_format("@wA @Rraw {}@R steak@w is lying here@n", ch.display_name())
                meat.value[(7)] = Material.ORGANIC.id

    _corpse_basics(g, corpse, ch)
    if ch.is_npc():
        corpse.timer = g.config_info.play.max_npc_corpse_time
    else:
        corpse.timer = rand_number(g, g.config_info.play.max_pc_corpse_time // 2, g.config_info.play.max_pc_corpse_time)
    set_flag(corpse, ExtraFlag.UNIQUE_SAVE, True)

    if has_flag(ch, MobFlag.HUSK):
        for obj in ch.inventory:
            obj.leave()
            obj.extract()

    if not has_flag(ch, MobFlag.HUSK):
        # transfer character's inventory to the corpse
        corpse.contains = ch.carrying.copy()
        for o in corpse.inventory:
            o.in_obj = corpse
        object_list_new_owner(g, corpse.contains, None)
        corpse.carried_by = None

        # transfer character's equipment to the corpse
        for i in WearSlot:
            if ch.equipment[i] is not None:
                events.remove(nn(ch.equipment[i]), ch)
                if ch.equipment[i] is not None:  # its script can purge it
                    corpse.inventory.add(nn(ch.equipment.unequip(i)))
    # transfer gold
    if ch.gold > 0 and not has_flag(ch, MobFlag.HUSK):
        # following 'if' clause added to fix gold duplication loophole -gg 3/3/2002
        _transfer_gold(g, ch, corpse)
    if not has_flag(ch, MobFlag.HUSK):
        ch.carrying.clear()
        ch.carry_items = 0
        ch.carry_weight = 0
    obj_to_room(g, corpse, ch.in_room)

    if not ch.is_npc():
        Crash_rentsave(g, ch, 0)


def _loadmap(g: GameWorld, ch: Character) -> None:
    if not ch.is_npc():
        ch.inventory.add(nn(read_object(g, obj_vnum(17))))


def _final_combat_resolve(g: GameWorld, ch: Character) -> None:
    """Let's clean up necessary things after "death" """
    chair = ch.sits
    if chair is not None:
        ch.sits = None
        chair.sitting = None
    if not ch.is_npc() and ch.clones > 0:
        for clone in g.each_character():
            if clone.is_npc() and clone.mob_vnum() == mob_vnum(25) and clone.original is ch:
                handle_multi_merge(g, clone)
    if ch.carried_character() is not None:
        carry_drop(g, ch, 2)
    carrier = ch.carrier()
    if carrier is not None:
        carry_drop(g, carrier, 2)
    if (other := ch.drag) is not None:
        other.dragged = None
        ch.drag = None
    if (other := ch.dragged) is not None:
        other.drag = None
        ch.dragged = None
    if (other := ch.grappling) is not None:
        other.grap = -1
        other.grappled = None
        ch.grappling = None
        ch.grap = -1
    if (other := ch.grappled) is not None:
        other.grap = -1
        other.grappling = None
        ch.grappled = None
        ch.grap = -1
    if (other := ch.blocked) is not None:
        other.blocks = None
        ch.blocked = None
    if (other := ch.blocks) is not None:
        other.blocked = None
        ch.blocks = None
    if (other := ch.absorbing) is not None:
        other.absorbby = None
        ch.absorbing = None
    if (other := ch.absorbby) is not None:
        other.absorbing = None
        ch.absorbby = None


# What death does to a player, by where they die
_AFTERLIFE, _NORTHRAN, _PAST, _NEWBIE = 0, 1, 2, 3

# The android killer's upgrade points, by how many levels above the dead they are: (more than, points); repairers get
# fewer
_UPGRADES_REPAIR = ((15, 0), (10, 3), (8, 6), (4, 12), (2, 16), (-(10**9), 28))
_UPGRADES = ((15, 0), (10, 5), (6, 12), (4, 18), (2, 28), (-(10**9), 36))

# The shadow dragons, with their dragon balls: (its number, the GameWorld field, the ball's name, the ball's vnum)
_SHADOW_DRAGONS: tuple[tuple[int, str, str, int], ...] = (
    (1, "SHADOW_DRAGON1", "one", 20),
    (2, "SHADOW_DRAGON2", "two", 21),
    (3, "SHADOW_DRAGON3", "three", 22),
    (4, "SHADOW_DRAGON4", "four", 23),
    (5, "SHADOW_DRAGON5", "five", 24),
    (6, "SHADOW_DRAGON6", "six", 25),
    (7, "SHADOW_DRAGON7", "seven", 26),
)


def _kill_rewards(g: GameWorld, ch: Character, killer: Character) -> None:
    """A player's practice and upgrade points for a kill."""
    if not killer.is_npc() and not ch.is_npc():
        send_to_imm(
            g,
            str_format(
                "[PK] {} killed {} at room [{:d}]\r\n",
                killer.display_name(),
                ch.display_name(),
                raw_or_none(killer.in_room),
            ),
        )
    if (killer.race is Race.SAIYAN and rand_number(g, 1, 2) == 2) or killer.race is not Race.SAIYAN:
        if rand_number(g, 1, 6) >= 5 and (
            level_exp(killer, killer.total_level() + 1) - killer.exp > 0 or killer.total_level() == 100
        ):
            psreward = int(killer.aff_abils.wis * 0.35)
            if killer.total_level() > ch.total_level() + 5:
                psreward = int(psreward * 0.2)
            elif killer.total_level() > ch.total_level() + 2:
                psreward = int(psreward * 0.5)
            if killer.race is Race.HUMAN or (
                killer.race is Race.BIO and (killer.genome[(0)] == 1 or killer.genome[(1)] == 1)
            ):
                psreward = int(psreward * 1.25)
            if killer.race is Race.HALFBREED:
                psreward = int(psreward * 0.6)
            if ch.is_npc() and has_flag(ch, MobFlag.HUSK) and killer.practice_points > 50 and ch.race is Race.BIO:
                killer.send("@D[@G+0 @BPS @cCapped at 50 for Absorb@D]@n\r\n")
            else:
                killer.practice_points = killer.practice_points + psreward
                killer.send("@D[@G+{:d} @BPS@D]@n\r\n", psreward)
    if killer.race is Race.ANDROID and not killer.is_npc() and not has_flag(killer, PlayerFlag.ABSORB):
        table = _UPGRADES_REPAIR if has_flag(killer, PlayerFlag.REPAIR) else _UPGRADES
        for above, points in table:
            if killer.total_level() > ch.total_level() + above:
                if points == 0:
                    killer.send("@D[@G+0 @mUpgrade Point @r-WEAK-@D]@n\r\n")
                else:
                    killer.upgrade += points
                    # (the second of each table says "Point")
                    unit = "Point" if (table, points) in ((_UPGRADES_REPAIR, 3), (_UPGRADES, 5)) else "Points"
                    killer.send("@D[@G+{:d} @mUpgrade {}@D]@n\r\n", points, unit)
                break


def raw_kill(g: GameWorld, ch: Character, killer: Character | None) -> None:
    if ch.fighting is not None:
        stop_fighting(g, ch)

    while ch.affected:
        ch.remove_affect(ch.affected[0])

    # To make ordinary commands work in scripts.  welcor
    if ch.position not in (Position.SITTING, Position.SLEEPING, Position.RESTING):
        ch.position = Position.STANDING

    if killer is not None and not killer.is_npc():
        _kill_rewards(g, ch, killer)
        if events.death(ch, killer):
            death_cry(g, ch)
    else:
        death_cry(g, ch)

    update_pos(g, ch)

    if ch.is_npc() and not has_flag(ch, MobFlag.DUMMY):
        shadowed = False
        ch.lose_health_percent(1, 0)
        for n, field_, ball, vnum in _SHADOW_DRAGONS:
            if ch.is_shadow_dragon(n):
                setattr(g, field_, None)
                send_to_room(g, ch.in_room, str_format("@YThe {} star dragon ball falls to the ground!@n\r\n", ball))
                obj_to_room(g, nn(read_object(g, obj_vnum(vnum))), ch.in_room)
                shadowed = True
                break
        _make_corpse(g, ch, killer)
        ch.purge_homing()
        ch.extract()
        if shadowed:
            _shadow_dragons_live(g)
    elif ch.is_npc() and has_flag(ch, MobFlag.DUMMY):
        ch.lose_health_percent(1, 0)
        ch.extract()
    else:
        if (
            not has_flag(ch, AffFlag.SPIRIT) and not has_flag(room_of(g, ch.in_room), RoomFlag.PAST)
            and (nn(ch.in_room) < room_vnum(17900) or nn(ch.in_room) > room_vnum(17999))
        ):  # fmt: skip
            if not has_flag(ch, PlayerFlag.ABSORBED):
                _make_pcorpse(g, ch)
                _loadmap(g, ch)
            else:
                set_flag(ch, PlayerFlag.ABSORBED, False)
        _final_combat_resolve(g, ch)
        if ch.fighting is not None:
            stop_fighting(g, ch)

        for k in g.each_fighting():
            if k.fighting is ch:
                stop_fighting(g, k)

        android_lose = True
        death_type = _AFTERLIFE
        if ch.in_past():
            death_type = _PAST
        elif ch.in_northran():
            death_type = _NORTHRAN
        elif ch.is_newbie():
            death_type = _NEWBIE

        if death_type == _AFTERLIFE:
            ch.ghostify()
            ch.purge_homing()
            if ch.total_level() > 0 and ch.has_group():
                if ch.master is not None:
                    group_bonus(g, ch, 1)
                else:
                    group_bonus(g, ch, 0)
            ch.teleport_to(room_vnum(6000))
        elif death_type == _NORTHRAN:
            ch.restore(False)
            ch.teleport_to(room_vnum(17900))
            android_lose = False
            ch.send("You wake up and realise that you didn't die, how or why are a mystery.\r\n")
        elif death_type == _PAST:
            ch.restore(False)
            ch.teleport_to(room_vnum(1561))
            android_lose = False
            ch.send("You wake up and realise that you died, but only in your mind.\r\n")
        else:
            ch.restore(False)
            ch.teleport_to(ch.sensei.start_room())
            ch.send(
                "\r\n@RYou should beware, when you reach level 9, you will actually die. So you\r\nshould learn to be more careful. Since when you die past that point and\r\nactually reach the afterlife you need to realise that being revived will\r\nnot be very easy. So treat your character's dying with as much care as\r\npossible.@n\r\n"
            )

        if not ch.is_npc():
            if ch.race is Race.ANDROID and not has_flag(ch, PlayerFlag.ABSORB) and android_lose and ch.upgrade > 5:
                loss = ch.upgrade // 5
                ch.upgrade -= loss
                ch.send("@rYou lose @R{}@r upgrade points!@n\r\n", add_commas(loss))
            Crash_delete_crashfile(ch)
            save_char(g, ch)
        ch.wait = g.config_info.ticks.pulse_violence * PASSES_PER_SEC


def die(g: GameWorld, ch: Character, killer: Character | None) -> None:
    # NPCs just die.
    if ch.is_npc():
        raw_kill(g, ch, killer)
        return

    # But there's special handling for players.

    # Clear healing tank usage. How did you die while inside a healing tank though?
    if has_flag(ch, PlayerFlag.HEALT):
        set_flag(ch, PlayerFlag.HEALT, False)

    # First there are a few mechanics which can prevent death. They are checked first.

    # Saiyan Zenkai mechanic: if at 75% lifeforce or higher, 25% chance of triggering Zenkai.
    if ch.race is Race.SAIYAN and not has_flag(ch, AffFlag.SPIRIT) and ch.life >= 0.75 and rand_number(g, 1, 4) == 4:
        set_flag(ch, PlayerFlag.GOOP, True)
        ch.gooptime = 0
        ch.lose_life_force_percent(0.5, 0)
        return

    # majin and bio regen mechanic skips actually dying...
    if (ch.race is Race.MAJIN or ch.race is Race.BIO) and (
        ch.current_life_force() >= ch.maximum_life_force() * 0.75
        or (has_flag(ch, PlayerFlag.SELFD2) and ch.current_life_force() >= ch.maximum_life_force() * 0.5)
    ):
        ch.lose_life_force_percent(2, -1)
        ch.lose_health_percent(1, 1)
        set_flag(ch, PlayerFlag.GOOP, True)
        ch.gooptime = 32
        return

    # for players who used the Immortal Wish.
    if has_flag(ch, PlayerFlag.IMMORTAL):
        act(
            g,
            "@c$n@w disappears right before dying. $n appears to be immortal.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@w disappears right before dying. $n appears to be immortal.@n.",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.lose_health_percent(1, 1)
        ch.lose_ki_percent(1, 1)
        ch.lose_stamina_percent(1, 1)
        ch.remove_empty_affects_setting(AffFlag.POISON)
        if ch.condition(HUNGER) >= 0:
            ch.set_condition(HUNGER, 48)
        if ch.condition(THIRST) >= 0:
            ch.set_condition(THIRST, 48)
        if ch.fighting is not None:
            stop_fighting(g, ch)
        ch.position = Position.SITTING
        ch.teleport_to(ch.sensei.start_room())
        return

    # Removing some consequences that might happen.
    set_flag(ch, PlayerFlag.KILLER, False)
    set_flag(ch, PlayerFlag.THIEF, False)
    set_flag(ch, AffFlag.KNOCKED, False)
    set_flag(ch, AffFlag.SLEEP, False)
    set_flag(ch, AffFlag.PARALYZE, False)

    # those who die in the arena don't actually die. They get returned to the waiting room.
    if ch.in_arena():
        _cleanup_arena_watch(g, ch)
        if killer is not None:
            _cleanup_arena_watch(g, killer)
            send_to_all(
                g,
                str_format(
                    "@R{}@r manages to defeat @R{}@r in the Arena!@n\r\n", killer.display_name(), ch.display_name()
                ),
            )
            _final_combat_resolve(g, killer)
            _final_combat_resolve(g, ch)
            killer.teleport_to(room_vnum(17875))
        else:
            send_to_all(
                g, str_format("@R{}@r dies in the water of the Arena and is disqualified!@n\r\n", ch.display_name())
            )
        ch.leave()
        char_to_room(g, ch, room_vnum(17875))
        ch.lose_health_percent(1, 1)
        look_at_room(g, ch.in_room, ch, 0)
        _final_combat_resolve(g, ch)
        return

    # For code below this, some kind of 'death' is performed. it will leave a corpse.

    if (
        not has_flag(ch, AffFlag.SPIRIT)
        and not has_flag(room_of(g, ch.in_room), RoomFlag.PAST)
        and ch.total_level() > 8
    ):
        if room_vnum(2002) <= nn(ch.in_room) <= room_vnum(2011):
            ch.deathtime = game_now(g)
        elif has_flag(room_of(g, ch.in_room), RoomFlag.AL) or has_flag(room_of(g, ch.in_room), RoomFlag.HELL):
            ch.send("Your soul is saved from destruction by King Yemma. Why? Who knows.\r\n")
        elif killer is not None and killer.is_npc():
            ch.deathtime = game_now(g) + 7200
            ch.dcount += 1
        elif killer is not None and not killer.is_npc():
            ch.deathtime = game_now(g) + 345600
            set_flag(ch, PlayerFlag.PDEATH, True)
            ch.dcount += 1
        else:
            ch.deathtime = game_now(g) + 7200
            ch.dcount += 1
        if ch.condition(HUNGER) >= 0:
            ch.set_condition(HUNGER, 48)
        if ch.condition(THIRST) >= 0:
            ch.set_condition(THIRST, 48)

    raw_kill(g, ch, killer)


def _perform_group_gain(g: GameWorld, ch: Character, base: int, victim: Character) -> None:
    if ch.in_arena():
        return
    leader = ch.master or ch

    share = min(2000000, base * ch.total_level())
    if not ch.is_npc():
        mine, theirs = ch.effective_maximum_power_level(), victim.effective_maximum_power_level()
        if ch.total_level() >= 100 and mine * 0.025 >= theirs:
            share = int(share * 0.05)
        elif mine * 0.025 >= theirs:
            share = 1
        elif mine * 0.05 >= theirs:
            share = int(share * 0.05)
        elif mine * 0.1 >= theirs:
            share = int(share * 0.1)
        elif mine * 0.15 >= theirs:
            share = int(share * 0.15)
        elif mine * 0.25 >= theirs:
            share = int(share * 0.25)
        elif mine * 0.5 >= theirs:
            share = int(share * 0.5)
        elif mine * 0.9 >= theirs:
            share = int(share * 0.65)
        elif mine >= theirs:
            share = int(share * 0.7)
    if victim.lasthit != 0 and victim.lasthit != ch.idnum:
        checkit = False
        for fol in ch.followers:
            if has_flag(fol, AffFlag.GROUP) and victim.lasthit == fol.idnum:
                checkit = True
        master = ch.master
        if not checkit and master is not None and master.idnum == victim.lasthit:
            checkit = True
        if not checkit and master is not None:
            for foll in master.followers:
                if foll is not ch:
                    if has_flag(foll, AffFlag.GROUP) and victim.lasthit == foll.idnum:
                        checkit = True
        if not checkit:
            ch.send("@RYou didn't do most of the work for this kill.@n\r\n")
            share = 1
    if victim.is_npc() and has_flag(victim, MobFlag.HUSK):
        share = share // 10
    if ch.bonuses[BONUS_PRODIGY] > 0:
        share = int(share + share * 0.25)
    if ch.race is Race.SAIYAN:
        share = int(share + share * 0.50)
    if ch.race is Race.HALFBREED:
        share = int(share + share * 0.40)
    if ch.race is Race.ICER:
        share = int(share - share * 0.20)
    if ch.bonuses[BONUS_LOYAL] > 0 and ch.master is not None:
        share = int(share + share * 0.2)
    if ch.master is not None and ch.master is not ch:
        share = int(share + share * 0.15)
    if has_flag(victim, MobFlag.KNOWKAIO):
        share = int(share + share * 0.25)
    ch.combatexpertise += 1
    if (ch.combatexpertise + 1) // 20 > share * 0.16:
        share = int(share + share * 0.16)
    else:
        share = int(share + (share * 0.02) * ((ch.combatexpertise + 1) // 20))
    bonus = group_bonus(g, ch, 2)
    if bonus == 2:
        ch.send("You receive a bonus from your group's leader! @D[@G+2 PS!@D]@n\r\n")
        ch.practice_points = ch.practice_points + 2
    elif group_bonus(g, ch, 2) == 3:
        ch.send("You receive a bonus from your group's leader! @D[@G+5{} Exp!@D]@n\r\n", "%")
        share = int(share + share * 0.05)
    elif group_bonus(g, ch, 2) == 5:
        ch.gain_ki_percent(0.04, True)
        ch.send("You receive a bonus from your group's leader! @D[@G4{} Ki Regenerated!@D]@n\r\n", "%")
    elif group_bonus(g, ch, 2) == 6:
        ch.gain_ki_percent(0.02, True)
        ch.gain_stamina_percent(0.02, True)
        ch.gain_health_percent(0.02, True)
        ch.send("You receive a bonus from your group's leader! @D[@G2{} PL/ST/Ki Regenerated!@D]@n\r\n", "%")
    elif group_bonus(g, ch, 2) == 7:
        if ch.race is Race.ANDROID:
            if has_flag(leader, PlayerFlag.ABSORB):
                ch.gain_ki_percent(0.02, True)
                ch.gain_stamina_percent(0.02, True)
                ch.send("You receive a bonus from your group's leader! @D[@G2{} PL/ST/Ki Recovered!@D]@n\r\n", "%")
            elif has_flag(leader, PlayerFlag.REPAIR):
                ch.gain_health_percent(0.02, True)
                ch.send("You receive a bonus from your group's leader! @D[@G5{} PL Repaired@D]@n\r\n", "%")
            elif has_flag(leader, PlayerFlag.SENSEM) and not has_flag(ch, PlayerFlag.ABSORB):
                ch.upgrade += 5
                ch.send("You receive a bonus from your group's leader! @D[@G+5 @mUpgrade Points@D]@n\r\n")
        else:
            ch.gain_health_percent(0.01, True)
            ch.gain_ki_percent(0.01, True)
            ch.gain_stamina_percent(0.01, True)
    elif group_bonus(g, ch, 2) == 11:
        ch.gain_stamina_percent(0.04, True)
        ch.send("You receive a bonus from your group's leader! @D[@G4{} ST Regenerated!@D]@n\r\n", "%")
    elif group_bonus(g, ch, 2) == 13:
        if leader.starphase == 1:
            share = int(share + share * 0.05)
            ch.send("You receive a bonus from your group's leader! @D[@G+5{} Exp!@D]@n\r\n", "%")
        elif leader.starphase == 2:
            share = int(share + share * 0.1)
            ch.send("You receive a bonus from your group's leader! @D[@G+10{} Exp!@D]@n\r\n", "%")
    share = ch.gear_experience(share)
    if share > 1:
        ch.send("You receive your share of experience -- {} points.\r\n", add_commas(share))
    else:
        ch.send("You receive your share of experience -- one measly little point!\r\n")

    gain_exp(g, ch, share)


def group_gain(g: GameWorld, ch: Character, victim: Character) -> None:
    k = ch.master or ch

    if has_flag(k, AffFlag.GROUP) and k.in_room == ch.in_room:
        tot_levels = k.total_level()
        tot_members = 1
    else:
        tot_levels = 0
        tot_members = 0

    for fol in k.followers:
        if has_flag(fol, AffFlag.GROUP) and fol.in_room == ch.in_room:
            if not fol.is_weighted() or fol.effective_maximum_power_level() >= ch.effective_maximum_power_level() * 0.5:
                tot_levels += fol.total_level()
                tot_members += 1

    if tot_members == 1 or ch.in_arena():
        solo_gain(g, ch, victim)
        return

    # round up to the next highest tot_members
    tot_gain = victim.exp + tot_members - 1

    # prevent illegal xp creation when killing players
    if not victim.is_npc():
        tot_gain = min(g.config_info.play.max_exp_loss * 2, tot_gain)

    if tot_levels >= 1:
        base = max(1, tot_gain // tot_levels)
        perc = 20 * tot_members
        if perc >= 80:
            perc = 60
        base += base // 100 * perc
    else:
        base = 0

    _perform_group_gain(g, k, base, victim)

    for foll in k.followers:
        if has_flag(foll, AffFlag.GROUP) and foll.in_room == ch.in_room:
            _perform_group_gain(g, foll, base, victim)


def solo_gain(g: GameWorld, ch: Character, victim: Character) -> None:
    if ch.is_npc():
        original = ch.original
        if original is not None:
            ch = original

    exp = min(2000000, victim.exp)

    # Calculate level-difference penalty
    if not ch.is_npc():
        mine, theirs = ch.effective_maximum_power_level(), victim.effective_maximum_power_level()
        if ch.total_level() >= 100 and mine * 0.025 >= theirs:
            exp = int(exp * 0.04)
        elif mine * 0.025 >= theirs:
            exp = 1
        elif mine * 0.05 >= theirs:
            exp = int(exp * 0.05)
        elif mine * 0.1 >= theirs:
            exp = int(exp * 0.1)
        elif mine * 0.15 >= theirs:
            exp = int(exp * 0.15)
        elif mine * 0.25 >= theirs:
            exp = int(exp * 0.25)
        elif mine * 0.5 >= theirs:
            exp = int(exp * 0.5)
    if victim.lasthit != 0 and victim.lasthit != ch.idnum:
        ch.send("@RYou didn't do most of the work for this victory.@n\r\n")
        exp = 1
    if victim.is_npc() and has_flag(victim, MobFlag.HUSK):
        exp = exp // 10
    if ch.bonuses[BONUS_PRODIGY] > 0:
        exp = int(exp + exp * 0.25)
    if ch.race is Race.SAIYAN:
        exp = int(exp + exp * 0.50)
    if ch.race is Race.HALFBREED:
        exp = int(exp + exp * 0.40)
    if ch.race is Race.ICER:
        exp = int(exp - exp * 0.20)
    if has_flag(victim, MobFlag.KNOWKAIO):
        exp = int(exp + exp * 0.25)
    exp = ch.gear_experience(exp)
    exp = max(exp, 1)

    if exp > 1:
        ch.send("You receive {} experience points.\r\n", add_commas(exp))
    else:
        ch.send("You receive one lousy experience point. That fight was hardly worth it...\r\n")
    if not ch.is_npc():
        gain_exp(g, ch, exp)
    if victim.is_npc():
        gain_exp(g, victim, -exp)
    if not victim.is_npc():
        exp = exp // 5
        gain_exp(g, victim, -exp)
