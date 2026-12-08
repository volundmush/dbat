"""What mobs do on their own, as libs/dbat/src/systems/mobact.cpp: mobile_activity() each mob pulse, and the taunts
mobs make in a fight. A mob's memory of who attacked it is Character's (remember_attacker(), remembers(),
forget_attackers()).

Each pulse, every mob whose special procedure doesn't keep it busy, and who is awake, goes through its behaviours in
order: scavenging, wandering, answering a huge attack, aggression, joining its original's fight, escaping an absorber,
waking, a shopkeeper's purge, avenging itself, taunting its foe, helping a mob under attack, and stealing. The order is
part of the game: the behaviours roll the one random generator. (Their pure tests come cheapest first: there are
thousands of mobs, and a behaviour's call costs what one long function's didn't.)"""

from __future__ import annotations

from dataclasses import dataclass

from dbat.commands.movement import perform_move
from dbat.commands.objects import perform_get_from_room
from dbat.consts import (
    AffFlag,
    Direction,
    ExtraFlag,
    ItemType,
    MobFlag,
    Position,
    PrefFlag,
    RoomFlag,
    ShopFlag,
    act_to,
)
from dbat.entities import Character, Object, Shop
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import room_get_zone, room_sunken
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, obj_vnum
from dbat.systems.shop import ok_shop_room, shop_producing
from dbat.systems.spec_procs import npc_steal, shop_keeper
from dbat.systems.spells import roll_skill
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import axion_dice, rand_number
from dbat.vnum import raw_or_none
lazy from dbat.commands.movement import CmdFly, CmdWake
lazy from dbat.commands.offense.beasts import CmdBite
lazy from dbat.commands.offense.melee import CmdElbow, CmdKick, CmdPunch
lazy from dbat.commands.other.grapple import CmdEscape

__all__ = ["mobile_activity"]


def mobile_activity(g: GameWorld) -> None:
    """The mobs' pulse: each mob, in the world's order, unless it's busy, does what its behaviours say (in this order,
    which is the C++'s; new behaviours go here)."""
    for ch in g.each_character():
        if ch.is_mob() and not _busy(ch):
            _scavenge(ch)
            _wander(ch)
            _answer_huge_attack(ch)
            _aggression(ch)
            _join_original_fight(ch)
            _escape_absorber(ch)
            _wake(ch)
            _purge_shop(ch)
            _avenge(ch)
            _taunt_foe(ch)
            _help(ch)
            _steal(ch)


def _busy(ch: Character) -> bool:
    """Its special procedure kept it busy (one that has gone is dropped, with a word to the log), or it's asleep."""
    g = ch.world
    if has_flag(ch, MobFlag.SPEC) and not g.no_specials:
        index = nn(g.mob_proto(ch.nr))
        if index.func is None:
            missing = "SYSERR: {} (#{:d}): Attempting to call non-existing mob function."
            mud_log(str_format(missing, ch.display_name(), raw_or_none(ch.mob_vnum())))
            set_flag(ch, MobFlag.SPEC, False)
        elif index.func(ch, ch, None, ""):  # type: ignore[operator]
            return True
    return not ch.is_awake()


# ---- picking things up ----

_SCAVENGE_LINES = (
    "$n@W says, '@CFinders keepers, losers weepers.@W'@n",
    "$n@W says, '@CPeople always leaving their garbage JUST LYING AROUND. The nerve....@W'@n",
    "$n@W says, '@CWho would leave this here? Oh well..@W'@n",
    "$n@W says, '@CI always wanted one of these.@W'@n",
    "$n@W looks around quickly to see if anyone is paying attention.@n",
)


def _player_present(ch: Character) -> bool:
    if ch.in_room:
        for vict in ch.world.room_people(ch.in_room):
            if not vict.is_npc():
                return True
    return False


