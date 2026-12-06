"""Character creation, as libs/dbat/src/net/chargen.cpp, with the stat points of creation methods 2 and 3
(olc/statedit.cpp): the race, the looks, the sensei, the questionnaire, the alignment, the skills, the genomes and the
traits, each a connection state of its own (each registered as its state's menu, net/menus.py)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import Enum, auto

from dbat.consts import (
    SECS_PER_MUD_YEAR,
    AdminLevel,
    AuraColor,
    BonusTrait,
    ConnectionState,
    CreationMethod,
    DistinguishingFeature,
    EyeColor,
    HairColor,
    HairLength,
    HairStyle,
    LogLevel,
    Mutation,
    PlayerFlag,
    Sex,
    SkinColor,
)
from dbat.entities import Character
from dbat.entities.character_utils import (
    align_name,
)
from dbat.entities.flags import set_flag
from dbat.game_enum import GameEnum
from dbat.net.menus import menu
from dbat.net.messages import show_help
from dbat.olc.editor import Editor
from dbat.races import Race, genome_by_id, genome_name
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.storage.players import save_index, save_player
from dbat.systems.player_index import create_entry
from dbat.systems.races import racial_body_parts
from dbat.util.asserts import nn
from dbat.util.cscan import c_atol
from dbat.util.log import mudlog
from dbat.util.match import partial_match
from dbat.util.rng import rand_number
from dbat.util.stringutils import parse_int, str_eq_nocase
from dbat.vnum import raw_or_none
lazy from dbat.net.session import GameSession

__all__ = ["StatPoints"]


def _first_char(s: str) -> str:
    return s[:1] or "\0"


def _list_races(ch: Character) -> None:
    i = 0
    for r in Race.all():
        if not r.playable or not r.allows_sex(ch.sex):
            continue
        i += 1
        ch.send("@C{:<15}@D[@R{:d} RPP@D]@n{}", r.name, r.rpp_cost, "\r\n" if not i % 2 else "   ")


def _display_races(d: GameSession) -> None:
    ch = nn(d.character)
    ch.send("\r\n@YRace SELECTION menu:\r\n@D---------------------------------------\r\n@n")
    _list_races(ch)
    ch.send("\n @BR@W) @CRandom Race Selection!\r\n@n")
    ch.send("\n @BT@W) @CToggle between SELECTION/HELP Menu\r\n@n")
    ch.send("\n@WRace: @n")


def _list_senseis(ch: Character) -> None:
    i = 0
    for s in Sensei.all():
        if not s.pc_ok or not s.available_for(ch.race):
            continue
        i += 1
        ch.send("@C{}@n{}", s.name, "\r\n" if not i % 2 else "\t")


def _display_classes(d: GameSession) -> None:
    ch = nn(d.character)
    ch.send("\r\n@YSensei SELECTION menu:\r\n@D--------------------------------------\r\n@n")
    _list_senseis(ch)
    ch.send("\n @BR@W) @CRandom Sensei Selection!\r\n@n")
    ch.send("\n @BT@W) @CToggle between SELECTION/HELP Menu\r\n@n")
    ch.send("\n@WSensei: @n")


def _display_races_help(d: GameSession) -> None:
    ch = nn(d.character)
    ch.send("\r\n@YRace HELP menu:\r\n@G--------------------------------------------\r\n@n")
    _list_races(ch)
    ch.send("\n @BT@W) @CToggle between SELECTION/HELP Menu\r\n@n")
    ch.send("\n@WHelp on Race #: @n")


def _display_classes_help(d: GameSession) -> None:
    ch = nn(d.character)
    ch.send("\r\n@YClass HELP menu:\r\n@G-------------------------------------------\r\n@n")
    _list_senseis(ch)
    ch.send("\n @BT@W) @CToggle between SELECTION/HELP Menu\r\n@n")
    ch.send("\n@WHelp on Class #: @n")


# ---- Traits: the bonuses and negatives --------------------------------


class _Bar(Enum):
    """What stops a character taking a trait: another trait taken already, or being an android or a demon."""

    TAKEN = auto()
    ANDROID = auto()
    DEMON = auto()


@dataclass(frozen=True, slots=True)
class _TraitBar:
    when: _Bar
    other: BonusTrait | None = None  # the trait, for taken
    says: str = ""  # what to say instead of the usual, if anything


def _excludes(other: BonusTrait, says: str = "") -> _TraitBar:
    return _TraitBar(_Bar.TAKEN, other, says)


def _not_android(says: str = "") -> _TraitBar:
    return _TraitBar(_Bar.ANDROID, None, says)


def _not_demon(says: str) -> _TraitBar:
    return _TraitBar(_Bar.DEMON, None, says)


@dataclass(frozen=True, slots=True)
class _Trait:
    line: str  # its line in the menu, the cost included
    cost: int  # negative for a bonus (points spent), positive for a negative (points gained)
    bars: tuple[_TraitBar, ...] = field(default_factory=tuple)  # checked in order


# In BonusTrait's order. Most exclusions go both ways, each written at both ends.
_TRAITS: dict[BonusTrait, _Trait] = dict(zip(BonusTrait, (
    # the bonuses: they cost points
    _Trait("Thrifty     - -10% Shop Buy Cost and +10% Shop Sell Cost             @D[@G-2pts @D]", -2,
           (_excludes(BonusTrait.IMPULSE),)),
    _Trait("Prodigy     - +25% Experience Gained Until Level 80                  @D[@G-5pts @D]", -5),
    _Trait("Quick Study - Character auto-trains skills faster                    @D[@G-3pts @D]", -3,
           (_excludes(BonusTrait.SLOW_LEARNER),)),
    _Trait("Die Hard    - Life Force's PL regen doubled, but cost is the same    @D[@G-6pts @D]", -6,
           (_not_android(),)),
    _Trait("Brawler     - Physical attacks do 20% more damage                    @D[@G-4pts @D]", -4),
    _Trait("Destroyer   - Damaged Rooms act as regen rooms for you               @D[@G-3pts @D]", -3),
    _Trait("Hard Worker - Physical rewards better + activity drains less stamina @D[@G-3pts @D]", -3,
           (_excludes(BonusTrait.SLACKER),)),
    _Trait("Healer      - Heal/First-aid/Vigor/Repair restore +10%               @D[@G-3pts @D]", -3),
    _Trait("Loyal       - +20% Experience When Grouped As Follower               @D[@G-2pts @D]", -2,
           (_excludes(BonusTrait.LONER),)),
    _Trait("Brawny      - Strength gains +2 every 10 levels, Train STR + 75%     @D[@G-5pts @D]", -5,
           (_excludes(BonusTrait.WIMP),)),
    _Trait("Scholarly   - Intelligence gains +2 every 10 levels, Train INT + 75% @D[@G-5pts @D]", -5,
           (_excludes(BonusTrait.DULL),)),
    _Trait("Sage        - Wisdom gains +2 every 10 levels, Train WIS + 75%       @D[@G-5pts @D]", -5,
           (_excludes(BonusTrait.FOOLISH),)),
    _Trait("Agile       - Agility gains +2 every 10 levels, Train AGL + 75%      @D[@G-4pts @D]", -4,
           (_excludes(BonusTrait.CLUMSY),)),
    _Trait("Quick       - Speed gains +2 every 10 levels, Train SPD + 75%        @D[@G-6pts @D]", -6,
           (_excludes(BonusTrait.SLOW),)),
    _Trait("Sturdy      - Constitution +2 every 10 levels, Train CON + 75%       @D[@G-5pts @D]", -5,
           (_excludes(BonusTrait.FRAIL),)),
    _Trait("Thick Skin  - -20% Physical and -10% ki dmg received                 @D[@G-5pts @D]", -5,
           (_excludes(BonusTrait.THIN_SKIN),)),
    _Trait("Recipe Int. - Food cooked by you lasts longer/heals better           @D[@G-2pts @D]", -2,
           (_not_android("As an android you don't eat.\n\n"),)),
    _Trait("Fireproof   - -50% Fire Dmg taken, -10% ki, immunity to burn         @D[@G-4pts @D]", -4,
           (_not_demon("As a demon you are already fireproof.\r\n"), _excludes(BonusTrait.FIRE_PRONE))),
    _Trait("Powerhitter - 15% critical hits will be x4 instead of x2             @D[@G-4pts @D]", -4,
           (_excludes(BonusTrait.SOFT),)),
    _Trait("Healthy     - 40% chance to recover from ill effects when sleeping   @D[@G-3pts @D]", -3,
           (_excludes(BonusTrait.SICKLY),)),
    _Trait("Insomniac   - Can't Sleep. Immune to yoikominminken and paralysis    @D[@G-2pts @D]", -2,
           (_excludes(BonusTrait.LATE), _not_android())),
    _Trait("Evasive     - +15% to dodge rolls                                    @D[@G-3pts @D]", -3,
           (_excludes(BonusTrait.PUNCHING_BAG),)),
    _Trait("The Wall    - +20% chance to block                                   @D[@G-3pts @D]", -3,
           (_excludes(BonusTrait.PUSHOVER),)),
    _Trait("Accurate    - +20% chance to hit physical, +10% to hit with ki       @D[@G-4pts @D]", -4,
           (_excludes(BonusTrait.POOR_DEPTH),)),
    _Trait("Energy Leech- -2% ki damage received for every 5 character levels,   @D[@G-5pts @D]\n"
           "                  @cas long as you can take that ki to your charge pool.@D        ", -5,
           (_excludes(BonusTrait.INTOLERANT),)),
    _Trait("Good Memory - +2 Skill Slots initially, +1 every 20 levels after     @D[@G-6pts @D]", -6,
           (_excludes(BonusTrait.BAD_MEMORY),)),
    # the negatives: they give points
    _Trait("Soft Touch  - Half damage for all hit locations                      @D[@G+5pts @D]", 5,
           (_excludes(BonusTrait.POWER_HIT),)),
    _Trait("Late Sleeper- Can only wake automatically. 33% every hour if maxed   @D[@G+5pts @D]", 5,
           (_excludes(BonusTrait.INSOMNIAC, "@RLate Sleeper and Insomniac are mutually exclusive.\n\n"),
            _not_android())),
    _Trait("Impulse Shop- +25% shop costs                                        @D[@G+3pts @D]", 3),
    _Trait("Sickly      - Suffer from harmful effects longer                     @D[@G+5pts @D]", 5,
           (_excludes(BonusTrait.HEALTHY),)),
    _Trait("Punching Bag- -15% to dodge rolls                                    @D[@G+3pts @D]", 3,
           (_excludes(BonusTrait.EVASIVE),)),
    _Trait("Pushover    - -20% block chance                                      @D[@G+3pts @D]", 3,
           (_excludes(BonusTrait.WALL),)),
    _Trait("Poor D. Perc- -20% chance to hit with physical, -10% with ki         @D[@G+4pts @D]", 4,
           (_excludes(BonusTrait.ACCURATE),)),
    _Trait("Thin Skin   - +20% physical and +10% ki damage received              @D[@G+4pts @D]", 4,
           (_excludes(BonusTrait.THICK_SKIN),)),
    _Trait("Fireprone   - +50% Fire Dmg taken, +10% ki, always burned            @D[@G+5pts @D]", 5,
           (_excludes(BonusTrait.FIREPROOF),)),
    _Trait("Energy Int. - +2% ki damage received for every 5 character levels,   @D[@G+6pts @D]\n"
           "                  @rif you have ki charged you have 10% chance to lose   \n"
           "                  it and to take 1/4th damage equal to it.@D                    ", 6,
           (_excludes(BonusTrait.LEECH),)),
    _Trait("Coward      - Can't Attack Enemy With 150% Your Powerlevel           @D[@G+6pts @D]", 6),
    _Trait("Arrogant    - Cannot Suppress                                        @D[@G+1pt  @D]", 1),
    _Trait("Unfocused   - Charge concentration randomly breaks                   @D[@G+3pts @D]", 3),
    _Trait("Slacker     - Physical activity drains more stamina                  @D[@G+3pts @D]", 3,
           (_excludes(BonusTrait.HARD_WORKER),)),
    _Trait("Slow Learner- Character auto-trains skills slower                    @D[@G+3pts @D]", 3,
           (_excludes(BonusTrait.QUICK_STUDY),)),
    _Trait("Masochistic - Defense Skills Cap At 75                               @D[@G+5pts @D]", 5),
    _Trait("Mute        - Can't use IC speech related commands                   @D[@G+4pts @D]", 4),
    _Trait("Wimp        - Strength is capped at 45                               @D[@G+6pts @D]", 6,
           (_excludes(BonusTrait.BRAWNY),)),
    _Trait("Dull        - Intelligence is capped at 45                           @D[@G+6pts @D]", 6,
           (_excludes(BonusTrait.SCHOLARLY),)),
    _Trait("Foolish     - Wisdom is capped at 45                                 @D[@G+6pts @D]", 6,
           (_excludes(BonusTrait.SAGE),)),
    _Trait("Clumsy      - Agility is capped at 45                                @D[@G+3pts @D]", 3,
           (_excludes(BonusTrait.AGILE),)),
    _Trait("Slow        - Speed is capped at 45                                  @D[@G+6pts @D]", 6,
           (_excludes(BonusTrait.QUICK),)),
    _Trait("Frail       - Constitution capped at 45                              @D[@G+4pts @D]", 4,
           (_excludes(BonusTrait.STURDY),)),
    _Trait("Sadistic    - Half Experience Gained For Quick Kills                 @D[@G+3pts @D]", 3),
    _Trait("Loner       - Can't Group, +5% Train gains, +10% to physical gains   @D[@G+2pts @D]", 2,
           (_excludes(BonusTrait.LOYAL),)),
    _Trait("Bad Memory  - -5 Skill Slots                                         @D[@G+6pts @D]", 6,
           (_excludes(BonusTrait.GOOD_MEMORY),)),
), strict=True))  # fmt: skip


def _display_bonus_menu(ch: Character, negatives: bool) -> None:
    """The bonuses menu (numbered from 1) or the negatives menu (numbered from 12), with the points left."""
    if not negatives:
        ch.send("\r\n@YBonus Trait SELECTION menu:\r\n@D---------------------------------------\r\n@n")
        for trait, t in _TRAITS.items():
            if not trait.is_negative():
                ch.send("@C{:<2d}@D)@c {} <@g{}@D>\n", trait.id + 1, t.line, "X" if ch.has_bonus(trait) else " ")
        ch.send("\n")
        ch.send("\n@CN@D)@c Show Negatives@n\n")
    else:
        ch.send("@YNegative Trait SELECTION menu:\r\n@D---------------------------------------\r\n@n")
        for trait, t in _TRAITS.items():
            if trait.is_negative():
                ch.send("@R{:<2d}@D)@r {} <@g{}@D>\n", trait.id - 14, t.line, "X" if ch.has_bonus(trait) else " ")
        ch.send("\n@CB@D)@c Show Bonuses@n\n")
    ch.send("@CX@D)@c Exit Traits Section and complete your character@n\n")
    ch.send(
        "@D---------------------------------------\n"
        "[@WCurrent Points Pool@W: @y{:d}@D] [@WPTS From Neg@W: @y{:d}@D]@w\n",
        ch.ccpoints,
        ch.negcount,
    )


def _trait_choice(arg: str, negatives: bool) -> BonusTrait | None:
    """The trait a menu number names, or None. A number in the negatives menu below 12 names a bonus."""
    n = c_atol(arg)
    if n < 1 or n > 51:
        return None
    return BonusTrait.by_id(n + 14 if negatives else n - 1)


def _trait_barred(ch: Character, value: BonusTrait, negatives: bool) -> bool:
    """Whether something stops ch taking the trait; if so, shows the menu again and says what."""
    for bar in _TRAITS[value].bars:
        applies = (
            (bar.other is not None and ch.has_bonus(bar.other))
            or (bar.when is _Bar.ANDROID and ch.race is Race.ANDROID)
            or (bar.when is _Bar.DEMON and ch.race is Race.DEMON)
        )
        if not applies:
            continue
        _display_bonus_menu(ch, negatives)
        if bar.says:
            ch.send(bar.says)
        elif bar.other is not None:
            ch.send("@R{} and {} are mutually exclusive.\n\n", bar.other.label, value.label)
        else:
            ch.send("You can not take {} as an android!@n\r\n", value.label)
        return True
    return False


def _exchange_ccpoints(ch: Character, value: BonusTrait, negatives: bool) -> None:
    """Takes the trait, or gives it back if taken already, paying or refunding its points (in the negatives menu, or
    the bonuses)."""
    t = _TRAITS[value]

    if ch.has_bonus(value):
        if ch.ccpoints - t.cost < 0:
            _display_bonus_menu(ch, negatives)
            ch.send("@RYou must unselect some bonus traits first.\r\n")
            return
        ch.ccpoints = ch.ccpoints - t.cost
        if t.cost > 0:
            ch.negcount = ch.negcount - t.cost
        ch.set_bonus(value, 0)
        _display_bonus_menu(ch, negatives)
        ch.send("@GYou cancel your selection of {}.\r\n", value.label)
        return

    if not negatives:
        if value.is_negative():
            _display_bonus_menu(ch, negatives)
            ch.send("@RYou are not in the negatives menu, enter N to switch.\r\n")
            return
        if ch.ccpoints + t.cost < 0:
            _display_bonus_menu(ch, negatives)
            ch.send("@RYou do not have enough points for {}.\r\n", value.label)
            return
        if _trait_barred(ch, value, negatives):
            return
        ch.ccpoints = ch.ccpoints + t.cost
        ch.set_bonus(value, 1)
        _display_bonus_menu(ch, negatives)
        ch.send("@GYou select the bonus {}\r\n", value.label)
        return

    if not value.is_negative():
        _display_bonus_menu(ch, negatives)
        ch.send("@RYou are not in the bonuses menu, enter B to switch.\r\n")
        return
    count = 0  # the points the negatives taken give
    for trait, other in _TRAITS.items():
        if trait.id >= 14 and ch.bonus(trait) > 1:
            count += other.cost
    if t.cost + count > 10:
        _display_bonus_menu(ch, negatives)
        ch.send("@RYou can not have more than +10 points from negatives.\r\n")
        return
    if _trait_barred(ch, value, negatives):
        return
    ch.ccpoints = ch.ccpoints + t.cost
    ch.negcount = ch.negcount + t.cost
    ch.set_bonus(value, 2)
    _display_bonus_menu(ch, negatives)
    ch.send("@GYou select the negative {}\r\n", value.label)


# ---- Menu helpers ----------------------------------------------------


def _menu_choice(arg: str, keys: str) -> int:
    """The position of the answer's first character in keys (letters in either case), or -1."""
    if not arg:
        return -1
    return keys.find(arg[0].lower())


