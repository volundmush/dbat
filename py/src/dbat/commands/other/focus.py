"""The focus command (ki techniques), as libs/dbat/src/commands/other/focus.cpp (split from act.other.c).

Most of what can be focused is a buff (or a curse) that the user lays on themselves, or on another: those are
_focus_buffs, made by _focus_buff_on(). The rest (wither, yoikominminken, vigor, cure, poison) are each their own.
Poisoning an NPC starts a fight, which raises until fighting is ported (P5h)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.command import acmd, ported
from dbat.consts import (
    BONUS_CLUMSY,
    BONUS_DULL,
    BONUS_FOOLISH,
    BONUS_FRAIL,
    BONUS_HEALER,
    BONUS_INSOMNIAC,
    BONUS_WIMP,
    POS_SLEEPING,
    PULSE_2SEC,
    SKILL_BLESS,
    SKILL_CURE,
    SKILL_CURSE,
    SKILL_ENLIGHTEN,
    SKILL_FLEX,
    SKILL_GENIUS,
    SKILL_MIGHT,
    SKILL_POISON,
    SKILL_TSKIN,
    SKILL_VIGOR,
    SKILL_WITHER,
    SKILL_YOIK,
    SPELL_POISON,
    act_to,
    aff_flag,
    find_flag,
    mob_flag,
    player_flag,
)
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_aff_abils_con,
    char_get_aff_abils_dex,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_aff_abils_wis,
    char_get_bonuses,
    char_get_charge,
    char_get_exp,
    char_get_genome,
    char_get_master,
    char_get_practice_points,
    char_set_altitude,
    char_set_blesslvl,
    char_set_exp,
    char_set_poisonby,
    char_set_position,
    char_set_practice_points,
    char_set_wait,
)
from dbat.entities.affect import affect_from_char
from dbat.entities.character_utils import (
    assign_affect,
    can_kill,
    char_aff_flagged,
    char_aff_set,
    char_get_level,
    char_get_skill,
    char_is_demon,
    char_is_jinto,
    char_is_kabito,
    char_is_kai,
    char_is_mutant,
    char_is_npc,
    char_mob_flagged,
    char_plr_flagged,
    decCurKI,
    getCurKI,
    getCurST,
    getMaxKI,
    getMaxST,
    incCurST,
    is_affected,
    know_skill,
    null_affect,
    reveal_hiding,
    send_to_char,
)
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.structs import GameWorld, char_data
from dbat.systems.class_ import level_exp
from dbat.systems.fight import set_fighting
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import take_arg
from dbat.util.cint import cdiv, nn
from dbat.util.rng import axion_dice, rand_number, roll_aff_duration
from dbat.util.stringutils import add_commas

__all__ = ["do_focus"]


def _act_self(g: GameWorld, m: act_msgs, ch: char_data) -> None:
    """to the user, then to the room, of something they do to themselves"""
    act(g, m.to_char, True, ch, None, None, act_target(act_to.actor))
    act(g, m.to_room, True, ch, None, None, act_target(act_to.room))


def _focus_cost(g: GameWorld, ch: char_data) -> int:
    """What it costs: a twentieth of the user's max ki"""
    return cdiv(getMaxKI(g, ch), 20)


def _has_ki_for(g: GameWorld, ch: char_data, cost: int, msg: str) -> bool:
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "{}", msg)
        return False
    return True


def _focus_target(g: GameWorld, ch: char_data, name: str, who: str, kill_flag: int) -> char_data | None:
    """Another to focus on, in the room: or no one, having been told why"""
    vict = get_char_vis(g, ch, search_target(name), find_flag.char_room)
    if vict is None:
        send_to_char(g, ch, "{}", who)
        return None
    if not can_kill(g, ch, vict, None, kill_flag):  # which turns the user away too
        return None
    return vict


