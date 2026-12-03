"""What a hit does to something: the steps of a Hit (hit.py) whose target is an object."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dbat.consts import VAL_ALL_HEALTH, AffFlag, ExtraFlag, Material, act_to
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.vnum import obj_vnum
lazy from dbat.entities.objects import obj_get_vnum

if TYPE_CHECKING:
    from dbat.combat.hit import Hit, Step

__all__ = ["OBJECT_STEPS"]

GLACIER_WALL: Final = obj_vnum(79)

# What each material divides damage by
_HARDNESS: Final = {
    Material.STEEL: 4, Material.MITHRIL: 6, Material.IRON: 3, Material.STONE: 2, Material.DIAMOND: 10,
}  # fmt: skip


def _tell(ch: Character, obj: Object, text: str) -> None:
    act(ch.world, text, True, ch, obj, None, act_target(act_to.actor))
    act(ch.world, text, True, ch, obj, None, act_target(act_to.room))


def hardness(hit: Hit) -> None:
    material = hit.thing.material()
    if material in _HARDNESS:
        hit.damage //= _HARDNESS[material]
    hit.damage = max(hit.damage, 1)


def unbreakable(hit: Hit) -> None:
    if has_flag(hit.thing, ExtraFlag.UNBREAKABLE):
        _tell(hit.attacker, hit.thing, "$p@w seems unaffected.@n")
        hit.end()


def glacier_wall(hit: Hit) -> None:
    """A wall of ice, whose other side is in the next room: its weight is what is left of it."""
    ch, wall = hit.attacker, hit.thing
    if obj_get_vnum(hit.world, wall) != GLACIER_WALL:
        return
    hit.end()
    if wall.weight - hit.damage <= 0:
        _tell(
            ch,
            wall,
            "$p@w breaks completely apart and then melts away.@n"
            if hit.sort.bodily
            else "$p@w is blown away into snow and water!@n",
        )
        wall.extract()
        return
    if not hit.sort.bodily:
        hit.damage *= 30
    elif has_flag(ch, AffFlag.INFUSE):
        hit.damage *= 10
    _tell(ch, wall, "$p@w cracks some.@n" if hit.sort.bodily else "$p@w melts some.@n")
    wall.weight -= hit.damage
    other = wall.fellow_wall
    if other:
        other.weight -= hit.damage
        # quirk: told of this side, and so not in the next room
        if hit.sort.bodily:
            act(hit.world, "$p@w cracks some. A humanoid shadow can be seen moving on the other side.@n", True, None,
                wall, None, act_target(act_to.room))  # fmt: skip
        else:
            act(hit.world, "$p@w melts some.@n", True, ch, wall, None, act_target(act_to.room))


def cracks(hit: Hit) -> None:
    obj = hit.thing
    if obj.value[VAL_ALL_HEALTH] - hit.damage > 0:
        _tell(hit.attacker, obj, "$p@w cracks some.@n")
        obj.value[VAL_ALL_HEALTH] -= hit.damage
    elif hit.sort.bodily:
        _tell(hit.attacker, obj, "$p@w shatters apart!@n")
        obj.value[VAL_ALL_HEALTH] = 0
        set_flag(obj, ExtraFlag.BROKEN, True)
    else:
        _tell(hit.attacker, obj, "$p@w is disintegrated!@n")
        obj.extract()


OBJECT_STEPS: Final[tuple[Step, ...]] = (hardness, unbreakable, glacier_wall, cracks)
