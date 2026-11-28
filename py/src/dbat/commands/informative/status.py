"""The status commands, as libs/dbat/src/commands/informative/status.cpp: evolve, perfect, gold, score, status,
inventory, equipment, levels, consider and diagnose, and trans_check() for look and show."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING

from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import ported
from dbat.commands.informative.show import diag_char_to_char, list_obj_to_char, show_obj_to_char
from dbat.consts import (
    BONUS_INSOMNIAC,
    DISTFEA_EYE,
    DISTFEA_HAIR,
    DISTFEA_HEIGHT,
    DISTFEA_SKIN,
    DISTFEA_WEIGHT,
    DRUNK,
    HUNGER,
    NUM_WEARS,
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
    PREFERENCE_THROWING,
    PREFERENCE_WEAPON,
    SEX_FEMALE,
    SEX_MALE,
    SHOW_OBJ_SHORT,
    SKILL_DAGGER,
    SKILL_TABLE_SIZE,
    SPELL_MAGE_ARMOR,
    THIRST,
    WEAR_EYE,
    WEAR_WIELD1,
    WEAR_WIELD2,
    aff_flag,
    aura_types,
    extra_flag,
    find_flag,
    genders,
    player_flag,
    pref_flag,
    size_names,
    skill_kind,
    song_types,
    wear_where,
)
from dbat.db.etc.mail_file import has_mail
from dbat.entities.accessors import (
    char_affects,
    char_get_absorbs,
    char_get_accuracy,
    char_get_admlevel,
    char_get_aff_abils_cha,
    char_get_aff_abils_con,
    char_get_aff_abils_dex,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_aff_abils_wis,
    char_get_armor,
    char_get_asb,
    char_get_aura,
    char_get_backstabcool,
    char_get_bank_gold,
    char_get_barrier,
    char_get_bonuses,
    char_get_charge,
    char_get_combatexpertise,
    char_get_conditions,
    char_get_dcount,
    char_get_distfea,
    char_get_equipment,
    char_get_exp,
    char_get_feature,
    char_get_fighting,
    char_get_forgetcount,
    char_get_forgeting,
    char_get_genome,
    char_get_gold,
    char_get_idnum,
    char_get_in_room,
    char_get_inventory,
    char_get_kaioken,
    char_get_lastpl,
    char_get_lifeperc,
    char_get_limb_condition,
    char_get_mimic,
    char_get_moltexp,
    char_get_moltlevel,
    char_get_position,
    char_get_powerattack,
    char_get_preference,
    char_get_raw_lifebonus,
    char_get_rbank,
    char_get_rdisplay,
    char_get_real_abils_cha,
    char_get_real_abils_con,
    char_get_real_abils_dex,
    char_get_real_abils_intel,
    char_get_real_abils_str,
    char_get_real_abils_wis,
    char_get_regen,
    char_get_relax_count,
    char_get_rp,
    char_get_sex,
    char_get_sleeptime,
    char_get_starphase,
    char_get_suppression,
    char_get_time_played,
    char_get_upgrade,
    char_get_voice,
    char_set_moltexp,
    getBaseKI,
    getBasePL,
    getBaseST,
    obj_get_scoutfreq,
    obj_set_scoutfreq,
)
from dbat.entities.affect import affected_by_spell
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_body_flagged,
    char_can_see_obj,
    char_get_age_years,
    char_get_bank_interest,
    char_get_level,
    char_get_name,
    char_get_pc_height,
    char_get_pc_weight,
    char_get_skill,
    char_get_skills_perf,
    char_get_speedi,
    char_get_title,
    char_gold_carry,
    char_is_android,
    char_is_arlian,
    char_is_bio,
    char_is_demon,
    char_is_halfbreed,
    char_is_hoshijin,
    char_is_human,
    char_is_icer,
    char_is_kai,
    char_is_konatsu,
    char_is_majin,
    char_is_mutant,
    char_is_namek,
    char_is_npc,
    char_is_saiyan,
    char_is_truffle,
    char_pers,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    char_sensei_name,
    char_sensei_style,
    char_set_skills_perf,
    char_true_race_name,
    disp_align,
    gainBaseKI,
    gainBasePL,
    gainBaseST,
    get_measure,
    getCurCarriedWeight,
    getCurKI,
    getCurLF,
    getCurPL,
    getCurST,
    getEffBaseKI,
    getEffBasePL,
    getEffBaseST,
    getEffMaxPL,
    getMaxCarryWeight,
    getMaxKI,
    getMaxLF,
    getMaxST,
    has_group,
    is_affected,
    juggleRaceName,
    molt_threshold,
    send_to_char,
)
from dbat.entities.iterate import obj_contents
from dbat.entities.object_utils import obj_extra_flagged
from dbat.name_table import name_table
from dbat.structs import flag_set, room_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.guild import rpp_to_level
from dbat.systems.races import calc_soft_cap, get_size
from dbat.systems.search import search_target
from dbat.systems.spell_parser import skill_name
from dbat.util.args import take_arg
from dbat.util.cint import cdiv, cmod, int32
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import AN, add_commas, parse_int, str_eq_nocase, until_nul

if TYPE_CHECKING:
    from dbat.structs import GameWorld, char_data

__all__ = [
    "do_consider",
    "do_diagnose",
    "do_equipment",
    "do_evolve",
    "do_gold",
    "do_inventory",
    "do_levels",
    "do_perf",
    "do_score",
    "do_status",
    "perf_skill",
    "trans_check",
]


@dataclass(frozen=True, slots=True)
class _evolution:
    """What an arlian's evolution points can be spent on, and its cost: the level, then shares of the molt threshold and
    of the base."""

    word: str
    abbr: str  # may be empty
    name: str
    of_threshold: float
    of_base: float
    base: Callable[[char_data], int]
    gain: Callable[[char_data, int, bool], int]
    felt: str
    label: str


_EVOLUTIONS = (
    _evolution(
        "powerlevel", "pl", "powerlevel", 0.65, 0.15, getBasePL, gainBasePL, "your body has strengthened.", "@RPL"
    ),
    _evolution("ki", "", "ki", 0.50, 0.22, getBaseKI, gainBaseKI, "your spirit has strengthened.", "@CKi"),
    _evolution("stamina", "st", "stamina", 0.50, 0.15, getBaseST, gainBaseST, "your body has more stamina.", "@GST"),
)


def _evolution_cost(ch: char_data, e: _evolution) -> int:
    cost = char_get_level(ch)
    return int(cost + ((molt_threshold(ch) * e.of_threshold) + (e.base(ch) * e.of_base)))


@ported("do_evolve")
def do_evolve(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_is_arlian(ch) or char_is_npc(ch):
        send_to_char(g, ch, "You are not an arlian!\r\n")
        return

    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "@D-=@YConvert Evolution Points To What?@D=-@n\r\n")
        send_to_char(g, ch, "@D-------------------------------------@n\r\n")
        send_to_char(g, ch, "@CPowerlevel  @D: @Y{} @Wpts\r\n", add_commas(_evolution_cost(ch, _EVOLUTIONS[0])))
        send_to_char(g, ch, "@CKi          @D: @Y{} @Wpts\r\n", add_commas(_evolution_cost(ch, _EVOLUTIONS[1])))
        send_to_char(g, ch, "@CStamina     @D: @Y{} @Wpts\r\n", add_commas(_evolution_cost(ch, _EVOLUTIONS[2])))
        send_to_char(g, ch, "@D[@Y{} @Wpts currently@D]@n\r\n", add_commas(char_get_moltexp(ch)))
        return

    it = next((e for e in _EVOLUTIONS if str_eq_nocase(arg, e.word) or (e.abbr and str_eq_nocase(arg, e.abbr))), None)
    if it is None:
        return  # quirk: says nothing
    cost = _evolution_cost(ch, it)
    if cost > molt_threshold(ch):
        send_to_char(g, ch, "You need a few more evolution levels before you can start upgrading {}.\r\n", it.name)
        return
    if char_get_moltexp(ch) < cost:
        send_to_char(g, ch, "You do not have enough evolution experience.\r\n")
        return
    gain = int(it.base(ch) * 0.01)
    gain = rand_number(g, 1, 5) if gain <= 0 else rand_number(g, gain, int(gain * 0.5))
    it.gain(ch, gain, False)
    char_set_moltexp(ch, char_get_moltexp(ch) - cost)
    send_to_char(
        g,
        ch,
        "Your body evolves to make better use of the way it is now, and you feel that {} @D[{}@D: @Y+{}@D]@n\r\n",
        it.felt,
        it.label,
        add_commas(gain),
    )


# a skill entry's kind, as the C++ compares it (the enum made a one-flag set)
_JUST_SKILL = flag_set(skill_kind, [skill_kind.skill])

_PERFECTABLE = (464, 441, 444, 475, 474, 476, 488, 472, 485, 442, 510, 533)


def perf_skill(skill: int) -> bool:
    """Whether a perfection can be chosen for the skill."""
    return skill in _PERFECTABLE


def _perfection_types(g: GameWorld, ch: char_data) -> None:
    send_to_char(g, ch, "@WType @G1@D: @wOver Charged@n\r\n")
    send_to_char(g, ch, "@WType @G2@D: @wAccurate@n\r\n")
    send_to_char(g, ch, "@WType @G3@D: @wEfficient@n\r\n")


# what perfecting a skill each way does, from type 1
_PERFECTIONS = (
    "so that you can over charge it!",
    "so that you have supreme accuracy with it!",
    "so that you require a lower minimum charge for it!",
)


@ported("do_perf")
def do_perf(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if char_is_npc(ch) or char_get_admlevel(ch) > 0:
        send_to_char(g, ch, "I don't think so.\r\n")
        return
    if not arg or not arg2:
        _perfection_types(g, ch)
        send_to_char(g, ch, "Syntax: perfect (skillname) (type 1/2/or 3)\r\n")
        return
    if len(arg) < 4:
        send_to_char(g, ch, "The skill name should be longer than 3 characters...\r\n")
        return
    # the first skill whose name has arg in it
    part = until_nul(arg)
    skill = next(
        (
            i
            for i in range(SKILL_TABLE_SIZE)
            if g.spell_info[i].skilltype == _JUST_SKILL and part in g.spell_info[i].name
        ),
        None,
    )
    if skill is None:
        send_to_char(g, ch, "The skill {} doesn't exist.\r\n", arg)
        return
    if not char_get_skill(ch, skill):
        send_to_char(g, ch, "You don't know {}.\r\n", arg)
        return
    if char_get_skill(ch, skill) < 100:
        send_to_char(g, ch, "You have not mastered the skill {} and thus can't perfect it.\r\n", arg)
        return
    if char_get_skills_perf(ch, skill) > 0:
        send_to_char(g, ch, "You have already mastered the skill {} and chosen how to perfect it.\r\n", arg)
        return
    if not perf_skill(skill):
        send_to_char(g, ch, "You can't perfect that type of skill.\r\n")
        return
    type_ = parse_int(arg2)
    if type_ < 1 or type_ > 3:
        _perfection_types(g, ch)
        send_to_char(g, ch, "@RType must be a number between 1 and 3.@n\r\n")
        return
    send_to_char(g, ch, "You perfect the skill {} {}\r\n", g.spell_info[skill].name, _PERFECTIONS[type_ - 1])
    char_set_skills_perf(ch, skill, type_)


@ported("do_gold")
def do_gold(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_get_gold(ch) == 0:
        send_to_char(g, ch, "You're broke!\r\n")
    elif char_get_gold(ch) == 1:
        send_to_char(g, ch, "You have one little zenni.\r\n")
    else:
        send_to_char(g, ch, "You have {:d} zenni.\r\n", char_get_gold(ch))


# An android's model and version, the first flag it has; failing them all, the last (None fits anyone).
_ANDROID_MODELS: tuple[tuple[player_flag | None, str], ...] = (
    (player_flag.absorb, "@CAbsorption"),
    (player_flag.repair, "@GSelf Repairing"),
    (player_flag.sensem, "@RSensor Equiped"),
    (None, "@WNone"),
)
_ANDROID_VERSIONS: tuple[tuple[player_flag | None, str], ...] = (
    (player_flag.trans1, "Beta 1.0"),
    (player_flag.trans2, "ANS 2.0"),
    (player_flag.trans3, "ANS 3.0"),
    (player_flag.trans4, "ANS 4.0"),
    (player_flag.trans5, "ANS 5.0"),
    (player_flag.trans6, "ANS 6.0"),
    (None, "Alpha 0.5"),
)


def _first_flagged(ch: char_data, rows: Sequence[tuple[player_flag | None, str]]) -> str:
    return next(name for flag, name in rows if flag is None or char_plr_flagged(ch, flag))


def _asks_for(view: str, arg: str) -> bool:
    """Whether arg is part of view's name, in lower case or with a capital."""
    capital = view[0].upper() + view[1:]
    return arg in view or arg in capital