def _worth_ki(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    if char_is_npc(vict):
        send_to_char(g, ch, "Whatever would you waste your ki on them for?\r\n")
        return False
    return True


@dataclass(frozen=True, slots=True)
class _focus_limit:
    """The body can't take a stat over 70 with this bonus (a flaw), and this rise in it"""

    bonus: int
    stat: Callable[[char_data], int]
    rise: int
    msg: str


type _focus_after = Callable[[GameWorld, char_data, char_data, bool], None]


@dataclass(frozen=True, slots=True, kw_only=True)
class _focus_buff:
    skill: int
    aff: aff_flag
    kill_flag: int = 2  # can_kill()'s, on another
    who: str  # when there is no one by that name
    self_has: str  # already has it
    vict_has: str
    self_limits: tuple[_focus_limit, ...] = ()
    vict_limits: tuple[_focus_limit, ...] = ()
    demon_immune: bool = False
    self_no_ki: str
    vict_no_ki: str
    self_fail: act_msgs  # to_char and to_room
    vict_fail: act_msgs
    vict_fail_unnamed: bool = False  # quirk: the user's message of a failure on another is act()ed without them
    duration_add: int = 2  # roll_aff_duration(intelligence, this)
    self_flat_duration: bool = False  # quirk: on themselves, it lasts intelligence / 20, unrolled
    pays_first: bool = False  # the ki is spent before the duration is rolled, not after the affect
    self_sets_flag: bool = False  # quirk: on themselves, the flag is set before the affect is
    mods: tuple[int, int, int, int, int, int] = (0, 0, 0, 0, 0, 0)  # str, con, int, agl, wis, spd
    self_done: act_msgs  # to_char and to_room
    vict_done: act_msgs
    before_msgs: _focus_after | None = None
    after: _focus_after | None = None


def _within_limits(g: GameWorld, ch: char_data, target: char_data, limits: tuple[_focus_limit, ...]) -> bool:
    for lim in limits:
        if char_get_bonuses(target, lim.bonus) > 0 and lim.stat(target) + lim.rise > 70:
            send_to_char(g, ch, "{}", lim.msg)
            return False
    return True


def _focus_buff_on(g: GameWorld, ch: char_data, name: str, b: _focus_buff) -> None:
    if not know_skill(g, ch, b.skill):
        return

    self = not name
    vict: char_data | None = None
    if self:
        if char_aff_flagged(ch, b.aff):
            send_to_char(g, ch, "{}", b.self_has)
            return
        if not _within_limits(g, ch, ch, b.self_limits):
            return
        if b.demon_immune and char_is_demon(ch):
            send_to_char(g, ch, "You are immune to curses!\r\n")
            return
    else:
        vict = _focus_target(g, ch, name, b.who, b.kill_flag)
        if vict is None:
            return
        if char_aff_flagged(vict, b.aff):
            send_to_char(g, ch, "{}", b.vict_has)
            return
        if not _within_limits(g, ch, vict, b.vict_limits) or not _worth_ki(g, ch, vict):
            return
        if b.demon_immune and char_is_demon(vict):
            send_to_char(g, ch, "They are immune to curses!\r\n")
            return
    if not _has_ki_for(g, ch, _focus_cost(g, ch), b.self_no_ki if self else b.vict_no_ki):
        return

    if char_get_skill(ch, b.skill) < axion_dice(g, 0):
        decCurKI(g, ch, _focus_cost(g, ch), 0)
        reveal_hiding(g, ch, 0)
        if self:
            _act_self(g, b.self_fail, ch)
        elif b.vict_fail_unnamed:
            act(g, b.vict_fail.to_char, True, ch, None, None, act_target(act_to.actor))
            act_triple(g, act_msgs("", b.vict_fail.to_vict, b.vict_fail.to_room, True), ch, None, vict)
        else:
            act_triple(g, b.vict_fail, ch, None, vict)
        return

    target = ch if self else nn(vict)
    str_, con, intel, agl, wis, spd = b.mods
    if b.pays_first:
        if self and b.self_sets_flag:
            char_aff_set(ch, b.aff, True)
        decCurKI(g, ch, _focus_cost(g, ch), 0)
        duration = roll_aff_duration(g, char_get_aff_abils_intel(ch), b.duration_add)
        assign_affect(g, target, b.aff, b.skill, duration, str_, con, intel, agl, wis, spd)
    else:
        duration = (
            cdiv(char_get_aff_abils_intel(ch), 20)
            if self and b.self_flat_duration
            else roll_aff_duration(g, char_get_aff_abils_intel(ch), b.duration_add)
        )
        assign_affect(g, target, b.aff, b.skill, duration, str_, con, intel, agl, wis, spd)
        decCurKI(g, ch, _focus_cost(g, ch), 0)
    reveal_hiding(g, ch, 0)
    if b.before_msgs is not None:
        b.before_msgs(g, ch, target, self)
    if self:
        _act_self(g, b.self_done, ch)
    else:
        act_triple(g, b.vict_done, ch, None, vict)
    if b.after is not None:
        b.after(g, ch, target, self)


def _kai_learns_from_another(g: GameWorld, ch: char_data, vict: char_data, self: bool) -> None:
    """A kai grouped with another they helped may learn from it"""
    if self:
        return
    if (
        (
            char_get_master(g, vict) is ch
            or char_get_master(g, ch) is vict
            or char_get_master(g, ch) is char_get_master(g, vict)
        )
        and char_aff_flagged(ch, aff_flag.group)
        and char_aff_flagged(vict, aff_flag.group)
    ) and (
        char_is_kai(ch) and level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) > 0 and rand_number(g, 1, 3) == 3
    ):
        char_set_exp(ch, int(char_get_exp(ch) + (level_exp(ch, char_get_level(ch) + 1) * 0.05)))