def _reject_option(d: GameSession) -> None:
    d.send("That is not an acceptable option.\r\n")


# ---- Prompts: what each state shows on entering it -------------------


def _has_hair(ch: Character) -> bool:
    """Races with hair (rather than horns, a forelock, antennae or nothing)."""
    return (
        ch.race is Race.HUMAN
        or ch.race is Race.SAIYAN
        or ch.race is Race.KONATSU
        or ch.race is Race.MUTANT
        or ch.race is Race.ANDROID
        or ch.race is Race.KAI
        or ch.race is Race.HALFBREED
        or ch.race is Race.TRUFFLE
        or (ch.race is Race.HOSHIJIN and ch.is_female())
    )


def _has_length(ch: Character) -> bool:
    """Races asked a length: of hair, or of horns, a forelock or antennae."""
    return (
        _has_hair(ch)
        or ch.race is Race.DEMON
        or ch.race is Race.ICER
        or ch.race is Race.MAJIN
        or ch.race is Race.NAMEK
        or ch.race is Race.ARLIAN
    )


def _show_racial_menu(d: GameSession) -> None:
    """CON_RACIAL: how a halfbreed or an android is first seen"""
    if nn(d.character).race is Race.HALFBREED:
        d.send("@YWhat race do you prefer to by identified with?\r\n")
        d.send(
            "@cThis controls how others first view you and whether you start with\n"
            "a tail and how fast it regrows when missing.\r\n"
        )
        d.send("@D---------------------------------------@n\r\n")
        d.send("@B1@W)@C Human\n@B2@W)@C Saiyan\r\n")
    else:
        d.send("@YWhat do you want to be identified as at first glance?\r\n")
        d.send("@D---------------------------------------@n\r\n")
        d.send("@B1@W)@C Android\n@B2@W)@C Human\n@B3@W)@C Robotic Humanoid\r\n")
    d.send("@w\r\nMake a selection:@n\r\n")


