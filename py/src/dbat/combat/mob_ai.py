"""What mobs do in a fight: which attack they make, and what they do instead."""

from __future__ import annotations

from functools import cache

from dbat.consts import AffFlag, MobFlag, Position, WearSlot, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.iterate import room_contents
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.vnum import mob_vnum
lazy from dbat.commands.base import Command
lazy from dbat.commands.misc.techniques import CmdEnsnare, CmdFireshield
lazy from dbat.commands.movement import CmdFly, CmdStand, CmdWake
lazy from dbat.commands.objects import CmdGet
lazy from dbat.commands.offense.areas import CmdHellspear, CmdKakusanha, CmdNova
lazy from dbat.commands.offense.attack import CmdAttack
lazy from dbat.commands.offense.barrages import CmdBarrage, CmdRenzokou, CmdScatter, CmdTsuihidan
lazy from dbat.commands.offense.beams import (
    CmdBeam,
    CmdDodonpa,
    CmdDualbeam,
    CmdFinalflash,
    CmdGalikgun,
    CmdKamehameha,
    CmdMasenko,
    CmdTribeam,
)
lazy from dbat.commands.offense.beasts import Breath, CmdBite, FangStrike, Ram
lazy from dbat.commands.offense.general import CmdPowerup
lazy from dbat.commands.offense.kiballs import CmdCrusher, CmdDeathball, CmdKiball
lazy from dbat.commands.offense.kiblasts import (
    CmdBalefire,
    CmdBigbang,
    CmdEraser,
    CmdHellflash,
    CmdKiblast,
    CmdShogekiha,
    CmdStarbreaker,
)
lazy from dbat.commands.offense.melee import CmdElbow, CmdKick, CmdKnee, CmdPunch, CmdRoundhouse, CmdUppercut
lazy from dbat.commands.offense.melee_special import CmdHeadbutt, CmdHeeldrop, CmdSlam, CmdTailwhip
lazy from dbat.commands.offense.slashes import CmdDarkness, CmdKienzan, CmdPhoenix, CmdTwinslash
lazy from dbat.commands.offense.special_beams import (
    CmdDeathbeam,
    CmdHonoo,
    CmdKousengan,
    CmdPsychic,
    CmdSbc,
    CmdSeishou,
)
lazy from dbat.commands.offense.spiral import CmdSpiral
lazy from dbat.commands.offense.throw import CmdThrow
lazy from dbat.commands.offense.water import CmdKoteiru, CmdWaterrazor, CmdWaterspikes
lazy from dbat.commands.other.abilities import (
    CmdAbsorb,
    CmdBarrier,
    CmdHasshuken,
    CmdHeal,
    CmdKaioken,
    CmdRegenerate,
    CmdZanzoken,
)
lazy from dbat.commands.other.grapple import CmdTrip
lazy from dbat.commands.other.items import CmdRepair
lazy from dbat.dg import events

__all__ = ["mob_acts"]

CLONE = mob_vnum(25)
NEVER_BREATHES = mob_vnum(17917)
SHADOW_DRAGONS = tuple(mob_vnum(v) for v in range(81, 88))