@ported("do_score")
def do_score(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    arg, _ = take_arg(argument)

    all_ = not arg
    personal = not all_ and _asks_for("personal", arg)
    health = not all_ and not personal and _asks_for("health", arg)
    stats = not all_ and not personal and not health and _asks_for("statistics", arg)
    other = not all_ and not personal and not health and not stats and _asks_for("other", arg)
    if not all_ and not personal and not health and not stats and not other:
        send_to_char(g, ch, "Syntax: score, or... score (personal, health, statistics, other)\r\n")
        return

    if all_ or personal:
        send_to_char(
            g, ch, "  @cO@D-----------------------------[  @cPersonal  @D]-----------------------------@cO@n\n"
        )
        send_to_char(
            g, ch, "  @D|  @CName@D: @W{:>15}@D,   @CTitle@D: @W{:<38}@D|@n\n", char_get_name(ch), char_get_title(ch)
        )
        if char_is_android(ch):
            send_to_char(
                g,
                ch,
                "  @D| @CModel@D: {:>15}@D,    @CUGP@D: @G{:>15}@D,  @CVersion@D: @r{:<12}@D|@n\n",
                _first_flagged(ch, _ANDROID_MODELS),
                add_commas(char_get_upgrade(ch)),
                _first_flagged(ch, _ANDROID_VERSIONS),
            )
        send_to_char(
            g,
            ch,
            "  @D|  @CRace@D: @W{:>10}@D,  @CSensei@D: @W{:>15}@D,     @CArt@D: @W{:<17}@D|@n\n",
            char_true_race_name(ch),
            char_sensei_name(ch),
            char_sensei_style(ch),
        )
        hei = str_format("{:d}cm", get_measure(ch, char_get_pc_height(g, ch), 0))
        wei = str_format("{:d}kg", get_measure(ch, 0, char_get_pc_weight(g, ch)))
        send_to_char(
            g,
            ch,
            "  @D|   @CAge@D: @W{:>10}@D,  @CHeight@D: @W{:>15}@D,  @CWeight@D: @W{:<17}@D|@n\n",
            add_commas(char_get_age_years(g, ch)),
            hei,
            wei,
        )
        send_to_char(
            g,
            ch,
            "  @D|@CGender@D: @W{:>10}@D,  @C  Size@D: @W{:>15}@D,  @C Align@D: @W{:<17}@D|@n\n",
            genders[int(char_get_sex(ch))],
            size_names[get_size(ch)],
            disp_align(ch),
        )
    if all_ or health:
        send_to_char(
            g, ch, "  @cO@D-----------------------------@D[   @cHealth   @D]-----------------------------@cO@n\n"
        )
        send_to_char(g, ch, "                 @D<@rPowerlevel@D>          <@BKi@D>             <@GStamina@D>@n\n")
        send_to_char(
            g,
            ch,
            "    @wCurrent   @D-[@R{:<16}@D]-[@R{:<16}@D]-[@R{:<16}@D]@n\n",
            add_commas(getCurPL(g, ch)),
            add_commas(getCurKI(g, ch)),
            add_commas(getCurST(g, ch)),
        )
        send_to_char(
            g,
            ch,
            "    @wMaximum   @D-[@r{:<16}@D]-[@r{:<16}@D]-[@r{:<16}@D]@n\n",
            add_commas(getEffMaxPL(g, ch)),
            add_commas(getMaxKI(g, ch)),
            add_commas(getMaxST(g, ch)),
        )
        send_to_char(
            g,
            ch,
            "    @wBase      @D-[@m{:<16}@D]-[@m{:<16}@D]-[@m{:<16}@D]@n\n",
            add_commas(getEffBasePL(g, ch)),
            add_commas(getEffBaseKI(g, ch)),
            add_commas(getEffBaseST(g, ch)),
        )
        if not char_is_android(ch):
            send_to_char(
                g,
                ch,
                "    @wLife Force@D-[@C{:>16}@D{}@c{:>16}@D]- @wLife Percent@D-[@Y{:>3d}{}@D]@n\n",
                add_commas(getCurLF(g, ch) if getCurLF(g, ch) > 0 else 0),
                "/",
                add_commas(getMaxLF(g, ch)),
                char_get_lifeperc(ch),
                "%",
            )
    if all_ or stats:
        send_to_char(
            g, ch, "  @cO@D-----------------------------@D[ @cStatistics @D]-----------------------------@cO@n\n"
        )
        send_to_char(
            g,
            ch,
            "      @D<@wCharacter Level@D: @w{:<3d}@D> <@wRPP@D: @w{:<3d}@D> <@wRPP Bank@D: @w{:<3d}@D>@n\n",
            char_get_level(ch),
            char_get_rp(ch),
            char_get_rbank(ch),
        )
        send_to_char(
            g,
            ch,
            "      @D<@wSpeed Index@D: @w{:<15}@D> <@wArmor Index@D: @w{:<15}@D>@n\n",
            add_commas(int(char_get_speedi(g, ch))),
            add_commas(char_get_armor(ch)),
        )
        send_to_char(
            g,
            ch,
            "    @D[    @RStrength@D|@G{:>2d} ({:>3d})@D] [     @YAgility@D|@G{:>2d} ({:>3d})@D] [      @BSpeed@D|@G{:>2d} ({:>3d})@D]@n\n",
            char_get_real_abils_str(ch),
            char_get_aff_abils_str(ch),
            char_get_real_abils_dex(ch),
            char_get_aff_abils_dex(ch),
            char_get_real_abils_cha(ch),
            char_get_aff_abils_cha(ch),
        )
        send_to_char(
            g,
            ch,
            "    @D[@gConstitution@D|@G{:>2d} ({:>3d})@D] [@CIntelligence@D|@G{:>2d} ({:>3d})@D] [     @MWisdom@D|@G{:>2d} ({:>3d})@D]@n\n",
            char_get_real_abils_con(ch),
            char_get_aff_abils_con(ch),
            char_get_real_abils_intel(ch),
            char_get_aff_abils_intel(ch),
            char_get_real_abils_wis(ch),
            char_get_aff_abils_wis(ch),
        )
    if all_ or other:
        send_to_char(
            g, ch, "  @cO@D-----------------------------@D[   @cOther    @D]-----------------------------@cO@n\n"
        )
        send_to_char(g, ch, "                @D<@YZenni@D>                 <@rInventory Weight@D>@n\n")
        send_to_char(
            g,
            ch,
            "      @D[   @CCarried@D| @W{:<15}@D] [   @CCarried@D| @W{:<15}@D]@n\n",
            add_commas(char_get_gold(ch)),
            add_commas(getCurCarriedWeight(ch)),
        )
        send_to_char(
            g,
            ch,
            "      @D[      @CBank@D| @W{:<15}@D] [ @CMax Carry@D| @W{:<15}@D]@n\n",
            add_commas(char_get_bank_gold(ch)),
            add_commas(getMaxCarryWeight(g, ch)),
        )
        send_to_char(g, ch, "      @D[ @CMax Carry@D| @W{:<15}@D]@n\n", add_commas(char_gold_carry(ch)))
        send_to_char(g, ch, "      @D[  @CInterest@D| @W{:<15}@D]\n", add_commas(char_get_bank_interest(ch)))
        if char_is_arlian(ch):
            send_to_char(g, ch, "                             @D<@GEvolution @D>@n\n")
            send_to_char(
                g,
                ch,
                "      @D[ @CEvo Level@D| @W{:<15d}@D] [   @CEvo Exp@D| @W{:<15}@D]\n",
                char_get_moltlevel(ch),
                add_commas(char_get_moltexp(ch)),
            )
            send_to_char(g, ch, "      @D[ @CThreshold@D| @W{:<15}@D]@n\n", add_commas(molt_threshold(ch)))
        if char_get_level(ch) < 100:
            send_to_char(g, ch, "                             @D<@gAdvancement@D>@n\n")
            send_to_char(
                g,
                ch,
                "      @D[@CExperience@D| @W{:<15}@D] [@CNext Level@D| @W{:<15}@D]@n\n",
                add_commas(char_get_exp(ch)),
                add_commas(level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch)),
            )
            send_to_char(g, ch, "      @D[  @CRpp Cost@D| @W{:<15d}@D]@n\n", rpp_to_level(ch))
        played = char_get_time_played(ch)
        send_to_char(
            g,
            ch,
            "\n     @D<@wPlayed@D: @yYears @D(@W{:>2d}@D) @yWeeks @D(@W{:>2d}@D) @yDays @D(@W{:>2d}@D) @yHours @D(@W{:>2d}@D) @yMinutes @D(@W{:>2d}@D)>@n\n",
            cdiv(int32(played), 31536000),
            int32(cdiv(cmod(played, 31536000), 604800)),
            int32(cdiv(cmod(played, 604800), 86400)),
            int32(cdiv(cmod(played, 86400), 3600)),
            int32(cdiv(cmod(played, 3600), 60)),
        )
    send_to_char(g, ch, "  @cO@D------------------------------------------------------------------------@cO@n\n")


