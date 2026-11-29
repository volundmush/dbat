"""Fighting, as libs/dbat/src/systems/fight.cpp: starting and stopping fights, the violence round (fight_stack()) and
what mobs do in it, dying (die(), raw_kill(), the corpses) and the gains of a kill. What hurts (hurt()) and the
fighter's balance are combat.cpp's (systems/combat.py)."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import (
    BONUS_DIEHARD,
    BONUS_LOYAL,
    BONUS_PRODIGY,
    BONUS_UNFOCUSED,
    CLASS_ANDSIX,
    CLASS_BARDOCK,
    CLASS_DABURA,
    CLASS_FRIEZA,
    CLASS_GINYU,
    CLASS_JINTO,
    CLASS_KABITO,
    CLASS_KRANE,
    CLASS_KURZAK,
    CLASS_NAIL,
    CLASS_NPC_COMMONER,
    CLASS_PICCOLO,
    CLASS_ROSHI,
    CLASS_SHADOWDANCER,
    CLASS_TAPION,
    CLASS_TSUNA,
    CON_PLAYING,
    DTYPE_HALF,
    DTYPE_HEAD,
    DTYPE_PULP,
    DTYPE_VAPOR,
    HUNGER,
    ITEM_CONTAINER,
    ITEM_OTHER,
    NUM_OF_DIRS,
    NUM_WEARS,
    PASSES_PER_SEC,
    POS_DEAD,
    POS_FIGHTING,
    POS_INCAP,
    POS_MORTALLYW,
    POS_RESTING,
    POS_SITTING,
    POS_SLEEPING,
    POS_STANDING,
    POS_STUNNED,
    PREFERENCE_H2H,
    PREFERENCE_KI,
    SKILL_BARRIER,
    SKILL_CONCENTRATION,
    SKILL_DISGUISE,
    SKILL_SPIRAL,
    SKILL_SURVIVAL,
    SPELL_INVISIBLE,
    THIRST,
    VAL_CONTAINER_CAPACITY,
    VAL_CONTAINER_CORPSE,
    VAL_CONTAINER_OWNER,
    VAL_CORPSE_HEAD,
    VAL_CORPSE_LARM,
    VAL_CORPSE_LLEG,
    VAL_CORPSE_RARM,
    VAL_CORPSE_RLEG,
    WEAR_WIELD1,
    act_to,
    aff_flag,
    extra_flag,
    mob_flag,
    player_flag,
    pref_flag,
    room_flag,
    wear_flag,
)
from dbat.entities.accessors import (
    char_affects,
    char_get_absorbby,
    char_get_absorbing,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_aff_abils_wis,
    char_get_alias,
    char_get_blocked,
    char_get_blocks,
    char_get_bonuses,
    char_get_conditions,
    char_get_drag,
    char_get_dragged,
    char_get_equipment,
    char_get_exp,
    char_get_fighting,
    char_get_genome,
    char_get_grappled,
    char_get_grappling,
    char_get_idnum,
    char_get_in_room,
    char_get_limb_condition,
    char_get_master,
    char_get_original,
    char_get_practice_points,
    char_get_preference,
    char_get_sits,
    char_get_wimp_level,
    char_set_absorbby,
    char_set_absorbing,
    char_set_blocked,
    char_set_blocks,
    char_set_conditions,
    char_set_drag,
    char_set_dragged,
    char_set_fighting,
    char_set_grappled,
    char_set_grappling,
    char_set_limb_condition,
    char_set_practice_points,
    char_set_sits,
    getCurLFPercent,
    obj_set_cost_per_day,
    obj_set_description,
    obj_set_in_room,
    obj_set_item_number,
    obj_set_name,
    obj_set_short_description,
    obj_set_sitting,
    obj_set_type_flag,
    obj_set_value,
    obj_set_weight,
)
from dbat.entities.character_utils import (
    block_calc,
    char_aff_flagged,
    char_aff_set,
    char_can_go,
    char_get_carried_by,
    char_get_carrying,
    char_get_level,
    char_get_mob_vnum,
    char_get_name,
    char_get_pc_weight,
    char_get_skill,
    char_in_arena,
    char_is_affected,
    char_is_android,
    char_is_andsix,
    char_is_animal,
    char_is_bardock,
    char_is_bio,
    char_is_dabura,
    char_is_dragon,
    char_is_frieza,
    char_is_halfbreed,
    char_is_human,
    char_is_humanoid,
    char_is_icer,
    char_is_jinto,
    char_is_kabito,
    char_is_kai,
    char_is_kanassan,
    char_is_konatsu,
    char_is_krane,
    char_is_kurzak,
    char_is_majin,
    char_is_mutant,
    char_is_nail,
    char_is_namek,
    char_is_nonptrans,
    char_is_npc,
    char_is_piccolo,
    char_is_roshi,
    char_is_saiyan,
    char_is_serpent,
    char_is_shadow_dragon1,
    char_is_shadow_dragon2,
    char_is_shadow_dragon3,
    char_is_shadow_dragon4,
    char_is_shadow_dragon5,
    char_is_shadow_dragon6,
    char_is_shadow_dragon7,
    char_is_tapion,
    char_is_transformed,
    char_is_tsuna,
    char_is_weighted,
    char_mob_flagged,
    char_mob_set,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    char_prf_set,
    char_true_race_name,
    cureStatusKnockedOut,
    decCurHealthPercent,
    decCurKI,
    decCurKIPercent,
    decCurLF,
    decCurLFPercent,
    decCurST,
    decCurSTPercent,
    dispel_ash,
    gear_exp,
    getCurHealthPercent,
    getCurKI,
    getCurLF,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxCarryWeight,
    getMaxKI,
    getMaxLF,
    getMaxST,
    ghostify,
    has_group,
    improve_skill,
    in_northran,
    in_past,
    incCurHealth,
    incCurHealthPercent,
    incCurKI,
    incCurKIPercent,
    incCurLFPercent,
    incCurST,
    incCurSTPercent,
    is_newbie,
    null_affect,
    purge_homing,
    restore,
    restoreHealth,
    sec_roll_check,
    send_to_char,
    send_to_imm,
    sensei_start_room,
    teleport_to,
)
from dbat.entities.game_world import game_now
from dbat.entities.iterate import (
    char_followers,
    char_inventory,
    each_char,
    each_desc,
    each_fighting,
    first_obj,
    obj_contents,
    room_contents,
)
from dbat.entities.object_utils import create_money, obj_extra_set, obj_wear_set
from dbat.entities.objects import add_unique_id, create_obj, obj_get_vnum, read_object
from dbat.entities.relocate import (
    char_from_room,
    char_to_room,
    obj_from_char,
    obj_to_char,
    obj_to_obj,
    obj_to_room,
    object_list_new_owner,
    unequip_char,
)
from dbat.entities.room_utils import room_flagged, room_get_dir_option
from dbat.net.messages import act_target
from dbat.structs import GameWorld, attack_hit_type, char_data, flag_set, mob_vnum, obj_data, obj_vnum, room_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.races import get_size, race_current_trans_tier
from dbat.util.cint import cdiv, int32, int64, nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import raw_or_none
lazy from dbat.commands.act_movement import carry_drop
lazy from dbat.commands.command import acmd
lazy from dbat.commands.informative.look import look_at_room
lazy from dbat.commands.misc.techniques import handle_multi_merge
lazy from dbat.db.etc.time_file import save_mud_time
lazy from dbat.db.objsave import Crash_delete_crashfile, Crash_rentsave
lazy from dbat.db.players.pfile import save_char
lazy from dbat.dg.dg_triggers import death_mtrigger, fight_mtrigger, remove_otrigger
lazy from dbat.entities.affect import affect_remove
lazy from dbat.entities.extract import extract_char, extract_obj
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


def update_pos(g: GameWorld, victim: char_data) -> None:
    """victim's position as their PL has it: standing, stunned, incapacitated, mortally wounded or dead."""
    if char_aff_flagged(victim, aff_flag.knocked):
        return
    if getCurPL(g, victim) > 0 and victim.position > POS_STUNNED:
        return
    if victim.position == POS_SITTING and char_get_fighting(g, victim) is not None:
        return
    if getCurPL(g, victim) > 0:
        victim.position = POS_STANDING
    elif getCurPL(g, victim) <= -11:
        victim.position = POS_DEAD
    elif getCurPL(g, victim) <= -6:
        victim.position = POS_MORTALLYW
    elif getCurPL(g, victim) <= -3:
        victim.position = POS_INCAP
    else:
        victim.position = POS_STUNNED


