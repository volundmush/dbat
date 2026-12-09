"""What is seen of a death, by where it is, whether a blow or ki did it, and a roll."""

from __future__ import annotations

from enum import Enum, auto
from typing import Final

from dbat.consts import DeathType, RoomFlag, Sector
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import room_sect, room_sunken
from dbat.net.messages import ActMessages, act_triple
from dbat.util.rng import rand_number

__all__ = ["tell_death"]


class Terrain(Enum):
    GROUND = auto()
    WATER = auto()
    SPACE = auto()
    AIR = auto()
    SUNKEN = auto()

    @classmethod
    def around(cls, ch: Character) -> Terrain:
        g = ch.world
        sector = room_sect(g, ch.in_room)
        if sector in (Sector.SHALLOWS, Sector.WATER):
            return cls.WATER
        if has_flag(g.room(ch.in_room), RoomFlag.SPACE):
            return cls.SPACE
        if sector == Sector.FLYING:
            return cls.AIR
        return cls.SUNKEN if room_sunken(g, ch.in_room) else cls.GROUND


def tell_death(ch: Character, vict: Character, *, ki: bool) -> None:
    """Tells of vict's death by ch's blow, or ki; and so what will be left of the body."""
    roll = rand_number(ch.world, 1, 5) - 1
    act_triple((BY_KI if ki else BY_BLOW)[Terrain.around(vict)][roll], ch, None, vict)
    left = (LEFT_BY_KI if ki else LEFT_BY_BLOW)[roll]
    if left is not None and vict.death_type != DeathType.HEAD:  # a severed head stays off
        vict.death_type = left


# What each roll leaves of the body, if it changes that
LEFT_BY_BLOW: Final = (None, None, None, DeathType.PULP, DeathType.PULP)
LEFT_BY_KI: Final = (DeathType.VAPOR, DeathType.HALF, DeathType.VAPOR, None, None)

