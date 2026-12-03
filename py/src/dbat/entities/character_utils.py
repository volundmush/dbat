"""What is left of libs/dbat/src/entities/character_utils.cpp once the character's own logic became its methods
(dbat/entities/character/, PYTHON_PORT.md §8.8): helpers that aren't about one character, and the tables the methods
use."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

import math

from dbat.consts import (
    AdminFlag,
    AdminLevel,
    AffFlag,
    ConnectionState,
    MobFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    act_to,
    alignments,
)
from dbat.entities import Character, MobPrototype, Zone
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import room_of
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import (
    GameWorld,
)
from dbat.util.log import mud_log
from dbat.util.rng import axion_dice
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, zone_vnum
lazy from dbat.net.messages import act, act_target

__all__ = [
    "BREAKABLE_UNBREAKABLES",
    "CHARGE_NEEDED",
    "DEFAULT_ADMIN_FLAGS",
    "GRAV_NEEDS",
    "GRAV_THRESHOLDS",
    "HOSHIJIN_SKILLS",
    "LIMB_NAMES",
    "MAJIN_SKILLS",
    "MOON_TIMECHECK",
    "NPC_SKILLS",
    "PARTY_EXCOL",
    "PARTY_EXHAUST",
    "PARTY_PLCOL",
    "PHYSICAL_COSTS",
    "SENSEI_ROOMS",
    "SENSEI_START_ROOMS",
    "SPEEDNAR_STEPS",
    "align_name",
    "c_ratio",
    "clampHealth",
    "dec_share",
    "find_zone",
    "handle_speed",
    "inc_share",
    "min1",
    "mob_proto_of",
    "party_member",
    "planet_check",
    "roll_pursue",
    "room_planet_zenith",
    "send_to_imm",
]


def clampHealth(val: float) -> float:
    """val held to 0 to 1, NaN as 0 (utils.hpp)."""
    if val < 0.0:
        return 0.0
    if val > 1.0:
        return 1.0
    if val != val:
        return 0.0
    return val


def mob_proto_of(g: GameWorld, vnum: mob_vnum | None) -> MobPrototype | None:
    return g.mob_prototypes.find(vnum) if vnum is not None else None


# ---- power level, ki and stamina ----


# speednar()'s steps: the share of what ch can carry that they carry, down to the step at or below it
SPEEDNAR_STEPS = (0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.65, 0.60, 0.55, 0.50, 0.45, 0.40, 0.35, 0.30, 0.25, 0.20,
                   0.15, 0.10, 0.05, 0.01)  # fmt: skip


def room_planet_zenith(g: GameWorld, room: room_vnum | None) -> bool:
    """(room_utils.cpp) Whether room is on Zenith."""
    if room is None:
        return False
    v = room.value
    return 3400 <= v <= 3599 or 62900 <= v <= 62999 or v == 19600


def MOON_TIMECHECK(g: GameWorld) -> bool:
    """Whether the moon is up: from 21:00 on day 20 until 04:00 on day 22."""
    t = g.time_info
    if t.day == 20:
        return t.hours >= 21
    if t.day == 21:
        return t.hours < 4 or t.hours >= 21
    if t.day == 22:
        return t.hours < 4
    return False


# The admin flags each level gives on promotion to it, and takes away on demotion from it
DEFAULT_ADMIN_FLAGS: tuple[tuple[AdminFlag, ...], ...] = (
    (),  # mortal
    (AdminFlag.SEEINV, AdminFlag.SEESECRET, AdminFlag.FULLWHERE, AdminFlag.NOPOISON, AdminFlag.WALKANYWHERE,
     AdminFlag.NODAMAGE, AdminFlag.NOSTEAL),  # immortal
    (),  # builder
    (AdminFlag.ALLSHOPS, AdminFlag.TELLALL, AdminFlag.KNOWWEATHER, AdminFlag.MONEY, AdminFlag.EATANYTHING,
     AdminFlag.NOKEYS),  # god
    (),  # vice
    (AdminFlag.TRANSALL, AdminFlag.FORCEMASS, AdminFlag.ALLHOUSES),  # greater god
    (AdminFlag.SWITCHMORTAL, AdminFlag.INSTANTKILL, AdminFlag.CEDIT),  # implementor
)  # fmt: skip


def send_to_imm(g: GameWorld, text: str) -> None:
    """(broadcast.cpp) text to the immortals playing who log, and to the log."""
    if not text:
        return
    from dbat.net.output import write_to_output

    for _, i in g.descriptors.visit():
        c = i.character
        if i.connected != ConnectionState.PLAYING or c is None:
            continue
        if c.admlevel == AdminLevel.MORTAL or not has_flag(c, PrefFlag.LOG2) or has_flag(c, PlayerFlag.WRITING):
            continue
        write_to_output(g, i, "@g[ Log: ")
        write_to_output(g, i, text)
        write_to_output(g, i, " ]@n\n")
    mud_log("{}", text)


def min1(x: float) -> float:
    """MIN(1.0, x): x unless 1.0 is less (so NaN stays NaN)."""
    return 1.0 if x > 1.0 else x


def dec_share(current: float, amt: int, floor: int, most: int) -> float:
    """decCur*()'s new share of most: current less amt's share, not below floor's (MAX(): the second when equal),
    held to 0 to 1."""
    fl = 0.0
    if floor > 0:
        fl = 0.0 if most == 0 else float(floor) / float(most)
    new = current - (0.0 if most == 0 else float(abs(amt)) / float(most))
    if new != new:
        new = 0.0
    return clampHealth(fl if fl > new else new)


MAJIN_SKILLS = frozenset(
    (
        Skill.CONCENTRATION,
        Skill.KAIOKEN,
        Skill.SPOT,
        Skill.REGENERATE,
        Skill.INGEST,
        Skill.PUNCH,
        Skill.KICK,
        Skill.ELBOW,
        Skill.KNEE,
        Skill.ROUNDHOUSE,
        Skill.UPPERCUT,
        Skill.SLAM,
        Skill.HEELDROP,
        Skill.DAGGER,
        Skill.SWORD,
        Skill.CLUB,
        Skill.SPEAR,
        Skill.GUN,
        Skill.BRAWL,
        Skill.DUAL_WIELD,
        Skill.TAILWHIP,
        Skill.BASH,
        Skill.HEADBUTT,
        Skill.TWOHAND,
    )
)
HOSHIJIN_SKILLS = frozenset((Skill.PUNCH, Skill.KICK, Skill.KNEE, Skill.ELBOW, Skill.UPPERCUT, Skill.ROUNDHOUSE,
                              Skill.SLAM, Skill.HEELDROP, Skill.DAGGER, Skill.SWORD, Skill.CLUB, Skill.GUN, Skill.SPEAR,
                              Skill.BRAWL))  # fmt: skip


def align_name(alignment: int) -> str:
    """The alignment's name, by the band it falls in."""
    bands = (-800, -600, -300, -50, 51, 300, 600, 800)
    align = next((8 - i for i, top in enumerate(bands) if alignment < top), 0)
    return alignments[align]


