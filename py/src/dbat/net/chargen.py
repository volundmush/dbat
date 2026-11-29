"""Character creation, as libs/dbat/src/net/chargen.cpp, with the stat points of creation methods 2 and 3
(olc/statedit.cpp): the race, the looks, the sensei, the questionnaire, the alignment, the skills, the genomes and the
traits, each a connection state of its own (CHARGEN_STATES, which nanny() runs)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from dbat.consts import (
    ADMLVL_GOD,
    ADMLVL_IMMORT,
    BONUS_ACCURATE,
    BONUS_AGILE,
    BONUS_BMEMORY,
    BONUS_BRAWNY,
    BONUS_CLUMSY,
    BONUS_DULL,
    BONUS_EVASIVE,
    BONUS_FIREPRONE,
    BONUS_FIREPROOF,
    BONUS_FOOLISH,
    BONUS_FRAIL,
    BONUS_GMEMORY,
    BONUS_HARDWORKER,
    BONUS_HEALTHY,
    BONUS_IMPULSE,
    BONUS_INSOMNIAC,
    BONUS_INTOLERANT,
    BONUS_LATE,
    BONUS_LEECH,
    BONUS_LONER,
    BONUS_LOYAL,
    BONUS_POORDEPTH,
    BONUS_POWERHIT,
    BONUS_PUNCHINGBAG,
    BONUS_PUSHOVER,
    BONUS_QUICK,
    BONUS_QUICK_STUDY,
    BONUS_SAGE,
    BONUS_SCHOLARLY,
    BONUS_SICKLY,
    BONUS_SLACKER,
    BONUS_SLOW,
    BONUS_SLOW_LEARNER,
    BONUS_SOFT,
    BONUS_STURDY,
    BONUS_THICKSKIN,
    BONUS_THINSKIN,
    BONUS_WALL,
    BONUS_WIMP,
    CEDIT_CREATION_METHOD_1,
    CEDIT_CREATION_METHOD_2,
    CEDIT_CREATION_METHOD_3,
    CLASS_UNDEFINED,
    CON_ALIGN,
    CON_ANDROID,
    CON_AURA,
    CON_BONUS,
    CON_CLASS_HELP,
    CON_DISTFEA,
    CON_EYE,
    CON_GENOME,
    CON_HAIRC,
    CON_HAIRL,
    CON_HAIRS,
    CON_HW,
    CON_NEGATIVE,
    CON_Q1,
    CON_Q2,
    CON_Q3,
    CON_Q4,
    CON_Q5,
    CON_Q6,
    CON_Q7,
    CON_Q8,
    CON_Q9,
    CON_QCLASS,
    CON_QRACE,
    CON_QROLLSTATS,
    CON_QSEX,
    CON_QSTATS,
    CON_QX,
    CON_RACE_HELP,
    CON_RACIAL,
    CON_RMOTD,
    CON_SKILLS,
    CON_SKIN,
    EYE_AMBER,
    EYE_AQUA,
    EYE_BLACK,
    EYE_BLUE,
    EYE_BROWN,
    EYE_CRIMSON,
    EYE_EMERALD,
    EYE_GOLD,
    EYE_GREEN,
    EYE_PINK,
    EYE_PURPLE,
    EYE_RED,
    HAIRC_BLACK,
    HAIRC_BLONDE,
    HAIRC_BLUE,
    HAIRC_BROWN,
    HAIRC_CRIMSON,
    HAIRC_GREEN,
    HAIRC_GREY,
    HAIRC_NONE,
    HAIRC_ORANGE,
    HAIRC_PINK,
    HAIRC_PURPLE,
    HAIRC_RED,
    HAIRC_SILVER,
    HAIRC_WHITE,
    HAIRL_BALD,
    HAIRL_LONG,
    HAIRL_MEDIUM,
    HAIRL_RLONG,
    HAIRL_SHORT,
    HAIRS_AFRO,
    HAIRS_CREW,
    HAIRS_CURLY,
    HAIRS_DRED,
    HAIRS_FADE,
    HAIRS_FEATHERED,
    HAIRS_MOHAWK,
    HAIRS_NONE,
    HAIRS_PLAIN,
    HAIRS_PONYTAIL,
    HAIRS_SPIKY,
    HAIRS_UNEVEN,
    LOG_BRF,
    LOG_CMP,
    LOG_NRM,
    MAX_BONUSES,
    NUM_CLASSES,
    NUM_RACES,
    RACE_UNDEFINED,
    SECS_PER_MUD_YEAR,
    SEX_FEMALE,
    SEX_MALE,
    SEX_NEUTRAL,
    SKILL_FOCUS,
    SKILL_TELEPATHY,
    SKIN_AQUA,
    SKIN_BLACK,
    SKIN_BLUE,
    SKIN_GREEN,
    SKIN_GREY,
    SKIN_ORANGE,
    SKIN_PINK,
    SKIN_PURPLE,
    SKIN_RED,
    SKIN_TAN,
    SKIN_WHITE,
    SKIN_YELLOW,
    player_flag,
)
from dbat.db.players.index import create_entry, save_player_index
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_bonuses,
    char_get_ccpoints,
    char_get_gold,
    char_get_negcount,
    char_get_olc_zone,
    char_get_practice_points,
    char_set_bonuses,
    char_set_ccpoints,
    char_set_gold,
    char_set_negcount,
    char_set_practice_points,
    char_set_rp,
    getBaseKI,
    getBasePL,
    getBaseST,
)
from dbat.entities.character_utils import (
    align_name,
    char_get_name,
    char_is_android,
    char_is_arlian,
    char_is_bio,
    char_is_demon,
    char_is_female,
    char_is_halfbreed,
    char_is_hoshijin,
    char_is_human,
    char_is_icer,
    char_is_kai,
    char_is_kanassan,
    char_is_konatsu,
    char_is_majin,
    char_is_mutant,
    char_is_namek,
    char_is_saiyan,
    char_is_truffle,
    char_plr_set,
    char_reset_aff_abils,
    char_sensei_name,
    char_set_skills_base,
    char_true_race_name,
    loseBasePLPercent,
    roll_stats,
    send_to_char,
)
from dbat.entities.characters import init_char
from dbat.entities.game_world import game_now
from dbat.io.reader import c_atol
from dbat.net.messages import show_help
from dbat.net.nanny import enter_state
from dbat.net.output import write_to_output
from dbat.olc.session import olc_session
from dbat.structs import GameWorld, char_data, con_state, descriptor_data
from dbat.systems.class_ import sensei_available_for_race, sensei_find, sensei_is_pc_ok, sensei_name
from dbat.systems.races import race_find, race_is_playable, race_name, race_rpp_cost, race_valid_sex, racial_body_parts
from dbat.util.cint import cdiv, int32, nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import parse_int, str_eq_nocase
from dbat.vnum import raw_or_none

__all__ = ["CHARGEN_STATES", "cedit_creation", "parse_stats", "start_stat_points", "stats_disp_menu", "trait_name"]


def _first_char(s: str) -> str:
    return s[:1] or "\0"


def _display_races_sub(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    i = 0
    for r in range(NUM_RACES):
        if not race_is_playable(r) or not race_valid_sex(r, ch.sex):
            continue
        i += 1
        send_to_char(
            g, ch, "@C{:<15}@D[@R{:d} RPP@D]@n{}", race_name(r), race_rpp_cost(r), "\r\n" if not i % 2 else "   "
        )


def _display_races(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    send_to_char(g, ch, "\r\n@YRace SELECTION menu:\r\n@D---------------------------------------\r\n@n")
    _display_races_sub(g, d)
    send_to_char(g, ch, "\n @BR@W) @CRandom Race Selection!\r\n@n")
    send_to_char(g, ch, "\n @BT@W) @CToggle between SELECTION/HELP Menu\r\n@n")
    send_to_char(g, ch, "\n@WRace: @n")


def _display_classes_sub(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    i = 0
    for s in range(NUM_CLASSES):
        if not sensei_is_pc_ok(s) or not sensei_available_for_race(s, ch.race):
            continue
        i += 1
        send_to_char(g, ch, "@C{}@n{}", sensei_name(s), "\r\n" if not i % 2 else "\t")


def _display_classes(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    send_to_char(g, ch, "\r\n@YSensei SELECTION menu:\r\n@D--------------------------------------\r\n@n")
    _display_classes_sub(g, d)
    send_to_char(g, ch, "\n @BR@W) @CRandom Sensei Selection!\r\n@n")
    send_to_char(g, ch, "\n @BT@W) @CToggle between SELECTION/HELP Menu\r\n@n")
    send_to_char(g, ch, "\n@WSensei: @n")


def _display_races_help(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    send_to_char(g, ch, "\r\n@YRace HELP menu:\r\n@G--------------------------------------------\r\n@n")
    _display_races_sub(g, d)
    send_to_char(g, ch, "\n @BT@W) @CToggle between SELECTION/HELP Menu\r\n@n")
    send_to_char(g, ch, "\n@WHelp on Race #: @n")


def _display_classes_help(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    send_to_char(g, ch, "\r\n@YClass HELP menu:\r\n@G-------------------------------------------\r\n@n")
    _display_classes_sub(g, d)
    send_to_char(g, ch, "\n @BT@W) @CToggle between SELECTION/HELP Menu\r\n@n")
    send_to_char(g, ch, "\n@WHelp on Class #: @n")


# ---- Traits: the bonuses and negatives --------------------------------

# What stops a character taking a trait: another trait taken already, or being an android or a demon.
_TAKEN, _ANDROID, _DEMON = 1, 2, 3


@dataclass(frozen=True, slots=True)
class _trait_bar:
    when: int = 0
    other: int = 0  # the trait, for taken
    says: str = ""  # what to say instead of the usual, if anything


def _excludes(other: int, says: str = "") -> _trait_bar:
    return _trait_bar(_TAKEN, other, says)


def _not_android(says: str = "") -> _trait_bar:
    return _trait_bar(_ANDROID, 0, says)


def _not_demon(says: str) -> _trait_bar:
    return _trait_bar(_DEMON, 0, says)


@dataclass(frozen=True, slots=True)
class _trait:
    name: str  # as the status commands show it
    line: str  # its line in the menu, the cost included
    cost: int  # negative for a bonus (points spent), positive for a negative (points gained)
    bars: tuple[_trait_bar, ...] = field(default_factory=tuple)  # checked in order


# Indexed by BONUS_*. Most exclusions go both ways, each written at both ends.
_TRAITS = (
    # the bonuses: they cost points
    _trait("Thrifty", "Thrifty     - -10% Shop Buy Cost and +10% Shop Sell Cost             @D[@G-2pts @D]", -2, (_excludes(BONUS_IMPULSE),)),
    _trait("Prodigy", "Prodigy     - +25% Experience Gained Until Level 80                  @D[@G-5pts @D]", -5),
    _trait("Quick Study", "Quick Study - Character auto-trains skills faster                    @D[@G-3pts @D]", -3, (_excludes(BONUS_SLOW_LEARNER),)),
    _trait("Die Hard", "Die Hard    - Life Force's PL regen doubled, but cost is the same    @D[@G-6pts @D]", -6, (_not_android(),)),
    _trait("Brawler", "Brawler     - Physical attacks do 20% more damage                    @D[@G-4pts @D]", -4),
    _trait("Destroyer", "Destroyer   - Damaged Rooms act as regen rooms for you               @D[@G-3pts @D]", -3),
    _trait("Hard Worker", "Hard Worker - Physical rewards better + activity drains less stamina @D[@G-3pts @D]", -3, (_excludes(BONUS_SLACKER),)),
    _trait("Healer", "Healer      - Heal/First-aid/Vigor/Repair restore +10%               @D[@G-3pts @D]", -3),
    _trait("Loyal", "Loyal       - +20% Experience When Grouped As Follower               @D[@G-2pts @D]", -2, (_excludes(BONUS_LONER),)),
    _trait("Brawny", "Brawny      - Strength gains +2 every 10 levels, Train STR + 75%     @D[@G-5pts @D]", -5, (_excludes(BONUS_WIMP),)),
    _trait("Scholarly", "Scholarly   - Intelligence gains +2 every 10 levels, Train INT + 75% @D[@G-5pts @D]", -5, (_excludes(BONUS_DULL),)),
    _trait("Sage", "Sage        - Wisdom gains +2 every 10 levels, Train WIS + 75%       @D[@G-5pts @D]", -5, (_excludes(BONUS_FOOLISH),)),
    _trait("Agile", "Agile       - Agility gains +2 every 10 levels, Train AGL + 75%      @D[@G-4pts @D]", -4, (_excludes(BONUS_CLUMSY),)),
    _trait("Quick", "Quick       - Speed gains +2 every 10 levels, Train SPD + 75%        @D[@G-6pts @D]", -6, (_excludes(BONUS_SLOW),)),
    _trait("Sturdy", "Sturdy      - Constitution +2 every 10 levels, Train CON + 75%       @D[@G-5pts @D]", -5, (_excludes(BONUS_FRAIL),)),
    _trait("Thick Skin", "Thick Skin  - -20% Physical and -10% ki dmg received                 @D[@G-5pts @D]", -5, (_excludes(BONUS_THINSKIN),)),
    # quirk: Recipe Int. has nothing to suppress
    _trait("Recipe Int", "Recipe Int. - Food cooked by you lasts longer/heals better           @D[@G-2pts @D]", -2, (_not_android("You are an android and can not suppress anyway.\n\n"),)),
    _trait("Fireproof", "Fireproof   - -50% Fire Dmg taken, -10% ki, immunity to burn         @D[@G-4pts @D]", -4, (_not_demon("As a demon you are already fireproof.\r\n"), _excludes(BONUS_FIREPRONE))),
    _trait("Powerhitter", "Powerhitter - 15% critical hits will be x4 instead of x2             @D[@G-4pts @D]", -4, (_excludes(BONUS_SOFT),)),
    _trait("Healthy", "Healthy     - 40% chance to recover from ill effects when sleeping   @D[@G-3pts @D]", -3, (_excludes(BONUS_SICKLY),)),
    _trait("Insomniac", "Insomniac   - Can't Sleep. Immune to yoikominminken and paralysis    @D[@G-2pts @D]", -2, (_excludes(BONUS_LATE), _not_android())),
    _trait("Evasive", "Evasive     - +15% to dodge rolls                                    @D[@G-3pts @D]", -3, (_excludes(BONUS_PUNCHINGBAG),)),
    _trait("The Wall", "The Wall    - +20% chance to block                                   @D[@G-3pts @D]", -3, (_excludes(BONUS_PUSHOVER),)),
    _trait("Accurate", "Accurate    - +20% chance to hit physical, +10% to hit with ki       @D[@G-4pts @D]", -4, (_excludes(BONUS_POORDEPTH),)),
    _trait("Energy Leech", "Energy Leech- -2% ki damage received for every 5 character levels,   @D[@G-5pts @D]\n                  @cas long as you can take that ki to your charge pool.@D        ", -5, (_excludes(BONUS_INTOLERANT),)),
    _trait("Good Memory", "Good Memory - +2 Skill Slots initially, +1 every 20 levels after     @D[@G-6pts @D]", -6, (_excludes(BONUS_BMEMORY),)),
    # the negatives: they give points
    _trait("Soft Touch", "Soft Touch  - Half damage for all hit locations                      @D[@G+5pts @D]", 5, (_excludes(BONUS_POWERHIT),)),
    # quirk: names itself twice
    _trait("Late Sleeper", "Late Sleeper- Can only wake automatically. 33% every hour if maxed   @D[@G+5pts @D]", 5, (_excludes(BONUS_INSOMNIAC, "@RLate Sleeper and Late Sleeper are mutually exclusive.\n\n"), _not_android())),
    _trait("Impulse Shop", "Impulse Shop- +25% shop costs                                        @D[@G+3pts @D]", 3),
    _trait("Sickly", "Sickly      - Suffer from harmful effects longer                     @D[@G+5pts @D]", 5, (_excludes(BONUS_HEALTHY),)),
    _trait("Punching Bag", "Punching Bag- -15% to dodge rolls                                    @D[@G+3pts @D]", 3, (_excludes(BONUS_EVASIVE),)),
    _trait("Pushover", "Pushover    - -20% block chance                                      @D[@G+3pts @D]", 3, (_excludes(BONUS_WALL),)),
    _trait("Poor Depth Perception", "Poor D. Perc- -20% chance to hit with physical, -10% with ki         @D[@G+4pts @D]", 4, (_excludes(BONUS_ACCURATE),)),
    _trait("Thin Skin", "Thin Skin   - +20% physical and +10% ki damage received              @D[@G+4pts @D]", 4, (_excludes(BONUS_THICKSKIN),)),
    _trait("Fireprone", "Fireprone   - +50% Fire Dmg taken, +10% ki, always burned            @D[@G+5pts @D]", 5, (_excludes(BONUS_FIREPROOF),)),
    _trait("Energy Intollerant", "Energy Int. - +2% ki damage received for every 5 character levels,   @D[@G+6pts @D]\n                  @rif you have ki charged you have 10% chance to lose   \n                  it and to take 1/4th damage equal to it.@D                    ", 6, (_excludes(BONUS_LEECH),)),
    _trait("Coward", "Coward      - Can't Attack Enemy With 150% Your Powerlevel           @D[@G+6pts @D]", 6),
    _trait("Arrogant", "Arrogant    - Cannot Suppress                                        @D[@G+1pt  @D]", 1),
    _trait("Unfocused", "Unfocused   - Charge concentration randomly breaks                   @D[@G+3pts @D]", 3),
    _trait("Slacker", "Slacker     - Physical activity drains more stamina                  @D[@G+3pts @D]", 3, (_excludes(BONUS_HARDWORKER),)),
    _trait("Slow Learner", "Slow Learner- Character auto-trains skills slower                    @D[@G+3pts @D]", 3, (_excludes(BONUS_QUICK_STUDY),)),
    _trait("Masochistic", "Masochistic - Defense Skills Cap At 75                               @D[@G+5pts @D]", 5),
    _trait("Mute", "Mute        - Can't use IC speech related commands                   @D[@G+4pts @D]", 4),
    _trait("Wimp", "Wimp        - Strength is capped at 45                               @D[@G+6pts @D]", 6, (_excludes(BONUS_BRAWNY),)),
    _trait("Dull", "Dull        - Intelligence is capped at 45                           @D[@G+6pts @D]", 6, (_excludes(BONUS_SCHOLARLY),)),
    _trait("Foolish", "Foolish     - Wisdom is capped at 45                                 @D[@G+6pts @D]", 6, (_excludes(BONUS_SAGE),)),
    _trait("Clumsy", "Clumsy      - Agility is capped at 45                                @D[@G+3pts @D]", 3, (_excludes(BONUS_AGILE),)),
    _trait("Slow", "Slow        - Speed is capped at 45                                  @D[@G+6pts @D]", 6, (_excludes(BONUS_QUICK),)),
    _trait("Frail", "Frail       - Constitution capped at 45                              @D[@G+4pts @D]", 4, (_excludes(BONUS_STURDY),)),
    _trait("Sadistic", "Sadistic    - Half Experience Gained For Quick Kills                 @D[@G+3pts @D]", 3),
    _trait("Loner", "Loner       - Can't Group, +5% Train gains, +10% to physical gains   @D[@G+2pts @D]", 2, (_excludes(BONUS_LOYAL),)),
    _trait("Bad Memory", "Bad Memory  - -5 Skill Slots                                         @D[@G+6pts @D]", 6, (_excludes(BONUS_GMEMORY),)),
)  # fmt: skip
assert len(_TRAITS) == MAX_BONUSES

FIRST_NEGATIVE = BONUS_SOFT


def trait_name(i: int) -> str:
    return _TRAITS[i].name


def _display_bonus_menu(g: GameWorld, ch: char_data, negatives: bool) -> None:
    """The bonuses menu (numbered from 1) or the negatives menu (numbered from 12), with the points left."""
    if not negatives:
        send_to_char(g, ch, "\r\n@YBonus Trait SELECTION menu:\r\n@D---------------------------------------\r\n@n")
        for x in range(FIRST_NEGATIVE):
            send_to_char(
                g,
                ch,
                "@C{:<2d}@D)@c {} <@g{}@D>\n",
                x + 1,
                _TRAITS[x].line,
                "X" if char_get_bonuses(ch, x) > 0 else " ",
            )
        send_to_char(g, ch, "\n")
        send_to_char(g, ch, "\n@CN@D)@c Show Negatives@n\n")
    else:
        send_to_char(g, ch, "@YNegative Trait SELECTION menu:\r\n@D---------------------------------------\r\n@n")
        for y in range(FIRST_NEGATIVE, MAX_BONUSES):
            send_to_char(
                g,
                ch,
                "@R{:<2d}@D)@r {} <@g{}@D>\n",
                y - 14,
                _TRAITS[y].line,
                "X" if char_get_bonuses(ch, y) > 0 else " ",
            )
        send_to_char(g, ch, "\n@CB@D)@c Show Bonuses@n\n")
    send_to_char(g, ch, "@CX@D)@c Exit Traits Section and complete your character@n\n")
    send_to_char(g, ch, "@D---------------------------------------\n[@WCurrent Points Pool@W: @y{:d}@D] [@WPTS From Neg@W: @y{:d}@D]@w\n",
                 char_get_ccpoints(ch), char_get_negcount(ch))  # fmt: skip


def _trait_choice(arg: str, negatives: bool) -> int:
    """The trait a menu number names, or -1. A number in the negatives menu below 12 names a bonus."""
    n = int32(c_atol(arg))
    if n < 1 or n > 51:
        return -1
    n = n + 14 if negatives else n - 1
    return n if n < MAX_BONUSES else -1


def _trait_barred(g: GameWorld, ch: char_data, value: int, negatives: bool) -> bool:
    """Whether something stops ch taking the trait; if so, shows the menu again and says what."""
    for bar in _TRAITS[value].bars:
        applies = (
            (bar.when == _TAKEN and char_get_bonuses(ch, bar.other) > 0)
            or (bar.when == _ANDROID and char_is_android(ch))
            or (bar.when == _DEMON and char_is_demon(ch))
        )
        if not applies:
            continue
        _display_bonus_menu(g, ch, negatives)
        if bar.says:
            send_to_char(g, ch, bar.says)
        elif bar.when == _TAKEN:
            send_to_char(g, ch, "@R{} and {} are mutually exclusive.\n\n", _TRAITS[bar.other].name, _TRAITS[value].name)
        else:
            send_to_char(g, ch, "You can not take {} as an android!@n\r\n", _TRAITS[value].name)
        return True
    return False


def _exchange_ccpoints(g: GameWorld, ch: char_data, value: int) -> None:
    """Takes the trait, or gives it back if taken already, paying or refunding its points."""
    negatives = nn(ch.desc).connected != CON_BONUS
    t = _TRAITS[value]

    if char_get_bonuses(ch, value) > 0:
        if char_get_ccpoints(ch) - t.cost < 0:
            _display_bonus_menu(g, ch, negatives)
            send_to_char(g, ch, "@RYou must unselect some bonus traits first.\r\n")
            return
        char_set_ccpoints(ch, char_get_ccpoints(ch) - t.cost)
        if t.cost > 0:
            char_set_negcount(ch, char_get_negcount(ch) - t.cost)
        char_set_bonuses(ch, value, 0)
        _display_bonus_menu(g, ch, negatives)
        send_to_char(g, ch, "@GYou cancel your selection of {}.\r\n", t.name)
        return

    if not negatives:
        if value >= FIRST_NEGATIVE:
            _display_bonus_menu(g, ch, negatives)
            send_to_char(g, ch, "@RYou are not in the negatives menu, enter B to switch.\r\n")  # quirk: N switches
            return
        if char_get_ccpoints(ch) + t.cost < 0:
            _display_bonus_menu(g, ch, negatives)
            send_to_char(g, ch, "@RYou do not have enough points for {}.\r\n", t.name)
            return
        if _trait_barred(g, ch, value, negatives):
            return
        char_set_ccpoints(ch, char_get_ccpoints(ch) + t.cost)
        char_set_bonuses(ch, value, 1)
        _display_bonus_menu(g, ch, negatives)
        send_to_char(g, ch, "@GYou select the bonus {}\r\n", t.name)
        return

    if value < FIRST_NEGATIVE:
        _display_bonus_menu(g, ch, negatives)
        send_to_char(g, ch, "@RYou are not in the bonuses menu, enter B to switch.\r\n")
        return
    count = 0  # the points the negatives taken give
    for x in range(14, MAX_BONUSES):
        if char_get_bonuses(ch, x) > 1:
            count += _TRAITS[x].cost
    if t.cost + count > 10:
        _display_bonus_menu(g, ch, negatives)
        send_to_char(g, ch, "@RYou can not have more than +10 points from negatives.\r\n")
        return
    if _trait_barred(g, ch, value, negatives):
        return
    char_set_ccpoints(ch, char_get_ccpoints(ch) + t.cost)
    char_set_negcount(ch, char_get_negcount(ch) + t.cost)
    char_set_bonuses(ch, value, 2)
    _display_bonus_menu(g, ch, negatives)
    send_to_char(g, ch, "@GYou select the negative {}\r\n", t.name)


# ---- Menu helpers ----------------------------------------------------


def _menu_choice(arg: str, keys: str) -> int:
    """The position of the answer's first character in keys (letters in either case), or -1."""
    if not arg:
        return -1
    return keys.find(arg[0].lower())


