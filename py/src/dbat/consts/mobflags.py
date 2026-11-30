"""Generated from dbat/consts/mobflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = ["MobFlag", "action_bits"]

action_bits: Final = name_table(
    (
        "SPEC",
        "SENTINEL",
        "NOSCAVENGER",
        "ISNPC",
        "AWARE",
        "AGGR",
        "STAY-ZONE",
        "WIMPY",
        "AGGR_EVIL",
        "AGGR_GOOD",
        "AGGR_NEUTRAL",
        "MEMORY",
        "HELPER",
        "NO_CHARM",
        "NO_SUMMN",
        "NO_SLEEP",
        "AUTOBALANCE",
        "NO_BLIND",
        "NO_KILL",
        "DEAD",
        "MOUNTABLE",
        "Right Arm",
        "Left Arm",
        "Right Leg",
        "Left Leg",
        "Head",
        "JUST_DESC",
        "HUSK",
        "SPAR",
        "DUMMY",
        "ABSORB",
        "REPAIR",
        "NOPOISON",
        "KNOWKAIO",
        "POWERINGUP",
    )
)


class MobFlag(GameFlag):
    """dbat/consts/mobflags.hpp"""

    SPEC = 0, "SPEC", "Mob has a callable spec-proc"
    SENTINEL = 1, "SENTINEL", "Mob should not move"
    NOSCAVENGER = 2, "NOSCAVENGER", "Mob won't pick up items from rooms"
    ISNPC = 3, "ISNPC", "(R) Automatically set on all Mobs"
    AWARE = 4, "AWARE", "Mob can't be backstabbed"
    AGGRESSIVE = 5, "AGGR", "Mob auto-attacks everybody nearby"
    STAY_ZONE = 6, "STAY-ZONE", "Mob shouldn't wander out of zone"
    WIMPY = 7, "WIMPY", "Mob flees if severely injured"
    AGGR_EVIL = 8, "AGGR_EVIL", "Auto-attack any evil PC's"
    AGGR_GOOD = 9, "AGGR_GOOD", "Auto-attack any good PC's"
    AGGR_NEUTRAL = 10, "AGGR_NEUTRAL", "Auto-attack any neutral PC's"
    MEMORY = 11, "MEMORY", "remember attackers if attacked"
    HELPER = 12, "HELPER", "attack PCs fighting other NPCs"
    NOCHARM = 13, "NO_CHARM", "Mob can't be charmed"
    NOSUMMON = 14, "NO_SUMMN", "Mob can't be summoned"
    NOSLEEP = 15, "NO_SLEEP", "Mob can't be slept"
    AUTOBALANCE = 16, "AUTOBALANCE", "Mob stats autobalance"
    NOBLIND = 17, "NO_BLIND", "Mob can't be blinded"
    NOKILL = 18, "NO_KILL", "Mob can't be killed"
    NOTDEADYET = 19, "DEAD", "(R) Mob being extracted."
    MOUNTABLE = 20, "MOUNTABLE", "Mob is mountable."
    RARM = 21, "Right Arm", "Player has a right arm"
    LARM = 22, "Left Arm", "Player has a left arm"
    RLEG = 23, "Right Leg", "Player has a right leg"
    LLEG = 24, "Left Leg", "Player has a left leg"
    HEAD = 25, "Head", "Player has a head"
    JUSTDESC = 26, "JUST_DESC", "Mob doesn't use auto desc"
    HUSK = 27, "HUSK", "Is an extracted Husk"
    SPAR = 28, "SPAR", "This is mob sparring"
    DUMMY = 29, "DUMMY", "This mob will not fight back"
    ABSORB = 30, "ABSORB", "Absorb type android"
    REPAIR = 31, "REPAIR", "Repair type android"
    NOPOISON = 32, "NOPOISON", "No poison"
    KNOWKAIO = 33, "KNOWKAIO", "Knows kaioken"
    POWERUP = 34, "POWERINGUP", "Is powering up"