# A transformation a race may be in: the flag, another it needs as well, and its name.
type _transformation = tuple[player_flag, player_flag | None, str]

# Rillao: transloc, add new transes here
_HUMAN_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, None, "@CSuper Human First"),
    (player_flag.trans2, None, "@CSuper Human Second"),
    (player_flag.trans3, None, "@CSuper Human Third"),
    (player_flag.trans4, None, "@CSuper Human Fourth"),
)
_SAIYAN_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, player_flag.fpssj, "@YFull Powered @CSuper Saiyan"),
    (player_flag.trans1, None, "@CSuper Saiyan First"),
    (player_flag.trans2, None, "@CSuper Saiyan Second"),
    (player_flag.trans3, None, "@CSuper Saiyan Third"),
    (player_flag.trans4, None, "@CSuper Saiyan Fourth"),
    (player_flag.oozaru, None, "@COozaru"),
)
_LEGENDARY_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, player_flag.fpssj, "@YFull Powered @CSuper Saiyan"),
    (player_flag.trans1, None, "@CSuper Saiyan First"),
    (player_flag.trans2, None, "@YLegendary @CSuper Saiyan"),
    (player_flag.oozaru, None, "@COozaru"),
)
_NAMEK_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, None, "@CSuper Namek First"),
    (player_flag.trans2, None, "@CSuper Namek Second"),
    (player_flag.trans3, None, "@CSuper Namek Third"),
    (player_flag.trans4, None, "@CSuper Namek Fourth"),
)
_ICER_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, None, "@CTransform First"),
    (player_flag.trans2, None, "@CTransform Second"),
    (player_flag.trans3, None, "@CTransform Third"),
    (player_flag.trans4, None, "@CTransform Fourth"),
)
_KONATSU_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, None, "@CShadow First"),
    (player_flag.trans2, None, "@CShadow Second"),
    (player_flag.trans3, None, "@CShadow Third"),
    (player_flag.trans4, None, "@CShadow Fourth"),
)
_MUTANT_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, None, "@CMutate First"),
    (player_flag.trans2, None, "@CMutate Second"),
    (player_flag.trans3, None, "@CMutate Third"),
)
_BIO_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, None, "@CMature"),
    (player_flag.trans2, None, "@CSemi-perfect"),
    (player_flag.trans3, None, "@CPerfect"),
    (player_flag.trans4, None, "@CSuper Perfect"),
)
_ANDROID_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, None, "@CSeries 1.0"),
    (player_flag.trans2, None, "@CSeries 2.0"),
    (player_flag.trans3, None, "@CSeries 3.0"),
    (player_flag.trans4, None, "@CSeries 4.0"),
    (player_flag.trans5, None, "@CSeries 5.0"),
    (player_flag.trans6, None, "@CSeries 6.0"),
)
_MAJIN_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, None, "@CAffinity"),
    (player_flag.trans2, None, "@CSuper"),
    (player_flag.trans3, None, "@CTrue"),
)
_TRUFFLE_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, None, "@CAscend First"),
    (player_flag.trans2, None, "@CAscend Second"),
    (player_flag.trans3, None, "@CAscend Third"),
)
_KAI_FORMS: tuple[_transformation, ...] = (
    (player_flag.trans1, None, "@CMystic First"),
    (player_flag.trans2, None, "@CMystic Second"),
    (player_flag.trans3, None, "@CMystic Third"),
)