# By roll
BY_BLOW: Final[dict[Terrain, tuple[ActMessages, ...]]] = {
    Terrain.GROUND: (
        ActMessages(
            "@R$N@r coughs up blood before falling to the ground dead.@n",
            "@rYou cough up blood before falling to the ground dead.@n",
            "@R$N@r coughs up blood before falling down dead.@n",
            True,
        ),
        ActMessages(
            "@R$N@r crumples to the ground dead.@n",
            "@rYou crumple to the ground dead.@n",
            "@R$N@r crumples to the ground dead.@n",
            True,
        ),
        ActMessages(
            "@R$N@r cries out $S last breath before dying.@n",
            "@rYou cry out your last breath before dying.@n",
            "@R$N@r cries out $S last breath before dying.@n",
            True,
        ),
        ActMessages(
            "@R$N@r writhes on the ground screaming in pain before finally dying!@n",
            "@rYou writhe on the ground screaming in pain before finally dying!@n",
            "@R$N@r writhes on the ground screaming in pain before finally dying!@n",
            True,
        ),
        ActMessages(
            "@R$N@r hits the ground dead with such force that blood flies into the air briefly!@n",
            "@rYou hit the ground dead with such force that blood flies into the air briefly!@n",
            "@R$N@r hits the ground dead with such force that blood flies into the air briefly!@n",
            True,
        ),
    ),
    Terrain.WATER: (
        ActMessages(
            "@R$N@r coughs up blood and dies before falling down to the water. A large splash accompanies $S body "
            "hitting the water!@n",
            "@rYou cough up blood and die before falling down to the water. A large splash accompanies your body "
            "hitting the water!@n",
            "@R$N@r coughs up blood and dies before falling down to the water. A large splash accompanies $S body "
            "hitting the water!@n",
            True,
        ),
        ActMessages(
            "@R$N@r crumples down to the water, with the signs of life leaving $S eyes as $E floats in the water.@n",
            "@rYou crumple down to the water and die.@n",
            "@R$N@r crumples down to the water, with the signs of life leaving $S eyes as $E floats in the water.@n",
            True,
        ),
        ActMessages(
            "@R$N@r cries out $S last breath before dying and leaving a floating corpse behind.@n",
            "@rYou cry out your last breath before dying.@n",
            "@R$N@r cries out $S last breath before dying and leaving a floating corpse behind.@n",
            True,
        ),
        ActMessages(
            "@R$N@r writhes in the water screaming in pain before finally dying!@n",
            "@rYou writhe in the water screaming in pain before finally dying!@n",
            "@R$N@r writhes in the water screaming in pain before finally dying!@n",
            True,
        ),
        ActMessages(
            "@R$N@r hits the water dead with such force that blood mixed with water flies into the air briefly!@n",
            "@rYou hit the water dead with such force that blood mixed with water flies into the air briefly!@n",
            "@R$N@r hits the water dead with such force that blood mixed with water flies into the air briefly!@n",
            True,
        ),
    ),
    Terrain.SPACE: (
        ActMessages(
            "@R$N@r coughs up blood and dies. The blood freezes and floats freely through space...@n",
            "@rYou cough up blood and die. The blood freezes and floats freely through space...@n",
            "@R$N@r coughs up blood and dies. The blood freezes and floats freely through space...@n",
            True,
        ),
        ActMessages(
            "@R$N@r dies and leaves $S corpse floating freely in space.@n",
            "@rYou die and leave your corpse floating freely in space.@n",
            "@R$N@r dies and leaves $S corpse floating freely in space.@n",
            True,
        ),
        ActMessages(
            "@R$N@r cries out $S last breath before dying.@n",
            "@rYou cry out your last breath before dying.@n",
            "@R$N@r cries out $S last breath before dying.@n",
            True,
        ),
        ActMessages(
            "@R$N@r writhes in space trying to scream in pain before $e finally dies!@n",
            "@rYou writhe in space trying to scream in pain before you finally die!@n",
            "@R$N@r writhes in space trying to scream in pain before $e finally dies!@n",
            True,
        ),
        ActMessages(
            "@R$N@r dies suddenly leaving behind a badly damaged corpse floating in space!@n",
            "@rYou die suddenly leaving behind a badly damaged corpse floating in space!@n",
            "@R$N@r dies suddenly leaving behind a badly damaged corpse floating in space!@n",
            True,
        ),
    ),
    Terrain.AIR: (
        ActMessages(
            "@R$N@r coughs up blood before $s corpse starts to fall to the ground far below.@n",
            "@rYou coughs up blood before your corpse starts to fall to the ground far below.@n",
            "@R$N@r coughs up blood before $s corpse starts to fall to the ground far below.@n",
            True,
        ),
        ActMessages(
            "@R$N@r dies and $S corpse begins to fall to the ground below.@n",
            "@rYou die and your corpse begins to fall to the ground below.@n",
            "@R$N@r dies and $S corpse begins to fall to the ground below.@n",
            True,
        ),
        ActMessages(
            "@R$N@r cries out $S last breath before dying.@n",
            "@rYou cry out your last breath before dying.@n",
            "@R$N@r cries out $S last breath before dying.@n",
            True,
        ),
        ActMessages(
            "@R$N@r writhes in midair screaming in pain before finally dying!@n",
            "@rYou writhe in midair screaming in pain before finally dying!@n",
            "@R$N@r writhes in midair screaming in pain before finally dying!@n",
            True,
        ),
        ActMessages(
            "@R$N@r snaps back and dies with such force that blood flies into the air briefly!@n",
            "@rYou snap back and die with such force that blood flies into the air briefly!@n",
            "@R$N@r hits the ground dead with such force that blood flies into the air briefly!@n",
            True,
        ),
    ),
    Terrain.SUNKEN: (
        ActMessages(
            "@R$N@r coughs up blood before $s corpse starts to float limply in the water.@n",
            "@rYou coughs up blood before your corpse starts to float limply in the water.@n",
            "@R$N@r coughs up blood before $s corpse starts to float limply in the water.@n",
            True,
        ),
        ActMessages(
            "@R$N@r dies and $S corpse begins to float limply in the water.@n",
            "@rYou die and your corpse begins to float limply in the water.@n",
            "@R$N@r dies and $S corpse begins to float limply in the water.@n",
            True,
        ),
        ActMessages(
            "@R$N@r cries out $S last breath before dying.@n",
            "@rYou cry out your last breath before dying.@n",
            "@R$N@r cries out $S last breath before dying.@n",
            True,
        ),
        ActMessages(
            "@R$N@r writhes and thrashes in the water trying to scream before finally dying!@n",
            "@rYou writhe and thrash in the water trying to scream before finally dying!@n",
            "@R$N@r writhes and thrashes in the water trying to scream before finally dying!@n",
            True,
        ),
        ActMessages(
            "@R$N@r snaps back and dies with such force that blood floods out of $S body into the water!@n",
            "@rYou snap back and die with such force that blood floods out of your body into the water!@n",
            "@R$N@r hits the ground dead with such force that blood floods out of $S body into the water!@n",
            True,
        ),
    ),
}

