"""Starting and stopping fights, and what they do to whoever is in them."""

from __future__ import annotations

from dbat.consts import AffFlag, Direction, Limb, MobFlag, PlayerFlag, Position
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import room_get_dir_option
from dbat.net.messages import To, act
from dbat.util.asserts import nn
lazy from dbat.combat.rewards import lessons_on
lazy from dbat.entities.mob_talk import would_spar

__all__ = ["impact_sound", "offer_spar", "regrow_limbs", "set_fighting", "stop_fighting", "update_position"]


def set_fighting(ch: Character, vict: Character) -> None:
    """ch fights vict, if they aren't fighting someone already."""
    if ch is not vict and ch.fighting is None:
        ch.world.combat_list.add(ch.id, ch)
        ch.fighting = vict
        offer_spar(ch, vict)


def offer_spar(ch: Character, foe: Character) -> None:
    """With combat lessons on, a willing mob spars with a player in a sparring stance, unasked, when the two of them
    fight each other and no one else."""
    player, mob = (foe, ch) if ch.is_npc() else (ch, foe)
    if (
        not lessons_on(player)
        or player.is_npc()
        or not mob.is_npc()
        or not has_flag(player, PlayerFlag.SPAR)
        or has_flag(mob, MobFlag.SPAR)
        or player.fighting not in (None, mob)
        or mob.fighting not in (None, player)
        or not would_spar(mob, player)
    ):
        return
    set_flag(mob, MobFlag.SPAR, True)
    act("@C$n@w moves into $s sparring stance.@n", mob, hide_invisible=False)


def stop_fighting(ch: Character) -> None:
    if ch.is_npc():
        ch.combo = None
        ch.combhits = 0
    ch.world.combat_list.remove(ch.id, ch)
    ch.fighting = None
    if has_flag(ch, AffFlag.POSITION):
        set_flag(ch, AffFlag.POSITION, False)
    update_position(ch)


def update_position(ch: Character) -> None:
    """ch's position as their PL has it: standing, stunned, incapacitated, mortally wounded or dead."""
    power = ch.current_power_level()
    if has_flag(ch, AffFlag.KNOCKED) or (power > 0 and ch.position > Position.STUNNED):
        return
    if ch.position == Position.SITTING and ch.fighting is not None:
        return
    if power > 0:
        ch.position = Position.STANDING
    elif power <= -11:
        ch.position = Position.DEAD
    elif power <= -6:
        ch.position = Position.MORTALLY_WOUNDED
    elif power <= -3:
        ch.position = Position.INCAPACITATED
    else:
        ch.position = Position.STUNNED


def impact_sound(ch: Character, text: str) -> None:
    """The rooms around ch hear the battle."""
    g = ch.world
    for door in Direction:
        if ch.can_go(door):
            g.send_to_room(nn(room_get_dir_option(g, ch.in_room, door)).to_room, text)


def regrow_limbs(ch: Character) -> None:
    """A mutant's limbs mend, and grow back (a cybernetic one is left as it is)."""
    for limb in Limb:
        if ch.limb_is_cybernetic(limb):
            continue
        if 0 < ch.limb(limb) < 50:
            to_char = f"The bones in your {limb.label} have mended them selves."
            to_room = f"$n starts moving $s {limb.label} gingerly for a moment."
        elif ch.limb(limb) <= 0:
            to_char = f"Your {limb.label} begins to grow back very quickly. Within moments it is whole again!"
            to_room = f"$n's {limb.label} starts to regrow! Within moments it is whole again!"
        else:
            continue
        act(to_char, ch, to=To.ACTOR)
        act(to_room, ch)
        ch.set_limb(limb, 100)
