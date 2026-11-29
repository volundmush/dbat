"""The weather and the sky, as libs/dbat/src/systems/weather.cpp: so far the moon's and the star's effects on a
player entering the game. (The weather's own pulse comes with the main loop, P6.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import POS_SLEEPING, act_to, aff_flag, player_flag
from dbat.db.players.pfile import save_char
from dbat.entities.character_utils import (
    assign_affect,
    char_get_level,
    char_get_name,
    char_is_hoshijin,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
    remove_affect,
    send_to_imm,
)
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data
from dbat.util.formatting import str_format

__all__ = ["oozaru_revert", "oozaru_transform", "star_phase"]


def oozaru_transform(g: GameWorld, ch: char_data) -> None:
    if char_plr_flagged(ch, player_flag.oozaru):
        return
    act(g, "@rLooking up at the moon your heart begins to beat loudly. Sudden rage begins to fill your mind while your "
        "body begins to grow. Hair sprouts  all over your body and your teeth become sharp as your body takes on the "
        "Oozaru form!@n", True, ch, None, None, act_target(act_to.actor))  # fmt: skip
    act(g, "@R$n@r looks up at the moon as $s eyes turn red and $s heart starts to beat loudly. Hair starts to grow "
        "all over $s body as $e starts screaming. The scream turns into a roar as $s body begins to grow into a giant "
        "ape!@n", True, ch, None, None, act_target(act_to.room))  # fmt: skip
    char_plr_set(ch, player_flag.oozaru, True)


def oozaru_revert(g: GameWorld, ch: char_data) -> None:
    if not char_plr_flagged(ch, player_flag.oozaru):
        return
    act(g, "@CYour body begins to shrink back to its normal form as the power of the Oozaru leaves you. You fall "
        "asleep shortly after returning to normal!@n", True, ch, None, None, act_target(act_to.actor))  # fmt: skip
    act(g, "@c$n@C's body begins to shrink and return to normal. Their giant ape features fading back into humanoid "
        "features until $e is left normal and asleep.@n", True, ch, None, None, act_target(act_to.room))  # fmt: skip
    ch.position = POS_SLEEPING
    char_plr_set(ch, player_flag.oozaru, False)


def _check_hoshi_phase(g: GameWorld, ch: char_data, type_: int) -> None:
    if char_is_npc(ch) or char_get_level(ch) < 2 or not char_is_hoshijin(ch):
        return
    if type_ == 0:
        if ch.starphase > 0:
            act(g, "@WYour eyes and the glyphs on your skin slowly start to lose their glow. You feel the power received from the @GE@gl@Dd@wri@Dt@gc@Gh @YS@yta@Yr@W drain away from your body. It has apparently entered the @rDeath Phase@W of its cycle...@n",
                True, ch, None, None, act_target(act_to.actor))  # fmt: skip
            act(g, "@c$n@W's eyes and the glyphs on $s skin slowly start to lose their glow. You notice that $e seems weaker now for some reason.@n",
                True, ch, None, None, act_target(act_to.room))  # fmt: skip
            _phase_powerup(g, ch, 0)
    elif type_ == 1:
        if ch.starphase != 1:
            act(g, "@WYou suddenly feel a @RSURGE@W of power through your body. You feel the @GE@gl@Dd@wri@Dt@gc@Gh @YS@yta@Yr@W come into its @CBirth Phase@W and its power is flowing into your body! Finally your eyes and the glyphs on your skin begin to glow an electric @bb@Bl@Cue@W!@n",
                True, ch, None, None, act_target(act_to.actor))  # fmt: skip
            act(g, "@c$n@W suddenly seems to grow stronger for some reason. You notice $s eyes begin to glow an electric @bb@Bl@Cue@W. Suddenly glyphs start to appear all over $s skin and glow with the same light!@n",
                True, ch, None, None, act_target(act_to.room))  # fmt: skip
            _phase_powerup(g, ch, 1)
    elif type_ == 2:
        if ch.starphase != 2:
            act(g, "@WYou suddenly feel a @RSURGE@W of power through your body. You feel the @GE@gl@Dd@wri@Dt@gc@Gh @YS@yta@Yr@W come into its @GLife Phase@W and its power is flowing into your body! Finally your eyes and the glyphs on your skin begin to glow an fiery @Rr@re@Rd@W!@n",
                True, ch, None, None, act_target(act_to.actor))  # fmt: skip
            act(g, "@c$n@W suddenly seems to grow stronger for some reason. You notice $s eyes begin to glow a fiery @rR@Re@rd@W. Suddenly glyphs start to appear all over $s skin and glow with the same light!@n",
                True, ch, None, None, act_target(act_to.room))  # fmt: skip
            _phase_powerup(g, ch, 2)
    else:
        send_to_imm(g, str_format("Strange Error in star_phase by: {}", char_get_name(ch)))


def _phase_powerup(g: GameWorld, ch: char_data, phase: int) -> None:
    """quirk: the death phase takes the bonus away and returns before the phase is set, so it stays where it was"""
    if char_is_npc(ch):
        return
    # clear existing bonus...
    remove_affect(g, ch, aff_flag.starphase)
    if phase == 0:
        return
    if phase == 1:
        bonus = 5
    elif phase == 2:
        bonus = 8
    else:
        send_to_imm(g, str_format("Error: phase_powerup called with GET_PHASE equal to zero by: {}", char_get_name(ch)))
        return
    if bonus > 0:
        assign_affect(g, ch, aff_flag.starphase, 0, -1, bonus, 0, 0, 0, 0, bonus)
    ch.starphase = phase
    save_char(g, ch)


def star_phase(g: GameWorld, ch: char_data | None, type_: int) -> None:
    """The Eldritch Star's phase, felt by ch (or every player in the game)."""
    if ch is not None:
        _check_hoshi_phase(g, ch, type_)
        return
    raise NotImplementedError("the star's phase changing for everyone (the weather's pulse): P6")
