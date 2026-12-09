"""The texts of balls in flight."""

from __future__ import annotations

from typing import NamedTuple

from dbat.net.messages import ActMessages


class Falling(NamedTuple):
    """How a charged ball comes down."""

    on_target: tuple[str, str]  # to the target, to the room
    on_area: str


# One parried ({} is its name)
DEFLECTED_AGAIN = ActMessages(
    "@C$N@W deflects your {}, sending it flying away!@n",
    "@WYou deflect @C$n's@W {} sending it flying away!@n",
    "@C$N@W deflects @c$n's@W {} sending it flying away!@n",
    True,
)
DEFLECTED_AT_SOMEONE = ActMessages(
    "@WYou watch as the deflected {} slams into @C$N@W, exploding with a roar of blinding light!@n",
    "@c$n@W watches as the deflected {} slams into you! The {} explodes with a roar of blinding light!@n",
    "@c$n@W watches as the deflected {} slams into @C$N@W! The {} explodes with a roar of blinding light!@n",
    True,
)
DEFLECTED_AT_SOMETHING = (
    "@WYou watch as the deflected {} slams into @g$p@W, exploding with a roar of blinding light!@n",
    "@c$n@W watches as the deflected {} slams into @g$p@W, exploding with a roar of blinding light!@n",
)
DEFLECTED_AT_GROUND = (
    "@WYou watch as the deflected {} slams into the ground, exploding with a roar of blinding light!@n",
    "@WThe deflected {} slams into the ground, exploding with a roar of blinding light!@n",
)

# One dodged
PURSUES = ActMessages(
    "@RIt turns around at the last second and begins to pursue @r$N@R!@n",
    "@RIt turns around at the last second and begins to pursue YOU!@n",
    "@RIt turns around at the last second and begins to pursue @r$N@R!@n",
    True,
)
FAILS_TO_FOLLOW = ActMessages(
    "@RIt fails to follow after @r$N@R!@n",
    "@RIt fails to follow after YOU!@n",
    "@RIt fails to follow after @r$N@R!@n",
    True,
)
TURNED_AROUND = ActMessages(
    "@RYou turn it around and send it back after @r$N@R!@n",
    "@W$n @Rturns it around and sends it back after YOU!@n",
    "@W$n @Rturns it around and sends it back after @r$N@R!@n",
    True,
)

# What one that goes into the room does to the scenery, by roll (or nothing)
OUTSIDE = {
    1: "Debris is thrown into the air and showers down thunderously!",
    3: "A cloud of dust envelopes the entire area!",
    4: "The surrounding area roars and shudders from the impact!",
    5: "The ground shatters apart from the stress of the impact!",
    6: "The explosion continues to burn spreading out and devouring some more of the ground before dying out.",
}
LAVA = "Lava spews up through cracks in the ground, roaring into the sky as a large column of molten rock!"
UNDERWATER = (
    ("The water churns violently!",),
    ("Large bubbles rise from the movement!",),
    ("The water collapses in on the hole created!", "The water collapses in on the hole create!"),
)
ON_WATER = (
    "A huge column of water erupts from the impact!",
    "The impact briefly causes a swirling vortex of water!",
    "A huge depression forms in the water and erupts into a wave from the impact!",
)
INSIDE = (
    "Debris is thrown into the air and showers down thunderously!",
    "The structure of the surrounding room cracks and quakes from the blast!",
    "Parts of the ceiling collapse, crushing into the floor!",
    "The surrounding area roars and shudders from the impact!",
    "The ground shatters apart from the stress of the impact!",
    "The walls of the surrounding room crack in the same instant!",
)

