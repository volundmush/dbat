"""What hits do to what is worn."""

from __future__ import annotations

from typing import Final

from dbat.combat.kinds import HitSpot
from dbat.consts import VAL_ALL_HEALTH, AffFlag, ExtraFlag, Material, act_to
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.util.rng import rand_number
from dbat.vnum import obj_vnum
lazy from dbat.commands.objects import perform_remove
lazy from dbat.db.players.pfile import save_char
lazy from dbat.entities.objects import obj_get_vnum

__all__ = ["damage_worn"]

BARELY_WORN: Final = (obj_vnum(20099), obj_vnum(20098))
_RIPS: Final = (Material.LEATHER, Material.COTTON, Material.SILK)


def damage_worn(vict: Character, spot: HitSpot) -> None:
    """Something worn where a hit landed may be damaged."""
    if vict.current_power_level() <= 0:
        return
    g = vict.world
    slot = spot.worn[rand_number(g, 1, len(spot.worn)) - 1]
    worn = vict.equipment[slot]
    if (
        worn is None
        or rand_number(g, 1, 20) < 19
        or has_flag(vict, AffFlag.SANCTUARY)
        or has_flag(worn, ExtraFlag.UNBREAKABLE)
    ):
        return
    loss = _loss(vict, worn)
    if not loss:
        return
    worn.value[VAL_ALL_HEALTH] -= loss
    if worn.value[VAL_ALL_HEALTH] <= 0:
        worn.value[VAL_ALL_HEALTH] = 0
        set_flag(worn, ExtraFlag.BROKEN, True)
        _tell(vict, worn, "completely breaks")
        perform_remove(g, vict, slot)
        if not vict.is_npc():
            save_char(g, vict)
        return
    _tell(vict, worn, "rips a little" if worn.material() in _RIPS else "cracks a little")
    _tell_blessing(vict)


def _loss(vict: Character, worn: Object) -> int:
    g = vict.world
    loss = rand_number(g, 2, 5)
    if obj_get_vnum(g, worn) in BARELY_WORN:
        loss = 1
    if has_flag(vict, AffFlag.CURSE):
        return loss * 3
    if has_flag(vict, AffFlag.BLESS):
        return 1 if rand_number(g, 1, 3) == 3 else 0
    return loss


def _tell(vict: Character, worn: Object, does: str) -> None:
    g = vict.world
    act(g, f"@WYour $p@W {does}!@n", False, None, worn, vict, act_target(act_to.vict))
    act(g, f"@C$N's@W $p@W {does}!@n", False, None, worn, vict, act_target(act_to.notvict))


def _tell_blessing(vict: Character) -> None:
    if has_flag(vict, AffFlag.BLESS):
        vict.send("@c...But your blessing seems to have partly mended this damage.@n\r\n")
        told = "@c...but @C$N's@c body glows blue for a moment and the damage mends a little.@n"
    elif has_flag(vict, AffFlag.CURSE):
        vict.send("@r...and your curse seems to have made the damage three times worse!@n\r\n")
        told = "@c...but @C$N's@c body glows red for a moment and the damage grow three times worse!@n"
    else:
        return
    act(vict.world, told, True, None, None, vict, act_target(act_to.notvict))