def _show_sex_prompt(d: GameSession) -> None:
    d.send("\r\n@wWhat is your sex @W(@BM@W/@MF@W/@GN@W)@w?@n")


def _show_length_menu(d: GameSession) -> None:
    """CON_HAIRL: hair, horn, forelock or antenna length"""
    ch = nn(d.character)
    if _has_hair(ch):
        part, shortest = "Hair", "Bald"
    elif ch.race is Race.DEMON or ch.race is Race.ICER:
        part, shortest = "Horn", "None"
    elif ch.race is Race.MAJIN:
        part, shortest = "Forelock", "Tiny"
    else:
        part, shortest = "Antenae", "Tiny"
    d.send("@Y{} Length SELECTION menu:\r\n", part)
    d.send("@D---------------------------------------@n\r\n")
    d.send("@B1@W)@C {}  @B2@W)@C Short  @B3@W)@C Medium\r\n", shortest)
    d.send("@B4@W)@C Long  @B5@W)@C Really Long@n\r\n")
    d.send("@w\r\nMake a selection:@n\r\n")


def _show_color_menu(d: GameSession) -> None:
    """CON_HAIRC: hair colour, or wing colour for female Arlians"""
    d.send("@Y{} color SELECTION menu:\r\n", "Wing" if nn(d.character).race is Race.ARLIAN else "Hair")
    d.send("@D---------------------------------------@n\r\n")
    d.send("@B1@W)@C Black  @B2@W)@C Brown  @B3@W)@C Blonde\r\n")
    d.send("@B4@W)@C Grey   @B5@W)@C Red    @B6@W)@C Orange@n\r\n")
    d.send("@B7@W)@C Green  @B8@W)@C Blue   @B9@W)@C Pink\r\n")
    d.send("@BA@W)@C Purple @BB@W)@C Silver @BC@W)@C Crimson@n\r\n")
    d.send("@BD@W)@C White@n\r\n")
    d.send("@w\r\nMake a selection:@n\r\n")


def _show_hair_style_menu(d: GameSession) -> None:
    d.send("@YHair style SELECTION menu:\r\n")
    d.send("@D---------------------------------------@n\r\n")
    d.send("@B1@W)@C Plain     @B2@W)@C Mohawk    @B3@W)@C Spiky\r\n")
    d.send("@B4@W)@C Curly     @B5@W)@C Uneven    @B6@W)@C Ponytail@n\r\n")
    d.send("@B7@W)@C Afro      @B8@W)@C Fade      @B9@W)@C Crew Cut\r\n")
    d.send("@BA@W)@C Feathered @BB@W)@C Dred Locks@n\r\n")
    d.send("@w\r\nMake a selection:@n\r\n")


def _show_skin_menu(d: GameSession) -> None:
    d.send("@YSkin color SELECTION menu:\r\n")
    d.send("@D---------------------------------------@n\r\n")
    d.send("@B1@W)@C White  @B2@W)@C Black  @B3@W)@C Green\r\n")
    d.send("@B4@W)@C Orange @B5@W)@C Yellow @B6@W)@C Red@n\r\n")
    d.send("@B7@W)@C Grey   @B8@W)@C Blue   @B9@W)@C Aqua\r\n")
    d.send("@BA@W)@C Pink   @BB@W)@C Purple @BC@W)@C Tan@n\r\n")
    d.send("@w\r\nMake a selection:@n\r\n")


def _show_eye_menu(d: GameSession) -> None:
    d.send("@YEye color SELECTION menu:\r\n")
    d.send("@D---------------------------------------@n\r\n")
    d.send("@B1@W)@C Blue  @B2@W)@C Black  @B3@W)@C Green\r\n")
    d.send("@B4@W)@C Brown @B5@W)@C Red    @B6@W)@C Aqua@n\r\n")
    d.send("@B7@W)@C Pink  @B8@W)@C Purple @B9@W)@C Crimson\r\n")
    d.send("@BA@W)@C Gold  @BB@W)@C Amber  @BC@W)@C Emerald@n\r\n")
    d.send("@w\r\nMake a selection:@n\r\n")


def _show_feature_menu(d: GameSession) -> None:
    ch = nn(d.character)
    d.send("@YWhat do you want to be your most distinguishing feature:\r\n")
    d.send("@D---------------------------------------@n\r\n")
    d.send("@B1@W)@C My Eyes@n\r\n")
    if ch.race is Race.MAJIN:
        d.send("@B2@W)@C My Forelock@n\r\n")
    elif ch.race is Race.NAMEK or ch.race is Race.ARLIAN:
        d.send("@B2@W)@C My Antennae@n\r\n")
    elif ch.race is Race.ICER or ch.race is Race.DEMON:
        d.send("@B2@W)@C My Horns@n\r\n")
    elif ch.hairl == HairLength.BALD:
        d.send("@B2@W)@C My Baldness@n\r\n")
    else:
        d.send("@B2@W)@C My Hair@n\r\n")
    d.send("@B3@W)@C My Skin@n\r\n")
    d.send("@B4@W)@C My Height@n\r\n")
    d.send("@B5@W)@C My Weight@n\r\n")
    d.send("@w\r\nMake a selection:@n\r\n")


# Height (cm) and weight (kg) ranges offered at creation: (min height, max height, min weight, max weight)
_NORMAL_SIZES = (
    (100, 120, 25, 30),
    (120, 140, 30, 35),
    (140, 160, 35, 45),
    (160, 180, 45, 60),
    (180, 200, 60, 80),
    (200, 220, 80, 100),
)
_TRUFFLE_SIZES = ((20, 35, 5, 8), (35, 40, 8, 10), (40, 50, 10, 12), (50, 60, 12, 15), (60, 70, 15, 18))


def _size_ranges(ch: Character) -> tuple[tuple[int, int, int, int], ...]:
    """The ranges ch may choose from; Icers get the three smallest normal ones."""
    if ch.race is Race.TRUFFLE:
        return _TRUFFLE_SIZES
    return _NORMAL_SIZES[:3] if ch.race is Race.ICER else _NORMAL_SIZES


def _show_size_menu(d: GameSession) -> None:
    sizes = _size_ranges(nn(d.character))
    d.send("@YWhat Height/Weight Range do you prefer:\r\n")
    d.send("@D---------------------------------------@n\r\n")
    for i, (h0, h1, w0, w1) in enumerate(sizes):
        d.send("@B{:d}@W)@C {:d}-{:d}cm, {:d}-{:d}kg@n\r\n", i + 1, h0, h1, w0, w1)
    d.send("\n@WMake a selection:@n ")


def _show_aura_menu(d: GameSession) -> None:
    d.send("@YAura color SELECTION menu:\r\n")
    d.send("@D---------------------------------------@n\r\n")
    d.send("@B1@W)@C White  @B2@W)@C Blue@n\r\n")
    d.send("@B3@W)@C Red    @B4@W)@C Green@n\r\n")
    d.send("@B5@W)@C Pink   @B6@W)@C Purple@n\r\n")
    d.send("@B7@W)@C Yellow @B8@W)@C Black@n\r\n")
    d.send("@B9@W)@C Orange@n\r\n")
    d.send("@w\r\nMake a selection:@n\r\n")


def _show_model_menu(d: GameSession) -> None:
    """CON_ANDROID"""
    d.send("\r\n@YChoose your model type.\r\n")
    d.send("@D---------------------------------------@n\r\n")
    d.send("@B1@W)@C Absorbtion Model@n\r\n")
    d.send("@B2@W)@C Repair Model@n\r\n")
    d.send("@B3@W)@C Sense, Powersense Model@n\r\n")
    d.send("@w\r\nMake a selection:@n\r\n")