def appear(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.affect import affect_from_char, affected_by_spell
    from dbat.entities.character_utils import char_aff_set
    from dbat.net.messages import act

    if affected_by_spell(ch, SPELL_INVISIBLE):
        affect_from_char(g, ch, SPELL_INVISIBLE)

    if char_aff_flagged(ch, aff_flag.invisible):
        char_aff_set(ch, aff_flag.invisible, False)

    if char_aff_flagged(ch, aff_flag.hide):
        char_aff_set(ch, aff_flag.hide, False)

    act(g, "$n slowly fades into existence.", False, ch, None, None, act_target(act_to.room))


def _check_killer(ch: char_data, vict: char_data) -> None:
    """Does nothing: what it once did (flag a player killer) is gone, and only its early returns are left."""
    return


def set_fighting(g: GameWorld, ch: char_data, vict: char_data) -> None:
    """start one char fighting another (yes, it is horrible, I know... )"""
    if ch is vict:
        return

    if char_get_fighting(g, ch) is not None:  # they carry on with whoever they were already fighting
        return

    g.combat_list.add(ch.id, ch)

    char_set_fighting(ch, vict)

    # (sitting and sleeping stay as they are: the C++ sets each to itself)

    if not g.config_info.play.pk_allowed:
        _check_killer(ch, vict)


def stop_fighting(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.character_utils import char_aff_set, char_is_npc

    if char_is_npc(ch):
        ch.combo = -1
        ch.combhits = 0
    g.combat_list.remove(ch.id, ch)
    ch.fighting_uid = 0
    if char_aff_flagged(ch, aff_flag.position):
        char_aff_set(ch, aff_flag.position, False)
    update_pos(g, ch)


# The senseis whose group bonus each number is (2 up), as group_bonus() of type 2 tells them
_SENSEI_BONUSES: tuple[Callable[[char_data], bool], ...] = (
    char_is_roshi, char_is_krane, char_is_bardock, char_is_nail, char_is_kabito, char_is_andsix, char_is_tapion,
    char_is_frieza, char_is_tsuna, char_is_piccolo, char_is_kurzak, char_is_jinto, char_is_dabura,
)  # fmt: skip


def _sensei_bonus(ch: char_data) -> int:
    return next((n for n, is_ in enumerate(_SENSEI_BONUSES, 2) if is_(ch)), 0)


def group_bonus(g: GameWorld, ch: char_data, type_: int) -> int:
    """What being in a group gives ch: type 0 or 1, a follower's life force swelling at a comrade's death; type 2, the
    number of the leader's sensei's bonus (1 for none, 0 out of a group)."""
    from dbat.entities.iterate import char_followers

    if not char_aff_flagged(ch, aff_flag.group):
        return 0

    if ch.followers:
        for fol in char_followers(g, ch):
            if not char_aff_flagged(fol, aff_flag.group):
                continue
            if type_ in (0, 1):
                incCurLFPercent(g, fol, 0.25 if type_ == 0 else 0.4, True)
                send_to_char(g, fol, "@CIncensed by the death of your comrade your life force swells!@n")
                return 1
            if type_ == 2:
                bonus = _sensei_bonus(ch)
                if bonus:
                    return bonus
            return 0
        return 0
    master = char_get_master(g, ch)
    if master is not None:
        if not char_aff_flagged(master, aff_flag.group):
            return 0
        if type_ == 0:
            group_bonus(g, master, 0)
        elif type_ == 2:
            bonus = _sensei_bonus(master)
            if bonus:
                return bonus
        return 1
    return 0


def death_cry(g: GameWorld, ch: char_data) -> None:
    """The rooms around ch hear them die."""
    from dbat.net.messages import send_to_room

    for door in range(NUM_OF_DIRS):
        if char_can_go(g, ch, door):
            send_to_room(
                g,
                nn(room_get_dir_option(g, ch.in_room, door)).to_room,
                "Your blood freezes as you hear someone's death cry.\r\n",
            )


def remove_limb(g: GameWorld, vict: char_data, num: int) -> None:
    """A body part of vict's (0 head, 1-4 arms and legs, 5 and 6 tails) left lying in their room."""
    body_part = create_obj(g)
    obj_set_item_number(body_part, None)
    obj_set_in_room(body_part, None)
    match num:
        case 0:
            part = str_format("@C{}@w's bloody head@n", char_get_name(vict))
            buf = str_format("{} bloody head", char_get_name(vict))
        case 1:
            part = str_format("@w{} right arm@n", char_true_race_name(vict))
            buf = "right arm"
            if char_plr_flagged(vict, player_flag.crarm):
                char_plr_set(vict, player_flag.crarm, False)
        case 2:
            part = str_format("@w{} left arm@n", char_true_race_name(vict))
            buf = "left arm"
            if char_plr_flagged(vict, player_flag.clarm):
                char_plr_set(vict, player_flag.clarm, False)
        case 3:
            part = str_format("@w{} right leg@n", char_true_race_name(vict))
            buf = "right leg"
            if char_plr_flagged(vict, player_flag.crleg):
                char_plr_set(vict, player_flag.crleg, False)
        case 4:
            part = str_format("@w{} left leg@n", char_true_race_name(vict))
            buf = "left leg"
            if char_plr_flagged(vict, player_flag.clleg):
                char_plr_set(vict, player_flag.clleg, False)
        case 5 | 6:
            part = str_format("@wA {} tail@n", char_true_race_name(vict))
            buf = "tail"
        case _:
            part = str_format("@w{} body part@n", char_true_race_name(vict))
            buf = "body part"
    obj_set_name(body_part, buf)
    buf2 = str_format("@wA {} is lying here@n", part) if num > 0 else str_format("{}@w is lying here@n", part)
    obj_set_description(body_part, buf2)
    obj_set_short_description(body_part, part)
    obj_set_type_flag(body_part, ITEM_OTHER)
    obj_wear_set(body_part, wear_flag.take, True)
    obj_extra_set(body_part, extra_flag.unique_save, True)
    obj_set_value(body_part, 0, 0)
    obj_set_value(body_part, 1, 0)
    obj_set_value(body_part, 2, 0)
    obj_set_value(body_part, 3, 0)
    obj_set_value(body_part, 4, 1)
    obj_set_value(body_part, 5, 1)
    obj_set_weight(body_part, rand_number(g, 4, 10))
    obj_set_cost_per_day(body_part, 0)
    add_unique_id(g, body_part)
    obj_to_room(g, body_part, char_get_in_room(vict))


def _do(name: str, g: GameWorld, ch: char_data, argument: str) -> None:
    """A command, as the C++ calls one: do_x(g, ch, argument, 0, 0)."""
    acmd(name)(g, ch, argument, 0, 0)


# The limbs mutant_limb_regen() mends: the bones' message, and whether its own name is in the regrowing one (only the
# right arm's: the others print the right arm's, quirk)
_LIMB_NAMES = ("right arm", "left arm", "right leg", "left leg")


def mutant_limb_regen(g: GameWorld, ch: char_data) -> None:
    for i, name in enumerate(_LIMB_NAMES):
        if 0 < char_get_limb_condition(ch, i) < 50:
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
            char_set_limb_condition(ch, i, 100)
        elif char_get_limb_condition(ch, i) <= 0:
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
            char_set_limb_condition(ch, i, 100)


def _pick_n_throw(g: GameWorld, ch: char_data, buf: str) -> bool:
    if rand_number(g, 1, 20) < 18:
        return False

    for cont in room_contents(g, ch.in_room):
        if cont.weight <= getMaxCarryWeight(g, ch) + ch.carry_weight:
            buf2 = str_format("{}", cont.name)
            _do("do_get", g, ch, buf2)
            buf3 = str_format("{} {}", buf2, buf)
            _do("do_throw", g, ch, buf3)
            return True

    return False


# The special attack a mob of each sensei makes when fully charged, by how special the moment is: (at least, command,
# argument; None for the target's name)
_CLASS_SPECIALS: dict[int, tuple[tuple[int, str, str | None], ...]] = {
    CLASS_ROSHI: (
        (100, "do_kakusanha", None),
        (80, "do_kienzan", None),
        (70, "do_kamehameha", None),
        (50, "do_barrier", "40"),
        (-1, "do_barrier", "25"),
    ),
    CLASS_FRIEZA: (
        (100, "do_deathball", None),
        (80, "do_kienzan", None),
        (70, "do_deathbeam", None),
        (50, "do_barrier", "40"),
        (-1, "do_barrier", "25"),
    ),
    CLASS_KRANE: (
        (100, "do_tribeam", None),
        (80, "do_hass", ""),
        (70, "do_dodonpa", None),
        (50, "do_barrier", "40"),
        (-1, "do_barrier", "25"),
    ),
    CLASS_PICCOLO: (
        (100, "do_scatter", None),
        (80, "do_sbc", None),
        (70, "do_masenko", None),
        (60, "do_balefire", None),
        (50, "do_barrier", "40"),
        (-1, "do_barrier", "25"),
    ),
    CLASS_BARDOCK: (
        (100, "do_final", None),
        (80, "do_bigbang", None),
        (70, "do_galikgun", None),
        (50, "do_barrier", "40"),
        (-1, "do_barrier", "25"),
    ),
    CLASS_ANDSIX: (
        (100, "do_hellflash", None),
        (80, "do_kousengan", None),
        (70, "do_dualbeam", None),
        (50, "do_barrier", "40"),
        (-1, "do_barrier", "25"),
    ),
    CLASS_NAIL: (
        (100, "do_regenerate", "50"),
        (80, "do_heal", "self"),
        (70, "do_masenko", None),
        (-1, "do_zanzoken", ""),
    ),
    CLASS_KURZAK: (
        (100, "do_ensnare", None),
        (80, "do_seishou", None),
        (70, "do_renzo", None),
        (50, "do_barrier", "40"),
        (-1, "do_barrier", "25"),
    ),
    CLASS_JINTO: ((100, "do_nova", None), (80, "do_breaker", None), (70, "do_trip", None), (-1, "do_zanzoken", "40")),
    CLASS_TSUNA: ((100, "do_koteiru", None), (80, "do_razor", None), (70, "do_spike", None), (-1, "do_barrier", "20")),
    CLASS_TAPION: (
        (100, "do_pslash", None),
        (80, "do_ddslash", None),
        (70, "do_tslash", None),
        (-1, "do_zanzoken", "40"),
    ),
    CLASS_KABITO: (
        (100, "do_pbarrage", None),
        (80, "do_psyblast", None),
        (70, "do_heal", None),
        (-1, "do_zanzoken", "40"),
    ),
    CLASS_DABURA: (
        (100, "do_hellspear", None),
        (80, "do_honoo", None),
        (70, "do_fireshield", None),
        (-1, "do_zanzoken", "40"),
    ),
    CLASS_GINYU: (
        (100, "do_spiral", None),
        (80, "do_crusher", None),
        (70, "do_eraser", None),
        (-1, "do_zanzoken", "40"),
    ),
}


def _charged_attack(g: GameWorld, ch: char_data, buf: str, cmd: str) -> None:
    """A fully charged mob lets go of what it charged: cmd at the target."""
    if ch.mobcharge == 7:
        ch.mobcharge = 0
        _do(cmd, g, ch, buf)


def _mob_attack(g: GameWorld, ch: char_data, buf: str) -> None:
    power = rand_number(g, 1, 5)
    bonus = int(char_get_level(ch) * 0.1)
    special = 0

    power += bonus

    if rand_number(g, 1, 4) == 4:
        power += 10

    if power > 20:
        power = 20

    if ch.chclass == CLASS_NPC_COMMONER:
        special = 0

    dragonpass = True

    if char_is_dragon(ch):
        if char_get_mob_vnum(g, ch) in tuple(mob_vnum(v) for v in range(81, 88)):
            dragonpass = True
            special = rand_number(g, 40, 100)
        else:
            dragonpass = False

    if (
        axion_dice(g, -10) > 90 and getCurHealthPercent(g, ch) <= 0.5 and not char_mob_flagged(ch, mob_flag.powerup)
        and char_get_mob_vnum(g, ch) != mob_vnum(25)
        and not (char_is_android(ch) or char_is_animal(ch) or ch.chclass == CLASS_NPC_COMMONER)
    ):  # fmt: skip
        _do("do_powerup", g, ch, "")
        return

    if getCurKI(g, ch) >= getMaxKI(g, ch) * 0.05 and char_is_humanoid(ch) and (not char_is_dragon(ch) or dragonpass):
        if ch.mobcharge <= 0 and rand_number(g, 1, 10) >= 8:
            act(g, "@wAn aura flares up around @R$n@w!@n", True, ch, None, None, act_target(act_to.room))
            ch.mobcharge += 1
            if char_get_level(ch) > 80:
                ch.mobcharge += 1
        elif ch.mobcharge <= 5:
            act(g, "@wThe aura burns brighter around @R$n@w!@n", True, ch, None, None, act_target(act_to.room))
            ch.mobcharge += 1
            if char_get_level(ch) > 80:
                ch.mobcharge += 1
        elif ch.mobcharge == 6:
            act(g, "@wThe aura around @R$n@w flashes!@n", True, ch, None, None, act_target(act_to.room))
            ch.mobcharge += 1
            special = 100

    if char_is_humanoid(ch) and dragonpass:  # Is a humanoid mob
        if char_aff_flagged(ch, aff_flag.paralyze):
            return
        if char_aff_flagged(ch, aff_flag.ensnared):
            return
        elif special < 100:  # Normal physical attack
            if ch.chclass == CLASS_SHADOWDANCER and rand_number(g, 1, 3) == 3:
                _do("do_throw", g, ch, str_format("ass {}", buf))
            elif (
                char_is_android(ch)
                and char_mob_flagged(ch, mob_flag.repair)
                and getCurPL(g, ch) <= getEffMaxPL(g, ch) * 0.5
                and rand_number(g, 1, 20) >= 16
            ):
                _do("do_srepair", g, ch, "")
            elif char_is_android(ch) and char_mob_flagged(ch, mob_flag.absorb) and rand_number(g, 1, 20) >= 19:
                _do("do_absorb", g, ch, "")  # (the C++ passes its empty buf2)
            elif (
                (char_is_bio(ch) or char_is_majin(ch))
                and getCurPL(g, ch) <= getEffMaxPL(g, ch) * 0.5
                and rand_number(g, 1, 20) >= 17
            ) or (char_is_namek(ch) and getCurPL(g, ch) <= getEffMaxPL(g, ch) * 0.5 and rand_number(g, 1, 20) == 20):
                _do("do_regenerate", g, ch, "25")
            elif _pick_n_throw(g, ch, buf):
                pass  # This determines if they throw and also handles it
            elif char_mob_flagged(ch, mob_flag.knowkaio) and rand_number(g, 1, 50) >= 46:
                if rand_number(g, 1, 10) == 10:
                    _do("do_kaioken", g, ch, "20")
                elif rand_number(g, 1, 10) >= 8:
                    _do("do_kaioken", g, ch, "10")
                else:
                    _do("do_kaioken", g, ch, "5")
            elif power <= 5:
                if char_get_equipment(ch, WEAR_WIELD1) is not None:
                    _do("do_attack", g, ch, buf)
                elif rand_number(g, 1, 5) == 5:
                    _do("do_kick", g, ch, buf)
                elif rand_number(g, 1, 10) == 10:
                    _do("do_elbow", g, ch, buf)
                else:
                    _do("do_punch", g, ch, buf)
            elif power <= 8:
                if char_get_equipment(ch, WEAR_WIELD1) is not None:
                    _do("do_attack", g, ch, buf)
                elif rand_number(g, 1, 5) == 5:
                    _do("do_punch", g, ch, buf)
                elif rand_number(g, 1, 10) == 10:
                    _do("do_knee", g, ch, buf)
                else:
                    _do("do_kick", g, ch, buf)
            elif power <= 10:
                if rand_number(g, 1, 5) == 5:
                    _do("do_knee", g, ch, buf)
                elif rand_number(g, 1, 10) == 10:
                    _do("do_uppercut", g, ch, buf)
                else:
                    _do("do_elbow", g, ch, buf)
            elif power <= 12:
                if rand_number(g, 1, 5) == 5:
                    _do("do_elbow", g, ch, buf)
                elif rand_number(g, 1, 10) == 10:
                    _do("do_roundhouse", g, ch, buf)
                elif rand_number(g, 1, 8) == 8:
                    _do("do_trip", g, ch, buf)
                else:
                    _do("do_knee", g, ch, buf)
            elif power <= 14:
                if (char_is_bardock(ch) or char_is_kurzak(ch)) and rand_number(g, 1, 2) == 2:
                    _do("do_head", g, ch, buf)
                elif (char_is_icer(ch) or char_is_bio(ch)) and rand_number(g, 1, 2) == 2:
                    _do("do_tailwhip", g, ch, buf)
                elif rand_number(g, 1, 8) == 8:
                    _do("do_trip", g, ch, buf)
                else:
                    _do("do_uppercut", g, ch, buf)
            elif power <= 16:
                if (char_is_bardock(ch) or char_is_kurzak(ch)) and rand_number(g, 1, 2) == 2:
                    _do("do_head", g, ch, buf)
                elif (char_is_icer(ch) or char_is_bio(ch)) and rand_number(g, 1, 2) == 2:
                    _do("do_tailwhip", g, ch, buf)
                elif rand_number(g, 1, 8) >= 7:
                    _do("do_trip", g, ch, buf)
                else:
                    _do("do_roundhouse", g, ch, buf)
            elif power <= 18:
                _do("do_slam", g, ch, buf)
            else:
                _do("do_heeldrop", g, ch, buf)
        else:
            g.mob_specials_used += 1
            if power <= 4:
                if special > 80:
                    _do("do_zanzoken", g, ch, buf)
                _charged_attack(g, ch, buf, "do_kiball")
            elif power <= 8:
                if special > 80:
                    _do("do_zanzoken", g, ch, buf)
                _charged_attack(g, ch, buf, "do_kiblast")
            elif power <= 11:
                if special > 80:
                    _do("do_zanzoken", g, ch, buf)
                if char_is_dragon(ch) and rand_number(g, 1, 4) == 4:
                    _do("do_breath", g, ch, buf)
                else:
                    _charged_attack(g, ch, buf, "do_beam")
            elif power <= 14:
                if special > 80:
                    _do("do_zanzoken", g, ch, buf)
                if char_is_dragon(ch) and rand_number(g, 1, 4) == 4:
                    _do("do_breath", g, ch, buf)
                else:
                    _charged_attack(g, ch, buf, "do_renzo")
            elif power <= 16:
                if char_is_dragon(ch) and rand_number(g, 1, 4) == 4:
                    _do("do_breath", g, ch, buf)
                else:
                    _charged_attack(g, ch, buf, "do_tsuihidan")
            elif power <= 18:
                if char_is_dragon(ch) and rand_number(g, 1, 4) == 4:
                    _do("do_breath", g, ch, buf)
                else:
                    _charged_attack(g, ch, buf, "do_shogekiha")
            else:
                if char_is_dragon(ch):
                    _do("do_breath", g, ch, buf)
                if ch.mobcharge == 7:
                    ch.mobcharge = 0
                    for least, cmd, arg in _CLASS_SPECIALS.get(ch.chclass, ()):
                        if special >= least:
                            _do(cmd, g, ch, buf if arg is None else arg)
                            break
    else:  # Is not a humanoid mob
        if char_is_serpent(ch) and rand_number(g, 1, 5) == 5:
            _do("do_strike", g, ch, buf)
        elif char_is_dragon(ch) and rand_number(g, 1, 12) >= 10 and char_get_mob_vnum(g, ch) != mob_vnum(17917):
            _do("do_breath", g, ch, buf)
        elif rand_number(g, 1, 10) >= 7 and char_get_level(ch) >= 10:
            _do("do_ram", g, ch, buf)
        else:
            _do("do_bite", g, ch, buf)

    fight_mtrigger(g, ch)


def _cleanup_arena_watch(g: GameWorld, ch: char_data) -> None:
    for d in each_desc(g):
        if d.connected != CON_PLAYING:
            continue

        watcher = nn(d.character)
        if char_prf_flagged(g, watcher, pref_flag.arenawatch):
            if watcher.arenawatch == char_get_idnum(ch):
                char_prf_set(g, watcher, pref_flag.arenawatch, False)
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


def impact_sound(g: GameWorld, ch: char_data, mssg: str) -> None:
    """For announcing the sounds of battle to nearby rooms"""
    for door in range(NUM_OF_DIRS):
        if char_can_go(g, ch, door):
            send_to_room(g, nn(room_get_dir_option(g, ch.in_room, door)).to_room, mssg)


def _aura_gone(g: GameWorld, ch: char_data) -> None:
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


def _release_charge(g: GameWorld, ch: char_data) -> None:
    char_plr_set(ch, player_flag.charge, False)
    incCurKI(g, ch, ch.charge, True)
    ch.charge = 0
    ch.chargeto = 0


def _powerup_final(g: GameWorld, ch: char_data, why_actor: str) -> None:
    """ch stops powering up: the messages, and the scouters' last reading."""
    act(g, why_actor, True, ch, None, None, act_target(act_to.actor))
    act(g, "@R$n stops powering up in a flash of light!@n", True, ch, None, None, act_target(act_to.room))
    send_to_sense(g, 0, "You sense someone stop powering up", ch)
    buf3 = str_format("@D[@GBlip@D]@r Rising Powerlevel Final@D: [@Y{}@D]", add_commas(getCurPL(g, ch)))
    send_to_scouter(g, buf3, ch, 1, 0)
    char_plr_set(ch, player_flag.powerup, False)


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


def _transformed_upkeep(g: GameWorld, ch: char_data) -> None:
    """A transformed player's form costs stamina, and runs out with it."""
    tier = race_current_trans_tier(ch)

    if getCurST(g, ch) < cdiv(getMaxST(g, ch), 60):
        if not (tier == 1 and char_plr_flagged(ch, player_flag.fpssj)):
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
                _do("do_kaioken", g, ch, "0")
            _do("do_transform", g, ch, "revert")

    st, mst = getCurST(g, ch), getMaxST(g, ch)
    strong_saiyan = char_is_saiyan(ch) and getCurLF(g, ch) >= getMaxLF(g, ch) * 0.7
    if st >= cdiv(mst, 800) and char_plr_flagged(ch, player_flag.trans1):
        if not char_plr_flagged(ch, player_flag.fpssj):
            decCurST(g, ch, cdiv(mst, 900) if strong_saiyan else cdiv(mst, 800), 0)
    elif (
        st >= cdiv(mst, 600)
        and char_plr_flagged(ch, player_flag.trans2)
        and not char_is_konatsu(ch)
        and not char_is_kai(ch)
        and not char_is_namek(ch)
    ):
        decCurST(g, ch, cdiv(mst, 700) if strong_saiyan else cdiv(mst, 600), 0)
    elif st >= cdiv(mst, 500) and char_plr_flagged(ch, player_flag.trans2):
        decCurST(g, ch, cdiv(mst, 500), 0)
    elif st >= cdiv(mst, 400) and char_plr_flagged(ch, player_flag.trans3) and not char_is_saiyan(ch):
        decCurST(g, ch, cdiv(mst, 400), 0)
    elif st >= cdiv(mst, 250) and char_plr_flagged(ch, player_flag.trans3):
        decCurST(g, ch, cdiv(mst, 300) if strong_saiyan else cdiv(mst, 250), 0)
    elif st >= cdiv(mst, 200) and char_plr_flagged(ch, player_flag.trans4) and not char_is_saiyan(ch):
        decCurST(g, ch, cdiv(mst, 200), 0)
    elif st >= cdiv(mst, 170) and char_plr_flagged(ch, player_flag.trans4):
        decCurST(g, ch, cdiv(mst, 240) if strong_saiyan else cdiv(mst, 170), 0)


def _powerup_round(g: GameWorld, ch: char_data) -> None:
    """A round of powering up: PL up, ki down, and stopping at the top or when the ki runs out."""
    ghit = getCurPL(g, ch)
    gmaxhit = getEffMaxPL(g, ch)
    gki = getCurKI(g, ch)
    gmaxki = getMaxKI(g, ch)
    ki_pref = char_get_preference(ch) == PREFERENCE_KI

    if ghit >= gmaxhit and gki >= cdiv(gmaxki, 20) and not ki_pref:
        if gki >= gmaxki * 0.5:
            incCurST(g, ch, int(getMaxST(g, ch) * 0.02), True)
        restoreHealth(ch, False)
        decCurKI(g, ch, cdiv(getMaxKI(g, ch), 20), 0)
        dispel_ash(g, ch)
        _powerup_final(g, ch, "@RYou have reached your maximum!@n")
    elif ghit >= gmaxhit and gki >= gmaxki * 0.0375 + 1 and ki_pref:
        if gki >= gmaxki * 0.0375 + 1:
            incCurST(g, ch, int(getMaxST(g, ch) * 0.02), True)
        restoreHealth(ch, False)
        decCurKI(g, ch, int(gmaxki * 0.0375 + 1), 0)
        dispel_ash(g, ch)
        _powerup_final(g, ch, "@RYou have reached your maximum!@n")

    gki = getCurKI(g, ch)
    gmaxki = getMaxKI(g, ch)

    if gki < cdiv(gmaxki, 20) and not ki_pref:
        decCurKI(g, ch, cdiv(gmaxki, 20), 0)
        _powerup_final(g, ch, "@RYou have run out of ki.@n")
    elif gki < gmaxki * 0.0375 + 1 and ki_pref:
        decCurKI(g, ch, int(gmaxki * 0.0375 + 1), 0)
        _powerup_final(g, ch, "@RYou have run out of ki.@n")

    ghit = getCurPL(g, ch)
    gmaxhit = getEffMaxPL(g, ch)
    gki = getCurKI(g, ch)
    gmaxki = getMaxKI(g, ch)

    if ghit < gmaxhit and ((not ki_pref and gki >= cdiv(gmaxki, 20)) or (ki_pref and gki >= gmaxki * 0.0375 + 1)):
        incCurHealthPercent(g, ch, 0.1, True)
        if not ki_pref:
            decCurKI(g, ch, cdiv(gmaxki, 20), 0)
        else:
            decCurKI(g, ch, int(gmaxki * 0.0375), 0)
        if getCurKI(g, ch) >= getMaxKI(g, ch) * 0.5:
            incCurST(g, ch, int(getMaxST(g, ch) * 0.02), True)

        gmaxhit = getEffMaxPL(g, ch)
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
        buf3 = str_format("@D[@GBlip@D]@r Rising Powerlevel Detected@D: [@Y{}@D]", add_commas(getCurPL(g, ch)))
        send_to_scouter(g, buf3, ch, 1, 0)
        dispel_ash(g, ch)


def _charge_perc(ch: char_data) -> int:
    """How much of their max ki (percent) one charging puts in a round, by their concentration."""
    skill = char_get_skill(ch, SKILL_CONCENTRATION)
    if skill > 74:
        return 10
    if skill > 49:
        return 5
    if skill > 24:
        return 2
    return 1


def _charge_round(g: GameWorld, ch: char_data) -> None:
    """A round of charging ki."""
    # (the C++ works perc out twice: the first time, with a truffle's bonus, is overwritten by the second)
    perc = _charge_perc(ch)
    if char_is_mutant(ch) and perc in (10, 5, 2):
        perc -= 1
    if perc > 1 and char_get_preference(ch) == PREFERENCE_H2H:
        perc = int(perc * 0.5)
    if getCurKI(g, ch) <= 0:
        send_to_char(g, ch, "You can not charge anymore, you have charged all your energy!\r\n")
        act(g, "$n@w's aura grows calm.@n", True, ch, None, None, act_target(act_to.room))
        char_plr_set(ch, player_flag.charge, False)
    elif (getMaxKI(g, ch) * 0.01) * perc >= getCurKI(g, ch):
        send_to_char(g, ch, "You have charged the last that you can.\r\n")
        act(
            g,
            "$n@w's aura @Yflashes@w spectacularly, rushing upwards in torrents!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.charge = ch.charge + getCurKI(g, ch)
        decCurKIPercent(g, ch, 1, 0)
        ch.chargeto = 0
        char_plr_set(ch, player_flag.charge, False)
    else:
        if ch.charge >= ch.chargeto:
            send_to_char(g, ch, "You have already reached the maximum that you wished to charge.\r\n")
            act(g, "$n@w's aura burns steadily.@n", True, ch, None, None, act_target(act_to.room))
            ch.chargeto = 0
            char_plr_set(ch, player_flag.charge, False)
        elif ch.charge + ((getMaxKI(g, ch) * 0.01) * perc + 1) >= ch.chargeto:
            decCurKI(g, ch, ch.chargeto - ch.charge, 0)
            ch.charge = ch.chargeto
            send_to_char(g, ch, "You stop charging as you reach the maximum that you wished to charge.\r\n")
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
            char_plr_set(ch, player_flag.charge, False)
        else:
            decCurKI(g, ch, int((getMaxKI(g, ch) * 0.01) * perc + 1), 0)
            ch.charge = int(ch.charge + ((getMaxKI(g, ch) * 0.01) * perc + 1))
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
                send_to_char(g, ch, "Your aura grows bright as you charge more ki.\r\n")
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
                send_to_char(g, ch, "Your aura ripples with power as you charge more ki.\r\n")
            elif r == 3:
                act(g, "$n@w's aura throws sparks off violently!.@n", True, ch, None, None, act_target(act_to.room))
                send_to_char(g, ch, "Your aura throws sparks off violently as you charge more ki.\r\n")
            if ch.charge >= ch.chargeto:
                ch.charge = ch.chargeto
                ch.charge += char_get_level(ch)
                send_to_char(g, ch, "You have finished charging!\r\n")
                act(
                    g, "$n@w's aura burns brightly and then evens out.@n", True, ch, None, None, act_target(act_to.room)
                )
                char_plr_set(ch, player_flag.charge, False)
                ch.chargeto = 0
        if char_get_skill(ch, SKILL_CONCENTRATION):
            improve_skill(g, ch, SKILL_CONCENTRATION, 1)


def _flee_from_flier(g: GameWorld, ch: char_data, message: str) -> bool:
    """A mob that can't reach a flier may run off, and is gone: whether it did."""
    if rand_number(g, 1, 30) >= 22 and not block_calc(g, ch):
        act(g, message, True, ch, None, None, act_target(act_to.room))
        while ch.carrying:
            extract_obj(g, nn(first_obj(g, ch.carrying)))
        extract_char(g, ch)
        return True
    return False


def _mob_defense(g: GameWorld, ch: char_data) -> bool:
    """Mobile Defense System: what a fighting mob does with its round. False when it attacked, and its round goes on;
    True when the round is over (the C++'s continue)."""
    foe = nn(char_get_fighting(g, ch))
    if (
        char_aff_flagged(foe, aff_flag.flying)
        and not char_aff_flagged(ch, aff_flag.flying)
        and char_is_humanoid(ch)
        and char_get_level(ch) > 10
    ):
        _do("do_fly", g, ch, "")
        return True
    if not char_aff_flagged(foe, aff_flag.flying) and char_aff_flagged(ch, aff_flag.flying):
        _do("do_fly", g, ch, "")
        return True
    if char_aff_flagged(foe, aff_flag.flying) and char_aff_flagged(ch, aff_flag.flying) and ch.altitude < foe.altitude:
        _do("do_fly", g, ch, "high")
        return True
    if (
        char_aff_flagged(foe, aff_flag.flying)
        and not char_is_humanoid(ch)
        and not char_aff_flagged(ch, aff_flag.flying)
        and ch.position > POS_RESTING
    ):
        if _flee_from_flier(g, ch, "$n@G flees in terror and you lose sight of $m!"):
            return True
    if char_aff_flagged(foe, aff_flag.flying) and char_is_humanoid(ch) and char_get_level(ch) <= 10:
        if _flee_from_flier(g, ch, "$n@G turns and runs away. You lose sight of $m!"):
            return True
    if ch.position == POS_SITTING and sec_roll_check(g, ch):
        _do("do_stand", g, ch, "")
        return True
    if ch.position == POS_RESTING and sec_roll_check(g, ch):
        _do("do_stand", g, ch, "")
        return True
    if (
        char_is_affected(ch, aff_flag.para)
        and char_is_npc(ch)
        and char_get_aff_abils_intel(ch) + 10 < rand_number(g, 1, 60)
    ):
        act(g, "@yYou fail to overcome your paralysis!@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@Y$n @ystruggles with $s paralysis!@n", True, ch, None, None, act_target(act_to.room))
        return True
    if ch.position == POS_SLEEPING and not char_aff_flagged(ch, aff_flag.knocked) and sec_roll_check(g, ch):
        _do("do_wake", g, ch, "")
        _do("do_stand", g, ch, "")
        return True

    vict = nn(char_get_fighting(g, ch))
    buf = str_format("{}", char_get_name(vict))
    if (
        ch.in_room == vict.in_room and not char_mob_flagged(ch, mob_flag.dummy) and not char_aff_flagged(ch, aff_flag.knocked)
        and ch.position not in (POS_SITTING, POS_RESTING, POS_SLEEPING)
    ):  # fmt: skip
        if char_is_npc(ch) and rand_number(g, 1, 30) <= 12:
            return True

        _mob_attack(g, ch, buf)
        return False
    return True


def _fight_round(g: GameWorld, ch: char_data) -> None:
    """One character's round of fight_stack(). A return is the C++'s continue."""
    if ch.position == POS_FIGHTING:
        ch.position = POS_STANDING
    if char_plr_flagged(ch, player_flag.spiral):
        handle_spiral(g, ch, None, char_get_skill(ch, SKILL_SPIRAL), False)
    if char_is_npc(ch) and ch.cooldown > 0:
        ch.cooldown -= 1
        if rand_number(g, 1, 2) == 2 and ch.cooldown > 0:
            ch.cooldown -= 1
        if ch.cooldown > 0:
            return
    if char_is_npc(ch) and char_mob_flagged(ch, mob_flag.powerup) and axion_dice(g, 0) >= 90:
        if getCurPL(g, ch) >= getEffMaxPL(g, ch):
            act(
                g,
                "@g$n@ finishes powering up as $s aura flashes brightly filling the entire area briefly with its light!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            restoreHealth(ch, False)
            char_mob_set(ch, mob_flag.powerup, False)
        elif getCurPL(g, ch) >= cdiv(getEffMaxPL(g, ch), 2):
            act(
                g,
                "@g$n@G continues powering up as torrents of energy crackle within $s aura.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            incCurHealthPercent(g, ch, 0.1, True)
        elif getCurPL(g, ch) > cdiv(getEffMaxPL(g, ch), 4):
            act(
                g,
                "@g$n@G powers up as a steady aura around $s body grow brighter.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            incCurHealthPercent(g, ch, 0.125, True)
        elif getCurPL(g, ch) > 0:
            act(
                g,
                "@g$n@G powers up, as a weak aura flickers around $s body.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            incCurHealthPercent(g, ch, 0.2, True)
    if char_is_npc(ch) and char_is_affected(ch, aff_flag.frozen):
        return
    if (
        char_get_grappling(g, ch) is None and char_get_grappled(g, ch) is None and char_get_fighting(g, ch) is None
        and not char_plr_flagged(ch, player_flag.charge) and not char_plr_flagged(ch, player_flag.powerup) and ch.charge <= 0
        and not char_is_transformed(ch)
    ):  # fmt: skip
        return
    foe = char_get_fighting(g, ch)
    if foe is not None and foe.in_room != ch.in_room:
        stop_fighting(g, foe)
        stop_fighting(g, ch)
    dragged = char_get_drag(g, ch)
    if char_get_fighting(g, ch) is not None and dragged is not None:
        act(g, "@WYou are forced to stop dragging @C$N@W!@n", True, ch, None, dragged, act_target(act_to.actor))
        act(g, "@C$n@W is forced to stop dragging @c$N@W!@n", True, ch, None, dragged, act_target(act_to.room))
        char_set_dragged(dragged, None)
        char_set_drag(ch, None)

    if ch.lifeperc > 0 and ch.health < ch.lifeperc / 100 and getCurLF(g, ch) > 0 and not char_is_android(ch):
        if rand_number(g, 1, 15) >= 14:
            if (
                getCurLF(g, ch) >= getMaxLF(g, ch) * 0.05
                or char_aff_flagged(ch, aff_flag.healglow)
                or (char_is_kanassan(ch) and getCurLF(g, ch) >= getMaxLF(g, ch) * 0.03)
            ):
                lfcost = int(getMaxLF(g, ch) * 0.05)
                genome2 = char_is_mutant(ch) and (char_get_genome(ch, 0) == 2 or char_get_genome(ch, 1) == 2)
                if char_get_bonuses(ch, BONUS_DIEHARD) > 0 and not genome2:
                    refill = int(getMaxLF(g, ch) * 0.1)
                elif char_get_bonuses(ch, BONUS_DIEHARD) > 0 and genome2:
                    refill = int(getMaxLF(g, ch) * 0.17)
                elif genome2:
                    refill = int(getMaxLF(g, ch) * 0.12)
                elif char_is_kanassan(ch):
                    lfcost = int(getMaxLF(g, ch) * 0.03)
                    refill = int(getMaxLF(g, ch) * 0.03)
                else:
                    refill = int(getMaxLF(g, ch) * 0.05)
                incCurHealth(g, ch, refill, True)
                if not char_aff_flagged(ch, aff_flag.healglow):
                    decCurLF(g, ch, lfcost, 0)
            else:
                incCurHealth(g, ch, getCurLF(g, ch), True)
                decCurLFPercent(g, ch, 2, -1)

            send_to_char(g, ch, "@YYour life force has kept you strong@n!\r\n")

    if not char_aff_flagged(ch, aff_flag.position):
        if roll_balance(g, ch) > axion_dice(g, 0) and rand_number(g, 1, 10) >= 7:
            vict = char_get_fighting(g, ch)
            if vict is not None:
                if not char_aff_flagged(vict, aff_flag.position):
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
                    char_aff_set(ch, aff_flag.position, True)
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
                    char_aff_set(vict, aff_flag.position, False)
                    char_aff_set(ch, aff_flag.position, True)
    elif roll_balance(g, ch) < axion_dice(g, -30) or ch.position < POS_STANDING:
        act(g, "@YYou are moved out of your position!@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@y$n@Y is moved out of $s position!@n", True, ch, None, None, act_target(act_to.room))
        char_aff_set(ch, aff_flag.position, False)
    held = char_get_grappling(g, ch)
    if held is not None and ch.grap == 2 and rand_number(g, 1, 11) >= 8:
        if getCurST(g, held) >= cdiv(getMaxST(g, held), 8):
            act(g, "@WYou choke @C$N@W!@n", True, ch, None, held, act_target(act_to.actor))
            act(g, "@C$n@W chokes YOU@W!@n", True, ch, None, held, act_target(act_to.vict))
            act(g, "@C$n@W chokes @c$N@W!@n", True, ch, None, held, act_target(act_to.notvict))
            decCurST(g, held, cdiv(getMaxST(g, held), 8), 0)
        else:
            act(g, "@WYou choke @C$N@W, and $E passes out!@n", True, ch, None, held, act_target(act_to.actor))
            act(g, "@C$n@W chokes YOU@W, and you pass out!@n", True, ch, None, held, act_target(act_to.vict))
            act(g, "@C$n@W chokes @c$N@W, and $E passes out!@n", True, ch, None, held, act_target(act_to.notvict))
            char_aff_set(held, aff_flag.knocked, True)
            held.position = POS_SLEEPING
            held.grap = -1
            char_set_grappled(held, None)
            char_set_grappling(ch, None)
            ch.grap = -1
    elif held is not None and ch.grap == 4 and rand_number(g, 1, 12) >= 8:
        act(g, "@WYou crush @C$N@W some more!@n", True, ch, None, held, act_target(act_to.actor))
        act(g, "@C$n@W crushes YOU@W some more!@n", True, ch, None, held, act_target(act_to.vict))
        act(g, "@C$n@W crushes @c$N@W some more!@n", True, ch, None, held, act_target(act_to.notvict))
        damg = int64(int(char_get_aff_abils_str(ch) * (10 + getEffMaxPL(g, ch) * 0.005)))
        hurt(g, 0, 0, ch, held, None, damg, 0)
    if char_get_grappled(g, ch) is not None and rand_number(g, 1, 2) == 2:
        send_to_char(g, ch, "@CTry 'escape' to break free from the hold!@n\r\n")
    if char_is_halfbreed(ch) and char_plr_flagged(ch, player_flag.fury):
        ch.rage_meter += 1
        if ch.rage_meter >= 1000:
            incCurHealthPercent(g, ch, 0.15, True)
            incCurKIPercent(g, ch, 0.15, True)
            incCurSTPercent(g, ch, 0.15, True)
            send_to_char(g, ch, "Your fury has called forth more of your hidden power and you feel better!\r\n")

    if not char_is_npc(ch) and char_is_transformed(ch) and not char_is_icer(ch) and char_is_nonptrans(ch):
        _transformed_upkeep(g, ch)

    if (
        not char_is_npc(ch) and char_get_wimp_level(g, ch) and getCurPL(g, ch) < char_get_wimp_level(g, ch) and getCurPL(g, ch) > 0
        and char_get_fighting(g, ch) is not None
    ):  # fmt: skip
        send_to_char(g, ch, "You wimp out, and attempt to flee!\r\n")
        _do("do_flee", g, ch, "")
    if (
        char_is_npc(ch) and getCurPL(g, ch) < cdiv(getEffMaxPL(g, ch), 10) and getCurPL(g, ch) > 0
        and char_get_fighting(g, ch) is not None and not char_mob_flagged(ch, mob_flag.sentinel)
    ):  # fmt: skip
        if rand_number(g, 1, 30) >= 25 and ch.position > POS_SITTING:
            _do("do_flee", g, ch, "")
    if (
        char_is_mutant(ch)
        and (char_get_genome(ch, 0) == 6 or char_get_genome(ch, 1) == 6)
        and rand_number(g, 1, 200) >= 175
    ):
        mutant_limb_regen(g, ch)
    if not char_is_npc(ch) and char_plr_flagged(ch, player_flag.disguised) and char_get_fighting(g, ch) is not None:
        if char_get_skill(ch, SKILL_DISGUISE) < rand_number(g, 1, 125):
            send_to_char(g, ch, "Your disguise comes off because of your swift movements!\r\n")
            char_plr_set(ch, player_flag.disguised, False)
            act(
                g,
                "@W$n's@W disguise comes off because of $s swift movements!@n",
                False,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
    if char_is_npc(ch) and char_aff_flagged(ch, aff_flag.blind) and rand_number(g, 1, 200) >= 190:
        act(g, "@W$n@W is no longer blind.@n", False, ch, None, None, act_target(act_to.room))
        char_aff_set(ch, aff_flag.blind, False)

    if char_aff_flagged(ch, aff_flag.knocked) and rand_number(g, 1, 200) >= 195:
        cureStatusKnockedOut(g, ch, True)
        if char_is_npc(ch) and rand_number(g, 1, 20) >= 12:
            act(g, "@W$n@W stands up.@n", False, ch, None, None, act_target(act_to.room))
            ch.position = POS_STANDING

    if (
        not char_is_npc(ch)
        and ch.desc is None
        and ch.position > POS_STUNNED
        and not char_is_affected(ch, aff_flag.frozen)
    ):
        if char_get_fighting(g, ch) is not None:
            _do("do_flee", g, ch, "")
    # Mobile Defense System
    if (
        char_is_npc(ch)
        and char_get_grappled(g, ch) is not None
        and not char_mob_flagged(ch, mob_flag.dummy)
        and rand_number(g, 1, 5) >= 4
    ):
        _do("do_escape", g, ch, "")
        return
    if char_get_fighting(g, ch) is not None and char_is_npc(ch) and not char_mob_flagged(ch, mob_flag.dummy):
        if _mob_defense(g, ch):
            return
    if ch.position <= POS_RESTING and char_plr_flagged(ch, player_flag.powerup):
        char_plr_set(ch, player_flag.powerup, False)

    if ch.barrier > 0:
        improve_skill(g, ch, SKILL_BARRIER, 0)

    if char_plr_flagged(ch, player_flag.powerup) and rand_number(g, 1, 3) == 3:
        _powerup_round(g, ch)
    if ch.position in (POS_SLEEPING, POS_RESTING) and (char_plr_flagged(ch, player_flag.charge) or ch.charge >= 1):
        send_to_char(g, ch, "You stop charging and release all your pent up energy!\r\n")
        _aura_gone(g, ch)
        _release_charge(g, ch)
    if (
        char_plr_flagged(ch, player_flag.charge)
        and char_get_bonuses(ch, BONUS_UNFOCUSED) > 0
        and rand_number(g, 1, 80) >= 70
    ):
        send_to_char(g, ch, "You lose concentration due to your unfocused mind and release your charged energy!\r\n")
        _aura_gone(g, ch)
        _release_charge(g, ch)
    if ch.charge >= cdiv(getMaxKI(g, ch), 2):
        improve_skill(g, ch, SKILL_CONCENTRATION, 1)
    if (
        not char_plr_flagged(ch, player_flag.charge) and rand_number(g, 1, 40) >= 38 and char_get_fighting(g, ch) is None
        and (char_get_preference(ch) != PREFERENCE_KI or ch.charge > getMaxKI(g, ch) * 0.1)
    ):  # fmt: skip
        if ch.charge >= cdiv(getMaxKI(g, ch), 100):
            send_to_char(g, ch, "You lose some of your energy slowly.\r\n")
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
            loss = cdiv(ch.charge, 20)
            ch.charge -= loss
        elif ch.charge < cdiv(getMaxKI(g, ch), 100) and ch.charge != 0:
            send_to_char(g, ch, "Your charged energy is completely gone as your aura fades.\r\n")
            act(g, "$n@w's aura fades away dimmly.@n", True, ch, None, None, act_target(act_to.room))
            ch.charge = 0
    if char_plr_flagged(ch, player_flag.charge):
        _charge_round(g, ch)


def fight_stack(g: GameWorld) -> None:
    """The Fight related routines: everyone's round."""
    for ch in each_char(g):
        _fight_round(g, ch)


def _corpse_ashes(g: GameWorld, ch: char_data) -> None:
    """Some ashes fall off an ashed corpse: one to three."""
    if char_aff_flagged(ch, aff_flag.ashed):
        act(g, "@WSome ashes fall off the corpse.@n", True, ch, None, None, act_target(act_to.room))
        if rand_number(g, 1, 3) == 2:
            n = 3
        elif rand_number(g, 1, 2) == 2:
            n = 2
        else:
            n = 1
        for _ in range(n):
            obj_to_room(g, nn(read_object(g, obj_vnum(1305))), ch.in_room)


def _corpse_basics(g: GameWorld, corpse: obj_data, ch: char_data) -> None:
    """What every corpse is: a container that can't hold anything, owned by the dead."""
    corpse.type_flag = ITEM_CONTAINER
    corpse.size = get_size(ch)
    corpse.extra_flags = flag_set(extra_flag)
    corpse.wear_flags = flag_set(wear_flag)

    obj_wear_set(corpse, wear_flag.take, True)
    obj_extra_set(corpse, extra_flag.nodonate, True)
    obj_set_value(corpse, VAL_CONTAINER_CAPACITY, 0)  # You can't store stuff in a corpse
    obj_set_value(corpse, VAL_CONTAINER_CORPSE, 1)  # corpse identifier
    obj_set_value(corpse, VAL_CONTAINER_OWNER, ch.pfilepos)  # corpse identifier
    corpse.weight = char_get_pc_weight(g, ch) + ch.carry_weight
    corpse.cost_per_day = 100000


def _transfer_gold(g: GameWorld, ch: char_data, corpse: obj_data) -> None:
    if char_is_npc(ch) or ch.desc is not None:
        money = nn(create_money(g, ch.gold))
        obj_to_obj(g, money, corpse)
    ch.gold = 0


def _make_pcorpse(g: GameWorld, ch: char_data) -> None:
    corpse = create_obj(g)

    corpse.item_number = None
    corpse.in_room = None

    # This handles how the corpse is viewed - Iovan
    _handle_corpse_condition(corpse, ch)

    _corpse_ashes(g, ch)

    _corpse_basics(g, corpse, ch)
    corpse.timer = g.config_info.play.max_pc_corpse_time
    obj_extra_set(corpse, extra_flag.unique_save, True)

    for obj in char_inventory(g, ch):
        v = obj_get_vnum(g, obj)
        if (
            v is not None and v < obj_vnum(19900) and v != obj_vnum(17998)
        ):  # (no prototype: the C++'s nullopt sorts first)
            if obj_vnum(18800) <= v <= obj_vnum(18999) or obj_vnum(19100) <= v <= obj_vnum(19199):
                continue
            obj_from_char(g, obj)
            obj_to_obj(g, obj, corpse)
        elif v is None:
            obj_from_char(g, obj)
            obj_to_obj(g, obj, corpse)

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


def _handle_corpse_condition(corpse: obj_data, ch: char_data) -> None:
    """This handles how corpses are viewed. How many limbs they have. If they were disintergrated, blown in half, beat
    to a pulp, etc. - Iovan 3/2/2011"""
    obj_set_value(corpse, VAL_CORPSE_HEAD, 1)
    obj_set_value(corpse, VAL_CORPSE_RARM, 1)
    obj_set_value(corpse, VAL_CORPSE_LARM, 1)
    obj_set_value(corpse, VAL_CORPSE_RLEG, 1)
    obj_set_value(corpse, VAL_CORPSE_LLEG, 1)

    name, description, short = _CORPSE_LOOKS.get(ch.death_type, _CORPSE_LOOK)
    corpse.name = str_format(name, char_get_name(ch))
    corpse.description = str_format(description, char_get_name(ch))
    corpse.short_description = str_format(short, char_get_name(ch))
    if ch.death_type == DTYPE_HEAD:
        obj_set_value(corpse, VAL_CORPSE_HEAD, 0)

    if not char_is_npc(ch):  # Let's set the corpse's limbs
        for i, val in enumerate((VAL_CORPSE_RARM, VAL_CORPSE_LARM, VAL_CORPSE_RLEG, VAL_CORPSE_LLEG)):
            if char_get_limb_condition(ch, i) <= 0:
                obj_set_value(corpse, val, 0)
            elif char_get_limb_condition(ch, i) < 50:
                obj_set_value(corpse, val, 2)


def _make_corpse(g: GameWorld, ch: char_data, tch: char_data | None) -> None:
    corpse = create_obj(g)

    corpse.item_number = None
    corpse.in_room = None

    # This handles how the corpse is viewed - Iovan
    _handle_corpse_condition(corpse, ch)

    _corpse_ashes(g, ch)

    # Let's have a chance to give animals meat
    if tch is not None:
        if not char_is_npc(tch) and char_get_skill(tch, SKILL_SURVIVAL):
            skill = char_get_skill(tch, SKILL_SURVIVAL)
            if not char_is_humanoid(ch) and char_prf_flagged(g, tch, pref_flag.carve) and axion_dice(g, 0) < skill:
                send_to_char(g, tch, "The choice edible meat is preserved because of your skill.\r\n")
                meat = nn(read_object(g, obj_vnum(1612)))
                obj_to_char(g, meat, ch)
                meat.short_description = str_format("@RRaw {}@R Steak@n", char_get_name(ch))
                meat.name = str_format("Raw {} Steak", char_get_alias(ch))
                meat.description = str_format("@wA @Rraw {}@R steak@w is lying here@n", char_get_name(ch))
                obj_set_value(meat, 7, 14)

    _corpse_basics(g, corpse, ch)
    if char_is_npc(ch):
        corpse.timer = g.config_info.play.max_npc_corpse_time
    else:
        corpse.timer = rand_number(
            g, cdiv(g.config_info.play.max_pc_corpse_time, 2), g.config_info.play.max_pc_corpse_time
        )
    obj_extra_set(corpse, extra_flag.unique_save, True)

    if char_mob_flagged(ch, mob_flag.husk):
        for obj in char_inventory(g, ch):
            obj_from_char(g, obj)
            extract_obj(g, obj)

    if not char_mob_flagged(ch, mob_flag.husk):
        # transfer character's inventory to the corpse
        corpse.contains = ch.carrying.copy()
        for o in obj_contents(g, corpse):
            o.in_obj = corpse
        object_list_new_owner(g, corpse.contains, None)
        corpse.carried_by = None

        # transfer character's equipment to the corpse
        for i in range(NUM_WEARS):
            if char_get_equipment(ch, i) is not None:
                remove_otrigger(g, nn(char_get_equipment(ch, i)), ch)
                if char_get_equipment(ch, i) is not None:  # its script can purge it
                    obj_to_obj(g, nn(unequip_char(g, ch, i)), corpse)
    # transfer gold
    if ch.gold > 0 and not char_mob_flagged(ch, mob_flag.husk):
        # following 'if' clause added to fix gold duplication loophole -gg 3/3/2002
        _transfer_gold(g, ch, corpse)
    if not char_mob_flagged(ch, mob_flag.husk):
        ch.carrying.clear()
        ch.carry_items = 0
        ch.carry_weight = 0
    obj_to_room(g, corpse, ch.in_room)

    if not char_is_npc(ch):
        Crash_rentsave(g, ch, 0)


def _loadmap(g: GameWorld, ch: char_data) -> None:
    if not char_is_npc(ch):
        obj_to_char(g, nn(read_object(g, obj_vnum(17))), ch)


def _final_combat_resolve(g: GameWorld, ch: char_data) -> None:
    """Let's clean up necessary things after "death" """
    chair = char_get_sits(g, ch)
    if chair is not None:
        char_set_sits(ch, None)
        obj_set_sitting(chair, None)
    if not char_is_npc(ch) and ch.clones > 0:
        for clone in each_char(g):
            if char_is_npc(clone) and char_get_mob_vnum(g, clone) == mob_vnum(25) and char_get_original(g, clone) is ch:
                handle_multi_merge(g, clone)
    if char_get_carrying(g, ch) is not None:
        carry_drop(g, ch, 2)
    carrier = char_get_carried_by(g, ch)
    if carrier is not None:
        carry_drop(g, carrier, 2)
    if (other := char_get_drag(g, ch)) is not None:
        char_set_dragged(other, None)
        char_set_drag(ch, None)
    if (other := char_get_dragged(g, ch)) is not None:
        char_set_drag(other, None)
        char_set_dragged(ch, None)
    if (other := char_get_grappling(g, ch)) is not None:
        other.grap = -1
        char_set_grappled(other, None)
        char_set_grappling(ch, None)
        ch.grap = -1
    if (other := char_get_grappled(g, ch)) is not None:
        other.grap = -1
        char_set_grappling(other, None)
        char_set_grappled(ch, None)
        ch.grap = -1
    if (other := char_get_blocked(g, ch)) is not None:
        char_set_blocks(other, None)
        char_set_blocked(ch, None)
    if (other := char_get_blocks(g, ch)) is not None:
        char_set_blocked(other, None)
        char_set_blocks(ch, None)
    if (other := char_get_absorbing(g, ch)) is not None:
        char_set_absorbby(other, None)
        char_set_absorbing(ch, None)
    if (other := char_get_absorbby(g, ch)) is not None:
        char_set_absorbing(other, None)
        char_set_absorbby(ch, None)


# What death does to a player, by where they die
_AFTERLIFE, _NORTHRAN, _PAST, _NEWBIE = 0, 1, 2, 3

# The android killer's upgrade points, by how many levels above the dead they are: (more than, points); repairers get
# fewer
_UPGRADES_REPAIR = ((15, 0), (10, 3), (8, 6), (4, 12), (2, 16), (-(10**9), 28))
_UPGRADES = ((15, 0), (10, 5), (6, 12), (4, 18), (2, 28), (-(10**9), 36))

# The shadow dragons, with their dragon balls: (is it, the GameWorld field, the ball's name, the ball's vnum)
_SHADOW_DRAGONS: tuple[tuple[Callable[[GameWorld, char_data], bool], str, str, int], ...] = (
    (char_is_shadow_dragon1, "SHADOW_DRAGON1", "one", 20),
    (char_is_shadow_dragon2, "SHADOW_DRAGON2", "two", 21),
    (char_is_shadow_dragon3, "SHADOW_DRAGON3", "three", 22),
    (char_is_shadow_dragon4, "SHADOW_DRAGON4", "four", 23),
    (char_is_shadow_dragon5, "SHADOW_DRAGON5", "five", 24),
    (char_is_shadow_dragon6, "SHADOW_DRAGON6", "six", 25),
    (char_is_shadow_dragon7, "SHADOW_DRAGON7", "seven", 26),
)


def _kill_rewards(g: GameWorld, ch: char_data, killer: char_data) -> None:
    """A player's practice and upgrade points for a kill."""
    if not char_is_npc(killer) and not char_is_npc(ch):
        send_to_imm(
            g,
            str_format(
                "[PK] {} killed {} at room [{:d}]\r\n",
                char_get_name(killer),
                char_get_name(ch),
                raw_or_none(killer.in_room),
            ),
        )
    if (char_is_saiyan(killer) and rand_number(g, 1, 2) == 2) or not char_is_saiyan(killer):
        if rand_number(g, 1, 6) >= 5 and (
            level_exp(killer, char_get_level(killer) + 1) - char_get_exp(killer) > 0 or char_get_level(killer) == 100
        ):
            psreward = int(char_get_aff_abils_wis(killer) * 0.35)
            if char_get_level(killer) > char_get_level(ch) + 5:
                psreward = int(psreward * 0.2)
            elif char_get_level(killer) > char_get_level(ch) + 2:
                psreward = int(psreward * 0.5)
            if char_is_human(killer) or (
                char_is_bio(killer) and (char_get_genome(killer, 0) == 1 or char_get_genome(killer, 1) == 1)
            ):
                psreward = int(psreward * 1.25)
            if char_is_halfbreed(killer):
                psreward = int(psreward * 0.6)
            if (
                char_is_npc(ch)
                and char_mob_flagged(ch, mob_flag.husk)
                and char_get_practice_points(g, killer) > 50
                and char_is_bio(ch)
            ):
                send_to_char(g, killer, "@D[@G+0 @BPS @cCapped at 50 for Absorb@D]@n\r\n")
            else:
                char_set_practice_points(g, killer, char_get_practice_points(g, killer) + psreward)
                send_to_char(g, killer, "@D[@G+{:d} @BPS@D]@n\r\n", psreward)
    if char_is_android(killer) and not char_is_npc(killer) and not char_plr_flagged(killer, player_flag.absorb):
        table = _UPGRADES_REPAIR if char_plr_flagged(killer, player_flag.repair) else _UPGRADES
        for above, points in table:
            if char_get_level(killer) > char_get_level(ch) + above:
                if points == 0:
                    send_to_char(g, killer, "@D[@G+0 @mUpgrade Point @r-WEAK-@D]@n\r\n")
                else:
                    killer.upgrade += points
                    # (the second of each table says "Point")
                    unit = "Point" if (table, points) in ((_UPGRADES_REPAIR, 3), (_UPGRADES, 5)) else "Points"
                    send_to_char(g, killer, "@D[@G+{:d} @mUpgrade {}@D]@n\r\n", points, unit)
                break


def raw_kill(g: GameWorld, ch: char_data, killer: char_data | None) -> None:
    if char_get_fighting(g, ch) is not None:
        stop_fighting(g, ch)

    while char_affects(ch):
        affect_remove(g, ch, char_affects(ch)[0])

    # To make ordinary commands work in scripts.  welcor
    if ch.position not in (POS_SITTING, POS_SLEEPING, POS_RESTING):
        ch.position = POS_STANDING

    if killer is not None and not char_is_npc(killer):
        _kill_rewards(g, ch, killer)
        if death_mtrigger(g, ch, killer):
            death_cry(g, ch)
    else:
        death_cry(g, ch)

    update_pos(g, ch)

    if char_is_npc(ch) and not char_mob_flagged(ch, mob_flag.dummy):
        shadowed = False
        decCurHealthPercent(g, ch, 1, 0)
        for is_, field_, ball, vnum in _SHADOW_DRAGONS:
            if is_(g, ch):
                setattr(g, field_, None)
                send_to_room(g, ch.in_room, str_format("@YThe {} star dragon ball falls to the ground!@n\r\n", ball))
                obj_to_room(g, nn(read_object(g, obj_vnum(vnum))), ch.in_room)
                shadowed = True
                break
        _make_corpse(g, ch, killer)
        purge_homing(g, ch)
        extract_char(g, ch)
        if shadowed:
            _shadow_dragons_live(g)
    elif char_is_npc(ch) and char_mob_flagged(ch, mob_flag.dummy):
        decCurHealthPercent(g, ch, 1, 0)
        extract_char(g, ch)
    else:
        if (
            not char_aff_flagged(ch, aff_flag.spirit) and not room_flagged(g, ch.in_room, room_flag.past)
            and (nn(ch.in_room) < room_vnum(17900) or nn(ch.in_room) > room_vnum(17999))
        ):  # fmt: skip
            if not char_plr_flagged(ch, player_flag.absorbed):
                _make_pcorpse(g, ch)
                _loadmap(g, ch)
            else:
                char_plr_set(ch, player_flag.absorbed, False)
        _final_combat_resolve(g, ch)
        if char_get_fighting(g, ch) is not None:
            stop_fighting(g, ch)

        for k in each_fighting(g):
            if char_get_fighting(g, k) is ch:
                stop_fighting(g, k)

        android_lose = True
        death_type = _AFTERLIFE
        if in_past(g, ch):
            death_type = _PAST
        elif in_northran(g, ch):
            death_type = _NORTHRAN
        elif is_newbie(ch):
            death_type = _NEWBIE

        if death_type == _AFTERLIFE:
            ghostify(g, ch)
            purge_homing(g, ch)
            if char_get_level(ch) > 0 and has_group(g, ch):
                if char_get_master(g, ch) is not None:
                    group_bonus(g, ch, 1)
                else:
                    group_bonus(g, ch, 0)
            teleport_to(g, ch, room_vnum(6000))
        elif death_type == _NORTHRAN:
            restore(g, ch, False)
            teleport_to(g, ch, room_vnum(17900))
            android_lose = False
            send_to_char(g, ch, "You wake up and realise that you didn't die, how or why are a mystery.\r\n")
        elif death_type == _PAST:
            restore(g, ch, False)
            teleport_to(g, ch, room_vnum(1561))
            android_lose = False
            send_to_char(g, ch, "You wake up and realise that you died, but only in your mind.\r\n")
        else:
            restore(g, ch, False)
            teleport_to(g, ch, sensei_start_room(ch.chclass))
            send_to_char(
                g,
                ch,
                "\r\n@RYou should beware, when you reach level 9, you will actually die. So you\r\nshould learn to be more careful. Since when you die past that point and\r\nactually reach the afterlife you need to realise that being revived will\r\nnot be very easy. So treat your character's dying with as much care as\r\npossible.@n\r\n",
            )

        if not char_is_npc(ch):
            if char_is_android(ch) and not char_plr_flagged(ch, player_flag.absorb) and android_lose and ch.upgrade > 5:
                loss = cdiv(ch.upgrade, 5)
                ch.upgrade -= loss
                send_to_char(g, ch, "@rYou lose @R{}@r upgrade points!@n\r\n", add_commas(loss))
            Crash_delete_crashfile(ch)
            save_char(g, ch)
        ch.wait = g.config_info.ticks.pulse_violence * PASSES_PER_SEC


def die(g: GameWorld, ch: char_data, killer: char_data | None) -> None:
    # NPCs just die.
    if char_is_npc(ch):
        raw_kill(g, ch, killer)
        return

    # But there's special handling for players.

    # Clear healing tank usage. How did you die while inside a healing tank though?
    if char_plr_flagged(ch, player_flag.healt):
        char_plr_set(ch, player_flag.healt, False)

    # First there are a few mechanics which can prevent death. They are checked first.

    # Saiyan Zenkai mechanic: if at 75% lifeforce or higher, 25% chance of triggering Zenkai.
    if (
        char_is_saiyan(ch)
        and not char_aff_flagged(ch, aff_flag.spirit)
        and getCurLFPercent(ch) >= 0.75
        and rand_number(g, 1, 4) == 4
    ):
        char_plr_set(ch, player_flag.goop, True)
        ch.gooptime = 0
        decCurLFPercent(g, ch, 0.5, 0)
        return

    # majin and bio regen mechanic skips actually dying...
    if (char_is_majin(ch) or char_is_bio(ch)) and (
        getCurLF(g, ch) >= getMaxLF(g, ch) * 0.75
        or (char_plr_flagged(ch, player_flag.selfd2) and getCurLF(g, ch) >= getMaxLF(g, ch) * 0.5)
    ):
        decCurLFPercent(g, ch, 2, -1)
        decCurHealthPercent(g, ch, 1, 1)
        char_plr_set(ch, player_flag.goop, True)
        ch.gooptime = 32
        return

    # for players who used the Immortal Wish.
    if char_plr_flagged(ch, player_flag.immortal):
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
        decCurHealthPercent(g, ch, 1, 1)
        decCurKIPercent(g, ch, 1, 1)
        decCurSTPercent(g, ch, 1, 1)
        null_affect(g, ch, aff_flag.poison)
        if char_get_conditions(g, ch, HUNGER) >= 0:
            char_set_conditions(g, ch, HUNGER, 48)
        if char_get_conditions(g, ch, THIRST) >= 0:
            char_set_conditions(g, ch, THIRST, 48)
        if char_get_fighting(g, ch) is not None:
            stop_fighting(g, ch)
        ch.position = POS_SITTING
        teleport_to(g, ch, sensei_start_room(ch.chclass))
        return

    # Removing some consequences that might happen.
    char_plr_set(ch, player_flag.killer, False)
    char_plr_set(ch, player_flag.thief, False)
    char_aff_set(ch, aff_flag.knocked, False)
    char_aff_set(ch, aff_flag.sleep, False)
    char_aff_set(ch, aff_flag.paralyze, False)

    # those who die in the arena don't actually die. They get returned to the waiting room.
    if char_in_arena(g, ch):
        _cleanup_arena_watch(g, ch)
        if killer is not None:
            _cleanup_arena_watch(g, killer)
            send_to_all(
                g,
                str_format(
                    "@R{}@r manages to defeat @R{}@r in the Arena!@n\r\n", char_get_name(killer), char_get_name(ch)
                ),
            )
            _final_combat_resolve(g, killer)
            _final_combat_resolve(g, ch)
            teleport_to(g, killer, room_vnum(17875))
        else:
            send_to_all(
                g, str_format("@R{}@r dies in the water of the Arena and is disqualified!@n\r\n", char_get_name(ch))
            )
        char_from_room(g, ch)
        char_to_room(g, ch, room_vnum(17875))
        decCurHealthPercent(g, ch, 1, 1)
        look_at_room(g, ch.in_room, ch, 0)
        _final_combat_resolve(g, ch)
        return

    # For code below this, some kind of 'death' is performed. it will leave a corpse.

    if (
        not char_aff_flagged(ch, aff_flag.spirit)
        and not room_flagged(g, ch.in_room, room_flag.past)
        and char_get_level(ch) > 8
    ):
        if room_vnum(2002) <= nn(ch.in_room) <= room_vnum(2011):
            ch.deathtime = game_now(g)
        elif room_flagged(g, ch.in_room, room_flag.al) or room_flagged(g, ch.in_room, room_flag.hell):
            send_to_char(g, ch, "Your soul is saved from destruction by King Yemma. Why? Who knows.\r\n")
        elif killer is not None and char_is_npc(killer):
            ch.deathtime = game_now(g) + 7200
            ch.dcount += 1
        elif killer is not None and not char_is_npc(killer):
            ch.deathtime = game_now(g) + 345600
            char_plr_set(ch, player_flag.pdeath, True)
            ch.dcount += 1
        else:
            ch.deathtime = game_now(g) + 7200
            ch.dcount += 1
        if char_get_conditions(g, ch, HUNGER) >= 0:
            char_set_conditions(g, ch, HUNGER, 48)
        if char_get_conditions(g, ch, THIRST) >= 0:
            char_set_conditions(g, ch, THIRST, 48)

    raw_kill(g, ch, killer)


def _perform_group_gain(g: GameWorld, ch: char_data, base: int, victim: char_data) -> None:
    if char_in_arena(g, ch):
        return
    leader = char_get_master(g, ch) or ch

    share = min(2000000, int32(base * char_get_level(ch)))
    if not char_is_npc(ch):
        mine, theirs = getEffMaxPL(g, ch), getEffMaxPL(g, victim)
        if char_get_level(ch) >= 100 and mine * 0.025 >= theirs:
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
    if victim.lasthit != 0 and victim.lasthit != char_get_idnum(ch):
        checkit = False
        for fol in char_followers(g, ch):
            if char_aff_flagged(fol, aff_flag.group) and victim.lasthit == char_get_idnum(fol):
                checkit = True
        master = char_get_master(g, ch)
        if not checkit and master is not None and char_get_idnum(master) == victim.lasthit:
            checkit = True
        if not checkit and master is not None:
            for foll in char_followers(g, master):
                if foll is not ch:
                    if char_aff_flagged(foll, aff_flag.group) and victim.lasthit == char_get_idnum(foll):
                        checkit = True
        if not checkit:
            send_to_char(g, ch, "@RYou didn't do most of the work for this kill.@n\r\n")
            share = 1
    if char_is_npc(victim) and char_mob_flagged(victim, mob_flag.husk):
        share = cdiv(share, 10)
    if char_get_bonuses(ch, BONUS_PRODIGY) > 0:
        share = int(share + share * 0.25)
    if char_is_saiyan(ch):
        share = int(share + share * 0.50)
    if char_is_halfbreed(ch):
        share = int(share + share * 0.40)
    if char_is_icer(ch):
        share = int(share - share * 0.20)
    if char_get_bonuses(ch, BONUS_LOYAL) > 0 and char_get_master(g, ch) is not None:
        share = int(share + share * 0.2)
    if char_get_master(g, ch) is not None and char_get_master(g, ch) is not ch:
        share = int(share + share * 0.15)
    if char_mob_flagged(victim, mob_flag.knowkaio):
        share = int(share + share * 0.25)
    ch.combatexpertise += 1
    if cdiv(ch.combatexpertise + 1, 20) > share * 0.16:
        share = int(share + share * 0.16)
    else:
        share = int(share + (share * 0.02) * cdiv(ch.combatexpertise + 1, 20))
    bonus = group_bonus(g, ch, 2)
    if bonus == 2:
        send_to_char(g, ch, "You receive a bonus from your group's leader! @D[@G+2 PS!@D]@n\r\n")
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) + 2)
    elif group_bonus(g, ch, 2) == 3:
        send_to_char(g, ch, "You receive a bonus from your group's leader! @D[@G+5{} Exp!@D]@n\r\n", "%")
        share = int(share + share * 0.05)
    elif group_bonus(g, ch, 2) == 5:
        incCurKIPercent(g, ch, 0.04, True)
        send_to_char(g, ch, "You receive a bonus from your group's leader! @D[@G4{} Ki Regenerated!@D]@n\r\n", "%")
    elif group_bonus(g, ch, 2) == 6:
        incCurKIPercent(g, ch, 0.02, True)
        incCurSTPercent(g, ch, 0.02, True)
        incCurHealthPercent(g, ch, 0.02, True)
        send_to_char(
            g, ch, "You receive a bonus from your group's leader! @D[@G2{} PL/ST/Ki Regenerated!@D]@n\r\n", "%"
        )
    elif group_bonus(g, ch, 2) == 7:
        if char_is_android(ch):
            if char_plr_flagged(leader, player_flag.absorb):
                incCurKIPercent(g, ch, 0.02, True)
                incCurSTPercent(g, ch, 0.02, True)
                send_to_char(
                    g, ch, "You receive a bonus from your group's leader! @D[@G2{} PL/ST/Ki Recovered!@D]@n\r\n", "%"
                )
            elif char_plr_flagged(leader, player_flag.repair):
                incCurHealthPercent(g, ch, 0.02, True)
                send_to_char(g, ch, "You receive a bonus from your group's leader! @D[@G5{} PL Repaired@D]@n\r\n", "%")
            elif char_plr_flagged(leader, player_flag.sensem) and not char_plr_flagged(ch, player_flag.absorb):
                ch.upgrade += 5
                send_to_char(g, ch, "You receive a bonus from your group's leader! @D[@G+5 @mUpgrade Points@D]@n\r\n")
        else:
            incCurHealthPercent(g, ch, 0.01, True)
            incCurKIPercent(g, ch, 0.01, True)
            incCurSTPercent(g, ch, 0.01, True)
    elif group_bonus(g, ch, 2) == 11:
        incCurSTPercent(g, ch, 0.04, True)
        send_to_char(g, ch, "You receive a bonus from your group's leader! @D[@G4{} ST Regenerated!@D]@n\r\n", "%")
    elif group_bonus(g, ch, 2) == 13:
        if leader.starphase == 1:
            share = int(share + share * 0.05)
            send_to_char(g, ch, "You receive a bonus from your group's leader! @D[@G+5{} Exp!@D]@n\r\n", "%")
        elif leader.starphase == 2:
            share = int(share + share * 0.1)
            send_to_char(g, ch, "You receive a bonus from your group's leader! @D[@G+10{} Exp!@D]@n\r\n", "%")
    share = gear_exp(g, ch, share)
    if share > 1:
        send_to_char(g, ch, "You receive your share of experience -- {} points.\r\n", add_commas(share))
    else:
        send_to_char(g, ch, "You receive your share of experience -- one measly little point!\r\n")

    gain_exp(g, ch, share)


def group_gain(g: GameWorld, ch: char_data, victim: char_data) -> None:
    k = char_get_master(g, ch) or ch

    if char_aff_flagged(k, aff_flag.group) and k.in_room == ch.in_room:
        tot_levels = char_get_level(k)
        tot_members = 1
    else:
        tot_levels = 0
        tot_members = 0

    for fol in char_followers(g, k):
        if char_aff_flagged(fol, aff_flag.group) and fol.in_room == ch.in_room:
            if not char_is_weighted(g, fol) or getEffMaxPL(g, fol) >= getEffMaxPL(g, ch) * 0.5:
                tot_levels += char_get_level(fol)
                tot_members += 1

    if tot_members == 1 or char_in_arena(g, ch):
        solo_gain(g, ch, victim)
        return

    # round up to the next highest tot_members
    tot_gain = char_get_exp(victim) + tot_members - 1

    # prevent illegal xp creation when killing players
    if not char_is_npc(victim):
        tot_gain = min(g.config_info.play.max_exp_loss * 2, tot_gain)

    if tot_levels >= 1:
        base = max(1, cdiv(tot_gain, tot_levels))
        perc = 20 * tot_members
        if perc >= 80:
            perc = 60
        base += cdiv(base, 100) * perc
    else:
        base = 0

    _perform_group_gain(g, k, int32(base), victim)  # (it takes an int: the C++ narrows the int64_t)

    for foll in char_followers(g, k):
        if char_aff_flagged(foll, aff_flag.group) and foll.in_room == ch.in_room:
            _perform_group_gain(g, foll, int32(base), victim)


def solo_gain(g: GameWorld, ch: char_data, victim: char_data) -> None:
    if char_is_npc(ch):
        original = char_get_original(g, ch)
        if original is not None:
            ch = original

    exp = min(2000000, char_get_exp(victim))

    # Calculate level-difference penalty
    if not char_is_npc(ch):
        mine, theirs = getEffMaxPL(g, ch), getEffMaxPL(g, victim)
        if char_get_level(ch) >= 100 and mine * 0.025 >= theirs:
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
    if victim.lasthit != 0 and victim.lasthit != char_get_idnum(ch):
        send_to_char(g, ch, "@RYou didn't do most of the work for this victory.@n\r\n")
        exp = 1
    if char_is_npc(victim) and char_mob_flagged(victim, mob_flag.husk):
        exp = cdiv(exp, 10)
    if char_get_bonuses(ch, BONUS_PRODIGY) > 0:
        exp = int(exp + exp * 0.25)
    if char_is_saiyan(ch):
        exp = int(exp + exp * 0.50)
    if char_is_halfbreed(ch):
        exp = int(exp + exp * 0.40)
    if char_is_icer(ch):
        exp = int(exp - exp * 0.20)
    if char_mob_flagged(victim, mob_flag.knowkaio):
        exp = int(exp + exp * 0.25)
    exp = gear_exp(g, ch, exp)
    exp = max(exp, 1)

    if exp > 1:
        send_to_char(g, ch, "You receive {} experience points.\r\n", add_commas(exp))
    else:
        send_to_char(g, ch, "You receive one lousy experience point. That fight was hardly worth it...\r\n")
    if not char_is_npc(ch):
        gain_exp(g, ch, exp)
    if char_is_npc(victim):
        gain_exp(g, victim, -exp)
    if not char_is_npc(victim):
        exp = cdiv(exp, 5)
        gain_exp(g, victim, -exp)