def _reject_option(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "That is not an acceptable option.\r\n")


# ---- Prompts: what each state shows on entering it -------------------


def _has_hair(ch: char_data) -> bool:
    """Races with hair (rather than horns, a forelock, antennae or nothing)."""
    return (char_is_human(ch) or char_is_saiyan(ch) or char_is_konatsu(ch) or char_is_mutant(ch) or char_is_android(ch)
            or char_is_kai(ch) or char_is_halfbreed(ch) or char_is_truffle(ch) or (char_is_hoshijin(ch) and char_is_female(ch)))  # fmt: skip


def _has_length(ch: char_data) -> bool:
    """Races asked a length: of hair, or of horns, a forelock or antennae."""
    return (
        _has_hair(ch)
        or char_is_demon(ch)
        or char_is_icer(ch)
        or char_is_majin(ch)
        or char_is_namek(ch)
        or char_is_arlian(ch)
    )


def _show_racial_menu(g: GameWorld, d: descriptor_data) -> None:
    """CON_RACIAL: how a halfbreed or an android is first seen"""
    if char_is_halfbreed(nn(d.character)):
        write_to_output(g, d, "@YWhat race do you prefer to by identified with?\r\n")
        write_to_output(
            g,
            d,
            "@cThis controls how others first view you and whether you start with\na tail and how fast it regrows when missing.\r\n",
        )
        write_to_output(g, d, "@D---------------------------------------@n\r\n")
        write_to_output(g, d, "@B1@W)@C Human\n@B2@W)@C Saiyan\r\n")
    else:
        write_to_output(g, d, "@YWhat do you want to be identified as at first glance?\r\n")
        write_to_output(g, d, "@D---------------------------------------@n\r\n")
        write_to_output(g, d, "@B1@W)@C Android\n@B2@W)@C Human\n@B3@W)@C Robotic Humanoid\r\n")
    write_to_output(g, d, "@w\r\nMake a selection:@n\r\n")