def _show_alignment_menu(d: GameSession) -> None:
    """CON_ALIGN: keep the questionnaire's alignment, or pick one"""
    d.send("@C             Alignment Menu@n\r\n")
    d.send("@D---------------------------------------@n\r\n")
    alignment = nn(d.character).alignment + _answers_alignment(d)  # the answers aren't applied yet
    d.send(
        "@cCurrent Alignment@D: {}{}@n\r\n",
        "@R" if alignment < -50 else ("@C" if alignment > 50 else "@G"),
        align_name(alignment),
    )
    d.send("@YThis is the alignment your character has based on your choices.\r\n")
    d.send("Choose to keep this alignment with no penalty, or choose new\r\n")
    d.send("alignment and suffer a -5% PL and -1 stat (random) penalty.\r\n@n")
    d.send("@D---------------------------------------@n\r\n")
    d.send("@BK@W) @wKeep This Alignment@n\r\n")
    d.send("@B1@W) @wSaintly@n\r\n")
    d.send("@B2@W) @wValiant@n\r\n")
    d.send("@B3@W) @wHero@n\r\n")
    d.send("@B4@W) @wDo-gooder@n\r\n")
    d.send("@B5@W) @wNeutral\r\n")
    d.send("@B6@W) @wCrook@n\r\n")
    d.send("@B7@W) @wVillain@n\r\n")
    d.send("@B8@W) @wTerrible@n\r\n")
    d.send("@B9@W) @wHorribly Evil@n\r\n")
    d.send("Choose: \r\n")


def _show_skills_prompt(d: GameSession) -> None:
    """CON_SKILLS"""
    d.send("keep or forget: \r\n")


def _show_mutation_menu(d: GameSession, heading: str, rubbery_less: bool) -> None:
    """rubbery_less picks between the two wordings the original menus used."""
    d.send(heading)
    d.send("@D--------------------------------------------------------@n\n")
    d.send("@B 1@W) @CExtreme Speed       @c-+30% to Speed Index @C@n\n")
    d.send("@B 2@W) @CInc. Cell Regen     @c-LF regen refills 12% instead of 5%@C@n\n")
    d.send("@B 3@W) @CExtreme Reflexes    @c-+10 to parry, block, and dodge. +10 agility at creation.@C@n\n")
    d.send("@B 4@W) @CInfravision         @c-+5 to spot hiding, can see in dark @C@n\n")
    d.send("@B 5@W) @CNatural Camo        @c-+10 to hide/sneak rolls@C@n\n")
    d.send("@B 6@W) @CLimb Regen          @c-Limbs regen almost instantly.@C@n\n")
    d.send("@B 7@W) @CPoisonous           @c-Immune to poison, poison bite attack.@C@n\n")
    if rubbery_less:
        d.send(
            "@B 8@W) @CRubbery Body        @c-10% less physical dmg to you is reduced and attacker "
            "takes that much loss in stamina.@C@n\n"
        )
    else:
        d.send(
            "@B 8@W) @CRubbery Body        @c-10% of physical dmg to you is reduced and attacker "
            "takes that much loss in stamina.@C@n\n"
        )
    d.send("@B 9@w) @CInnate Telepathy    @c-Start with telepathy at SLVL 50@n\n")
    d.send("@B10@w) @CNatural Energy      @c-Get 5% of your ki damage refunded back into your current ki total.@n\n")


def _show_genome_menu(d: GameSession, heading: str) -> None:
    d.send(heading)
    d.send("@D--------------------------------------------------------@n\n")
    d.send("@B1@W) @CHuman   @c- @CHigher PS gains from fighting@n\n")
    d.send("@B2@W) @CSaiyan  @c- @CSaiyan fight gains (halved)@n\n")
    d.send("@B3@W) @CNamek   @c- @CNo food needed@n\n")
    d.send("@B4@W) @CIcer    @c- @C+20% damage for Tier 4 attacks@n\n")
    d.send("@B5@W) @CTruffle @c- @CGrant Truffle Auto-train bonus@n\n")
    d.send("@B6@W) @CArlian  @c- @CGrants Arlian Adrenaline ability@n\n\n")
    d.send("@B7@W) @CKai     @c- @CStart with SLVL 30 Telepathy and SLVL 30 Focus.\r\n")
    d.send("@B8@w) @CKonatsu @c- @C40% higher chance to multihit on physical attacks.\r\n")


def _show_chosen_genomes(d: GameSession) -> None:
    names = [*(genome_name(race) for race in nn(d.character).genomes), "Unselected", "Unselected"]
    d.send("@D----[@gGenome 1@W: @G{}@D]----[@gGenome 2@W: @G{}@D]----", names[0], names[1])


def _ask_bonuses(d: GameSession, choose: str) -> None:
    """The traits menu that follows skills, mutations or genomes."""
    _display_bonus_menu(nn(d.character), False)
    d.send("@CThis menu (and the Negatives menu) are for selecting various traits about your character.\n")
    d.send(choose)
    d.state = ConnectionState.BONUS


def _finish_bonuses(d: GameSession) -> None:
    """Leaving the traits menus: unspent creation points become practice sessions."""
    ch = nn(d.character)
    ch.negcount = 0
    d.send("\r\n@wTo check the bonuses/negatives you have in game use the status command")
    if ch.ccpoints > 0:
        d.send("\r\n@GYour left over points were spent on Practice Sessions@w")
        ch.practice_points = ch.practice_points + 100 * ch.ccpoints
    d.send("\r\n*** PRESS RETURN: ")
    d.state = ConnectionState.QROLLSTATS


def _show_rolled_stats(d: GameSession) -> None:
    ch = nn(d.character)
    d.send(
        "\r\n"
        "@rStr@w: [@m{:>2d}@w] @rDex@w: [@m{:>2d}@w]\r\n"
        "@rCon@w: [@m{:>2d}@w] @rInt@w: [@m{:>2d}@w]\r\n"
        "@rWis@w: [@m{:>2d}@w] @rCha@w: [@m{:>2d}@w]@n",
        ch.aff_abils.str,
        ch.aff_abils.dex,
        ch.aff_abils.con,
        ch.aff_abils.intel,
        ch.aff_abils.wis,
        ch.aff_abils.cha,
    )


def _finish_creation(d: GameSession) -> None:
    """Saves the finished character and shows the MOTD."""
    g = d.world
    ch = nn(d.character)
    if ch.pfilepos < 0:
        ch.pfilepos = create_entry(g, ch.name)
    # Now GET_NAME() will work properly.
    ch.init_new_player()
    save_player(ch)
    save_index(g)
    d.send("{}\r\n*** PRESS RETURN: ", g.motd)
    d.state = ConnectionState.READ_MOTD
    mudlog(
        g,
        LogLevel.COMPLETE,
        AdminLevel.GOD,
        True,
        "New player: {} [{} {}]",
        ch.display_name(),
        ch.true_race_name(),
        ch.sensei_name(),
    )


# ---- Race and sex -----------------------------------------------------


@menu(ConnectionState.QRACE, prompt=_display_races)
def _race(d: GameSession, arg: str) -> None:
    _choose_race(d, arg, False)


@menu(ConnectionState.RACE_HELP, prompt=_display_races_help)
def _race_help(d: GameSession, arg: str) -> None:
    _choose_race(d, arg, True)


def _choose_race(d: GameSession, arg: str, help: bool) -> None:
    """CON_QRACE, or CON_RACE_HELP's help on a race"""
    ch = nn(d.character)
    if not arg or (len(arg) == 1 and arg[0].upper() != "T"):
        d.send("\r\nThat's not a race.\r\nRace: ")
        return
    if len(arg) == 1:  # T: toggle between the selection and help menus
        d.enter(ConnectionState.QRACE if help else ConnectionState.RACE_HELP)
        return
    chosen_race = partial_match(arg, [r for r in Race.all() if r.playable and r.allows_sex(ch.sex)])
    if chosen_race is None:
        d.send("\r\nThat's not a race.\r\nRace: ")
        return
    if help:
        show_help(d, chosen_race.name)
        return
    if chosen_race.rpp_cost:
        d.send("\r\n{:d} RPP will be paid upon your first level up.\r\n", chosen_race.rpp_cost)
    ch.race = chosen_race
    _next_step(d)


@menu(ConnectionState.RACIAL, prompt=_show_racial_menu)
def _racial(d: GameSession, arg: str) -> None:
    """CON_RACIAL"""
    ch = nn(d.character)
    choice = _menu_choice(arg, "12" if ch.race is Race.HALFBREED else "123")
    if choice < 0:
        _reject_option(d)
        return
    nn(ch.player_specials).racial_pref = choice + 1
    _next_step(d)


_SEXES = (Sex.MALE, Sex.FEMALE, Sex.NEUTRAL)


@menu(ConnectionState.QSEX, prompt=_show_sex_prompt)
def _sex(d: GameSession, arg: str) -> None:
    """CON_QSEX: query sex of new user (Nameks aren't asked)"""
    choice = _menu_choice(arg, "mfn")
    if choice < 0:
        d.send("That is not a sex..\r\nWhat IS your sex? ")
        return
    nn(d.character).sex = _SEXES[choice]
    _next_step(d)


# ---- Appearance -------------------------------------------------------

# An appearance question: the keys answering it, the values, and the field set.
_APPEARANCES: dict[ConnectionState, tuple[str, Sequence[GameEnum], str]] = {
    ConnectionState.HAIR_LENGTH: ("12345", tuple(HairLength), "hairl"),
    ConnectionState.HAIR_COLOR: ("123456789abcd", [c for c in HairColor if c is not HairColor.NONE], "hairc"),
    ConnectionState.HAIR_STYLE: ("123456789ab", [s for s in HairStyle if s is not HairStyle.NONE], "hairs"),
    ConnectionState.SKIN: ("123456789abc", tuple(SkinColor), "skin"),
    ConnectionState.EYE: ("123456789abc", tuple(EyeColor), "eye"),
    ConnectionState.DISTINGUISHING_FEATURE: ("12345", tuple(DistinguishingFeature), "distfea"),
    ConnectionState.AURA: ("123456789", tuple(AuraColor), "aura"),
}


