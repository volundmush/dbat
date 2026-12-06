"""The prompt, as libs/dbat/src/net/prompt.cpp: the text editor's, or a player's, made of parts (each its text, or ""),
or a switched immortal's mob's name."""

from __future__ import annotations

from dbat.combat.kinds import AttackKind
from dbat.consts import (
    MAX_PROMPT_LENGTH,
    AdminLevel,
    AffFlag,
    Condition,
    ConnectionState,
    PlayerFlag,
    Position,
    PrefFlag,
)
from dbat.entities.flags import has_flag
from dbat.races import Race
from dbat.systems.class_ import level_exp
from dbat.systems.mail import has_mail
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.stringutils import CAP, add_commas
lazy from dbat.entities import Character
lazy from dbat.net.session import GameSession
lazy from dbat.structs import GameWorld

__all__ = ["make_prompt"]

_COMBOS = {
    AttackKind.BASH: "Bash",
    AttackKind.HEADBUTT: "Headbutt",
    AttackKind.TAILWHIP: "Tailwhip",
    AttackKind.PUNCH: "Punch",
    AttackKind.KICK: "Kick",
    AttackKind.ELBOW: "Elbow",
    AttackKind.KNEE: "Knee",
    AttackKind.ROUNDHOUSE: "Roundhouse",
    AttackKind.UPPERCUT: "Uppercut",
    AttackKind.SLAM: "Slam",
    AttackKind.HEELDROP: "Heeldrop",
}

# the charge's bar by the least share of the maximum ki it shows (below the last: an empty bar)
_CHARGE_BARS = (
    (0.95, "@G=========-"),
    (0.9, "@G=========@g-"),
    (0.85, "@G========-@g-"),
    (0.80, "@G========@g--"),
    (0.75, "@G=======-@g--"),
    (0.70, "@G=======@g---"),
    (0.65, "@G======-@g---"),
    (0.60, "@G======@g----"),
    (0.55, "@G=====-@g----"),
    (0.50, "@G=====@g-----"),
    (0.45, "@G====-@g-----"),
    (0.40, "@G====@g------"),
    (0.35, "@G===-@g------"),
    (0.30, "@G===@g-------"),
    (0.25, "@G==-@g-------"),
    (0.20, "@G==@g--------"),
    (0.15, "@G=-@g--------"),
    (0.10, "@G=@g---------"),
    (0.05, "@G-@g---------"),
)

# the barrier's, the same way (below the last: "--Low-")
_BARRIER_BARS = (
    (0.75, "@C==MAX=="),
    (0.70, "@C======="),
    (0.65, "@C======-"),
    (0.60, "@C======@c-"),
    (0.55, "@C=====-@c-"),
    (0.50, "@C=====@c--"),
    (0.45, "@C====-@c--"),
    (0.40, "@C====@c---"),
    (0.35, "@C===-@c---"),
    (0.30, "@C===@c----"),
    (0.25, "@C==-@c----"),
    (0.20, "@C==@c-----"),
    (0.15, "@C=-@c-----"),
    (0.10, "@C=@c------"),
    (0.05, "@C-@c------"),
)

# hunger and thirst by the least condition that shows each word (below 0: N/A)
_HUNGER = (
    (48, "Full"),
    (40, "Almost Full"),
    (30, "Need Snack"),
    (20, "Hungry"),
    (15, "Very Hungry"),
    (10, "Almost Starving"),
    (5, "Near Starving"),
    (0, "Starving"),
)
_THIRST = (
    (48, "Quenched"),
    (40, "Need Sip"),
    (30, "Need Drink"),
    (20, "Thirsty"),
    (15, "Very Thirsty"),
    (10, "Almost Dehydrated"),
    (5, "Near Dehydration"),
    (0, "Dehydrated"),
)


def make_prompt(d: GameSession) -> str:
    """The prompt for d: the editor's, or a player's (what they asked to see), or a switched immortal's mob's name.
    Truncated at MAX_PROMPT_LENGTH - 1 characters, at the end (the room flush_output() keeps for it)."""
    if d.text_editor is not None:
        prompt = _editor_prompt(d, nn(d.character))
    elif d.state == ConnectionState.PLAYING and not nn(d.character).is_npc():
        prompt = _player_prompt(d, nn(d.character))
    elif d.state == ConnectionState.PLAYING:
        prompt = str_format("{}>\n", CAP(nn(d.character).display_name()))
    else:
        prompt = ""
    return prompt[: MAX_PROMPT_LENGTH - 1]