# A jinto's enlightenment shares by skill: the first it's at least
_SHARES = ((100, 0.15), (60, 0.10), (40, 0.05))


def _jinto_enlightens(g: GameWorld, ch: char_data, target: char_data, self: bool) -> None:
    """A jinto's enlightenment, for 15 practices, may give whoever is enlightened a share of their next level"""
    if (
        char_is_jinto(ch)
        and level_exp(target, char_get_level(target) + 1) - char_get_exp(target) > 0
        and char_get_practice_points(g, ch) >= 15
        and rand_number(g, 1, 4) >= 3
    ):
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) - 15)
        skill = char_get_skill(ch, SKILL_ENLIGHTEN)
        share = next((share for least, share in _SHARES if skill >= least), None)
        if share is None:
            return
        gain = int(level_exp(target, char_get_level(target) + 1) * share)
        char_set_exp(target, char_get_exp(target) + gain)
        if self:
            send_to_char(
                g,
                target,
                "@GYou gain @g{}@G experience due to your excellence with this skill.@n\r\n",
                add_commas(gain),
            )
        else:
            send_to_char(
                g,
                target,
                "@GYou gain @g{}@G experience due to the level of enlightenment you have received!@n\r\n",
                add_commas(gain),
            )


def _bless_level(g: GameWorld, ch: char_data, target: char_data, self: bool) -> None:
    """How well the blessed heal: as well as a kabito blesses themselves, or a kai another (quirk)"""
    if char_is_kabito(ch) if self else char_is_kai(ch):
        char_set_blesslvl(target, char_get_skill(ch, SKILL_BLESS))
    else:
        char_set_blesslvl(target, 0)


def _blessed(g: GameWorld, ch: char_data, target: char_data, self: bool) -> None:
    _kai_learns_from_another(g, ch, target, self)
    if char_aff_flagged(target, aff_flag.curse):
        send_to_char(g, target, "Your cursing was nullified!\r\n")
        null_affect(g, target, aff_flag.curse)


def _cursed(g: GameWorld, ch: char_data, target: char_data, self: bool) -> None:
    if char_aff_flagged(target, aff_flag.bless):
        send_to_char(g, target, "Your blessing was nullified!\r\n")
        null_affect(g, target, aff_flag.bless)


_TOUGH = _focus_buff(
    skill=SKILL_TSKIN,
    aff=aff_flag.stoneskin,
    who="Focus your ki into who's skin?\r\n",
    self_has="You already have tough skin!\r\n",
    vict_has="They already have tough skin!\r\n",
    self_no_ki="You do not have enough ki to infuse into your skin.\r\n",
    vict_no_ki="You do not have enough ki to infuse into their skin.\r\n",
    self_fail=act_msgs(
        "You focus ki into your skin, but fail in making it tough!",
        "",
        "$n focuses ki into $s skin, but fails in making it tough!",
        True,
    ),
    vict_fail=act_msgs(
        "You focus ki into $N's skin, but fail in making it tough!",
        "$n focuses ki into your skin, but fails in making it tough!",
        "$n focuses ki into $N's skin, but fails in making it tough!",
        True,
    ),
    self_flat_duration=True,
    self_done=act_msgs(
        "You focus ki into your skin, making it tough!", "", "$n focuses ki into $s skin, making it tough!", True
    ),
    vict_done=act_msgs(
        "You focus ki into $N's skin, making it tough!",
        "$n focuses ki into your skin, making it tough!",
        "$n focuses ki into $N's skin, making it tough!",
        True,
    ),
)

_MIGHT = _focus_buff(
    skill=SKILL_MIGHT,
    aff=aff_flag.might,
    who="Focus your ki into who's muscles?\r\n",
    self_has="You already have mighty muscles!\r\n",
    vict_has="They already have mighty muscles!\r\n",
    self_limits=(
        _focus_limit(
            BONUS_WIMP,
            char_get_aff_abils_str,
            10,
            "Your body is not able to withstand increasing its strength beyond 70.\r\n",
        ),
        _focus_limit(
            BONUS_FRAIL,
            char_get_aff_abils_str,
            2,
            "Your body is not able to withstand increasing its strength beyond 70.\r\n",
        ),  # quirk: strength, not constitution
    ),
    vict_limits=(
        _focus_limit(
            BONUS_WIMP,
            char_get_aff_abils_str,
            10,
            "Their body is not able to withstand increasing its strength beyond 70.\r\n",
        ),
        _focus_limit(
            BONUS_FRAIL,
            char_get_aff_abils_con,
            2,
            "Their body is not able to withstand increasing its constitution beyond 70.\r\n",
        ),
    ),
    self_no_ki="You do not have enough ki to infuse into your muscles.\r\n",
    vict_no_ki="You do not have enough ki to infuse into their muscles.\r\n",
    self_fail=act_msgs(
        "You focus ki into your muscles, but fail in making them mighty!",
        "",
        "$n focuses ki into $s muscles, but fails in making them mighty!",
        True,
    ),
    vict_fail=act_msgs(
        "You focus ki into $N's muscles, but fail in making them mighty!",
        "$n focuses ki into your muscles, but fails in making them mighty!",
        "$n focuses ki into $N's muscles, but fails in making them mighty!",
        True,
    ),
    pays_first=True,
    self_sets_flag=True,
    mods=(10, 2, 0, 0, 0, 0),
    self_done=act_msgs(
        "You focus ki into your muscles, making them mighty!",
        "",
        "$n focuses ki into $s muscles, making them mighty!",
        True,
    ),
    vict_done=act_msgs(
        "You focus ki into $N's muscles, making them mighty!",
        "$n focuses ki into your muscles, making them mighty!",
        "$n focuses ki into $N's muscles, making them mighty!",
        True,
    ),
)

