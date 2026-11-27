"""The weather and the sky, as libs/dbat/src/systems/weather.cpp: so far the moon's and the star's effects on a
player entering the game. (The weather's own pulse comes with the main loop, P6.)"""

from __future__ import annotations

from dbat.consts import POS_SLEEPING, act_to, player_flag
from dbat.entities.character_utils import char_get_level, char_is_hoshijin, char_is_npc, char_plr_flagged, char_plr_set
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data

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
    if (type_ == 0 and ch.starphase > 0) or (type_ in (1, 2) and ch.starphase != type_) or type_ not in (0, 1, 2):
        raise NotImplementedError("a Hoshijin's star phase changing (phase_powerup()): P5")


def star_phase(g: GameWorld, ch: char_data | None, type_: int) -> None:
    """The Eldritch Star's phase, felt by ch (or every player in the game)."""
    if ch is not None:
        _check_hoshi_phase(g, ch, type_)
        return
    raise NotImplementedError("the star's phase changing for everyone (the weather's pulse): P6")