@menu(ConnectionState.HAIR_LENGTH, prompt=_show_length_menu)
@menu(ConnectionState.HAIR_COLOR, prompt=_show_color_menu)
@menu(ConnectionState.HAIR_STYLE, prompt=_show_hair_style_menu)
@menu(ConnectionState.SKIN, prompt=_show_skin_menu)
@menu(ConnectionState.EYE, prompt=_show_eye_menu)
@menu(ConnectionState.DISTINGUISHING_FEATURE, prompt=_show_feature_menu)
@menu(ConnectionState.AURA, prompt=_show_aura_menu)
def _appearance(d: GameSession, arg: str) -> None:
    """CON_HAIRL, CON_HAIRC, CON_HAIRS, CON_SKIN, CON_EYE, CON_DISTFEA, CON_AURA"""
    keys, values, field_name = _APPEARANCES[d.state]
    choice = _menu_choice(arg, keys)
    if choice < 0:
        _reject_option(d)
        return
    setattr(nn(d.character), field_name, values[choice])
    _next_step(d)


@menu(ConnectionState.HEIGHT_WEIGHT, prompt=_show_size_menu)
def _size(d: GameSession, arg: str) -> None:
    """CON_HW"""
    sizes = _size_ranges(nn(d.character))
    choice = _menu_choice(arg, "123456")
    if choice < 0 or choice >= len(sizes):
        _reject_option(d)
        return
    d.chargen.size = choice
    _next_step(d)


# ---- Sensei -----------------------------------------------------------


@menu(ConnectionState.QCLASS, prompt=_display_classes)
def _sensei(d: GameSession, arg: str) -> None:
    _choose_sensei(d, arg, False)


@menu(ConnectionState.CLASS_HELP, prompt=_display_classes_help)
def _sensei_help(d: GameSession, arg: str) -> None:
    _choose_sensei(d, arg, True)


def _choose_sensei(d: GameSession, arg: str, help: bool) -> None:
    """CON_QCLASS, or CON_CLASS_HELP's help on a sensei"""
    ch = nn(d.character)
    if len(arg) == 1:
        if arg[0].upper() != "T":  # T: toggle between the selection and help menus
            d.send("\r\nThat's not a sensei.\r\nSensei: ")
        else:
            d.enter(ConnectionState.QCLASS if help else ConnectionState.CLASS_HELP)
        return
    chosen_sensei = partial_match(arg, [s for s in Sensei.all() if s.pc_ok and s.available_for(ch.race)])
    if chosen_sensei is None:
        d.send("\r\nThat's not a sensei.\r\nSensei: ")
        return
    if help:
        show_help(d, chosen_sensei.name)
        return
    ch.sensei = chosen_sensei
    if ch.race is not Race.ANDROID:  # an android's model, asked next, says its own
        d.send(
            "\r\n"
            "@RAnswer The following questions carefully, they construct your alignment\r\n"
            "and affect your stats.\r\n"
            "\r\n"
        )
        d.send("@WQuestion (@G1@W out of @g10@W)\r\n")
    _next_step(d)


@menu(ConnectionState.ANDROID, prompt=_show_model_menu)
def _android_model(d: GameSession, arg: str) -> None:
    """CON_ANDROID"""
    ch = nn(d.character)
    c = _first_char(arg)
    if c == "1":
        set_flag(ch, PlayerFlag.ABSORB, True)
        d.send(
            "\r\n"
            "@RAnswer The following questions carefully, they may construct your alignment in "
            "conflict with your trainer, or your stats contrary to your liking.\r\n"
            "\r\n"
        )
        d.send("\r\n@WQuestion (@G1@W out of @g10@W)")
    elif c == "2":
        set_flag(ch, PlayerFlag.REPAIR, True)
        d.send(
            "\r\n"
            "@RAnswer The following questions carefully, they may construct your alignment in "
            "conflict with your trainer, or your stats contrary to your linking.\r\n"
            "\r\n"
        )
    elif c == "3":
        set_flag(ch, PlayerFlag.SENSEM, True)
        d.send(
            "\r\n"
            "@RAnswer The following questions carefully, they may construct your alignment in "
            "conflict with your trainer or your stats contrary to your liking.\r\n"
            "\r\n"
        )
    else:
        d.send("@wThat is not a correct selection, try again.@n\r\n")
        return
    _next_step(d)


# ---- Questionnaire ----------------------------------------------------

# Starting ability ranges by race, in the order they are rolled: (race test, str, con, wis, intel, cha, dex)
_STARTING_ABILITIES: tuple[
    tuple[
        Callable[[Character], bool],
        tuple[int, int],
        tuple[int, int],
        tuple[int, int],
        tuple[int, int],
        tuple[int, int],
        tuple[int, int],
    ],
    ...,
] = (
    (Race.SAIYAN.matches, (12, 18), (12, 18), (8, 16), (8, 14), (8, 18), (8, 16)),
    (Race.HALFBREED.matches, (10, 18), (10, 18), (8, 18), (8, 18), (8, 18), (8, 18)),
    (Race.HUMAN.matches, (8, 18), (8, 18), (10, 18), (12, 18), (8, 18), (8, 18)),
    (Race.HOSHIJIN.matches, (10, 18), (9, 18), (9, 18), (9, 18), (10, 18), (9, 18)),
    (Race.NAMEK.matches, (9, 18), (9, 18), (12, 18), (8, 18), (8, 18), (8, 18)),
    (Race.ARLIAN.matches, (15, 20), (15, 20), (8, 16), (8, 16), (8, 18), (8, 18)),
    (Race.ANDROID.matches, (12, 18), (8, 18), (8, 16), (8, 16), (8, 18), (8, 18)),
    (Race.BIO.matches, (14, 18), (8, 18), (8, 18), (8, 18), (8, 18), (8, 14)),
    (Race.MAJIN.matches, (11, 18), (14, 18), (8, 14), (8, 14), (8, 18), (8, 17)),
    (Race.TRUFFLE.matches, (8, 14), (8, 14), (8, 18), (14, 18), (8, 18), (8, 18)),
    (Race.KAI.matches, (9, 18), (8, 18), (14, 18), (10, 18), (8, 18), (8, 18)),
    (Race.ICER.matches, (10, 18), (12, 18), (8, 18), (8, 18), (8, 15), (8, 18)),
    (Race.MUTANT.matches, (9, 18), (9, 18), (9, 18), (9, 18), (9, 18), (9, 18)),
    (Race.KANASSAN.matches, (8, 16), (8, 16), (12, 18), (12, 18), (8, 18), (8, 18)),
    (Race.DEMON.matches, (11, 18), (8, 18), (10, 18), (10, 18), (8, 18), (8, 18)),
    (Race.KONATSU.matches, (10, 14), (10, 14), (10, 16), (10, 14), (12, 18), (14, 18)),
)


def _roll_starting_abilities(ch: Character) -> None:
    g = ch.world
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


def _roll_starting_stats(ch: Character) -> None:
    """The base stats and abilities, rolled before the answers are applied."""
    g = ch.world
    ch.basepl = rand_number(g, 30, 50)
    ch.basest = rand_number(g, 30, 50)
    ch.baseki = rand_number(g, 30, 50)
    _roll_starting_abilities(ch)


# In the order of the ability penalty's roll
_ABILITIES = ("str", "con", "wis", "intel", "cha", "dex")


def _add_ability(ch: Character, name: str, n: int) -> None:
    if name:
        setattr(ch.real_abils, name, getattr(ch.real_abils, name) + n)


class _How(Enum):
    """What an answer does to a base stat (PL, ST or KI): nothing, a fixed amount, a rand_number range added or taken
    away, or roll_stats' roll."""

    NONE = auto()
    FIXED = auto()
    ADD = auto()
    TAKE = auto()
    DICE = auto()


@dataclass(frozen=True, slots=True)
class _Gain:
    how: _How = _How.NONE
    lo: int = 0
    hi: int = 0  # for dice, roll_stats' type and bonus


def _plus(n: int) -> _Gain:
    return _Gain(_How.FIXED, n, 0)


def _add(lo: int, hi: int) -> _Gain:
    return _Gain(_How.ADD, lo, hi)


def _take(lo: int, hi: int) -> _Gain:
    return _Gain(_How.TAKE, lo, hi)


def _dice(type_: int, bonus: int) -> _Gain:
    return _Gain(_How.DICE, type_, bonus)


def _gained(ch: Character, how: _Gain) -> int:
    g = ch.world
    if how.how is _How.FIXED:
        return how.lo
    if how.how is _How.ADD:
        return rand_number(g, how.lo, how.hi)
    if how.how is _How.TAKE:
        return -rand_number(g, how.lo, how.hi)
    if how.how is _How.DICE:
        return ch.roll_stats(how.lo, how.hi)
    return 0


@dataclass(frozen=True, slots=True)
class _Answer:
    """An answer, and what it does, in this order."""

    text: str = ""  # empty past the last
    alignment: int = 0  # added
    gold_add: int = 0
    gold_set: int = -1  # or left alone
    pl: _Gain = _Gain()
    st: _Gain = _Gain()
    ki: _Gain = _Gain()
    raise_: str = ""  # an ability raised by one
    choice: int = 0  # or left alone
    flag: PlayerFlag | None = None  # a PLR_* set, or none


@dataclass(frozen=True, slots=True)
class _Question:
    state: ConnectionState
    gap: bool  # a blank line before "Answer the following question"
    ask: str
    answers: tuple[_Answer, ...] = ()  # or none, and choices shows them
    choices: Callable[[GameSession], None] | None = None


