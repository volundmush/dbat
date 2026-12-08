"""The heartbeat's player upkeep (training.cpp's base_update()), every two seconds: the day's interest and player count,
and each player's tick, its effects in order."""

from __future__ import annotations

from collections.abc import Callable

from dbat.combat.fighting import set_fighting
from dbat.combat.groups import leader_sensei
from dbat.commands.misc.techniques import ash_burn
from dbat.commands.movement import carry_drop
from dbat.commands.other.scouter import check_eq
from dbat.consts import (
    AdminLevel,
    AffFlag,
    LogLevel,
    PlayerFlag,
    act_to,
)
from dbat.entities import Character
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import (
    room_get_geffect,
    room_set_geffect,
)
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.storage.etc import save_time
from dbat.structs import GameWorld
from dbat.systems.toplist import topWrite
from dbat.systems.weather import oozaru_transform
from dbat.util.asserts import nn
from dbat.util.log import mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import add_commas
lazy from dbat.commands.other.abilities import CmdAbsorb

__all__ = ["tick_players"]


def _absorbing_moved_off(ch: Character) -> None:
    """ch stops absorbing someone who's left the room."""
    target = ch.absorbing
    if target is not None and ch.in_room != target.in_room:
        ch.send("You stop absorbing {}!\r\n", target.display_name())
        target.absorbby = None
        ch.absorbing = None


def _stop_absorbing(ch: Character, target: Character, why: str) -> None:
    """An android stops absorbing target, and the two fight."""
    act(
        f"@WYou stop absorbing stamina and ki from @c$N as {why}@W!@n",
        True,
        ch,
        None,
        target,
        act_target(act_to.actor),
    )
    act("@C$n@W stops absorbing stamina and ki from you!@n", True, ch, None, target, act_target(act_to.vict))
    act("@C$n@W stops absorbing stamina and ki from @c$N@w!@n", True, ch, None, target, act_target(act_to.notvict))
    # (The C++ took the absorber, ch itself, for the one ch fights, so neither fought: L17)
    if ch.fighting is not target:
        set_fighting(ch, target)
    if target.fighting is not ch:
        set_fighting(target, ch)
    target.absorbby = None
    ch.absorbing = None