_ENLIGHTEN = _focus_buff(
    skill=SKILL_ENLIGHTEN,
    aff=aff_flag.enlighten,
    who="Focus your ki into who's mind?\r\n",
    self_has="You already have superior wisdom!\r\n",
    vict_has="They already have superior wisdom!\r\n",
    self_limits=(
        _focus_limit(
            BONUS_FOOLISH,
            char_get_aff_abils_wis,
            10,
            "You're not able to withstand increasing your wisdom beyond 70.\r\n",
        ),
    ),
    vict_limits=(
        _focus_limit(
            BONUS_FOOLISH,
            char_get_aff_abils_wis,
            10,
            "They're not able to withstand increasing their wisdom beyond 70.\r\n",
        ),
    ),
    self_no_ki="You do not have enough ki to use this skill.\r\n",
    vict_no_ki="You do not have enough ki to use this skill.\r\n",
    self_fail=act_msgs(
        "You focus ki into your mind, but fail in awakening it to cosmic wisdom!",
        "",
        "$n focuses ki into $s mind, but fails in awakening it to cosmic wisdom!",
        True,
    ),
    vict_fail=act_msgs(
        "You focus ki into $N's mind, but fail in awakening it to cosmic wisdom!",
        "$n focuses ki into your mind, but fails in awakening it to cosmic wisdom!",
        "$n focuses ki into $N's mind, but fails in awakening it to cosmic wisdom!",
        True,
    ),
    mods=(0, 0, 0, 0, 10, 0),
    self_done=act_msgs(
        "You focus ki into your mind, awakening it to cosmic wisdom!",
        "",
        "$n focuses ki into $s mind, awakening it to cosmic wisdom!",
        True,
    ),
    vict_done=act_msgs(
        "You focus ki into $N's mind, awakening it to cosmic wisdom!",
        "$n focuses ki into your mind, awakening it to cosmic wisdom!",
        "$n focuses ki into $N's mind, awakening it to cosmic wisdom!",
        True,
    ),
    after=_jinto_enlightens,
)

_GENIUS = _focus_buff(
    skill=SKILL_GENIUS,
    aff=aff_flag.genius,
    who="Focus your ki into who's mind?\r\n",
    self_has="You already have superior intelligence!\r\n",
    vict_has="They already have superior intelligence!\r\n",
    self_limits=(
        _focus_limit(
            BONUS_DULL,
            char_get_aff_abils_intel,
            10,
            "You're not able to withstand increasing your intelligence beyond 70.\r\n",
        ),
    ),
    vict_limits=(
        _focus_limit(
            BONUS_DULL,
            char_get_aff_abils_intel,
            10,
            "They're not able to withstand increasing their intelligence beyond 70.\r\n",
        ),
    ),
    self_no_ki="You do not have enough ki to infuse into your mind.\r\n",
    vict_no_ki="You do not have enough ki to infuse into their mind.\r\n",
    self_fail=act_msgs(
        "You focus ki into your mind, but fail in making it work faster!",
        "",
        "$n focuses ki into $s muscles, but fails in making it work faster!",
        True,
    ),
    vict_fail=act_msgs(
        "You focus ki into $N's mind, but fail in making it work faster!",
        "$n focuses ki into your mind, but fails in making it work faster!",
        "$n focuses ki into $N's mind, but fails in making it work faster!",
        True,
    ),
    mods=(0, 0, 10, 0, 0, 0),
    self_done=act_msgs(
        "You focus ki into your mind, making it work faster!",
        "",
        "$n focuses ki into $s mind, making it work faster!",
        True,
    ),
    vict_done=act_msgs(
        "You focus ki into $N's mind, making it work faster!",
        "$n focuses ki into your mind, making it work faster!",
        "$n focuses ki into $N's mind, making it work faster!",
        True,
    ),
    after=_kai_learns_from_another,
)