def _show_sex_prompt(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "\r\n@wWhat is your sex @W(@BM@W/@MF@W/@GN@W)@w?@n")


def _show_length_menu(g: GameWorld, d: descriptor_data) -> None:
    """CON_HAIRL: hair, horn, forelock or antenna length"""
    ch = nn(d.character)
    if _has_hair(ch):
        part, shortest = "Hair", "Bald"
    elif char_is_demon(ch) or char_is_icer(ch):
        part, shortest = "Horn", "None"
    elif char_is_majin(ch):
        part, shortest = "Forelock", "Tiny"
    else:
        part, shortest = "Antenae", "Tiny"
    write_to_output(g, d, str_format("@Y{} Length SELECTION menu:\r\n", part))
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    write_to_output(g, d, str_format("@B1@W)@C {}  @B2@W)@C Short  @B3@W)@C Medium\r\n", shortest))
    write_to_output(g, d, "@B4@W)@C Long  @B5@W)@C Really Long@n\r\n")
    write_to_output(g, d, "@w\r\nMake a selection:@n\r\n")


def _show_color_menu(g: GameWorld, d: descriptor_data) -> None:
    """CON_HAIRC: hair colour, or wing colour for female Arlians"""
    write_to_output(
        g, d, str_format("@Y{} color SELECTION menu:\r\n", "Wing" if char_is_arlian(nn(d.character)) else "Hair")
    )
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    write_to_output(g, d, "@B1@W)@C Black  @B2@W)@C Brown  @B3@W)@C Blonde\r\n")
    write_to_output(g, d, "@B4@W)@C Grey   @B5@W)@C Red    @B6@W)@C Orange@n\r\n")
    write_to_output(g, d, "@B7@W)@C Green  @B8@W)@C Blue   @B9@W)@C Pink\r\n")
    write_to_output(g, d, "@BA@W)@C Purple @BB@W)@C Silver @BC@W)@C Crimson@n\r\n")
    write_to_output(g, d, "@BD@W)@C White@n\r\n")
    write_to_output(g, d, "@w\r\nMake a selection:@n\r\n")


def _show_hair_style_menu(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "@YHair style SELECTION menu:\r\n")
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    write_to_output(g, d, "@B1@W)@C Plain     @B2@W)@C Mohawk    @B3@W)@C Spiky\r\n")
    write_to_output(g, d, "@B4@W)@C Curly     @B5@W)@C Uneven    @B6@W)@C Ponytail@n\r\n")
    write_to_output(g, d, "@B7@W)@C Afro      @B8@W)@C Fade      @B9@W)@C Crew Cut\r\n")
    write_to_output(g, d, "@BA@W)@C Feathered @BB@W)@C Dred Locks@n\r\n")
    write_to_output(g, d, "@w\r\nMake a selection:@n\r\n")


def _show_skin_menu(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "@YSkin color SELECTION menu:\r\n")
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    write_to_output(g, d, "@B1@W)@C White  @B2@W)@C Black  @B3@W)@C Green\r\n")
    write_to_output(g, d, "@B4@W)@C Orange @B5@W)@C Yellow @B6@W)@C Red@n\r\n")
    write_to_output(g, d, "@B7@W)@C Grey   @B8@W)@C Blue   @B9@W)@C Aqua\r\n")
    write_to_output(g, d, "@BA@W)@C Pink   @BB@W)@C Purple @BC@W)@C Tan@n\r\n")
    write_to_output(g, d, "@w\r\nMake a selection:@n\r\n")


def _show_eye_menu(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "@YEye color SELECTION menu:\r\n")
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    write_to_output(g, d, "@B1@W)@C Blue  @B2@W)@C Black  @B3@W)@C Green\r\n")
    write_to_output(g, d, "@B4@W)@C Brown @B5@W)@C Red    @B6@W)@C Aqua@n\r\n")
    write_to_output(g, d, "@B7@W)@C Pink  @B8@W)@C Purple @B9@W)@C Crimson\r\n")
    write_to_output(g, d, "@BA@W)@C Gold  @BB@W)@C Amber  @BC@W)@C Emerald@n\r\n")
    write_to_output(g, d, "@w\r\nMake a selection:@n\r\n")


