"""The texts of beams."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText, Landing
from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

GALIKGUN = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your Galik Gun!@n",
        "@WYou move quickly and block @C$n's@W Galik Gun!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Galik Gun!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your Galik Gun, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Galik Gun, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Galik Gun, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Galik Gun misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Galik Gun at you, but misses!@n ",
        "@c$n@W fires a Galik Gun at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Galik Gun misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Galik Gun at you, but misses!@n",
        "@c$n@W fires a Galik Gun at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou take your charged ki and form a sparkling purple shroud of energy around your body! You swing "
                "your arms towards @c$N@W with your palms flatly facing $M and shout '@mG@Mal@wik @mG@Mu@wn@W!' as the "
                "energy around your body forms into a beam and crashes into $S body!@n",
                "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s "
                "arms towards you with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy "
                "around $s body forms into a beam and crashes into your body!@n",
                "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s "
                "arms towards @c$N@W with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy "
                "around $s body forms into a beam and crashes into @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou take your charged ki and form a sparkling purple shroud of energy around your body! You swing "
                "your arms towards @c$N@W with your palms flatly facing $M and shout '@mG@Mal@wik @mG@Mu@wn@W!' as the "
                "energy around your body forms into a beam and crashes into $S face!@n",
                "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s "
                "arms towards you with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy "
                "around $s body forms into a beam and crashes into your face!@n",
                "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s "
                "arms towards @c$N@W with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy "
                "around $s body forms into a beam and crashes into @c$N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou take your charged ki and form a sparkling purple shroud of energy around your body! You swing "
                "your arms towards @c$N@W with your palms flatly facing $M and shout '@mG@Mal@wik @mG@Mu@wn@W!' as the "
                "energy around your body forms into a beam and crashes into $S gut!@n",
                "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s "
                "arms towards you with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy "
                "around $s body forms into a beam and crashes into your gut!@n",
                "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s "
                "arms towards @c$N@W with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy "
                "around $s body forms into a beam and crashes into @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou take your charged ki and form a sparkling purple shroud of energy around your body! You swing "
                "your arms towards @c$N@W with your palms flatly facing $M and shout '@mG@Mal@wik @mG@Mu@wn@W!' as the "
                "energy around your body forms into a beam and crashes into $S arm!@n",
                "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s "
                "arms towards you with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy "
                "around $s body forms into a beam and crashes into your arm!@n",
                "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s "
                "arms towards @c$N@W with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy "
                "around $s body forms into a beam and crashes into @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou take your charged ki and form a sparkling purple shroud of energy around your body! You swing "
                "your arms towards @c$N@W with your palms flatly facing $M and shout '@mG@Mal@wik @mG@Mu@wn@W!' as the "
                "energy around your body forms into a beam and crashes into $S leg!@n",
                "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s "
                "arms towards you with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy "
                "around $s body forms into a beam and crashes into your leg!@n",
                "@C$n@W takes $s charged ki and forms a sparkling purple shroud of energy around $mself! $e swings $s "
                "arms towards @c$N@W with palms facing out flatly and shouts '@mG@Mal@wik @mG@Mu@wn@W!' as the energy "
                "around $s body forms into a beam and crashes into @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a Galik Gun at $p@W!@n", "@C$n@W fires a Galik Gun at $p@W!@n"),
)

FINAL_FLASH = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your final flash!@n",
        "@WYou move quickly and block @C$n's@W final flash!@n",
        "@C$N@W moves quickly and blocks @c$n's@W final flash!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your final flash, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W final flash, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W final flash, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your final flash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a final flash at you, but misses!@n ",
        "@c$n@W fires a final flash at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your final flash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a final flash at you, but misses!@n",
        "@c$n@W fires a final flash at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou grin as you bring either hand to the sides of your body. Your charged ki begins to pool there "
                "as @bblue@W orbs of energy form in your palms. You quickly bring both hands forward slamming your "
                "wrists together with the palms flat out facing @c$N@W! You shout '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' "
                "as a massive wave of energy erupts all over @c$N@W's body!@n",
                "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool "
                "there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming "
                "$s wrists together with the palms flat out facing YOU! @C$n@W shouts '@DF@ci@Cn@Da@cl "
                "@CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over YOUR body!@n",
                "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool "
                "there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming "
                "$s wrists together with the palms flat out facing @c$N@W! @C$n@W shouts '@DF@ci@Cn@Da@cl "
                "@CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou grin as you bring either hand to the sides of your body. Your charged ki begins to pool there "
                "as @bblue@W orbs of energy form in your palms. You quickly bring both hands forward slamming your "
                "wrists together with the palms flat out facing @c$N@W! You shout '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' "
                "as a massive wave of energy erupts all over @c$N@W's face!@n",
                "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool "
                "there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming "
                "$s wrists together with the palms flat out facing YOU! @C$n@W shouts '@DF@ci@Cn@Da@cl "
                "@CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over YOUR face!@n",
                "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool "
                "there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming "
                "$s wrists together with the palms flat out facing @c$N@W! @C$n@W shouts '@DF@ci@Cn@Da@cl "
                "@CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou grin as you bring either hand to the sides of your body. Your charged ki begins to pool there "
                "as @bblue@W orbs of energy form in your palms. You quickly bring both hands forward slamming your "
                "wrists together with the palms flat out facing @c$N@W! You shout '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' "
                "as a massive wave of energy erupts all over @c$N@W's gut!@n",
                "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool "
                "there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming "
                "$s wrists together with the palms flat out facing YOU! @C$n@W shouts '@DF@ci@Cn@Da@cl "
                "@CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over YOUR gut!@n",
                "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool "
                "there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming "
                "$s wrists together with the palms flat out facing @c$N@W! @C$n@W shouts '@DF@ci@Cn@Da@cl "
                "@CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou grin as you bring either hand to the sides of your body. Your charged ki begins to pool there "
                "as @bblue@W orbs of energy form in your palms. You quickly bring both hands forward slamming your "
                "wrists together with the palms flat out facing @c$N@W! You shout '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' "
                "as a massive wave of energy erupts all over @c$N@W's arm!@n",
                "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool "
                "there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming "
                "$s wrists together with the palms flat out facing YOU! @C$n@W shouts '@DF@ci@Cn@Da@cl "
                "@CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over YOUR arm!@n",
                "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool "
                "there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming "
                "$s wrists together with the palms flat out facing @c$N@W! @C$n@W shouts '@DF@ci@Cn@Da@cl "
                "@CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou grin as you bring either hand to the sides of your body. Your charged ki begins to pool there "
                "as @bblue@W orbs of energy form in your palms. You quickly bring both hands forward slamming your "
                "wrists together with the palms flat out facing @c$N@W! You shout '@DF@ci@Cn@Da@cl @CF@Dl@ca@Cs@Dh@W!' "
                "as a massive wave of energy erupts all over @c$N@W's leg!@n",
                "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool "
                "there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming "
                "$s wrists together with the palms flat out facing YOU! @C$n@W shouts '@DF@ci@Cn@Da@cl "
                "@CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over YOUR leg!@n",
                "@C$n@W grins as $e brings either hand to the sides of $s body. @C$n@W's charged ki begins to pool "
                "there as @bblue@W orbs of energy form in $s palms. @C$n@W quickly brings both hands forward slamming "
                "$s wrists together with the palms flat out facing @c$N@W! @C$n@W shouts '@DF@ci@Cn@Da@cl "
                "@CF@Dl@ca@Cs@Dh@W!' as a massive wave of energy erupts all over @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a final flash at $p@W!@n", "@C$n@W fires a final flash at $p@W!@n"),
)

TRIBEAM = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your tribeam!@n",
        "@WYou move quickly and block @C$n's@W tribeam!@n",
        "@C$N@W moves quickly and blocks @c$n's@W tribeam!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your tribeam, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W tribeam, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W tribeam, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your tribeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a tribeam at you, but misses!@n ",
        "@c$n@W fires a tribeam at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your tribeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a tribeam at you, but misses!@n",
        "@c$n@W fires a tribeam at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged ki as you form a triangle with your hands. You aim the gap between your "
                "hands at @c$N@W and shout '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from your "
                "hands and slams into $S body!@n",
                "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s "
                "hands at YOU and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands "
                "and slams into YOUR body!@n",
                "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s "
                "hands at @c$N@W and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s "
                "hands and slams into @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou gather your charged ki as you form a triangle with your hands. You aim the gap between your "
                "hands at @c$N@W and shout '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from your "
                "hands and slams into $S head!@n",
                "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s "
                "hands at YOU and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands "
                "and slams into YOUR head!@n",
                "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s "
                "hands at @c$N@W and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s "
                "hands and slams into @c$N@W's head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged ki as you form a triangle with your hands. You aim the gap between your "
                "hands at @c$N@W and shout '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from your "
                "hands and slams into $S gut!@n",
                "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s "
                "hands at YOU and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands "
                "and slams into YOUR gut!@n",
                "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s "
                "hands at @c$N@W and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s "
                "hands and slams into @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou gather your charged ki as you form a triangle with your hands. You aim the gap between your "
                "hands at @c$N@W and shout '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from your "
                "hands and slams into $S arm!@n",
                "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s "
                "hands at YOU and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands "
                "and slams into YOUR arm!@n",
                "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s "
                "hands at @c$N@W and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s "
                "hands and slams into @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou gather your charged ki as you form a triangle with your hands. You aim the gap between your "
                "hands at @c$N@W and shout '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from your "
                "hands and slams into $S leg!@n",
                "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s "
                "hands at YOU and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s hands "
                "and slams into YOUR leg!@n",
                "@C$n@W gathers $s charged ki as $e forms a triangle with $s hands. @C$n@W aims the gap between $s "
                "hands at @c$N@W and shouts '@rT@RR@YI@rB@RE@YA@rM@W!'. A bright blast of energy explodes from $s "
                "hands and slams into @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a tribeam at $p@W!@n", "@C$n@W fires a tribeam at $p@W!@n"),
)

DODONPA = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your dodonpa!@n",
        "@WYou move quickly and block @C$n's@W dodonpa!@n",
        "@C$N@W moves quickly and blocks @c$n's@W dodonpa!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your dodonpa, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W dodonpa, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W dodonpa, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your dodonpa misses, flying through the air harmlessly!@n",
        "@C$n@W fires a dodonpa at you, but misses!@n ",
        "@c$n@W fires a dodonpa at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your dodonpa misses, flying through the air harmlessly!@n",
        "@C$n@W fires a dodonpa at you, but misses!@n",
        "@c$n@W fires a dodonpa at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged ki into your index finger and point at @c$N@W. A @Ygolden@W glow forms "
                "around your finger tip right before you shout '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fire a large golden "
                "beam! The beam slams into $S body and explodes!@n",
                "@C$n@W gathers $s charged ki into $s index finger and points at you. A @Ygolden@W glow forms around "
                "the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The "
                "beam slams into your body and explodes!@n",
                "@C$n@W gathers $s charged ki into $s index finger and points at @c$N@W. A @Ygolden@W glow forms "
                "around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden "
                "beam! The beam slams into @c$N@W's body and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou gather your charged ki into your index finger and point at @c$N@W. A @Ygolden@W glow forms "
                "around your finger tip right before you shout '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fire a large golden "
                "beam! The beam slams into $S face and explodes!@n",
                "@C$n@W gathers $s charged ki into $s index finger and points at you. A @Ygolden@W glow forms around "
                "the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The "
                "beam slams into your face and explodes!@n",
                "@C$n@W gathers $s charged ki into $s index finger and points at @c$N@W. A @Ygolden@W glow forms "
                "around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden "
                "beam! The beam slams into @c$N@W's face and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged ki into your index finger and point at @c$N@W. A @Ygolden@W glow forms "
                "around your finger tip right before you shout '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fire a large golden "
                "beam! The beam slams into $S gut and explodes!@n",
                "@C$n@W gathers $s charged ki into $s index finger and points at you. A @Ygolden@W glow forms around "
                "the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The "
                "beam slams into your gut and explodes!@n",
                "@C$n@W gathers $s charged ki into $s index finger and points at @c$N@W. A @Ygolden@W glow forms "
                "around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden "
                "beam! The beam slams into @c$N@W's gut and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou gather your charged ki into your index finger and point at @c$N@W. A @Ygolden@W glow forms "
                "around your finger tip right before you shout '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fire a large golden "
                "beam! The beam slams into $S arm and explodes!@n",
                "@C$n@W gathers $s charged ki into $s index finger and points at you. A @Ygolden@W glow forms around "
                "the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The "
                "beam slams into your arm and explodes!@n",
                "@C$n@W gathers $s charged ki into $s index finger and points at @c$N@W. A @Ygolden@W glow forms "
                "around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden "
                "beam! The beam slams into @c$N@W's arm and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou gather your charged ki into your index finger and point at @c$N@W. A @Ygolden@W glow forms "
                "around your finger tip right before you shout '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fire a large golden "
                "beam! The beam slams into $S leg and explodes!@n",
                "@C$n@W gathers $s charged ki into $s index finger and points at you. A @Ygolden@W glow forms around "
                "the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden beam! The "
                "beam slams into your leg and explodes!@n",
                "@C$n@W gathers $s charged ki into $s index finger and points at @c$N@W. A @Ygolden@W glow forms "
                "around the finger tip right before $e shouts '@YD@yo@Yd@yo@Yn@yp@Ya@W!' and fires a large golden "
                "beam! The beam slams into @c$N@W's leg and explodes!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a dodonpa at $p@W!@n", "@C$n@W fires a dodonpa at $p@W!@n"),
)

MASENKO = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your masenko!@n",
        "@WYou move quickly and block @C$n's@W masenko!@n",
        "@C$N@W moves quickly and blocks @c$n's@W masenko!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your masenko, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W masenko, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W masenko, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your masenko misses, flying through the air harmlessly!@n",
        "@C$n@W fires a masenko at you, but misses!@n ",
        "@c$n@W fires a masenko at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your masenko misses, flying through the air harmlessly!@n",
        "@C$n@W fires a masenko at you, but misses!@n",
        "@c$n@W fires a masenko at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou place your hands on top of each other and raise them over your head. Energy that you have "
                "charged gathers into your palms just before you bring them down aimed at @c$N@W! You scream "
                "'@RMasenko @rHa!@W' as you release your attack. A bright red wave of energy flows from your hands and "
                "slams into $S body!@n",
                "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged "
                "gathers into $s palms just before $e brings them down aimed at you! $e screams '@RMasenko @rHa!@W' as "
                "$e releases $s attack. A bright red wave of energy flows from $s hands and slams into YOUR body!@n",
                "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged "
                "gathers into $s palms just before $e brings them down aimed at @c$N@W! $e screams '@RMasenko @rHa!@W' "
                "as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into @c$N@W's "
                "body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou place your hands on top of each other and raise them over your head. Energy that you have "
                "charged gathers into your palms just before you bring them down aimed at @c$N@W! You scream "
                "'@RMasenko @rHa!@W' as you release your attack. A bright red wave of energy flows from your hands and "
                "slams into $S face!@n",
                "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged "
                "gathers into $s palms just before $e brings them down aimed at you! $e screams '@RMasenko @rHa!@W' as "
                "$e releases $s attack. A bright red wave of energy flows from $s hands and slams into YOUR face!@n",
                "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged "
                "gathers into $s palms just before $e brings them down aimed at @c$N@W! $e screams '@RMasenko @rHa!@W' "
                "as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into @c$N@W's "
                "face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou place your hands on top of each other and raise them over your head. Energy that you have "
                "charged gathers into your palms just before you bring them down aimed at @c$N@W! You scream "
                "'@RMasenko @rHa!@W' as you release your attack. A bright red wave of energy flows from your hands and "
                "slams into $S gut!@n",
                "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged "
                "gathers into $s palms just before $e brings them down aimed at you! $e screams '@RMasenko @rHa!@W' as "
                "$e releases $s attack. A bright red wave of energy flows from $s hands and slams into YOUR gut!@n",
                "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged "
                "gathers into $s palms just before $e brings them down aimed at @c$N@W! $e screams '@RMasenko @rHa!@W' "
                "as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into @c$N@W's "
                "gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou place your hands on top of each other and raise them over your head. Energy that you have "
                "charged gathers into your palms just before you bring them down aimed at @c$N@W! You scream "
                "'@RMasenko @rHa!@W' as you release your attack. A bright red wave of energy flows from your hands and "
                "slams into $S arm!@n",
                "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged "
                "gathers into $s palms just before $e brings them down aimed at you! $e screams '@RMasenko @rHa!@W' as "
                "$e releases $s attack. A bright red wave of energy flows from $s hands and slams into YOUR arm!@n",
                "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged "
                "gathers into $s palms just before $e brings them down aimed at @c$N@W! $e screams '@RMasenko @rHa!@W' "
                "as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into @c$N@W's "
                "arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou place your hands on top of each other and raise them over your head. Energy that you have "
                "charged gathers into your palms just before you bring them down aimed at @c$N@W! You scream "
                "'@RMasenko @rHa!@W' as you release your attack. A bright red wave of energy flows from your hands and "
                "slams into $S leg!@n",
                "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged "
                "gathers into $s palms just before $e brings them down aimed at you! $e screams '@RMasenko @rHa!@W' as "
                "$e releases $s attack. A bright red wave of energy flows from $s hands and slams into YOUR leg!@n",
                "@C$n@W places $s hands on top of each other and raises them over $s head. Energy that $e had charged "
                "gathers into $s palms just before $e brings them down aimed at @c$N@W! $e screams '@RMasenko @rHa!@W' "
                "as $e releases $s attack. A bright red wave of energy flows from $s hands and slams into @c$N@W's "
                "leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a masenko at $p@W!@n", "@C$n@W fires a masenko at $p@W!@n"),
)

KAMEHAMEHA = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your kamehameha!@n",
        "@WYou move quickly and block @C$n's@W kamehameha!@n",
        "@C$N@W moves quickly and blocks @c$n's@W kamehameha!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your kamehameha, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W kamehameha, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W kamehameha, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your kamehameha misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kamehameha at you, but misses!@n ",
        "@c$n@W fires a kamehameha at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your kamehameha misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kamehameha at you, but misses!@n",
        "@c$n@W fires a kamehameha at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou cup your hands at your side and begin to pool your charged ki there. As the ki pools there you "
                "begin to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly you bring your hands forward facing "
                "@c$N@W and shout '@BHAAAA!!!@W' while releasing a bright blue kamehameha at $M! It slams into $S body "
                "and explodes!@n",
                "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins "
                "to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing you and "
                "shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into your body and "
                "explodes!@n",
                "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins "
                "to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing @c$N@W "
                "and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into $S body and "
                "explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou cup your hands at your side and begin to pool your charged ki there. As the ki pools there you "
                "begin to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly you bring your hands forward facing "
                "@c$N@W and shout '@BHAAAA!!!@W' while releasing a bright blue kamehameha at $M! It slams into $S face "
                "and explodes!@n",
                "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins "
                "to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing you and "
                "shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into your face and "
                "explodes!@n",
                "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins "
                "to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing @c$N@W "
                "and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into $S face and "
                "explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou cup your hands at your side and begin to pool your charged ki there. As the ki pools there you "
                "begin to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly you bring your hands forward facing "
                "@c$N@W and shout '@BHAAAA!!!@W' while releasing a bright blue kamehameha at $M! It slams into $S gut "
                "and explodes!@n",
                "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins "
                "to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing you and "
                "shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into your gut and "
                "explodes!@n",
                "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins "
                "to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing @c$N@W "
                "and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into $S gut and "
                "explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou cup your hands at your side and begin to pool your charged ki there. As the ki pools there you "
                "begin to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly you bring your hands forward facing "
                "@c$N@W and shout '@BHAAAA!!!@W' while releasing a bright blue kamehameha at $M! It slams into $S arm "
                "and explodes!@n",
                "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins "
                "to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing you and "
                "shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into your arm and "
                "explodes!@n",
                "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins "
                "to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing @c$N@W "
                "and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into $S arm and "
                "explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou cup your hands at your side and begin to pool your charged ki there. As the ki pools there you "
                "begin to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly you bring your hands forward facing "
                "@c$N@W and shout '@BHAAAA!!!@W' while releasing a bright blue kamehameha at $M! It slams into $S leg "
                "and explodes!@n",
                "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins "
                "to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing you and "
                "shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into your leg and "
                "explodes!@n",
                "@C$n@W cups $s hands at $s side and begins to pool charged ki there. As the ki pools there $e begins "
                "to chant, '@BKaaaaa@bmeeee@Bhaaaaaaa@bmeeeee@W'. Suddenly $e brings $s hands forward facing @c$N@W "
                "and shouts '@BHAAAA!!!@W' while releasing a bright blue kamehameha! It slams into $S leg and "
                "explodes!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a kamehameha at $p@W!@n", "@C$n@W fires a kamehameha at $p@W!@n"),
)

DUALBEAM = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your dualbeam!@n",
        "@WYou move quickly and block @C$n's@W dualbeam!@n",
        "@C$N@W moves quickly and blocks @c$n's@W dualbeam!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your dualbeam, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W dualbeam, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W dualbeam, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your dualbeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a dualbeam at you, but misses!@n ",
        "@c$n@W fires a dualbeam at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your dualbeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a dualbeam at you, but misses!@n",
        "@c$n@W fires a dualbeam at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged energy up through the circuits in your arms. A @gg@Gr@We@wen @Wglow appears "
                "around your hand right as you aim it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S "
                "body in that instant!@n",
                "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears "
                "around $s hand right as $e aims it at YOU. A @gg@Gr@We@wen @Wbeam blasts out and slams into YOUR body "
                "in that instant!@n",
                "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears "
                "around $s hand right as $e aims it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S "
                "body in that instant!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou gather your charged energy up through the circuits in your arms. A @gg@Gr@We@wen @Wglow appears "
                "around your hand right as you aim it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S "
                "face in that instant!@n",
                "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears "
                "around $s hand right as $e aims it at YOU. A @gg@Gr@We@wen @Wbeam blasts out and slams into YOUR face "
                "in that instant!@n",
                "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears "
                "around $s hand right as $e aims it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S "
                "face in that instant!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged energy up through the circuits in your arms. A @gg@Gr@We@wen @Wglow appears "
                "around your hand right as you aim it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S "
                "gut in that instant!@n",
                "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears "
                "around $s hand right as $e aims it at YOU. A @gg@Gr@We@wen @Wbeam blasts out and slams into YOUR gut "
                "in that instant!@n",
                "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears "
                "around $s hand right as $e aims it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S gut "
                "in that instant!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou gather your charged energy up through the circuits in your arms. A @gg@Gr@We@wen @Wglow appears "
                "around your hand right as you aim it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S "
                "arm in that instant!@n",
                "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears "
                "around $s hand right as $e aims it at YOU. A @gg@Gr@We@wen @Wbeam blasts out and slams into YOUR arm "
                "in that instant!@n",
                "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears "
                "around $s hand right as $e aims it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S arm "
                "in that instant!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou gather your charged energy up through the circuits in your arms. A @gg@Gr@We@wen @Wglow appears "
                "around your hand right as you aim it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S "
                "leg in that instant!@n",
                "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears "
                "around $s hand right as $e aims it at YOU. A @gg@Gr@We@wen @Wbeam blasts out and slams into YOUR leg "
                "in that instant!@n",
                "@C$n@W gathers $s charged energy up through the circuits in $s arms. A @gg@Gr@We@wen @Wglow appears "
                "around $s hand right as $e aims it at @c$N@W. A @gg@Gr@We@wen @Wbeam blasts out and slams into $S leg "
                "in that instant!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a dualbeam at $p@W!@n", "@C$n@W fires a dualbeam at $p@W!@n"),
)

BEAM = AttackText(
    parry=ActMessages(
        "@C$N@W deflects your beam, sending it flying away!@n",
        "@WYou deflect @C$n's@W beam sending it flying away!@n",
        "@C$N@W deflects @c$n's@W beam sending it flying away!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks beam!@n",
        "@WYou move quickly and block @C$n's@W beam!@n",
        "@C$N@W moves quickly and blocks @c$n's@W beam!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your beam, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W beam, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W beam, letting it slam into the surroundings!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your beam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow beam at you, but misses!@n ",
        "@c$n@W fires a bright yellow beam at @C$N@W, but somehow misses!@n ",
        True,
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your beam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow beam at you, but misses!@n",
        "@c$n@W fires a bright yellow beam at @C$N@W, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large beam that slams into $S chest!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large beam that slams into your chest!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large beam that slams into $N@W's chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large beam that slams into $S face!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large beam that slams into your face!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large beam that slams into $N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large beam that slams into $S gut!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large beam that slams into your gut!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large beam that slams into $N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large beam that slams into $S arm!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large beam that slams into your arm!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large beam that slams into $N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large beam that slams into $S leg!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large beam that slams into your leg!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large beam that slams into $N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a beam at $p@W!@n", "@C$n@W fires a beam at $p@W!@n"),
    at_object_hidden=True,
)

BEAM_PUSHES = ActMessages(
    "$N@W is pushed away by the blast!@n",
    "@WYou are pushed away by the blast!@n",
    "$N@W is pushed away by the blast!@n",
    True,
)

BEAM_SLAMS = ActMessages(
    "$N@W is pushed away by the blast, but is slammed into an obstruction!@n",
    "@WYou are pushed away by the blast, but are slammed into an obstruction!@n",
    "$N@W is pushed away by the blast, but is slammed into an obstruction!@n",
    True,
)
