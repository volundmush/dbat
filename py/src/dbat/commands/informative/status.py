"""The status commands, as libs/dbat/src/commands/informative/status.cpp: evolve, perfect, gold, score, status,
inventory, equipment, levels, consider and diagnose, and trans_check() for look and show."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING

from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import find_char, reject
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
    THIRST,
    WEAR_EYE,
    WEAR_WIELD1,
    WEAR_WIELD2,
    AffFlag,
    ExtraFlag,
    FindFlag,
    PlayerFlag,
    PrefFlag,
    aura_types,
    genders,
    size_names,
    song_types,
    wear_where,
)
from dbat.db.etc.mail_file import has_mail
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.name_table import name_table
from dbat.races import Race
from dbat.skills import Ability, Skill, Spell
from dbat.structs import room_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.guild import rpp_to_level
from dbat.systems.races import calc_soft_cap, get_size
from dbat.systems.search import search_target
from dbat.systems.spell_parser import skill_name
from dbat.util.args import take_arg
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import AN, add_commas, parse_int, str_eq_nocase, until_nul

if TYPE_CHECKING:
    from dbat.structs import GameWorld

__all__ = [
    "CmdConsider",
    "CmdDiagnose",
    "CmdEquipment",
    "CmdEvolve",
    "CmdGold",
    "CmdInventory",
    "CmdLevels",
    "CmdPerfect",
    "CmdScore",
    "CmdStatus",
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
    base: Callable[[Character], int]
    gain: Callable[[Character, int, bool], int]
    felt: str
    label: str


_EVOLUTIONS = (
    _evolution(
        "powerlevel",
        "pl",
        "powerlevel",
        0.65,
        0.15,
        Character.base_power_level,
        Character.gain_base_power_level,
        "your body has strengthened.",
        "@RPL",
    ),
    _evolution(
        "ki", "", "ki", 0.50, 0.22, Character.base_ki, Character.gain_base_ki, "your spirit has strengthened.", "@CKi"
    ),
    _evolution(
        "stamina",
        "st",
        "stamina",
        0.50,
        0.15,
        Character.base_stamina,
        Character.gain_base_stamina,
        "your body has more stamina.",
        "@GST",
    ),
)


def _evolution_cost(ch: Character, e: _evolution) -> int:
    cost = ch.total_level()
    return int(cost + ((ch.molt_threshold() * e.of_threshold) + (e.base(ch) * e.of_base)))


class CmdEvolve(Command):
    names = (Name("evolve", "evolv"),)
    min_position = POS_RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.race is not Race.ARLIAN or ch.is_npc():
            ch.send("You are not an arlian!\r\n")
            return

        arg, _ = take_arg(argument)

        if not arg:
            ch.send("@D-=@YConvert Evolution Points To What?@D=-@n\r\n")
            ch.send("@D-------------------------------------@n\r\n")
            ch.send("@CPowerlevel  @D: @Y{} @Wpts\r\n", add_commas(_evolution_cost(ch, _EVOLUTIONS[0])))
            ch.send("@CKi          @D: @Y{} @Wpts\r\n", add_commas(_evolution_cost(ch, _EVOLUTIONS[1])))
            ch.send("@CStamina     @D: @Y{} @Wpts\r\n", add_commas(_evolution_cost(ch, _EVOLUTIONS[2])))
            ch.send("@D[@Y{} @Wpts currently@D]@n\r\n", add_commas(ch.moltexp))
            return

        it = next(
            (e for e in _EVOLUTIONS if str_eq_nocase(arg, e.word) or (e.abbr and str_eq_nocase(arg, e.abbr))), None
        )
        if it is None:
            return  # quirk: says nothing
        cost = _evolution_cost(ch, it)
        if cost > ch.molt_threshold():
            ch.send("You need a few more evolution levels before you can start upgrading {}.\r\n", it.name)
            return
        if ch.moltexp < cost:
            ch.send("You do not have enough evolution experience.\r\n")
            return
        gain = int(it.base(ch) * 0.01)
        gain = rand_number(g, 1, 5) if gain <= 0 else rand_number(g, gain, int(gain * 0.5))
        it.gain(ch, gain, False)
        ch.moltexp = ch.moltexp - cost
        ch.send(
            "Your body evolves to make better use of the way it is now, and you feel that {} @D[{}@D: @Y+{}@D]@n\r\n",
            it.felt,
            it.label,
            add_commas(gain),
        )


# a skill entry's kind, as the C++ compares it (the enum made a one-flag set)

_PERFECTABLE = frozenset(
    (
        Skill.KAMEHAMEHA,
        Skill.MASENKO,
        Skill.GALIK_GUN,
        Skill.PSYCHIC_BLAST,
        Skill.TWIN_SLASH,
        Skill.HONOO,
        Skill.HELL_FLASH,
        Skill.DEATHBEAM,
        Skill.CRUSHER_BALL,
        Skill.DODONPA,
        Skill.WATER_SPIKES,
        Skill.STARNOVA,
    )
)


def perf_skill(skill: Skill) -> bool:
    """Whether a perfection can be chosen for the skill."""
    return skill in _PERFECTABLE


def _perfection_types(g: GameWorld, ch: Character) -> None:
    ch.send("@WType @G1@D: @wOver Charged@n\r\n")
    ch.send("@WType @G2@D: @wAccurate@n\r\n")
    ch.send("@WType @G3@D: @wEfficient@n\r\n")


# what perfecting a skill each way does, from type 1
_PERFECTIONS = (
    "so that you can over charge it!",
    "so that you have supreme accuracy with it!",
    "so that you require a lower minimum charge for it!",
)


class CmdPerfect(Command):
    names = (Name("perfect", "perfec"),)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if ch.is_npc() or ch.admlevel > 0:
            ch.send("I don't think so.\r\n")
            return
        if not arg or not arg2:
            _perfection_types(g, ch)
            ch.send("Syntax: perfect (skillname) (type 1/2/or 3)\r\n")
            return
        if len(arg) < 4:
            ch.send("The skill name should be longer than 3 characters...\r\n")
            return
        # the first skill whose name has arg in it
        part = until_nul(arg)
        skill = next(
            (s for s in Skill if part in s.label),
            None,
        )
        if skill is None:
            ch.send("The skill {} doesn't exist.\r\n", arg)
            return
        if not ch.skill(skill):
            ch.send("You don't know {}.\r\n", arg)
            return
        if ch.skill(skill) < 100:
            ch.send("You have not mastered the skill {} and thus can't perfect it.\r\n", arg)
            return
        if ch.skill_perfection(skill) > 0:
            ch.send("You have already mastered the skill {} and chosen how to perfect it.\r\n", arg)
            return
        if not perf_skill(skill):
            ch.send("You can't perfect that type of skill.\r\n")
            return
        type_ = parse_int(arg2)
        if type_ < 1 or type_ > 3:
            _perfection_types(g, ch)
            ch.send("@RType must be a number between 1 and 3.@n\r\n")
            return
        ch.send("You perfect the skill {} {}\r\n", skill.label, _PERFECTIONS[type_ - 1])
        ch.set_skill_perfection(skill, type_)


class CmdGold(Command):
    names = (Name("gold", "gol"),)
    min_position = POS_RESTING

    def execute(self) -> None:
        ch = self.ch
        if ch.gold == 0:
            ch.send("You're broke!\r\n")
        elif ch.gold == 1:
            ch.send("You have one little zenni.\r\n")
        else:
            ch.send("You have {:d} zenni.\r\n", ch.gold)


# An android's model and version, the first flag it has; failing them all, the last (None fits anyone).
_ANDROID_MODELS: tuple[tuple[PlayerFlag | None, str], ...] = (
    (PlayerFlag.ABSORB, "@CAbsorption"),
    (PlayerFlag.REPAIR, "@GSelf Repairing"),
    (PlayerFlag.SENSEM, "@RSensor Equiped"),
    (None, "@WNone"),
)
_ANDROID_VERSIONS: tuple[tuple[PlayerFlag | None, str], ...] = (
    (PlayerFlag.TRANS1, "Beta 1.0"),
    (PlayerFlag.TRANS2, "ANS 2.0"),
    (PlayerFlag.TRANS3, "ANS 3.0"),
    (PlayerFlag.TRANS4, "ANS 4.0"),
    (PlayerFlag.TRANS5, "ANS 5.0"),
    (PlayerFlag.TRANS6, "ANS 6.0"),
    (None, "Alpha 0.5"),
)


def _first_flagged(ch: Character, rows: Sequence[tuple[PlayerFlag | None, str]]) -> str:
    return next(name for flag, name in rows if flag is None or has_flag(ch, flag))


def _asks_for(view: str, arg: str) -> bool:
    """Whether arg is part of view's name, in lower case or with a capital."""
    capital = view[0].upper() + view[1:]
    return arg in view or arg in capital