# One after someone
PURSUES_ON = ("@wThe $p@w pursues after you!@n", "@wThe $p@W pursues after @C$n@w!@n")
ROCKETS = (
    "@RThe $p@R makes a tight turn and rockets straight for you!@n",
    "@RThe $p@R makes a tight turn and rockets straight for @r$n@n",
)
SLAMS = (
    "@rThe $p@r slams into your body, exploding in a flash of bright light!@n",
    "@rThe $p@r slams into @R$n's@r body, exploding in a flash of bright light!@n",
)
KNOCKED_AWAY = (
    "@wYou manage to deflect the $p@W sending it flying away and depleting some of its energy.@n",
    "@C$n @wmanages to deflect the $p@w sending it flying away and depleting some of its energy.@n",
)
KNOCKED_INTO_SURROUNDINGS = (
    "@wYou manage to deflect the $p@w sending it flying away into the nearby surroundings!@n",
    "@C$n @wmanages to deflect the $p@w sending it flying away into the nearby surroundings!@n",
)
LOSES_SIGHT = ActMessages(
    "@wYou lose sight of @C$N@W and let $p@W fly away!@n",
    "@wYou manage to escape @C$n's@W $p@W!@n",
    "@C$n@W loses sight of @c$N@W and lets $s $p@W fly away!@n",
    True,
)
DIRECTS = ActMessages(
    "@RYou move your hand and direct $p@R after @r$N@R!@n",
    "@r$n@R moves $s hand and directs $p@R after YOU!@n",
    "@r$n@R moves $s hand and directs $p@R after @r$N@R!@n",
    True,
)
CUT_IN_HALF = ActMessages(
    "@R$N@r is cut in half by the attack!@n",
    "@rYou are cut in half by the attack!@n",
    "@R$N@r is cut in half by the attack!@n",
    True,
)
REGENERATES = ActMessages(
    "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
    "@rYou are cut in half by the attack but regenerate a moment later!@n",
    "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
    True,
)

# A charged one, coming down
GENKI_DAMA = Falling(
    (
        "@WThe large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W descends on YOU! It eclipses everything above you as it crushes "
        "down into you! You struggle against it with all your might!@n",
        "@WThe large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W descends on @C$n@W! It completely obscures $m from view as it "
        "crushes into $s body! It appears to be facing some resistance from $m!@n",
    ),
    "@WThe large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W descends on the area! It slowly burns into the ground before "
    "exploding magnificently!@n\r\n",
)
GENOCIDE = Falling(
    (
        "@WThe large @mG@Me@wn@mo@Mc@wi@md@Me@W descends on YOU! It eclipses everything above you as it crushes down "
        "into you! You struggle against it with all your might!@n",
        "@WThe large @mG@Me@wn@mo@Mc@wi@md@Me@W descends on @C$n@W! It completely obscures $m from view as it crushes "
        "into $s body! It appears to be facing some resistance from $m!@n",
    ),
    "@WThe large @mG@Me@wn@mo@Mc@wi@md@Me@W descends on the area! It slowly burns into the ground before exploding "
    "magnificently!@n\r\n",
)
NO_MATCH = (
    "@WYour strength is no match for the power of the attack! It slowly grinds into you before exploding into a "
    "massive blast!@n",
    "@C$n@W's strength is no match for the power of the attack! It slowly grinds into $m before exploding into a "
    "massive blast!@n",
)
OVERPOWERED = (
    "@WYou manage to overpower the attack! You lift up into the sky slowly with it and toss it up and away out of "
    "sight!@n",
    "@C$n@W manages to unbelievably overpower the attack! It is lifted up into the sky and tossed away dramatically!@n",
)
VANISHES = ActMessages(
    "@C$N@c disappears, avoiding the explosion!@n",
    "@cYou disappear, avoiding the explosion!@n",
    "@C$N@c disappears, avoiding the explosion!@n",
)
ESCAPES = ActMessages(
    "@c$N@W manages to escape the explosion!@n",
    "@WYou manage to escape the explosion!@n",
    "@c$N@W manages to escape the explosion!@n",
    True,
)
CAUGHT = ActMessages(
    "@R$N@r is caught by the explosion!@n",
    "@RYou are caught by the explosion!@n",
    "@R$N@r is caught by the explosion!@n",
    True,
)
