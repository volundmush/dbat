"""combine: attacks a group makes together."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from dbat.combat.hit import Hit
from dbat.combat.kinds import DamageSort, GroupAttack
from dbat.commands.base import Command, Name
from dbat.commands.offense.special_beams import shock_mind
from dbat.commands.offense.texts import combine as texts
from dbat.consts import AffFlag, AttackType, FindFlag, Position, WearSlot, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.systems.search import get_char_vis, search_target
from dbat.systems.techniques import tech_handle_burn
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.stringutils import str_eq_nocase

__all__ = ["CmdCombine"]

SYNERGY: Final = "@YS@yy@Yn@ye@Yr@yg@Yi@ys@Yt@yi@Yc @yB@Yo@yn@Yu@ys@Y!@n\r\n"


def _burns(ch: Character, vict: Character) -> None:
    tech_handle_burn(ch.world, ch, vict, 3)


def _shocks(ch: Character, vict: Character) -> None:
    shock_mind(vict)


@dataclass(slots=True, frozen=True)
class Joint:
    """What a group attack is, led by one of its kind."""

    text: act_msgs
    share: float  # of each one's ki
    speed: int = 0
    bonus: Callable[[Character], int] = lambda ch: 0  # the leader's, twice if all are of the kind
    avoidable: bool = True
    effect: Callable[[Character, Character], None] | None = None


def _half_ki(ch: Character) -> int:
    return int(ch.maximum_ki() * 0.5)


JOINTS: Final = {
    GroupAttack.KAMEHAMEHA: Joint(texts.KAMEHAMEHA, 0.15, 2, lambda ch: int(ch.maximum_stamina() * 0.02)),
    GroupAttack.GALIK_GUN: Joint(texts.GALIK_GUN, 0.15, 1, _half_ki),
    GroupAttack.MASENKO: Joint(texts.MASENKO, 0.15, 1, _half_ki),
    GroupAttack.DEATHBEAM: Joint(texts.DEATHBEAM, 0.1, 4),
    GroupAttack.HONOO: Joint(texts.HONOO, 0.125, 2, effect=_burns),
    GroupAttack.TWIN_SLASH: Joint(texts.TWIN_SLASH, 0.125, 2, avoidable=False),
    GroupAttack.HELL_FLASH: Joint(texts.HELL_FLASH, 0.2, 1),
    GroupAttack.PSYCHIC_BLAST: Joint(texts.PSYCHIC_BLAST, 0.125, 1, effect=_shocks),
    GroupAttack.CRUSHER_BALL: Joint(texts.CRUSHER_BALL, 0.2),
    GroupAttack.WATER_SPIKES: Joint(texts.WATER_SPIKES, 0.14),
    GroupAttack.TRIBEAM: Joint(texts.TRIBEAM, 0.2, 2, lambda ch: int(ch.effective_maximum_power_level() * 0.5)),
    GroupAttack.STAR_BREAKER: Joint(texts.STAR_BREAKER, 0.2, 0, lambda ch: int(ch.maximum_ki() * 0.6)),
    GroupAttack.SEISHOU_ENKO: Joint(texts.SEISHOU_ENKO, 0.125, 35),
    GroupAttack.RENZOKOU_ENERGY_DAN: Joint(texts.RENZOKOU_ENERGY_DAN, 0.125, 6),
}


class CmdCombine(Command):
    """A follower readies an attack, and the leader, aiming, makes it with the attacks readied."""

    names = (Name("combine", "comb"),)
    priority = 20
    min_position = Position.RESTING

    def execute(self) -> None:
        ch = self.ch
        word, rest = take_arg(self.args)
        target, _ = take_arg(rest)
        leads = ch.master is None
        if not ch.has_group():
            self.send("You need to be in a group!\r\n")
        elif not word or (leads and not target):
            self.tell_syntax("Cancel")
        elif str_eq_nocase(word, "stop"):
            self.stop()
        else:
            # quirk: the attack is the first whose name is in the word, so those of two words (twin slash and the
            # renzokou energy dan, and with them the sword and Nail's student checks) are never found
            attack = next((a for a in GroupAttack if a.word in word), None)
            if attack is None:
                self.tell_syntax("Follower Cancel")
            elif not self.knows(attack):
                return
            elif leads:
                self.lead(attack, target)
            else:
                self.ready(attack)

    def tell_syntax(self, cancel: str) -> None:
        self.send("Follower Syntax: combine (attack)\r\n")
        self.send("Leader Syntax: combine (attack) (target)\r\n")
        self.send("{} Syntax: combine stop\r\n", cancel)

    def tell_group(self, say: Callable[[Character], object]) -> None:
        """say(to) to the leader, then to each of the leader's other followers."""
        leader = nn(self.ch.master)
        say(leader)
        for fol in leader.followers:
            if fol is not self.ch:
                say(fol)

    def stop(self) -> None:
        ch = self.ch
        if ch.master is None:
            self.send("You do not need to stop as you haven't prepared anything.\r\n")
            return
        if ch.combine is None:
            self.send("You are not trying to combine any attacks...\r\n")
            return
        self.send("You stop your preparations to combine your attack with a group attack.\r\n")
        self.tell_group(
            lambda to: to.send(
                "@Y{}@C is no longer prepared to combine an attack with the group!@n\r\n", to.introduced_name(ch)
            )
        )
        ch.combine = None

    def knows(self, attack: GroupAttack) -> bool:
        ch = self.ch
        if attack is GroupAttack.TWIN_SLASH:
            weapon = ch.equipment[WearSlot.WIELD]
            if weapon is None:
                self.send("You need to wield a sword to use this technique.\r\n")
                return False
            if weapon.attack_type() is not AttackType.SLASH:
                self.send("You are not wielding a sword, you need one to use this technique.\r\n")
                return False
        if not ch.skill(attack.skill):
            self.send("You do not know that skill.\r\n")
            return False
        if attack is GroupAttack.RENZOKOU_ENERGY_DAN and ch.sensei is not Sensei.NAIL:
            self.send("Only students of Nail know how to combine that attack effectively.\r\n")
            return False
        if not _charged(ch):  # quirk: and a leader goes on
            self.send("You need to have the minimum of 5{} ki charged to combine.\r\n", "%")
        return True

    def ready(self, attack: GroupAttack) -> None:
        """A follower's part."""
        ch = self.ch
        if not _charged(ch):
            self.send("You do not have the minimum 5{} ki charged.\r\n", "%")
            return
        act(self.g, "@C$n@c appears to be concentrating hard and focusing $s energy!@n\r\n", True, ch, None, None,
            act_target(act_to.room))  # fmt: skip
        self.tell_group(
            lambda to: to.send(
                "@BCOMBINE@c: @Y{}@C has prepared to combine a @c'@G{}@c'@C with the next group attack!@n\r\n",
                to.introduced_name(ch),
                attack.word,
            )
        )
        ch.combine = attack

    def lead(self, attack: GroupAttack, target: str) -> None:
        """The leader's: it is made, with those that are ready."""
        ch = self.ch
        vict = get_char_vis(self.g, ch, search_target(target), FindFlag.CHAR_ROOM)
        if vict is None:
            self.send("Who will your combined attack be targeting?\r\n")
            return
        if vict is ch:
            self.send("No targeting yourself...\r\n")
            return
        ch.combine = attack
        if any(has_flag(fol, AffFlag.GROUP) and fol.combine is not None and _charged(fol) for fol in ch.followers):
            _make(ch, vict, attack)
        else:
            self.send(
                "You do not have any followers who have readied an attack to combine or they do not have enough ki anymore to combine said attack.\r\n"  # noqa: E501
            )


