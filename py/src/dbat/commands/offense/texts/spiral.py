"""The texts of the spiral comet."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText, Landing
from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

BLAST = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your Spiral Comet blast!@n",
        "@WYou move quickly and block @C$n's@W Spiral Comet blast!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Spiral Comet blast!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your Spiral Comet blast, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Spiral Comet blast, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Spiral Comet blast, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Spiral Comet blast misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Spiral Comet blast at you, but misses!@n ",
        "@c$n@W fires a Spiral Comet blast at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Spiral Comet blast misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Spiral Comet blast at you, but misses!@n",
        "@c$n@W fires a Spiral Comet blast at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S chest and "
                "explodes!@n",
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR chest "
                "and explodes!@n",
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S chest "
                "and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S head and "
                "explodes!@n",
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR head and "
                "explodes!@n",
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S head "
                "and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S body and "
                "explodes!@n",
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR body and "
                "explodes!@n",
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S body "
                "and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S arm and "
                "explodes!@n",
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR arm and "
                "explodes!@n",
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S arm and "
                "explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S leg and "
                "explodes!@n",
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR leg and "
                "explodes!@n",
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S leg and "
                "explodes!@n",
                True,
            ),
        ),
    ),
)

VORTEX = (
    "@mFlying to a spot above your intended target you begin to move so fast all that can be seen of you are trails of "
    "color. You focus your movements into a vortex and prepare to attack!@n",
    "@w$n@m flies to a spot above and begins to move so fast all that can be seen of $m are trails of color. Suddenly "
    "$e focuses $s movements into a spinning vortex and you lose track of $s movements entirely!@n",
)