def _full_saiyan(ch: char_data) -> bool:
    return (char_is_saiyan(ch) or char_is_halfbreed(ch)) and not char_plr_flagged(ch, player_flag.lssj)


def _legendary(ch: char_data) -> bool:
    return char_is_saiyan(ch) and char_plr_flagged(ch, player_flag.lssj)


# In this order; a hoshijin's forms are its star phases, and are told apart below.
_RACE_FORMS: tuple[tuple[Callable[[char_data], bool], tuple[_transformation, ...]], ...] = (
    (char_is_human, _HUMAN_FORMS),
    (_full_saiyan, _SAIYAN_FORMS),
    (_legendary, _LEGENDARY_FORMS),
    (char_is_namek, _NAMEK_FORMS),
    (char_is_icer, _ICER_FORMS),
    (char_is_konatsu, _KONATSU_FORMS),
    (char_is_mutant, _MUTANT_FORMS),
    (char_is_bio, _BIO_FORMS),
    (char_is_android, _ANDROID_FORMS),
    (char_is_majin, _MAJIN_FORMS),
    (char_is_truffle, _TRUFFLE_FORMS),
    (char_is_kai, _KAI_FORMS),
)


def _current_form(ch: char_data, vict: char_data) -> str:
    """The form's name, with its colour; "@wNone" for none. Races are told apart in this order, a hoshijin's star
    phases first."""
    if char_is_hoshijin(vict):
        if char_get_mimic(vict) != 0 and vict is not ch:
            return "@wNone"
        return (
            "@CBirth Phase"
            if char_get_starphase(vict) == 1
            else "@CLife Phase"
            if char_get_starphase(vict) == 2
            else "@wNone"
        )
    forms = next((f for is_, f in _RACE_FORMS if is_(vict)), None)
    if forms is None:
        return "@wNone"
    return next(
        (
            name
            for flag, also, name in forms
            if char_plr_flagged(vict, flag) and (also is None or char_plr_flagged(vict, also))
        ),
        "@wNone",
    )


def trans_check(g: GameWorld, ch: char_data, vict: char_data) -> None:
    send_to_char(g, ch, "         @cCurrent Transformation@D: {}@n\r\n", _current_form(ch, vict))


# What status says of the body, a section at a time, each line by the first row it fits.
# A limb: its label, index, the flag a sound limb isn't cybernetic by, and the cybernetic flag.
_LIMBS: tuple[tuple[str, int, player_flag, player_flag], ...] = (
    ("Right Arm   ", 0, player_flag.crarm, player_flag.crarm),
    ("Left Arm    ", 1, player_flag.clarm, player_flag.clarm),
    ("Right Leg   ", 2, player_flag.clarm, player_flag.crleg),  # quirk: a sound right leg is the left arm's
    ("Left Leg    ", 3, player_flag.clleg, player_flag.clleg),
)


def _appendages_status(g: GameWorld, ch: char_data) -> None:
    if char_plr_flagged(ch, player_flag.head):
        send_to_char(g, ch, "            @D[@cHead        @D: @GHave.          @D]@n\r\n")
    else:
        send_to_char(g, ch, "            @D[@cHead        @D: @rMissing.         @D]@n\r\n")

    for label, index, healthy_flag, cyber_flag in _LIMBS:
        condition = char_get_limb_condition(ch, index)
        if condition >= 50 and not char_plr_flagged(ch, healthy_flag):
            send_to_char(g, ch, "            @D[@c{}@D: @G{:>2d}%@D/@g100%        @D]@n\r\n", label, condition)
        elif condition > 0 and not char_plr_flagged(ch, cyber_flag):
            send_to_char(g, ch, "            @D[@c{}@D: @rBroken @y{:>2d}%@D/@g100% @D]@n\r\n", label, condition)
        elif condition > 0:
            send_to_char(g, ch, "            @D[@c{}@D: @cCybernetic @G{:>2d}%@D/@G100%@D]@n\r\n", label, condition)
        else:
            send_to_char(g, ch, "            @D[@c{}@D: @rMissing.         @D]@n\r\n", label)

    tail: player_flag | None = None
    if char_is_saiyan(ch) or char_is_halfbreed(ch):
        tail = player_flag.stail
    elif char_is_icer(ch) or char_is_bio(ch):
        tail = player_flag.tail
    if tail is not None:
        if char_plr_flagged(ch, tail):
            send_to_char(g, ch, "            @D[@cTail        @D: @GHave.            @D]@n\r\n")
        else:
            send_to_char(g, ch, "            @D[@cTail        @D: @rMissing.         @D]@n\r\n")
    send_to_char(g, ch, "\r\n")


# A ladder: the first rung whose least the value reaches says it, or else the last word.
type _rung = tuple[int, str]


def _climb(g: GameWorld, ch: char_data, value: int, rungs: Sequence[_rung], otherwise: str) -> None:
    says = next((s for least, s in rungs if value >= least), otherwise)
    if says:
        send_to_char(g, ch, "{}", says)


