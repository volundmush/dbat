"""Special techniques, as libs/dbat/src/commands/misc/techniques.cpp: spiritcontrol, tailhide, nogrow, multiform
(handle_multi_merge), moondust, shell, liquefy, lifeforce, defend, scry, ashcloud (ash_burn), healglow, metamorph,
shimmer, channel, hydromancy, kanso, hayasa, ensnare, adrenaline, fireshield, warppool, obstruct, dimizu and
beacon.

Starting a fight (set_fighting), hurting someone (hurt) and the gains of a kill raise until fighting is ported
(P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

from dbat.combat.kinds import AttackKind, DamageSort
from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import find_char, reject
from dbat.commands.misc.crafting import valid_silk
from dbat.commands.misc.songs import grouped_with
from dbat.commands.movement import do_simple_move, handle_teleport
from dbat.consts import (
    PULSE_1SEC,
    PULSE_2SEC,
    PULSE_3SEC,
    AdminLevel,
    AffFlag,
    Apply,
    Condition,
    Direction,
    ExtraFlag,
    FindFlag,
    Limb,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    Sector,
    Sex,
    act_to,
)
from dbat.db.players.pfile import save_char
from dbat.entities import Character
from dbat.entities.character_utils import (
    mob_proto_of,
    send_to_imm,
)
from dbat.entities.characters import read_mobile
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import room_contents, room_people
from dbat.entities.objects import obj_get_vnum, read_object
from dbat.entities.relocate import char_to_room, obj_to_room
from dbat.entities.room_utils import (
    room_get_dir_option,
    room_get_geffect,
    room_of,
    room_sect,
    room_set_geffect,
    room_sunken,
)
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_room
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill, Spell
from dbat.structs import GameWorld, affected_type, mob_vnum, obj_vnum, room_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.combat import handle_cooldown, hurt
from dbat.systems.fight import die, group_gain, set_fighting, solo_gain
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, parse_int, str_eq_nocase
from dbat.vnum import opt_ge, opt_le, opt_lt

__all__ = [
    "CmdAdrenaline",
    "CmdAshcloud",
    "CmdChannel",
    "CmdDefend",
    "CmdDimizu",
    "CmdEnsnare",
    "CmdFireshield",
    "CmdHayasa",
    "CmdHealingglow",
    "CmdHydromancy",
    "CmdHyoga",
    "CmdKanso",
    "CmdLife",
    "CmdLiquefy",
    "CmdMetamorph",
    "CmdMoondust",
    "CmdMultiform",
    "CmdNogrow",
    "CmdScry",
    "CmdShell",
    "CmdShimmer",
    "CmdSpiritcontrol",
    "CmdStake",
    "CmdTailhide",
    "CmdWarppool",
    "ash_burn",
    "handle_multi_merge",
]


def _is_clone_of(g: GameWorld, tch: Character, ch: Character) -> bool:
    """A multiform of ch's, here with them"""
    return tch is not ch and tch.is_npc() and tch.mob_vnum() == mob_vnum(25) and tch.original is ch


def _generate_multiform(g: GameWorld, ch: Character) -> None:
    clone_vnum = mob_vnum(25)
    if mob_proto_of(g, clone_vnum) is None:
        send_to_imm(g, "Multiform Clone doesn't exist!")
        return

    clone_name = str_format("{}'s Clone", ch.name)
    clone_sdesc = str_format("{}'s @CClone@n", ch.name)
    clone_ldesc = str_format("{}'s @CClone@w is standing here.@n\n", ch.name)

    clone = nn(read_mobile(g, clone_vnum))
    clone.name = clone_name
    clone.short_descr = clone_sdesc
    clone.long_descr = clone_ldesc
    if ch.description:
        clone.description = ch.description
    clone.race = ch.race
    clone.sensei = ch.sensei
    clone.alignment = ch.alignment

    # Make the physical appearance match!
    clone.sex = ch.sex
    clone.hairl = ch.hairl
    clone.hairs = ch.hairs
    clone.hairc = ch.hairc
    clone.skin = ch.skin
    clone.eye = ch.eye
    clone.distfea = ch.distfea
    clone.aura = ch.aura

    clone.weight = ch.weight
    clone.height = ch.height
    clone.size = ch.size
    clone.level = ch.level
    clone.time = dataclasses.replace(ch.time)  # char_copy_time()

    clone.tail_growth = ch.tail_growth
    ch.transclass = ch.transclass  # quirk: sets ch's own, not the clone's

    # Copying these values, but it shouldn't matter because clones no longer work this way.
    clone.basepl = ch.basepl
    clone.baseki = ch.baseki
    clone.basest = ch.basest

    # Bioandroid Genome copy...
    clone.genomes = list(ch.genomes)
    clone.mutations = list(ch.mutations)

    for limb in (Limb.RIGHT_ARM, Limb.LEFT_ARM, Limb.RIGHT_LEG):  # quirk: the left leg isn't copied
        clone.set_limb(limb, ch.limb(limb))

    ch.clones = ch.clones + 1
    clone.original = ch
    char_to_room(g, clone, ch.in_room)
    clone.follow(ch)


def _let_go(g: GameWorld, ch: Character) -> None:
    """A grappler, a grappled one or someone dragged can't hold on to liquid"""
    grappled = ch.grappled
    if grappled is not None:
        grappled.grappling = None
        ch.grappled = None
    grappling = ch.grappling
    if grappling is not None:
        grappling.grappled = None
        ch.grappling = None
    drag = ch.drag
    if drag is not None:
        drag.dragged = None
        ch.drag = None


def _liquefy_cost(g: GameWorld, ch: Character) -> float:
    return (ch.maximum_ki() * 0.002) + 150


_LIQUEFY_SYNTAX = "Syntax: liquefy hide\nSyntax: liquefy explode (target)\r\n"


