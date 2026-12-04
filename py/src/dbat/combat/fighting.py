"""Starting and stopping fights, and what they do to whoever is in them."""

from __future__ import annotations

from dbat.consts import AffFlag, Direction, Limb, Position, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import room_get_dir_option
from dbat.net.messages import act, act_target, send_to_room
from dbat.util.asserts import nn
from dbat.util.formatting import str_format

__all__ = ["impact_sound", "regrow_limbs", "set_fighting", "stop_fighting", "update_position"]


def set_fighting(ch: Character, vict: Character) -> None:
    """ch fights vict, if they aren't fighting someone already."""
    if ch is not vict and ch.fighting is None:
        ch.world.combat_list.add(ch.id, ch)
        ch.fighting = vict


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
            send_to_room(g, nn(room_get_dir_option(g, ch.in_room, door)).to_room, text)


def regrow_limbs(ch: Character) -> None:
    """A mutant's limbs mend, and grow back."""
    g = ch.world
    for limb in Limb:
        if 0 < ch.limb(limb) < 50:
            to_char = str_format("The bones in your {} have mended them selves.", limb.label)
            to_room = str_format("$n starts moving $s {} gingerly for a moment.", limb.label)
        elif ch.limb(limb) <= 0:
            to_char = str_format(
                "Your {} begins to grow back very quickly. Within moments it is whole again!", limb.label
            )
            to_room = str_format("$n's {} starts to regrow! Within moments it is whole again!", limb.label)
        else:
            continue
        act(g, to_char, True, ch, None, None, act_target(act_to.actor))
        act(g, to_room, True, ch, None, None, act_target(act_to.room))
        ch.set_limb(limb, 100)