def _scavenge(ch: Character) -> None:
    """A humanoid now and then picks up the costliest thing lying about, when no player is watching (or, if one is,
    when it's very lucky)."""
    g = ch.world
    if not (
        not ch.fighting
        and ch.is_humanoid()
        and not has_flag(ch, MobFlag.NOSCAVENGER)
        and not has_flag(ch, MobFlag.NOKILL)
        and (not _player_present(ch) or axion_dice(g, 0) > 118)
        and g.room_contents_slot(ch.in_room)
        and rand_number(g, 1, 100) >= 95
    ):
        return
    most = 1
    best: Object | None = None
    for obj in g.room_contents(ch.in_room):
        if ch.can_get_object(obj) and obj.cost > most:
            best = obj
            most = obj.cost
    if (
        best is not None
        and ch.can_get_object(best)
        and best.type_flag != ItemType.BED
        and not best.posted_to
        and not has_flag(best, ExtraFlag.NOPICKUP)
    ):
        act(_SCAVENGE_LINES[rand_number(g, 1, 5) - 1], True, ch, None, None, act_target(act_to.room))
        perform_get_from_room(ch, best)


# ---- moving about ----


def _wander(ch: Character) -> None:
    """A mob standing idle, not a sentinel, tame or held, sometimes takes a random way out: never into a death trap or
    a room mobs keep out of, nor out of its zone if it stays in its zone."""
    g = ch.world
    if (
        ch.position != Position.STANDING
        or ch.fighting
        or ch.absorbby
        or has_flag(ch, MobFlag.SENTINEL)
        or has_flag(ch, AffFlag.TAMED)
    ):
        return
    door = Direction.by_id(rand_number(g, 0, 18))
    if door is None or not ch.can_go(door):
        return
    to = nn(ch.exit(door)).to_room
    room = g.room(to)
    if (
        not has_flag(room, RoomFlag.NOMOB)
        and not has_flag(room, RoomFlag.DEATH)
        and (not has_flag(ch, MobFlag.STAY_ZONE) or room_get_zone(g, to) == room_get_zone(g, ch.in_room))
        and rand_number(g, 1, 2) == 2
        and not has_flag(ch, AffFlag.PARALYZE)
        and ch.gets_past_blockers()
    ):
        perform_move(ch, door, True)


# ---- fighting ----

_HUGE_ATTACKS = (obj_vnum(82), obj_vnum(83))


def _answer_huge_attack(ch: Character) -> None:
    """A huge attack being charged in the room: the mob leaps at whoever is charging it (each one there)."""
    g = ch.world
    for attack in g.room_contents(ch.in_room):
        if ch.fighting or has_flag(ch, MobFlag.NOKILL) or obj_get_vnum(attack) not in _HUGE_ATTACKS:
            continue
        user = attack.user
        if user is not None:
            act("@W$n@R leaps at @C$N@R desperately!@n", True, ch, None, user, act_target(act_to.room))
            act("@W$n@R leaps at YOU desperately!@n", True, ch, None, user, act_target(act_to.vict))
            (CmdPunch if ch.is_humanoid() else CmdBite).run(ch, user.display_name())


@dataclass(frozen=True, slots=True)
class _Threat:
    """What an aggressive mob says as it goes for a player: to them, and to the room; or, if they were hiding or
    sneaking, the same with its noticing them first."""

    to_vict: str
    to_room: str
    unseen_to_vict: str
    unseen_to_room: str

    def say(self, ch: Character, vict: Character, unseen: bool) -> None:
        to_vict, to_room = (self.unseen_to_vict, self.unseen_to_room) if unseen else (self.to_vict, self.to_room)
        act(to_vict, True, ch, None, vict, act_target(act_to.vict))
        act(to_room, True, ch, None, vict, act_target(act_to.notvict))


_SHOUT = _Threat(
    "@w'I am going to get you!' @C$n@w shouts at you!@n",
    "@w'I am going to get you!' @C$n@w shouts at @c$N@w!@n",
    "@C$n@w notices YOU.\n@w'I am going to get you!' @C$n@w shouts at you!@n",
    "@C$n@w notices @c$N@w.\n@w'I am going to get you!' @C$n@w shouts at @c$N@w!@n",
)
_GROWL = _Threat(
    "@C$n @wgrowls viciously at you!@n",
    "@C$n @wgrowls viciously at @c$N@w!@n",
    "@C$n@w notices YOU.\n@C$n @wgrowls viciously at you!@n",
    "@C$n@w notices @c$N@w.\n@C$n @wgrowls viciously at @c$N@w!@n",
)