_FLEX = _focus_buff(
    skill=SKILL_FLEX,
    aff=aff_flag.flex,
    who="Focus your ki into who's limbs?\r\n",
    self_has="You already have superior agility!\r\n",
    vict_has="They already have superior agility!\r\n",
    self_limits=(
        _focus_limit(
            BONUS_CLUMSY,
            char_get_aff_abils_dex,
            10,
            "You're not able to withstand increasing your agility beyond 70.\r\n",
        ),
    ),
    vict_limits=(
        _focus_limit(
            BONUS_CLUMSY,
            char_get_aff_abils_dex,
            3,
            "They're not able to withstand increasing their agility beyond 70.\r\n",
        ),
    ),  # quirk: 3, not 10
    self_no_ki="You do not have enough ki to infuse into your limbs.\r\n",
    vict_no_ki="You do not have enough ki to infuse into their limbs.\r\n",
    self_fail=act_msgs(
        "You focus ki into your limbs, but fail in making them more flexible!",
        "",
        "$n focuses ki into $s muscles, but fails in making them more flexible!",
        True,
    ),
    vict_fail=act_msgs(
        "You focus ki into $N's limbs, but fail in making them more flexible!",
        "$n focuses ki into your limbs, but fails in making them more flexible!",
        "$n focuses ki into $N's limbs, but fails in making them more flexible!",
        True,
    ),
    pays_first=True,
    mods=(0, 0, 0, 10, 0, 0),
    self_done=act_msgs(
        "You focus ki into your limbs, making them more flexible!",
        "",
        "$n focuses ki into $s limbs, making them more flexible!",
        True,
    ),
    vict_done=act_msgs(
        "You focus ki into $N's limbs, making them more flexible!",
        "$n focuses ki into your limbs, making them more flexible!",
        "$n focuses ki into $N's limbs, making them more flexible!",
        True,
    ),
    after=_kai_learns_from_another,
)

_BLESS = _focus_buff(
    skill=SKILL_BLESS,
    aff=aff_flag.bless,
    who="Bless who?\r\n",
    self_has="You already are blessed!\r\n",
    vict_has="They already have been blessed!\r\n",
    self_no_ki="You do not have enough ki to bless.\r\n",
    vict_no_ki="You do not have enough ki to bless.\r\n",
    self_fail=act_msgs(
        "You focus ki while chanting spiritual words. Your blessing does nothing though, you must have messed up!",
        "",
        "$n focuses ki while chanting spiritual words. $n seems disappointed.",
        True,
    ),
    vict_fail=act_msgs(
        "You focus ki while chanting spiritual words. Your blessing fails!",
        "$n focuses ki while chanting spiritual words. $n places a hand on your head, but nothing happens!",
        "$n focuses ki while chanting spiritual words. $n places a hand on $N's head, but nothing happens!",
        True,
    ),
    vict_fail_unnamed=True,
    duration_add=3,
    self_done=act_msgs(
        "You focus ki while chanting spiritual words. You feel your body recovering at above normal speed!",
        "",
        "$n focuses ki while chanting spiritual words. $n smiles after finishing $s chant.",
        True,
    ),
    vict_done=act_msgs(
        "You focus ki while chanting spiritual words. Blessing $N with faster regeneration!",
        "$n focuses ki while chanting spiritual words. $n then places a hand on your head, blessing you!",
        "$n focuses ki while chanting spiritual words. $n then places a hand on $N's head, blessing them!",
        True,
    ),
    before_msgs=_bless_level,
    after=_blessed,
)

_CURSE = _focus_buff(
    skill=SKILL_CURSE,
    aff=aff_flag.curse,
    kill_flag=0,
    who="Curse who?\r\n",
    self_has="You already are cursed!\r\n",  # never: do_focus turns the cursed away
    vict_has="They already have been cursed!\r\n",
    demon_immune=True,
    self_no_ki="You do not have enough ki to CURSE.\r\n",
    vict_no_ki="You do not have enough ki to CURSE.\r\n",
    self_fail=act_msgs(
        "You focus ki while chanting demonic words. Your cursing does nothing though, you must have messed up!",
        "",
        "$n focuses ki while chanting demonic words. $n seems disappointed.",
        True,
    ),
    vict_fail=act_msgs(
        "You focus ki while chanting demonic words. Your cursing fails!",
        "$n focuses ki while chanting demonic words. $n places a hand on your head, but nothing happens!",
        "$n focuses ki while chanting demonic words. $n places a hand on $N's head, but nothing happens!",
        True,
    ),
    vict_fail_unnamed=True,
    duration_add=3,
    self_done=act_msgs(
        "You focus ki while chanting demonic words. You feel your body recovering at below normal speed!",
        "",
        "$n focuses ki while chanting demonic words. $n grins after finishing $s chant.",
        True,
    ),
    vict_done=act_msgs(
        "You focus ki while chanting demonic words. cursing $N with slower regeneration!",
        "$n focuses ki while chanting demonic words. $n then places a hand on your head, cursing you!",
        "$n focuses ki while chanting demonic words. $n then places a hand on $N's head, cursing them!",
        True,
    ),
    after=_cursed,
)