class CmdScore(Command):
    names = (Name("score", "sc"),)

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        if ch.is_npc():
            return

        arg, _ = take_arg(argument)

        all_ = not arg
        personal = not all_ and _asks_for("personal", arg)
        health = not all_ and not personal and _asks_for("health", arg)
        stats = not all_ and not personal and not health and _asks_for("statistics", arg)
        other = not all_ and not personal and not health and not stats and _asks_for("other", arg)
        if not all_ and not personal and not health and not stats and not other:
            ch.send("Syntax: score, or... score (personal, health, statistics, other)\r\n")
            return

        if all_ or personal:
            ch.send("  @cO@D-----------------------------[  @cPersonal  @D]-----------------------------@cO@n\n")
            ch.send("  @D|  @CName@D: @W{:>15}@D,   @CTitle@D: @W{:<38}@D|@n\n", ch.display_name(), ch.display_title())
            if ch.race is Race.ANDROID:
                ch.send(
                    "  @D| @CModel@D: {:>15}@D,    @CUGP@D: @G{:>15}@D,  @CVersion@D: @r{:<12}@D|@n\n",
                    _first_flagged(ch, _ANDROID_MODELS),
                    add_commas(ch.upgrade),
                    _first_flagged(ch, _ANDROID_VERSIONS),
                )
            ch.send(
                "  @D|  @CRace@D: @W{:>10}@D,  @CSensei@D: @W{:>15}@D,     @CArt@D: @W{:<17}@D|@n\n",
                ch.true_race_name(),
                ch.sensei_name(),
                ch.sensei.style,
            )
            hei = str_format("{:d}cm", ch.measure(ch.pc_height(), 0))
            wei = str_format("{:d}kg", ch.measure(0, ch.pc_weight()))
            ch.send(
                "  @D|   @CAge@D: @W{:>10}@D,  @CHeight@D: @W{:>15}@D,  @CWeight@D: @W{:<17}@D|@n\n",
                add_commas(ch.age_years()),
                hei,
                wei,
            )
            ch.send(
                "  @D|@CGender@D: @W{:>10}@D,  @C  Size@D: @W{:>15}@D,  @C Align@D: @W{:<17}@D|@n\n",
                genders[int(ch.sex)],
                size_names[get_size(ch)],
                ch.alignment_name(),
            )
        if all_ or health:
            ch.send("  @cO@D-----------------------------@D[   @cHealth   @D]-----------------------------@cO@n\n")
            ch.send("                 @D<@rPowerlevel@D>          <@BKi@D>             <@GStamina@D>@n\n")
            ch.send(
                "    @wCurrent   @D-[@R{:<16}@D]-[@R{:<16}@D]-[@R{:<16}@D]@n\n",
                add_commas(ch.current_power_level()),
                add_commas(ch.current_ki()),
                add_commas(ch.current_stamina()),
            )
            ch.send(
                "    @wMaximum   @D-[@r{:<16}@D]-[@r{:<16}@D]-[@r{:<16}@D]@n\n",
                add_commas(ch.effective_maximum_power_level()),
                add_commas(ch.maximum_ki()),
                add_commas(ch.maximum_stamina()),
            )
            ch.send(
                "    @wBase      @D-[@m{:<16}@D]-[@m{:<16}@D]-[@m{:<16}@D]@n\n",
                add_commas(ch.effective_base_power_level()),
                add_commas(ch.effective_base_ki()),
                add_commas(ch.effective_base_stamina()),
            )
            if ch.race is not Race.ANDROID:
                ch.send(
                    "    @wLife Force@D-[@C{:>16}@D{}@c{:>16}@D]- @wLife Percent@D-[@Y{:>3d}{}@D]@n\n",
                    add_commas(ch.current_life_force() if ch.current_life_force() > 0 else 0),
                    "/",
                    add_commas(ch.maximum_life_force()),
                    ch.lifeperc,
                    "%",
                )
        if all_ or stats:
            ch.send("  @cO@D-----------------------------@D[ @cStatistics @D]-----------------------------@cO@n\n")
            ch.send(
                "      @D<@wCharacter Level@D: @w{:<3d}@D> <@wRPP@D: @w{:<3d}@D> <@wRPP Bank@D: @w{:<3d}@D>@n\n",
                ch.total_level(),
                ch.rp,
                ch.rbank,
            )
            ch.send(
                "      @D<@wSpeed Index@D: @w{:<15}@D> <@wArmor Index@D: @w{:<15}@D>@n\n",
                add_commas(int(ch.speed())),
                add_commas(ch.armor),
            )
            ch.send(
                "    @D[    @RStrength@D|@G{:>2d} ({:>3d})@D] [     @YAgility@D|@G{:>2d} ({:>3d})@D] [      @BSpeed@D|@G{:>2d} ({:>3d})@D]@n\n",
                ch.real_abils.str,
                ch.aff_abils.str,
                ch.real_abils.dex,
                ch.aff_abils.dex,
                ch.real_abils.cha,
                ch.aff_abils.cha,
            )
            ch.send(
                "    @D[@gConstitution@D|@G{:>2d} ({:>3d})@D] [@CIntelligence@D|@G{:>2d} ({:>3d})@D] [     @MWisdom@D|@G{:>2d} ({:>3d})@D]@n\n",
                ch.real_abils.con,
                ch.aff_abils.con,
                ch.real_abils.intel,
                ch.aff_abils.intel,
                ch.real_abils.wis,
                ch.aff_abils.wis,
            )
        if all_ or other:
            ch.send("  @cO@D-----------------------------@D[   @cOther    @D]-----------------------------@cO@n\n")
            ch.send("                @D<@YZenni@D>                 <@rInventory Weight@D>@n\n")
            ch.send(
                "      @D[   @CCarried@D| @W{:<15}@D] [   @CCarried@D| @W{:<15}@D]@n\n",
                add_commas(ch.gold),
                add_commas(ch.carried_weight()),
            )
            ch.send(
                "      @D[      @CBank@D| @W{:<15}@D] [ @CMax Carry@D| @W{:<15}@D]@n\n",
                add_commas(ch.bank_gold),
                add_commas(ch.maximum_carry_weight()),
            )
            ch.send("      @D[ @CMax Carry@D| @W{:<15}@D]@n\n", add_commas(ch.maximum_gold()))
            ch.send("      @D[  @CInterest@D| @W{:<15}@D]\n", add_commas(ch.bank_interest()))
            if ch.race is Race.ARLIAN:
                ch.send("                             @D<@GEvolution @D>@n\n")
                ch.send(
                    "      @D[ @CEvo Level@D| @W{:<15d}@D] [   @CEvo Exp@D| @W{:<15}@D]\n",
                    ch.moltlevel,
                    add_commas(ch.moltexp),
                )
                ch.send("      @D[ @CThreshold@D| @W{:<15}@D]@n\n", add_commas(ch.molt_threshold()))
            if ch.total_level() < 100:
                ch.send("                             @D<@gAdvancement@D>@n\n")
                ch.send(
                    "      @D[@CExperience@D| @W{:<15}@D] [@CNext Level@D| @W{:<15}@D]@n\n",
                    add_commas(ch.exp),
                    add_commas(level_exp(ch, ch.total_level() + 1) - ch.exp),
                )
                ch.send("      @D[  @CRpp Cost@D| @W{:<15d}@D]@n\n", rpp_to_level(ch))
            played = ch.time.played
            ch.send(
                "\n     @D<@wPlayed@D: @yYears @D(@W{:>2d}@D) @yWeeks @D(@W{:>2d}@D) @yDays @D(@W{:>2d}@D) @yHours @D(@W{:>2d}@D) @yMinutes @D(@W{:>2d}@D)>@n\n",
                played // 31536000,
                played % 31536000 // 604800,
                played % 604800 // 86400,
                played % 86400 // 3600,
                played % 3600 // 60,
            )
        ch.send("  @cO@D------------------------------------------------------------------------@cO@n\n")