def _editor_prompt(d: GameSession, ch: Character) -> str:
    if d.state == ConnectionState.EXDESC:
        return "Enter Description(/h for editor help)> "
    if has_flag(ch, PlayerFlag.MAILING):
        return "Enter Mail Message(/h for editor help)> "
    if has_flag(ch, PlayerFlag.WRITING):
        return "Enter Message(/h for editor help)> "
    return "Enter Message> "


def _player_prompt(d: GameSession, ch: Character) -> str:
    """Their invisibility level, then the automatic prompt for a player of level 500 or more who asked for it, or
    else the parts they asked to see, a line each, then the vitals and the rest on one line."""
    g = d.world
    parts = [str_format("i{:d} ", ch.invis_level) if ch.invis_level else ""]
    if has_flag(ch, PrefFlag.DISPAUTO) and ch.total_level() >= 500:
        parts.append(_auto_vitals(ch))
    else:
        parts += [
            "@w",
            _status_line(g, d, ch),
            _seat_lines(ch),
            _charge_line(ch),
            "@D(@rF@RI@YR@rE@RS@YH@rI@RE@YL@rD@D)@n\n" if has_flag(ch, AffFlag.FIRESHIELD) else "",
            _barrier_line(ch) if has_flag(ch, AffFlag.SANCTUARY) else "",
            _power_level(ch),
            _ki(ch),
            _stamina(ch),
            _extras(g, ch),
            "\n",
        ]
    prompt = "".join(parts)
    return prompt + ">\n" if len(prompt) < 5 else prompt


def _auto_vitals(ch: Character) -> str:
    """The automatic prompt: each of PL, stamina and ki below a quarter of its maximum."""
    text = ""
    if ch.current_power_level() * 4 < ch.effective_maximum_power_level():
        text += str_format("PL: {:d} ", ch.current_power_level())
    if ch.current_stamina() * 4 < ch.maximum_stamina():
        text += str_format("STA: {:d} ", ch.current_stamina())
    # quirk: ki() is always 0 and max_ki a bonus (normally 0), not the maximum, so this never shows (Q21)
    if ch.ki() * 4 < ch.max_ki:
        text += str_format("KI: {:d} ", ch.ki())
    return text


def _status_line(g: GameWorld, d: GameSession, ch: Character) -> str:
    """What they are doing or is being done to them (self-destructing, fury, mail, kaioken, a song, snooping,
    dragging, flying, a combo...), on one line, or nothing."""
    decorated = not has_flag(ch, PrefFlag.NODEC)
    immortal = ch.admlevel >= AdminLevel.IMMORTAL
    mail = has_mail(g, ch.idnum) and not has_flag(ch, PrefFlag.NMWARN)
    parts: list[str] = []
    if has_flag(ch, PlayerFlag.SELFD):
        parts.append(str_format("@D[@RSELF-D@r: @w{}@D]@n", "READY" if has_flag(ch, PlayerFlag.SELFD2) else "PREP"))
    if ch.race is Race.HALFBREED and has_flag(ch, PrefFlag.FURY):
        if has_flag(ch, PlayerFlag.FURY):
            parts.append("@D[@mFury@W: @rENGAGED@D]@w")
        else:
            parts.append(str_format("@D[@mFury@W: @r{:d}@D]@w", ch.fury))
    if mail and immortal:
        parts.append("CHECK MAIL - ")
    if ch.kaioken > 0 and immortal:
        parts.append(str_format("KAIOKEN X{:d} - ", ch.kaioken))
    if ch.song is not None:
        parts.append(str_format("{} - ", ch.song.label))
    if ch.kaioken > 0 and not immortal:
        parts.append(str_format("KAIOKEN X{:d} - ", ch.kaioken))
    if mail and not immortal:
        parts.append("CHECK MAIL - ")
    if d.snooping is not None and d.snooping.character is not None:
        parts.append(str_format("Snooping: ({}) - ", d.snooping.character.display_name()))
    if ch.drag is not None:
        parts.append(str_format("Dragging: ({}) - ", ch.drag.display_name()))
    if has_flag(ch, PrefFlag.BUILDWALK):
        parts.append("BUILDWALKING - ")
    if has_flag(ch, AffFlag.FLYING) and decorated:
        parts.append("FLYING - ")
    if has_flag(ch, AffFlag.HIDE) and decorated:
        parts.append("HIDING - ")
    if has_flag(ch, PlayerFlag.SPAR) and decorated:
        parts.append("SPARRING - ")
    if has_flag(ch, PlayerFlag.NOSHOUT):
        parts.append("MUTED - ")
    combo = _COMBOS.get(ch.combo) if ch.combo is not None else None
    if combo is not None:
        parts.append(str_format("Combo ({}) - ", combo))
    if has_flag(ch, PrefFlag.AFK) and decorated:
        parts.append("AFK - ")
    if has_flag(ch, PlayerFlag.FISHING) and decorated:
        parts.append("FISHING -")  # quirk: no space after it, as the others have (Q22)
    return "".join(parts) + "@n\n" if parts else ""