def _charged(ch: Character) -> bool:
    return ch.charge >= ch.maximum_ki() * 0.05


def _draw(ch: Character, share: float, total: int) -> int:
    """That share of ch's ki added to total, or what charge they have; spent."""
    if ch.charge >= ch.maximum_ki() * share:
        total = int(total + ch.maximum_ki() * share)
        ch.charge = int(ch.charge - ch.maximum_ki() * share)
    else:
        total += ch.charge
        ch.charge = 0
    return total


def _make(ch: Character, vict: Character, attack: GroupAttack) -> None:
    """ch's group attacks vict together."""
    g = ch.world
    joint = JOINTS[attack]
    skills = ch.skill(attack.skill)
    act_triple(g, joint.text, ch, None, vict)
    bonus = joint.bonus(ch)
    total = _draw(ch, joint.share, 0)
    members = 1
    same = True
    for fol in ch.followers:
        if not has_flag(fol, AffFlag.GROUP):
            continue
        same = same and fol.combine is attack
        total = _draw(fol, joint.share, total)
        members += 1
        # quirk: one who has readied nothing joins with the last of them, and a blank name
        readied = fol.combine if fol.combine is not None else GroupAttack.RENZOKOU_ENERGY_DAN
        skills += fol.skill(readied.skill)
        called = readied.label if fol.combine is not None else "\n"
        act(g, str_format("@Y$n@W times and merges $s @B'@R{}@B'@W into the group attack!@n", called), True, fol,
            None, None, act_target(act_to.room))  # fmt: skip
        act(g, str_format("@WYou time and merge your @B'@R{}@B'@W into the group attack!@n", called), True, fol,
            None, None, act_target(act_to.actor))  # fmt: skip
    total += bonus * 2 if same else bonus
    if joint.avoidable and _avoided(ch, vict, joint.speed + skills // members):
        return
    if joint.effect is not None:
        joint.effect(ch, vict)
    Hit(ch, vict, total, DamageSort.KI).deal()
    if same:
        for fol in ch.followers:
            fol.send(SYNERGY)
        ch.send(SYNERGY)


def _avoided(ch: Character, vict: Character, speed: int) -> bool:
    """Whether vict dodges or blocks it. (quirk: by the leader's speed and strength)"""
    g = ch.world
    if speed < vict.skill(Skill.DODGE) + ch.aff_abils.cha // 10:
        told = "@GYou manage to dodge nimbly through the combined attack of your enemies!@n"
    elif speed < vict.skill(Skill.BLOCK) + ch.aff_abils.str // 10:
        told = "@GYou manage to effectivly block the combined attack of your enemies with the help of your great strength!@n"  # noqa: E501
    else:
        return False
    act(g, told, True, vict, None, None, act_target(act_to.actor))
    # quirk: so it is told of a block too
    act(g, "@r$n@G manages to dodge nimbly through the combined attack!@n", True, vict, None, None,
        act_target(act_to.room))  # fmt: skip
    return True