# A transformation a race may be in: the flag, another it needs as well, and its name.
type _transformation = tuple[PlayerFlag, PlayerFlag | None, str]

# Rillao: transloc, add new transes here
_HUMAN_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, None, "@CSuper Human First"),
    (PlayerFlag.TRANS2, None, "@CSuper Human Second"),
    (PlayerFlag.TRANS3, None, "@CSuper Human Third"),
    (PlayerFlag.TRANS4, None, "@CSuper Human Fourth"),
)
_SAIYAN_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, PlayerFlag.FPSSJ, "@YFull Powered @CSuper Saiyan"),
    (PlayerFlag.TRANS1, None, "@CSuper Saiyan First"),
    (PlayerFlag.TRANS2, None, "@CSuper Saiyan Second"),
    (PlayerFlag.TRANS3, None, "@CSuper Saiyan Third"),
    (PlayerFlag.TRANS4, None, "@CSuper Saiyan Fourth"),
    (PlayerFlag.OOZARU, None, "@COozaru"),
)
_LEGENDARY_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, PlayerFlag.FPSSJ, "@YFull Powered @CSuper Saiyan"),
    (PlayerFlag.TRANS1, None, "@CSuper Saiyan First"),
    (PlayerFlag.TRANS2, None, "@YLegendary @CSuper Saiyan"),
    (PlayerFlag.OOZARU, None, "@COozaru"),
)
_NAMEK_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, None, "@CSuper Namek First"),
    (PlayerFlag.TRANS2, None, "@CSuper Namek Second"),
    (PlayerFlag.TRANS3, None, "@CSuper Namek Third"),
    (PlayerFlag.TRANS4, None, "@CSuper Namek Fourth"),
)
_ICER_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, None, "@CTransform First"),
    (PlayerFlag.TRANS2, None, "@CTransform Second"),
    (PlayerFlag.TRANS3, None, "@CTransform Third"),
    (PlayerFlag.TRANS4, None, "@CTransform Fourth"),
)
_KONATSU_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, None, "@CShadow First"),
    (PlayerFlag.TRANS2, None, "@CShadow Second"),
    (PlayerFlag.TRANS3, None, "@CShadow Third"),
    (PlayerFlag.TRANS4, None, "@CShadow Fourth"),
)
_MUTANT_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, None, "@CMutate First"),
    (PlayerFlag.TRANS2, None, "@CMutate Second"),
    (PlayerFlag.TRANS3, None, "@CMutate Third"),
)
_BIO_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, None, "@CMature"),
    (PlayerFlag.TRANS2, None, "@CSemi-perfect"),
    (PlayerFlag.TRANS3, None, "@CPerfect"),
    (PlayerFlag.TRANS4, None, "@CSuper Perfect"),
)
_ANDROID_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, None, "@CSeries 1.0"),
    (PlayerFlag.TRANS2, None, "@CSeries 2.0"),
    (PlayerFlag.TRANS3, None, "@CSeries 3.0"),
    (PlayerFlag.TRANS4, None, "@CSeries 4.0"),
    (PlayerFlag.TRANS5, None, "@CSeries 5.0"),
    (PlayerFlag.TRANS6, None, "@CSeries 6.0"),
)
_MAJIN_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, None, "@CAffinity"),
    (PlayerFlag.TRANS2, None, "@CSuper"),
    (PlayerFlag.TRANS3, None, "@CTrue"),
)
_TRUFFLE_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, None, "@CAscend First"),
    (PlayerFlag.TRANS2, None, "@CAscend Second"),
    (PlayerFlag.TRANS3, None, "@CAscend Third"),
)
_KAI_FORMS: tuple[_transformation, ...] = (
    (PlayerFlag.TRANS1, None, "@CMystic First"),
    (PlayerFlag.TRANS2, None, "@CMystic Second"),
    (PlayerFlag.TRANS3, None, "@CMystic Third"),
)