def _spots(ch: Character, vict: Character, spot_roll: int) -> bool:
    """Whether an aggressive mob takes vict for its prey: a player it can see, not too new, of the alignment it hates
    (if it hates one), not hidden or sneaking past it."""
    return not (
        vict is ch
        or ch.fighting
        or not ch.can_see(vict)
        or vict.is_npc()
        or has_flag(vict, PrefFlag.NOHASSLE)
        or (has_flag(ch, MobFlag.AGGR_EVIL) and vict.alignment < 50)
        or (has_flag(ch, MobFlag.AGGR_GOOD) and vict.alignment > -50)
        or vict.total_level() < 5
        or (has_flag(vict, AffFlag.HIDE) and vict.skill(Skill.HIDE) > spot_roll)
        or (has_flag(vict, AffFlag.SNEAK) and vict.skill(Skill.MOVE_SILENTLY) > spot_roll)
    )


def _flies_to_match(ch: Character, vict: Character) -> bool:
    """Takes off after a flying prey (a humanoid above level 10 can), or lands for one on the ground; True if it did."""
    if (
        has_flag(vict, AffFlag.FLYING)
        and not has_flag(ch, AffFlag.FLYING)
        and ch.is_humanoid()  # asked of animals too, so they never take off (L3, kept: animals don't fly)
        and ch.total_level() > 10
    ) or (not has_flag(vict, AffFlag.FLYING) and has_flag(ch, AffFlag.FLYING)):
        CmdFly.run(ch)
        return True
    return False


def _go_for(ch: Character, vict: Character) -> bool:
    """An aggressive mob going for its prey: a humanoid shouts, then flies or lands to match it, or punches; an
    animal flies or lands to match it, or growls and bites. False if it only flew or landed (it looks on)."""
    unseen = has_flag(vict, AffFlag.HIDE) or has_flag(vict, AffFlag.SNEAK)
    if ch.is_humanoid():
        _SHOUT.say(ch, vict, unseen)
        if _flies_to_match(ch, vict):
            return False
        CmdPunch.run(ch, vict.display_name())
    else:
        if _flies_to_match(ch, vict):
            return False
        _GROWL.say(ch, vict, unseen)
        CmdBite.run(ch, vict.display_name())
    return True


def _aggression(ch: Character) -> None:
    """An aggressive mob goes for the first player it spots, once it has waited out its aggression timer (each
    player spotted while it waits counts towards it)."""
    if not has_flag(ch, MobFlag.AGGRESSIVE) or has_flag(ch, AffFlag.PARALYZE):
        return
    g = ch.world
    spot_roll = rand_number(g, 1, ch.total_level() + 10)
    for vict in g.room_people(ch.in_room):
        if not _spots(ch, vict, spot_roll):
            continue
        if ch.aggtimer < 8:
            ch.aggtimer += 1
            continue
        ch.aggtimer = 0
        if _go_for(ch, vict):
            break


def _join_original_fight(ch: Character) -> None:
    """A mob someone switched out of now and then joins the fight its original is in, with a kick, an elbow or a
    punch."""
    g = ch.world
    original = ch.original
    if original is None or rand_number(g, 1, 5) < 4:
        return
    targ = original.fighting
    if targ is None or ch.fighting:
        return
    if rand_number(g, 1, 5) >= 4:
        CmdKick.run(ch, targ.name)
    elif rand_number(g, 1, 5) >= 4:
        CmdElbow.run(ch, targ.name)
    else:
        CmdPunch.run(ch, targ.name)


# The C++'s "Be helpful" and "Help those under attack!" came between these two, both disabled by a false first test,
# so neither does anything (not even roll a die).


def _escape_absorber(ch: Character) -> None:
    if ch.absorbby and rand_number(ch.world, 1, 3) == 3:
        CmdEscape.run(ch)


def _wake(ch: Character) -> None:
    if ch.position == Position.SLEEPING and rand_number(ch.world, 1, 3) == 3:
        CmdWake.run(ch)