def _buff(b: _focus_buff) -> Callable[[GameWorld, char_data, str], None]:
    return lambda g, ch, name: _focus_buff_on(g, ch, name, b)


def _wither(g: GameWorld, ch: char_data, name: str) -> None:
    if not know_skill(g, ch, SKILL_WITHER):
        return
    vict = get_char_vis(g, ch, search_target(name), find_flag.char_room)
    if vict is None:
        send_to_char(g, ch, "Focus your ki into who's muscles?\r\n")
        return
    if ch is vict:
        send_to_char(g, ch, "You don't want to wither your own body!\r\n")
        return
    if not can_kill(g, ch, vict, None, 2):
        return
    if is_affected(vict, aff_flag.wither):  # quirk: never so of a wither, whose affects are on strength and speed
        send_to_char(g, ch, "They already have been withered!\r\n")
        return
    if not _has_ki_for(g, ch, _focus_cost(g, ch), "You do not have enough ki to wither them.\r\n"):
        return
    if char_get_skill(ch, SKILL_WITHER) < axion_dice(g, 0):
        decCurKI(g, ch, _focus_cost(g, ch), 0)
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "You focus ki into $N's body, but fail in withering it!",
                "$n focuses ki into your body, but fails in withering it!",
                "$n focuses ki into $N's body, but fails in withering it!",
                True,
            ),
            ch,
            None,
            vict,
        )
        return
    decCurKI(g, ch, _focus_cost(g, ch), 0)
    assign_affect(g, vict, aff_flag.wither, SKILL_WITHER, -1, -3, 0, 0, 0, 0, -3)
    save_char(g, vict)
    reveal_hiding(g, ch, 0)
    act_triple(
        g,
        act_msgs(
            "You focus ki into $N's body, and succeed in withering it!",
            "$n focuses ki into your body, and succeeds in withering it!",
            "$n focuses ki into $N's body, and succeeds in withering it!",
            True,
        ),
        ch,
        None,
        vict,
    )


def _yoikominminken(g: GameWorld, ch: char_data, name: str) -> None:
    if not know_skill(g, ch, SKILL_YOIK):
        return
    vict = _focus_target(g, ch, name, "Use Yoikominminken on who?\r\n", 0)
    if vict is None:
        return
    if char_aff_flagged(vict, aff_flag.sleep):
        send_to_char(g, ch, "They already have been put to sleep!\r\n")
        return
    if char_plr_flagged(vict, player_flag.eyec):
        send_to_char(g, ch, "Their eyes are closed!\r\n")
        return
    if char_aff_flagged(vict, aff_flag.blind):
        send_to_char(g, ch, "They appear to be blind!\r\n")
        return
    if not _has_ki_for(g, ch, _focus_cost(g, ch), "You do not have enough ki to use Yoikominminken.\r\n"):
        return
    if char_get_bonuses(vict, BONUS_INSOMNIAC):
        decCurKI(g, ch, _focus_cost(g, ch), 0)
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "You focus ki while moving your hands in lulling patterns, but $N doesn't look the least bit sleepy!",
                "$n focuses ki while moving $s hands in a lulling pattern, but you just don't feel tired.",
                "$n focuses ki while moving $s hands in a lulling pattern, but $N doesn't look the least bit sleepy!",
                True,
            ),
            ch,
            None,
            vict,
        )
        return
    if char_get_skill(ch, SKILL_YOIK) < axion_dice(g, 0) or (
        char_get_aff_abils_intel(ch) + rand_number(g, 1, 3) < char_get_aff_abils_intel(vict) + rand_number(g, 1, 5)
    ):
        decCurKI(g, ch, _focus_cost(g, ch), 0)
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "You focus ki while moving your hands in lulling patterns, but fail to put $N to sleep!",
                "$n focuses ki while moving $s hands in a lulling pattern, but you resist the technique!",
                "$n focuses ki while moving $s hands in a lulling pattern, but $N resists the technique!",
                True,
            ),
            ch,
            None,
            vict,
        )
        return
    duration = rand_number(g, 1, 2)
    assign_affect(g, vict, aff_flag.sleep, SKILL_YOIK, duration, 0, 0, 0, 0, 0, 0)
    decCurKI(g, ch, _focus_cost(g, ch), 0)
    reveal_hiding(g, ch, 0)
    act_triple(
        g,
        act_msgs(
            "You focus ki while moving your hands in lulling patterns, putting $N to sleep!",
            "$n focuses ki while moving $s hands in a lulling pattern, before you realise it you are asleep!",
            "$n focuses ki while moving $s hands in a lulling pattern, putting $N to sleep!",
            True,
        ),
        ch,
        None,
        vict,
    )
    char_set_position(vict, POS_SLEEPING)
    if char_aff_flagged(vict, aff_flag.flying):
        char_aff_set(vict, aff_flag.flying, False)
        char_set_altitude(vict, 0)