def _full_saiyan(ch: Character) -> bool:
    return (ch.race is Race.SAIYAN or ch.race is Race.HALFBREED) and not has_flag(ch, PlayerFlag.LSSJ)


def _legendary(ch: Character) -> bool:
    return ch.race is Race.SAIYAN and has_flag(ch, PlayerFlag.LSSJ)


# In this order; a hoshijin's forms are its star phases, and are told apart below.
_RACE_FORMS: tuple[tuple[Callable[[Character], bool], tuple[_transformation, ...]], ...] = (
    (Race.HUMAN.matches, _HUMAN_FORMS),
    (_full_saiyan, _SAIYAN_FORMS),
    (_legendary, _LEGENDARY_FORMS),
    (Race.NAMEK.matches, _NAMEK_FORMS),
    (Race.ICER.matches, _ICER_FORMS),
    (Race.KONATSU.matches, _KONATSU_FORMS),
    (Race.MUTANT.matches, _MUTANT_FORMS),
    (Race.BIO.matches, _BIO_FORMS),
    (Race.ANDROID.matches, _ANDROID_FORMS),
    (Race.MAJIN.matches, _MAJIN_FORMS),
    (Race.TRUFFLE.matches, _TRUFFLE_FORMS),
    (Race.KAI.matches, _KAI_FORMS),
)


def _current_form(ch: Character, vict: Character) -> str:
    """The form's name, with its colour; "@wNone" for none. Races are told apart in this order, a hoshijin's star
    phases first."""
    if vict.race is Race.HOSHIJIN:
        if vict.mimic is not None and vict is not ch:
            return "@wNone"
        return "@CBirth Phase" if vict.starphase == 1 else "@CLife Phase" if vict.starphase == 2 else "@wNone"
    forms = next((f for is_, f in _RACE_FORMS if is_(vict)), None)
    if forms is None:
        return "@wNone"
    return next(
        (name for flag, also, name in forms if has_flag(vict, flag) and (also is None or has_flag(vict, also))),
        "@wNone",
    )