def _show_feature_menu(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    write_to_output(g, d, "@YWhat do you want to be your most distinguishing feature:\r\n")
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    write_to_output(g, d, "@B1@W)@C My Eyes@n\r\n")
    if char_is_majin(ch):
        write_to_output(g, d, "@B2@W)@C My Forelock@n\r\n")
    elif char_is_namek(ch) or char_is_arlian(ch):
        write_to_output(g, d, "@B2@W)@C My Antennae@n\r\n")
    elif char_is_icer(ch) or char_is_demon(ch):
        write_to_output(g, d, "@B2@W)@C My Horns@n\r\n")
    elif ch.hairl == HAIRL_BALD:
        write_to_output(g, d, "@B2@W)@C My Baldness@n\r\n")
    else:
        write_to_output(g, d, "@B2@W)@C My Hair@n\r\n")
    write_to_output(g, d, "@B3@W)@C My Skin@n\r\n")
    write_to_output(g, d, "@B4@W)@C My Height@n\r\n")
    write_to_output(g, d, "@B5@W)@C My Weight@n\r\n")
    write_to_output(g, d, "@w\r\nMake a selection:@n\r\n")


# Height (cm) and weight (kg) ranges offered at creation: (min height, max height, min weight, max weight)
_NORMAL_SIZES = ((100, 120, 25, 30), (120, 140, 30, 35), (140, 160, 35, 45), (160, 180, 45, 60), (180, 200, 60, 80),
                 (200, 220, 80, 100))  # fmt: skip
_TRUFFLE_SIZES = ((20, 35, 5, 8), (35, 40, 8, 10), (40, 50, 10, 12), (50, 60, 12, 15), (60, 70, 15, 18))


def _size_ranges(ch: char_data) -> tuple[tuple[int, int, int, int], ...]:
    """The ranges ch may choose from; Icers get the three smallest normal ones."""
    if char_is_truffle(ch):
        return _TRUFFLE_SIZES
    return _NORMAL_SIZES[:3] if char_is_icer(ch) else _NORMAL_SIZES


def _show_size_menu(g: GameWorld, d: descriptor_data) -> None:
    sizes = _size_ranges(nn(d.character))
    write_to_output(g, d, "@YWhat Height/Weight Range do you prefer:\r\n")
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    for i, (h0, h1, w0, w1) in enumerate(sizes):
        write_to_output(g, d, str_format("@B{:d}@W)@C {:d}-{:d}cm, {:d}-{:d}kg@n\r\n", i + 1, h0, h1, w0, w1))
    write_to_output(g, d, "\n@WMake a selection:@n ")


def _show_aura_menu(g: GameWorld, d: descriptor_data) -> None:
    write_to_output(g, d, "@YAura color SELECTION menu:\r\n")
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    write_to_output(g, d, "@B1@W)@C White  @B2@W)@C Blue@n\r\n")
    write_to_output(g, d, "@B3@W)@C Red    @B4@W)@C Green@n\r\n")
    write_to_output(g, d, "@B5@W)@C Pink   @B6@W)@C Purple@n\r\n")
    write_to_output(g, d, "@B7@W)@C Yellow @B8@W)@C Black@n\r\n")
    write_to_output(g, d, "@B9@W)@C Orange@n\r\n")
    write_to_output(g, d, "@w\r\nMake a selection:@n\r\n")


def _show_model_menu(g: GameWorld, d: descriptor_data) -> None:
    """CON_ANDROID"""
    write_to_output(g, d, "\r\n@YChoose your model type.\r\n")
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    write_to_output(g, d, "@B1@W)@C Absorbtion Model@n\r\n")
    write_to_output(g, d, "@B2@W)@C Repair Model@n\r\n")
    write_to_output(g, d, "@B3@W)@C Sense, Powersense Model@n\r\n")
    write_to_output(g, d, "@w\r\nMake a selection:@n\r\n")


def _show_alignment_menu(g: GameWorld, d: descriptor_data) -> None:
    """CON_ALIGN: keep the questionnaire's alignment, or pick one"""
    write_to_output(g, d, "@C             Alignment Menu@n\r\n")
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    alignment = nn(d.character).alignment + _answers_alignment(d)  # the answers aren't applied yet
    write_to_output(g, d, str_format("@cCurrent Alignment@D: {}{}@n\r\n", "@R" if alignment < -50 else ("@C" if alignment > 50 else "@G"),
                                     align_name(alignment)))  # fmt: skip
    write_to_output(g, d, "@YThis is the alignment your character has based on your choices.\r\n")
    write_to_output(g, d, "Choose to keep this alignment with no penalty, or choose new\r\n")
    write_to_output(g, d, "alignment and suffer a -5% PL and -1 stat (random) penalty.\r\n@n")
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    write_to_output(g, d, "@BK@W) @wKeep This Alignment@n\r\n")
    write_to_output(g, d, "@B1@W) @wSaintly@n\r\n")
    write_to_output(g, d, "@B2@W) @wValiant@n\r\n")
    write_to_output(g, d, "@B3@W) @wHero@n\r\n")
    write_to_output(g, d, "@B4@W) @wDo-gooder@n\r\n")
    write_to_output(g, d, "@B5@W) @wNeutral\r\n")
    write_to_output(g, d, "@B6@W) @wCrook@n\r\n")
    write_to_output(g, d, "@B7@W) @wVillain@n\r\n")
    write_to_output(g, d, "@B8@W) @wTerrible@n\r\n")
    write_to_output(g, d, "@B9@W) @wHorribly Evil@n\r\n")
    write_to_output(g, d, "Choose: \r\n")


def _show_skills_prompt(g: GameWorld, d: descriptor_data) -> None:
    """CON_SKILLS"""
    write_to_output(g, d, "keep or forget: \r\n")


def _show_mutation_menu(g: GameWorld, d: descriptor_data, heading: str, rubbery_less: bool) -> None:
    """rubbery_less picks between the two wordings the original menus used."""
    write_to_output(g, d, heading)
    write_to_output(g, d, "@D--------------------------------------------------------@n\n")
    write_to_output(g, d, "@B 1@W) @CExtreme Speed       @c-+30% to Speed Index @C@n\n")
    write_to_output(g, d, "@B 2@W) @CInc. Cell Regen     @c-LF regen refills 12% instead of 5%@C@n\n")
    write_to_output(
        g, d, "@B 3@W) @CExtreme Reflexes    @c-+10 to parry, block, and dodge. +10 agility at creation.@C@n\n"
    )
    write_to_output(g, d, "@B 4@W) @CInfravision         @c-+5 to spot hiding, can see in dark @C@n\n")
    write_to_output(g, d, "@B 5@W) @CNatural Camo        @c-+10 to hide/sneak rolls@C@n\n")
    write_to_output(g, d, "@B 6@W) @CLimb Regen          @c-Limbs regen almost instantly.@C@n\n")
    write_to_output(g, d, "@B 7@W) @CPoisonous           @c-Immune to poison, poison bite attack.@C@n\n")
    if rubbery_less:
        write_to_output(
            g,
            d,
            "@B 8@W) @CRubbery Body        @c-10% less physical dmg to you is reduced and attacker takes that much loss in stamina.@C@n\n",
        )
    else:
        write_to_output(
            g,
            d,
            "@B 8@W) @CRubbery Body        @c-10% of physical dmg to you is reduced and attacker takes that much loss in stamina.@C@n\n",
        )
    write_to_output(g, d, "@B 9@w) @CInnate Telepathy    @c-Start with telepathy at SLVL 50@n\n")
    write_to_output(
        g, d, "@B10@w) @CNatural Energy      @c-Get 5% of your ki damage refunded back into your current ki total.@n\n"
    )


def _show_genome_menu(g: GameWorld, d: descriptor_data, heading: str) -> None:
    write_to_output(g, d, heading)
    write_to_output(g, d, "@D--------------------------------------------------------@n\n")
    write_to_output(g, d, "@B1@W) @CHuman   @c- @CHigher PS gains from fighting@n\n")
    write_to_output(g, d, "@B2@W) @CSaiyan  @c- @CSaiyan fight gains (halved)@n\n")
    write_to_output(g, d, "@B3@W) @CNamek   @c- @CNo food needed@n\n")
    write_to_output(g, d, "@B4@W) @CIcer    @c- @C+20% damage for Tier 4 attacks@n\n")
    write_to_output(g, d, "@B5@W) @CTruffle @c- @CGrant Truffle Auto-train bonus@n\n")
    write_to_output(g, d, "@B6@W) @CArlian  @c- @CGrants Arlian Adrenaline ability@n\n\n")
    write_to_output(g, d, "@B7@W) @CKai     @c- @CStart with SLVL 30 Telepathy and SLVL 30 Focus.\r\n")
    write_to_output(g, d, "@B8@w) @CKonatsu @c- @C40% higher chance to multihit on physical attacks.\r\n")


_MUTATION_NAMES = ("Unselected", "Extreme Speed", "Increased Cell Regen", "Extreme Reflexes", "Infravision", "Natural Camo",
                   "Limb Regen", "Poisonous", "Rubbery Body", "Innate Telepathy", "Natural Energy")  # fmt: skip
_GENOME_NAMES = ("Unselected", "Human", "Saiyan", "Namek", "Icer", "Truffle", "Arlian", "Kai", "Konatsu")


def _show_chosen_genomes(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    write_to_output(g, d, str_format("@D----[@gGenome 1@W: @G{}@D]----[@gGenome 2@W: @G{}@D]----", _GENOME_NAMES[ch.genome[0]],
                                     _GENOME_NAMES[ch.genome[1]]))  # fmt: skip


def _ask_bonuses(g: GameWorld, d: descriptor_data, choose: str) -> None:
    """The traits menu that follows skills, mutations or genomes."""
    _display_bonus_menu(g, nn(d.character), False)
    write_to_output(
        g, d, "@CThis menu (and the Negatives menu) are for selecting various traits about your character.\n"
    )
    write_to_output(g, d, choose)
    d.connected = CON_BONUS


def _finish_bonuses(g: GameWorld, d: descriptor_data) -> None:
    """Leaving the traits menus: unspent creation points become practice sessions."""
    ch = nn(d.character)
    char_set_negcount(ch, 0)
    write_to_output(g, d, "\r\n@wTo check the bonuses/negatives you have in game use the status command")
    if char_get_ccpoints(ch) > 0:
        write_to_output(g, d, "\r\n@GYour left over points were spent on Practice Sessions@w")
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) + 100 * char_get_ccpoints(ch))
    write_to_output(g, d, "\r\n*** PRESS RETURN: ")
    d.connected = CON_QROLLSTATS


