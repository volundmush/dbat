"""Combos: a run of strikes, each the one asked for."""

from __future__ import annotations

import math

from dbat.combat.kinds import AttackKind
from dbat.entities import Character
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.util.rng import rand_number

__all__ = ["combo_damage", "handle_combo", "physical_mastery"]

_PHYSICAL_SKILLS = (
    Skill.PUNCH, Skill.KICK, Skill.KNEE, Skill.ELBOW, Skill.ROUNDHOUSE, Skill.SLAM, Skill.UPPERCUT, Skill.TAILWHIP,
    Skill.BASH, Skill.HEADBUTT, Skill.HEELDROP,
)  # fmt: skip


def _count_physical(ch: Character) -> int:
    return sum(1 for skill in _PHYSICAL_SKILLS if ch.skill(skill) >= 1)


def physical_mastery(ch: Character) -> int:
    count = 22 + sum(1 for skill in _PHYSICAL_SKILLS if ch.skill(skill) >= 100)

    if count == 26:
        count += 1
    elif count >= 27:
        count += 2

    return count


def combo_damage(ch: Character, damage: int, finishes: bool) -> int:
    bonus = 0

    if not finishes:
        hits = ch.combhits

        if hits >= 30:
            bonus = int(bonus + damage * (hits * 0.15))
            bonus += damage * 12
        elif hits >= 20:
            bonus = int(damage * (hits * 0.1))
            bonus += damage * 10
        elif hits >= 10:
            bonus = int(damage * (hits * 0.1))
            bonus += damage * 5
        elif hits >= 6:
            bonus = int(damage * (hits * 0.1))
            bonus = int(bonus + damage * 1.5)
        elif hits >= 2:
            bonus = int(damage * (hits * 0.05))
            bonus = int(bonus + damage * 0.2)
    else:
        bonus = damage * 15

    return bonus