# The unbreakable things can_kill() lets be hit all the same
BREAKABLE_UNBREAKABLES = (obj_vnum(87), obj_vnum(80), obj_vnum(81), obj_vnum(82), obj_vnum(83))


def planet_check(g: GameWorld, ch: Character | None, vict: Character | None) -> bool:
    """Whether ch and vict (not an immortal) are on the same planet."""

    if ch is None:
        mud_log("ERROR: planet_check called without ch!")
        return False
    if vict is None:
        mud_log("ERROR: planet_check called without vict!")
        return False
    if vict.admlevel >= AdminLevel.IMMORTAL:
        return False
    here, there = ch.in_room, vict.in_room
    for flag in (
        RoomFlag.EARTH,
        RoomFlag.FRIGID,
        RoomFlag.NAMEK,
        RoomFlag.VEGETA,
        RoomFlag.AETHER,
        RoomFlag.KONACK,
    ):
        if has_flag(room_of(g, here), flag) and has_flag(room_of(g, there), flag):
            return True
    if room_planet_zenith(g, here) and room_planet_zenith(g, there):
        return True
    return any(
        has_flag(room_of(g, here), flag) and has_flag(room_of(g, there), flag)
        for flag in (
            RoomFlag.KANASSA,
            RoomFlag.YARDRAT,
            RoomFlag.AL,
            RoomFlag.HELL,
            RoomFlag.ARLIA,
            RoomFlag.NEO,
            RoomFlag.CERRIA,
        )
    )