def trans_check(g: GameWorld, ch: Character, vict: Character) -> None:
    ch.send("         @cCurrent Transformation@D: {}@n\r\n", _current_form(ch, vict))


# What status says of the body, a section at a time, each line by the first row it fits.
# A limb: its label, index, the flag a sound limb isn't cybernetic by, and the cybernetic flag.
_LIMBS: tuple[tuple[str, int, PlayerFlag, PlayerFlag], ...] = (
    ("Right Arm   ", 0, PlayerFlag.CRARM, PlayerFlag.CRARM),
    ("Left Arm    ", 1, PlayerFlag.CLARM, PlayerFlag.CLARM),
    ("Right Leg   ", 2, PlayerFlag.CLARM, PlayerFlag.CRLEG),  # quirk: a sound right leg is the left arm's
    ("Left Leg    ", 3, PlayerFlag.CLLEG, PlayerFlag.CLLEG),
)


def _appendages_status(g: GameWorld, ch: Character) -> None:
    if has_flag(ch, PlayerFlag.HEAD):
        ch.send("            @D[@cHead        @D: @GHave.          @D]@n\r\n")
    else:
        ch.send("            @D[@cHead        @D: @rMissing.         @D]@n\r\n")

    for label, index, healthy_flag, cyber_flag in _LIMBS:
        condition = ch.limb_condition[index]
        if condition >= 50 and not has_flag(ch, healthy_flag):
            ch.send("            @D[@c{}@D: @G{:>2d}%@D/@g100%        @D]@n\r\n", label, condition)
        elif condition > 0 and not has_flag(ch, cyber_flag):
            ch.send("            @D[@c{}@D: @rBroken @y{:>2d}%@D/@g100% @D]@n\r\n", label, condition)
        elif condition > 0:
            ch.send("            @D[@c{}@D: @cCybernetic @G{:>2d}%@D/@G100%@D]@n\r\n", label, condition)
        else:
            ch.send("            @D[@c{}@D: @rMissing.         @D]@n\r\n", label)

    tail: PlayerFlag | None = None
    if ch.race is Race.SAIYAN or ch.race is Race.HALFBREED:
        tail = PlayerFlag.STAIL
    elif ch.race is Race.ICER or ch.race is Race.BIO:
        tail = PlayerFlag.TAIL
    if tail is not None:
        if has_flag(ch, tail):
            ch.send("            @D[@cTail        @D: @GHave.            @D]@n\r\n")
        else:
            ch.send("            @D[@cTail        @D: @rMissing.         @D]@n\r\n")
    ch.send("\r\n")


# A ladder: the first rung whose least the value reaches says it, or else the last word.
type _rung = tuple[int, str]


def _climb(g: GameWorld, ch: Character, value: int, rungs: Sequence[_rung], otherwise: str) -> None:
    says = next((s for least, s in rungs if value >= least), otherwise)
    if says:
        ch.send("{}", says)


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
# spell for spell.
type _flag_line = tuple[_flag_kind, PlayerFlag | PrefFlag | AffFlag | Spell, str]


def _has_flag(g: GameWorld, ch: Character, kind: _flag_kind, flag: PlayerFlag | PrefFlag | AffFlag | Spell) -> bool:
    match kind:
        case _flag_kind.plr:
            assert isinstance(flag, PlayerFlag)
            return has_flag(ch, flag)
        case _flag_kind.aff:
            assert isinstance(flag, AffFlag)
            return has_flag(ch, flag)
        case _flag_kind.prf:
            assert isinstance(flag, PrefFlag)
            return has_flag(ch, flag)
        case _flag_kind.affected:
            assert isinstance(flag, AffFlag)
            return ch.has_affect_setting(flag)
        case _flag_kind.spell:
            assert isinstance(flag, Spell)
            return ch.is_affected_by(flag)


def _say_flags(g: GameWorld, ch: Character, lines: Sequence[_flag_line]) -> None:
    for kind, flag, says in lines:
        if _has_flag(g, ch, kind, flag):
            ch.send("{}", says)


_PREFERENCES: tuple[tuple[int, str], ...] = (
    (0, "         You preferred a balanced form of fighting.\r\n"),
    (PREFERENCE_KI, "         You preferred a ki dominate form of fighting.\r\n"),
    (PREFERENCE_WEAPON, "         You preferred a weapon dominate form of fighting.\r\n"),
    (PREFERENCE_H2H, "         You preferred a body dominate form of fighting.\r\n"),
    (PREFERENCE_THROWING, "         You preferred a throwing dominate form of fighting.\r\n"),
)


def _hair_word(ch: Character) -> str:
    """What one's "hair" is, by race."""
    if ch.race is Race.DEMON or ch.race is Race.ICER:
        return "horns are"
    if ch.race is Race.MAJIN:
        return "forelock is"
    if ch.race is Race.NAMEK:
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