def _long_lived(ch: Character) -> bool:
    """Question 10's choices: the last two ages depend on the race."""
    return ch.race is Race.KAI or ch.race is Race.DEMON or ch.race is Race.MAJIN


def _show_ages(d: GameSession) -> None:
    ch = nn(d.character)
    d.send("@B1@W)@C  8@n    @B2@W)@C 10@n\r\n")
    d.send("@B3@W)@C 12@n    @B4@W)@C 14@n\r\n")
    d.send("@B5@W)@C 16@n    @B6@W)@C 18@n\r\n")
    d.send("@B7@W)@C 20@n    @B8@W)@C 22@n\r\n")
    d.send("@B9@W)@C 24@n    @BA@W)@C 26@n\r\n")
    d.send("@BB@W)@C 28@n    @BC@W)@C 30@n\r\n")
    d.send("@BD@W)@C 40@n    @BE@W)@C 50@n\r\n")
    d.send("@BF@W)@C 60@n    @BG@W)@C 65@n\r\n")
    if _long_lived(ch):
        d.send("@BH@W)@C 500@n   @BI@W)@C 800@n\r\n")
    elif ch.race is Race.NAMEK:
        d.send("@BH@W)@C 250@n   @BI@W)@C 400@n\r\n")
    else:
        d.send("@BH@W)@C 70@n    @BI@W)@C 75@n\r\n")


# The ten questions, in order; question 10 (the age) has its own handler.
_QUESTIONS = (
    _Question(ConnectionState.Q1, False,
              "@wYou go to train one day, but do not know the best\r\n"
              "way to approach it, What do you do?\r\n", (
        _Answer("Ask someone with more experience what to do.", pl=_dice(5, 25), st=_dice(8, 50), ki=_dice(6, 50)),
        _Answer("Jump in with some nice classic pushups!", pl=_dice(5, 55), st=_dice(8, 40), ki=_dice(6, 40)),
        _Answer("Search for something magical to increase my strength.",
                pl=_dice(5, 125), st=_dice(8, 50), ki=_dice(6, 40)),
        _Answer("Practice my favorite skills instead of working just on my body.",
                pl=_dice(5, 65), st=_dice(8, 65), ki=_dice(6, 65), flag=PlayerFlag.SKILLP),
        _Answer("Spar with a friend so we can both improve our abilities.",
                pl=_dice(5, 75), st=_dice(8, 100), ki=_dice(6, 75)))),
    _Question(ConnectionState.Q2, False,
              "@wYou are faced with the strongest opponent you have ever\r\n"
              "faced in your life. You both have beat each other to the\r\n"
              "limits of both your strengths. A situation has presented \r\n"
              "an opportunity to win the fight, what do you do?\r\n", (
        _Answer("Kill my opponent in a very brutal fashion!", alignment=-200),
        _Answer("Disable my opponent, but spare their life.", alignment=100),
        _Answer("Kill my opponent, I have no other choice.", alignment=10),
        _Answer("Try to evade my opponent till I can get away.", alignment=0),
        _Answer("Take their head clean off and bathe in their blood!", alignment=-400))),
    _Question(ConnectionState.Q3, False,
              "@wYou are one day offered a means to gain incredible strength\r\n"
              "by some extraordinary means. The only problem is it requires\r\n"
              "the lives of innocents to obtain. What do you do?\r\n", (
        _Answer("Hell yeah I take the opportunity to get stronger!",
                alignment=-100, pl=_plus(100), st=_plus(80), ki=_plus(10)),
        _Answer("I refuse to gain unnatural strength.", alignment=10, pl=_plus(25), st=_plus(25), ki=_plus(25)),
        _Answer("I refuse to gain strength at the cost of the innocent.",
                alignment=50, pl=_plus(20), st=_plus(20), ki=_plus(20)),
        _Answer("I kill that many innocents before breakfast anyway...",
                alignment=-200, pl=_plus(100), st=_plus(100), ki=_plus(100)))),
    _Question(ConnectionState.Q4, False,
              "@wOne day you are offered a way to make a lot of money, but in order\r\n"
              "to do so you will need to stop training for a whole month to\r\n"
              "handle business. What do you do?\r\n", (
        _Answer("I take the opportunity, with more money I can train better later.",
                gold_add=1000, pl=_take(10, 30), st=_take(10, 30), ki=_take(10, 30)),
        _Answer("I refuse to waste my time. What I need is some nice hard training.",
                gold_set=0, pl=_add(50, 165), st=_add(50, 165), ki=_add(50, 165)),
        _Answer("Hmm. With more money I can live better, certainly that is worth the time.",
                gold_set=2500, pl=_take(15, 25), st=_take(15, 25), ki=_take(15, 25)),
        _Answer("I choose to earn a little money while still training instead.",
                gold_set=150, pl=_add(25, 80), st=_add(25, 80), ki=_add(25, 80)))),
    _Question(ConnectionState.Q5, False,
              "@wYou are introduced to a new way of training one day, what do you do?\r\n", (
        _Answer("I prefer my way, it has worked so far.", pl=_add(0, 40)),
        _Answer("I am open to new possibilites, sure.", pl=_add(-30, 80)),
        _Answer("I will at least try it, for a little while.", pl=_add(-25, 60)),
        _Answer("No way is superior to eating spinach everyday...", pl=_add(0, 50)))),
    _Question(ConnectionState.Q6, True,
              "@wYou have an enemy before you, what is your prefered method to attack him?@n\r\n", (
        _Answer("I prefer to defend rather than attack.", pl=_add(0, 15), st=_add(0, 15), choice=1),
        _Answer("I prefer to throw a strong punch at the enemy's throat.", pl=_add(0, 30), choice=2),
        _Answer("I prefer to send a devestating kick at the enemy's neck.", pl=_add(0, 30), choice=3),
        _Answer("I prefer to smash them with a two-handed slam!", pl=_add(0, 30), choice=4),
        _Answer("I prefer to throw one of my many energy attacks!", ki=_add(0, 50), choice=5))),
    _Question(ConnectionState.Q7, True,
              "@wYou are camped out one night in a field, the sky is clear and the\r\n"
              "stars visible. Looking at them, what thought crosses your mind?@n\r\n", (
        _Answer("One day, I am going to conquer every one of those.", alignment=-10, raise_="str"),
        _Answer("I really wish I had brought that special someone along as this is a great night for romance",
                alignment=10, raise_="cha"),
        _Answer("Those stars hold greater meaning to you than just planets, they dictate\r\n"
                "your life or guide you and those arround you in one form or another.",
                raise_="wis"),
        _Answer("You'd very much like to travel into space to get to one of these stars to study all that it holds.",
                raise_="intel"))),
    _Question(ConnectionState.Q8, True,
              "@wOne day, you are on the way home. You happen to walk past two\r\n"
              "of your best friends about to lock horns. Do you@n\r\n", (
        _Answer("You try to talk them out of it. With a silver tongue, you can stop the fight before it has began.",
                alignment=10, raise_="cha"),
        _Answer("It's clear that they are quite chuffed about something, you could stop the fight now but they may "
                "just try again later. It's best to investigate and find out the source of the problem.",
                alignment=20, raise_="wis"),
        _Answer("Pick the one you like the most and help them to win.", alignment=-10, raise_="str"),
        _Answer("You try to sneak past them, reckoning no matter what you do there its a no win situation, so long "
                "as they don't see you.",
                alignment=-20, raise_="dex"))),
    _Question(ConnectionState.Q9, True,
              "@wAs a kid you were confronted with this. On the way from the bakery,\r\n"
              "a group of kids corner you in an alley and the leader demands that\r\n"
              "you surrender your jam donut to him. Do you...@n\r\n", (
        _Answer("Throw the donut up in the air, hoping that the leader will pay enough attention to it so that you "
                "can get at least one good shot in.",
                raise_="str"),
        _Answer("Surrender the donut for now but come back later with your friends and gain your revenge.",
                alignment=-30, raise_="wis"),
        _Answer("Give him the donut, then return to the baker. You tell him a sob story and convince him to give you "
                "a replacement donut.",
                alignment=-10, raise_="cha"),
        _Answer("It's better just to do as he says and leave it to that. After all its only a donut.",
                alignment=-5, raise_="intel"))),
    _Question(ConnectionState.Q10, True, "@wWhat do you wish your starting age to be?@n\r\n", (), _show_ages),
)  # fmt: skip


def _question_number(state: ConnectionState) -> int:
    return next(i for i, q in enumerate(_QUESTIONS) if q.state == state)


def _ask_question(d: GameSession) -> None:
    """CON_Q1 to CON_QX. Question 1's heading is its caller's."""
    n = _question_number(d.state)
    q = _QUESTIONS[n]
    if n + 1 > 1:
        d.send("\r\n@WQuestion (@G{:d}@W out of @g10@W)\r\n", n + 1)
    if q.gap:
        d.send("\r\n")
    d.send("@YAnswer the following question:\r\n")
    d.send(q.ask)
    d.send("@D---------------------------------------@n\r\n")
    if q.choices is not None:
        q.choices(d)
    for i, a in enumerate(q.answers):
        d.send("@B{:d}@W)@C {}@n\r\n", i + 1, a.text)
    d.send("@w\r\nMake a selection:@n\r\n")