_HUNGER_RUNGS: tuple[_rung, ...] = (
    (48, "         You are full.\r\n"),
    (40, "         You are nearly full.\r\n"),
    (30, "         You are not hungry.\r\n"),
    (21, "         You wouldn't mind a snack.\r\n"),
    (15, "         You are slightly hungry.\r\n"),
    (10, "         You are partially hungry.\r\n"),
    (5, "         You are really hungry.\r\n"),
    (2, "         You are extremely hungry.\r\n"),
    (0, "         You are starving!\r\n"),
)
_THIRST_RUNGS: tuple[_rung, ...] = (
    (48, "         You are not thirsty.\r\n"),
    (40, "         You are nearly quenched.\r\n"),
    (30, "         You are not thirsty.\r\n"),
    (21, "         You wouldn't mind a drink.\r\n"),
    (15, "         You are slightly thirsty.\r\n"),
    (10, "         You are partially thirsty.\r\n"),
    (5, "         You are really thirsty.\r\n"),
    (2, "         You are extremely thirsty.\r\n"),
    (0, "         You are dehydrated!\r\n"),
)
_RELAX_RUNGS: tuple[_rung, ...] = (
    (465, "You are far too at ease to train hard like you should. Get out of the house more often.\r\n"),
    (233, "You are too at ease to train hard like you should. Get out of the house more often.\r\n"),
    (117, "You are a bit at ease and your training suffers. Get out of the house more often.\r\n"),
)
_DRUNK_RUNGS: tuple[_rung, ...] = (
    (16, "You are extremely drunk.\r\n"),
    (11, "You are pretty drunk.\r\n"),
    (5, "You are drunk.\r\n"),
    (1, "You have an alcoholic buzz.\r\n"),
)


class _flag_kind(Enum):
    plr = auto()
    aff = auto()
    prf = auto()
    affected = auto()
    spell = auto()


# A line said when a flag is set: a player_flag for plr, a pref_flag for prf, an aff_flag for aff and affected, a
# spell number for spell.
type _flag_line = tuple[_flag_kind, player_flag | pref_flag | aff_flag | int, str]


def _has_flag(g: GameWorld, ch: char_data, kind: _flag_kind, flag: player_flag | pref_flag | aff_flag | int) -> bool:
    match kind:
        case _flag_kind.plr:
            assert isinstance(flag, player_flag)
            return char_plr_flagged(ch, flag)
        case _flag_kind.aff:
            assert isinstance(flag, aff_flag)
            return char_aff_flagged(ch, flag)
        case _flag_kind.prf:
            assert isinstance(flag, pref_flag)
            return char_prf_flagged(g, ch, flag)
        case _flag_kind.affected:
            assert isinstance(flag, aff_flag)
            return is_affected(ch, flag)
        case _flag_kind.spell:
            assert isinstance(flag, int)
            return affected_by_spell(ch, flag)


def _say_flags(g: GameWorld, ch: char_data, lines: Sequence[_flag_line]) -> None:
    for kind, flag, says in lines:
        if _has_flag(g, ch, kind, flag):
            send_to_char(g, ch, "{}", says)


_PREFERENCES: tuple[tuple[int, str], ...] = (
    (0, "         You preferred a balanced form of fighting.\r\n"),
    (PREFERENCE_KI, "         You preferred a ki dominate form of fighting.\r\n"),
    (PREFERENCE_WEAPON, "         You preferred a weapon dominate form of fighting.\r\n"),
    (PREFERENCE_H2H, "         You preferred a body dominate form of fighting.\r\n"),
    (PREFERENCE_THROWING, "         You preferred a throwing dominate form of fighting.\r\n"),
)


def _hair_word(ch: char_data) -> str:
    """What one's "hair" is, by race."""
    if char_is_demon(ch) or char_is_icer(ch):
        return "horns are"
    if char_is_majin(ch):
        return "forelock is"
    if char_is_namek(ch):
        return "antennae are"
    return "hair is"


_FORGET_LEVELS = name_table(
    (
        "@GRemembered Well@n",
        "@GRemembered Well Enough@n",
        "@RGetting Foggy@n",
        "@RHalf Forgotten@n",
        "@rAlmost Forgotten@n",
        "@rForgotten@n",
    )
)


def _info_status(g: GameWorld, ch: char_data) -> None:
    send_to_char(g, ch, "         @D--------------------@D[@GInfo@D]---------------------@n\r\n")
    trans_check(g, ch, ch)
    send_to_char(g, ch, "         You have died {:d} times.\r\n", char_get_dcount(ch))
    if char_plr_flagged(ch, player_flag.noshout):
        send_to_char(g, ch, "         You have been @rmuted@n on public channels.\r\n")
    if char_get_in_room(ch) == room_vnum(9):
        send_to_char(g, ch, "         You are in punishment hell, so sad....\r\n")
    if not char_prf_flagged(g, ch, pref_flag.hints):
        send_to_char(g, ch, "         You have hints turned off.\r\n")
    if char_get_lastpl(ch) < g.NEWSUPDATE:
        send_to_char(g, ch, "         Check the 'news', it has been updated recently.\r\n")
    if has_mail(g, char_get_idnum(ch)):
        send_to_char(g, ch, "         Check your mail at the nearest postmaster.\r\n")
    if char_prf_flagged(g, ch, pref_flag.hide):
        send_to_char(g, ch, "         You are hidden from who and ooc.\r\n")
    if char_get_voice(ch):
        send_to_char(g, ch, "         Your voice desc: '{}'\r\n", char_get_voice(ch))

    feature = char_get_distfea(ch)
    if feature == DISTFEA_EYE:
        send_to_char(g, ch, "         Your eyes are your most distinctive feature.\r\n")
    preference = next((s for p, s in _PREFERENCES if p == char_get_preference(ch)), None)
    if preference is not None:
        send_to_char(g, ch, "{}", preference)
    if feature == DISTFEA_HAIR:
        send_to_char(g, ch, "         Your {} your most distinctive feature.\r\n", _hair_word(ch))
    if feature == DISTFEA_SKIN:
        send_to_char(g, ch, "         Your skin is your most distinctive feature.\r\n")
    if feature == DISTFEA_HEIGHT:
        send_to_char(g, ch, "         Your height is your most distinctive feature.\r\n")
    if feature == DISTFEA_WEIGHT:
        send_to_char(g, ch, "         Your weight is your most distinctive feature.\r\n")

    scouter = char_get_equipment(ch, WEAR_EYE)
    if scouter is not None:
        if obj_get_scoutfreq(scouter) == 0:
            obj_set_scoutfreq(scouter, 1)
        send_to_char(g, ch, "         Your scouter is on frequency @G{:d}@n\r\n", obj_get_scoutfreq(scouter))
    if char_get_charge(ch) > 0:
        send_to_char(g, ch, "         You have @C{}@n ki charged.\r\n", add_commas(char_get_charge(ch)))
    if char_get_kaioken(ch) > 0:
        send_to_char(g, ch, "         You are focusing Kaioken x {:d}.\r\n", char_get_kaioken(ch))
    if char_aff_flagged(ch, aff_flag.sanctuary):
        send_to_char(
            g, ch, "         You are surrounded by a barrier @D(@Y{}@D)@n\r\n", add_commas(char_get_barrier(ch))
        )
    if char_aff_flagged(ch, aff_flag.fireshield):
        send_to_char(g, ch, "         You are surrounded by flames!@n\r\n")
    if char_get_suppression(ch) > 0:
        send_to_char(g, ch, "         You are suppressing current PL to {:d}.\r\n", char_get_suppression(ch))
    if char_is_majin(ch):
        send_to_char(g, ch, "         You have ingested {:d} people.\r\n", char_get_absorbs(ch))
    if char_is_bio(ch):
        send_to_char(g, ch, "         You have {:d} absorbs left.\r\n", char_get_absorbs(ch))
    send_to_char(g, ch, "         You have {} colored aura.\r\n", aura_types[char_get_aura(ch)])

    if char_get_level(ch) >= 100:
        send_to_char(g, ch, "         Your strengths are potentially limitless.\r\n")
    elif (char_is_android(ch) and char_plr_flagged(ch, player_flag.absorb)) or (
        not char_is_android(ch) and not char_is_bio(ch) and not char_is_majin(ch)
    ):
        send_to_char(g, ch, "         @R{}@n to SC a stat this level.\r\n", add_commas(calc_soft_cap(ch)))
    else:
        send_to_char(g, ch, "         @R{}@n in PL/KI/ST combined to SC this level.\r\n", add_commas(calc_soft_cap(ch)))

    if char_get_forgeting(ch) != 0:
        send_to_char(
            g,
            ch,
            "         @MForgetting @D[@m{} - {}@D]@n\r\n",
            g.spell_info[char_get_forgeting(ch)].name,
            _FORGET_LEVELS[char_get_forgetcount(ch)],
        )
    else:
        send_to_char(g, ch, "         @MForgetting @D[@mNothing.@D]@n\r\n")

    if char_get_skill(ch, SKILL_DAGGER) > 0:
        if char_get_backstabcool(ch) > 0:
            send_to_char(g, ch, "         @yYou can't preform a backstab yet.@n\r\n")
        else:
            send_to_char(g, ch, "         @YYou can backstab.@n\r\n")
    if char_get_feature(ch):
        send_to_char(g, ch, "         Extra Feature: @C{}@n\r\n", char_get_feature(ch))
    if char_get_rdisplay(ch) and char_get_rdisplay(ch) != "Empty":
        send_to_char(g, ch, "         Room Display: @C...{}@n\r\n", char_get_rdisplay(ch))


