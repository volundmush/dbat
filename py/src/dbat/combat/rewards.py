"""What fighting gives: the gains of sparring, and a saiyan's of any fight."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.combat.kinds import DamageSort
from dbat.consts import PrefFlag, RoomFlag, WearSlot, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import room_get_gravity, room_of
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.structs import GameWorld, obj_vnum, room_vnum
from dbat.util.rng import large_rand, rand_number
from dbat.util.stringutils import add_commas
lazy from dbat.entities.objects import obj_get_vnum
lazy from dbat.systems.class_ import level_exp
lazy from dbat.systems.local_limits import gain_exp

__all__ = ["saiyan_gain", "spar_gain"]

# What a saiyan's blood adds, by the level above which it applies: (above, low per level, high per level)
_SAIYAN_BLOOD = ((99, 300, 500), (80, 150, 200), (60, 80, 100), (50, 20, 25), (40, 8, 10), (30, 5, 8))


def saiyan_gain(g: GameWorld, ch: Character, vict: Character | None) -> None:
    level = ch.total_level()
    gain = rand_number(g, level * 6, level * 8)
    weak = False

    if vict is None:
        return

    if ch.is_npc():
        return

    if vict.effective_maximum_power_level() < ch.effective_maximum_power_level() // 10:
        weak = True

    for above, lo, hi in _SAIYAN_BLOOD:
        if level > above:
            gain += rand_number(g, level * lo, level * hi)
            break

    if ch.has_genome(Race.SAIYAN):
        gain = gain // 2
    if rand_number(g, 1, 22) >= 18 and (level == 100 or level_exp(ch, level + 1) - ch.exp > 0):
        if weak:
            ch.send("@D[@YSaiyan @RBlood@D] @WThey are too weak to inspire your saiyan soul!@n\r\n")
        else:
            available = [stat for stat in (0, 1, 2) if not ch.at_soft_cap(stat, 1.5)]

            if not available:
                ch.send("@D[@YSaiyan @RBlood@D] @WYou feel you have reached your current limits.@n\r\n")
                return

            choice = available[rand_number(g, 0, len(available) - 1)]

            if choice == 0:
                ch.gain_base_power_level(gain, False)
                ch.send("@D[@YSaiyan @RBlood@D] @WYou feel slightly stronger. @D[@G+{}@D]@n\r\n", add_commas(gain))
            elif choice == 1:
                ch.gain_base_ki(gain, False)
                ch.send("@D[@YSaiyan @RBlood@D] @WYou feel your spirit grow. @D[@G+{}@D]@n\r\n", add_commas(gain))
            else:
                ch.gain_base_stamina(gain, False)
                ch.send("@D[@YSaiyan @RBlood@D] @WYou feel slightly more vigorous. @D[@G+{}@D]@n\r\n", add_commas(gain))


# A sparring partner's experience, by level: (at least, per level)
_SPAR_EXP = (
    (70, 10000), (60, 6000), (50, 5000), (45, 2500), (40, 2200), (35, 1500), (30, 1200), (25, 550), (20, 400), (15, 250),
    (10, 100), (5, 50),
)  # fmt: skip


def _spar_num(level: int) -> int:
    num = level * next((per for least, per in _SPAR_EXP if level >= least), 30)
    return min(num, 500000)


def _relaxed(ch: Character, chance: int) -> int:
    """A chance cut by how long they've relaxed."""
    if ch.relax_count >= 464:
        return 0
    if ch.relax_count >= 232:
        return int(chance - chance * 0.5)
    if ch.relax_count >= 116:
        return int(chance - chance * 0.2)
    return chance


def _in_hbtc(g: GameWorld, room: room_vnum | None) -> bool:
    return room is not None and room_vnum(19100) <= room <= room_vnum(19199)


def _workout(g: GameWorld, room: room_vnum | None) -> bool:
    return has_flag(room_of(g, room), RoomFlag.WORKOUT) or has_flag(room_of(g, room), RoomFlag.HBTC)


def _level_cut(gain: int, difference: int) -> int:
    for least, keep in ((40, 0.05), (30, 0.10), (20, 0.25), (10, 0.50)):
        if difference >= least:
            return int(gain * keep)
    return gain