def _vigor(g: GameWorld, ch: char_data, name: str) -> None:
    """Ki into stamina: a tenth of the user's max ki for as much, or an eighth for a healer"""
    if not know_skill(g, ch, SKILL_VIGOR):
        return
    self = not name
    vict: char_data | None = None
    if not self:
        vict = _focus_target(g, ch, name, "VIGOR who?\r\n", 2)
        if vict is None or not _worth_ki(g, ch, vict):
            return
    if not _has_ki_for(g, ch, cdiv(getMaxKI(g, ch), 10), "You do not have enough ki to use vigor.\r\n"):
        return
    # on another, whether they need it is asked before the roll; on themselves, after it (quirk)
    if vict is not None and getCurST(g, vict) >= getMaxST(g, vict):
        send_to_char(g, ch, "They already have full stamina.\r\n")
        return
    if char_get_skill(ch, SKILL_VIGOR) < axion_dice(g, 0):
        decCurKI(g, ch, cdiv(getMaxKI(g, ch), 10), 0)
        reveal_hiding(g, ch, 0)
        if self:
            _act_self(
                g,
                act_msgs(
                    "You focus ki into your very cells, but fail at re-engerizing them!",
                    "",
                    "$n focuses ki and glows green for a moment, $e then frowns.",
                ),
                ch,
            )
        else:
            act_triple(
                g,
                act_msgs(
                    "You focus ki into $N's very cells, and fail at re-energizing them!",
                    "$n focuses ki into your very cells, but nothing happens!",
                    "$n focuses ki and $N glows green for a moment, $N frowns.",
                    True,
                ),
                ch,
                None,
                vict,
            )
        char_set_wait(ch, PULSE_2SEC)
        return
    if self and getCurST(g, ch) >= getMaxST(g, ch):
        send_to_char(g, ch, "You already have full stamina.\r\n")
        return
    target = ch if self else nn(vict)
    if char_get_bonuses(ch, BONUS_HEALER) > 0:
        incCurST(g, target, cdiv(getMaxKI(g, target), 8), True)  # quirk: the target's max ki, not the user's
        decCurKI(g, ch, cdiv(getMaxKI(g, ch), 8), 0)
    else:
        incCurST(g, target, cdiv(getMaxKI(g, target), 10), True)
        decCurKI(g, ch, cdiv(getMaxKI(g, ch), 10), 0)
    reveal_hiding(g, ch, 0)
    if self:
        _act_self(
            g,
            act_msgs(
                "You focus ki into your very cells, and manage to re-energize them!",
                "",
                "$n focuses ki and glows green for a moment, $e then smiles.",
            ),
            ch,
        )
    else:
        act_triple(
            g,
            act_msgs(
                "You focus ki into $N's very cells, and manage to re-energize them!",
                "$n focuses ki into your very cells, and manages to re-energize them!",
                "$n focuses ki and $N glows green for a moment, $N smiles.",
                True,
            ),
            ch,
            None,
            vict,
        )
    char_set_wait(ch, PULSE_2SEC)


def _cure(g: GameWorld, ch: char_data, name: str) -> None:
    if not know_skill(g, ch, SKILL_CURE):
        return
    self = not name
    vict: char_data | None = None
    if not self:
        vict = _focus_target(g, ch, name, "cure who?\r\n", 2)
        if vict is None:
            return
    target = ch if self else nn(vict)
    if not char_aff_flagged(target, aff_flag.poison):
        send_to_char(g, ch, "You are not poisoned!\r\n" if self else "They are not poisoned!\r\n")
        return
    if not _has_ki_for(g, ch, _focus_cost(g, ch), "You do not have enough ki to cure.\r\n"):
        return
    if char_get_skill(ch, SKILL_CURE) < axion_dice(g, 0):
        decCurKI(g, ch, _focus_cost(g, ch), 0)
        reveal_hiding(g, ch, 0)
        if self:
            _act_self(
                g,
                act_msgs(
                    "You focus ki and aim a pulsing light at your body. Nothing happens!",
                    "",
                    "$n focuses ki and aims a pulsing light at $s body. Nothing seems to happen.",
                ),
                ch,
            )
        else:
            act_triple(
                g,
                act_msgs(
                    "You focus ki and aim a pulsing light at $N's body. Nothing happens.",
                    "$n focuses ki and aims a pulsing light at your body. You are STILL poisoned!",
                    "$n focuses ki and aims a pulsing light at $N's body. $N looks disappointed.",
                    True,
                ),
                ch,
                None,
                vict,
            )
        return
    affect_from_char(g, target, SPELL_POISON)
    decCurKI(g, ch, _focus_cost(g, ch), 0)
    reveal_hiding(g, ch, 0)
    if self:
        _act_self(
            g,
            act_msgs(
                "You focus ki and aim a pulsing light at your body. You feel the poison in your blood disappear!",
                "",
                "$n focuses ki and aims a pulsing light at $s body. $n smiles.",
            ),
            ch,
        )
    else:
        act_triple(
            g,
            act_msgs(
                "You focus ki and aim a pulsing light at $N's body. $e is cured.",
                "$n focuses ki and aims a pulsing light at your body. You have been cured of your poison!",
                "$n focuses ki and aims a pulsing light at $N's body. $N smiles.",
                True,
            ),
            ch,
            None,
            vict,
        )
    null_affect(g, target, aff_flag.poison)