# A mutant's mutations and a bio-android's genes, by genome (1 up)
_MUTATIONS = (
    "Extreme Speed",
    "Increased Cell Regeneration",
    "Extreme Reflexes",
    "Infravision",
    "Natural Camo",
    "Limb Regen",
    "Poisonous (you can use the bite attack)",
    "Rubbery Body",
    "Innate Telepathy",
    "Natural Energy",
)
_GENES = ("Human", "Saiyan", "Namek", "Icer", "Truffle", "Arlian", "Kai", "Konatsu")


def _genome_status(g: GameWorld, ch: char_data, heading: str, names: Sequence[str], suffix: str) -> None:
    send_to_char(g, ch, "{}", heading)
    for i in (0, 1):
        genome = char_get_genome(ch, i)
        if 1 <= genome <= len(names):
            send_to_char(g, ch, "  {}{}.\r\n", names[genome - 1], suffix)


_STEALTH_LINES: tuple[_flag_line, ...] = (
    (_flag_kind.plr, player_flag.eyec, "Your eyes are closed.\r\n"),
    (_flag_kind.aff, aff_flag.sneak, "You are prepared to sneak where ever you go.\r\n"),
    (_flag_kind.plr, player_flag.disguised, "You have disguised your facial features.\r\n"),
    (_flag_kind.aff, aff_flag.flying, "You are flying.\r\n"),
    (_flag_kind.plr, player_flag.piloting, "You are busy piloting a ship.\r\n"),
)
_READY_LINES: tuple[_flag_line, ...] = (
    (_flag_kind.aff, aff_flag.zanzoken, "You are prepared to zanzoken.\r\n"),
    (_flag_kind.aff, aff_flag.hass, "Your arms are moving fast.\r\n"),
    (_flag_kind.aff, aff_flag.infuse, "Your ki will be infused in your next physical attack.\r\n"),
    (_flag_kind.plr, player_flag.tailhide, "Your tail is hidden!\r\n"),
    (_flag_kind.plr, player_flag.nogrow, "Your tail is no longer regrowing!\r\n"),
    (_flag_kind.affected, aff_flag.special_pose, "You are feeling confident from your pose earlier.\r\n"),
    (_flag_kind.affected, aff_flag.hydrozap, "You are effected by Kanso Suru.\r\n"),
)
_AFFLICTION_LINES: tuple[_flag_line, ...] = (
    (_flag_kind.aff, aff_flag.knocked, "You have been knocked unconcious!\r\n"),
    (_flag_kind.aff, aff_flag.invisible, "You are invisible.\r\n"),
    (_flag_kind.aff, aff_flag.detect_invis, "You are sensitive to the presence of invisible things.\r\n"),
    (_flag_kind.aff, aff_flag.mbreak, "Your mind has been broken!\r\n"),
    (_flag_kind.aff, aff_flag.wither, "You've been withered! You feel so weak...\r\n"),
    (_flag_kind.aff, aff_flag.shocked, "Your mind has been shocked!\r\n"),
    (_flag_kind.aff, aff_flag.charm, "You have been charmed!\r\n"),
    (_flag_kind.spell, SPELL_MAGE_ARMOR, "You feel protected.\r\n"),
    (_flag_kind.aff, aff_flag.infravision, "You can see in darkness with infravision.\r\n"),
    (_flag_kind.prf, pref_flag.summonable, "You are summonable by other players.\r\n"),
    (_flag_kind.aff, aff_flag.detect_align, "You see into the hearts of others.\r\n"),
    (_flag_kind.aff, aff_flag.detect_magic, "You are sensitive to the magical nature of things.\r\n"),
    (_flag_kind.aff, aff_flag.spirit, "You have died and are part of the SPIRIT world!\r\n"),
    (_flag_kind.prf, pref_flag.nogive, "You are not accepting items being handed to you right now.\r\n"),
    (_flag_kind.aff, aff_flag.ethereal, "You are ethereal and cannot interact with normal space!\r\n"),
)

# What lasting effects are told, by their skill's name: the text before " (n Mud Hours)"
_AFFECT_LINES: tuple[tuple[str, str], ...] = (
    ("runic", "Your Kenaz rune is still in effect!"),
    ("punch", "Your Algiz rune is still in effect!"),
    ("knee", "Your Oagaz rune is still in effect!"),
    ("slam", "Your Wunjo rune is still in effect!"),
    ("heeldrop", "Your Purisaz rune is still in effect!"),
    ("special beam cannon", "Your Laguz rune is still in effect!"),
    ("might", "Your muscles are pumped!"),
    ("flex", "You are more agile right now!"),
    ("bless", "You have been blessed!"),
    ("curse", "You have been cursed!"),
    ("healing glow", "You have a healing glow enveloping your body!"),
    ("genius", "You are smarter right now!"),
    ("enlighten", "You are wiser right now!"),
    ("yoikominminken", "You have been lulled to sleep!"),
    ("solar flare", "You have been blinded!"),
    ("spirit control", "You have full control of your spirit!"),
    ("!UNUSED!", "You feel poison burning through your blood!"),
    ("tough skin", "You have toughened skin right now!"),
    ("poison", "You have been poisoned!"),
    ("warp pool", "Weakened State!"),
    ("dark metamorphosis", "Your Dark Metamorphosis is still in effect."),
    ("hayasa", "Your body has been infused to move faster!"),
)


def _affects_status(g: GameWorld, ch: char_data) -> None:
    """Each effect is told once for a run of affects of its skill."""
    lasttype = 0
    for aff in char_affects(ch):
        name = skill_name(g, aff.type)
        says = next((s for skill, s in _AFFECT_LINES if str_eq_nocase(name, skill)), None)
        if says is not None and aff.type != lasttype:
            lasttype = aff.type
            send_to_char(g, ch, "{} ({:>2d} Mud Hours)\r\n", says, aff.duration + 1)