def _purge_shop(ch: Character) -> None:
    """A shopkeeper, once a day, sells off (for its cost, to itself) what it has that its shop doesn't make."""
    g = ch.world
    if g.now() - ch.lastpl <= 86400 or ch.special_procedure() is not shop_keeper:
        return
    ch.lastpl = g.now()
    shop: Shop | None = None
    for s in g.shops.all():  # the last shop it keeps
        if s.keeper == ch.nr:
            shop = s
    if shop is None:  # a builder can take a keeper's shop away
        return
    for obj in ch.inventory:
        if not shop_producing(obj, shop):
            ch.gold += obj.cost
            obj.extract()


def _avenge(ch: Character) -> None:
    """A humanoid that remembers attackers goes for the first it sees again (unless it's too weak to)."""
    g = ch.world
    if (
        not ch.mob_specials.memory
        or not ch.is_humanoid()
        or has_flag(ch, MobFlag.DUMMY)
        or has_flag(ch, AffFlag.PARALYZE)
    ):
        return
    for vict in g.room_people(ch.in_room):
        if (
            vict.is_npc()
            or not ch.can_see(vict)
            or has_flag(vict, PrefFlag.NOHASSLE)
            or ch.fighting
            or ch.current_power_level() <= ch.effective_maximum_power_level() // 100
        ):
            continue
        if ch.remembers(vict):
            fiend = "'Hey!  You're the fiend that attacked me!!!', exclaims $n."
            act(fiend, False, ch, None, None, act_target(act_to.room))
            CmdPunch.run(ch, vict.display_name())
            break


def _taunt_foe(ch: Character) -> None:
    if ch.fighting and rand_number(ch.world, 1, 30) >= 25:
        _mob_taunt(ch)


def _help(ch: Character) -> None:
    """A helper (who can see, and isn't charmed) jumps to the aid of the first humanoid mob a player is fighting."""
    g = ch.world
    if not has_flag(ch, MobFlag.HELPER) or has_flag(ch, AffFlag.BLIND) or has_flag(ch, AffFlag.CHARM):
        return
    for vict in g.room_people(ch.in_room):
        foe = vict.fighting
        if ch is vict or not vict.is_npc() or foe is None or foe.is_npc() or ch is foe:
            continue
        if vict.is_humanoid():
            act("$n jumps to the aid of $N!", False, ch, None, vict, act_target(act_to.room))
            CmdPunch.run(ch, foe.display_name())
            break


def _guarded_shop(ch: Character) -> bool:
    """Whether a shopkeeper is here, in their shop, and the shop doesn't allow stealing."""
    g = ch.world
    for vict in g.room_people(ch.in_room):
        if vict.special_procedure() is shop_keeper:
            shop = next((s for s in g.shops.all() if s.keeper == vict.nr), None)
            if shop is not None and ok_shop_room(shop, vict.in_room) and ShopFlag.ALLOW_STEAL not in shop.bitvector:
                return True
    return False


def _steal(ch: Character) -> None:
    """A Kabito student steals from the first humanoid here it may, no higher in level than itself, whose pocket its
    sleight of hand gets into; never under a watching shopkeeper's nose."""
    if ch.sensei is not Sensei.KABITO or _guarded_shop(ch):
        return
    for vict in ch.world.room_people(ch.in_room):
        if (
            vict is ch
            or (has_flag(ch, MobFlag.WIMPY) and vict.is_awake())
            or not vict.is_humanoid()
            or (vict.is_npc() and has_flag(vict, MobFlag.NOKILL))
            or ch.mob_vnum() == vict.mob_vnum()
        ):
            continue
        if ch.total_level() >= vict.total_level() and roll_skill(ch, Skill.SLEIGHT_OF_HAND):
            npc_steal(ch, vict)
            return


# ---- taunts ----