def _apply_answer(ch: Character, a: _Answer) -> None:
    if a.alignment:
        ch.alignment = ch.alignment + a.alignment
    if a.gold_add:
        ch.gold = ch.gold + a.gold_add
    if a.gold_set >= 0:
        ch.gold = a.gold_set
    if a.pl.how is not _How.NONE:
        ch.basepl = ch.basepl + _gained(ch, a.pl)
    if a.st.how is not _How.NONE:
        ch.basest = ch.basest + _gained(ch, a.st)
    if a.ki.how is not _How.NONE:
        ch.baseki = ch.baseki + _gained(ch, a.ki)
    _add_ability(ch, a.raise_, 1)
    if a.choice:
        ch.choice = a.choice
    if a.flag is not None:
        set_flag(ch, a.flag, True)


def _answers_alignment(d: GameSession) -> int:
    """The alignment the answers picked give, added to the character's when they're applied."""
    return sum(_QUESTIONS[i].answers[a].alignment for i, a in enumerate(d.chargen.answers))


@menu(*(q.state for q in _QUESTIONS[:-1]), prompt=_ask_question)
def _answer_question(d: GameSession, arg: str) -> None:
    """CON_Q1 to CON_Q9"""
    n = _question_number(d.state)
    c = _first_char(arg)
    if c < "1" or ord(c) >= ord("1") + len(_QUESTIONS[n].answers):
        _reject_option(d)
        return
    d.chargen.answers[n] = ord(c) - ord("1")
    _next_step(d)


_AGES = (8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 40, 50, 60, 65)
_OLD_AGES = ((500, 800), (250, 400), (70, 75))  # long-lived, Namek, everyone else


def _age_chosen(ch: Character, choice: int) -> int:
    """Question 10's age, by the choice's position: the last two depend on the race."""
    if choice < len(_AGES):
        return _AGES[choice]
    return _OLD_AGES[0 if _long_lived(ch) else 1 if ch.race is Race.NAMEK else 2][choice - 16]


@menu(ConnectionState.Q10, prompt=_ask_question)
def _age(d: GameSession, arg: str) -> None:
    """CON_QX: starting age"""
    choice = _menu_choice(arg, "123456789abcdefghi")
    if choice < 0:
        _reject_option(d)
        return
    d.chargen.age = choice
    nn(d.character).ccpoints = 10 if nn(d.character).race is Race.HOSHIJIN else 5
    _next_step(d)


_ALIGNMENTS = (1000, 799, 599, 299, 0, -299, -599, -799, -1000)  # CON_ALIGN's, from 1


@menu(ConnectionState.ALIGN, prompt=_show_alignment_menu)
def _alignment(d: GameSession, arg: str) -> None:
    """CON_ALIGN: keep the questionnaire's alignment, or pick one at a cost"""
    choice = _menu_choice(arg, "k123456789")
    if choice < 0:
        d.send("That is not an acceptable option! Choose again...\r\n")
        return
    d.chargen.alignment = choice
    if choice == 0:
        d.send(
            "@CWould you like to keep skills gained from your sensei/race combo (skills, not "
            "abilities)\r\n"
            "or would you prefer to keep those skill slots empty? If you choose\r\n"
            "to forget then you will receive 200 PS in exchange.@n\r\n"
        )
    else:
        d.send(
            "@CWould you like to keep skills gained from your sensei/race combo (skills, not "
            "abilities)\r\n"
            "or would you prefer to keep those skill slots empty? If you choose\r\n"
            "to forget then you get 200 PS in exchange.@n\r\n"
        )
    _next_step(d)


@menu(ConnectionState.SKILLS, prompt=_show_skills_prompt)
def _skills(d: GameSession, arg: str) -> None:
    """CON_SKILLS: keep the sensei/race skills, or forget them for 200 practice sessions"""
    forget = str_eq_nocase(arg, "forget")
    if not forget and not str_eq_nocase(arg, "keep"):
        _show_skills_prompt(d)
        return
    d.chargen.forget = forget
    _next_step(d)


def _ask_genomes(d: GameSession) -> None:
    """Entering CON_GENOME: a mutant's mutation, or a bio's two genomes."""
    ch = nn(d.character)
    if ch.race is Race.MUTANT:
        _show_mutation_menu(d, "\n@RSelect a mutation. A second will be chosen automatically..\n", d.chargen.forget)
    else:
        _show_genome_menu(d, "\n@RSelect two genomes to be your primary DNA strains.\n")
    d.send("@wChoose: ")
    ch.genomes.clear()
    ch.mutations.clear()
    d.state = ConnectionState.GENOME


# ---- Genomes, traits and stats ---------------------------------------


def _mutant_genome(d: GameSession, arg: str) -> None:
    """Mutants pick one mutation; the next input rolls the second, and the one after moves on."""
    g = d.world
    ch = nn(d.character)
    _show_mutation_menu(d, "\n@RSelect a mutation. A second will be chosen automatically..\n", True)
    d.send("\n@wChoose: ")
    if len(ch.mutations) == 1:
        second = nn(Mutation.by_id(rand_number(g, 1, 8)))
        while not ch.add_mutation(second):
            second = nn(Mutation.by_id(rand_number(g, 1, 8)))
        d.send("@CRolling second mutation... Your second mutation is @D[@Y{}@D]@n\r\n", second.label)
    elif ch.mutations:
        _next_step(d)
    elif not arg:
        d.send("That is not an acceptable choice!\r\n")
        d.send("\n@wChoose: ")
    else:
        choice = Mutation.by_id(c_atol(arg))
        if choice is None:
            d.send("That is not an acceptable choice!\r\n")
            return
        d.send("@CYou have chosen the mutation @D[@Y{}@D]@n\r\n", choice.label)
        ch.add_mutation(choice)


def _bio_genome(d: GameSession, arg: str) -> None:
    """Bios pick two different genomes; the input after the second moves on."""
    ch = nn(d.character)
    if len(ch.genomes) == 2:
        _next_step(d)
        return
    if not arg:
        _show_genome_menu(d, "@RSelect two genomes to be your primary DNA strains.\n")
        _show_chosen_genomes(d)
        d.send("\n@wChoose: ")
        return
    select = genome_by_id(c_atol(arg))
    if select is None:
        _show_genome_menu(d, "@RSelect two genomes to be your primary DNA strains.\n")
        d.send("@RThat is not an acceptable selection. @WTry again:@n\n")
        return
    if not ch.add_genome(select):
        d.send("You can't choose the same thing for both genomes!\r\n")
        d.send("\n@wChoose: ")
        return
    _show_genome_menu(d, "@RSelect two genomes to be your primary DNA strains.\n")
    _show_chosen_genomes(d)


@menu(ConnectionState.GENOME)
def _genome(d: GameSession, arg: str) -> None:
    """CON_GENOME"""
    if nn(d.character).race is Race.MUTANT:
        _mutant_genome(d, arg)
    else:
        _bio_genome(d, arg)


# ---- The order of creation, and the effects made at its end ----------


def _asked_racial(ch: Character) -> bool:
    return ch.race is Race.HALFBREED or ch.race is Race.ANDROID


def _asked_sex(ch: Character) -> bool:
    return ch.race is not Race.NAMEK


def _asked_hair_color(ch: Character) -> bool:
    """the colour of hair, or of a female Arlian's wings"""
    return _has_length(ch) and (
        ch.hairl != HairLength.BALD if _has_hair(ch) else ch.race is Race.ARLIAN and ch.is_female()
    )


def _asked_hair_style(ch: Character) -> bool:
    return _asked_hair_color(ch) and ch.race is not Race.ARLIAN


def _asked_genomes(ch: Character) -> bool:
    return ch.race is Race.BIO or ch.race is Race.MUTANT


def _skip_sex(ch: Character) -> None:
    ch.sex = Sex.NEUTRAL


def _skip_hair_color(ch: Character) -> None:
    ch.hairc = HairColor.NONE
    ch.hairs = HairStyle.NONE


def _skip_hair_style(ch: Character) -> None:
    ch.hairs = HairStyle.NONE


def _enter_bonuses(d: GameSession) -> None:
    _ask_bonuses(d, "@wChoose: ")


@dataclass(frozen=True, slots=True)
class _Step:
    """A step of creation: who is asked it (everyone, without), what not being asked sets, and what entering it shows,
    where that isn't its state's prompt."""

    state: ConnectionState
    asked: Callable[[Character], bool] | None = None
    skipped: Callable[[Character], None] | None = None
    enter: Callable[[GameSession], None] | None = None


_STEPS = (
    _Step(ConnectionState.QRACE),
    _Step(ConnectionState.RACIAL, _asked_racial),
    _Step(ConnectionState.QSEX, _asked_sex, _skip_sex),
    _Step(ConnectionState.HAIR_LENGTH, _has_length),
    _Step(ConnectionState.HAIR_COLOR, _asked_hair_color, _skip_hair_color),
    _Step(ConnectionState.HAIR_STYLE, _asked_hair_style, _skip_hair_style),
    _Step(ConnectionState.SKIN),
    _Step(ConnectionState.EYE),
    _Step(ConnectionState.DISTINGUISHING_FEATURE),
    _Step(ConnectionState.HEIGHT_WEIGHT),
    _Step(ConnectionState.AURA),
    _Step(ConnectionState.QCLASS),
    _Step(ConnectionState.ANDROID, Race.ANDROID.matches),
    *(_Step(q.state) for q in _QUESTIONS),
    _Step(ConnectionState.ALIGN),
    _Step(ConnectionState.SKILLS),
    _Step(ConnectionState.GENOME, _asked_genomes, None, _ask_genomes),
    _Step(ConnectionState.BONUS, None, None, _enter_bonuses),
)