def _absorbed_gain(ch: Character, leader: Character, what: str, needs_master: bool) -> int | None:
    """A permanent gain from absorbing, if the roll gives one, with the group leader's bonus."""
    g = ch.world
    if rand_number(g, 1, 8) < 6:
        return None
    level = ch.total_level()
    gain = rand_number(g, level // 2, level * 3) + level * 18
    if level > 30:
        gain += rand_number(g, level * 2, level * 4) + level * 50
    if level > 60:
        gain *= 2
    if level > 80:
        gain *= 3
    if level > 90:
        gain *= 4
    ch.send("@gYou gain +@G{:d}@g permanent {}!@n\r\n", gain, what)
    if (
        (not needs_master or ch.master is not None)
        and leader_sensei(ch) is Sensei.ANDSIX
        and has_flag(leader, PlayerFlag.SENSEM)
    ):
        gbonus = int(gain * 0.15)
        gain += gbonus
        ch.send("The leader of your group conveys an extra bonus! @D[@G+{}@D]@n \r\n", add_commas(gbonus))
    return gain


def _absorb(ch: Character) -> None:
    """An android's absorbing: stopping when the target is drained, and the stamina, ki and gains taken."""
    g = ch.world
    target = ch.absorbing
    if (
        target is not None
        and target.current_stamina() < ch.maximum_stamina() // 15
        and target.current_ki() < ch.maximum_ki() // 15
    ):
        _stop_absorbing(ch, target, "they don't have enough for you to take")
    target = ch.absorbing
    if target is None or rand_number(g, 1, 9) < 6:
        return
    if not (target.current_stamina() > ch.maximum_stamina() // 15 or target.current_ki() > ch.maximum_ki() // 15):
        return
    ch.gain_ki(int(ch.maximum_ki() * 0.08), True)
    ch.gain_stamina(int(ch.maximum_stamina() * 0.08), True)
    target.lose_ki(ch.maximum_ki() // 20, 1)
    target.lose_stamina(ch.maximum_stamina() // 20, 1)
    act("@WYou absorb stamina and ki from @c$N@W!@n", True, ch, None, target, act_target(act_to.actor))
    act("@C$n@W absorbs stamina and ki from you!@n", True, ch, None, target, act_target(act_to.vict))
    target.send("@wTry 'escape'!@n\r\n")
    act("@C$n@W absorbs stamina and ki from @c$N@w!@n", True, ch, None, target, act_target(act_to.notvict))
    if ch.current_power_level() < ch.effective_maximum_power_level():
        ch.gain_health(int(ch.maximum_ki() * 0.04), True)
        ch.send("@CYou convert a portion of the absorbed energy into refilling your powerlevel.@n\r\n")
    if ch.is_full_stamina() and ch.is_full_ki():
        _stop_absorbing(ch, target, "you are full")
    sum_ = not ch.at_soft_cap(0, 1.0)
    mum = not ch.at_soft_cap(2, 1.0)
    ium = not ch.at_soft_cap(1, 1.0)
    leader = ch.master or ch
    if sum_ and (gain := _absorbed_gain(ch, leader, "powerlevel", False)) is not None:
        ch.gain_base_power_level(gain, False)
    if mum and (gain := _absorbed_gain(ch, leader, "stamina", False)) is not None:
        ch.gain_base_stamina(gain, False)
    if ium and (gain := _absorbed_gain(ch, leader, "ki", True)) is not None:
        ch.gain_base_ki(gain, False)
    for capped, what, gain_base in (
        (sum_, "powerlevel", Character.gain_base_power_level),
        (mum, "stamina", Character.gain_base_stamina),
        (ium, "ki", Character.gain_base_ki),
    ):
        if not capped and rand_number(g, 1, 8) >= 6:
            ch.send("@gYou gain +@G{:d}@g permanent {}. You may need to level.@n\r\n", 1, what)
            gain_base(ch, 1, False)


def _npc_absorb(ch: Character) -> None:
    """A switched-into NPC's absorbing."""
    g = ch.world
    _absorbing_moved_off(ch)
    drained = ch.absorbing
    if ch.race is Race.ANDROID and drained is not None and rand_number(g, 1, 10) >= 7:
        drain1 = int(ch.maximum_ki() * 0.01)
        drain2 = int(ch.maximum_stamina() * 0.01)
        if drained.current_stamina() - drain2 < 0:
            drain2 = drained.current_stamina()
        if drained.current_ki() - drain1 < 0:
            drain1 = drained.current_ki()
        drained.lose_stamina(drain2, 1)  # (the C++ took none of it from them: L13)
        drained.lose_ki(drain1, 1)
        ch.gain_stamina(drain2, True)
        ch.gain_ki(drain1, True)
        ch.gain_health(int(drain1 * 0.5), True)
        if ch.is_full_ki() and ch.is_full_stamina():
            CmdAbsorb.run(ch)


# Goop regeneration's messages, by the ticks left: (bio's to ch, bio's to the room, others' to ch, others' to the room)
_GOOP_STAGES: dict[int, tuple[str, str | None, str, str | None]] = {
    60: (
        "@GConciousness slowly returns to you. You realize quickly that some of your cells have "
        "survived. You take control of your regenerative processes and focus on growing a new "
        "body!@n",
        None,
        "@MSlowly you regain conciousness. The various split off chunks of your body begin to likewise stir.@n",
        "@MYou think you notice the chunks of @m$n@M's moving slightly.@n",
    ),
    30: (
        "@GFrom the collection of cells growing a crude form of your body starts to take shape!@n",
        "@GYou start to notice a large mass of pulsing flesh growing before you!@n",
        "@MYou will the various chunks of your body to return and slowly more and more of them "
        "begin to fly into you. Your body begins to grow larger and larger as this process "
        "unfolds!@n ",
        "@MThe various chunks of @m$n@M's body start to fly into the largest chunk! As the "
        "chunks collide they begin to form a larger and still growing blob of goo!@n",
    ),
    15: (
        "@GYour body has almost reached its previous form! Only a little more regenerating is needed!@n",
        "@GThe lump of flesh has now grown to the size where the likeness of @g$n@G can be seen "
        "of it! It appears that $e is regenerating $s body from what was only a few cells!@n",
        "@MYour body has reached half its previous size as your limbs ooze slowly out into their proper shape!@n",
        "@m$n@M's body has regenerated to half its previous size! Slowly $s limbs ooze out into "
        "their proper shape! It won't be long now till $e has fully regenerated!@n",
    ),
}


def _goop_regenerated(ch: Character) -> None:
    if ch.race is Race.BIO:
        ch.restore_health(True)
        act(
            "@GYour body has fully regenerated! You flex your arms and legs outward with a rush of renewed strength!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            "@g$n@G's body has fully regenerated! Suddenly $e flexes $s arms and legs and a rush of "
            "power erupts from off of $s body!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    elif ch.race is Race.SAIYAN:  # Zenkai Boost
        ch.set_current_health_percent(0.5)
        if ch.current_ki_percent() < 0.25:  # if less than 25%, restore up to 25%
            ch.set_current_ki_percent(0.25)
        if ch.current_stamina_percent() < 0.25:
            ch.set_current_stamina_percent(0.25)
        if not ch.in_arena():
            zenkai_pl = int(ch.basepl * 0.03)
            zenkai_ki = int(ch.baseki * 0.015)
            zenkai_st = int(ch.basest * 0.015)
            ch.gain_base_power_level(zenkai_pl, False)
            ch.gain_base_ki(zenkai_ki, False)
            ch.gain_base_stamina(zenkai_st, False)
            ch.send("@D[@YZ@ye@wn@Wk@Ya@yi @YB@yo@wo@Ws@Yt@D] @WYou feel much stronger!\r\n")
            ch.send(
                "@D[@RPL@Y:@n+{}@D] @D[@CKI@Y:@n+{}@D] @D[@GSTA@Y:@n+{}@D]@n\r\n",
                add_commas(zenkai_pl),
                add_commas(zenkai_ki),
                add_commas(zenkai_st),
            )
        act(
            "@RYou collapse to the ground, body pushed beyond the typical limits of exhaustion. The "
            "passage of time distorts and an indescribable amount of time passes as raw emotions "
            "pass through your very being. Your eyes open and focus with a newfound clarity as your "
            "unadulterated emotions and feelings revive you for a second wind!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            "@r$n@R collapses to the ground, seemingly dead. After a brief moment, their eyes flash "
            "open with a determined look on their face!",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        ch.restore_health(True)
        act(
            "@MYour body has fully regenerated! You scream out in triumph and a short gust of steam "
            "erupts from your pores!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            "@m$n@M's body has fully regenerated! Suddenly $e screams out in gleeful triumph and "
            "short gust of steam erupts from $s skin pores!",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    set_flag(ch, PlayerFlag.GOOP, False)


def _goop(ch: Character) -> None:
    """Regenerating from goop, a stage every so many ticks (the timer counts down for everyone)."""
    goop = has_flag(ch, PlayerFlag.GOOP)
    stage = _GOOP_STAGES.get(ch.gooptime) if goop else None
    if stage is not None:
        bio_ch, bio_room, other_ch, other_room = stage
        to_ch, to_room = (bio_ch, bio_room) if ch.race is Race.BIO else (other_ch, other_room)
        act(to_ch, True, ch, None, None, act_target(act_to.actor))
        if to_room is not None:
            act(to_room, True, ch, None, None, act_target(act_to.room))
        ch.gooptime = ch.gooptime - 1
    elif goop and ch.gooptime == 0:
        _goop_regenerated(ch)
    else:
        ch.gooptime = ch.gooptime - 1


_LAVA = (
    "@RLava spews up violently from the cracks in the ground!@n",
    "@RThe lava bubbles and gives off tremendous heat!@n",
    "@RNoxious fumes rise from the bubbling lava!@n",
    "@RSome of the lava cools as it spreads further from the source!@n",
)


def _lava(ch: Character) -> None:
    """Lava in the room spreads, now and then."""
    g = ch.world
    where = ch.in_room
    if room_get_geffect(g, where) < 1 or rand_number(g, 1, 100) < 96:
        return
    if room_get_geffect(g, where) <= 4:
        text = _LAVA[rand_number(g, 1, 4) - 1]
    elif room_get_geffect(g, where) == 5:
        text = "@RLava covers the entire area now!@n"
    else:
        return
    act(text, False, ch, None, None, act_target(act_to.room))
    act(text, False, ch, None, None, act_target(act_to.actor))
    room_set_geffect(g, where, room_get_geffect(g, where) + 1)


def _ash(ch: Character) -> None:
    """Now and then, ash in the air burns."""
    if rand_number(ch.world, 1, 15) >= 14:
        ash_burn(ch)


def _cursed(ch: Character) -> None:
    """A curse drains the life force, to no less than 40%, refilling a demon's."""
    forty_lf = int(ch.maximum_life_force() * 0.4)
    if has_flag(ch, AffFlag.CURSE) and ch.current_life_force() > forty_lf:
        ch.lose_life_force_percent(0.01, 0)
        ch.demon_refill_life_force(int(ch.maximum_life_force() * 0.01))
        if ch.current_life_force() < forty_lf:
            ch.gain_life_force(forty_lf - ch.current_life_force(), True)


def _backstab_cooldown(ch: Character) -> None:
    if ch.backstabcool > 0:
        ch.backstabcool = ch.backstabcool - 1


def _concentration_cooldowns(ch: Character) -> None:
    """Concentrating, and self-destructing, become possible again."""
    if ch.con_cooldown > 0:
        ch.con_cooldown = ch.con_cooldown - 2
        if ch.con_cooldown <= 0:
            ch.con_cooldown = 0
            ch.send("You can concentrate again.\r\n")
    if ch.con_sdcooldown > 0:
        ch.con_sdcooldown = ch.con_sdcooldown - 10
        if ch.con_sdcooldown <= 0:
            ch.con_sdcooldown = 0
            ch.send("Your body has recovered from your last selfdestruct.\r\n")


def _carried_and_defended_elsewhere(ch: Character) -> None:
    """Whoever ch carries, defends or is defended by, if they're in another room now, is let go."""
    carrying = ch.carried_character()
    if carrying is not None and carrying.in_room != ch.in_room:
        carry_drop(ch, 3)
    defender = ch.defender
    if defender is not None and ch.in_room != defender.in_room:
        defender.defending = None
        ch.defender = None
    defending = ch.defending
    if defending is not None and ch.in_room != defending.in_room:
        defending.defender = None
        ch.defending = None


def _stale_states(ch: Character) -> None:
    """An instant transmission over, a fighting position out of a fight, a seat left in another room."""
    if has_flag(ch, PlayerFlag.TRANSMISSION):
        set_flag(ch, PlayerFlag.TRANSMISSION, False)
    if ch.fighting is None and has_flag(ch, AffFlag.POSITION):
        set_flag(ch, AffFlag.POSITION, False)
    chair = ch.sits
    if chair is not None and ch.in_room != chair.in_room:
        chair.sitting = None
        ch.sits = None


def _radar(ch: Character) -> None:
    if ch.ping >= 1:
        ch.ping = ch.ping - 1
        if has_flag(ch, PlayerFlag.PILOTING) and ch.ping == 0:
            ch.send("Your radar is ready to calculate the direction of another destination.\r\n")


def _top_lists(ch: Character) -> None:
    """A mortal's place on the top lists, when their countdown comes round."""
    if ch.admlevel < AdminLevel.IMMORTAL and ch.world.TOPCOUNTDOWN <= 0 and ch.total_level() > 0:
        topWrite(ch)


def _self_destruct_readied(ch: Character) -> None:
    if (
        has_flag(ch, PlayerFlag.SELFD)
        and not has_flag(ch, PlayerFlag.SELFD2)
        and rand_number(ch.world, 4, 100) < ch.skill(Skill.SELF_DESTRUCT)
    ):
        ch.send("You feel you are ready to self destruct!\r\n")
        set_flag(ch, PlayerFlag.SELFD2, True)


def _combo_dropped(ch: Character) -> None:
    if ch.fighting is None and ch.combo is not None:
        ch.combo = None
        ch.combhits = 0


def _under_the_moon(ch: Character) -> None:
    if ch.moon_ok():
        oozaru_transform(ch)


def _interest(ch: Character) -> None:
    """The day's interest on what's in the bank (only on the tick it comes due)."""
    if ch.bank_gold > 0:
        inc = ch.bank_interest()
        ch.lastint = ch.world.LASTINTEREST
        ch.bank_gold = ch.bank_gold + inc
        ch.send("@cBank Interest@D: @Y{}@n\r\n", add_commas(inc))


def _android_absorbing(ch: Character) -> None:
    _absorbing_moved_off(ch)
    if ch.race is Race.ANDROID:
        _absorb(ch)


def _blocking_elsewhere(ch: Character) -> None:
    vict = ch.blocks
    if vict is not None and vict.in_room != ch.in_room:
        vict.blocked = None
        ch.blocks = None


def _overflow_logged(ch: Character) -> None:
    if ch.overf:
        text = "OVERFLOW: {} has caused an overflow, check for illegal activity."
        mudlog(ch.world, LogLevel.NORMAL, AdminLevel.GOD, True, text, ch.display_name())
        ch.overf = False


def _spam_forgiven(ch: Character) -> None:
    if ch.spam > 0:
        ch.spam = 0


type _Effect = Callable[[Character], None]

# A player's tick, in order: what comes before the day's interest, and what comes after (the order is the random
# rolls' order too)
_BEFORE_INTEREST: tuple[_Effect, ...] = (
    _ash,
    _cursed,
    _backstab_cooldown,
    _goop,
    _concentration_cooldowns,
    _carried_and_defended_elsewhere,
    _stale_states,
    _radar,
    _top_lists,
    _self_destruct_readied,
    _combo_dropped,
    _under_the_moon,
)
_AFTER_INTEREST: tuple[_Effect, ...] = (
    check_eq,
    _lava,
    _android_absorbing,
    _blocking_elsewhere,
    _overflow_logged,
    _spam_forgiven,
)


def _player_tick(ch: Character, interest_due: bool) -> None:
    for effect in _BEFORE_INTEREST:
        effect(ch)
    if interest_due:
        _interest(ch)
    for effect in _AFTER_INTEREST:
        effect(ch)


def tick_players(g: GameWorld) -> None:
    """The heartbeat's every two seconds: the daily interest and player count, and each player's timers and effects."""
    interest_due = countch = False
    pcoun = 0
    if g.INTERESTTIME != 0 and g.now() >= g.INTERESTTIME and g.now() != 0:
        g.INTERESTTIME = g.now() + 86400
        g.LASTINTEREST = g.now()
        save_time(g, g.time_info)
        interest_due = countch = True
    if g.TOPCOUNTDOWN > 0:
        g.TOPCOUNTDOWN -= 4

    for d in g.each_connection():
        if not desc_is_playing(d):
            continue
        ch = nn(d.character)
        if ch.is_npc():
            _npc_absorb(ch)
            continue
        if countch:
            pcoun += 1
        _player_tick(ch, interest_due)

    if countch:
        g.PCOUNT = pcoun
        g.PCOUNTDAY = g.now()
    if g.TOPCOUNTDOWN <= 0:
        g.TOPCOUNTDOWN = 60