# The taunts, as (what the room sees, what the victim sees), the last one each switch's default.
_ANIMAL_TAUNTS = (
    ("@C$n@W growls viciously at @c$N@W!@n", "@C$n@W growls viciously at you!@n"),
    ("@C$n@W snaps $s jaws at @c$N@W!@n", "@C$n@W snaps $s jaws at you!@n"),
    (
        "@C$n@W is panting heavily from $s struggle with @c$N@W!@n",
        "@C$n@W is panting heavily from $s struggle with you!@n",
    ),
    (
        "@C$n@W circles around @c$N@W trying to get a better position!@n",
        "@C$n@W circles around you trying to find a weak spot!@n",
    ),
    (
        "@C$n@W jumps up slightly in an attempt to threaten @c$N@W!@n",
        "@C$n@W jumps up slightly in an attempt to threaten you!@n",
    ),
    (
        "@C$n@W turns sideways while facing @c$N@W in an attempt to appear larger and more threatening!@n",
        "@C$n@W turns sideways while facing you in an attempt to appear larger and more threatening!@n",
    ),
    (
        "@C$n@W roars with the full power of its lungs at @c$N@W!@n",
        "@C$n@W roars with the full power of its lungs at you!@n",
    ),
    ("@C$n@W staggers from the strain of fighting.@n", "@C$n@W staggers from the strain of fighting.@n"),
    (
        "@C$n@W slumps down for a moment before regaining $s guard against @c$N@W!@n",
        "@C$n@W slumps down for a moment before regaining $s guard against you!@n",
    ),
    (
        "@C$n's@W eyes dart around as $e seems to look for safe places to run.@n",
        "@C$n's@W eyes dart around as $e seems to look for safe places to run.@n",
    ),
    (
        "@C$n@W jumps past @c$N@W before turning and facing $M again!@n",
        "@C$n@W jumps past you before turning and facing you again!@n",
    ),
    (
        "@C$n@W watches @c$N@W with a threatening gaze while $e looks for a weakness!@n",
        "@C$n@W watches you with a threatening gaze while $e looks for a weakness!@n",
    ),
)

_UNDERWATER_TAUNTS = (
    (
        "@C$n@W snaps $s jaws at @c$N@W which causes a torrent of bubbles to float upward!@n",
        "@C$n@W snaps $s jaws at you which causes a torrent of bubbles to float upward!@n",
    ),
    ("@C$n@W thrashes around in the water!@n", "@C$n@W thrashes around in the water!@n"),
    (
        "@C$n@W swims past @c$N@W before turning and facing $M again!@n",
        "@C$n@W swims past you before turning and facing you again!@n",
    ),
    (
        "@C$n@W begins to slowly circle @c$N@W while looking for an opening!@n",
        "@C$n@W begins to slowly circle you while looking for an opening!@n",
    ),
    (
        "@C$n@W swims backward in an attempt to gain a safe distance from @C$N's@W aggression.@n",
        "@C$n@W swims backward in an attempt to gain a safe distance from you.@n",
    ),
    (
        "@C$n@W swims toward the side of @C$N@W in an attempt to flank $M!@n",
        "@C$n@W swims toward the side of you in an attempt to flank you!@n",
    ),
    ("@C$n@W swims upward before darting down past @c$N@W!@n", "@C$n@W swims upward before darting down past you!@n"),
)

_FLYING_TAUNTS = (
    (
        "@C$n@W flies around @c$N@W slowly while looking for an opening!@n",
        "@C$n@W flies around you slowly while looking for an opening!@n",
    ),
    ("@C$n@W floats slowly while scowling at @c$N@W!@n", "@C$n@W floats slowly while scowling at you!@n"),
    ("@C$n@W spits at @c$N@W!@n", "@C$n@W spits at you!@n"),
    (
        "@C$n@W looks at @c$N@W as if $e is weighing $s options.@n",
        "@C$n@W looks at you as if $e is weighing $s options.@n",
    ),
    (
        "@C$n@W scowls at @c$N@W while changing $s position carefully!@n",
        "@C$n@W scowls at you while changing $s position carefully!@n",
    ),
    ("@C$n@W flips backward a short way away from @c$N@W!@n", "@C$n@W flips backward a short way away from you!@n"),
    (
        "@C$n@W moves slowly to the side of @c$N@W while watching $M carefully.@n",
        "@C$n@W moves slowly to the side of you while watching you carefully.@n",
    ),
    (
        "@C$n@W flexes $s arms in an attempt to threaten @C$N@W.@n",
        "@C$n@W flexes $s arms threaten in an attempt to threaten you@W.@n",
    ),
    (
        "@C$n@W raises an arm in front of $s body as a defense.@n",
        "@C$n@W raises an arm in front of $s body as a defense.@n",
    ),
    (
        "@C$n@W feints a punch toward @c$N@W that misses by a mile.@n",
        "@C$n@W feints a punch toward you that misses by a mile.@n",
    ),
)