def _sleep_status(g: GameWorld, ch: char_data) -> None:
    sleep = char_get_sleeptime(ch)

    if char_get_bonuses(ch, BONUS_INSOMNIAC):
        send_to_char(g, ch, "You can not sleep.\r\n")
    elif sleep > 6 and char_get_position(ch) != POS_SLEEPING:
        send_to_char(g, ch, "You are well rested.\r\n")
    elif sleep > 6:
        send_to_char(g, ch, "You are getting the rest you need.\r\n")
    elif sleep > 4:
        send_to_char(g, ch, "You are rested.\r\n")
    elif sleep > 2:
        send_to_char(g, ch, "You are not sleepy.\r\n")
    elif sleep >= 1:
        send_to_char(g, ch, "You are getting a little sleepy.\r\n")
    elif sleep == 0:
        send_to_char(g, ch, "You could sleep at any time.\r\n")


_POSITIONS = {
    POS_DEAD: "You are DEAD!\r\n",
    POS_MORTALLYW: "You are mortally wounded! You should seek help!\r\n",
    POS_INCAP: "You are incapacitated, slowly fading away...\r\n",
    POS_STUNNED: "You are stunned! You can't move!\r\n",
    POS_SLEEPING: "You are sleeping.\r\n",
    POS_RESTING: "You are resting.\r\n",
    POS_SITTING: "You are sitting.\r\n",
    POS_STANDING: "You are standing.\r\n",
}


def _position_status(g: GameWorld, ch: char_data) -> None:
    pos = char_get_position(ch)
    if pos == POS_FIGHTING:
        fighting = char_get_fighting(g, ch)
        send_to_char(
            g, ch, "You are fighting {}.\r\n", char_pers(g, fighting, ch) if fighting is not None else "thin air"
        )
    else:
        send_to_char(g, ch, _POSITIONS.get(pos, "You are floating.\r\n"))


def _condition_status(g: GameWorld, ch: char_data) -> None:
    send_to_char(g, ch, "\r\n@D<@b-------------------------@D[@BCondition@D]@b--------------------------@D>@n\r\n")
    _sleep_status(g, ch)
    _climb(g, ch, char_get_relax_count(ch), _RELAX_RUNGS, "")

    if char_get_mimic(ch) > 0:
        send_to_char(
            g,
            ch,
            "You are mimicing the general appearance of {} {}\r\n",
            AN(juggleRaceName(ch, False)),
            juggleRaceName(ch, False),
        )
    if char_is_mutant(ch):
        _genome_status(g, ch, "Your Mutations:\r\n", _MUTATIONS, "")
    if char_is_bio(ch):
        _genome_status(g, ch, "Your genes carry:\r\n", _GENES, " DNA")
    if char_get_genome(ch, 0) == 11:
        send_to_char(g, ch, "You have used kyodaika.\r\n")
    if char_prf_flagged(g, ch, pref_flag.noparry):
        send_to_char(g, ch, "You have decided not to parry attacks.\r\n")
    _position_status(g, ch)
    if has_group(g, ch):
        send_to_char(g, ch, "@GGroup Victories@D: @w{}@n\r\n", add_commas(char_get_combatexpertise(ch)))

    _say_flags(g, ch, _STEALTH_LINES)
    if char_get_powerattack(ch) > 0:
        send_to_char(g, ch, "You are playing @y'@Y{}@y'@n.\r\n", song_types[char_get_powerattack(ch)])
    _say_flags(g, ch, _READY_LINES)
    _climb(g, ch, char_get_conditions(g, ch, DRUNK), _DRUNK_RUNGS, "")
    _affects_status(g, ch)
    _say_flags(g, ch, _AFFLICTION_LINES)

    if char_get_regen(ch) > 0:
        send_to_char(g, ch, "Something is augmenting your regen rate by +{:d}%!\r\n", char_get_regen(ch))
    if char_get_asb(ch) > 0:
        send_to_char(g, ch, "Something is augmenting your auto-skill training rate by +{:d}%!\r\n", char_get_asb(ch))
    if char_get_raw_lifebonus(ch) > 0:
        send_to_char(g, ch, "Something is augmenting your Life Force Max by +{:d}%!\r\n", char_get_raw_lifebonus(ch))
    if char_plr_flagged(ch, player_flag.fishing):
        send_to_char(g, ch, "Current Fishing Pole Bonus @D[@C{:d}@D]@n\r\n", char_get_accuracy(ch))
    if char_plr_flagged(ch, player_flag.auralight):
        send_to_char(g, ch, "Aura Light is active.\r\n")


# The traits, bonuses then negatives, by number
_TRAITS = (
    "Thrifty     - -10% Shop Buy Cost and +10% Shop Sell Cost          ",
    "Prodigy     - +25% Experience Gained Until Level 80               ",
    "Quick Study - Character auto-trains skills faster                 ",
    "Die Hard    - Life Force's PL regen doubled, but cost is the same ",
    "Brawler     - Physical attacks do 20% more damage                 ",
    "Destroyer   - Damaged Rooms act as regen rooms for you            ",
    "Hard Worker - Physical activity bonuses + drains less stamina     ",
    "Healer      - Heal/First-aid/Vigor/Repair restore +10%            ",
    "Loyal       - +20% Experience When Grouped As Follower            ",
    "Brawny      - Strength gains +2 every 10 levels, Train STR + 75%  ",
    "Scholarly   - Intelligence gains +2 every 10 levels, Train INT + 75%",
    "Sage        - Wisdom gains +2 every 10 levels, Train WIS + 75%    ",
    "Agile       - Agility gains +2 every 10 levels, Train AGL + 75%   ",
    "Quick       - Speed gains +2 every 10 levels, Train SPD + 75%     ",
    "Sturdy      - Constitution +2 every 10 levels, Train CON + 75%    ",
    "Thick Skin  - -20% Physical and -10% ki dmg received              ",
    "Recipe Int. - Food cooked by you lasts longer/heals better        ",
    "Fireproof   - -50% Fire Dmg taken, -10% ki, immunity to burn      ",
    "Powerhitter - 15% critical hits will be x4 instead of x2          ",
    "Healthy     - 40% chance to recover from ill effects when sleeping",
    "Insomniac   - Can't Sleep. Immune to yoikominminken and paralysis ",
    "Evasive     - +15% to dodge rolls                                 ",
    "The Wall    - +20% chance to block                                ",
    "Accurate    - +20% chance to hit physical, +10% to hit with ki     ",
    "Energy Leech- -2% ki damage received for every 5 character levels,\n                  @cas long as you can take that ki to your charge pool.@D        ",
    "Good Memory - +2 Skill Slots initially, +1 every 20 levels after  ",
    # the negatives
    "Soft Touch  - Half damage for all hit locations                   ",
    "Late Sleeper- Can only wake automatically. 33% every hour if maxed",
    "Impulse Shop- +25% shop costs                                     ",
    "Sickly      - Suffer from harmful effects longer                  ",
    "Punching Bag- -15% to dodge rolls                                 ",
    "Pushover    - -20% block chance                                   ",
    "Poor D. Perc- -20% chance to hit with physical, -10% with ki       ",
    "Thin Skin   - +20% physical and +10% ki damage received           ",
    "Fireprone   - +50% Fire Dmg taken, +10% ki, always burned         ",
    "Energy Int. - +2% ki damage received for every 5 character levels,\n                  @rif you have ki charged you have 10% chance to lose   \n                  it and to take 1/4th damage equal to it.@D                    ",
    "Coward      - Can't Attack Enemy With 150% Your Powerlevel        ",
    "Arrogant    - Cannot Suppress                                     ",
    "Unfocused   - Charge concentration randomly breaks                ",
    "Slacker     - Physical activity drains more stamina               ",
    "Slow Learner- Character auto-trains skills slower                 ",
    "Masochistic - Defense Skills Cap At 75                            ",
    "Mute        - Can't use IC speech related commands                ",
    "Wimp        - Strength is capped at 45                            ",
    "Dull        - Intelligence is capped at 45                        ",
    "Foolish     - Wisdom is capped at 45                              ",
    "Clumsy      - Agility is capped at 45                             ",
    "Slow        - Speed is capped at 45                               ",
    "Frail       - Constitution capped at 45                           ",
    "Sadistic    - Half Experience Gained For Quick Kills              ",
    "Loner       - Can't Group with anyone, +5% train and +10% Phys    ",
    "Bad Memory  - -5 Skill Slots                                      ",
)
_FIRST_NEGATIVE = 26