# By roll
BY_KI: Final[dict[Terrain, tuple[ActMessages, ...]]] = {
    Terrain.GROUND: (
        ActMessages(
            "@R$N@r explodes and chunks of $M shower to the ground.@n",
            "@rYou explode leaving only chunks behind.@n",
            "@R$N@r explodes and chunks of $M shower to the ground.@n",
            True,
        ),
        ActMessages(
            "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
            "@rThe bottom half of your body is all that remains as you die.@n",
            "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
            True,
        ),
        ActMessages(
            "@R$N@r is completely disintegrated in the attack!@n",
            "@rYour body completely disintegrates in the attack!@n",
            "@R$N@r is completely disintegrated in the attack!@n",
            True,
        ),
        ActMessages(
            "@R$N@r falls down as a smoldering corpse!@n",
            "@rYour body falls down as a smoldering corpse!@n",
            "@R$N@r falls down as a smoldering corpse!@n",
            True,
        ),
        ActMessages(
            "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
            "@rWhat's left of your body slams into the ground as you die!@n",
            "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
            True,
        ),
    ),
    Terrain.WATER: (
        ActMessages(
            "@R$N@r explodes and chunks of $M shower to the ground.@n",
            "@rYou explode leaving only chunks behind.@n",
            "@R$N@r explodes and chunks of $M shower to the ground.@n",
            True,
        ),
        ActMessages(
            "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
            "@rThe bottom half of your body is all that remains as you die.@n",
            "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
            True,
        ),
        ActMessages(
            "@R$N@r is completely disintegrated in the attack!@n",
            "@rYour body completely disintegrates in the attack!@n",
            "@R$N@r is completely disintegrated in the attack!@n",
            True,
        ),
        ActMessages(
            "@R$N@r falls down as a smoldering corpse!@n",
            "@rYour body falls down as a smoldering corpse!@n",
            "@R$N@r falls down as a smoldering corpse!@n",
            True,
        ),
        ActMessages(
            "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
            "@rWhat's left of your body slams into the ground as you die!@n",
            "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
            True,
        ),
    ),
    Terrain.SPACE: (
        ActMessages(
            "@R$N@r explodes and chunks of $M shower out into every direction of space.@n",
            "@rYou explode leaving only chunks behind.@n",
            "@R$N@r explodes and chunks of $M shower out into every direction of space.@n",
            True,
        ),
        ActMessages(
            "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
            "@rThe bottom half of your body is all that remains as you die.@n",
            "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
            True,
        ),
        ActMessages(
            "@R$N@r is completely disintegrated in the attack!@n",
            "@rYour body completely disintegrates in the attack!@n",
            "@R$N@r is completely disintegrated in the attack!@n",
            True,
        ),
        ActMessages(
            "@R$N@r floats away as a smoldering corpse!@n",
            "@rYour body floats away as a smoldering corpse!@n",
            "@R$N@r floats away as a smoldering corpse!@n",
            True,
        ),
        ActMessages(
            "@rWhat's left of @R$N@r's body floats away through space!@n",
            "@rWhat's left of your body floats away through space!@n",
            "@rWhat's left of @R$N@r's body floats away through space!@n",
            True,
        ),
    ),
    Terrain.AIR: (
        ActMessages(
            "@R$N@r explodes and chunks of $M shower towards the ground far below.@n",
            "@rYou explode leaving only chunks behind.@n",
            "@R$N@r explodes and chunks of $M shower toward the ground far below.@n",
            True,
        ),
        ActMessages(
            "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
            "@rThe bottom half of your body is all that remains as you die.@n",
            "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
            True,
        ),
        ActMessages(
            "@R$N@r is completely disintegrated in the attack!@n",
            "@rYour body completely disintegrates in the attack!@n",
            "@R$N@r is completely disintegrated in the attack!@n",
            True,
        ),
        ActMessages(
            "@R$N@r falls down toward the ground as a smoldering corpse!@n",
            "@rYour body falls down toward the ground as a smoldering corpse!@n",
            "@R$N@r falls down toward the ground as a smoldering corpse!@n",
            True,
        ),
        ActMessages(
            "@rWhat's left of @R$N@r's body falls toward the ground as $E dies!@n",
            "@rWhat's left of your body falls toward the ground as you die!@n",
            "@rWhat's left of @R$N@r's body falls toward the ground as $E dies!@n",
            True,
        ),
    ),
    Terrain.SUNKEN: (
        ActMessages(
            "@R$N@r explodes and chunks of $M float freely through the water.@n",
            "@rYou explode leaving only chunks behind.@n",
            "@R$N@r explodes and chunks of $M float freely through the water.@n",
            True,
        ),
        ActMessages(
            "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
            "@rThe bottom half of your body is all that remains as you die.@n",
            "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
            True,
        ),
        ActMessages(
            "@R$N@r is completely disintegrated in the attack!@n",
            "@rYour body completely disintegrates in the attack!@n",
            "@R$N@r is completely disintegrated in the attack!@n",
            True,
        ),
        ActMessages(
            "@R$N@r falls back as a smoldering corpse!@n",
            "@rYour body falls back as a smoldering corpse!@n",
            "@R$N@r falls back as a smoldering corpse!@n",
            True,
        ),
        ActMessages(
            "@rWhat's left of @R$N@r's body floats limply as $E dies!@n",
            "@rWhat's left of your body floats limply as you die!@n",
            "@rWhat's left of @R$N@r's body floats limply as $E dies!@n",
            True,
        ),
    ),
}