def _info_status(g: GameWorld, ch: Character) -> None:
    ch.send("         @D--------------------@D[@GInfo@D]---------------------@n\r\n")
    trans_check(g, ch, ch)
    ch.send("         You have died {:d} times.\r\n", ch.dcount)
    if has_flag(ch, PlayerFlag.NOSHOUT):
        ch.send("         You have been @rmuted@n on public channels.\r\n")
    if ch.in_room == room_vnum(9):
        ch.send("         You are in punishment hell, so sad....\r\n")
    if not has_flag(ch, PrefFlag.HINTS):
        ch.send("         You have hints turned off.\r\n")
    if ch.lastpl < g.NEWSUPDATE:
        ch.send("         Check the 'news', it has been updated recently.\r\n")
    if has_mail(g, ch.idnum):
        ch.send("         Check your mail at the nearest postmaster.\r\n")
    if has_flag(ch, PrefFlag.HIDE):
        ch.send("         You are hidden from who and ooc.\r\n")
    if ch.voice:
        ch.send("         Your voice desc: '{}'\r\n", ch.voice)

    feature = ch.distfea
    if feature == DISTFEA_EYE:
        ch.send("         Your eyes are your most distinctive feature.\r\n")
    preference = next((s for p, s in _PREFERENCES if p == ch.preference), None)
    if preference is not None:
        ch.send("{}", preference)
    if feature == DISTFEA_HAIR:
        ch.send("         Your {} your most distinctive feature.\r\n", _hair_word(ch))
    if feature == DISTFEA_SKIN:
        ch.send("         Your skin is your most distinctive feature.\r\n")
    if feature == DISTFEA_HEIGHT:
        ch.send("         Your height is your most distinctive feature.\r\n")
    if feature == DISTFEA_WEIGHT:
        ch.send("         Your weight is your most distinctive feature.\r\n")

    scouter = ch.worn[WEAR_EYE]
    if scouter is not None:
        if scouter.scoutfreq == 0:
            scouter.scoutfreq = 1
        ch.send("         Your scouter is on frequency @G{:d}@n\r\n", scouter.scoutfreq)
    if ch.charge > 0:
        ch.send("         You have @C{}@n ki charged.\r\n", add_commas(ch.charge))
    if ch.kaioken > 0:
        ch.send("         You are focusing Kaioken x {:d}.\r\n", ch.kaioken)
    if has_flag(ch, AffFlag.SANCTUARY):
        ch.send("         You are surrounded by a barrier @D(@Y{}@D)@n\r\n", add_commas(ch.barrier))
    if has_flag(ch, AffFlag.FIRESHIELD):
        ch.send("         You are surrounded by flames!@n\r\n")
    if ch.suppression > 0:
        ch.send("         You are suppressing current PL to {:d}.\r\n", ch.suppression)
    if ch.race is Race.MAJIN:
        ch.send("         You have ingested {:d} people.\r\n", ch.absorbs)
    if ch.race is Race.BIO:
        ch.send("         You have {:d} absorbs left.\r\n", ch.absorbs)
    ch.send("         You have {} colored aura.\r\n", aura_types[ch.aura])

    if ch.total_level() >= 100:
        ch.send("         Your strengths are potentially limitless.\r\n")
    elif (ch.race is Race.ANDROID and has_flag(ch, PlayerFlag.ABSORB)) or (
        ch.race is not Race.ANDROID and ch.race is not Race.BIO and ch.race is not Race.MAJIN
    ):
        ch.send("         @R{}@n to SC a stat this level.\r\n", add_commas(calc_soft_cap(ch)))
    else:
        ch.send("         @R{}@n in PL/KI/ST combined to SC this level.\r\n", add_commas(calc_soft_cap(ch)))

    if (forgetting := ch.forgeting) is not None:
        ch.send("         @MForgetting @D[@m{} - {}@D]@n\r\n", forgetting.label, _FORGET_LEVELS[ch.forgetcount])
    else:
        ch.send("         @MForgetting @D[@mNothing.@D]@n\r\n")

    if ch.skill(Skill.DAGGER) > 0:
        if ch.backstabcool > 0:
            ch.send("         @yYou can't preform a backstab yet.@n\r\n")
        else:
            ch.send("         @YYou can backstab.@n\r\n")
    if ch.feature:
        ch.send("         Extra Feature: @C{}@n\r\n", ch.feature)
    if ch.rdisplay and ch.rdisplay != "Empty":
        ch.send("         Room Display: @C...{}@n\r\n", ch.rdisplay)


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


def _genome_status(g: GameWorld, ch: Character, heading: str, names: Sequence[str], suffix: str) -> None:
    ch.send("{}", heading)
    for i in (0, 1):
        genome = ch.genome[i]
        if 1 <= genome <= len(names):
            ch.send("  {}{}.\r\n", names[genome - 1], suffix)