def _bonus_status(g: GameWorld, ch: char_data) -> None:
    if char_is_npc(ch):
        return

    count = 0
    send_to_char(g, ch, "@CYour Traits@n\n@D-----------------------------@w\n")
    for i, trait in enumerate(_TRAITS):
        if i == _FIRST_NEGATIVE:
            send_to_char(g, ch, "\r\n")
        if char_get_bonuses(ch, i):
            send_to_char(g, ch, "@{}{}@n\n", "c" if i < _FIRST_NEGATIVE else "r", trait)
            count += 1
    if count == 0:
        send_to_char(g, ch, "@wNone.\r\n")
    send_to_char(g, ch, "@D-----------------------------@n\r\n")


@ported("do_status")
def do_status(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if arg:
        if str_eq_nocase(arg, "traits"):
            _bonus_status(g, ch)
        else:
            send_to_char(
                g,
                ch,
                "The only argument status takes is 'traits'. If you just want your status do not use an argument.\r\n",
            )
        return

    from dbat.commands.informative.look import bringdesc

    send_to_char(g, ch, "@D<@b------------------------@D[@YYour Status@D]@b-------------------------@D>@n\r\n\r\n")
    send_to_char(g, ch, "            @D---------------@CAppearance@D---------------\n")
    bringdesc(g, ch, ch)
    send_to_char(g, ch, "            @D---------------@RAppendages@D---------------\n")
    _appendages_status(g, ch)

    send_to_char(g, ch, "         @D-----------------@YHunger@D/@yThirst@D-----------------@n\r\n")
    _climb(g, ch, char_get_conditions(g, ch, HUNGER), _HUNGER_RUNGS, "         You need not eat.\r\n")
    _climb(g, ch, char_get_conditions(g, ch, THIRST), _THIRST_RUNGS, "         You need not drink.\r\n")
    _info_status(g, ch)
    _condition_status(g, ch)
    send_to_char(g, ch, "@D<@b--------------------------------------------------------------@D>@n\r\n")
    send_to_char(g, ch, "To view your bonus/negative traits enter: status traits\r\n")


@ported("do_inventory")
def do_inventory(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    send_to_char(g, ch, "@w              @YInventory\r\n@D-------------------------------------@w\r\n")
    if not char_is_npc(ch) and char_plr_flagged(ch, player_flag.stolen):
        char_plr_set(ch, player_flag.stolen, False)
        send_to_char(g, ch, "@r   --------------------------------------------------@n\n")
        send_to_char(g, ch, "@R    You notice that you have been robbed sometime recently!\n")
        send_to_char(g, ch, "@r   --------------------------------------------------@n\n")
        return
    list_obj_to_char(g, char_get_inventory(ch), ch, SHOW_OBJ_SHORT, True)
    send_to_char(g, ch, "\n")


@ported("do_equipment")
def do_equipment(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    send_to_char(g, ch, "        @YEquipment Being Worn\r\n@D-------------------------------------@w\r\n")
    for i in range(1, NUM_WEARS):
        obj = char_get_equipment(ch, i)
        wielded = i in (WEAR_WIELD1, WEAR_WIELD2)

        if obj is None:
            if char_body_flagged(ch, i) and (i != WEAR_WIELD2 or not char_plr_flagged(ch, player_flag.thandw)):
                send_to_char(g, ch, "{}@wNothing.@n\r\n", wear_where[i])
            continue
        if not char_can_see_obj(g, ch, obj):
            send_to_char(g, ch, "{}", wear_where[i])
            send_to_char(g, ch, "Something.\r\n")
            continue
        if wielded and char_plr_flagged(ch, player_flag.thandw):
            send_to_char(g, ch, "@c<@CWielded by B. Hands@c>@n ")
            show_obj_to_char(g, obj, ch, SHOW_OBJ_SHORT)
            continue
        send_to_char(g, ch, "{}", wear_where[i])
        show_obj_to_char(g, obj, ch, SHOW_OBJ_SHORT)
        if not obj_extra_flagged(obj, extra_flag.sheath):
            continue
        for thing in obj_contents(g, obj):
            # quirk: the arrow is coloured on a sheath worn, not on one wielded
            send_to_char(g, ch, "@D  ---- @YSheathed@D ----> @n" if wielded else "@D  ---- @YSheathed@D ----@c> @n")
            show_obj_to_char(g, thing, ch, SHOW_OBJ_SHORT)


@ported("do_levels")
def do_levels(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        send_to_char(g, ch, "You ain't nothin' but a hound-dog.\r\n")
        return

    buf = "".join(
        str_format("[{:>2d}] {:>8}-{:<8} : \r\n", i, add_commas(level_exp(ch, i)), add_commas(level_exp(ch, i + 1) - 1))
        for i in range(1, 100)
    )
    buf += str_format("[100] {:>8}          : \r\n", add_commas(level_exp(ch, 100)))
    send_to_char(g, ch, buf)


# What consider says, by the victim's level less ch's: the first row it is at most.
_CONSIDERED: tuple[tuple[int, str], ...] = (
    (-10, "Now where did that chicken go?\r\n"),
    (-5, "You could do it with a needle!\r\n"),
    (-2, "Easy.\r\n"),
    (-1, "Fairly easy.\r\n"),
    (0, "The perfect match!\r\n"),
    (1, "You could probably manage it.\r\n"),
    (2, "You might take a beating.\r\n"),
    (3, "You MIGHT win, maybe.\r\n"),
    (5, "Do you feel lucky? You better.\r\n"),
    (10, "Better bring some tough backup!\r\n"),
    (25, "Maybe if they are allergic to you, otherwise your last words will be 'Oh shit.'\r\n"),
)


def _pronoun(ch: char_data) -> str:
    return "He " if char_get_sex(ch) == SEX_MALE else ("She " if char_get_sex(ch) == SEX_FEMALE else "It ")


@ported("do_consider")
def do_consider(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    victim = find_char(g, ch, search_target(arg), find_flag.char_room, "Consider killing who?\r\n")
    if reject(victim, g, ch):
        return
    if victim is ch:
        send_to_char(g, ch, "Easy!  Very easy indeed!\r\n")
        return
    diff = char_get_level(victim) - char_get_level(ch)
    says = next((s for at_most, s in _CONSIDERED if diff <= at_most), "No chance.\r\n")
    send_to_char(g, ch, "{}", says)


@ported("do_diagnose")
def do_diagnose(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    vict = char_get_fighting(g, ch)
    if arg:
        found = find_char(g, ch, search_target(arg), find_flag.char_room, g.config_info.play.NOPERSON)
        if reject(found, g, ch):
            return
        vict = found
    elif vict is None:
        send_to_char(g, ch, "Diagnose who?\r\n")
        return
    send_to_char(g, ch, "{}", _pronoun(vict))
    diag_char_to_char(g, vict, ch)
