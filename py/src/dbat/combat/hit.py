"""A hit: an attack's damage on its way to someone or something.

    Hit(ch, vict, dmg, DamageSort.KI).deal()

deal() takes it through steps in order, each a function of the hit that changes its damage, does something about it, or
ends it there (end()). Their order matters: each change truncates, and many roll the game's dice. What an attack did
before it landed (finding a target, dodging, how hard it hits) isn't known here; missing someone is a hit of 0."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, assert_never

from dbat.combat.arith import add_percent, add_share
from dbat.combat.kinds import AttackKind, DamageSort
from dbat.consts import (
    PULSE_3SEC,
    AffFlag,
    BonusTrait,
    Condition,
    DeathType,
    ExtraFlag,
    FightPreference,
    Material,
    MobFlag,
    Mutation,
    PlayerFlag,
    Position,
    PrefFlag,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import room_sunken
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_all, send_to_room
from dbat.races import Race
from dbat.skills import Skill, Spell
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import room_vnum
lazy from dbat.combat.combos import combo_damage, handle_combo, physical_mastery
lazy from dbat.combat.hit_object import OBJECT_STEPS
lazy from dbat.combat.limbs import hurt_limb
lazy from dbat.combat.rewards import saiyan_gain, spar_gain
lazy from dbat.commands.informative.look import look_at_room
lazy from dbat.commands.movement import CmdStand, carry_drop
lazy from dbat.commands.objects import CmdGet
lazy from dbat.dg import events
lazy from dbat.entities.relocate import char_to_room, obj_to_room
lazy from dbat.systems.class_ import level_exp
lazy from dbat.systems.combat import handle_death_msg
lazy from dbat.systems.fight import die, group_bonus, group_gain, set_fighting, solo_gain, stop_fighting
lazy from dbat.systems.local_limits import gain_exp
lazy from dbat.systems.mobact import remember

if TYPE_CHECKING:
    from dbat.structs import GameWorld

__all__ = ["CHARACTER_STEPS", "Hit", "Step"]

type Step = Callable[[Hit], None]

ARENA_LOBBY: Final = room_vnum(17875)


@dataclass(slots=True, eq=False)
class Hit:
    attacker: Character
    target: Character | Object | None
    damage: int
    sort: DamageSort = DamageSort.PHYSICAL
    limb_chance: int = 0  # how likely it is to hurt a limb, if it does (hurt_limb()); 0 for a hit elsewhere
    leg: bool = False  # ... and whether that is a leg, not an arm

    asked: int = field(init=False)  # the damage it set out with
    shared: int = field(init=False)  # what of that each one in a hold with the target takes, as it is halved
    guard: int = field(init=False, default=0)  # how much toughness and armour take off
    suppressed: bool = field(init=False, default=False)  # a suppressed power level took it all
    killed: bool = field(init=False, default=False)
    over: bool = field(init=False, default=False)  # no step follows

    def __post_init__(self) -> None:
        self.asked = self.shared = self.damage

    @property
    def world(self) -> GameWorld:
        return self.attacker.world

    @property
    def victim(self) -> Character:
        """The target, of the steps for someone."""
        assert isinstance(self.target, Character)
        return self.target

    @property
    def thing(self) -> Object:
        """The target, of the steps for something."""
        assert isinstance(self.target, Object)
        return self.target

    def end(self) -> None:
        self.over = True

    def change(self, share: float) -> None:
        """That share more damage, or less."""
        self.damage = add_share(self.damage, share)

    def tell(self, msgs: act_msgs) -> None:
        """The attacker, the victim and the rest of the room."""
        act_triple(self.world, msgs, self.attacker, None, self.victim)

    def deal(self) -> None:
        match self.target:
            case Character():
                steps = CHARACTER_STEPS
            case Object():
                steps = OBJECT_STEPS
            case None:
                steps = ()
            case _:
                assert_never(self.target)
        for step in (*ATTACKER_STEPS, *steps):
            step(self)
            if self.over:
                return
        if self.target is None:
            mud_log("Log: Error with hurt.\n")


def _tell_self(who: Character, to_self: str, to_room: str, hide: bool = True) -> None:
    g = who.world
    act(g, to_self, hide, who, None, None, act_target(act_to.actor))
    act(g, to_room, hide, who, None, None, act_target(act_to.room))


# ---- what the attacker brings, whatever is hit ----


def blow_bonus(hit: Hit) -> None:
    if not hit.sort.bodily:
        return
    ch = hit.attacker
    if ch.race is Race.SAIYAN and has_flag(ch, PlayerFlag.STAIL):
        hit.change(0.15)
    if ch.race is Race.NAMEK and not ch.equipment[WearSlot.HEAD]:
        hit.change(0.25)
    match group_bonus(hit.world, ch, 2):
        case 4:
            hit.change(0.1)
        case 12:
            hit.change(-0.1)
        case _:
            pass


def ki_bonus(hit: Hit) -> None:
    if hit.sort.bodily:
        return
    ch = hit.attacker
    hit.damage = int(hit.damage * 0.6)
    if group_bonus(hit.world, ch, 2) == 9:
        hit.change(-0.1)
    if has_flag(ch, AffFlag.POTENT):
        hit.change(0.3)
        send_to_room(
            hit.world,
            ch.in_room,
            "@wThere is a bright flash of @Yyellow@w light in the wake of the attack!@n\r\n",
        )


def infused(hit: Hit) -> None:
    """Infusing ki into blows costs ki with each that does damage."""
    ch = hit.attacker
    if not has_flag(ch, AffFlag.INFUSE) or has_flag(ch, AffFlag.HASS) or not hit.sort.bodily:
        return
    cost = ch.percent_of_maximum_ki(0.005)
    if hit.damage <= 0:
        return
    if ch.current_ki() - cost:  # quirk: only a cost of exactly what they have ends it
        ch.lose_ki(cost, 0)
        send_to_room(hit.world, ch.in_room, "@CA swirl of ki explodes from the attack!@n\r\n")
        return
    _tell_self(
        ch,
        "@wYou can no longer infuse ki into your attacks!@n",
        "@c$n@w can no longer infuse ki into $s attacks!@n",
    )
    set_flag(ch, AffFlag.INFUSE, False)


# ---- whether someone can be hurt at all ----


def arena_lobby(hit: Hit) -> None:
    if hit.victim.in_room == ARENA_LOBBY:
        hit.end()


def revealed(hit: Hit) -> None:
    hit.victim.reveal_hiding(0)


def statue(hit: Hit) -> None:
    if has_flag(hit.victim, AffFlag.PARALYZE):
        hit.attacker.send("They are a statue and can't be harmed\r\n")
        hit.end()


# ---- how hard the attacker's state makes it ----


def kaioken(hit: Hit) -> None:
    if hit.attacker.kaioken > 0:
        hit.damage += hit.damage // 100 * (hit.attacker.kaioken * 2)


def rubbery_body(hit: Hit) -> None:
    if not hit.victim.has_mutation(Mutation.RUBBERY_BODY) or hit.sort is not DamageSort.PHYSICAL:
        return
    drain = int(hit.damage * 0.1)
    hit.damage -= drain
    hit.attacker.lose_stamina(drain, 1)
    g = hit.world
    # (nobody else sees it)
    act(g, "@Y$N's rubbery body makes hitting it tiring!@n", True, hit.attacker, None, hit.victim,
        act_target(act_to.actor))  # fmt: skip
    act(g, "@Y$n's stamina is sapped a bit by hitting your rubbery body!@n", True, hit.attacker, None, hit.victim,
        act_target(act_to.vict))  # fmt: skip


def oozaru(hit: Hit) -> None:
    if not hit.attacker.is_npc() and has_flag(hit.attacker, PlayerFlag.OOZARU):
        hit.change(0.30)
    if not hit.victim.is_npc() and has_flag(hit.victim, PlayerFlag.OOZARU):
        hit.change(-0.30)


# What can't be part of a combo, and so ends one
_NO_COMBO: Final = (AttackKind.TSUIHIDAN, AttackKind.SPIRIT_BALL, AttackKind.FLOOD)


def combo(hit: Hit) -> None:
    ch = hit.attacker
    if hit.sort is DamageSort.COUNTER or ch.burned_back():
        return
    if ch.last_blow not in _NO_COMBO:
        if handle_combo(hit.world, ch, hit.victim) <= 0:
            return
        if hit.asked <= 1:
            ch.send("@RYou have cut your combo short because you missed your last hit!@n\r\n")
        else:
            finishes = ch.combhits >= physical_mastery(ch)
            hit.damage += combo_damage(ch, hit.damage, finishes)
            _combo_experience(ch)
            if not finishes:
                return
    elif ch.combhits > 0:
        ch.send("@RYou have cut your combo short because you used the wrong attack!@n\r\n")
    else:
        return
    ch.combo = None
    ch.combhits = 0


# What a fighter's arts add to a combo's experience: the skill, and the share of it
_ARTS_SHARES: Final = ((80, 0.4), (60, 0.3), (40, 0.2), (20, 0.1))


def _combo_experience(ch: Character) -> None:
    """Every tenth blow of a combo is worth experience."""
    if ch.combhits not in (10, 20, 30):
        return
    if level_exp(ch, ch.total_level() + 1) - ch.exp <= 0 and ch.total_level() != 100:
        return
    gain = ch.total_level() * 1000
    arts = ch.skill(Skill.FIGHTING_ARTS)
    if arts >= 100:
        gain += gain * 2
    else:
        share = next((share for least, share in _ARTS_SHARES if arts >= least), None)
        if share is not None:
            gain = add_share(gain, share)
    gain_exp(ch.world, ch, gain)
    ch.send("@D[@mExp@W: @G{}@D]@n\r\n", add_commas(gain))


def burned_back(hit: Hit) -> None:
    if hit.attacker.burned_back():
        hit.attacker.burns -= 1


# ---- what the victim has about them ----


def ki_fighter(hit: Hit) -> None:
    if hit.victim.preference == FightPreference.KI and hit.victim.charge > 0:
        hit.change(-0.08)


_BARRIER_BURSTS: Final = act_msgs(
    "@c$N's@C barrier bursts!@n", "@CYour barrier bursts!@n", "@c$N's@C barrier bursts!@n", True
)


def barrier(hit: Hit) -> None:
    vict = hit.victim
    if not has_flag(vict, AffFlag.SANCTUARY):
        return
    if vict.skill(Skill.AQUA_BARRIER):
        hit.damage = int(hit.damage * (0.75 if room_sunken(hit.world, hit.attacker.in_room) else 0.85))
    if vict.barrier > hit.damage:
        absorbs = "@c$N's@C barrier absorbs the damage!@n"
        told = str_format("@CYour barrier absorbs the damage! @D[@B{}@D]@n", add_commas(hit.damage))
        hit.tell(act_msgs(absorbs, told, absorbs, True))
        vict.barrier -= hit.damage
        hit.damage = 0
    else:
        hit.damage -= vict.barrier
        vict.barrier = 0
        hit.tell(_BARRIER_BURSTS)
        set_flag(vict, AffFlag.SANCTUARY, False)


_FIRESHIELD_REPELS: Final = act_msgs(
    "@c$N's@C fireshield repels the damage!@n",
    "@CYour fireshield repels the damage!@n",
    "@c$N's@C fireshield repels the damage!@n",
    True,
)
_FIRESHIELD_GONE: Final = act_msgs(
    "@c$N's@C fireshield disappears...@n",
    "@CYour fireshield disappears...@n",
    "@c$N's@C fireshield disappears...@n",
    True,
)


def fireshield(hit: Hit) -> None:
    vict = hit.victim
    if not has_flag(vict, AffFlag.FIRESHIELD) or rand_number(hit.world, 1, 200) >= vict.skill(Skill.FIRESHIELD):
        return
    hit.tell(_FIRESHIELD_REPELS)
    if rand_number(hit.world, 1, 3) == 3:
        hit.tell(_FIRESHIELD_GONE)
        set_flag(vict, AffFlag.FIRESHIELD, False)
    hit.damage = 0


# What a power level under so many times 2,000,000,000 is divided by, for how tough the body is
_TOUGHNESS: Final = (
    (1, 1500), (2, 2500), (3, 3500), (5, 6000), (10, 8500), (15, 10000), (20, 12500), (25, 16000), (30, 22000),
)  # fmt: skip


def toughness(hit: Hit) -> None:
    if hit.sort is DamageSort.PHYSICAL:
        power = hit.victim.effective_maximum_power_level()
        divisor = next((d for limit, d in _TOUGHNESS if power < 2000000000 * limit), 25000)
        if power != 2000000000 * 30:  # quirk: exactly that is no help
            hit.guard += power // divisor * (hit.victim.aff_abils.con // 2)
    if hit.victim.is_npc():
        hit.guard //= 3


# How much armor takes off, by the armor below which it applies: (under, multiplier)
_ARMOR_SCALE: Final = (
    (1000, 0.5), (2000, 0.75), (5000, 1), (10000, 2), (20000, 4), (30000, 8), (40000, 12), (60000, 25), (100000, 50),
    (150000, 75), (200000, 150),
)  # fmt: skip

_BLOWS: Final = (DamageSort.PHYSICAL,)
_KI: Final = (DamageSort.KI,)
_BOTH: Final = (DamageSort.PHYSICAL, DamageSort.KI)

# What each material adds to armor: (against what, the share)
_MATERIAL_ARMOR: Final[dict[Material | None, tuple[tuple[DamageSort, ...], float]]] = {
    Material.STEEL: (_BLOWS, 0.05), Material.IRON: (_BLOWS, 0.025), Material.COPPER: (_BLOWS, 0.01),
    Material.BRASS: (_BLOWS, 0.01), Material.METAL: (_BLOWS, 0.01), Material.SILVER: (_KI, 0.1),
    Material.KACHIN: (_BOTH, 0.2), Material.CRYSTAL: (_KI, 0.05), Material.DIAMOND: (_BOTH, 0.05),
    Material.PAPER: (_BOTH, -0.05), Material.COTTON: (_BOTH, -0.05), Material.SATIN: (_BOTH, -0.05),
    Material.SILK: (_BOTH, -0.05), Material.BURLAP: (_BOTH, -0.05), Material.VELVET: (_BOTH, -0.05),
    Material.HEMP: (_BOTH, -0.05), Material.WAX: (_BOTH, -0.05),
}  # fmt: skip


def armor(hit: Hit) -> None:
    vict = hit.victim
    if vict.is_npc():
        return
    reduce = int(vict.armor * next((m for under, m in _ARMOR_SCALE if vict.armor < under), 250))
    against: tuple[DamageSort, ...] = ()
    bonus = 0.0
    for obj in vict.equipment:  # quirk: only the last piece worn that has such a material counts
        against, bonus = _MATERIAL_ARMOR.get(obj.material(), (against, bonus))
    if hit.sort in against:
        reduce = add_share(reduce, bonus)
        if hit.sort is DamageSort.KI:  # quirk: so what's meant to guard against ki halves it
            reduce //= 2
    hit.guard += reduce


# What stone skin takes off, by the level under which it applies: (under, per level)
_STONESKIN: Final = ((20, 250), (30, 500), (50, 1000), (60, 2000), (70, 5000), (90, 10000), (101, 25000))


def stoneskin(hit: Hit) -> None:
    if has_flag(hit.victim, AffFlag.STONESKIN):
        level = hit.victim.total_level()
        hit.guard += level * next((per for under, per in _STONESKIN if level < under), 0)


def shell(hit: Hit) -> None:
    if has_flag(hit.victim, AffFlag.SHELL):
        hit.damage = int(hit.damage * 0.75)


def withered(hit: Hit) -> None:
    if hit.victim.has_affect_setting(AffFlag.WITHER):
        hit.damage = add_percent(hit.damage, 20)


def drunk(hit: Hit) -> None:
    if not hit.victim.is_npc() and hit.victim.condition(Condition.DRUNK) > 4:
        hit.damage = int(hit.damage - (hit.damage * 0.001) * hit.victim.condition(Condition.DRUNK))


def ethereal_armor(hit: Hit) -> None:
    if has_flag(hit.victim, AffFlag.EARMOR):
        hit.change(-0.1)


def ki_taken(hit: Hit) -> None:
    """What ki does to those who leech it or can't bear it, and how the wise and the fireproof take it."""
    if hit.sort.bodily:
        return
    vict = hit.victim
    if vict.has_bonus(BonusTrait.LEECH):
        _leech(vict, hit.damage)
    if vict.has_bonus(BonusTrait.INTOLERANT):
        _shocked(vict)
    hit.damage = int(hit.damage - (hit.damage * 0.0005) * vict.aff_abils.wis)
    if vict.has_bonus(BonusTrait.LEECH):
        hit.damage = int(hit.damage - hit.damage * (vict.total_level() // 5 * 0.02))
    if vict.has_bonus(BonusTrait.FIREPROOF):
        hit.change(-0.1)


def _leech(vict: Character, damage: int) -> None:
    rate = float(vict.total_level()) * 0.2
    if rate <= 0.0:
        return
    add = int(damage * rate)
    if vict.charge + add <= vict.maximum_ki():
        vict.charge += add
    elif vict.charge < vict.maximum_ki():
        vict.charge = vict.maximum_ki()
    else:
        vict.send("@MYou can't leech because there is too much charged energy for you to handle!@n\r\n")
        return
    _tell_self(vict, "@MYou leech some of the energy away!@n", "@m$n@M leeches some of the energy away!@n")


def _shocked(vict: Character) -> None:
    if vict.total_level() <= 0 or vict.charge <= 0 or rand_number(vict.world, 1, 100) > 10:
        return
    _tell_self(
        vict,
        "@MThe attack causes your weak control to slip and you are shocked by your own charged energy!@n",
        "@m$n@M suffers shock from their own charged energy!@n",
    )
    vict.lose_health(vict.charge // 4, 1)


def skin(hit: Hit) -> None:
    if hit.victim.has_bonus(BonusTrait.THICK_SKIN):
        hit.change(-0.20 if hit.sort.bodily else -0.10)
    elif hit.victim.has_bonus(BonusTrait.THIN_SKIN):
        hit.change(0.20 if hit.sort.bodily else 0.10)


def furious(hit: Hit) -> None:
    if has_flag(hit.victim, PlayerFlag.FURY):
        hit.change(-0.1)


def race_taken(hit: Hit) -> None:
    race = hit.victim.race
    if race is Race.MUTANT:
        hit.change(-0.3 if hit.sort.bodily else -0.25)
    elif race is Race.MAJIN:
        if hit.sort.bodily:
            hit.change(-0.5)
    elif race is Race.KAI:
        hit.change(0.15)


def in_a_hold(hit: Hit) -> None:
    if hit.attacker.grappling == hit.victim and hit.attacker.grap == 3:
        hit.damage += hit.damage // 100 * 20


# How much nanite armor blocks, by the highest form the victim is in: as it's told, and the percentage
_NANITES: Final = (
    (PlayerFlag.TRANS6, "MOST of", 50), (PlayerFlag.TRANS5, "some of", 40), (PlayerFlag.TRANS4, "a lot of", 30),
    (PlayerFlag.TRANS3, "a good deal of", 25), (PlayerFlag.TRANS2, "some of", 20), (PlayerFlag.TRANS1, "a bit of", 10),
)  # fmt: skip


def nanite_armor(hit: Hit) -> None:
    vict = hit.victim
    if vict.is_npc():
        return
    skill = vict.skill(Skill.NANITE_ARMOR)
    if not skill:
        return
    roll = rand_number(hit.world, 1, 220)
    if has_flag(vict, PlayerFlag.SENSEM):
        roll = rand_number(hit.world, 1, 176)
    if skill < roll:
        return
    much, percent = next(((m, p) for form, m, p in _NANITES if has_flag(vict, form)), ("a tiny bit of", 5))
    does = f"@gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block {much} the damage!@n"
    _tell_self(vict, f"@WYour {does}", f"@W$n's {does}")
    hit.damage = add_percent(hit.damage, -percent)


# ---- how the victim takes it ----


def rolls_up(hit: Hit) -> None:
    vict = hit.victim
    if (
        has_flag(vict, AffFlag.KNOCKED)
        or vict.position not in (Position.SITTING, Position.RESTING)
        or vict.skill(Skill.ROLL) <= axion_dice(hit.world, 0)
    ):
        return
    cost = vict.maximum_health() // 300 * (hit.attacker.aff_abils.str // 2)
    if vict.current_stamina() >= cost:
        _tell_self(
            vict, "@GYou roll to your feet in an agile fashion!@n", "@G$n rolls to $s feet in an agile fashion!@n"
        )
        CmdStand.run(vict)
        vict.lose_stamina(cost, 0)


def noticed(hit: Hit) -> None:
    """A mob's triggers, and its memory of who did it."""
    ch, vict = hit.attacker, hit.victim
    if not vict.is_npc():
        return
    events.hit_percent(vict)
    if vict.is_humanoid() and not ch.is_npc() and (not ch.is_sparring() or not vict.is_sparring()):
        remember(hit.world, vict, ch)
    if vict.current_power_level() > vict.effective_maximum_power_level() // 4:
        vict.lasthit = ch.idnum


_AWAKER: Final = act_msgs(
    "@c$N@W seems to be more aware now.@n",
    "@WYou are no longer so sleepy.@n",
    "@c$N@W seems to be more aware now.@n",
    True,
)


def awoken(hit: Hit) -> None:
    vict = hit.victim
    if has_flag(vict, AffFlag.SLEEP) and rand_number(hit.world, 1, 2) == 2:
        vict.remove_affects_of(Spell.SLEEP)
        hit.tell(_AWAKER)
    if has_flag(vict, AffFlag.KNOCKED) and rand_number(hit.world, 1, 12) >= 11:
        vict.cure_knockout(True)
        if vict.is_npc() and rand_number(hit.world, 1, 20) >= 12:
            act(hit.world, "@W$n@W stands up.@n", False, vict, None, None, act_target(act_to.room))
            vict.position = Position.STANDING


# What is left of a player's hit that so much more of it wouldn't get past the guard: (how much more, the share left)
_GUARDED: Final = ((0.4, 0.04), (0.3, 0.08), (0.2, 0.12), (0.1, 0.16))


def guarded(hit: Hit) -> None:
    damage, guard = hit.damage, hit.guard
    if hit.attacker.is_npc():
        if hit.attacker.total_level() <= 10:  # quirk: no guard counts
            damage = int(damage * 0.8)
        elif damage - guard > 0:
            damage -= guard
        elif damage >= 1:
            damage = 1
    elif damage >= 1:
        damage = _past_guard(damage, guard)
    hit.damage = max(damage, 0)


def _past_guard(damage: int, guard: int) -> int:
    if (damage + (damage * 0.5)) - guard <= 0:
        return 1
    for more, left in _GUARDED:
        if (damage + (damage * more)) - guard <= 0:
            return int(damage * left)
    if damage - guard <= 0:
        return int(damage * 0.2)
    if damage - guard > damage * 0.25:
        return damage - guard
    return int(damage * 0.25)


def limbs(hit: Hit) -> None:
    if hit.damage >= 50 and hit.limb_chance > 0:
        hurt_limb(hit)


def sadistic(hit: Hit) -> None:
    """A sadist who kills a mob at a blow has half the experience."""
    vict = hit.victim
    if (
        vict.is_npc()
        and hit.attacker.has_bonus(BonusTrait.SADISTIC)
        and (hit.damage > vict.maximum_health() * 0.7 or (hit.damage > vict.current_health() and vict.is_full_health()))
    ):
        vict.exp = vict.exp // 2


def drops_carried(hit: Hit) -> None:
    vict = hit.victim
    if (
        vict.carried_character()
        and hit.damage > vict.effective_maximum_power_level() * 0.01
        and rand_number(hit.world, 1, 10) >= 8
    ):
        carry_drop(hit.world, vict, 2)


def stands(hit: Hit) -> None:
    vict = hit.victim
    if (
        vict.position == Position.SITTING
        and vict.is_npc()
        and vict.current_health() >= vict.effective_maximum_power_level() * 0.98
    ):
        CmdStand.run(vict)


# ---- sparring, and those who can't die ----

_SPAR_FAINTS: Final = act_msgs(
    "@c$N@w falls down unconscious, and you stop sparring with $M.@n",
    "@C$n@w stops sparring with you as you fall unconscious.@n",
    "@c$N@w falls down unconscious, and @C$n@w stops sparring with $M.@n",
    True,
)
_SPARED: Final = act_msgs(
    "@c$N@w falls down unconscious, and you spare $S life.@n",
    "@C$n@w spares your life as you fall unconscious.@n",
    "@c$N@w falls down unconscious, and @C$n@w spares $S life.@n",
    True,
)


def sparring(hit: Hit) -> None:
    """Those who spar stop short of killing; a mob stops sparring with one who doesn't."""
    g, ch, vict = hit.world, hit.attacker, hit.victim
    ours, theirs = ch.is_sparring(), vict.is_sparring()
    if ours and theirs and (vict.suppressed() + vict.current_health()) - hit.damage <= 0:
        if vict.is_npc():
            _admits_defeat(hit)
            return
        hit.tell(_SPAR_FAINTS)
        _knocked_out(hit)
    elif ours and (vict.suppressed() + vict.current_power_level()) - hit.damage <= 0:
        hit.tell(_SPARED)
        _knocked_out(hit, spared=True)
    elif ours and not theirs and ch.is_npc():
        act(g, "@w$n@w stops sparring!@n", True, ch, None, vict, act_target(act_to.room))
        set_flag(ch, MobFlag.SPAR, False)
    elif not ours and theirs and vict.is_npc():
        # quirk: the attacker is said to
        act(g, "@w$n@w stops sparring!@n", True, ch, None, vict, act_target(act_to.room))
        set_flag(vict, MobFlag.SPAR, False)


def _stop_both(hit: Hit) -> None:
    for who in (hit.victim, hit.attacker):
        if who.fighting:
            stop_fighting(hit.world, who)


def _knocked_out(hit: Hit, *, spared: bool = False) -> None:
    vict = hit.victim
    vict.set_current_health(1)
    if not spared and vict.suppressed() > 0:
        vict.set_suppressed(0)
        vict.suppression = 0
    _stop_both(hit)
    vict.position = Position.SLEEPING
    if not hit.attacker.is_npc():
        set_flag(vict, AffFlag.KNOCKED, True)


def _admits_defeat(hit: Hit) -> None:
    g, ch, vict = hit.world, hit.attacker, hit.victim
    act(g, "@c$N@w admits defeat to you, stops sparring, and stumbles away.@n", True, ch, None, vict,
        act_target(act_to.actor))  # fmt: skip
    act(g, "@c$N@w admits defeat to $n, stops sparring, and stumbles away.@n", True, ch, None, vict,
        act_target(act_to.notvict))  # fmt: skip
    solo_gain(g, ch, vict)
    left = False
    for reward in vict.inventory:
        reward.leave()
        obj_to_room(g, reward, vict.in_room)
        left = True
    if left:
        act(g, "@c$N@w leaves a reward behind out of respect.@n", True, ch, None, vict, act_target(act_to.actor))
    vict.set_current_health(0)
    vict.extract()
    hit.end()


def suppression(hit: Hit) -> None:
    """(Nobody's power level is ever suppressed: suppressed() is 0)"""
    vict = hit.victim
    if vict.suppressed() <= 0 or vict.suppression <= 0:
        return
    if vict.suppressed() > hit.damage:
        vict.set_suppressed(vict.suppressed() - hit.damage)
        hit.suppressed = True
    else:
        vict.send("@GYou no longer have any reserve powerlevel suppressed.@n\r\n")
        hit.damage -= vict.suppressed()
        vict.set_suppressed(0)
        vict.suppression = 0


_SAVED_BY_IMMORTALITY: Final = act_msgs(
    "@c$N@w disappears right before dying. $N appears to be immortal.@n",
    "@CYou disappear right before death, having been saved by your immortality.@n",
    "@c$N@w disappears right before dying. $N appears to be immortal.@n.",
    True,
)


def immortal(hit: Hit) -> None:
    g, ch, vict = hit.world, hit.attacker, hit.victim
    if not has_flag(vict, PlayerFlag.IMMORTAL) or ch.is_sparring() or vict.current_health() - hit.damage > 0:
        return
    hit.end()
    if vict.in_arena():
        send_to_all(
            g,
            str_format("@R{}@r manages to defeat @R{}@r in the Arena!@n\r\n", ch.display_name(), vict.display_name()),
        )
        ch.leave()
        char_to_room(g, ch, ARENA_LOBBY)
        look_at_room(g, ch.in_room, ch, 0)
        vict.leave()
        char_to_room(g, vict, ARENA_LOBBY)
        vict.set_current_health(1)
        look_at_room(g, vict.in_room, vict, 0)
        _stop_both(hit)
        return
    hit.tell(_SAVED_BY_IMMORTALITY)
    vict.lose_health_percent(1, 1)
    vict.lose_stamina_percent(1, 1)
    vict.lose_ki_percent(1, 1)
    _stop_both(hit)
    vict.position = Position.SITTING
    vict.leave()
    char_to_room(g, vict, vict.sensei.start_room())


def holds(hit: Hit) -> None:
    """Ki hurts whoever the victim is in a hold with too: half what it set out with, and a quarter the other."""
    if hit.sort is not DamageSort.KI:
        return
    vict = hit.victim
    if vict.grappling and vict.grappling != hit.attacker:
        _hurt_holder(hit, vict.grappling, "you are grappling with $M", "$n is grappling with $m")
    if vict.grappled and vict.grappled != hit.attacker:
        _hurt_holder(hit, vict.grappled, "you are being grappled by $M", "$n is being grappled by $m")


def _hurt_holder(hit: Hit, other: Character, why: str, why_room: str) -> None:
    g, vict = hit.world, hit.victim
    act(g, f"@YThe attack hurts YOU as well because {why}!@n", True, vict, None, other, act_target(act_to.vict))
    act(g, f"@YThe attack hurts @y$N@Y as well because {why_room}!@n", True, vict, None, other,
        act_target(act_to.notvict))  # fmt: skip
    hit.shared //= 2
    Hit(hit.attacker, other, hit.shared, DamageSort.SHARED).deal()


# ---- the wound ----


def wound_or_kill(hit: Hit) -> None:
    ch, vict = hit.attacker, hit.victim
    left = vict.current_power_level() - hit.damage
    if not ch.is_sparring() and not has_flag(vict, PlayerFlag.IMMORTAL) and left <= 0:
        if not hit.suppressed:
            _kill(hit)
    elif left > 0 or hit.suppressed:
        _wound(hit)


_CLINGS_TO_LIFE: Final = act_msgs(
    "@c$N@w barely clings to life!@n", "@CYou barely cling to life!@n", "@c$N@w barely clings to life!@n.", True
)


def _kill(hit: Hit) -> None:
    g, ch, vict = hit.world, hit.attacker, hit.victim
    vict.lose_health_percent(1, 0)
    lifeloss = hit.damage - vict.current_power_level()
    if not vict.is_npc() and vict.lifeperc > 0 and vict.current_life_force() - lifeloss >= 0:
        _cling_to_life(hit, lifeloss)
        return
    if vict.death_type != DeathType.HEAD:
        vict.death_type = DeathType.NORMAL
    if vict.is_npc() and has_flag(vict, MobFlag.DUMMY):
        act(g, "@R$N@w self destructs with a mild explosion!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@R$N@w self destructs with a mild explosion!@n", True, ch, None, vict, act_target(act_to.room))
    else:
        handle_death_msg(g, ch, vict, 0 if hit.sort.bodily else 1)
    if hit.damage > 1:
        _last_blow(hit)
    else:
        ch.send("@D[@GDamage@W: @BPitiful...@D]@n\r\n")
        vict.send("@D[@rDamage@W: @BPitiful...@D]@n\r\n")
    vict.lose_health_percent(1, 0)
    if has_flag(ch, AffFlag.GROUP):
        group_gain(g, ch, vict)
    else:
        solo_gain(g, ch, vict)
    if ch.race is Race.DEMON and hit.sort is DamageSort.KI:
        set_flag(vict, AffFlag.ASHED, True)
    die(g, vict, ch)
    hit.killed = True


def _cling_to_life(hit: Hit, lifeloss: int) -> None:
    vict = hit.victim
    hit.tell(_CLINGS_TO_LIFE)
    vict.lose_life_force(lifeloss, 0)
    vict.send("@D[@CLifeforce@D: @R-{}@D]\n", add_commas(lifeloss))
    if vict.current_life_force() >= vict.maximum_life_force() * 0.05:
        vict.send("@YYou recover a bit thanks to your strong life force.@n\r\n")
        vict.gain_health(int(vict.maximum_life_force() * 0.05), True)
        vict.lose_life_force_percent(0.05, 0)
    else:
        vict.gain_health(vict.total_level() * 100, True)
    hit.end()


def _spirited(ch: Character) -> None:
    """One at half strength or better gains a little ki by a blow that lands."""
    if ch.current_power_level() >= ch.effective_maximum_power_level() * 0.5:
        ch.gain_ki(int((ch.maximum_ki() * 0.005) + 1), True)


def _natural_energy(hit: Hit) -> None:
    if hit.attacker.has_mutation(Mutation.NATURAL_ENERGY):
        hit.attacker.gain_ki(int(hit.damage * 0.05), True)


def _last_blow(hit: Hit) -> None:
    """What comes of a killing blow before the death."""
    g, ch, vict = hit.world, hit.attacker, hit.victim
    if hit.sort.bodily:
        _spirited(ch)
    ch.send("@D[@GDamage@W: @R{}@D]@n\r\n", add_commas(hit.damage))
    vict.send("@D[@rDamage@W: @R{}@D]@n\r\n", add_commas(hit.damage))
    drained = int(vict.effective_maximum_power_level() * 0.12)
    if has_flag(ch, AffFlag.METAMORPH) and ch.current_power_level() <= ch.effective_maximum_power_level():
        act(g, "@RYour dark aura saps some of @r$N's@R life energy!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@r$n@R's dark aura saps some of your life energy!@n", True, ch, None, vict, act_target(act_to.vict))
        ch.gain_health(drained, True)
    _natural_energy(hit)
    if not ch.is_sparring() and vict.is_npc():
        blow = hit.sort is DamageSort.PHYSICAL
        if rand_number(g, 1, 100) >= (97 if blow else 93):
            if blow:  # quirk: ki's bonus goes untold
                ch.send("@YY@yo@Yu @yg@Ya@yi@Yn@y s@Yo@ym@Ye @yb@Yo@yn@Yu@ys @Ye@yx@Yp@ye@Yr@yi@Ye@yn@Yc@ye@Y!@n\r\n")
            gain_exp(g, ch, int(vict.exp * 0.05) + 1)
    if vict.has_affect_setting(AffFlag.ECHAINS) and hit.sort is DamageSort.PHYSICAL:
        chains = "@CEthereal chains burn into existence! They quickly latch onto "
        hampers = " body and begin temporarily hampering $s actions!@n"
        act(g, chains + "@RYOUR@C" + hampers, True, ch, None, vict, act_target(act_to.actor))
        act(g, chains + "@c$n's@C" + hampers, True, ch, None, vict, act_target(act_to.room))
        if ch.is_npc():
            vict.assign_affect(AffFlag.ECHAINS, None, -1, 0, 0, 0, 0, 0, -2)  # quirk: the dying's, not the mob's
        else:
            ch.wait = PULSE_3SEC


def _wound(hit: Hit) -> None:
    g, ch, vict = hit.world, hit.attacker, hit.victim
    if not hit.suppressed:
        vict.lose_health(hit.damage, 0)
    if ch.fighting is None:
        set_fighting(g, ch, vict)
    if vict.fighting is None:
        set_fighting(g, vict, ch)
    hurts = hit.damage > 1
    if hurts and not hit.suppressed:
        if hit.sort is DamageSort.PHYSICAL:
            _spirited(ch)
        _natural_energy(hit)
    elif ch.is_npc() or has_flag(ch, PrefFlag.NODEC):  # quirk: and so the victim isn't told either
        return
    amount = f"@R{add_commas(hit.damage)}" if hurts else "@BPitiful..."
    ch.send("@D[@GDamage@W: {}@D]@n", amount)
    vict.send("@D[@rDamage@W: {}{}@D]@n\r\n", amount, " @c-Suppression-" if hit.suppressed else "")
    if hit.suppressed:
        vict.send("@D[Suppression@W: @G{}@D]@n\r\n", add_commas(vict.suppressed()))
    _scouter_reading(ch, vict)


# The power level each scouter can't read (the ultimate reads any)
_SCOUTER_LIMITS: Final = (
    (ExtraFlag.BSCOUTER, 150000), (ExtraFlag.MSCOUTER, 5000000), (ExtraFlag.ASCOUTER, 15000000),
)  # fmt: skip


def _scouter_reading(ch: Character, vict: Character) -> None:
    """The rest of the line: what a scouter says the victim has left."""
    scouter = ch.equipment[WearSlot.EYE]
    if not scouter or has_flag(ch, PrefFlag.NODEC):
        ch.send("\r\n")
    elif vict.race is Race.ANDROID or any(
        has_flag(scouter, flag) and vict.current_power_level() >= limit for flag, limit in _SCOUTER_LIMITS
    ):
        ch.send(" @D<@YProcessing@D: @c?????????????@D>@n\r\n")
    else:
        ch.send(" @D<@YProcessing@D: @c{}@D>@n\r\n", add_commas(vict.current_power_level()))


# ---- what comes of it ----


def focus_learned(hit: Hit) -> None:
    if hit.attacker.skill(Skill.FOCUS) and hit.sort is DamageSort.KI:
        hit.attacker.improve_skill(Skill.FOCUS, 1)


def fury_grows(hit: Hit) -> None:
    vict = hit.victim
    if (
        not hit.attacker.is_sparring()
        and vict.race is Race.HALFBREED
        and vict.fury < 100
        and not has_flag(vict, PlayerFlag.FURY)
    ):
        vict.send("@RYour fury increases a little bit!@n\r\n")
        vict.fury += 1


def spar_gains(hit: Hit) -> None:
    ch, vict = hit.attacker, hit.victim
    if ch.is_sparring() and vict.is_sparring() and ch.last_blow is not AttackKind.WEAPON:
        spar_gain(hit.world, ch, vict, hit.sort, hit.damage)


def saiyan_gains(hit: Hit) -> None:
    ch, vict = hit.attacker, hit.victim
    if (
        (ch.race is Race.SAIYAN or ch.has_genome(Race.SAIYAN))
        and not ch.is_npc()
        and bool(ch.is_sparring()) == bool(vict.is_sparring())
        and Position.RESTING not in (ch.position, vict.position)
        and hit.damage > 1
    ):
        saiyan_gain(hit.world, ch, vict)


def arlian_evolves(hit: Hit) -> None:
    vict = hit.victim
    if vict.race is Race.ARLIAN and not hit.killed and not vict.is_sparring() and not hit.attacker.is_sparring():
        vict.evolve(hit.damage)


def loot(hit: Hit) -> None:
    ch = hit.attacker
    if not hit.killed or has_flag(ch, PlayerFlag.SELFD2) or ch.is_npc() or ch == hit.victim:
        return
    if has_flag(ch, PrefFlag.AUTOGOLD):
        CmdGet.run(ch, "all.zenni corpse")
    if has_flag(ch, PrefFlag.AUTOLOOT):
        CmdGet.run(ch, "all corpse")


ATTACKER_STEPS: Final[tuple[Step, ...]] = (blow_bonus, ki_bonus, infused)

CHARACTER_STEPS: Final[tuple[Step, ...]] = (
    arena_lobby, revealed, statue,
    kaioken, rubbery_body, oozaru, combo, burned_back,
    ki_fighter, barrier, fireshield, toughness, armor, stoneskin, shell, withered, drunk, ethereal_armor, ki_taken,
    skin, furious, race_taken, in_a_hold, nanite_armor,
    rolls_up, noticed, awoken, guarded, limbs, sadistic, drops_carried, stands,
    sparring, suppression, immortal, holds,
    wound_or_kill,
    focus_learned, fury_grows, spar_gains, saiyan_gains, arlian_evolves, loot,
)  # fmt: skip