# A sensei's room, by class
SENSEI_ROOMS: dict[Sensei, int] = {Sensei.ROSHI: 1131, Sensei.KABITO: 12098, Sensei.NAIL: 11683, Sensei.BARDOCK: 2267, Sensei.KRANE: 13012,
                 Sensei.TAPION: 8233, Sensei.PICCOLO: 1662, Sensei.ANDSIX: 1714, Sensei.DABURA: 6487, Sensei.FRIEZA: 4283,
                 Sensei.GINYU: 4290, Sensei.JINTO: 3499, Sensei.KURZAK: 16100, Sensei.TSUNA: 15009}  # fmt: skip


def inc_share(current: float, amt: int, limit_max: bool, most: int) -> float:
    """incCur*()'s new share of most: current more amt's share, held to 1 if limit_max, and to 0 to 1."""
    new = current + (0.0 if most == 0 else float(abs(amt)) / float(most))
    if new != new:
        new = 0.0
    return clampHealth(min1(new) if limit_max else new)


# An NPC's skill at anything, by the first level bound it's within
NPC_SKILLS = ((10, 30, 50), (20, 45, 65), (30, 55, 70), (50, 65, 80), (70, 75, 90), (80, 85, 100), (90, 90, 100),
               (100, 95, 100), (110, 95, 105))  # fmt: skip


LIMB_NAMES = ("", "right arm", "left arm", "right leg", "left leg")


# Where a sensei's students start, by class
SENSEI_START_ROOMS: dict[Sensei, int] = {Sensei.ROSHI: 1130, Sensei.KABITO: 12098, Sensei.NAIL: 11683, Sensei.BARDOCK: 2268, Sensei.KRANE: 13009,
                       Sensei.TAPION: 8231, Sensei.PICCOLO: 1659, Sensei.ANDSIX: 1713, Sensei.DABURA: 6486,
                       Sensei.FRIEZA: 4282, Sensei.GINYU: 4289, Sensei.JINTO: 3499, Sensei.KURZAK: 16100,
                       Sensei.TSUNA: 15009}  # fmt: skip


def find_zone(g: GameWorld, vnum: zone_vnum) -> Zone | None:
    """(zones.cpp)"""
    return g.zones.find(vnum)


def roll_pursue(g: GameWorld, ch: Character | None, vict: Character | None) -> bool:
    from dbat.entities.relocate import char_to_room
    from dbat.systems.fight import stop_fighting

    perc = axion_dice(g, 0)

    if ch is None or vict is None:
        return False

    if not ch.is_npc():
        skill = ch.skill(Skill.PURSUIT)
    elif ch.is_npc() and not has_flag(ch, MobFlag.SENTINEL):
        skill = ch.total_level()
        if has_flag(room_of(g, vict.in_room), RoomFlag.NOMOB):
            skill = -1
    else:
        skill = -1

    if not vict.is_npc():
        if ch.is_npc() and vict.desc is None:
            skill = -1

    if skill > perc:
        inroom = ch.in_room
        act(g, "@C$n@R pursues after the fleeing @c$N@R!@n", True, ch, None, vict, act_target(act_to.notvict))
        ch.leave()
        char_to_room(g, ch, vict.in_room)
        act(g, "@GYou pursue right after @c$N@G!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@C$n@R pursues after you!@n", True, ch, None, vict, act_target(act_to.vict))
        act(g, "@C$n@R pursues after the fleeing @c$N@R!@n", True, ch, None, vict, act_target(act_to.notvict))

        if ch.follower_ids:
            for fol in ch.followers:
                if (
                    fol.in_room == inroom and fol.position >= Position.STANDING
                    and (not has_flag(ch, AffFlag.ZANZOKEN) or (has_flag(ch, AffFlag.GROUP) and has_flag(fol, AffFlag.GROUP)))
                ):  # fmt: skip
                    act(g, "You follow $N.", True, fol, None, ch, act_target(act_to.actor))
                    act(g, "$n follows after $N.", True, fol, None, ch, act_target(act_to.notvict))
                    act(g, "$n follows after you.", True, fol, None, ch, act_target(act_to.vict))
                    fol.leave()
                    char_to_room(g, fol, ch.in_room)
        set_flag(vict, AffFlag.PURSUIT, False)
        return True
    ch.send("@RYou fail to pursue after them!@n\r\n")
    if ch.fighting is not None:
        stop_fighting(g, ch)
    if vict.fighting is not None:
        stop_fighting(g, vict)
    return False