def _show_rolled_stats(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    write_to_output(g, d, str_format(
        "\r\n@rStr@w: [@m{:>2d}@w] @rDex@w: [@m{:>2d}@w]\r\n@rCon@w: [@m{:>2d}@w] @rInt@w: [@m{:>2d}@w]\r\n@rWis@w: [@m{:>2d}@w] @rCha@w: [@m{:>2d}@w]@n",
        ch.aff_abils.str, ch.aff_abils.dex, ch.aff_abils.con, ch.aff_abils.intel, ch.aff_abils.wis, ch.aff_abils.cha))  # fmt: skip


def _finish_creation(g: GameWorld, d: descriptor_data) -> None:
    """Saves the finished character and shows the MOTD."""
    ch = nn(d.character)
    if ch.pfilepos < 0:
        ch.pfilepos = create_entry(g, ch.name)
    # Now GET_NAME() will work properly.
    init_char(g, ch)
    save_char(g, ch)
    save_player_index(g)
    write_to_output(g, d, str_format("{}\r\n*** PRESS RETURN: ", g.motd))
    d.connected = CON_RMOTD
    mudlog(g, LOG_CMP, ADMLVL_GOD, True, "New player: {} [{} {}]", char_get_name(ch), char_true_race_name(ch),
           char_sensei_name(ch))  # fmt: skip


# ---- Race and sex -----------------------------------------------------


def _state_qrace(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_QRACE / CON_RACE_HELP"""
    ch = nn(d.character)
    if not arg or (len(arg) == 1 and arg[0].upper() != "T"):
        write_to_output(g, d, "\r\nThat's not a race.\r\nRace: ")
        return
    if len(arg) == 1:  # T: toggle between the selection and help menus
        enter_state(g, d, CON_RACE_HELP if d.connected == CON_QRACE else CON_QRACE)
        return
    chosen_race = race_find(arg, ch.sex, True)
    if chosen_race == RACE_UNDEFINED:
        write_to_output(g, d, "\r\nThat's not a race.\r\nRace: ")
        return
    if d.connected == CON_RACE_HELP:
        show_help(g, d, race_name(chosen_race))
        return
    if race_rpp_cost(chosen_race):
        write_to_output(
            g, d, str_format("\r\n{:d} RPP will be paid upon your first level up.\r\n", race_rpp_cost(chosen_race))
        )
    ch.race = chosen_race
    _next_step(g, d)


def _state_racial(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_RACIAL"""
    ch = nn(d.character)
    choice = _menu_choice(arg, "12" if char_is_halfbreed(ch) else "123")
    if choice < 0:
        _reject_option(g, d)
        return
    nn(ch.player_specials).racial_pref = choice + 1
    _next_step(g, d)


_SEXES = (SEX_MALE, SEX_FEMALE, SEX_NEUTRAL)


def _state_qsex(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_QSEX: query sex of new user (Nameks aren't asked)"""
    choice = _menu_choice(arg, "mfn")
    if choice < 0:
        write_to_output(g, d, "That is not a sex..\r\nWhat IS your sex? ")
        return
    nn(d.character).sex = _SEXES[choice]
    _next_step(g, d)


# ---- Appearance -------------------------------------------------------

_HAIR_LENGTHS = (HAIRL_BALD, HAIRL_SHORT, HAIRL_MEDIUM, HAIRL_LONG, HAIRL_RLONG)
_HAIR_COLORS = (HAIRC_BLACK, HAIRC_BROWN, HAIRC_BLONDE, HAIRC_GREY, HAIRC_RED, HAIRC_ORANGE, HAIRC_GREEN, HAIRC_BLUE,
                HAIRC_PINK, HAIRC_PURPLE, HAIRC_SILVER, HAIRC_CRIMSON, HAIRC_WHITE)  # fmt: skip
_HAIR_STYLES = (HAIRS_PLAIN, HAIRS_MOHAWK, HAIRS_SPIKY, HAIRS_CURLY, HAIRS_UNEVEN, HAIRS_PONYTAIL, HAIRS_AFRO, HAIRS_FADE,
                HAIRS_CREW, HAIRS_FEATHERED, HAIRS_DRED)  # fmt: skip
_SKINS = (SKIN_WHITE, SKIN_BLACK, SKIN_GREEN, SKIN_ORANGE, SKIN_YELLOW, SKIN_RED, SKIN_GREY, SKIN_BLUE, SKIN_AQUA,
          SKIN_PINK, SKIN_PURPLE, SKIN_TAN)  # fmt: skip
_EYES = (EYE_BLUE, EYE_BLACK, EYE_GREEN, EYE_BROWN, EYE_RED, EYE_AQUA, EYE_PINK, EYE_PURPLE, EYE_CRIMSON, EYE_GOLD,
         EYE_AMBER, EYE_EMERALD)  # fmt: skip

# An appearance question: the keys answering it, the values (or, with none, the key's position), and the field set.
_APPEARANCES: dict[int, tuple[str, tuple[int, ...], str]] = {
    CON_HAIRL: ("12345", _HAIR_LENGTHS, "hairl"),
    CON_HAIRC: ("123456789abcd", _HAIR_COLORS, "hairc"),
    CON_HAIRS: ("123456789ab", _HAIR_STYLES, "hairs"),
    CON_SKIN: ("123456789abc", _SKINS, "skin"),
    CON_EYE: ("123456789abc", _EYES, "eye"),
    CON_DISTFEA: ("12345", (), "distfea"),
    CON_AURA: ("123456789", (), "aura"),
}


def _state_appearance(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_HAIRL, CON_HAIRC, CON_HAIRS, CON_SKIN, CON_EYE, CON_DISTFEA, CON_AURA"""
    keys, values, field_name = _APPEARANCES[d.connected]
    choice = _menu_choice(arg, keys)
    if choice < 0:
        _reject_option(g, d)
        return
    setattr(nn(d.character), field_name, values[choice] if values else choice)
    _next_step(g, d)


def _state_hw(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_HW"""
    sizes = _size_ranges(nn(d.character))
    choice = _menu_choice(arg, "123456")
    if choice < 0 or choice >= len(sizes):
        _reject_option(g, d)
        return
    d.chargen.size = choice
    _next_step(g, d)


# ---- Sensei -----------------------------------------------------------


def _state_qclass(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_QCLASS / CON_CLASS_HELP"""
    ch = nn(d.character)
    if len(arg) == 1:
        if arg[0].upper() != "T":  # T: toggle between the selection and help menus
            write_to_output(g, d, "\r\nThat's not a sensei.\r\nSensei: ")
        else:
            enter_state(g, d, CON_QCLASS if d.connected == CON_CLASS_HELP else CON_CLASS_HELP)
        return
    chosen_sensei = sensei_find(arg)
    if chosen_sensei == CLASS_UNDEFINED:
        write_to_output(g, d, "\r\nThat's not a sensei.\r\nSensei: ")
        return
    if d.connected == CON_CLASS_HELP:
        show_help(g, d, sensei_name(chosen_sensei))
        return
    # only the senseis the menu offers this race
    if not sensei_is_pc_ok(chosen_sensei) or not sensei_available_for_race(chosen_sensei, ch.race):
        write_to_output(g, d, "\r\nThat's not a sensei.\r\nSensei: ")
        return
    ch.chclass = chosen_sensei
    if not char_is_android(ch):  # an android's model, asked next, says its own
        write_to_output(
            g,
            d,
            "\r\n@RAnswer The following questions carefully, they construct your alignment\r\nand affect your stats.\r\n\r\n",
        )
        write_to_output(g, d, "@WQuestion (@G1@W out of @g10@W)\r\n")
    _next_step(g, d)


def _state_android(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_ANDROID"""
    ch = nn(d.character)
    c = _first_char(arg)
    if c == "1":
        char_plr_set(ch, player_flag.absorb, True)
        write_to_output(
            g,
            d,
            "\r\n@RAnswer The following questions carefully, they may construct your alignment in conflict with your trainer, or your stats contrary to your liking.\r\n\r\n",
        )
        write_to_output(g, d, "\r\n@WQuestion (@G1@W out of @g10@W)")
    elif c == "2":
        char_plr_set(ch, player_flag.repair, True)
        write_to_output(
            g,
            d,
            "\r\n@RAnswer The following questions carefully, they may construct your alignment in conflict with your trainer, or your stats contrary to your linking.\r\n\r\n",
        )
    elif c == "3":
        char_plr_set(ch, player_flag.sensem, True)
        write_to_output(
            g,
            d,
            "\r\n@RAnswer The following questions carefully, they may construct your alignment in conflict with your trainer or your stats contrary to your liking.\r\n\r\n",
        )
    else:
        write_to_output(g, d, "@wThat is not a correct selection, try again.@n\r\n")
        return
    _next_step(g, d)


# ---- Questionnaire ----------------------------------------------------

# Starting ability ranges by race, in the order they are rolled: (race test, str, con, wis, intel, cha, dex)
_STARTING_ABILITIES: tuple[
    tuple[
        Callable[[char_data], bool],
        tuple[int, int],
        tuple[int, int],
        tuple[int, int],
        tuple[int, int],
        tuple[int, int],
        tuple[int, int],
    ],
    ...,
] = (
    (char_is_saiyan, (12, 18), (12, 18), (8, 16), (8, 14), (8, 18), (8, 16)),
    (char_is_halfbreed, (10, 18), (10, 18), (8, 18), (8, 18), (8, 18), (8, 18)),
    (char_is_human, (8, 18), (8, 18), (10, 18), (12, 18), (8, 18), (8, 18)),
    (char_is_hoshijin, (10, 18), (9, 18), (9, 18), (9, 18), (10, 18), (9, 18)),
    (char_is_namek, (9, 18), (9, 18), (12, 18), (8, 18), (8, 18), (8, 18)),
    (char_is_arlian, (15, 20), (15, 20), (8, 16), (8, 16), (8, 18), (8, 18)),
    (char_is_android, (12, 18), (8, 18), (8, 16), (8, 16), (8, 18), (8, 18)),
    (char_is_bio, (14, 18), (8, 18), (8, 18), (8, 18), (8, 18), (8, 14)),
    (char_is_majin, (11, 18), (14, 18), (8, 14), (8, 14), (8, 18), (8, 17)),
    (char_is_truffle, (8, 14), (8, 14), (8, 18), (14, 18), (8, 18), (8, 18)),
    (char_is_kai, (9, 18), (8, 18), (14, 18), (10, 18), (8, 18), (8, 18)),
    (char_is_icer, (10, 18), (12, 18), (8, 18), (8, 18), (8, 15), (8, 18)),
    (char_is_mutant, (9, 18), (9, 18), (9, 18), (9, 18), (9, 18), (9, 18)),
    (char_is_kanassan, (8, 16), (8, 16), (12, 18), (12, 18), (8, 18), (8, 18)),
    (char_is_demon, (11, 18), (8, 18), (10, 18), (10, 18), (8, 18), (8, 18)),
    (char_is_konatsu, (10, 14), (10, 14), (10, 16), (10, 14), (12, 18), (14, 18)),
)


def _roll_starting_abilities(g: GameWorld, ch: char_data) -> None:
    for is_race, st, co, wi, it, cha, de in _STARTING_ABILITIES:
        if not is_race(ch):
            continue
        r = ch.real_abils
        r.str = rand_number(g, st[0], st[1])
        r.con = rand_number(g, co[0], co[1])
        r.wis = rand_number(g, wi[0], wi[1])
        r.intel = rand_number(g, it[0], it[1])
        r.cha = rand_number(g, cha[0], cha[1])
        r.dex = rand_number(g, de[0], de[1])
        return


def _roll_starting_stats(g: GameWorld, ch: char_data) -> None:
    """The base stats and abilities, rolled before the answers are applied."""
    ch.basepl = rand_number(g, 30, 50)
    ch.basest = rand_number(g, 30, 50)
    ch.baseki = rand_number(g, 30, 50)
    _roll_starting_abilities(g, ch)


# In the order of the ability penalty's roll: none, str, con, wis, intel, cha, dex
_ABILITIES = ("", "str", "con", "wis", "intel", "cha", "dex")


def _add_ability(ch: char_data, which: int, n: int) -> None:
    if which:
        name = _ABILITIES[which]
        setattr(ch.real_abils, name, getattr(ch.real_abils, name) + n)


# What an answer does to a base stat (PL, ST or KI): a fixed amount, a rand_number range added or taken away, or
# roll_stats' roll
_NONE, _FIXED, _ADD, _TAKE, _DICE = range(5)


@dataclass(frozen=True, slots=True)
class _gain:
    how: int = _NONE
    lo: int = 0
    hi: int = 0  # for dice, roll_stats' type and bonus


def _plus(n: int) -> _gain:
    return _gain(_FIXED, n, 0)


def _add(lo: int, hi: int) -> _gain:
    return _gain(_ADD, lo, hi)


def _take(lo: int, hi: int) -> _gain:
    return _gain(_TAKE, lo, hi)


def _dice(type_: int, bonus: int) -> _gain:
    return _gain(_DICE, type_, bonus)


def _gained(g: GameWorld, ch: char_data, how: _gain) -> int:
    if how.how == _FIXED:
        return how.lo
    if how.how == _ADD:
        return rand_number(g, how.lo, how.hi)
    if how.how == _TAKE:
        return -rand_number(g, how.lo, how.hi)
    if how.how == _DICE:
        return roll_stats(g, ch, how.lo, how.hi)
    return 0


@dataclass(frozen=True, slots=True)
class _answer:
    """An answer, and what it does, in this order."""

    text: str = ""  # empty past the last
    alignment: int = 0  # added
    gold_add: int = 0
    gold_set: int = -1  # or left alone
    pl: _gain = _gain()
    st: _gain = _gain()
    ki: _gain = _gain()
    raise_: int = 0  # an ability raised by one
    choice: int = 0  # or left alone
    flag: player_flag | None = None  # a PLR_* set, or none


@dataclass(frozen=True, slots=True)
class _question:
    state: int
    gap: bool  # a blank line before "Answer the following question"
    ask: str
    answers: tuple[_answer, ...] = ()  # or none, and choices shows them
    choices: Callable[[GameWorld, descriptor_data], None] | None = None


def _long_lived(ch: char_data) -> bool:
    """Question 10's choices: the last two ages depend on the race."""
    return char_is_kai(ch) or char_is_demon(ch) or char_is_majin(ch)


def _show_ages(g: GameWorld, d: descriptor_data) -> None:
    ch = nn(d.character)
    write_to_output(g, d, "@B1@W)@C  8@n    @B2@W)@C 10@n\r\n")
    write_to_output(g, d, "@B3@W)@C 12@n    @B4@W)@C 14@n\r\n")
    write_to_output(g, d, "@B5@W)@C 16@n    @B6@W)@C 18@n\r\n")
    write_to_output(g, d, "@B7@W)@C 20@n    @B8@W)@C 22@n\r\n")
    write_to_output(g, d, "@B9@W)@C 24@n    @BA@W)@C 26@n\r\n")
    write_to_output(g, d, "@BB@W)@C 28@n    @BC@W)@C 30@n\r\n")
    write_to_output(g, d, "@BD@W)@C 40@n    @BE@W)@C 50@n\r\n")
    write_to_output(g, d, "@BF@W)@C 60@n    @BG@W)@C 65@n\r\n")
    if _long_lived(ch):
        write_to_output(g, d, "@BH@W)@C 500@n   @BI@W)@C 800@n\r\n")
    elif char_is_namek(ch):
        write_to_output(g, d, "@BH@W)@C 250@n   @BI@W)@C 400@n\r\n")
    else:
        write_to_output(g, d, "@BH@W)@C 70@n    @BI@W)@C 75@n\r\n")


_STR, _CON, _WIS, _INTEL, _CHA, _DEX = 1, 2, 3, 4, 5, 6

# The ten questions, in order; question 10 (the age) has its own handler.
_QUESTIONS = (
    _question(CON_Q1, False, "@wYou go to train one day, but do not know the best\r\nway to approach it, What do you do?\r\n", (
        _answer("Ask someone with more experience what to do.", pl=_dice(5, 25), st=_dice(8, 50), ki=_dice(6, 50)),
        _answer("Jump in with some nice classic pushups!", pl=_dice(5, 55), st=_dice(8, 40), ki=_dice(6, 40)),
        _answer("Search for something magical to increase my strength.", pl=_dice(5, 125), st=_dice(8, 50), ki=_dice(6, 40)),
        _answer("Practice my favorite skills instead of working just on my body.", pl=_dice(5, 65), st=_dice(8, 65), ki=_dice(6, 65), flag=player_flag.skillp),
        _answer("Spar with a friend so we can both improve our abilities.", pl=_dice(5, 75), st=_dice(8, 100), ki=_dice(6, 75)))),
    _question(CON_Q2, False, "@wYou are faced with the strongest opponent you have ever\r\nfaced in your life. You both have beat each other to the\r\nlimits of both your strengths. A situation has presented \r\nan opportunity to win the fight, what do you do?\r\n", (
        _answer("Kill my opponent in a very brutal fashion!", alignment=-200),
        _answer("Disable my opponent, but spare their life.", alignment=100),
        _answer("Kill my opponent, I have no other choice.", alignment=10),
        _answer("Try to evade my opponent till I can get away.", alignment=0),
        _answer("Take their head clean off and bathe in their blood!", alignment=-400))),
    _question(CON_Q3, False, "@wYou are one day offered a means to gain incredible strength\r\nby some extraordinary means. The only problem is it requires\r\nthe lives of innocents to obtain. What do you do?\r\n", (
        _answer("Hell yeah I take the opportunity to get stronger!", alignment=-100, pl=_plus(100), st=_plus(80), ki=_plus(10)),
        _answer("I refuse to gain unnatural strength.", alignment=10, pl=_plus(25), st=_plus(25), ki=_plus(25)),
        _answer("I refuse to gain strength at the cost of the innocent.", alignment=50, pl=_plus(20), st=_plus(20), ki=_plus(20)),
        _answer("I kill that many innocents before breakfast anyway...", alignment=-200, pl=_plus(100), st=_plus(100), ki=_plus(100)))),
    _question(CON_Q4, False, "@wOne day you are offered a way to make a lot of money, but in order\r\nto do so you will need to stop training for a whole month to\r\nhandle business. What do you do?\r\n", (
        _answer("I take the opportunity, with more money I can train better later.", gold_add=1000, pl=_take(10, 30), st=_take(10, 30), ki=_take(10, 30)),
        _answer("I refuse to waste my time. What I need is some nice hard training.", gold_set=0, pl=_add(50, 165), st=_add(50, 165), ki=_add(50, 165)),
        _answer("Hmm. With more money I can live better, certainly that is worth the time.", gold_set=2500, pl=_take(15, 25), st=_take(15, 25), ki=_take(15, 25)),
        _answer("I choose to earn a little money while still training instead.", gold_set=150, pl=_add(25, 80), st=_add(25, 80), ki=_add(25, 80)))),
    _question(CON_Q5, False, "@wYou are introduced to a new way of training one day, what do you do?\r\n", (
        _answer("I prefer my way, it has worked so far.", pl=_add(0, 40)),
        _answer("I am open to new possibilites, sure.", pl=_add(-30, 80)),
        _answer("I will at least try it, for a little while.", pl=_add(-25, 60)),
        _answer("No way is superior to eating spinach everyday...", pl=_add(0, 50)))),
    _question(CON_Q6, True, "@wYou have an enemy before you, what is your prefered method to attack him?@n\r\n", (
        _answer("I prefer to defend rather than attack.", pl=_add(0, 15), st=_add(0, 15), choice=1),
        _answer("I prefer to throw a strong punch at the enemy's throat.", pl=_add(0, 30), choice=2),
        _answer("I prefer to send a devestating kick at the enemy's neck.", pl=_add(0, 30), choice=3),
        _answer("I prefer to smash them with a two-handed slam!", pl=_add(0, 30), choice=4),
        _answer("I prefer to throw one of my many energy attacks!", ki=_add(0, 50), choice=5))),
    _question(CON_Q7, True, "@wYou are camped out one night in a field, the sky is clear and the\r\nstars visible. Looking at them, what thought crosses your mind?@n\r\n", (
        _answer("One day, I am going to conquer every one of those.", alignment=-10, raise_=_STR),
        _answer("I really wish I had brought that special someone along as this is a great night for romance", alignment=10, raise_=_CHA),
        _answer("Those stars hold greater meaning to you than just planets, they dictate\r\nyour life or guide you and those arround you in one form or another.", raise_=_WIS),
        _answer("You'd very much like to travel into space to get to one of these stars to study all that it holds.", raise_=_INTEL))),
    _question(CON_Q8, True, "@wOne day, you are on the way home. You happen to walk past two\r\nof your best friends about to lock horns. Do you@n\r\n", (
        _answer("You try to talk them out of it. With a silver tongue, you can stop the fight before it has began.", alignment=10, raise_=_CHA),
        _answer("It's clear that they are quite chuffed about something, you could stop the fight now but they may just try again later. It's best to investigate and find out the source of the problem.", alignment=20, raise_=_WIS),
        _answer("Pick the one you like the most and help them to win.", alignment=-10, raise_=_STR),
        _answer("You try to sneak past them, reckoning no matter what you do there its a no win situation, so long as they don't see you.", alignment=-20, raise_=_DEX))),
    _question(CON_Q9, True, "@wAs a kid you were confronted with this. On the way from the bakery,\r\na group of kids corner you in an alley and the leader demands that\r\nyou surrender your jam donut to him. Do you...@n\r\n", (
        _answer("Throw the donut up in the air, hoping that the leader will pay enough attention to it so that you can get at least one good shot in.", raise_=_STR),
        _answer("Surrender the donut for now but come back later with your friends and gain your revenge.", alignment=-30, raise_=_WIS),
        _answer("Give him the donut, then return to the baker. You tell him a sob story and convince him to give you a replacement donut.", alignment=-10, raise_=_CHA),
        _answer("It's better just to do as he says and leave it to that. After all its only a donut.", alignment=-5, raise_=_INTEL))),
    _question(CON_QX, True, "@wWhat do you wish your starting age to be?@n\r\n", (), _show_ages),
)  # fmt: skip


def _question_number(state: int) -> int:
    return next(i for i, q in enumerate(_QUESTIONS) if q.state == state)


def _ask_question(g: GameWorld, d: descriptor_data) -> None:
    """CON_Q1 to CON_QX. Question 1's heading is its caller's."""
    n = _question_number(d.connected)
    q = _QUESTIONS[n]
    if n + 1 > 1:
        write_to_output(g, d, str_format("\r\n@WQuestion (@G{:d}@W out of @g10@W)\r\n", n + 1))
    if q.gap:
        write_to_output(g, d, "\r\n")
    write_to_output(g, d, "@YAnswer the following question:\r\n")
    write_to_output(g, d, q.ask)
    write_to_output(g, d, "@D---------------------------------------@n\r\n")
    if q.choices is not None:
        q.choices(g, d)
    for i, a in enumerate(q.answers):
        write_to_output(g, d, str_format("@B{:d}@W)@C {}@n\r\n", i + 1, a.text))
    write_to_output(g, d, "@w\r\nMake a selection:@n\r\n")


def _apply_answer(g: GameWorld, ch: char_data, a: _answer) -> None:
    if a.alignment:
        ch.alignment = ch.alignment + a.alignment
    if a.gold_add:
        char_set_gold(ch, char_get_gold(ch) + a.gold_add)
    if a.gold_set >= 0:
        char_set_gold(ch, a.gold_set)
    if a.pl.how != _NONE:
        ch.basepl = getBasePL(ch) + _gained(g, ch, a.pl)
    if a.st.how != _NONE:
        ch.basest = getBaseST(ch) + _gained(g, ch, a.st)
    if a.ki.how != _NONE:
        ch.baseki = getBaseKI(ch) + _gained(g, ch, a.ki)
    _add_ability(ch, a.raise_, 1)
    if a.choice:
        ch.choice = a.choice
    if a.flag is not None:
        char_plr_set(ch, a.flag, True)


def _answers_alignment(d: descriptor_data) -> int:
    """The alignment the answers picked give, added to the character's when they're applied."""
    return sum(_QUESTIONS[i].answers[a].alignment for i, a in enumerate(d.chargen.answers))


def _state_question(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_Q1 to CON_Q9"""
    n = _question_number(d.connected)
    c = _first_char(arg)
    if c < "1" or ord(c) >= ord("1") + len(_QUESTIONS[n].answers):
        _reject_option(g, d)
        return
    d.chargen.answers[n] = ord(c) - ord("1")
    _next_step(g, d)


_AGES = (8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 40, 50, 60, 65)
_OLD_AGES = ((500, 800), (250, 400), (70, 75))  # long-lived, Namek, everyone else


def _age_chosen(ch: char_data, choice: int) -> int:
    """Question 10's age, by the choice's position: the last two depend on the race."""
    if choice < len(_AGES):
        return _AGES[choice]
    return _OLD_AGES[0 if _long_lived(ch) else 1 if char_is_namek(ch) else 2][choice - 16]


def _state_qx(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_QX: starting age"""
    choice = _menu_choice(arg, "123456789abcdefghi")
    if choice < 0:
        _reject_option(g, d)
        return
    d.chargen.age = choice
    char_set_ccpoints(nn(d.character), 10 if char_is_hoshijin(nn(d.character)) else 5)
    _next_step(g, d)


_ALIGNMENTS = (1000, 799, 599, 299, 0, -299, -599, -799, -1000)  # CON_ALIGN's, from 1


def _state_align(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_ALIGN: keep the questionnaire's alignment, or pick one at a cost"""
    choice = _menu_choice(arg, "k123456789")
    if choice < 0:
        write_to_output(g, d, "That is not an acceptable option! Choose again...\r\n")
        return
    d.chargen.alignment = choice
    if choice == 0:
        write_to_output(
            g,
            d,
            "@CWould you like to keep skills gained from your sensei/race combo (skills, not abilities)\r\nor would you prefer to keep those skill slots empty? If you choose\r\nto forget then you will receive 200 PS in exchange.@n\r\n",
        )
    else:
        write_to_output(
            g,
            d,
            "@CWould you like to keep skills gained from your sensei/race combo (skills, not abilities)\r\nor would you prefer to keep those skill slots empty? If you choose\r\nto forget then you get 200 PS in exchange.@n\r\n",
        )
    _next_step(g, d)


def _state_skills(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_SKILLS: keep the sensei/race skills, or forget them for 200 practice sessions"""
    forget = str_eq_nocase(arg, "forget")
    if not forget and not str_eq_nocase(arg, "keep"):
        _show_skills_prompt(g, d)
        return
    d.chargen.forget = forget
    _next_step(g, d)


def _ask_genomes(g: GameWorld, d: descriptor_data) -> None:
    """Entering CON_GENOME: a mutant's mutation, or a bio's two genomes."""
    ch = nn(d.character)
    if char_is_mutant(ch):
        _show_mutation_menu(g, d, "\n@RSelect a mutation. A second will be chosen automatically..\n", d.chargen.forget)
    else:
        _show_genome_menu(g, d, "\n@RSelect two genomes to be your primary DNA strains.\n")
    write_to_output(g, d, "@wChoose: ")
    ch.genome[0] = 0
    ch.genome[1] = 0
    d.connected = CON_GENOME


# ---- Genomes, traits and stats ---------------------------------------


def _mutant_genome(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """Mutants pick one mutation; the next input rolls the second, and the one after moves on."""
    ch = nn(d.character)
    _show_mutation_menu(g, d, "\n@RSelect a mutation. A second will be chosen automatically..\n", True)
    write_to_output(g, d, "\n@wChoose: ")
    if ch.genome[0] > 0 and ch.genome[1] <= 0:
        num = rand_number(g, 1, 8)
        while num == ch.genome[0]:
            num = rand_number(g, 1, 8)
        write_to_output(
            g,
            d,
            str_format("@CRolling second mutation... Your second mutation is @D[@Y{}@D]@n\r\n", _MUTATION_NAMES[num]),
        )
        ch.genome[1] = num
    elif ch.genome[1] > 0:
        _next_step(g, d)
    elif not arg:
        write_to_output(g, d, "That is not an acceptable choice!\r\n")
        write_to_output(g, d, "\n@wChoose: ")
    else:
        choice = int32(c_atol(arg))
        if choice < 1 or choice > 10:
            write_to_output(g, d, "That is not an acceptable choice!\r\n")
            return
        write_to_output(g, d, str_format("@CYou have chosen the mutation @D[@Y{}@D]@n\r\n", _MUTATION_NAMES[choice]))
        ch.genome[0] = choice


def _bio_genome(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """Bios pick two different genomes; the input after the second moves on."""
    ch = nn(d.character)
    if ch.genome[1] > 0:
        _next_step(g, d)
        return
    if not arg:
        _show_genome_menu(g, d, "@RSelect two genomes to be your primary DNA strains.\n")
        _show_chosen_genomes(g, d)
        write_to_output(g, d, "\n@wChoose: ")
        return
    select = int32(c_atol(arg))
    if select > 8 or select < 1:
        _show_genome_menu(g, d, "@RSelect two genomes to be your primary DNA strains.\n")
        write_to_output(g, d, "@RThat is not an acceptable selection. @WTry again:@n\n")
        return
    if ch.genome[0] == 0:
        ch.genome[0] = select
    elif ch.genome[0] == select:
        write_to_output(g, d, "You can't choose the same thing for both genomes!\r\n")
        write_to_output(g, d, "\n@wChoose: ")
        return
    else:
        ch.genome[1] = select
    _show_genome_menu(g, d, "@RSelect two genomes to be your primary DNA strains.\n")
    _show_chosen_genomes(g, d)


def _state_genome(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_GENOME"""
    if char_is_mutant(nn(d.character)):
        _mutant_genome(g, d, arg)
    else:
        _bio_genome(g, d, arg)


# ---- The order of creation, and the effects made at its end ----------


def _asked_racial(ch: char_data) -> bool:
    return char_is_halfbreed(ch) or char_is_android(ch)


def _asked_sex(ch: char_data) -> bool:
    return not char_is_namek(ch)


def _asked_hair_color(ch: char_data) -> bool:
    """the colour of hair, or of a female Arlian's wings"""
    return _has_length(ch) and (ch.hairl != HAIRL_BALD if _has_hair(ch) else char_is_arlian(ch) and char_is_female(ch))


def _asked_hair_style(ch: char_data) -> bool:
    return _asked_hair_color(ch) and not char_is_arlian(ch)


def _asked_genomes(ch: char_data) -> bool:
    return char_is_bio(ch) or char_is_mutant(ch)


def _skip_sex(ch: char_data) -> None:
    ch.sex = SEX_NEUTRAL


def _skip_hair_color(ch: char_data) -> None:
    ch.hairc = HAIRC_NONE
    ch.hairs = HAIRS_NONE


def _skip_hair_style(ch: char_data) -> None:
    ch.hairs = HAIRS_NONE


def _enter_bonuses(g: GameWorld, d: descriptor_data) -> None:
    _ask_bonuses(g, d, "@wChoose: ")


@dataclass(frozen=True, slots=True)
class _step:
    """A step of creation: who is asked it (everyone, without), what not being asked sets, and what entering it shows,
    where that isn't its state's prompt."""

    state: int
    asked: Callable[[char_data], bool] | None = None
    skipped: Callable[[char_data], None] | None = None
    enter: Callable[[GameWorld, descriptor_data], None] | None = None


_STEPS = (
    _step(CON_QRACE),
    _step(CON_RACIAL, _asked_racial),
    _step(CON_QSEX, _asked_sex, _skip_sex),
    _step(CON_HAIRL, _has_length),
    _step(CON_HAIRC, _asked_hair_color, _skip_hair_color),
    _step(CON_HAIRS, _asked_hair_style, _skip_hair_style),
    _step(CON_SKIN),
    _step(CON_EYE),
    _step(CON_DISTFEA),
    _step(CON_HW),
    _step(CON_AURA),
    _step(CON_QCLASS),
    _step(CON_ANDROID, char_is_android),
    _step(CON_Q1), _step(CON_Q2), _step(CON_Q3), _step(CON_Q4), _step(CON_Q5), _step(CON_Q6), _step(CON_Q7),
    _step(CON_Q8), _step(CON_Q9), _step(CON_QX),
    _step(CON_ALIGN),
    _step(CON_SKILLS),
    _step(CON_GENOME, _asked_genomes, None, _ask_genomes),
    _step(CON_BONUS, None, None, _enter_bonuses),
)  # fmt: skip


def _next_step(g: GameWorld, d: descriptor_data) -> None:
    """On from the step d is at to the next it's asked."""
    at = CON_QRACE if d.connected == CON_RACE_HELP else CON_QCLASS if d.connected == CON_CLASS_HELP else d.connected
    n = next(i for i, s in enumerate(_STEPS) if s.state == at)
    ch = nn(d.character)
    for s in _STEPS[n + 1 :]:
        if s.asked is None or s.asked(ch):
            if s.enter is not None:
                s.enter(g, d)
            else:
                enter_state(g, d, s.state)
            return
        if s.skipped is not None:
            s.skipped(ch)


def _apply_draft(g: GameWorld, d: descriptor_data) -> None:
    """What the draft's choices do, in the order they were made: the size, the base stats and abilities rolled and then
    each answer, the age, the alignment chosen over the answers', the skills forgotten, the genomes'."""
    ch = nn(d.character)
    dr = d.chargen
    h0, h1, w0, w1 = _size_ranges(ch)[dr.size]
    ch.height = rand_number(g, h0, h1)
    ch.weight = rand_number(g, w0, w1)
    _roll_starting_stats(g, ch)
    for i, a in enumerate(dr.answers):
        _apply_answer(g, ch, _QUESTIONS[i].answers[a])
    ch.time.birth = game_now(g) - _age_chosen(ch, dr.age) * SECS_PER_MUD_YEAR
    if dr.alignment > 0:  # at a cost
        ch.alignment = _ALIGNMENTS[dr.alignment - 1]
        loseBasePLPercent(ch, 0.2, False)
        _add_ability(ch, rand_number(g, 1, 6), -1)  # and lose a random point of one ability
    if dr.forget:
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) + 200)
        char_plr_set(ch, player_flag.forget, True)
    if char_is_mutant(ch):
        if ch.genome[0] == 3:
            ch.real_abils.dex += 10
        elif ch.genome[0] == 9:
            char_set_skills_base(ch, SKILL_TELEPATHY, 50)
        if ch.genome[1] == 3:  # quirk: a second Innate Telepathy gives none
            ch.real_abils.dex += 10
    elif char_is_bio(ch) and (ch.genome[0] == 7 or ch.genome[1] == 7):
        char_set_skills_base(ch, SKILL_TELEPATHY, 30)
        char_set_skills_base(ch, SKILL_FOCUS, 30)


def _state_traits(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_BONUS / CON_NEGATIVE: buy bonus traits, or take negative ones for points"""
    negatives = d.connected == CON_NEGATIVE
    ch = nn(d.character)
    if not arg:
        _display_bonus_menu(g, ch, negatives)
        send_to_char(g, ch, "@wChoose: ")
    elif str_eq_nocase(arg, "n" if negatives else "b"):
        _display_bonus_menu(g, ch, negatives)
        send_to_char(g, ch, "@RYou are already in that menu.\r\n")
        send_to_char(g, ch, "@wChoose: ")
    elif str_eq_nocase(arg, "b" if negatives else "n"):
        _display_bonus_menu(g, ch, not negatives)
        send_to_char(g, ch, "@wChoose: ")
        d.connected = CON_BONUS if negatives else CON_NEGATIVE
    elif str_eq_nocase(arg, "x"):
        _apply_draft(g, d)
        if negatives:  # negatives can take base stats to zero or below
            if getBasePL(ch) <= 0:
                ch.basepl = 90
            if getBaseKI(ch) <= 0:
                ch.baseki = 90
            if getBaseST(ch) <= 0:
                ch.basest = 90
        _finish_bonuses(g, d)
    elif (value := _trait_choice(arg, negatives)) == -1:
        _display_bonus_menu(g, ch, negatives)
        send_to_char(g, ch, "@RThat is not an option.\r\n")
        send_to_char(g, ch, "@wChoose: ")
    else:
        _exchange_ccpoints(g, ch, value)
        send_to_char(g, ch, "@wChoose: ")


def _state_qrollstats(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_QROLLSTATS: the configured way of setting base stats, then the end of creation"""
    ch = nn(d.character)
    reroll = g.config_info.play.reroll_player
    method = g.config_info.creation.method
    if reroll and method == CEDIT_CREATION_METHOD_1:
        if _first_char(arg).upper() != "Y":
            cedit_creation(g, ch)
            _show_rolled_stats(g, d)
            write_to_output(g, d, "\r\n\r\nKeep these stats? (y/N)")
            return
    elif method in (CEDIT_CREATION_METHOD_2, CEDIT_CREATION_METHOD_3):
        if reroll and method == CEDIT_CREATION_METHOD_2:
            if _first_char(arg).upper() != "Y":
                cedit_creation(g, ch)
                _show_rolled_stats(g, d)
                write_to_output(g, d, "Initial statistics, you may reassign individual numbers\r\n")
                write_to_output(g, d, "between statistics after choosing yes.\r\n")
                write_to_output(g, d, "\r\n\r\nKeep these stats? (y/N)")
                return
        else:
            cedit_creation(g, ch)
        start_stat_points(g, d, g.config_info.play.initial_points if method == CEDIT_CREATION_METHOD_3 else 0)
        d.connected = CON_QSTATS
        stats_disp_menu(g, d)
        return
    else:
        cedit_creation(g, ch)
    _finish_creation(g, d)


def _state_qstats(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """CON_QSTATS: assigning points to stats (creation methods 2 and 3)"""
    if not parse_stats(g, d, arg):
        return
    if d.olc is not None:
        d.olc = None
    _finish_creation(g, d)
    ch = nn(d.character)
    char_set_rp(ch, d.acct.rpp)
    a = ch.aff_abils
    total = cdiv(a.str, 2) + cdiv(a.con, 2) + cdiv(a.wis, 2) + cdiv(a.intel, 2) + cdiv(a.dex, 2) + cdiv(a.cha, 2)
    total -= 30
    mudlog(g, LOG_CMP, ADMLVL_GOD, True, "Str: {:>2d} Dex: {:>2d} Con: {:>2d} Int: {:>2d} Wis:  {:>2d} Cha: {:>2d} mod total: {:>2d}",
           a.str, a.dex, a.con, a.intel, a.wis, a.cha, total)  # fmt: skip


CHARGEN_STATES = (
    con_state(CON_QRACE, _state_qrace, _display_races),
    con_state(CON_RACE_HELP, _state_qrace, _display_races_help),
    con_state(CON_RACIAL, _state_racial, _show_racial_menu),
    con_state(CON_QSEX, _state_qsex, _show_sex_prompt),
    con_state(CON_HAIRL, _state_appearance, _show_length_menu),
    con_state(CON_HAIRC, _state_appearance, _show_color_menu),
    con_state(CON_HAIRS, _state_appearance, _show_hair_style_menu),
    con_state(CON_SKIN, _state_appearance, _show_skin_menu),
    con_state(CON_EYE, _state_appearance, _show_eye_menu),
    con_state(CON_DISTFEA, _state_appearance, _show_feature_menu),
    con_state(CON_HW, _state_hw, _show_size_menu),
    con_state(CON_AURA, _state_appearance, _show_aura_menu),
    con_state(CON_QCLASS, _state_qclass, _display_classes),
    con_state(CON_CLASS_HELP, _state_qclass, _display_classes_help),
    con_state(CON_ANDROID, _state_android, _show_model_menu),
    con_state(CON_Q1, _state_question, _ask_question),
    con_state(CON_Q2, _state_question, _ask_question),
    con_state(CON_Q3, _state_question, _ask_question),
    con_state(CON_Q4, _state_question, _ask_question),
    con_state(CON_Q5, _state_question, _ask_question),
    con_state(CON_Q6, _state_question, _ask_question),
    con_state(CON_Q7, _state_question, _ask_question),
    con_state(CON_Q8, _state_question, _ask_question),
    con_state(CON_Q9, _state_question, _ask_question),
    con_state(CON_QX, _state_qx, _ask_question),
    con_state(CON_ALIGN, _state_align, _show_alignment_menu),
    con_state(CON_SKILLS, _state_skills, _show_skills_prompt),
    con_state(CON_GENOME, _state_genome),
    con_state(CON_BONUS, _state_traits),
    con_state(CON_NEGATIVE, _state_traits),
    con_state(CON_QROLLSTATS, _state_qrollstats),
    con_state(CON_QSTATS, _state_qstats),
)


# ---- Statedit: character creation's stat points (olc/statedit.cpp) --------------------------------------------------

# A base stat: the menu's letter for it, and its field
_STATS = (("s", "str"), ("i", "intel"), ("w", "wis"), ("d", "dex"), ("n", "con"), ("c", "cha"))


class stat_points(olc_session):
    """Character creation's stat points: a pool the new character's base stats are bought from."""

    def __init__(self) -> None:
        self.points = 0  # left in the pool
        self.asking: str | None = None  # the stat a value is being asked for, or None for the menu

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        parse_stats(g, d, line)

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        """only on a disconnection: creation ends the points itself"""
        ch = nn(d.character)
        mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "OLC: {} stops editing zone {:d} allowed zone {:d}", char_get_name(ch),
               raw_or_none(None), raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        ch = nn(d.character)
        r = ch.real_abils
        send_to_char(g, ch,
                     "\r\n@W-<[@y==========@B[ @YCWG @B]@y==========@W]>-\r\n <| Total Points Left: @m{:>3d}@W    |>     You should select the letter of the score you\r\n <|                           |>     wish to adjust.  When prompted, enter the new score,\r\n <| = Select a stat:          |>     NOT the amount to add.  NOTE: If you quit before you\r\n <| @BS@W) @rStrength     : @m{:>3d}@W     |>     assign all the points, you will lose them forever.\r\n <| @BD@W) @rDexterity    : @m{:>3d}@W     |>     If your points are at zero, you may still reassign\r\n <| @BN@W) @rConstitution : @m{:>3d}@W     |>     points by lowering any statistic, then add those\r\n <| @BI@W) @rIntelligence : @m{:>3d}@W     |>     points to the statistic of your choice.\r\n <| @BW@W) @rWisdom       : @m{:>3d}@W     |>\r\n <| @BC@W) @rCharisma     : @m{:>3d}@W     |>\r\n <| @BQ@W) @CQuit@W                   |>\r\n-<[@y===========================@W]>-@n\r\n\r\n",
                     self.points, r.str, r.dex, r.con, r.intel, r.wis, r.cha)  # fmt: skip
        send_to_char(g, ch, "Enter Letter to Change: ")
        self.asking = None

    def assign(self, g: GameWorld, stat: int, line: str) -> int:
        """The new value of a stat, from what's typed: its old value goes back into the pool, and the new one comes
        out."""
        if stat > 0:
            self.points += stat
        wanted = parse_int(line)
        value = self.points if wanted > self.points else wanted
        if value > 100:
            value = self.points if self.points < 100 else 100
        if value < 3:
            value = 3
        # This should throw an error!
        if self.points <= 0:
            value = 0
            self.points = 0
            mudlog(g, LOG_NRM, ADMLVL_IMMORT, True, "Stat total below 0: possible code error")
        self.points -= value
        return value


def start_stat_points(g: GameWorld, d: descriptor_data, points: int) -> None:
    if d.olc is None:
        d.olc = stat_points()
    session = d.olc
    assert isinstance(session, stat_points)
    session.points = points


def stats_disp_menu(g: GameWorld, d: descriptor_data) -> None:
    session = d.olc
    assert isinstance(session, stat_points)
    session.menu(g, d)


def parse_stats(g: GameWorld, d: descriptor_data, line: str) -> bool:
    pool = d.olc
    assert isinstance(pool, stat_points)
    ch = nn(d.character)
    if pool.asking is not None:
        name = pool.asking
        setattr(ch.real_abils, name, pool.assign(g, getattr(ch.real_abils, name), line))
        pool.menu(g, d)
        return False
    choice = _first_char(line).lower()
    if choice == "q":
        return True
    stat = next((name for key, name in _STATS if key == choice), None)
    if choice != "\0" and stat is not None:
        pool.asking = stat
        send_to_char(g, ch, "Enter new value: ")
    else:
        pool.menu(g, d)
    return False


def cedit_creation(g: GameWorld, ch: char_data) -> None:
    """(class.cpp) The configured creation method's stats; every method is the same now."""
    racial_body_parts(ch)
    char_reset_aff_abils(ch)