_STEALTH_LINES: tuple[_flag_line, ...] = (
    (_flag_kind.plr, PlayerFlag.EYEC, "Your eyes are closed.\r\n"),
    (_flag_kind.aff, AffFlag.SNEAK, "You are prepared to sneak where ever you go.\r\n"),
    (_flag_kind.plr, PlayerFlag.DISGUISED, "You have disguised your facial features.\r\n"),
    (_flag_kind.aff, AffFlag.FLYING, "You are flying.\r\n"),
    (_flag_kind.plr, PlayerFlag.PILOTING, "You are busy piloting a ship.\r\n"),
)
_READY_LINES: tuple[_flag_line, ...] = (
    (_flag_kind.aff, AffFlag.ZANZOKEN, "You are prepared to zanzoken.\r\n"),
    (_flag_kind.aff, AffFlag.HASS, "Your arms are moving fast.\r\n"),
    (_flag_kind.aff, AffFlag.INFUSE, "Your ki will be infused in your next physical attack.\r\n"),
    (_flag_kind.plr, PlayerFlag.TAILHIDE, "Your tail is hidden!\r\n"),
    (_flag_kind.plr, PlayerFlag.NOGROW, "Your tail is no longer regrowing!\r\n"),
    (_flag_kind.affected, AffFlag.SPECIAL_POSE, "You are feeling confident from your pose earlier.\r\n"),
    (_flag_kind.affected, AffFlag.HYDROZAP, "You are effected by Kanso Suru.\r\n"),
)
_AFFLICTION_LINES: tuple[_flag_line, ...] = (
    (_flag_kind.aff, AffFlag.KNOCKED, "You have been knocked unconcious!\r\n"),
    (_flag_kind.aff, AffFlag.INVISIBLE, "You are invisible.\r\n"),
    (_flag_kind.aff, AffFlag.DETECT_INVIS, "You are sensitive to the presence of invisible things.\r\n"),
    (_flag_kind.aff, AffFlag.MBREAK, "Your mind has been broken!\r\n"),
    (_flag_kind.aff, AffFlag.WITHER, "You've been withered! You feel so weak...\r\n"),
    (_flag_kind.aff, AffFlag.SHOCKED, "Your mind has been shocked!\r\n"),
    (_flag_kind.aff, AffFlag.CHARM, "You have been charmed!\r\n"),
    (_flag_kind.spell, Spell.MAGE_ARMOR, "You feel protected.\r\n"),
    (_flag_kind.aff, AffFlag.INFRAVISION, "You can see in darkness with infravision.\r\n"),
    (_flag_kind.prf, PrefFlag.SUMMONABLE, "You are summonable by other players.\r\n"),
    (_flag_kind.aff, AffFlag.DETECT_ALIGN, "You see into the hearts of others.\r\n"),
    (_flag_kind.aff, AffFlag.DETECT_MAGIC, "You are sensitive to the magical nature of things.\r\n"),
    (_flag_kind.aff, AffFlag.SPIRIT, "You have died and are part of the SPIRIT world!\r\n"),
    (_flag_kind.prf, PrefFlag.NOGIVE, "You are not accepting items being handed to you right now.\r\n"),
    (_flag_kind.aff, AffFlag.ETHEREAL, "You are ethereal and cannot interact with normal space!\r\n"),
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


def _affects_status(g: GameWorld, ch: Character) -> None:
    """Each effect is told once for a run of affects of its skill."""
    lasttype: Ability | None = None
    for aff in ch.affected:
        name = aff.type.label if aff.type is not None else skill_name(0)
        says = next((s for skill, s in _AFFECT_LINES if str_eq_nocase(name, skill)), None)
        if says is not None and aff.type != lasttype:
            lasttype = aff.type
            ch.send("{} ({:>2d} Mud Hours)\r\n", says, aff.duration + 1)


def _sleep_status(g: GameWorld, ch: Character) -> None:
    sleep = ch.sleeptime

    if ch.bonuses[BONUS_INSOMNIAC]:
        ch.send("You can not sleep.\r\n")
    elif sleep > 6 and ch.position != POS_SLEEPING:
        ch.send("You are well rested.\r\n")
    elif sleep > 6:
        ch.send("You are getting the rest you need.\r\n")
    elif sleep > 4:
        ch.send("You are rested.\r\n")
    elif sleep > 2:
        ch.send("You are not sleepy.\r\n")
    elif sleep >= 1:
        ch.send("You are getting a little sleepy.\r\n")
    elif sleep == 0:
        ch.send("You could sleep at any time.\r\n")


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


def _position_status(g: GameWorld, ch: Character) -> None:
    pos = ch.position
    if pos == POS_FIGHTING:
        fighting = ch.fighting
        ch.send("You are fighting {}.\r\n", fighting.name_seen_by(ch) if fighting is not None else "thin air")
    else:
        ch.send(_POSITIONS.get(pos, "You are floating.\r\n"))


def _condition_status(g: GameWorld, ch: Character) -> None:
    ch.send("\r\n@D<@b-------------------------@D[@BCondition@D]@b--------------------------@D>@n\r\n")
    _sleep_status(g, ch)
    _climb(g, ch, ch.relax_count, _RELAX_RUNGS, "")

    if ch.mimic is not None:
        ch.send(
            "You are mimicing the general appearance of {} {}\r\n",
            AN(ch.apparent_race_name(False)),
            ch.apparent_race_name(False),
        )
    if ch.race is Race.MUTANT:
        _genome_status(g, ch, "Your Mutations:\r\n", _MUTATIONS, "")
    if ch.race is Race.BIO:
        _genome_status(g, ch, "Your genes carry:\r\n", _GENES, " DNA")
    if ch.genome[(0)] == 11:
        ch.send("You have used kyodaika.\r\n")
    if has_flag(ch, PrefFlag.NOPARRY):
        ch.send("You have decided not to parry attacks.\r\n")
    _position_status(g, ch)
    if ch.has_group():
        ch.send("@GGroup Victories@D: @w{}@n\r\n", add_commas(ch.combatexpertise))

    _say_flags(g, ch, _STEALTH_LINES)
    if ch.powerattack > 0:
        ch.send("You are playing @y'@Y{}@y'@n.\r\n", song_types[ch.powerattack])
    _say_flags(g, ch, _READY_LINES)
    _climb(g, ch, ch.condition(DRUNK), _DRUNK_RUNGS, "")
    _affects_status(g, ch)
    _say_flags(g, ch, _AFFLICTION_LINES)

    if ch.regen > 0:
        ch.send("Something is augmenting your regen rate by +{:d}%!\r\n", ch.regen)
    if ch.asb > 0:
        ch.send("Something is augmenting your auto-skill training rate by +{:d}%!\r\n", ch.asb)
    if ch.lifebonus > 0:
        ch.send("Something is augmenting your Life Force Max by +{:d}%!\r\n", ch.lifebonus)
    if has_flag(ch, PlayerFlag.FISHING):
        ch.send("Current Fishing Pole Bonus @D[@C{:d}@D]@n\r\n", ch.accuracy)
    if has_flag(ch, PlayerFlag.AURALIGHT):
        ch.send("Aura Light is active.\r\n")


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


def _bonus_status(g: GameWorld, ch: Character) -> None:
    if ch.is_npc():
        return

    count = 0
    ch.send("@CYour Traits@n\n@D-----------------------------@w\n")
    for i, trait in enumerate(_TRAITS):
        if i == _FIRST_NEGATIVE:
            ch.send("\r\n")
        if ch.bonuses[i]:
            ch.send("@{}{}@n\n", "c" if i < _FIRST_NEGATIVE else "r", trait)
            count += 1
    if count == 0:
        ch.send("@wNone.\r\n")
    ch.send("@D-----------------------------@n\r\n")


class CmdStatus(Command):
    names = (Name("status", "statu"),)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if arg:
            if str_eq_nocase(arg, "traits"):
                _bonus_status(g, ch)
            else:
                ch.send(
                    "The only argument status takes is 'traits'. If you just want your status do not use an argument.\r\n"
                )
            return

        from dbat.commands.informative.look import bringdesc

        ch.send("@D<@b------------------------@D[@YYour Status@D]@b-------------------------@D>@n\r\n\r\n")
        ch.send("            @D---------------@CAppearance@D---------------\n")
        bringdesc(g, ch, ch)
        ch.send("            @D---------------@RAppendages@D---------------\n")
        _appendages_status(g, ch)

        ch.send("         @D-----------------@YHunger@D/@yThirst@D-----------------@n\r\n")
        _climb(g, ch, ch.condition(HUNGER), _HUNGER_RUNGS, "         You need not eat.\r\n")
        _climb(g, ch, ch.condition(THIRST), _THIRST_RUNGS, "         You need not drink.\r\n")
        _info_status(g, ch)
        _condition_status(g, ch)
        ch.send("@D<@b--------------------------------------------------------------@D>@n\r\n")
        ch.send("To view your bonus/negative traits enter: status traits\r\n")


class CmdInventory(Command):
    names = (Name("inventory", "inv"), "i")
    priority = 100  # ties with inside, by name: "i" picks inventory, "in" inside

    def execute(self) -> None:
        g, ch = self.g, self.ch
        ch.send("@w              @YInventory\r\n@D-------------------------------------@w\r\n")
        if not ch.is_npc() and has_flag(ch, PlayerFlag.STOLEN):
            set_flag(ch, PlayerFlag.STOLEN, False)
            ch.send("@r   --------------------------------------------------@n\n")
            ch.send("@R    You notice that you have been robbed sometime recently!\n")
            ch.send("@r   --------------------------------------------------@n\n")
            return
        list_obj_to_char(g, ch.carrying, ch, SHOW_OBJ_SHORT, True)
        ch.send("\n")


class CmdEquipment(Command):
    names = (Name("equipment", "eq"),)
    min_position = POS_SLEEPING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        ch.send("        @YEquipment Being Worn\r\n@D-------------------------------------@w\r\n")
        for i in range(1, NUM_WEARS):
            obj = ch.worn[i]
            wielded = i in (WEAR_WIELD1, WEAR_WIELD2)

            if obj is None:
                if ch.has_body_part(i) and (i != WEAR_WIELD2 or not has_flag(ch, PlayerFlag.THANDW)):
                    ch.send("{}@wNothing.@n\r\n", wear_where[i])
                continue
            if not ch.can_see_object(obj):
                ch.send("{}", wear_where[i])
                ch.send("Something.\r\n")
                continue
            if wielded and has_flag(ch, PlayerFlag.THANDW):
                ch.send("@c<@CWielded by B. Hands@c>@n ")
                show_obj_to_char(g, obj, ch, SHOW_OBJ_SHORT)
                continue
            ch.send("{}", wear_where[i])
            show_obj_to_char(g, obj, ch, SHOW_OBJ_SHORT)
            if not has_flag(obj, ExtraFlag.SHEATH):
                continue
            for thing in obj.inventory:
                # quirk: the arrow is coloured on a sheath worn, not on one wielded
                ch.send("@D  ---- @YSheathed@D ----> @n" if wielded else "@D  ---- @YSheathed@D ----@c> @n")
                show_obj_to_char(g, thing, ch, SHOW_OBJ_SHORT)


class CmdLevels(Command):
    names = (Name("levels", "lev"),)

    def execute(self) -> None:
        ch = self.ch
        if ch.is_npc():
            ch.send("You ain't nothin' but a hound-dog.\r\n")
            return

        buf = "".join(
            str_format(
                "[{:>2d}] {:>8}-{:<8} : \r\n", i, add_commas(level_exp(ch, i)), add_commas(level_exp(ch, i + 1) - 1)
            )
            for i in range(1, 100)
        )
        buf += str_format("[100] {:>8}          : \r\n", add_commas(level_exp(ch, 100)))
        ch.send(buf)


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


def _pronoun(ch: Character) -> str:
    return "He " if ch.sex == SEX_MALE else ("She " if ch.sex == SEX_FEMALE else "It ")


class CmdConsider(Command):
    names = (Name("consider", "con"),)
    priority = 30
    min_position = POS_RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        victim = find_char(g, ch, search_target(arg), FindFlag.CHAR_ROOM, "Consider killing who?\r\n")
        if reject(victim, g, ch):
            return
        if victim is ch:
            ch.send("Easy!  Very easy indeed!\r\n")
            return
        diff = victim.total_level() - ch.total_level()
        says = next((s for at_most, s in _CONSIDERED if diff <= at_most), "No chance.\r\n")
        ch.send("{}", says)


class CmdDiagnose(Command):
    names = (Name("diagnose", "diagnos"),)
    min_position = POS_RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        vict = ch.fighting
        if arg:
            found = find_char(g, ch, search_target(arg), FindFlag.CHAR_ROOM, g.config_info.play.NOPERSON)
            if reject(found, g, ch):
                return
            vict = found
        elif vict is None:
            ch.send("Diagnose who?\r\n")
            return
        ch.send("{}", _pronoun(vict))
        diag_char_to_char(g, vict, ch)
