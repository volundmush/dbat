"""The texts of kiblasts."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText, Landing
from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

ERASER = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your eraser cannon!@n",
        "@WYou move quickly and block @C$n's@W eraser cannon!@n",
        "@C$N@W moves quickly and blocks @c$n's@W eraser cannon!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your eraser cannon, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W eraser cannon, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W eraser cannon, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your eraser cannon misses, flying through the air harmlessly!@n",
        "@C$n@W fires a eraser cannon at you, but misses!@n ",
        "@c$n@W fires a eraser cannon at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your eraser cannon misses, flying through the air harmlessly!@n",
        "@C$n@W fires a eraser cannon at you, but misses!@n",
        "@c$n@W fires a eraser cannon at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou face @c$N@W quickly and open your mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in "
                "your throat, growing brighter as it rises up and out your mouth. Suddenly a powerful Eraser Cannon "
                "erupts and slams into @c$N@W's body!@n",
                "@C$n @Wfaces you quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s "
                "throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts "
                "and slams into your body!@n",
                "@C$n @Wfaces @c$N@W quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in "
                "$s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts "
                "and slams into @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou face @c$N@W quickly and open your mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in "
                "your throat, growing brighter as it rises up and out your mouth. Suddenly a powerful Eraser Cannon "
                "erupts and slams into @c$N@W's face!@n",
                "@C$n @Wfaces you quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s "
                "throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts "
                "and slams into your face!@n",
                "@C$n @Wfaces @c$N@W quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in "
                "$s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts "
                "and slams into @c$N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou face @c$N@W quickly and open your mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in "
                "your throat, growing brighter as it rises up and out your mouth. Suddenly a powerful Eraser Cannon "
                "erupts and slams into @c$N@W's face!@n",
                "@C$n @Wfaces you quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s "
                "throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts "
                "and slams into your face!@n",
                "@C$n @Wfaces @c$N@W quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in "
                "$s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts "
                "and slams into @c$N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou face @c$N@W quickly and open your mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in "
                "your throat, growing brighter as it rises up and out your mouth. Suddenly a powerful Eraser Cannon "
                "erupts and slams into @c$N@W's arm!@n",
                "@C$n @Wfaces you quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s "
                "throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts "
                "and slams into your arm!@n",
                "@C$n @Wfaces @c$N@W quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in "
                "$s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts "
                "and slams into @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou face @c$N@W quickly and open your mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in "
                "your throat, growing brighter as it rises up and out your mouth. Suddenly a powerful Eraser Cannon "
                "erupts and slams into @c$N@W's leg!@n",
                "@C$n @Wfaces you quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s "
                "throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts "
                "and slams into your leg!@n",
                "@C$n @Wfaces @c$N@W quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in "
                "$s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts "
                "and slams into @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a eraser cannon at $p@W!@n", "@C$n@W fires a eraser cannon at $p@W!@n"),
)

BIG_BANG = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your Big Bang!@n",
        "@WYou move quickly and block @C$n's@W Big Bang!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Big Bang!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your Big Bang, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Big Bang, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Big Bang, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Big Bang misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Big Bang at you, but misses!@n ",
        "@c$n@W fires a Big Bang at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Big Bang misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Big Bang at you, but misses!@n",
        "@c$n@W fires a Big Bang at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there "
                "rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's body, and explodes leaving behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into YOUR body, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's body, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there "
                "rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's head, and explodes leaving behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into YOUR head, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's head, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there "
                "rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's head, and explodes leaving behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into YOUR head, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's head, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there "
                "rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's gut, and explodes leaving behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into YOUR gut, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's gut, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there "
                "rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's arm, and explodes leaving behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into YOUR arm, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's arm, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there "
                "rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's leg, and explodes leaving behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into YOUR leg, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there "
                "rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack "
                "crosses the distance rapidly, slams into @c$N@W's leg, and explodes leading behind a mushroom cloud "
                "shortly after!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a Big Bang at $p@W!@n", "@C$n@W fires a Big Bang at $p@W!@n"),
)

BALEFIRE = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks every kiball of your scatter shot!@n",
        "@WYou move quickly and block every kiball of @C$n's@W scatter shot!@n",
        "@C$N@W moves quickly and blocks every kiball of @c$n's@W scatter shot!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your balefire, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W balefire, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W balefire, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but all the kiballs of your scatter shot miss, flying through the air harmlessly!@n",
        "@C$n@W fires scatter shot kiballs at you, but they miss!@n ",
        "@c$n@W fires scatter shot kiballs at @C$N@W, but somehow they miss!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but all of your balefire misses, flying through the air harmlessly!@n",
        "@C$n@W fires balefire at you, but they miss!@n ",
        "@c$n@W fires balefire at @C$N@W, but somehow they miss!@n ",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou open yourself to the source and begin tracing weaves, the most complex combination, with just "
                "the right amounts of each! Your innate talent finishes the final weave and a giant bar of "
                "@WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from your hands! Your @WB@Ra@Yl@Wef@Yi@Rr@We@W crosses the "
                "distance quickly and slams into @C$N@W's body!@n",
                "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when "
                "suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and "
                "slamming into YOUR body!@n",
                "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when "
                "suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and "
                "slamming into @C$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou open yourself to the source and begin tracing weaves, the most complex combination, with just "
                "the right amounts of each! Your innate talent finishes the final weave and a giant bar of "
                "@WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from your hands! Your @WB@Ra@Yl@Wef@Yi@Rr@We@W crosses the "
                "distance quickly and slams into @C$N@W's head!@n",
                "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when "
                "suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and "
                "slamming into YOUR head!@n",
                "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when "
                "suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and "
                "slamming into @C$N@W's head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou open yourself to the source and begin tracing weaves, the most complex combination, with just "
                "the right amounts of each! Your innate talent finishes the final weave and a giant bar of "
                "@WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from your hands! Your @WB@Ra@Yl@Wef@Yi@Rr@We@W crosses the "
                "distance quickly and slams into @C$N@W's gut!@n",
                "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when "
                "suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and "
                "slamming into YOUR gut!@n",
                "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when "
                "suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and "
                "slamming into @C$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou open yourself to the source and begin tracing weaves, the most complex combination, with just "
                "the right amounts of each! Your innate talent finishes the final weave and a giant bar of "
                "@WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from your hands! Your @WB@Ra@Yl@Wef@Yi@Rr@We@W crosses the "
                "distance quickly and slams into @C$N@W's arm!@n",
                "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when "
                "suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and "
                "slamming into YOUR arm!@n",
                "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when "
                "suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and "
                "slamming into @C$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou open yourself to the source and begin tracing weaves, the most complex combination, with just "
                "the right amounts of each! Your innate talent finishes the final weave and a giant bar of "
                "@WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from your hands! Your @WB@Ra@Yl@Wef@Yi@Rr@We@W crosses the "
                "distance quickly and slams into @C$N@W's leg!@n",
                "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when "
                "suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and "
                "slamming into YOUR leg!@n",
                "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when "
                "suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and "
                "slamming into @C$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire balefire at $p@W!@n", "@C$n@W fires balefire at $p@W!@n"),
)

HELL_FLASH = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your Hell Flash!@n",
        "@WYou move quickly and block @C$n's@W Hell Flash!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Hell Flash!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your Hell Flash, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Hell Flash, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Hell Flash, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Hell Flash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Hell Flash at you, but misses!@n ",
        "@c$n@W fires a Hell Flash at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Hell Flash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Hell Flash at you, but misses!@n",
        "@c$n@W fires a Hell Flash at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou stick one of your hands in each of your armpits and by twisting you remove them. Then you aim "
                "your exposed wrist cannons at @c$N@W as your charged energy begins to be channeled into the cannons. "
                "Shouting '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' two large blasts of energy explode from the cannons and "
                "slam into @c$N@W's body!@n",
                "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s "
                "exposed wrist cannons at YOU as $s charged energy begins to be channeled into the cannons. @C$n@W "
                "shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and "
                "slam into YOUR body!@n",
                "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s "
                "exposed wrist cannons at @c$N@W as $s charged energy begins to be channeled into the cannons. @C$n@W "
                "shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and "
                "slam into @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou stick one of your hands in each of your armpits and by twisting you remove them. Then you aim "
                "your exposed wrist cannons at @c$N@W as your charged energy begins to be channeled into the cannons. "
                "Shouting '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' two large blasts of energy explode from the cannons and "
                "slam into @c$N@W's head!@n",
                "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s "
                "exposed wrist cannons at YOU as $s charged energy begins to be channeled into the cannons. @C$n@W "
                "shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and "
                "slam into YOUR head!@n",
                "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s "
                "exposed wrist cannons at @c$N@W as $s charged energy begins to be channeled into the cannons. @C$n@W "
                "shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and "
                "slam into @c$N@W's head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou stick one of your hands in each of your armpits and by twisting you remove them. Then you aim "
                "your exposed wrist cannons at @c$N@W as your charged energy begins to be channeled into the cannons. "
                "Shouting '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' two large blasts of energy explode from the cannons and "
                "slam into @c$N@W's gut!@n",
                "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s "
                "exposed wrist cannons at YOU as $s charged energy begins to be channeled into the cannons. @C$n@W "
                "shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and "
                "slam into YOUR gut!@n",
                "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s "
                "exposed wrist cannons at @c$N@W as $s charged energy begins to be channeled into the cannons. @C$n@W "
                "shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and "
                "slam into @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou stick one of your hands in each of your armpits and by twisting you remove them. Then you aim "
                "your exposed wrist cannons at @c$N@W as your charged energy begins to be channeled into the cannons. "
                "Shouting '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' two large blasts of energy explode from the cannons and "
                "slam into @c$N@W's arm!@n",
                "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s "
                "exposed wrist cannons at YOU as $s charged energy begins to be channeled into the cannons. @C$n@W "
                "shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and "
                "slam into YOUR arm!@n",
                "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s "
                "exposed wrist cannons at @c$N@W as $s charged energy begins to be channeled into the cannons. @C$n@W "
                "shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and "
                "slam into @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou stick one of your hands in each of your armpits and by twisting you remove them. Then you aim "
                "your exposed wrist cannons at @c$N@W as your charged energy begins to be channeled into the cannons. "
                "Shouting '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' two large blasts of energy explode from the cannons and "
                "slam into @c$N@W's leg!@n",
                "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s "
                "exposed wrist cannons at YOU as $s charged energy begins to be channeled into the cannons. @C$n@W "
                "shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and "
                "slam into YOUR leg!@n",
                "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s "
                "exposed wrist cannons at @c$N@W as $s charged energy begins to be channeled into the cannons. @C$n@W "
                "shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and "
                "slam into @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a Hell Flash at $p@W!@n", "@C$n@W fires a Hell Flash at $p@W!@n"),
)

SHOGEKIHA = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks shogekiha!@n",
        "@WYou move quickly and block @C$n's@W shogekiha!@n",
        "@C$N@W moves quickly and blocks @c$n's@W shogekiha!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your shogekiha, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W shogekiha, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W shogekiha, letting it slam into the surroundings!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your shogekiha misses, flying through the air harmlessly!@n",
        "@C$n@W aims $s hand and releases a shogekiha at you, but misses!@n ",
        "@c$n@W aims $s hand and releases a shogekiha at @C$N@W, but somehow misses!@n ",
        True,
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your shogekiha misses, flying through the air harmlessly!@n",
        "@C$n@W aims $s hand and releases a shogekiha at you, but misses!@n",
        "@c$n@W aims $s hand and releases a shogekiha at @C$N@W, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly you unleash a large shogekiha that slams into $S chest!@n",
                "@W$n@W aims $s hand at you, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly $e unleashes a large shogekiha that slams into your chest!@n",
                "@W$n@W aims $s hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly $e unleashes a large shogekiha that slams into $N@W's chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou aim your hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly you unleash a large shogekiha that slams into $S face!@n",
                "@W$n@W aims $s hand at you, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly $e unleashes a large shogekiha that slams into your face!@n",
                "@W$n@W aims $s hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly $e unleashes a large shogekiha that slams into $N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly you unleash a large shogekiha that slams into $S gut!@n",
                "@W$n@W aims $s hand at you, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly $e unleashes a large shogekiha that slams into your gut!@n",
                "@W$n@W aims $s hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly $e unleashes a large shogekiha that slams into $N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou aim your hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly you unleash a large shogekiha that slams into $S arm!@n",
                "@W$n@W aims $s hand at you, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly $e unleashes a large shogekiha that slams into your arm!@n",
                "@W$n@W aims $s hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly $e unleashes a large shogekiha that slams into $N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou aim your hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly you unleash a large shogekiha that slams into $S leg!@n",
                "@W$n@W aims $s hand at you, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly $e unleashes a large shogekiha that slams into your leg!@n",
                "@W$n@W aims $s hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. "
                "Suddenly $e unleashes a large shogekiha that slams into $N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a shogekiha at $p@W!@n", "@C$n@W fires a shogekiha at $p@W!@n"),
    at_object_hidden=True,
)

KIBLAST = AttackText(
    parry=ActMessages(
        "@C$N@W deflects your kiblast, sending it flying away!@n",
        "@WYou deflect @C$n's@W kiblast sending it flying away!@n",
        "@C$N@W deflects @c$n's@W kiblast sending it flying away!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks kiblast!@n",
        "@WYou move quickly and block @C$n's@W kiblast!@n",
        "@C$N@W moves quickly and blocks @c$n's@W kiblast!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your kiblast, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W kiblast, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W kiblast, letting it slam into the surroundings!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your kiblast misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow kiblast at you, but misses!@n ",
        "@c$n@W fires a bright yellow kiblast at @C$N@W, but somehow misses!@n ",
        True,
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your kiblast misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow kiblast at you, but misses!@n",
        "@c$n@W fires a bright yellow kiblast at @C$N@W, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large kiblast that slams into $S chest!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large kiblast that slams into your chest!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large kiblast that slams into $N@W's chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large kiblast that slams into $S face!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large kiblast that slams into your face!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large kiblast that slams into $N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large kiblast that slams into $S gut!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large kiblast that slams into your gut!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large kiblast that slams into $N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large kiblast that slams into $S arm!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large kiblast that slams into your arm!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large kiblast that slams into $N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large kiblast that slams into $S leg!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large kiblast that slams into your leg!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large kiblast that slams into $N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a kiblast at $p@W!@n", "@C$n@W fires a kiblast at $p@W!@n"),
    at_object_hidden=True,
)

SUNDER = AttackText(
    dodge=ActMessages(
        "@C$N@W manages to dodge your Sundering Force, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Sundering Force, letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Sundering Force, letting it fly harmlessly by!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Sundering Force misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Sundering Force at you, but misses!@n ",
        "@c$n@W fires a Sundering Force at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Sundering Force misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Sundering Force at you, but misses!@n",
        "@c$n@W fires a Sundering Force at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise both hands and aim the flats of your palms toward @c$N@W. As you concentrate your charged "
                "ki long arcing beams of blue energy shoot out and form a field around $M. With a quick motion you "
                "move your hands in opposite directions and wrench @c$N's@W body with the force of your energy!@n",
                "@C$n@W raises both hands and aims the flats of $s palms toward YOU. As $e concentrates $s charged ki "
                "long arcing beams of blue energy shoot out and form a field around YOU. With a quick motion $e moves "
                "$s hands in opposite directions and wrenches YOUR body with the force of $s energy!@n",
                "@C$n@W raises both hands and aims the flats of $s palms toward @c$N@W. As $e concentrates $s charged "
                "ki long arcing beams of blue energy shoot out and form a field around @c$N@W. With a quick motion "
                "@C$n@W moves $s hands in opposite directions and wrenches @c$N's@W body with the force of $s "
                "energy!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou raise both hands and aim the flats of your palms toward @c$N@W. As you concentrate your charged "
                "ki long arcing beams of blue energy shoot out and form a field around $M. With a quick motion you "
                "move your hands in opposite directions and wrench @c$N's@W head with the force of your energy!@n",
                "@C$n@W raises both hands and aims the flats of $s palms toward YOU. As $e concentrates $s charged ki "
                "long arcing beams of blue energy shoot out and form a field around YOU. With a quick motion $e moves "
                "$s hands in opposite directions and wrenches YOUR head with the force of $s energy!@n",
                "@C$n@W raises both hands and aims the flats of $s palms toward @c$N@W. As $e concentrates $s charged "
                "ki long arcing beams of blue energy shoot out and form a field around @c$N@W. With a quick motion "
                "@C$n@W moves $s hands in opposite directions and wrenches @c$N's@W head with the force of $s "
                "energy!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise both hands and aim the flats of your palms toward @c$N@W. As you concentrate your charged "
                "ki long arcing beams of blue energy shoot out and form a field around $M. With a quick motion you "
                "move your hands in opposite directions and wrench @c$N's@W body with the force of your energy!@n",
                "@C$n@W raises both hands and aims the flats of $s palms toward YOU. As $e concentrates $s charged ki "
                "long arcing beams of blue energy shoot out and form a field around YOU. With a quick motion $e moves "
                "$s hands in opposite directions and wrenches YOUR body with the force of $s energy!@n",
                "@C$n@W raises both hands and aims the flats of $s palms toward @c$N@W. As $e concentrates $s charged "
                "ki long arcing beams of blue energy shoot out and form a field around @c$N@W. With a quick motion "
                "@C$n@W moves $s hands in opposite directions and wrenches @c$N's@W body with the force of $s "
                "energy!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou raise both hands and aim the flats of your palms toward @c$N@W. As you concentrate your charged "
                "ki long arcing beams of blue energy shoot out and form a field around $M. With a quick motion you "
                "move your hands in opposite directions and wrench @c$N's@W arm with the force of your energy!@n",
                "@C$n@W raises both hands and aims the flats of $s palms toward YOU. As $e concentrates $s charged ki "
                "long arcing beams of blue energy shoot out and form a field around YOU. With a quick motion $e moves "
                "$s hands in opposite directions and wrenches YOUR arm with the force of $s energy!@n",
                "@C$n@W raises both hands and aims the flats of $s palms toward @c$N@W. As $e concentrates $s charged "
                "ki long arcing beams of blue energy shoot out and form a field around @c$N@W. With a quick motion "
                "@C$n@W moves $s hands in opposite directions and wrenches @c$N's@W arm with the force of $s energy!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou raise both hands and aim the flats of your palms toward @c$N@W. As you concentrate your charged "
                "ki long arcing beams of blue energy shoot out and form a field around $M. With a quick motion you "
                "move your hands in opposite directions and wrench @c$N's@W leg with the force of your energy!@n",
                "@C$n@W raises both hands and aims the flats of $s palms toward YOU. As $e concentrates $s charged ki "
                "long arcing beams of blue energy shoot out and form a field around YOU. With a quick motion $e moves "
                "$s hands in opposite directions and wrenches YOUR leg with the force of $s energy!@n",
                "@C$n@W raises both hands and aims the flats of $s palms toward @c$N@W. As $e concentrates $s charged "
                "ki long arcing beams of blue energy shoot out and form a field around @c$N@W. With a quick motion "
                "@C$n@W moves $s hands in opposite directions and wrenches @c$N's@W leg with the force of $s energy!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a Sundering Force at $p@W!@n", "@C$n@W fires a Sundering Force at $p@W!@n"),
    at_object_hidden=True,
)

MALICE = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your Malice Breaker!@n",
        "@WYou move quickly and block @C$n's@W Malice Breaker!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Malice Breaker!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your Malice Breaker, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Malice Breaker, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Malice Breaker, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Malice Breaker misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Malice Breaker at you, but misses!@n ",
        "@c$n@W fires a Malice Breaker at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Malice Breaker misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Malice Breaker at you, but misses!@n",
        "@c$n@W fires a Malice Breaker at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou rush forward at @c$N@W, building ki into your arm. As you slam an open palm into $S chest, you "
                "send the charged energy into $S body. A few small explosions seem to hit across $S entire body, "
                "forcing $M to stumble back. Finally, you launch $M into the air, pointing a forefinger at $m like a "
                "pistol, and shout '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the "
                "epicenter of your first strike on @c$N@W's chest!@n",
                "@C$n @Wrushes forward at you, building ki into $s arm. As $e slams an open palm into your chest, $e "
                "sends the charged energy into your body. A few small explosions seem to hit across your entire body, "
                "forcing you to stumble back. Finally, @C$n@W launches you into the air, pointing a forefinger at your "
                "body like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion "
                "erupts at the epicenter of $s first strike on your chest!@n",
                "@C$n@W rushes forward at $N@W, building ki into $s arm. As $e slam an open palm into @c$N's@W chest, "
                "$e sends the charged energy into $S body. A few small explosions seem to hit across @c$N's@W entire "
                "body, forcing $M to stumble back. Finally, @C$n@W launches $M into the air, pointing a forefinger at "
                "$m like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts "
                "at the epicenter of $s first strike on @c$N@W's chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou rush forward at @c$N@W, building ki into your arm. As you slam an open palm into $S head, you "
                "send the charged energy into $S body. A few small explosions seem to hit across $S entire body, "
                "forcing $M to stumble back. Finally, you launch $M into the air, pointing a forefinger at $m like a "
                "pistol, and shout '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the "
                "epicenter of your first strike on @c$N@W's head!@n",
                "@C$n @Wrushes forward at you, building ki into $s arm. As $e slams an open palm into your head, $e "
                "sends the charged energy into your body. A few small explosions seem to hit across your entire body, "
                "forcing you to stumble back. Finally, @C$n@W launches you into the air, pointing a forefinger at your "
                "body like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion "
                "erupts at the epicenter of $s first strike on your head!@n",
                "@C$n@W rushes forward at $N@W, building ki into $s arm. As $e slam an open palm into @c$N's@W head, "
                "$e sends the charged energy into $S body. A few small explosions seem to hit across @c$N's@W entire "
                "body, forcing $M to stumble back. Finally, @C$n@W launches $M into the air, pointing a forefinger at "
                "$m like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts "
                "at the epicenter of $s first strike on @c$N@W's head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou rush forward at @c$N@W, building ki into your arm. As you slam an open palm into $S gut, you "
                "send the charged energy into $S body. A few small explosions seem to hit across $S entire body, "
                "forcing $M to stumble back. Finally, you launch $M into the air, pointing a forefinger at $m like a "
                "pistol, and shout '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the "
                "epicenter of your first strike on @c$N@W's gut!@n",
                "@C$n @Wrushes forward at you, building ki into $s arm. As $e slams an open palm into your gut, $e "
                "sends the charged energy into your body. A few small explosions seem to hit across your entire body, "
                "forcing you to stumble back. Finally, @C$n@W launches you into the air, pointing a forefinger at your "
                "body like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion "
                "erupts at the epicenter of $s first strike on your gut!@n",
                "@C$n@W rushes forward at $N@W, building ki into $s arm. As $e slam an open palm into @c$N's@W gut, $e "
                "sends the charged energy into $S body. A few small explosions seem to hit across @c$N's@W entire "
                "body, forcing $M to stumble back. Finally, @C$n@W launches $M into the air, pointing a forefinger at "
                "$m like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts "
                "at the epicenter of $s first strike on @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou rush forward at @c$N@W, building ki into your arm. As you slam an open palm into $S arm, you "
                "send the charged energy into $S body. A few small explosions seem to hit across $S entire body, "
                "forcing $M to stumble back. Finally, you launch $M into the air, pointing a forefinger at $m like a "
                "pistol, and shout '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the "
                "epicenter of your first strike on @c$N@W's arm!@n",
                "@C$n @Wrushes forward at you, building ki into $s arm. As $e slams an open palm into your arm, $e "
                "sends the charged energy into your body. A few small explosions seem to hit across your entire body, "
                "forcing you to stumble back. Finally, @C$n@W launches you into the air, pointing a forefinger at your "
                "body like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion "
                "erupts at the epicenter of $s first strike on your arm!@n",
                "@C$n@W rushes forward at $N@W, building ki into $s arm. As $e slam an open palm into @c$N's@W arm, $e "
                "sends the charged energy into $S body. A few small explosions seem to hit across @c$N's@W entire "
                "body, forcing $M to stumble back. Finally, @C$n@W launches $M into the air, pointing a forefinger at "
                "$m like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts "
                "at the epicenter of $s first strike on @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou rush forward at @c$N@W, building ki into your arm. As you slam an open palm into $S leg, you "
                "send the charged energy into $S body. A few small explosions seem to hit across $S entire body, "
                "forcing $M to stumble back. Finally, you launch $M into the air, pointing a forefinger at $m like a "
                "pistol, and shout '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the "
                "epicenter of your first strike on @c$N@W's leg!@n",
                "@C$n @Wrushes forward at you, building ki into $s arm. As $e slams an open palm into your leg, $e "
                "sends the charged energy into your body. A few small explosions seem to hit across your entire body, "
                "forcing you to stumble back. Finally, @C$n@W launches you into the air, pointing a forefinger at your "
                "body like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion "
                "erupts at the epicenter of $s first strike on your leg!@n",
                "@C$n@W rushes forward at $N@W, building ki into $s arm. As $e slam an open palm into @c$N's@W leg, $e "
                "sends the charged energy into $S body. A few small explosions seem to hit across @c$N's@W entire "
                "body, forcing $M to stumble back. Finally, @C$n@W launches $M into the air, pointing a forefinger at "
                "$m like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts "
                "at the epicenter of $s first strike on @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a Malice Breaker at $p@W!@n", "@C$n@W fires a Malice Breaker at $p@W!@n"),
)

HELL_SPIRAL = AttackText(
    dodge=ActMessages(
        "@C$N@W manages to dodge your Hell Spiral, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Hell Spiral, letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Hell Spiral, letting it fly harmlessly by!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Hell Spiral misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Hell Spiral at you, but misses!@n ",
        "@c$n@W fires a Hell Spiral at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Hell Spiral misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Hell Spiral at you, but misses!@n",
        "@c$n@W fires a Hell Spiral at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou hold out your hand, palm upward, while looking toward @C$N@W and grinning as @Rred@W energy "
                "begins to pool in the center of your palm. As the large orb of energy swells to about three feet in "
                "diameter you move your hand away! You quickly punch the ball of energy and send it flying into "
                "@C$N's@W chest where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                "@C$n @Wholds out $s hand, palm upward, while looking toward YOU and grinning as @Rred@W energy begins "
                "to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter "
                "$e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into YOUR chest "
                "where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                "@C$n @Wholds out $s hand, palm upward, while looking toward @c$N@W and grinning as @Rred@W energy "
                "begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in "
                "diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into "
                "@c$N's@W chest where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou hold out your hand, palm upward, while looking toward @C$N@W and grinning as @Rred@W energy "
                "begins to pool in the center of your palm. As the large orb of energy swells to about three feet in "
                "diameter you move your hand away! You quickly punch the ball of energy and send it flying into "
                "@C$N's@W head where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                "@C$n @Wholds out $s hand, palm upward, while looking toward YOU and grinning as @Rred@W energy begins "
                "to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter "
                "$e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into YOUR head "
                "where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                "@C$n @Wholds out $s hand, palm upward, while looking toward @c$N@W and grinning as @Rred@W energy "
                "begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in "
                "diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into "
                "@c$N's@W head where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou hold out your hand, palm upward, while looking toward @C$N@W and grinning as @Rred@W energy "
                "begins to pool in the center of your palm. As the large orb of energy swells to about three feet in "
                "diameter you move your hand away! You quickly punch the ball of energy and send it flying into "
                "@C$N's@W body where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                "@C$n @Wholds out $s hand, palm upward, while looking toward YOU and grinning as @Rred@W energy begins "
                "to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter "
                "$e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into YOUR body "
                "where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                "@C$n @Wholds out $s hand, palm upward, while looking toward @c$N@W and grinning as @Rred@W energy "
                "begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in "
                "diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into "
                "@c$N's@W body where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou hold out your hand, palm upward, while looking toward @C$N@W and grinning as @Rred@W energy "
                "begins to pool in the center of your palm. As the large orb of energy swells to about three feet in "
                "diameter you move your hand away! You quickly punch the ball of energy and send it flying into "
                "@C$N's@W arm where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                "@C$n @Wholds out $s hand, palm upward, while looking toward YOU and grinning as @Rred@W energy begins "
                "to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter "
                "$e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into YOUR arm "
                "where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                "@C$n @Wholds out $s hand, palm upward, while looking toward @c$N@W and grinning as @Rred@W energy "
                "begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in "
                "diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into "
                "@c$N's@W arm where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou hold out your hand, palm upward, while looking toward @C$N@W and grinning as @Rred@W energy "
                "begins to pool in the center of your palm. As the large orb of energy swells to about three feet in "
                "diameter you move your hand away! You quickly punch the ball of energy and send it flying into "
                "@C$N's@W leg where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                "@C$n @Wholds out $s hand, palm upward, while looking toward YOU and grinning as @Rred@W energy begins "
                "to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter "
                "$e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into YOUR leg "
                "where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                "@C$n @Wholds out $s hand, palm upward, while looking toward @c$N@W and grinning as @Rred@W energy "
                "begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in "
                "diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into "
                "@c$N's@W leg where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire Hell Spiral at $p@W!@n", "@C$n@W fires Hell Spiral at $p@W!@n"),
)

STAR_BREAKER = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your Star Breaker!@n",
        "@WYou move quickly and block @C$n's@W Star Breaker!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Star Breaker!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your Star Breaker, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Star Breaker, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Star Breaker, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Star Breaker misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Star Breaker at you, but misses!@n ",
        "@c$n@W fires a Star Breaker at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Star Breaker misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Star Breaker at you, but misses!@n",
        "@c$n@W fires a Star Breaker at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise your right hand above your head with it slightly cupped. Dark @rred@W energy from the "
                "Eldritch Star begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs "
                "of electricity formed by your ki flows up your left arm as you raise it. You slam both of your hands "
                "together, combining the energy, and then toss your @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It "
                "engulfs $S chest!@n",
                "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool "
                "there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s "
                "ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the "
                "energy, and then toss a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at YOU! It engulfs your chest!@n",
                "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool "
                "there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s "
                "ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the "
                "energy, and then tosses a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou raise your right hand above your head with it slightly cupped. Dark @rred@W energy from the "
                "Eldritch Star begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs "
                "of electricity formed by your ki flows up your left arm as you raise it. You slam both of your hands "
                "together, combining the energy, and then toss your @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It "
                "engulfs $S head!@n",
                "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool "
                "there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s "
                "ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the "
                "energy, and then toss a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at YOU! It engulfs your head!@n",
                "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool "
                "there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s "
                "ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the "
                "energy, and then tosses a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise your right hand above your head with it slightly cupped. Dark @rred@W energy from the "
                "Eldritch Star begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs "
                "of electricity formed by your ki flows up your left arm as you raise it. You slam both of your hands "
                "together, combining the energy, and then toss your @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It "
                "engulfs $S body!@n",
                "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool "
                "there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s "
                "ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the "
                "energy, and then toss a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at YOU! It engulfs your body!@n",
                "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool "
                "there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s "
                "ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the "
                "energy, and then tosses a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou raise your right hand above your head with it slightly cupped. Dark @rred@W energy from the "
                "Eldritch Star begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs "
                "of electricity formed by your ki flows up your left arm as you raise it. You slam both of your hands "
                "together, combining the energy, and then toss your @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It "
                "engulfs $S arm!@n",
                "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool "
                "there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s "
                "ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the "
                "energy, and then toss a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at YOU! It engulfs your arm!@n",
                "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool "
                "there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s "
                "ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the "
                "energy, and then tosses a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou raise your right hand above your head with it slightly cupped. Dark @rred@W energy from the "
                "Eldritch Star begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs "
                "of electricity formed by your ki flows up your left arm as you raise it. You slam both of your hands "
                "together, combining the energy, and then toss your @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It "
                "engulfs $S leg!@n",
                "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool "
                "there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s "
                "ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the "
                "energy, and then toss a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at YOU! It engulfs your leg!@n",
                "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool "
                "there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s "
                "ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the "
                "energy, and then tosses a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire Star Breaker at $p@W!@n", "@C$n@W fires Star Breaker at $p@W!@n"),
)

SHOGEKIHA_DISSIPATES = ActMessages(
    "@CYour skillful shogekiha dissipated some of @c$N's@C charged ki!@n",
    "@C$n@C's skillful shogekiha dissipated some of YOUR charged ki!@n",
    "@C$n@C's skillful shogekiha dissipated some of @c$N's@C charged ki!",
    True,
)

SHOGEKIHA_SHATTERS = (
    "@WYou leap at $p@W with your arms spread out to your sides. As you are about to make contact with $p@W you scream "
    "and shatter the attack with your ki!@n",
    "@C$n@W leaps out at $p@W with $s arms spread out to $s sides. As $e is about to make contact with $p@W $e screams "
    "and shatters the attack with $s ki!@n",
)

SHOGEKIHA_WEAKENS = (
    "@WYou leap at $p@W with your arms spread out to your sides. As you are about to make contact with $p@W you scream "
    "and weaken the attack with your ki before taking the rest of the attack in the chest!@n",
    "@C$n@W leaps out at $p@W with $s arms spread out to $s sides. As $e is about to make contact with $p@W $e screams "
    "and weakens the attack with $s ki before taking the rest of the attack in the chest!@n",
)