def _poison(g: GameWorld, ch: char_data, name: str) -> None:
    if not know_skill(g, ch, SKILL_POISON):
        return
    vict = _focus_target(g, ch, name, "Poison who?\r\n", 0)
    if vict is None:
        return
    if char_is_npc(vict) and char_mob_flagged(vict, mob_flag.nopoison):
        send_to_char(g, ch, "You get the feeling that this being is immune to poison.\r\n")
        return
    if char_aff_flagged(vict, aff_flag.poison):
        send_to_char(g, ch, "They already have been poisoned!\r\n")
        return
    if not _has_ki_for(g, ch, _focus_cost(g, ch), "You do not have enough ki to poison.\r\n"):
        return
    if char_get_skill(ch, SKILL_POISON) < axion_dice(g, 0):
        decCurKI(g, ch, _focus_cost(g, ch), 0)
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "You focus ki and fling poison at $N. You missed!",
                "$n focuses ki and flings poison at you, but misses!",
                "$n focuses ki and flings poison at $N, but misses!",
                True,
            ),
            ch,
            None,
            vict,
        )
        return
    decCurKI(g, ch, _focus_cost(g, ch), 0)
    reveal_hiding(g, ch, 0)
    act_triple(
        g,
        act_msgs(
            "You focus ki and fling poison at $N! The poison burns into $s skin!",
            "$n focuses ki and flings poison at you! The poison burns into your skin!",
            "$n focuses ki and flings poison at $N! The poison burns into $s skin!",
            True,
        ),
        ch,
        None,
        vict,
    )
    if char_is_npc(vict):
        set_fighting(g, vict, ch)
    if char_is_mutant(vict) and (char_get_genome(vict, 0) == 7 or char_get_genome(vict, 1) == 7):
        act_triple(
            g,
            act_msgs(
                "However $N seems unaffected by the poison.",
                "Your natural immunity to poison prevents it from affecting you.",
                "However $N seems unaffected by the poison.",
                True,
            ),
            ch,
            None,
            vict,
        )
        return
    char_set_poisonby(vict, ch)
    if char_get_charge(vict) > 0:
        send_to_char(g, vict, "You lose your concentration and release your charged ki!\r\n")
        acmd("do_charge")(g, vict, "release", 0, 0)
    duration = cdiv(char_get_aff_abils_intel(ch), 20)
    assign_affect(g, vict, aff_flag.poison, SKILL_POISON, duration, 0, 0, 0, 0, 0, 0)


_FOCUSES: tuple[tuple[str, Callable[[GameWorld, char_data, str], None]], ...] = (
    ("tough", _buff(_TOUGH)),
    ("might", _buff(_MIGHT)),
    ("wither", _wither),
    ("enlighten", _buff(_ENLIGHTEN)),
    ("genius", _buff(_GENIUS)),
    ("flex", _buff(_FLEX)),
    ("bless", _buff(_BLESS)),
    ("curse", _buff(_CURSE)),
    ("yoikominminken", _yoikominminken),
    ("yoik", _yoikominminken),
    ("vigor", _vigor),
    ("cure", _cure),
    ("poison", _poison),
)


@ported("do_focus")
def do_focus(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    name, rest = take_arg(rest)

    if not arg:
        send_to_char(g, ch, "Yes but what do you want to focus?\r\n")
        return
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if char_aff_flagged(ch, aff_flag.curse):
        send_to_char(g, ch, "You are cursed and can't focus!\r\n")
        return
    focus = next((f for word, f in _FOCUSES if word == arg), None)
    if focus is None:
        send_to_char(g, ch, "What do you want to focus?\r\n")
        return
    focus(g, ch, name)