def _liquefy_fumble(g: GameWorld, ch: Character) -> None:
    act(
        g,
        "@MYour body starts to become loose and sag, but you lose focus and it reverts to its original shape!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@m$n@M's body starts to become loose and sag, but $e seems to return normal a moment later.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    ch.lose_ki(int(_liquefy_cost(g, ch)), 0)


def _liquefy_explode(g: GameWorld, ch: Character, target: str) -> None:
    _let_go(g, ch)
    if not target:
        ch.send(_LIQUEFY_SYNTAX)
        return
    if ch.current_ki() < (ch.maximum_ki() * 0.10) + 150:
        ch.send("You do not have enough ki for that action!@n\r\n")
        return
    vict = find_char(g, ch, search_target(target), FindFlag.CHAR_ROOM, "That target isn't here.\r\n")
    if reject(vict, g, ch):
        return
    if not ch.can_kill(vict, None, 1):
        ch.send("You can't kill them!\r\n")
        return
    if axion_dice(g, 0) > ch.total_level():
        _liquefy_fumble(g, ch)
        ch.wait = PULSE_3SEC
        return
    if ch.speed() < vict.speed():
        act_triple(
            g,
            act_msgs(
                "@MYour body rapidly turns to liquid and flies for @R$N's@M open mouth! However $E easily dodges and avoids your attempt!@n",
                "@m$n@M's body rapidly turns to liquid and flies for @RYOUR@M open mouth! However you are faster and managed to dodge the attempt.@n",
                "@m$n@M's body rapidly turns into liquid and flies for @R$N's@M open mouth! However $E easily dodges and avoids @m$n's@M attempt!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        ch.lose_ki(int(_liquefy_cost(g, ch)), 0)
        if not ch.fighting:
            set_fighting(g, ch, vict)
        if not vict.fighting:
            set_fighting(g, vict, ch)
        ch.wait = PULSE_3SEC
        return
    if ch.current_power_level() < vict.current_power_level() * 2:
        act_triple(
            g,
            act_msgs(
                "@MYour body rapidly turns to liquid and flies for @R$N's@M open mouth! However as you force yourself in through $S mouth $E successfully resists and forces your back out!@n",
                "@m$n@M's body rapidly turns to liquid and flies for @RYOUR@M open mouth! However you think quickly and force $m out before $e has a chance to get fully into your body!@n",
                "@m$n@M's body rapidly turns into liquid and flies for @R$N's@M open mouth! However as $e forces $mself in through @R$N's@M mouth $E manages to resist and force @m$n@M back out!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        ch.lose_ki(int(_liquefy_cost(g, ch)), 0)
        dmg = int(ch.effective_maximum_power_level() * 0.08)
        hurt(g, 0, 0, ch, vict, None, dmg, DamageSort.PHYSICAL)
        ch.wait = PULSE_3SEC
        return
    act_triple(
        g,
        act_msgs(
            "@MYour body rapidly turns to liquid and flies for @R$N's@M open mouth! As you fill $S body you expand outward until $s body explodes into a gory mess!@n",
            "@m$n@M's body rapidly turns to liquid and flies for @RYOUR@M open mouth! As $e fills your body it begins to expand until it is unable to take the strain any longer and explodes!@n",
            "@m$n@M's body rapidly turns into liquid and flies for @R$N's@M open mouth! As $e forces $mself in through @R$N's@M mouth $S body begins to expand until it can't take the strain any longer and explodes!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    ch.lose_ki(int(_liquefy_cost(g, ch)), 0)
    if has_flag(ch, AffFlag.GROUP):
        group_gain(g, ch, vict)
    else:
        solo_gain(g, ch, vict)
    die(g, vict, ch)
    set_flag(ch, AffFlag.LIQUEFIED, True)
    ch.wait = PULSE_3SEC
    handle_cooldown(g, ch, 9)


# How much ki each size of ash cloud takes, and how long it hangs: (intel_mult, ki_share, timer, thickness, aftershock)
_ASH_SIZES = (
    (20, 0.25, 1, 1, ""),
    (10, 0.10, 2, 2, "@WThe ashes ripple with a strong aftershock of power.@n\r\n"),
    (5, 0.05, 4, 3, "@WThe ashes ripple with an intense aftershock of power.@n\r\n"),
)

# Where shimmer goes by name
_SHIMMER_PLACES = (
    ("planet-earth", 300),
    ("planet-namek", 10222),
    ("planet-frigid", 4017),
    ("planet-vegeta", 2200),
    ("planet-konack", 8006),
    ("planet-aether", 12024),
    ("afterlife", 6000),
)


def _shimmer_usage(g: GameWorld, ch: Character) -> None:
    ch.send("Who or where do you want to shimmer to? [target | planet-(planet name) | afterlife]\r\n")
    ch.send("Example: shimmer goku\nExample 2: shimmer planet-earth\r\n")


_SHIMMER_SELF = (
    "Moving to yourself would be kinda impossible wouldn't it? If not that then it would at least be pointless.\r\n"
)


def _hydromancy_syntax(g: GameWorld, ch: Character, first: str) -> None:
    ch.send(first)
    ch.send("Example: hydromancy flood nw\r\n")
    ch.send("\nSyntax 2: hydromancy spike\r\n")


def _hydromancy_spike(g: GameWorld, ch: Character, skill: int, chance: int) -> None:
    cost = int(100 + (ch.skill(Skill.FIGHTING_ARTS) / (1 + (ch.maximum_ki() * 0.5))))
    if ch.current_ki() < cost:
        ch.send("You do not have enough ki to form an ice spike.\r\n")
        return
    if skill < chance:
        ch.lose_ki(cost, 0)
        act(
            g,
            "@CYou press your palms together in front of your body but you fail to produce the proper control to form the spike!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C presses $s palms together and then slowly pulls them apart. Nothing important appears to have happened.",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.improve_skill(Skill.FIGHTING_ARTS, 2)
        return

    obj = None
    if skill >= 100:
        obj = read_object(g, obj_vnum(19058))
    elif skill >= 50:
        obj = read_object(g, obj_vnum(19057))
    elif skill >= 1:
        obj = read_object(g, obj_vnum(19056))
    if obj is None:
        ch.send("You fail to form an ice spike.\r\n")
        return

    ch.lose_ki(cost, 0)
    act(
        g,
        "@CYou press your palms together in front of your body and focusing ki you force water up along your body. That water pools between your palms and as pull your palms apart a @c$p@C forms!@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.actor),
    )
    # quirk: act_to.vict with no victim, so the room never sees it
    act(
        g,
        "@c$n@C presses $s palms together in front of $s body and water begins to flow up $s body and pools between $s palms. Slowly pulling them apart reveals a @c$p@C as it forms between them!@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.vict),
    )
    if obj.weight + ch.carried_weight() <= ch.maximum_carry_weight():
        ch.inventory.add(obj)
    else:
        ch.send("You are unable to hold it and so let it go at your feet.\r\n")
        act(g, "@C$n@w drops an ice spike.@n", True, ch, None, None, act_target(act_to.room))
        obj_to_room(g, obj, ch.in_room)
    ch.improve_skill(Skill.FIGHTING_ARTS, 1)
    ch.con_cooldown = 10


def _flood_over(g: GameWorld, ch: Character, vict: Character, dir_: Direction, cost: int) -> None:
    """What the flood does to someone else in the room"""
    if not ch.can_kill(vict, None, 1):
        # quirk: act_to.vict with no victim, so vict isn't told
        act(g, "@CYou are protected from the water!@n", True, vict, None, None, act_target(act_to.vict))
        act(g, "@C$n@C is protected from the water!@n", True, vict, None, None, act_target(act_to.room))
    elif vict.race is Race.KANASSAN:
        act(g, "@CYou effortlessly swim against the current.@n", True, vict, None, None, act_target(act_to.actor))
        act(g, "@C$n@C effortlessly swims against the current.@n", True, vict, None, None, act_target(act_to.room))
    elif vict.skill_base(Skill.BALANCE) >= axion_dice(g, -10):
        act(
            g,
            "@CYou manage to keep your balance and are not swept away!@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@C manages to keep $s balance and is not swept away!@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.room),
        )
    elif has_flag(ch, AffFlag.FLYING):  # quirk: whether ch flies, not vict
        act(
            g,
            "@CYou fly above the rushing waters and are untouched.@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@C flies above the rushing waters and is untouched.@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        act(
            g,
            "@cYou are caught by the rushing waters and sent tumbling away!@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@c is caught by the rushing waters and sent tumbling away!@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.room),
        )
        do_simple_move(g, vict, dir_, True)
        hurt(g, 0, 0, ch, vict, None, cost * 4, DamageSort.KI)


def _hydromancy_flood(g: GameWorld, ch: Character, where: str, skill: int, chance: int, cost: int) -> None:
    if not where:
        _hydromancy_syntax(g, ch, "Syntax 1: hydromancy flood (direction)\r\n")
        return
    dir_ = Direction.find(where, abbreviations=False)
    if dir_ is None or not ch.can_go(dir_):
        ch.send("You can not flood the water that direction!\r\n")
        return

    last, burns = ch.lastattack, ch.burns
    ch.note_attack(AttackKind.FLOOD)
    if skill < chance:
        act(
            g,
            "@BUsing your ki you attempt to create a rush of water! @RYou fail!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@b$n@B seems to attempt to create water with $s ki! @RHowever, $e fails!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.lose_ki(cost, 0)
        ch.wait = PULSE_2SEC
        return  # quirk: lastattack stays the flood
    ch.lose_ki(cost, 0)
    act(
        g,
        str_format("@BUsing your ki you create a rush of water flooding away toward the @C{}@B!@n", dir_.label),
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        str_format("@B$n@B uses $s ki to create a rush of water flooding away toward the @C{}@B!@n", dir_.label),
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    for vict in room_people(g, ch.in_room):
        if vict is not ch:
            _flood_over(g, ch, vict, dir_, cost)
    room_set_geffect(g, nn(ch.exit(dir_)).to_room, -3)
    ch.lastattack, ch.burns = last, burns
    ch.wait = PULSE_2SEC
    ch.con_cooldown = 15


@dataclass(frozen=True, slots=True)
class _snare_outcome:
    """How a swing of ensnaring silk turns out"""

    msgs: act_msgs
    ensnares: bool
    vict_zanzoken_spent: bool
    ch_zanzoken_spent: bool


_SNARE_FUMBLED = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Unfortunately you miss and lose the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Fortunately $e misses and loses the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Fortunately $e misses and loses the bundle...@n", True),
    False, False, False)  # fmt: skip
_SNARE_ZANZOKENED = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Unfortunately @c$N@W zanzokens away avoiding it and you lose the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Fortunately you zanzoken away avoiding it and @C$n@W loses the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Fortunately @c$N@W zanzokens away avoiding it and @C$n@W loses the bundle...@n", True),
    False, True, False)  # fmt: skip
_SNARE_BOTH_ZANZOKEN_MISS = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! You both zanzoken! Unfortunately @c$N@W manages to avoid it and you lose the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! You both zanzoken! Fortunately you manage to avoid it and @C$n@W loses the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! They both zanzoken! Fortunately @c$N@W manages to avoid it and @C$n@W loses the bundle...@n", True),
    False, True, True)  # fmt: skip
_SNARE_BOTH_ZANZOKEN_HIT = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Fortunately you manage to hit $M! You both zanzoken! Quickly you spin around $M and ensnare $S arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Unfortunately $e manages to hit YOU! You both zanzoken! Quickly $e spins around you and ensnares your arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Unfortunately $e manages to hit $M! They both zanzoken! Quickly $e spins around @c$N@W and ensnares $S arms with the silk!@n", True),
    True, True, True)  # fmt: skip
_SNARE_ZANZOKEN_HIT = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Fortunately you manage to hit $M! Quickly you zanzoken and spin around $M and ensnare $S arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Unfortunately $e manages to hit YOU! Quickly $e zanzokens and spins around you and ensnares your arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Unfortunately $e manages to hit $M! Quickly $e zanzokens and spins around @c$N@W and ensnares $S arms with the silk!@n", True),
    True, False, True)  # fmt: skip
_SNARE_DODGED = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Unfortunately @c$N@W manages to avoid it and you lose the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Fortunately you manage to avoid it and @C$n@W loses the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Fortunately @c$N@W manages to avoid it and @C$n@W loses the bundle...@n", True),
    False, False, False)  # fmt: skip
_SNARE_HIT = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Fortunately you manage to hit $M! Quickly you spin around $M and ensnare $S arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Unfortunately $e manages to hit YOU! Quickly $e spins around you and ensnares your arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Unfortunately $e manages to hit $M! Quickly $e spins around @c$N@W and ensnares $S arms with the silk!@n", True),
    True, False, False)  # fmt: skip


def _outpaced(g: GameWorld, ch: Character, vict: Character) -> bool:
    """vict is quicker than ch, this time"""
    return ch.speed() + rand_number(g, 1, 100) < vict.speed() + rand_number(g, 1, 100)


# The seas warp pool reaches: (planet, the rooms of that planet, already there, room)
_WARP_SEAS = (
    ("earth", RoomFlag.EARTH, "You are already on Earth!\r\n", 850),
    ("frigid", RoomFlag.FRIGID, "You are already on Frigid!\r\n", 4609),
    ("kanassa", RoomFlag.KANASSA, "You are already on Kanasssa!\r\n", 15100),
    ("namek", RoomFlag.NAMEK, "You are already on Namek!\r\n", 10904),
    ("aether", RoomFlag.AETHER, "You are already on Aether!\r\n", 12252),
)


def _in_range(r: room_vnum | None, lo: int, hi: int) -> bool:
    """lo <= r < hi"""
    return opt_ge(r, room_vnum(lo)) and opt_lt(r, room_vnum(hi))


def _at_sea(g: GameWorld, r: room_vnum | None) -> bool:
    return (_in_range(r, 4600, 4700) or _in_range(r, 795, 1099) or _in_range(r, 15100, 15299) or _in_range(r, 13155, 13199)
            or (has_flag(room_of(g, r), RoomFlag.NAMEK) and room_sect(g, r) == Sector.WATER) or _in_range(r, 12103, 12289))  # fmt: skip


# The directions a glacial wall can block, and the side of the wall seen from the other room
_WALL_SIDES = {
    "n": Direction.NORTH,
    "e": Direction.EAST,
    "s": Direction.SOUTH,
    "w": Direction.WEST,
    "u": Direction.UP,
    "d": Direction.DOWN,
    "i": Direction.INSIDE,
    "o": Direction.OUTSIDE,
    "nw": Direction.NORTHWEST,
    "ne": Direction.NORTHEAST,
    "se": Direction.SOUTHEAST,
    "sw": Direction.SOUTHWEST,
}


class CmdSpiritcontrol(Command):
    names = (Name("spiritcontrol", "spiritcontro"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not ch.skill(Skill.SPIRIT_CONTROL):
            ch.send("You do not know how to perform that technique.\r\n")
            return
        if has_flag(ch, AffFlag.SPIRITCONTROL):
            ch.send("You have already concentrated and have full control of your spirit.\r\n")
            return
        cost = int(ch.maximum_ki() * 0.2)
        if ch.current_stamina() < cost:
            ch.send("You need at least 20% of your max ki in stamina to prepare this skill.\r\n")
            return
        ch.lose_stamina(cost, 0)
        act(
            g,
            "@YYou concentrate and quantify every last bit of your spiritual and mental energies. You have full control of them and can bring them forth in an instant.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@y$n@Y seems to concentrate hard for a moment.@n", True, ch, None, None, act_target(act_to.room))
        duration = rand_number(g, 2, 4)
        ch.assign_affect(AffFlag.SPIRITCONTROL, Skill.SPIRIT_CONTROL, duration, 0, 0, 0, 0, 0, 0)


class CmdTailhide(Command):
    names = (Name("tailhide", "tailh"),)
    priority = 20
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            return
        if ch.race is not Race.SAIYAN and ch.race is not Race.HALFBREED:
            ch.send("You have no need to hide your tail!\r\n")
            return
        if not has_flag(ch, PlayerFlag.TAILHIDE):
            set_flag(ch, PlayerFlag.TAILHIDE, True)
            act(g, "You tuck your tail away, hiding it from view.", False, ch, None, None, act_target(act_to.actor))
            act(g, "$n tucks $s tail away, hiding it from view.", False, ch, None, None, act_target(act_to.room))
        else:
            set_flag(ch, PlayerFlag.TAILHIDE, False)
            act(
                g,
                "You have decided to display your tail for all to see!",
                False,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(g, "$n has decided to display $s tail for all to see!", False, ch, None, None, act_target(act_to.room))


class CmdNogrow(Command):
    names = (Name("nogrow", "nogro"),)

    def execute(self) -> None:
        ch = self.ch
        if ch.is_npc():
            return
        if ch.race is not Race.SAIYAN and ch.race is not Race.HALFBREED:
            ch.send("What do you mean?\r\n")
            return
        if not has_flag(ch, PlayerFlag.NOGROW):
            set_flag(ch, PlayerFlag.NOGROW, True)
            ch.send("You have decided to halt your tail growth!\r\n")
        else:
            set_flag(ch, PlayerFlag.NOGROW, False)
            ch.send("You have decided to regrow your tail!\r\n")


class CmdMultiform(Command):
    names = (Name("multiform", "multifor"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not ch.is_npc() and not ch.skill(Skill.MULTIFORM):
            ch.send("You do not know how to perform that technique.\r\n")
            return

        arg, _ = take_arg(argument)

        if str_eq_nocase(arg, "merge"):
            if not any(_is_clone_of(g, tch, ch) for tch in room_people(g, ch.in_room)):
                ch.send("You have no multiforms present to merge with!\r\n")
                return
            for tch in room_people(g, ch.in_room):
                if _is_clone_of(g, tch, ch):
                    tch.extract()
            return

        if not str_eq_nocase(arg, "split"):
            ch.send("Huh? Try help multiform\r\n")
            return
        cost = int((ch.maximum_ki() * 0.005) + (ch.maximum_stamina() * 0.005) + 2)
        penalty = rand_number(g, 8, 15) if ch.fighting else 0
        roll = axion_dice(g, penalty)
        cost = int(cost * (ch.skill(Skill.MULTIFORM) * 0.2))

        if ch.current_ki() < cost:
            ch.send("You do not have enough ki to split!\r\n")
            return
        if ch.current_stamina() < cost:
            ch.send("You do not have enough stamina to split!\r\n")
            return
        ch.improve_skill(Skill.MULTIFORM, 1)

        if ch.skill(Skill.MULTIFORM) < roll:
            act(
                g,
                "@YYou focus your ki into your body while concentrating on the image of your body splitting into two. @yYou lose your concentration and fail to split though...@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$n@Y seems to concentrate really hard for a moment, before relaxing.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.lose_stamina(cost, 0)
            ch.lose_ki(cost, 0)
            return
        act(
            g,
            "@YYou focus your ki into your body while concentrating on the image of your body splitting into two. Another you splits out of your body!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@YSuddenly @y$n@Y seems to concentrates really and after a brief moment splits into two copies of $mself!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        _generate_multiform(g, ch)


def handle_multi_merge(g: GameWorld, form: Character) -> None:
    """A multiform rejoining its original (who is told), the form taken out."""
    ch = form.original
    if ch is None:
        return

    ch.send("@YYou merge with one of your forms!@n\r\n")
    act(g, "@y$n@Y merges with one of his multiforms!@n\r\n", True, ch, None, None, act_target(act_to.room))
    ch.clones = max(0, ch.clones - 1)
    form.extract()


class CmdMoondust(Command):
    names = (Name("moondust", "moondus"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        cost = int(ch.maximum_stamina() * 0.02)

        if ch.race is not Race.ARLIAN or ch.sex != Sex.FEMALE:
            ch.send("You are not an arlian female.\r\n")
            return
        if not has_flag(ch, AffFlag.GROUP):
            ch.send("You need to be in a group to use this skill!\r\n")
            return

        cost = int(cost + ch.maximum_life_force() * 0.02)
        heal = cost * 3
        if ch.current_power_level() >= ch.effective_maximum_power_level() * 0.8:
            cost = int(cost * 0.5)
        if ch.current_stamina() < cost:
            ch.send("You do not have enough stamina to perform this technique.\r\n")
            return

        chance = axion_dice(g, 0)
        if chance > ch.aff_abils.wis + rand_number(g, 1, 10):
            act(
                g,
                "@GYou spread your wings and begin to concentrate. Your wings begin to glow a soft sea green color. As you prepare to release a cloud of your charged wing dust you lose focus and the power you had begun to charge into your wings dissipates.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@g$n@G spreads $s wings and seems to concentrate for a moment. Suddenly $s wings begin to glow a soft sea green color. This soft glow grows brighter for a second before fading completely.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.lose_stamina(cost, 0)
            ch.wait = PULSE_1SEC
            return
        ch.gain_health(heal, True)
        ch.lose_stamina(cost, 0)
        ch.wait = PULSE_1SEC

        act(
            g,
            "@GYou spread your wings and begin to concentrate. Your wings begin to glow a soft sea green color. As your wings grow brighter you focus your charged bio energy in a shockwave the unleashes a cloud of glowing green dust. You breath in the dust and feel it rejuvinate your body's cells!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@g$n@G spreads $s wings and seems to concentrate for a moment. Suddenly $s wings begin to glow a soft sea green color. This soft glow grows brighter and as $e flexes $s wings to their full extent a shockwave of energy explodes outward. Carried on this shockwave is a cloud of glowing dust! You notice some of the dust being breathed in by $s!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.send("@RHeal@Y: @C{}@n\r\n", add_commas(heal))

        for vict in room_people(g, ch.in_room):
            if vict is ch or not grouped_with(g, ch, vict):
                continue
            vict.gain_health(heal, True)
            act(
                g,
                "@CYou breathe in the dust and are healed by it somewhat!@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@C breathes in the dust and is healed somewhat!@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.room),
            )
            vict.send("@RHeal@Y: @C{}@n\r\n", add_commas(heal))


class CmdShell(Command):
    names = (Name("shell", "she"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.race is not Race.ARLIAN:
            ch.send("You are not capable of doing that!\r\n")
            return
        if ch.sex == Sex.FEMALE:
            ch.send("Sorry, you can't do that.\r\n")
            return
        if has_flag(ch, AffFlag.SHELL):
            act(
                g,
                "@mYou quickly absorb the armor carapace covering your body back inside.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@M$n's@m armored carapce retreats back to its original size.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            set_flag(ch, AffFlag.SHELL, False)
            return
        if ch.current_stamina() < ch.maximum_stamina() * 0.2:
            ch.send("You do not have enough stamina to grow your armored carapace.@n\r\n")
            return
        if axion_dice(g, 0) > ch.aff_abils.con + rand_number(g, 1, 10):
            act(
                g,
                "@mYou crouch down and begin to focus on your body's carapace cells encouraging them to multiply! However your control is lacking and you ultimately fail to grow your armor very much.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@M$n@m crouches down and seems to strain for a moment before giving up and resuming $s normal stance.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        act(
            g,
            "@mYou crouch down and begin to focus on your body's carapace cells, encouraging them to multiply! Very quickly millions of new carapace cells have been born and your armored carapace extends over all parts of your body!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@M$n@m crouches down and after a few moments of straining $s body's carapace armor starts to grow thicker and extends to cover all parts of $s body!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.lose_stamina_percent(0.2, 0)
        set_flag(ch, AffFlag.SHELL, True)


class CmdLiquefy(Command):
    names = (Name("liquefy", "liquef"),)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.race is not Race.MAJIN:
            ch.send("You are not capable of liquefying yourself right now. Try finding a giant blender maybe?\r\n")
            return

        if has_flag(ch, AffFlag.LIQUEFIED):
            act(
                g,
                "@MSuddenly large chunks of goo start to hover up slowly. These very same chunks quickly begin to fly into each other, piling on as the ball of goo grows. Suddenly @m$n@M emerges as the ball of goo takes $s shape!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            act(
                g,
                "@MYou begin to pull the liquid chunks of your body together. Those chunks hover upward and merge into each other until a large ball of goo is formed. Slowly your body emerges as the pieces of your body take on their old form!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            set_flag(ch, AffFlag.LIQUEFIED, False)
            ch.wait = PULSE_3SEC
            return

        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if not arg:
            ch.send(_LIQUEFY_SYNTAX)
            return
        if ch.current_ki() < _liquefy_cost(g, ch):
            ch.send("You do not have enough ki to manage this level of body control!\r\n")
            return

        if str_eq_nocase(arg, "explode"):
            _liquefy_explode(g, ch, arg2)
            return
        if not str_eq_nocase(arg, "hide"):
            ch.send(_LIQUEFY_SYNTAX)
            return
        _let_go(g, ch)
        if axion_dice(g, 0) > ch.total_level():
            _liquefy_fumble(g, ch)
            return
        act(
            g,
            "@MYour body starts to become loose and sag. It continues to droop down until it begins to run down like a river of goo flowing from where your body was.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@m$n@M's body starts to become loose and sag. Much of $s body begins to pour down and scatter around as pools of goo.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.lose_ki(int(_liquefy_cost(g, ch)), 0)
        set_flag(ch, AffFlag.LIQUEFIED, True)


class CmdLife(Command):
    names = (Name("life", "lif"),)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_arg(argument)
        if not arg:
            ch.send("Syntax: life (0 - 99)\n0 is off.\r\n")
            return

        setting = parse_int(arg)
        if setting > 99:
            ch.send("Syntax: life (1 - 99)\n{} isn't an acceptable percent.\r\n", add_commas(setting))
            return
        if setting <= 0:
            ch.send(
                "Your will just isn't in the fight, huh?\nYou will not use up life force to maintain your PL period.\r\n"
            )
            ch.lifeperc = 0
            return
        ch.send("Your life force will automatically kick in at {:d}% of your optimal PL.\r\n", setting)
        ch.lifeperc = setting


class CmdDefend(Command):
    names = (Name("defend", "defen"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not arg:
            defending = ch.defending
            if defending is None:
                ch.send("Defend who?\r\n")
                return
            act_triple(
                g,
                act_msgs(
                    "@YYou stop defending @y$N@Y.@n",
                    "@y$n@Y stops defending you.@n",
                    "@y$n@Y stops defending @y$N@Y.@n",
                    True,
                ),
                ch,
                None,
                defending,
            )
            defending.defender = None
            ch.defending = None
            return

        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "You can't seem to find that person.\r\n")
        if self.reject(vict):
            return
        if vict is ch:
            ch.send("Well hopefully you are smart enough to defend yourself.\r\n")
            return
        act_triple(
            g,
            act_msgs(
                "@YYou start defending @y$N@Y.@n",
                "@y$n@Y starts defending you.@n",
                "@y$n@Y starts defending @y$N@Y.@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        # Each has only one, so whoever was paired with these two is let go, and told.
        defending = ch.defending
        if defending is not None:
            if defending is not vict:
                act(g, "@y$n@Y stops defending you.@n", False, ch, None, defending, act_target(act_to.vict))
            defending.defender = None
        defender = vict.defender
        if defender is not None:
            if defender is not ch:
                act(
                    g,
                    "@YYou are no longer defending @y$n@Y. Someone else has taken over.@n",
                    False,
                    vict,
                    None,
                    defender,
                    act_target(act_to.vict),
                )
            defender.defending = None
        vict.defender = ch
        ch.defending = vict


class CmdScry(Command):
    names = (Name("scry", "scr"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        cost = 2000

        if not str_eq_nocase(ch.display_name(), "Galeos"):
            ch.send("You do not know how to perform that technique.\r\n")
            return
        arg, _ = take_arg(argument)
        if not arg:
            ch.send("Syntax: scry (target)\r\n")
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "Who are you using Oracle Scry on?\r\n")
        if self.reject(vict):
            return
        if vict is ch:
            ch.send("You can't do that to yourself!\r\n")
            return
        if vict.is_npc():
            ch.send("No using this on mobs!\r\n")
            return
        if ch.practice_points < cost:
            ch.send("You do not have enough PS to Oracle Scry!\r\n")
            return

        ch.reveal_hiding(0)
        act_triple(g, act_msgs(
            "@GYou focus your mind and begin to allow the flood of images and energy to roar through your mind. You then allow those thoughts to make their way into the mind of @c$N@G. You can hardly comprehend the vastness of the information flooding in, yet still glimpse bits and pieces of your own destiny.@n",
            "@GYou see @C$n@G begin to focus, and then without warning, your mind is flooded painfully with images, energy and information. The data streams in a mad torrent through your psyche, and just when you think snapping is possible, the voice of @C$n@G comes to you and eases and guides you. You see images of potential futures, information not yet known, knowledge yet undiscovered. Though you could not fully  grasp what is to come, you feel more prepared at facing the unknown.@n",
            "@C$n@W appears to be performing some sort of ritual or something with @c$N@W.@n", True), ch, None, vict)  # fmt: skip
        boost = int(ch.aff_abils.intel * 0.5)
        vict.gain_base_power_level(int((vict.basepl * 0.01) * boost), False)
        vict.gain_base_ki(int((vict.baseki * 0.01) * boost), False)
        vict.gain_base_stamina(int((vict.basest * 0.01) * boost), False)

        vict.send(
            "Your Powerlevel, Ki, and Stamina have improved drastically! On top of that your Intelligence and Wisdom have improved permanantly!\r\n"
        )
        vict.real_abils.intel = vict.real_abils.intel + 2
        vict.real_abils.wis = vict.real_abils.wis + 2
        ch.practice_points = ch.practice_points - cost
        if ch.total_level() >= 100:
            ch.gain_base_all_percent(0.025, True)
            ch.send("Your Powerlevel, Ki, and Stamina have improved!\r\n")
            return
        ch.send("@D[@mPractice Sessions@D:@R -2000@D]@n\r\n")
        needed = level_exp(ch, ch.total_level() + 1) - ch.exp
        if needed > 0:
            ch.exp = ch.exp + needed
            ch.send("The remaining experience needed for your next level up has been gained!@n\r\n")
        else:
            ch.send("Due to already having enough experience to level up you gain no expereince.\r\n")


def ash_burn(g: GameWorld, ch: Character | None) -> None:
    """The burning ash clouds in ch's room choke and blind them (the heartbeat's)."""
    if ch is None or ch.in_room is None:
        return
    for obj in room_contents(g, ch.in_room):
        if obj_get_vnum(g, obj) != obj_vnum(1306) or axion_dice(g, 0) <= ch.aff_abils.con:
            continue
        if ch.race is not Race.ANDROID and ch.race is not Race.DEMON and ch.race is not Race.ICER:
            ch.reveal_hiding(0)
            ch.lose_stamina(int(((ch.maximum_stamina() * 0.005) + 20) * obj.cost), 0)
            act(
                g,
                "@RYou choke on the the burning hot @Da@Ws@wh@Dc@Wl@wo@Du@Wd@R!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n@R chokes on the burning hot @Da@Ws@wh@Dc@Wl@wo@Du@Wd@R!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        if (
            ch.race is not Race.ANDROID
            and ch.race is not Race.DEMON
            and not ch.is_npc()
            and not has_flag(ch, PlayerFlag.EYEC)
            and not has_flag(ch, AffFlag.BLIND)
        ):
            ch.reveal_hiding(0)
            act(
                g,
                "@DYour eyes sting from the hot ash! You can't see!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(g, "@r$n@D eyes appear to have been hurt by the ash!@n", True, ch, None, None, act_target(act_to.room))
            ch.assign_affect(AffFlag.BLIND, Skill.SOLAR_FLARE, 1, 0, 0, 0, 0, 0, 0)


class CmdAshcloud(Command):
    names = (Name("ashcloud", "ashclou"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.race is not Race.DEMON:
            ch.send("You are not trained in the use of ash and fire!\r\n")
            return
        arg, _ = take_arg(argument)
        if not arg:
            ch.send("Syntax: ashcloud (1 | 2 | 3)\r\n")
            return

        ash = None  # the last carried
        for obj in ch.inventory:
            if obj_get_vnum(g, obj) == obj_vnum(1305):
                ash = obj
        if any(obj_get_vnum(g, obj) == obj_vnum(1306) for obj in room_contents(g, ch.in_room)):
            ch.send("You can not pile more ash into the air without causing it to clump together and settle.\r\n")
            return
        if ash is None:
            ch.send("You do not have any ash!\r\n")
            return
        level = parse_int(arg)
        if level < 1 or level > 3:
            ch.send("Syntax: ashcloud (1 | 2 | 3)\r\n")
            return
        intel_mult, ki_share, timer, thickness, aftershock = _ASH_SIZES[level - 1]

        cost = int((ch.maximum_ki() * ki_share) + (ch.aff_abils.intel * intel_mult))
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki!\r\n")
            return
        if room_sunken(g, ch.in_room):
            ch.send("You can not create an ashcloud here, because it is too wet.\r\n")
            return
        if room_sect(g, ch.in_room) == Sector.SPACE:
            ch.send("You can not create an ashcloud in space.\r\n")
            return
        if ch.aff_abils.intel < axion_dice(g, -10):
            ch.reveal_hiding(0)
            act(
                g,
                "@RYou take a handful of ashes, and when you go to blow flames at it you lose focus. The ashes are blown from your hands by your huge gust of breath.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n@R takes a handful of ashes from $s belongings and blows it out of $s hands with a strong gust of air. @YStrange.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ash.extract()
            ch.lose_ki(cost, 0)
            return
        ch.reveal_hiding(0)
        ch.lose_ki(cost, 0)
        act(
            g,
            "@RYou take a handful of ashes and you create a fierce heat within your lungs. With the heat ready you breathe ki infused flames at the pile of ashes! The flames and ashes mix and fill the surrounding area with a hot burning ash!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@r$n@R takes a handful of ashes and $e breathes ki infused flames at the pile of ashes! The flames and ashes mix and fill the surrounding area with a hot burning ash!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        if aftershock:
            send_to_room(g, ch.in_room, aftershock)
        cloud = nn(read_object(g, obj_vnum(1306)))
        obj_to_room(g, cloud, ch.in_room)
        ash.extract()
        cloud.timer = timer
        cloud.cost = thickness
        ash_burn(g, ch)


class CmdHealingglow(Command):
    names = (Name("healingglow", "healing"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.skill(Skill.HEALING_GLOW):
            ch.send("You do not know how to perform that technique.\r\n")
            return

        vict = ch
        if arg:
            if ch.skill(Skill.HEALING_GLOW) < 100:
                ch.send(
                    "You can not target anyone except yourself unless you are a master of this technique.\nSyntax: healingglow\r\n"
                )
                return
            found = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "Nobody around by that name.\r\n")
            if self.reject(found):
                return
            vict = found

        if has_flag(vict, AffFlag.HEALGLOW):
            ch.send(
                "You already have a healing glow surrounding your body.\r\n"
                if vict is ch
                else "They already have a healing glow surrounding their body.\r\n"
            )
            return
        if vict.fighting:
            ch.send("You are too busy fighting!@n\r\n" if vict is ch else "They are too busy fighting!@n\r\n")
            return
        cost = int(ch.maximum_ki() * 0.5)
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki. It requires at least 50% of your ki in cost.\r\n")
            return

        duration = int(ch.skill(Skill.HEALING_GLOW) * 0.1)
        if vict is ch:
            act(
                g,
                "@CPlacing your hands on your body you begin to focus your energies. Slowly a strong blue glow glistens and shines across your skin!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@C places $s hands on $s body. Slowly a strong blue glow glistens and shines across $s skin!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            set_flag(vict, AffFlag.HEALGLOW, True)
        else:
            act_triple(
                g,
                act_msgs(
                    "@CPlacing your hands on @c$N's@C body you begin to focus your energies. Slowly a strong blue glow glistens and shines across $S skin!@n",
                    "@c$n@C places $s hands on YOUR body. Slowly a strong blue glow glistens and shines across your skin!@n",
                    "@c$n@C places $s hands on @c$N's@C body. Slowly a strong blue glow glistens and shines across $S skin!@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            duration += rand_number(g, -2, 1)
        if duration <= 0:
            duration = 1
        vict.assign_affect(AffFlag.HEALGLOW, Skill.HEALING_GLOW, duration, 0, 0, 0, 0, 0, 0)
        ch.lose_ki(cost, 0)


class CmdMetamorph(Command):
    """Demon's lame skill"""

    names = (Name("metamorph", "metamorp"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            return
        if not ch.knows_skill(Skill.DARK_METAMORPHOSIS):
            return
        if ch.alignment >= 51:
            ch.send("Your heart is too pure to use that technique!\r\n")
            return

        cost = int(ch.maximum_ki() * 0.16)
        if has_flag(ch, AffFlag.METAMORPH):
            ch.send("You are already surrounded by a dark aura!\r\n")
            return
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki. You need {}.\r\n", add_commas(cost))
            return

        chance, perc = axion_dice(g, 0), ch.aff_abils.wis * 2
        if 60 < perc < 100:
            perc = 100
        elif perc < 100:
            perc += 10

        ch.lose_ki(cost // 2, 0)
        if perc < chance:
            act(
                g,
                "@WYou focus your energies and prepare your @RDark Metamorphisis@W but screw up your focus!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@WA dark @Rred@W glow starts to surround @C$n@W, but it fades quickly.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        act(
            g,
            "'@RDark@W...' An explosion of sanguine aura erupts over the surface of your body, your eyes darkening to a bleeding crimson. The flaring glow emanating from your body pronounces the shadows cast, a darkening umbrage that threatens a malicious promise. Fists clench tightly, muscles bulking as you hiss; You complete the transition, relaxing visibly, '...@RMetamorphosis@W'@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "'@RDark@W...' An explosion of sanguine aura erupts over the surface of @C$n@W's body, $s eyes darkening to a bleeding crimson. The flaring glow emanating from $s body pronounces the shadows cast, a darkening umbrage that threatens a malicious promise. Fists clench tightly, muscles bulking as $e hisses; $e completes the transition, relaxing visibly, '...@RMetamorphosis@W'@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.assign_affect(AffFlag.METAMORPH, Skill.DARK_METAMORPHOSIS, ch.aff_abils.intel // 12, 0, 0, 0, 0, 0, 0)
        ch.gain_health_percent(0.6, True)


class CmdShimmer(Command):
    names = (Name("shimmer", "shimme"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.is_npc() and has_flag(ch, PrefFlag.ARENAWATCH):
            set_flag(ch, PrefFlag.ARENAWATCH, False)
            ch.arenawatch = -1
            ch.send("You stop watching the arena action.\r\n")
        if not str_eq_nocase(ch.display_name(), "Anubis"):
            ch.send("You do not even know how to perform that skill!\r\n")
            return
        if has_flag(ch, PlayerFlag.PILOTING):
            ch.send("You are busy piloting a ship!\r\n")
            return
        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are inside a healing tank!\r\n")
            return
        if opt_ge(ch.in_room, room_vnum(19800)) and opt_le(ch.in_room, room_vnum(19899)):
            ch.send("@rYou are in a pocket dimension!@n\r\n")
            return
        if not arg:
            _shimmer_usage(g, ch)
            return

        cost = ch.maximum_ki() // 40
        if ch.current_ki() - cost < 0:
            ch.send("You do not have enough ki to instantaneously move.\r\n")
            return

        perc, skill = axion_dice(g, 0), 100
        location = room_vnum(0)
        tar: Character | None = None
        place = next((room for name, room in _SHIMMER_PLACES if str_eq_nocase(arg, name)), None)
        if place is not None:
            location = room_vnum(place)
        else:
            tar = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_WORLD)
            if tar is None:
                ch.send("@RThat target doesn't exist.@n\r\n")
                _shimmer_usage(g, ch)
                return

        if skill < perc or (ch.fighting and rand_number(g, 1, 2) <= 1):
            if tar is ch:
                ch.send(_SHIMMER_SELF)
                return
            ch.send("You prepare to move instantly but mess up the process and waste some of your ki!\r\n")
            ch.lose_ki(cost, 0)
            ch.wait = PULSE_2SEC
            return

        ch.reveal_hiding(0)
        ch.wait = PULSE_2SEC
        if tar is None:
            ch.lose_ki(cost, 0)
            act(
                g,
                "@wYour body begins to fade away almost appearing ghost like, before a ripple passes through your image and your are gone in an instant!@n",
                True,
                ch,
                None,
                tar,
                act_target(act_to.actor),
            )
            act(
                g,
                "@w$n@w body begins to fade away almost appearing ghost like, before a ripple passes through $s image and $e is gone in an instant!@n",
                True,
                ch,
                None,
                tar,
                act_target(act_to.notvict),
            )
            handle_teleport(g, ch, None, location)
            return
        if tar is ch:
            ch.send(_SHIMMER_SELF)
            return
        if ch.grappling and ch.grappling is tar:
            ch.send("You are already in the same room with them and are grappling with them!\r\n")
            return
        if tar.admlevel >= AdminLevel.IMMORTAL and ch.admlevel < AdminLevel.IMMORTAL:
            ch.send("That immortal prevents you from reaching them.\r\n")
            return
        if has_flag(room_of(g, tar.in_room), RoomFlag.NOINSTANT):
            ch.send("You can not go there as it is a protected area!\r\n")
            return
        grappling, drag, grappled = ch.grappling, ch.drag, ch.grappled
        if (
            (grappling is not None and has_flag(grappling, AffFlag.SPIRIT))
            or (drag is not None and has_flag(drag, AffFlag.SPIRIT))
            or (grappled is not None and has_flag(grappled, AffFlag.SPIRIT))
        ):
            ch.send("You can not take the dead with you!\r\n")
            return

        ch.lose_ki(cost, 0)
        act_triple(
            g,
            act_msgs(
                "@wYour body begins to fade away almost appearing ghost like, before a ripple passes through your image and your are gone in an instant!@n",
                "@w$n@w appears in an instant out of nowhere right next to you!@n",
                "@w$n@w body begins to fade away almost appearing ghost like, before a ripple passes through $s image and $e is gone in an instant!@n",
                True,
            ),
            ch,
            None,
            tar,
        )
        set_flag(ch, PlayerFlag.TRANSMISSION, True)
        handle_teleport(g, ch, tar, room_vnum(0))


class CmdChannel(Command):
    names = (Name("channel", "channe"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.race is not Race.DEMON or ch.skill_base(Skill.FIGHTING_ARTS) < 40:
            ch.send("You are not a Demon!\r\n")
            return

        cost = int(ch.maximum_ki() * 0.15)
        chance, skill = axion_dice(g, 0), ch.skill(Skill.FIGHTING_ARTS)
        if cost > ch.current_ki():
            ch.send("You do not have enough ki to channel with!\r\n")
            return

        ruby = next(
            (
                obj
                for obj in ch.inventory
                if obj_get_vnum(g, obj) == obj_vnum(6600) and not has_flag(obj, ExtraFlag.HOT)
            ),
            None,
        )
        if ruby is None:
            ch.send("You do not have any uncharged blood rubies.\r\n")
            return
        if room_get_geffect(g, ch.in_room) <= 0:
            ch.send("There is no lava here!\r\n")
            return

        if skill < chance:
            act(
                g,
                "@RAs you move your ki through the lava you begin to draw heat away from it into the ruby. You screw up the rate of heating though and cause the ruby to crumble to dust!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@RAs $n@R moves $s ki through the lava $e begins to draw heat away from it into a blood ruby. However $e screws up the rate of heating and causes the ruby to crumble to dust!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ruby.extract()
        else:
            act(
                g,
                "@RAs you move your ki through the lava you begin to draw heat away from it into the ruby. You do so at an even rate and end up with a glowing red hot blood ruby!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@RAs $n@R moves $s ki through the lava $e begins to draw heat away from it into a blood ruby. The ruby glows red hot as $e finishes the process of channeling the heat!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            room_set_geffect(g, ch.in_room, 0)
            set_flag(ruby, ExtraFlag.HOT, True)
        ch.lose_ki(cost, 0)
        ch.wait = PULSE_1SEC


class CmdHydromancy(Command):
    names = (Name("hydromancy", "hydrom"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.sensei is not Sensei.TSUNA or ch.skill_base(Skill.FIGHTING_ARTS) <= 0:
            ch.send("You know nothing about hydromancy!\r\n")
            return

        skill, chance = ch.skill_base(Skill.FIGHTING_ARTS), axion_dice(g, 0)
        cost = ch.maximum_ki() // 12 - (ch.aff_abils.intel * ch.total_level())

        here = ch.in_room
        if (
            room_get_geffect(g, here) >= 0
            and room_sect(g, here) != Sector.SHALLOWS
            and room_sect(g, here) != Sector.WATER
        ):
            if room_sect(g, here) != Sector.UNDERWATER:
                ch.send("There is not sufficient water here.\r\n")
            else:
                ch.send("There is too much water here to control!\r\n")
            return
        if cost <= 0:
            cost = 100
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki to manipulate any water around you.\r\n")
            return
        if ch.con_cooldown > 0:
            ch.send("You must wait a short period before concentrating again.\r\n")
            return

        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if not arg:
            _hydromancy_syntax(g, ch, "Syntax 1: hydromancy flood (direction)\r\n")
        elif str_eq_nocase(arg, "spike"):
            _hydromancy_spike(g, ch, skill, chance)
        elif str_eq_nocase(arg, "flood"):
            _hydromancy_flood(g, ch, arg2, skill, chance, cost)
        else:
            _hydromancy_syntax(g, ch, "Syntax 1: hydromancy (flood) (direction)\r\n")


class CmdKanso(Command):
    names = (Name("kanso", "kans"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return
        if not str_eq_nocase(ch.display_name(), "Levanthoth"):  # NOT the right player
            ch.send("You do not know how to perform that technique. \r\n")
            return

        arg, _ = take_arg(argument)
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "Perform Kanso Suru on who?\r\n")
        if self.reject(vict):
            return
        if vict.race is Race.ANDROID:
            ch.send("Mechanical beings are not effected by this technique.\r\n")
            return
        if not ch.can_kill(vict, None, 0):
            return

        cost = ch.maximum_ki() // ch.aff_abils.intel
        dice, skill, pdice = axion_dice(g, -5), ch.aff_abils.intel, axion_dice(g, 0)
        dam = rand_number(g, 1, 4)
        if ch.aff_abils.wis > axion_dice(g, -5):  # Bonus based on wisdom
            dam += 1

        if ch.current_ki() < cost:
            ch.send("You do not have enough ki.\r\n")
            return
        if skill < dice:
            act_triple(
                g,
                act_msgs(
                    "You close your eyes and focus, before bounding effortlessly toward $N. Closing the distance, you place your hands on $N's chest but nothing happens!\r\n",
                    "$n closes $s eyes and bounds effortlessly towards you. Closing the distance, $e places $s hands on your chest but nothing happens!\r\n",
                    "$n closes $s eyes and bounds toward $N. Smirking, $e puts $m hands on $N's chest but nothing seems to happen.\r\n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            ch.lose_ki(cost, 0)
            ch.wait = PULSE_2SEC
            return

        act_triple(
            g,
            act_msgs(
                "You close your eyes and focus, before effortlessly bounding towards $N. Closing the distance, you smirk at $N and place your hands on their chest. Electricity flows into their body as you draw water out of their very cells!\r\n",
                "$n closes $s eyes and focuses, before effortlessly bounding toward you. Closing the distance, $e smirks and places both of $s hands on your chest. Electricity begins to pulse through your body and a great thirst takes hold, as if $n is drawing the water from your body!\r\n",
                "$n closes $s eyes, before effortlessly bounding toward $N. Closing the distance, $n smirks and places both $s hands on $N's chest. Electricity seems to pass from $n's body to $N's!\r\n",
                True,
            ),
            ch,
            None,
            vict,
        )
        ch.lose_ki(cost, 0)

        # The thirst moves from vict to ch
        vict.set_condition(Condition.THIRST, max(vict.condition(Condition.THIRST) - dam, 0))
        ch.set_condition(Condition.THIRST, min(ch.condition(Condition.THIRST) + dam, 48))
        ch.gain_health(int((ch.effective_maximum_power_level() * 0.01) * dam), True)
        ch.wait = PULSE_2SEC

        if not vict.has_affect_setting(AffFlag.HYDROZAP):  # Drop their AGL/CON if not already lowered
            vict.send("@RYou feel less agile and your muscles ache!@n\r\n")
            vict.assign_affect(AffFlag.HYDROZAP, None, -1, 0, -4, -4, 0, 0, 0)
            save_char(g, vict)
        if skill > pdice and not has_flag(vict, AffFlag.PARA):  # Paralyze them too
            act_triple(
                g,
                act_msgs(
                    "@R$N@W is paralyzed by the attack!@n",
                    "@RYou are paralyzed by the attack!@n",
                    "@R$N@Wis paralyzed by the attack!@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            af = affected_type()
            af.type = Skill.PARALYZE
            af.duration = rand_number(g, 1, 3)
            af.modifier = 0
            af.location = Apply.NONE
            af.bitvector = AffFlag.PARA
            vict.join_affect(af, False, False, False, False)


class CmdHayasa(Command):
    names = (Name("hayasa", "hayas"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not ch.is_npc() and not ch.skill(Skill.HAYASA):
            ch.send("You do not know how to perform this technique!\r\n")
            return
        if has_flag(ch, AffFlag.HAYASA):
            ch.send("You are already focusing ki to continually speed up your movements.\r\n")
            return

        skill, prob = ch.skill(Skill.HAYASA), axion_dice(g, 0)
        cost = ch.maximum_ki() // max(skill // 2, 1)
        duration = 6 if skill >= 100 else 5 if skill >= 80 else 4 if skill >= 50 else 3 if skill >= 25 else 2

        if ch.current_ki() < cost:
            ch.send("You do not have enough ki.\r\n")
            return
        ch.lose_ki(cost, 0)
        if skill < prob:
            act(
                g,
                "@CYou close your eyes for a brief moment and focus your ki around your body as a soft blue glow. The glow disappears though as you fail to maintain the effect...@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@C closes $s eyes for a brief moment and a soft blue glow begins to form around $s body. The glow disappears a second later though and $e frowns.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        else:
            af = affected_type()
            af.type = Spell.HAYASA
            af.duration = duration
            af.modifier = 0
            af.location = Apply.NONE
            af.bitvector = AffFlag.HAYASA
            ch.join_affect(af, False, False, False, False)
            ch.speedboost = int(ch.situational_speed() * 0.5)
            ch.reveal_hiding(0)
            act(
                g,
                "@CYou close your eyes for a brief moment and focus your ki around your body as a soft blue glow. All your movements are faster now!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@C closes $s eyes for a brief moment and a soft blue glow begins to form around $s body. The glow pulsates gently as $e opens his eyes and smiles.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        ch.improve_skill(Skill.HAYASA, 1)
        ch.wait = PULSE_2SEC


class CmdEnsnare(Command):
    names = (Name("ensnare", "ensnar"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not ch.knows_skill(Skill.ENSNARE):
            return

        obj = next((o for o in ch.inventory if valid_silk(g, o) and not has_flag(o, ExtraFlag.FORGED)), None)
        if obj is None:
            ch.send("You do not have a bundle of silk to ensnare an opponent with!\r\n")
            return

        prob, perc = ch.skill(Skill.ENSNARE), axion_dice(g, 0)
        arg, _ = take_arg(argument)
        if not arg:
            ch.send("Syntax: ensnare (target)\r\n")
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "Who are you trying to target with ensnare?\r\n")
        if self.reject(vict):
            return
        if has_flag(vict, AffFlag.ENSNARED):
            ch.send("They are already ensnared!\r\n")
            return
        if not vict.has_arms():
            ch.send("They don't have arms to ensnare!\r\n")
            return

        vict_zanzoken, ch_zanzoken = has_flag(vict, AffFlag.ZANZOKEN), has_flag(ch, AffFlag.ZANZOKEN)
        if prob <= perc:
            outcome = _SNARE_FUMBLED
        elif vict_zanzoken and not ch_zanzoken:
            outcome = _SNARE_ZANZOKENED
        elif vict_zanzoken:
            outcome = _SNARE_BOTH_ZANZOKEN_MISS if _outpaced(g, ch, vict) else _SNARE_BOTH_ZANZOKEN_HIT
        elif ch_zanzoken:
            outcome = _SNARE_ZANZOKEN_HIT
        else:
            outcome = _SNARE_DODGED if _outpaced(g, ch, vict) else _SNARE_HIT

        act_triple(g, outcome.msgs, ch, None, vict)
        obj.extract()
        if outcome.ensnares:
            set_flag(vict, AffFlag.ENSNARED, True)
        ch.wait = PULSE_3SEC
        ch.improve_skill(Skill.ENSNARE, 0)
        if outcome.vict_zanzoken_spent:
            set_flag(vict, AffFlag.ZANZOKEN, False)
        if outcome.ch_zanzoken_spent:
            set_flag(ch, AffFlag.ZANZOKEN, False)


class CmdAdrenaline(Command):
    """Let's an Arlian trade Stamina for either PL or Ki"""

    names = (Name("adrenaline", "adrenalin"),)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        bio_arlian = ch.has_genome(Race.ARLIAN)
        if ch.race is not Race.ARLIAN and not bio_arlian:
            ch.send("You are not an arlian and do not possess this ability\r\n")
            return

        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        if not arg or not arg2:
            ch.send("Syntax: adrenaline (pl or ki) (percent)\r\nExample: adrenaline pl 10\r\n")
            return
        if parse_int(arg2) < 0 or parse_int(arg2) > 100:
            ch.send("The percent must be between 1 and 100%.\r\n")
            return

        percent = parse_int(arg2) * 0.01
        if (
            ch.current_stamina() - (ch.basepl * percent) < 0
        ):  # quirk: measured against base PL, though stamina is traded
            ch.send("You do not have enough stamina to trade for adrenaline!\r\n")
            return

        trade = int(ch.basest * percent)
        if str_eq_nocase(arg, "pl"):
            act(
                g,
                "@GYou focus your mind and begin to overwork your powerful adrenal glands and your wounds begin to heal!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@g$n@G seems to concentrate and $s wounds begin to heal!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            if ch.current_power_level() + trade > ch.effective_maximum_power_level():
                ch.send("Some of your stamina was wasted because your powerlevel maxed out.\r\n")
            ch.gain_health(trade, True)
            ch.lose_stamina(trade, 0)
        elif str_eq_nocase(arg, "ki"):
            act(
                g,
                "@GYou focus your mind and begin to overwork your powerful adrenal glands and you feel your ki replenish!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@g$n@G seems to concentrate and $e appears energized!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            if ch.current_ki() + trade > ch.maximum_ki():
                ch.send("Some of your stamina was wasted because your ki maxed out.\r\n")
            ch.gain_ki(trade, True)
            ch.lose_stamina(trade, 0)

    # quirk: anything else says nothing


class CmdFireshield(Command):
    """This allows a player to cover their body in a shield of fire."""

    names = (Name("fireshield", "firesh"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not ch.knows_skill(Skill.FIRESHIELD):
            return
        if has_flag(ch, AffFlag.FIRESHIELD):
            ch.send("You are already covered in a fireshield!\r\n")
            return
        if has_flag(ch, AffFlag.SANCTUARY):
            ch.send("You are covered in a barrier!\r\n")
            return
        if room_sunken(g, ch.in_room):
            ch.send("There is way too much water here!\r\n")
            return
        cost = int(ch.maximum_ki() * 0.03)
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki!\r\n")
            return

        skill, prob = ch.skill_for_attempt(Skill.FIRESHIELD), axion_dice(g, 0)
        if skill <= prob:
            act(
                g,
                "@WYou hold your hands up in front of you on either side and try to summon defensive @rf@Rl@Ya@rm@Re@Ys@W to cover your body. Yet you screw up and the technique fails!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@W holds $s hands up in front of $m on either side and tries to summon defensive @rf@Rl@Ya@rm@Re@Ys@W to cover $s body. Yet $e seems to screw up and the technique fails!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.improve_skill(Skill.FIRESHIELD, 0)
            ch.lose_ki(cost, 0)
            return
        act(
            g,
            "@WYou hold your hands up in front of you on either side and try to summon defensive @rf@Rl@Ya@rm@Re@ys@W to cover your body. The ki you have gathered pours out of your body and creates intense black @rf@Rl@Ya@rm@Re@Ys@W that cover your entire body in a protective layer!",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@W holds $s hands up in front of $m on either side and tries to summon defensive @rf@Rl@Ya@rm@Re@ys@W to cover $s body. The ki $e has gathered pours out of $s body and creates intense black @rf@Rl@Ya@rm@Re@Ys@W that cover $s entire body in a protective layer!",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.improve_skill(Skill.FIRESHIELD, 0)
        ch.lose_ki(cost, 0)
        set_flag(ch, AffFlag.FIRESHIELD, True)


class CmdWarppool(Command):
    """This allows a player to warp from one ocean/sea to another."""

    names = (Name("warppool", "warppoo"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return
        if not ch.knows_skill(Skill.WARP_POOL):
            return
        if ch.grappling or ch.grappled:
            ch.send("You are grappling with someone!\r\n")
            return
        if ch.absorbing or ch.absorbby:
            ch.send("You are struggling with someone!\r\n")
            return
        if ch.sits:
            ch.send("You should get up first.\r\n")
            return

        perc = ch.skill(Skill.WARP_POOL)
        cost = ch.maximum_ki() // 20
        prob = axion_dice(g, 0)
        arg, _ = take_arg(argument)
        if not arg:
            ch.send("What planet are you wanting to warp to?\n[ earth | frigid | kanassa | namek | aether ]\r\n")
            return
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki to perform the technique.\r\n")
            return
        if not _at_sea(g, ch.in_room):
            ch.send("You must be on or in a sea or ocean for warp pool to work.\r\n")
            return

        sea = next((s for s in _WARP_SEAS if str_eq_nocase(s[0], arg)), None)
        if sea is None:
            ch.send(
                "That is not an acceptable choice. It must be a planet with a large body of water.\n[ earth | frigid | kanassa | namek | aether ]\r\n"
            )
            return
        _, flag, already, room = sea
        if has_flag(room_of(g, ch.in_room), flag):
            ch.send(already)
            return

        if prob > perc:
            act(
                g,
                "@CYou reach your hand out and begin to swirl nearby water with it. At the same time you release ki into the water and focus your mind on sensing out the distant body of water you wish to travel to. You lose your concentration and the ritual fails!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@C reaches $s hand out and begins to swirl nearby water with it. The water that is being swirled begins to glow @wbright@B blue@C and has a distinct separation from the rest of the waters. Suddenly a puzzled look comes across @c$n's @Cface and the water returns to normal.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.lose_ki(cost, 0)
            ch.improve_skill(Skill.WARP_POOL, 1)
            return
        act(
            g,
            "@CYou reach your hand out and begin to swirl nearby water with it. At the same time you release ki into the water and focus your mind on sensing out the distant body of water you wish to travel to. As you complete the ritual you connect the water you disturbed with the water you envisioned and warp between the two points!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C reaches $s hand out and begins to swirl nearby water with it. The water that is being swirled begins to glow @wbright@B blue@C and has a distinct separation from the rest of the waters. Suddenly @c$n@C vanishes into this water! A moment later the waters return to normal.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.improve_skill(Skill.WARP_POOL, 1)
        ch.leave()
        char_to_room(g, ch, room_vnum(room))
        act(
            g,
            "@CSuddenly a large whirlpool of flashing water begins to form nearby. After a few seconds @c$n@C pops out of the center of the pool! The water then return to normal a moment laterr...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.lose_ki(cost, 0)


class CmdHyoga(Command):
    """This allows a player to block off the exit of a room"""

    names = ("hyoga",)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return
        if not ch.knows_skill(Skill.HYOGA_KABE):
            return
        if has_flag(room_of(g, ch.in_room), RoomFlag.PEACEFUL):
            ch.send("You can not use this in such a peaceful area.\r\n")
            return
        if room_sect(g, ch.in_room) == Sector.SPACE or has_flag(room_of(g, ch.in_room), RoomFlag.SPACE):
            ch.send("You can not wall off the vastness of space.\r\n")
            return
        if room_sect(g, ch.in_room) == Sector.FLYING:
            ch.send("You can not create gravity defying glacial walls.\r\n")
            return

        skill = ch.skill(Skill.HYOGA_KABE)
        prob = axion_dice(g, 0)
        cost = int(ch.maximum_ki() // max(skill, 1) * 2.5)
        arg, _ = take_arg(argument)
        if not arg:
            ch.send(
                "What direction are you wanting to block off?\n[ N | E | S | W | NE | NW | SE | SW | U | D | I | O ]\r\n"
            )
            return
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki to perform the technique.\r\n")
            return
        dir_ = next((d for word, d in _WALL_SIDES.items() if str_eq_nocase(word, arg)), None)
        if dir_ is None:
            ch.send("That is not an acceptable direction.\n[ N | E | S | W | NE | NW | SE | SW | U | D | I | O ]\r\n")
            return
        dir2 = dir_.reverse()

        if ch.exit(dir_) is None:
            ch.send("That direction does not exist here.\r\n")
            return
        if skill < prob:
            act(
                g,
                "@CYou channel your ki and start to create a wall of water, but lose your concentration and the water promptly disappears.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@C channels $s ki and starts to create a wall of water, but loses $s concentration and the water promptly disappears.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.lose_ki(cost, 0)
            ch.improve_skill(Skill.HYOGA_KABE, 0)
            return
        newroom = nn(room_get_dir_option(g, ch.in_room, dir_)).to_room
        if has_flag(room_of(g, newroom), RoomFlag.PEACEFUL):
            ch.send("You can not block off a peaceful area.\r\n")
            return

        # A wall already there, facing this way, is melted instead
        wall = next(
            (obj for obj in room_contents(g, newroom) if obj_get_vnum(g, obj) == obj_vnum(79) and obj.cost == dir2.id),
            None,
        )
        if wall is not None:
            act(
                g,
                "@CYou place your hands on the glacial wall and concentrate. You unfreeze the wall and evaporate the water effortlessly.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@C places $s hands on the glacial wall and concentrates. Suddenly the wall melts and then evaporates!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.lose_ki(cost // 2, 0)
            wall.extract()
            return

        far_side = nn(read_object(g, obj_vnum(79)))
        obj_to_room(g, far_side, newroom)
        near_side = nn(read_object(g, obj_vnum(79)))
        obj_to_room(g, near_side, ch.in_room)

        strength = int((((ch.aff_abils.intel * skill) * ch.aff_abils.wis) * 20) + (ch.maximum_ki() * 0.001))
        for times in (20, 15, 10, 5, 2):
            if strength > ch.effective_maximum_power_level() * times:
                strength = ch.effective_maximum_power_level() + strength // times
                break

        far_side.cost = dir2.id
        far_side.weight = strength
        near_side.cost = dir_.id
        near_side.weight = strength
        far_side.fellow_wall = near_side
        near_side.fellow_wall = far_side
        act(
            g,
            "@CYou concentrate and channel your ki. A wall of water starts to form in such a way to block off the direction of your choice. As the wall becomes complete it freezes solid by your will!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C concentrates and channels $s ki. A wall of water starts to form in such a way to block off one of the directions of this area. As the wall becomes complete it freezes solid by @c$n's@C will!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        send_to_room(
            g,
            newroom,
            str_format(
                "@cA wall of water forms slowly upward blocking off the {} direction. This wall of water then freezes instantly once it stops growing.@n\r\n",
                dir2.label,
            ),
        )
        ch.improve_skill(Skill.HYOGA_KABE, 0)
        ch.lose_ki(cost, 0)


class CmdDimizu(Command):
    """This allows a player to flood a room."""

    names = ("dimizu",)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            return
        if not ch.knows_skill(Skill.DIMIZU_TORIDE):
            return

        skill = ch.skill(Skill.DIMIZU_TORIDE)
        prob = axion_dice(g, 0)
        here = ch.in_room

        if room_get_geffect(g, here) < 0:
            act(
                g,
                "@CYou concentrate and distabilie the water, separating the hydrogen and oxygen. The gases dissipate quickly.",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@C concentrates and the water filling the area seems to shudder. Suddenly the water begins to evaporate as the hydrogen and oxygen are separated.",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            room_set_geffect(g, here, 0)
            ch.wait = PULSE_1SEC
            return
        if room_sect(g, here) == Sector.UNDERWATER:
            ch.send("The area is already underwater!\r\n")
            return
        if room_sect(g, here) == Sector.SPACE or has_flag(room_of(g, here), RoomFlag.SPACE):
            ch.send("You can't flood space!\r\n")
            return
        if ch.current_ki() < ch.maximum_ki() // 12:
            ch.send("You do not have enough ki to perform the technique.\r\n")
            return
        if skill < prob:
            act(
                g,
                "@CYou gather your ki and concentrate on creating water from it. Water begins to flow upward around the entire area, but you lose your concentration and it all goes flooding away!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@C gathers $s ki and concentrates on creating water from it. Water begins to flow upward around the entire area, but $e loses $s concentration and all the water goes flooding away!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.lose_ki(ch.maximum_ki() // 12, 0)
            ch.improve_skill(Skill.DIMIZU_TORIDE, 0)
            return
        act(
            g,
            "@CYou gather your ki and concentrate on creating water from it. Water begins to flow upward around the entire area. You form the water into a perfect cube with barely any ripples in its walls. It will maintain this form for a while.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C gathers $s ki and concentrates on creating water from it. Water begins to flow upward around the entire area. @c$n@C forms the water into a perfect cube with barely any ripples in its walls. It appears the water will maintain this form for a while.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.lose_ki(ch.maximum_ki() // 12, 0)
        room_set_geffect(g, here, -3)
        ch.improve_skill(Skill.DIMIZU_TORIDE, 0)


class CmdStake(Command):
    """Allows a player to place a "beacon" on a room they want to return to if they revive from death."""

    names = (Name("stake", "stak"),)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        ch = self.ch
        if ch.is_npc():
            return
        if has_flag(ch, AffFlag.SPIRIT):
            ch.send("You are dead. You can not stake out a room to return to upon revival.\r\n")
            return
        if opt_ge(ch.in_room, room_vnum(0)) and opt_le(ch.in_room, room_vnum(14)):
            ch.send("You can not stake out an immortal room to be revived in.\r\n")
            return
        ch.send("You stake out the room you are in and will return to it if you die and are revived.\r\n")
        ch.droom = ch.in_room
