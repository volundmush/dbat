"""The texts of self destruct."""

from __future__ import annotations

from dbat.net.messages import ActMessages

CALMS = (
    "@wYour body slowly stops flashing. Steam rises from your skin as you slowly let off the energy you built up in a "
    "safe manner.@n",
    "@w$n's body slowly stops flashing. Steam rises from $s skin as $e slowly lets off the energy $e built up in a "
    "safe manner.@n",
)
GLOWS = (
    "@RYour body starts to glow @wwhite@R and flash. The flashes start out slowly but steadily increase in speed. Your "
    "aura begins to burn around your body at the same time in a violent fashion!@n",
    "@R$n's body starts to glow @wwhite@R and flash. The flashes start out slowly but steadily increase in speed. $n's "
    "aura begins to burn around $s body at the same time in a violent fashion!@n",
)
EXPLODES = (
    "@RYou EXPLODE! The explosion expands outward burning up all surroundings for a large distance. The explosion "
    "takes on the shape of a large energy dome with you at its center!@n",
    "@R$n EXPLODES! The explosion expands outward burning up all surroundings for a large distance. The explosion "
    "takes on the shape of a large energy dome with $n at its center!@n",
)
ON_ONE = ActMessages(
    "@RYou EXPLODE! The explosion concentrates on @r$N@R, engulfing $M in a sphere of deadly energy!@n",
    "@R$n EXPLODES! The explosion concentrates on YOU, engulfing your body in a sphere of deadly energy!@n",
    "@R$n EXPLODES! The explosion concentrates on @r$N@R, engulfing $M in a sphere of deadly energy!@n",
    True,
)
CAUGHT = ActMessages(
    "@r$N@R is caught in the explosion!@n",
    "@RYou are caught in the explosion!@n",
    "@r$N@R is caught in the explosion!@n",
    True,
)