# The PL a player needs to bear each gravity, as uint16_t (quirk: the C++ truncates the table's thresholds to 16 bits;
# a gravity not in the table needs 0)
GRAV_THRESHOLDS = {
    10: 5000, 20: 20000, 30: 50000, 40: 100000, 50: 200000, 100: 400000, 200: 1000000, 300: 5000000, 400: 8000000,
    500: 15000000, 1000: 25000000, 5000: 100000000, 10000: 200000000,
}  # fmt: skip


CHARGE_NEEDED = (49, 44, 39, 34, 29, 24, 19, 14, 9, 4)


def handle_speed(g: GameWorld, ch: Character | None, vict: Character | None) -> int:
    if ch is None or vict is None:  # Ruh roh
        return 0

    mine, theirs = ch.speed(), vict.speed()
    if mine > theirs * 4:
        return 15
    if mine > theirs * 2:
        return 10
    if mine > theirs:
        return 5
    if mine * 4 < theirs:
        return -15
    if mine * 2 < theirs:
        return -10
    if mine < theirs:
        return -5
    return 0


# What each strike costs in stamina, as a 1/this share of the max PL
PHYSICAL_COSTS = {
    Skill.PUNCH: 500, Skill.KICK: 350, Skill.ELBOW: 400, Skill.KNEE: 300, Skill.UPPERCUT: 200, Skill.ROUNDHOUSE: 150,
    Skill.HEELDROP: 80, Skill.SLAM: 90,
}  # fmt: skip


# The PL a fighter needs to move in each gravity (a bardock or an npc in 10 needs none)
GRAV_NEEDS = {
    10: 5000, 20: 20000, 30: 50000, 40: 100000, 50: 200000, 100: 400000, 200: 1000000, 300: 5000000, 400: 8000000,
    500: 15000000, 1000: 25000000, 5000: 100000000, 10000: 200000000,
}  # fmt: skip


PARTY_PLCOL = ("@r", "@y", "@Y", "@G", "")
PARTY_EXHAUST = ("Exhausted", "Strained", "Very Tired", "Tired", "Kinda Tired", "Very Winded", "Winded", "Energetic",
                  "?????????")  # fmt: skip
PARTY_EXCOL = ("@r", "@R", "@R", "@M", "@M", "@M", "@G", "@g", "@w")


def party_member(g: GameWorld, member: Character) -> tuple[int, int, int, int]:
    """A party member's health for report_party_health(): (PL percent, its colour, charge percent, stamina's place)."""
    plperc = member.current_power_level() * 100 // member.effective_maximum_power_level()
    kiperc = member.charge * 100 // member.maximum_ki()
    plc = 3 if plperc >= 80 else 2 if plperc >= 50 else 1 if plperc >= 30 else 0
    st = member.current_stamina()
    most = member.maximum_stamina()
    if st >= most:
        stam = 7
    elif st >= most * 0.9:
        stam = 6
    elif st >= most * 0.8:
        stam = 5
    elif st >= most * 0.7:
        stam = 4
    elif st >= most * 0.5:
        stam = 3
    elif st >= most * 0.4:
        stam = 2
    elif st >= most * 0.2:
        stam = 1
    else:
        stam = 0
    return plperc, plc, kiperc, stam


def c_ratio(a: int, b: int) -> float:
    """a / b in doubles, as C divides them: by zero, infinity or NaN rather than an error."""
    if b == 0:
        return math.nan if a == 0 else math.copysign(math.inf, a)
    return a / b