def spar_gain(g: GameWorld, ch: Character | None, vict: Character | None, sort: DamageSort | None, dmg: int) -> None:
    chance = 0
    bonus = 1
    pscost = 2
    difference = 0
    pl = ki = st = 0

    if ch is not None and not ch.is_npc():
        assert vict is not None
        chance = rand_number(g, 20, 100) if dmg > vict.effective_maximum_power_level() // 10 else rand_number(g, 1, 75)

        chance = _relaxed(ch, chance)

        gravity = room_get_gravity(g, ch.in_room)
        gmult = ch.total_level() * (gravity // 5 + 6)

        sh = ch.equipment[WearSlot.SHOULDERS]
        if sh is not None and obj_get_vnum(g, sh) == obj_vnum(1127):
            gmult *= 4

        if _workout(g, ch.in_room):
            if _in_hbtc(g, ch.in_room):
                gmult = int(gmult * 1.75)
                pscost += 2
            else:
                gmult = int(gmult * 1.25)
                pscost += 1
            pl = large_rand(g, int(gmult * 0.8), int(gmult * 1.2))
            ki = large_rand(g, int(gmult * 0.8), int(gmult * 1.2))
        else:
            pl = large_rand(g, int(gmult * 0.4), int(gmult * 0.8))
            ki = large_rand(g, int(gmult * 0.4), int(gmult * 0.8))
        if level_exp(ch, ch.total_level() + 1) - ch.exp < 0 and ch.total_level() < 100:
            pl = 0
        if level_exp(ch, ch.total_level() + 1) - ch.exp < 0 and ch.total_level() < 100:
            ki = 0

        if chance >= rand_number(g, 60, 75):
            num = _spar_num(ch.total_level())
            # (vict is never null here: the C++ has already read its PL)
            if vict.is_npc():
                num = int(num * 0.7)
                gaincalc = int(num * 1.5)
                sort = None
            else:
                gaincalc = large_rand(g, int(num * 0.7), num)
                if ch.total_level() > vict.total_level():
                    difference = ch.total_level() - vict.total_level()
                elif ch.total_level() < vict.total_level():
                    difference = vict.total_level() - ch.total_level()
            if difference >= 51:
                ch.send("The difference in your levels is too great for you to gain anything.\r\n")
                return
            gaincalc = _level_cut(gaincalc, difference)
            if not vict.is_npc() and has_flag(vict, PrefFlag.INSTRUCT) and vict.practice_points > 10:
                vict.send("You instruct them in proper fighting techniques and strategies.\r\n")
                act(
                    g,
                    "You take $N's instruction to heart and gain more experience.\r\n",
                    False,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                vict.practice_points = vict.practice_points - 10
                bonus = 2

            if ch.race is Race.SAIYAN:
                gaincalc = int(gaincalc + gaincalc * 0.50)
            if ch.race is Race.HALFBREED:
                gaincalc = int(gaincalc + gaincalc * 0.40)
            if ch.race is Race.ICER or ch.has_genome(Race.ICER):
                gaincalc = int(gaincalc - gaincalc * 0.20)
            if _workout(g, ch.in_room):
                gaincalc = int(gaincalc * (1.5 if _in_hbtc(g, ch.in_room) else 1.25))
            gain = ch.gear_experience(gaincalc)
            if ch.practice_points >= pscost:
                ch.practice_points = ch.practice_points - pscost
                gain = gain * bonus
                gain_exp(g, ch, gain)
                ch.send("@D[@Y+ @G{} @mExp@D]@n ", add_commas(gain))
                if sort is DamageSort.PHYSICAL and rand_number(g, 1, 5) >= 4:
                    ch.send("@D[@Y+ @R{} @rPL@D]@n ", add_commas(pl) if pl > 0 else "SOFT-CAP")
                    ch.gain_base_power_level(pl, False)
                elif sort is DamageSort.KI and rand_number(g, 1, 5) >= 4:
                    ch.send("@D[@Y+ @C{} @cKi@D]@n ", add_commas(ki) if ki > 0 else "SOFT-CAP")
                    ch.gain_base_ki(ki, False)
                ch.send("@D[@R- @M{:d} @mPS@D]@n ", pscost)
                ch.send("\r\n")
            else:
                ch.send(
                    "@RYou need at least {:d} Practice Sessions in order to gain while sparring here.@n\r\n", pscost
                )

    if vict is not None and ch is not None and not vict.is_npc() and not ch.is_npc():
        chance = rand_number(g, 1, 100) if dmg > vict.effective_maximum_power_level() // 4 else rand_number(g, 1, 70)

        chance = _relaxed(vict, chance)

        gravity = room_get_gravity(g, ch.in_room)
        gmult = vict.total_level() * (gravity // 5 + 6)
        if has_flag(room_of(g, vict.in_room), RoomFlag.WORKOUT) or has_flag(room_of(g, ch.in_room), RoomFlag.HBTC):
            gmult = int(gmult * (1.75 if _in_hbtc(g, vict.in_room) else 1.25))
            st = large_rand(g, int(gmult * 0.8), int(gmult * 1.2))
        else:
            st = large_rand(g, int(gmult * 0.4), int(gmult * 0.8))

        if level_exp(vict, vict.total_level() + 1) - vict.exp < 0 and vict.total_level() < 100:
            st = 0

        if chance >= rand_number(g, 60, 75):
            num = _spar_num(vict.total_level())
            gain = large_rand(g, int(num * 0.7), num)

            if difference > 50:
                ch.send("The difference in your levels is too great for you to gain anything.\r\n")
                return
            gain = _level_cut(gain, difference)

            if vict.race is Race.SAIYAN or vict.race is Race.HALFBREED:
                gain = int(gain + gain * 0.30)
            if vict.race is Race.ICER:
                gain = int(gain - gain * 0.10)
            if _workout(g, ch.in_room):
                gain = int(gain * (1.5 if _in_hbtc(g, ch.in_room) else 1.25))
            if vict.practice_points >= pscost:
                vict.practice_points = vict.practice_points - pscost
                vict.send("@D[@Y+ @G{} @mExp@D]@n ", add_commas(gain))
                gain = vict.gear_experience(gain)
                gain_exp(g, vict, gain)
                if rand_number(g, 1, 5) >= 4:
                    vict.send("@D[@Y+ @G{} @gSt@D]@n ", add_commas(st) if st > 0 else "SOFT-CAP")
                    vict.gain_base_stamina(st, False)
                vict.send("@D[@R- @M{:d} @mPS@D]@n ", pscost)
                vict.send("\r\n")
            else:
                vict.send(
                    "@RYou need at least {:d} Practice Sessions in order to gain while sparring here.@n\r\n", pscost
                )