def _seat_lines(ch: Character) -> str:
    """What they sit, rest or sleep on, and the best position, a line each."""
    if has_flag(ch, PrefFlag.NODEC):
        return ""
    text = ""
    if ch.sits is not None:
        if has_flag(ch, PlayerFlag.HEALT):
            text += "@c<@CFloating inside a healing tank@c>@n\r\n"
        seat = {Position.SITTING: "Sitting", Position.RESTING: "Resting", Position.SLEEPING: "Sleeping"}
        if ch.position in seat:
            text += str_format("{} on: {}\r\n", seat[ch.position], ch.sits.short_description)
    if has_flag(ch, AffFlag.POSITION):
        text += "(Best Position)\r\n"
    return text


def _charge_line(ch: Character) -> str:
    """The ki being charged: a bar, a percentage (DISPERC), or a sentence (NODEC). A charge below 1% of the maximum
    is let go."""
    if float(ch.charge) < ch.maximum_ki() * 0.01 and ch.charge > 0:
        ch.charge = 0
    charge = ch.charge
    if charge <= 0:
        return ""
    if has_flag(ch, PrefFlag.NODEC):
        return str_format("Ki is charged to {:d} percent.\n", charge * 100 // ch.maximum_ki())
    if has_flag(ch, PrefFlag.DISPERC):
        return str_format("@D[@BCharge@Y: @C{:d}{}@D]@n\n", charge * 100 // ch.maximum_ki(), "%")
    if charge >= ch.maximum_ki():
        bar = "@G==@D<@RMAX@D>@G==="
    else:
        bar = next((bar for least, bar in _CHARGE_BARS if float(charge) >= ch.maximum_ki() * least), "@g----------")
    return str_format("@CCharge @D[{}@D]@n\n", bar)


def _barrier_line(ch: Character) -> str:
    """The barrier (sanctuary): a bar, a percentage (DISPERC), or a sentence (NODEC); the last two only while it has
    some charge."""
    barrier = ch.barrier
    if has_flag(ch, PrefFlag.NODEC):
        if barrier <= 0:
            return ""
        return str_format("A barrier charged to {:d} percent surrounds you.@n\n", barrier * 100 // ch.maximum_ki())
    if has_flag(ch, PrefFlag.DISPERC):
        if barrier <= 0:
            return ""
        return str_format("@D[@GBarrier@Y: @B{:d}{}@D]@n\n", barrier * 100 // ch.maximum_ki(), "%")
    bar = next((bar for least, bar in _BARRIER_BARS if float(barrier) >= ch.maximum_ki() * least), "@C--Low-")
    return str_format("@BBarrier @D[{}@D]@n\n", bar)


def _percent_colour(perc: float, over: str) -> str:
    """A percentage's colour code: over above 100%, then cyan, bright yellow, yellow, and red below 20%."""
    if perc > 100:
        return over
    if perc >= 70:
        return "c"
    if perc >= 51:
        return "Y"
    if perc >= 20:
        return "y"
    return "r"


def _amount_colour(current: int, maximum: int) -> str:
    """An amount's colour code: cyan above half the maximum, yellow above a tenth, else red."""
    if current > maximum // 2:
        return "c"
    if current > maximum // 10:
        return "y"
    return "r"


def _power_level(ch: Character) -> str:
    """Their PL (DISPHP), or its percentage of the maximum in their form (DISPERC)."""
    if not has_flag(ch, PrefFlag.DISPHP):
        return ""
    if has_flag(ch, PrefFlag.DISPERC):
        perc = (float(ch.current_health()) / float(ch.maximum_power_level_in_form())) * 100
        return str_format("@D[@RPL@n@Y: @{}{:d}{}@D]@n", _percent_colour(perc, "g"), int(perc), "@w%")
    col = "n"
    if ch.maximum_power_level() > ch.maximum_power_level_in_form():
        col = "g"
    elif ch.is_weighted_power_level():
        col = "m"
    elif ch.current_health_percent() > 0.5:
        col = "c"
    elif ch.current_health_percent() > 0.1:
        col = "y"
    elif ch.current_health_percent() <= 0.1:
        col = "r"
    return str_format("@D[@RPL@n@Y: @{}{}@D]@n", col, add_commas(ch.current_power_level()))


def _gauge(label: str, current: int, maximum: int, percent: bool) -> str:
    """Ki's or stamina's part: the amount, or (percent) its percentage of the maximum."""
    if not percent:
        return str_format("@D[{}@Y: @{}{}@D]@n", label, _amount_colour(current, maximum), add_commas(current))
    perc = max(current, 1) * 100 // max(maximum, 1)
    return str_format("@D[{}@n@Y: @{}{:d}{}@D]@n", label, _percent_colour(perc, "G"), perc, "@w%")


def _ki(ch: Character) -> str:
    if not has_flag(ch, PrefFlag.DISPKI):
        return ""
    return _gauge("@CKI", ch.current_ki(), ch.maximum_ki(), has_flag(ch, PrefFlag.DISPERC))


def _stamina(ch: Character) -> str:
    if not has_flag(ch, PrefFlag.DISPMOVE):
        return ""
    return _gauge("@GSTA", ch.current_stamina(), ch.maximum_stamina(), has_flag(ch, PrefFlag.DISPERC))


def _extras(g: GameWorld, ch: Character) -> str:
    """The rest they asked to see: experience to the next level, the time, zenni, practice sessions, hunger and
    thirst (on a line of their own), and the group's health (on another)."""
    text = ""
    if has_flag(ch, PrefFlag.DISPTNL) and ch.total_level() < 100:
        text += str_format("@D[@yTNL@Y: @W{}@D]@n", add_commas(level_exp(ch, ch.total_level() + 1) - ch.exp))
    if has_flag(ch, PrefFlag.DISTIME):
        hours = g.time_info.hours
        text += str_format("@D[@W{:>2d} {}@D]@n", 12 if hours % 12 == 0 else hours % 12, "PM" if hours >= 12 else "AM")
    if has_flag(ch, PrefFlag.DISGOLD):
        text += str_format("@D[@YZen@y: @W{}@D]@n", add_commas(ch.gold))
    if has_flag(ch, PrefFlag.DISPRAC):
        text += str_format("@D[@mPS@y: @W{}@D]@n", add_commas(ch.practice_points))
    if has_flag(ch, PrefFlag.DISHUTH):
        hunger = _word(ch.condition(Condition.HUNGER), _HUNGER)
        thirst = _word(ch.condition(Condition.THIRST), _THIRST)
        text += str_format("\n@D[@mHung@y: @W{}@D]@n@D[@mThir@y: @W{}@D]@n", hunger, thirst)
    if ch.has_group() and not has_flag(ch, PrefFlag.GHEALTH):
        text += str_format("\n{}", ch.party_health_report())
    return text


def _word(value: int, words: tuple[tuple[int, str], ...]) -> str:
    return next((word for least, word in words if value >= least), "N/A")