# The special attack a mob of each sensei makes when fully charged, by how special the moment is: (at least, command,
# argument; None for the target's name)
@cache
def _sensei_specials() -> dict[Sensei, tuple[tuple[int, type[Command], str | None], ...]]:
    return {
        Sensei.ROSHI: (
            (100, CmdKakusanha, None),
            (80, CmdKienzan, None),
            (70, CmdKamehameha, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.FRIEZA: (
            (100, CmdDeathball, None),
            (80, CmdKienzan, None),
            (70, CmdDeathbeam, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.KRANE: (
            (100, CmdTribeam, None),
            (80, CmdHasshuken, ""),
            (70, CmdDodonpa, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.PICCOLO: (
            (100, CmdScatter, None),
            (80, CmdSbc, None),
            (70, CmdMasenko, None),
            (60, CmdBalefire, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.BARDOCK: (
            (100, CmdFinalflash, None),
            (80, CmdBigbang, None),
            (70, CmdGalikgun, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.ANDSIX: (
            (100, CmdHellflash, None),
            (80, CmdKousengan, None),
            (70, CmdDualbeam, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.NAIL: (
            (100, CmdRegenerate, "50"),
            (80, CmdHeal, "self"),
            (70, CmdMasenko, None),
            (-1, CmdZanzoken, ""),
        ),
        Sensei.KURZAK: (
            (100, CmdEnsnare, None),
            (80, CmdSeishou, None),
            (70, CmdRenzokou, None),
            (50, CmdBarrier, "40"),
            (-1, CmdBarrier, "25"),
        ),
        Sensei.JINTO: ((100, CmdNova, None), (80, CmdStarbreaker, None), (70, CmdTrip, None), (-1, CmdZanzoken, "40")),
        Sensei.TSUNA: (
            (100, CmdKoteiru, None),
            (80, CmdWaterrazor, None),
            (70, CmdWaterspikes, None),
            (-1, CmdBarrier, "20"),
        ),
        Sensei.TAPION: (
            (100, CmdPhoenix, None),
            (80, CmdDarkness, None),
            (70, CmdTwinslash, None),
            (-1, CmdZanzoken, "40"),
        ),
        Sensei.KABITO: (
            (100, CmdBarrage, None),
            (80, CmdPsychic, None),
            (70, CmdHeal, None),
            (-1, CmdZanzoken, "40"),
        ),
        Sensei.DABURA: (
            (100, CmdHellspear, None),
            (80, CmdHonoo, None),
            (70, CmdFireshield, None),
            (-1, CmdZanzoken, "40"),
        ),
        Sensei.GINYU: (
            (100, CmdSpiral, None),
            (80, CmdCrusher, None),
            (70, CmdEraser, None),
            (-1, CmdZanzoken, "40"),
        ),
    }


# The blows of a mob, by how powerful they are: (up to this, whether a weapon goes first, what it may be instead: a roll
# of 1 to the first at least the second; what it is)
type _Blows = tuple[tuple[int, bool, tuple[tuple[int, int, type[Command]], ...], type[Command]], ...]


@cache
def _blows() -> _Blows:
    return (
        (5, True, ((5, 5, CmdKick), (10, 10, CmdElbow)), CmdPunch),
        (8, True, ((5, 5, CmdPunch), (10, 10, CmdKnee)), CmdKick),
        (10, False, ((5, 5, CmdKnee), (10, 10, CmdUppercut)), CmdElbow),
        (12, False, ((5, 5, CmdElbow), (10, 10, CmdRoundhouse), (8, 8, CmdTrip)), CmdKnee),
        (14, False, ((8, 8, CmdTrip),), CmdUppercut),
        (16, False, ((8, 7, CmdTrip),), CmdRoundhouse),
        (18, False, (), CmdSlam),
        (20, False, (), CmdHeeldrop),
    )


# What a mob does with the ki it has charged, by how powerful: (up to this, whether it readies a zanzoken first, whether
# a dragon may breathe instead, the attack)
@cache
def _ki_attacks() -> tuple[tuple[int, bool, bool, type[Command]], ...]:
    return (
        (4, True, False, CmdKiball),
        (8, True, False, CmdKiblast),
        (11, True, True, CmdBeam),
        (14, True, True, CmdRenzokou),
        (16, False, True, CmdTsuihidan),
        (18, False, True, CmdShogekiha),
    )


def mob_acts(ch: Character) -> bool:
    """What a fighting mob does with its round. False when it attacked, and its round goes on; True when that is all."""
    if _meets_flier(ch) or _gets_up(ch):
        return True
    vict = nn(ch.fighting)
    if (
        ch.in_room != vict.in_room
        or has_flag(ch, MobFlag.DUMMY)
        or has_flag(ch, AffFlag.KNOCKED)
        or ch.position in (Position.SITTING, Position.RESTING, Position.SLEEPING)
        or rand_number(ch.world, 1, 30) <= 12
    ):
        return True
    _attack(ch, vict.display_name())
    return False


def _meets_flier(ch: Character) -> bool:
    """A mob flies as whoever it fights does, or runs from one it can't reach."""
    foe = nn(ch.fighting)
    flies = has_flag(ch, AffFlag.FLYING)
    if not has_flag(foe, AffFlag.FLYING):
        if flies:
            CmdFly.run(ch)
        return flies
    humanoid = ch.is_humanoid()
    if not flies and humanoid and ch.total_level() > 10:
        CmdFly.run(ch)
        return True
    if flies and ch.altitude < foe.altitude:
        CmdFly.run(ch, "high")
        return True
    if not humanoid and not flies and ch.position > Position.RESTING:
        return _runs_off(ch, "$n@G flees in terror and you lose sight of $m!")
    if humanoid and ch.total_level() <= 10:
        return _runs_off(ch, "$n@G turns and runs away. You lose sight of $m!")
    return False


def _runs_off(ch: Character, message: str) -> bool:
    """Whether a mob that can't reach a flier runs off, and is gone."""
    if rand_number(ch.world, 1, 30) < 22 or ch.gets_past_blockers():
        return False
    act(ch.world, message, True, ch, None, None, act_target(act_to.room))
    while ch.carrying:
        nn(ch.inventory.first()).extract()
    ch.extract()
    return True


def _gets_up(ch: Character) -> bool:
    """... or is kept down: either is its round."""
    g = ch.world
    if ch.position in (Position.SITTING, Position.RESTING) and ch.second_roll_check():
        CmdStand.run(ch)
        return True
    if has_flag(ch, AffFlag.PARA) and ch.aff_abils.intel + 10 < rand_number(g, 1, 60):
        act(g, "@yYou fail to overcome your paralysis!@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@Y$n @ystruggles with $s paralysis!@n", True, ch, None, None, act_target(act_to.room))
        return True
    if ch.position == Position.SLEEPING and not has_flag(ch, AffFlag.KNOCKED) and ch.second_roll_check():
        CmdWake.run(ch)
        CmdStand.run(ch)
        return True
    return False


def _attack(ch: Character, target: str) -> None:
    g = ch.world
    power = rand_number(g, 1, 5) + int(ch.total_level() * 0.1)
    if rand_number(g, 1, 4) == 4:
        power += 10
    power = min(power, 20)
    special = 0
    shadow = ch.race is Race.DRAGON and ch.mob_vnum() in SHADOW_DRAGONS
    if shadow:
        special = rand_number(g, 40, 100)
    # (a dragon that isn't one of those fights as a beast)
    schooled = ch.is_humanoid() and (ch.race is not Race.DRAGON or shadow)
    if _powers_up(ch):
        return
    if schooled and ch.current_ki() >= ch.maximum_ki() * 0.05 and _charges(ch):
        special = 100
    if not schooled:
        _beast_attack(ch, target)
    elif has_flag(ch, AffFlag.PARALYZE) or has_flag(ch, AffFlag.ENSNARED):
        return
    elif special >= 100:
        g.mob_specials_used += 1
        _ki_attack(ch, target, power, special)
    elif not _does_otherwise(ch, target):
        _blow(ch, target, power)
    events.fight(ch)


def _powers_up(ch: Character) -> bool:
    """Whether it powers up instead."""
    if (
        axion_dice(ch.world, -10) <= 90
        or ch.current_health_percent() > 0.5
        or has_flag(ch, MobFlag.POWERUP)
        or ch.mob_vnum() == CLONE
        or ch.race in (Race.ANDROID, Race.ANIMAL)
        or ch.sensei == Sensei.COMMONER
    ):
        return False
    CmdPowerup.run(ch)
    return True


def _charges(ch: Character) -> bool:
    """Its aura grows, round by round; whether it is now full."""
    g = ch.world
    full = False
    if ch.mobcharge <= 0 and rand_number(g, 1, 10) >= 8:
        told = "@wAn aura flares up around @R$n@w!@n"
        more = 2 if ch.total_level() > 80 else 1
    elif ch.mobcharge <= 5:
        told = "@wThe aura burns brighter around @R$n@w!@n"
        more = 2 if ch.total_level() > 80 else 1
    elif ch.mobcharge == 6:
        told = "@wThe aura around @R$n@w flashes!@n"
        more = 1
        full = True
    else:
        return False
    act(g, told, True, ch, None, None, act_target(act_to.room))
    ch.mobcharge += more
    return full


def _does_otherwise(ch: Character, target: str) -> bool:
    """Whether it mends itself, throws something or uses the kaioken rather than strike."""
    g = ch.world
    hurt = ch.current_power_level() <= ch.effective_maximum_power_level() * 0.5
    if ch.race is Race.ANDROID and has_flag(ch, MobFlag.REPAIR) and hurt and rand_number(g, 1, 20) >= 16:
        CmdRepair.run(ch)
    elif ch.race is Race.ANDROID and has_flag(ch, MobFlag.ABSORB) and rand_number(g, 1, 20) >= 19:
        CmdAbsorb.run(ch)  # (the C++ passes its empty buf2)
    elif (ch.race in (Race.BIO, Race.MAJIN) and hurt and rand_number(g, 1, 20) >= 17) or (
        ch.race is Race.NAMEK and hurt and rand_number(g, 1, 20) == 20
    ):
        CmdRegenerate.run(ch, "25")
    elif _throws(ch, target):
        pass
    elif has_flag(ch, MobFlag.KNOWKAIO) and rand_number(g, 1, 50) >= 46:
        if rand_number(g, 1, 10) == 10:
            CmdKaioken.run(ch, "20")
        else:
            CmdKaioken.run(ch, "10" if rand_number(g, 1, 10) >= 8 else "5")
    else:
        return False
    return True


def _throws(ch: Character, target: str) -> bool:
    """Whether it picks something up and throws it."""
    if rand_number(ch.world, 1, 20) < 18:
        return False
    most = ch.maximum_carry_weight() + ch.carry_weight
    thing = next((obj for obj in room_contents(ch.world, ch.in_room) if obj.weight <= most), None)
    if thing is None:
        return False
    name = thing.name
    CmdGet.run(ch, name)
    CmdThrow.run(ch, str_format("{} {}", name, target))
    return True


def _blow(ch: Character, target: str, power: int) -> None:
    g = ch.world
    upto, armed, instead, blow = next(row for row in _blows() if power <= row[0])
    if armed and ch.equipment[WearSlot.WIELD] is not None:
        blow, instead = CmdAttack, ()
    if upto in (14, 16):  # what its sensei taught, or its tail
        if ch.sensei in (Sensei.BARDOCK, Sensei.KURZAK) and rand_number(g, 1, 2) == 2:
            blow, instead = CmdHeadbutt, ()
        elif ch.race in (Race.ICER, Race.BIO) and rand_number(g, 1, 2) == 2:
            blow, instead = CmdTailwhip, ()
    for die, least, other in instead:
        if rand_number(g, 1, die) >= least:
            blow = other
            break
    blow.run(ch, target)


def _ki_attack(ch: Character, target: str, power: int, special: int) -> None:
    """A mob whose aura is full lets go of what it charged."""
    g = ch.world
    dragon = ch.race is Race.DRAGON
    row = next((row for row in _ki_attacks() if power <= row[0]), None)
    if row is None:
        if dragon:
            Breath.run(ch, target)
        if ch.mobcharge == 7:
            ch.mobcharge = 0
            _taught_special(ch, target, rand_number(g, 40, 100))
        return
    _, vanishes, breathes, attack = row
    if vanishes and special > 80:
        CmdZanzoken.run(ch, target)
    if breathes and dragon and rand_number(g, 1, 4) == 4:
        Breath.run(ch, target)
    elif ch.mobcharge == 7:
        ch.mobcharge = 0
        attack.run(ch, target)


def _taught_special(ch: Character, target: str, special: int) -> None:
    """The first its sensei taught that is as special as the moment."""
    for least, command, arg in _sensei_specials().get(ch.sensei, ()):
        if special >= least:
            command.run(ch, target if arg is None else arg)
            return


def _beast_attack(ch: Character, target: str) -> None:
    g = ch.world
    if ch.race is Race.SERPENT and rand_number(g, 1, 5) == 5:
        FangStrike.run(ch, target)
    elif ch.race is Race.DRAGON and rand_number(g, 1, 12) >= 10 and ch.mob_vnum() != NEVER_BREATHES:
        Breath.run(ch, target)
    elif rand_number(g, 1, 10) >= 7 and ch.total_level() >= 10:
        Ram.run(ch, target)
    else:
        CmdBite.run(ch, target)