_ANDROID_SPARKS = (
    "@C$n@W has sparks come off them that land on @c$N@W!@n@n",
    "@C$n@W has sparks come off them that land on you!@n",
)

_STANDING_TAUNTS = (
    (
        "@C$n@W shuffles around @c$N@W slowly while looking for an opening!@n",
        "@C$n@W shuffles around you slowly while looking for an opening!@n",
    ),
    ("@C$n@W scowls @c$N@W!@n", "@C$n@W scowls at you!@n"),
    ("@C$n@W spits at @c$N@W!@n", "@C$n@W spits at you!@n"),  # an android's are _ANDROID_SPARKS
    (
        "@C$n@W looks at @c$N@W as if $e is weighing $s options.@n",
        "@C$n@W looks at you as if $e is weighing $s options.@n",
    ),
    (
        "@C$n@W scowls at @c$N@W while changing $s position carefully!@n",
        "@C$n@W scowls at you while changing $s position carefully!@n",
    ),
    ("@C$n@W flips backward a short way away from @c$N@W!@n", "@C$n@W flips backward a short way away from you!@n"),
    (
        "@C$n@W moves slowly to the side of @c$N@W while watching $M carefully.@n",
        "@C$n@W moves slowly to the side of you while watching you carefully.@n",
    ),
    ("@C$n@W crouches down cautiously.@n", "@C$n@W crouches down cautiously.@n"),
    (
        "@C$n@W moves $s feet slowly to achieve a better balance.@n",
        "@C$n@W moves $s feet slowly to achieve a better balance.@n",
    ),
    ("@C$n@W leaps to a more defensible spot.@n", "@C$n@W leaps to a more defensible spot.@n"),
    (
        "@C$n@W runs a short distance away before skidding to a halt and resuming $s fighting stance.@n",
        "@C$n@W runs a short distance away before skidding to a halt and resuming $s fighting stance.@n",
    ),
    (
        "@C$n@W stands up to $s full height and glares at @C$N@W with burning eyes.@n",
        "@C$n@W stands up to $s full height and glares at you with intense burning eyes.@n",
    ),
    (
        "@C$n@W feints a punch toward @c$N@W that misses by a mile.@n",
        "@C$n@W feints a punch toward you that misses by a mile.@n",
    ),
)


def _taunt(ch: Character, vict: Character, lines: tuple[str, str]) -> None:
    act(lines[0], True, ch, None, vict, act_target(act_to.notvict))
    act(lines[1], True, ch, None, vict, act_target(act_to.vict))


def _mob_taunt(ch: Character) -> None:
    """A mob taunting its foe, or reacting to the fight: an animal on land or under water, or a humanoid (not a
    training dummy) flying or standing. Nobody cares in space; and an intelligent mob under water says nothing."""
    g = ch.world
    if has_flag(g.room(ch.in_room), RoomFlag.SPACE):
        return
    vict = ch.fighting
    if vict is None:
        return

    if not ch.is_humanoid() and not room_sunken(g, ch.in_room):
        _taunt(ch, vict, _ANIMAL_TAUNTS[rand_number(g, 1, 12) - 1])
    elif not ch.is_humanoid():
        _taunt(ch, vict, _UNDERWATER_TAUNTS[rand_number(g, 1, 7) - 1])
    elif not has_flag(ch, MobFlag.DUMMY):
        message = rand_number(g, 1, 10)
        if not room_sunken(g, ch.in_room):
            if has_flag(ch, AffFlag.FLYING):
                _taunt(ch, vict, _FLYING_TAUNTS[message - 1])
            else:
                message = rand_number(g, 1, 13)
                if message == 3 and ch.race is Race.ANDROID:
                    _taunt(ch, vict, _ANDROID_SPARKS)
                else:
                    _taunt(ch, vict, _STANDING_TAUNTS[message - 1])