def _next_step(d: GameSession) -> None:
    """On from the step d is at to the next it's asked."""
    at = (
        ConnectionState.QRACE
        if d.state == ConnectionState.RACE_HELP
        else ConnectionState.QCLASS
        if d.state == ConnectionState.CLASS_HELP
        else d.state
    )
    n = next(i for i, s in enumerate(_STEPS) if s.state == at)
    ch = nn(d.character)
    for s in _STEPS[n + 1 :]:
        if s.asked is None or s.asked(ch):
            if s.enter is not None:
                s.enter(d)
            else:
                d.enter(s.state)
            return
        if s.skipped is not None:
            s.skipped(ch)


def _apply_draft(d: GameSession) -> None:
    """What the draft's choices do, in the order they were made: the size, the base stats and abilities rolled and then
    each answer, the age, the alignment chosen over the answers', the skills forgotten, the genomes'."""
    g = d.world
    ch = nn(d.character)
    dr = d.chargen
    h0, h1, w0, w1 = _size_ranges(ch)[dr.size]
    ch.height = rand_number(g, h0, h1)
    ch.weight = rand_number(g, w0, w1)
    _roll_starting_stats(ch)
    for i, a in enumerate(dr.answers):
        _apply_answer(ch, _QUESTIONS[i].answers[a])
    ch.time.birth = g.now() - _age_chosen(ch, dr.age) * SECS_PER_MUD_YEAR
    if dr.alignment > 0:  # at a cost
        ch.alignment = _ALIGNMENTS[dr.alignment - 1]
        ch.lose_base_power_level_percent(0.2, False)
        _add_ability(ch, _ABILITIES[rand_number(g, 1, 6) - 1], -1)  # and lose a random point of one ability
    if dr.forget:
        ch.practice_points = ch.practice_points + 200
        set_flag(ch, PlayerFlag.FORGET, True)
    if ch.race is Race.MUTANT:
        if ch.has_mutation(Mutation.EXTREME_REFLEXES):
            ch.real_abils.dex += 10
        if ch.has_mutation(Mutation.INNATE_TELEPATHY):  # (only ever the one chosen)
            ch.set_skill_base(Skill.TELEPATHY, 50)
    elif ch.has_genome(Race.KAI):
        ch.set_skill_base(Skill.TELEPATHY, 30)
        ch.set_skill_base(Skill.FOCUS, 30)


@menu(ConnectionState.BONUS)
def _bonuses(d: GameSession, arg: str) -> None:
    _traits(d, arg, False)


@menu(ConnectionState.NEGATIVE)
def _negatives(d: GameSession, arg: str) -> None:
    _traits(d, arg, True)


def _traits(d: GameSession, arg: str, negatives: bool) -> None:
    """CON_BONUS (buy bonus traits) or CON_NEGATIVE (take negative ones for points)"""
    ch = nn(d.character)
    if not arg:
        _display_bonus_menu(ch, negatives)
        ch.send("@wChoose: ")
    elif str_eq_nocase(arg, "n" if negatives else "b"):
        _display_bonus_menu(ch, negatives)
        ch.send("@RYou are already in that menu.\r\n")
        ch.send("@wChoose: ")
    elif str_eq_nocase(arg, "b" if negatives else "n"):
        _display_bonus_menu(ch, not negatives)
        ch.send("@wChoose: ")
        d.state = ConnectionState.BONUS if negatives else ConnectionState.NEGATIVE
    elif str_eq_nocase(arg, "x"):
        _apply_draft(d)
        if negatives:  # negatives can take base stats to zero or below
            if ch.basepl <= 0:
                ch.basepl = 90
            if ch.baseki <= 0:
                ch.baseki = 90
            if ch.basest <= 0:
                ch.basest = 90
        _finish_bonuses(d)
    elif (value := _trait_choice(arg, negatives)) is None:
        _display_bonus_menu(ch, negatives)
        ch.send("@RThat is not an option.\r\n")
        ch.send("@wChoose: ")
    else:
        _exchange_ccpoints(ch, value, negatives)
        ch.send("@wChoose: ")


@menu(ConnectionState.QROLLSTATS)
def _roll_stats(d: GameSession, arg: str) -> None:
    """CON_QROLLSTATS: the configured way of setting base stats, then the end of creation"""
    g = d.world
    ch = nn(d.character)
    reroll = g.config_info.play.reroll_player
    method = g.config_info.creation.method
    if reroll and method == CreationMethod.METHOD_1:
        if _first_char(arg).upper() != "Y":
            _creation_stats(ch)
            _show_rolled_stats(d)
            d.send("\r\n\r\nKeep these stats? (y/N)")
            return
    elif method in (CreationMethod.METHOD_2, CreationMethod.METHOD_3):
        if reroll and method == CreationMethod.METHOD_2:
            if _first_char(arg).upper() != "Y":
                _creation_stats(ch)
                _show_rolled_stats(d)
                d.send("Initial statistics, you may reassign individual numbers\r\n")
                d.send("between statistics after choosing yes.\r\n")
                d.send("\r\n\r\nKeep these stats? (y/N)")
                return
        else:
            _creation_stats(ch)
        if not isinstance(d.olc, StatPoints):
            d.olc = StatPoints(d, lambda: _stats_assigned(d))
        d.olc.points = g.config_info.play.initial_points if method == CreationMethod.METHOD_3 else 0
        d.state = ConnectionState.QSTATS
        d.olc.menu()
        return
    else:
        _creation_stats(ch)
    _finish_creation(d)


@menu(ConnectionState.QSTATS)
def _stat_points(d: GameSession, arg: str) -> None:
    """CON_QSTATS: assigning points to stats (creation methods 2 and 3), until the pool's "q" (_stats_assigned)"""
    assert isinstance(d.olc, StatPoints)
    d.olc.parse(arg)


def _stats_assigned(d: GameSession) -> None:
    g = d.world
    d.olc = None
    _finish_creation(d)
    ch = nn(d.character)
    ch.rp = d.account.rpp
    a = ch.aff_abils
    total = a.str // 2 + a.con // 2 + a.wis // 2 + a.intel // 2 + a.dex // 2 + a.cha // 2
    total -= 30
    mudlog(
        g,
        LogLevel.COMPLETE,
        AdminLevel.GOD,
        True,
        "Str: {:>2d} Dex: {:>2d} Con: {:>2d} Int: {:>2d} Wis:  {:>2d} Cha: {:>2d} mod total: {:>2d}",
        a.str,
        a.dex,
        a.con,
        a.intel,
        a.wis,
        a.cha,
        total,
    )


# ---- Statedit: character creation's stat points (olc/statedit.cpp) --------------------------------------------------

# A base stat: the menu's letter for it, and its field
_STATS = (("s", "str"), ("i", "intel"), ("w", "wis"), ("d", "dex"), ("n", "con"), ("c", "cha"))


class StatPoints(Editor):
    """Character creation's stat points: a pool the new character's base stats are bought from; "q" finishes."""

    def __init__(self, d: GameSession, finished: Callable[[], None]) -> None:
        super().__init__(d)
        self.points = 0  # left in the pool
        self.finished = finished

    def log_leave(self) -> None:
        """only on a disconnection: creation ends the points itself"""
        ch = self.ch
        mudlog(
            self.world,
            LogLevel.BRIEF,
            AdminLevel.IMMORTAL,
            True,
            "OLC: {} stops editing zone {:d} allowed zone {:d}",
            ch.display_name(),
            raw_or_none(None),
            raw_or_none(ch.olc_zone),
        )

    def menu(self) -> None:
        ch = self.ch
        r = ch.real_abils
        ch.send(
            "\r\n@W-<[@y==========@B[ @YCWG @B]@y==========@W]>-\r\n"
            " <| Total Points Left: @m{:>3d}@W    |>     You should select the letter of the score you\r\n"
            " <|                           |>     wish to adjust.  When prompted, enter the new score,\r\n"
            " <| = Select a stat:          |>     NOT the amount to add.  NOTE: If you quit before you\r\n"
            " <| @BS@W) @rStrength     : @m{:>3d}@W     |>     assign all the points, you will lose them forever.\r\n"
            " <| @BD@W) @rDexterity    : @m{:>3d}@W     |>     If your points are at zero, you may still reassign\r\n"
            " <| @BN@W) @rConstitution : @m{:>3d}@W     |>     points by lowering any statistic, then add those\r\n"
            " <| @BI@W) @rIntelligence : @m{:>3d}@W     |>     points to the statistic of your choice.\r\n"
            " <| @BW@W) @rWisdom       : @m{:>3d}@W     |>\r\n"
            " <| @BC@W) @rCharisma     : @m{:>3d}@W     |>\r\n"
            " <| @BQ@W) @CQuit@W                   |>\r\n"
            "-<[@y===========================@W]>-@n\r\n\r\n",
            self.points,
            r.str,
            r.dex,
            r.con,
            r.intel,
            r.wis,
            r.cha,
        )
        ch.send("Enter Letter to Change: ")
        self.ask(self.choose)

    def choose(self, line: str) -> None:
        choice = _first_char(line).lower()
        if choice == "q":
            self.finished()
            return
        stat = next((name for key, name in _STATS if key == choice), None)
        if choice != "\0" and stat is not None:
            self.ch.send("Enter new value: ")
            self.ask(lambda typed: self.set_stat(stat, typed))
        else:
            self.menu()

    def set_stat(self, name: str, line: str) -> None:
        abils = self.ch.real_abils
        setattr(abils, name, self.assign(getattr(abils, name), line))
        self.menu()

    def assign(self, stat: int, line: str) -> int:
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
            mudlog(self.world, LogLevel.NORMAL, AdminLevel.IMMORTAL, True, "Stat total below 0: possible code error")
        self.points -= value
        return value


def _creation_stats(ch: Character) -> None:
    """(class.cpp) The configured creation method's stats; every method is the same now."""
    racial_body_parts(ch)
    ch.reset_affected_abilities()