def handle_combo(g: GameWorld, ch: Character, vict: Character) -> int:
    success = False
    passed = False
    if ch.is_npc():
        return 0
    last = ch.last_blow
    if last is not None and last.physical:
        passed = True
    else:
        if ch.combo is not None:
            ch.send("@RYou have cut your combo short with the wrong attack!@n\r\n")
        ch.combo = None
        ch.combhits = 0
        passed = False
    if not passed:
        return 0
    if _count_physical(ch) < 3:
        return 0
    chance = 0
    chspeed = int(ch.speed())
    victspeed = int(vict.speed())
    # a victim with no speed at all: the attacker is infinitely faster
    speedPercentage = chspeed / victspeed * 100.0 if victspeed != 0 else math.inf
    if speedPercentage < 1:
        chance = 1
    elif speedPercentage > 100:
        chance = 100
    else:
        chance = int(speedPercentage)
    chance = 100 - chance
    if chance < 1:
        chance = 1
    chance += 25
    if last is AttackKind.PUNCH or last is AttackKind.KICK:
        chance -= 10
    if last is AttackKind.ELBOW or last is AttackKind.KNEE:
        chance -= 5
    if ch.combo is None and rand_number(g, 1, 100) > chance:
        while not success:
            _sw30 = rand_number(g, 1, 24)
            if _sw30 in (1, 2, 3, 4, 5):
                if ch.skill(Skill.PUNCH) > 0:
                    ch.send("@GYou have a chance for a COMBO! Try a@R punch @Gnext!@n\r\n")
                    ch.combo = AttackKind.PUNCH
                    success = True
            elif _sw30 in (6, 7, 8, 9, 10):
                if ch.skill(Skill.KICK) > 0:
                    ch.send("@GYou have a chance for a COMBO! Try a@R kick @Gnext!@n\r\n")
                    ch.combo = AttackKind.KICK
                    success = True
            elif _sw30 in (11, 12, 13, 14):
                if ch.skill(Skill.ELBOW) > 0:
                    ch.send("@GYou have a chance for a COMBO! Try an@R elbow @Gnext!@n\r\n")
                    ch.combo = AttackKind.ELBOW
                    success = True
            elif _sw30 in (15, 16, 17):
                if ch.skill(Skill.KNEE) > 0:
                    ch.send("@GYou have a chance for a COMBO! Try a@R knee @Gnext!@n\r\n")
                    ch.combo = AttackKind.KNEE
                    success = True
            elif _sw30 in (18, 19):
                if ch.skill(Skill.ROUNDHOUSE) > 0:
                    ch.send("@GYou have a chance for a COMBO! Try a@R roundhouse @Gnext!@n\r\n")
                    ch.combo = AttackKind.ROUNDHOUSE
                    success = True
            elif _sw30 in (20, 21):
                if ch.skill(Skill.UPPERCUT) > 0:
                    ch.send("@GYou have a chance for a COMBO! Try an@R uppercut @Gnext!@n\r\n")
                    ch.combo = AttackKind.UPPERCUT
                    success = True
            elif _sw30 == 22:
                if ch.skill(Skill.HEELDROP) > 0:
                    ch.send("@GYou have a chance for a COMBO! Try a@R heeldrop @Gnext!@n\r\n")
                    ch.combo = AttackKind.HEELDROP
                    success = True
            elif _sw30 == 24 and ch.skill(Skill.SLAM) > 0:
                ch.send("@GYou have a chance for a COMBO! Try a@R slam @Gnext!@n\r\n")
                ch.combo = AttackKind.SLAM
                success = True
        return 0
    if last is ch.combo and ch.combhits < physical_mastery(ch):
        ch.combhits = ch.combhits + (1)
        while not success:
            if ch.combhits >= 20:
                _sw31 = rand_number(g, 1, 34)
                if _sw31 in (1, 2, 3, 4, 5, 6, 7, 8):
                    if ch.skill(Skill.ELBOW) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R elbow@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.ELBOW
                        success = True
                elif _sw31 in (9, 10, 11, 12, 13, 14, 15, 16):
                    if ch.skill(Skill.KNEE) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rknee@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.KNEE
                        success = True
                elif _sw31 in (17, 18, 19, 20, 21):
                    if ch.skill(Skill.UPPERCUT) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R uppercut@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.UPPERCUT
                        success = True
                elif _sw31 in (22, 23, 24, 25, 26):
                    if ch.skill(Skill.ROUNDHOUSE) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rroundhouse@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.ROUNDHOUSE
                        success = True
                elif _sw31 in (27, 28, 29) or _sw31 in (30, 31, 32, 33, 34):
                    if ch.skill(Skill.BASH) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.BASH
                        success = True
                    elif ch.skill(Skill.TAILWHIP) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.TAILWHIP
                        success = True
                    elif ch.skill(Skill.HEADBUTT) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEADBUTT
                        success = True
                    elif ch.skill(Skill.HEELDROP) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheeldrop@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEELDROP
                        success = True
                    elif ch.skill(Skill.SLAM) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rslam@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.SLAM
                        success = True
            elif ch.combhits >= 15:
                _sw32 = rand_number(g, 1, 36)
                if _sw32 in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10):
                    if ch.skill(Skill.ELBOW) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R elbow@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.ELBOW
                        success = True
                elif _sw32 in (11, 12, 13, 14, 15, 16, 17, 18, 19, 20):
                    if ch.skill(Skill.KNEE) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rknee@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.KNEE
                        success = True
                elif _sw32 in (21, 22, 23):
                    if ch.skill(Skill.PUNCH) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rpunch@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.PUNCH
                        success = True
                elif _sw32 in (25, 26, 27):
                    if ch.skill(Skill.KICK) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rkick@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.KICK
                        success = True
                elif _sw32 in (29, 30):
                    if ch.skill(Skill.UPPERCUT) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R uppercut@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.UPPERCUT
                        success = True
                elif _sw32 in (31, 32, 33, 34):
                    if ch.skill(Skill.ROUNDHOUSE) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rroundhouse@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.ROUNDHOUSE
                        success = True
                elif _sw32 == 35:
                    if ch.skill(Skill.BASH) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.BASH
                        success = True
                    elif ch.skill(Skill.TAILWHIP) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.TAILWHIP
                        success = True
                    elif ch.skill(Skill.HEADBUTT) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEADBUTT
                        success = True
                    elif ch.skill(Skill.SLAM) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rslam@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.SLAM
                        success = True
                elif _sw32 == 36:
                    if ch.skill(Skill.BASH) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.BASH
                        success = True
                    elif ch.skill(Skill.TAILWHIP) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.TAILWHIP
                        success = True
                    elif ch.skill(Skill.HEADBUTT) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEADBUTT
                        success = True
                    elif ch.skill(Skill.HEELDROP) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheeldrop@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEELDROP
                        success = True
            elif ch.combhits >= 10:
                _sw33 = rand_number(g, 1, 34)
                if _sw33 in (1, 2, 3, 4, 5):
                    if ch.skill(Skill.ELBOW) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R elbow@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.ELBOW
                        success = True
                elif _sw33 in (6, 7, 8, 9, 10):
                    if ch.skill(Skill.KNEE) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rknee@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.KNEE
                        success = True
                elif _sw33 in (11, 12, 13, 14, 15, 16, 17, 18):
                    if ch.skill(Skill.PUNCH) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rpunch@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.PUNCH
                        success = True
                elif _sw33 in (19, 20, 21, 22, 23, 24, 25, 26):
                    if ch.skill(Skill.KICK) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rkick@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.KICK
                        success = True
                elif _sw33 in (27, 28, 29):
                    if ch.skill(Skill.UPPERCUT) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R uppercut@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.UPPERCUT
                        success = True
                elif _sw33 in (30, 31):
                    if ch.skill(Skill.ROUNDHOUSE) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rroundhouse@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.ROUNDHOUSE
                        success = True
                elif _sw33 in (32, 33):
                    if ch.skill(Skill.BASH) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.BASH
                        success = True
                    elif ch.skill(Skill.TAILWHIP) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.TAILWHIP
                        success = True
                    elif ch.skill(Skill.HEADBUTT) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEADBUTT
                        success = True
                    elif ch.skill(Skill.SLAM) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rslam@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.SLAM
                        success = True
                elif _sw33 == 34:
                    if ch.skill(Skill.BASH) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.BASH
                        success = True
                    elif ch.skill(Skill.TAILWHIP) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.TAILWHIP
                        success = True
                    elif ch.skill(Skill.HEADBUTT) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEADBUTT
                        success = True
                    elif ch.skill(Skill.HEELDROP) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheeldrop@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEELDROP
                        success = True
            elif ch.combhits >= 5:
                _sw34 = rand_number(g, 1, 30)
                if _sw34 in (1, 2, 3, 4):
                    if ch.skill(Skill.ELBOW) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R elbow@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.ELBOW
                        success = True
                elif _sw34 in (5, 6, 7, 8):
                    if ch.skill(Skill.KNEE) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rknee@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.KNEE
                        success = True
                elif _sw34 in (9, 10, 11, 12, 13, 14, 15, 16, 17, 18):
                    if ch.skill(Skill.PUNCH) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rpunch@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.PUNCH
                        success = True
                elif _sw34 in (19, 20, 21, 22):
                    if ch.skill(Skill.TAILWHIP) > 0 and rand_number(g, 1, 3) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.TAILWHIP
                        success = True
                elif _sw34 == 23:
                    if ch.skill(Skill.BASH) > 0 and rand_number(g, 1, 3) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.BASH
                        success = True
                elif _sw34 in (24, 25):
                    if ch.skill(Skill.HEADBUTT) > 0 and rand_number(g, 1, 3) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEADBUTT
                        success = True
                elif _sw34 == 26:
                    if ch.skill(Skill.HEELDROP) > 0 and rand_number(g, 1, 3) == 3:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheeldrop@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEELDROP
                        success = True
                elif _sw34 == 27:
                    if ch.skill(Skill.SLAM) > 0 and rand_number(g, 1, 3) == 3:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rslam@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.SLAM
                        success = True
                elif _sw34 == 28:
                    if ch.skill(Skill.KICK) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rkick@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.KICK
                        success = True
                elif _sw34 == 29:
                    if ch.skill(Skill.UPPERCUT) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R uppercut@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.UPPERCUT
                        success = True
                elif _sw34 == 30 and ch.skill(Skill.ROUNDHOUSE) > 0:
                    ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rroundhouse@G!@n\r\n", ch.combhits)
                    ch.combo = AttackKind.ROUNDHOUSE
                    success = True
            else:
                _sw35 = rand_number(g, 1, 30)
                if _sw35 in (1, 2, 3):
                    if ch.skill(Skill.ELBOW) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R elbow@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.ELBOW
                        success = True
                elif _sw35 in (4, 5, 6):
                    if ch.skill(Skill.KNEE) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rknee@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.KNEE
                        success = True
                elif _sw35 in (7, 8, 9, 10):
                    if ch.skill(Skill.UPPERCUT) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R uppercut@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.UPPERCUT
                        success = True
                elif _sw35 in (11, 12, 13, 14):
                    if ch.skill(Skill.ROUNDHOUSE) > 0 and rand_number(g, 1, 2) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rroundhouse@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.ROUNDHOUSE
                        success = True
                elif _sw35 in (15, 16, 17, 18):
                    if ch.skill(Skill.PUNCH) > 0:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rpunch@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.PUNCH
                        success = True
                elif _sw35 in (19, 20, 21, 22):
                    if ch.skill(Skill.BASH) > 0 and rand_number(g, 1, 3) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.BASH
                        success = True
                    elif ch.skill(Skill.TAILWHIP) > 0 and rand_number(g, 1, 3) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.TAILWHIP
                        success = True
                    elif ch.skill(Skill.HEADBUTT) > 0 and rand_number(g, 1, 3) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEADBUTT
                        success = True
                    elif ch.skill(Skill.HEELDROP) > 0 and rand_number(g, 1, 3) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheeldrop@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.HEELDROP
                        success = True
                    elif ch.skill(Skill.SLAM) > 0 and rand_number(g, 1, 3) == 2:
                        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rslam@G!@n\r\n", ch.combhits)
                        ch.combo = AttackKind.SLAM
                        success = True
                elif _sw35 in (23, 24, 25, 26, 27, 28, 29, 30) and ch.skill(Skill.KICK) > 0:
                    ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rkick@G!@n\r\n", ch.combhits)
                    ch.combo = AttackKind.KICK
                    success = True
        return ch.combhits
    if last is ch.combo and ch.combhits >= physical_mastery(ch):
        ch.combhits = ch.combhits + (1)
        ch.send("@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Combo FINISHED for massive damage@G!@n\r\n", ch.combhits)
    elif ch.combo is not last and ch.combo is not None:
        ch.send("@GCombo failed! Try harder next time!@n\r\n")
        ch.combo = None
        ch.combhits = 0
        return 0
    else:
        ch.combo = None
        ch.combhits = 0
        return 0
    return 0
