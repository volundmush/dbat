"""The texts of special beams."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText, Landing
from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

HONOO = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your honoo!@n",
        "@WYou move quickly and block @C$n's@W honoo!@n",
        "@C$N@W moves quickly and blocks @c$n's@W honoo!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your honoo, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W honoo, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W honoo, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your honoo misses, flying through the air harmlessly!@n",
        "@C$n@W fires a honoo at you, but misses!@n ",
        "@c$n@W fires a honoo at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your honoo misses, flying through the air harmlessly!@n",
        "@C$n@W fires a honoo at you, but misses!@n",
        "@c$n@W fires a honoo at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged ki and bring it up into your throat while mixing it with the air in your "
                "lungs. You grin evilly at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from your "
                "lips! @c$N@W's body is engulfed!@n",
                "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s "
                "lungs. $e grins evilly at you before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! "
                "YOUR body is engulfed!@n",
                "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s "
                "lungs. $e grins evilly at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s "
                "lips! @c$N@W's body is engulfed!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou gather your charged ki and bring it up into your throat while mixing it with the air in your "
                "lungs. You grin evilly at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from your "
                "lips! @c$N@W's face is engulfed!@n",
                "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s "
                "lungs. $e grins evilly at you before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! "
                "YOUR face is engulfed!@n",
                "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s "
                "lungs. $e grins evilly at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s "
                "lips! @c$N@W's face is engulfed!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged ki and bring it up into your throat while mixing it with the air in your "
                "lungs. You grin evilly at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from your "
                "lips! @c$N@W's gut is engulfed!@n",
                "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s "
                "lungs. $e grins evilly at you before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! "
                "YOUR gut is engulfed!@n",
                "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s "
                "lungs. $e grins evilly at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s "
                "lips! @c$N@W's gut is engulfed!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou gather your charged ki and bring it up into your throat while mixing it with the air in your "
                "lungs. You grin evilly at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from your "
                "lips! @c$N@W's arm is engulfed!@n",
                "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s "
                "lungs. $e grins evilly at you before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! "
                "YOUR arm is engulfed!@n",
                "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s "
                "lungs. $e grins evilly at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s "
                "lips! @c$N@W's arm is engulfed!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou gather your charged ki and bring it up into your throat while mixing it with the air in your "
                "lungs. You grin evilly at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from your "
                "lips! @c$N@W's leg is engulfed!@n",
                "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s "
                "lungs. $e grins evilly at you before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s lips! "
                "YOUR leg is engulfed!@n",
                "@C$n@W gathers $s charged ki and brings it up into $s throat while mixing it with the air in $s "
                "lungs. $e grins evilly at @c$N@W before unleashing a massive jet of @rf@Rl@Ya@rm@Re@Ys@W from $s "
                "lips! @c$N@W's leg is engulfed!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a honoo at $p@W!@n", "@C$n@W fires a honoo at $p@W!@n"),
)

PSYCHIC_BLAST = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your psychic blast!@n",
        "@WYou move quickly and block @C$n's@W psychic blast!@n",
        "@C$N@W moves quickly and blocks @c$n's@W psychic blast!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your psychic blast, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W psychic blast, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W psychic blast, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your psychic blast misses, flying through the air harmlessly!@n",
        "@C$n@W fires a psychic blast at you, but misses!@n ",
        "@c$n@W fires a psychic blast at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your psychic blast misses, flying through the air harmlessly!@n",
        "@C$n@W fires a psychic blast at you, but misses!@n",
        "@c$n@W fires a psychic blast at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged ki into your brain as a flash of @bb@Bl@wue@W light shoots from your "
                "forehead and slams into @c$N@W's body! $E screams for a moment as terrifying images sear through $S "
                "mind!@n",
                "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead "
                "and slams into YOUR body! You scream for a moment as terrifying images sear through your mind!@n",
                "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead "
                "and slams into @c$N@W's body! $E screams for a moment as terrifying images sear through $S mind!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou gather your charged ki into your brain as a flash of @bb@Bl@wue@W light shoots from your "
                "forehead and slams into @c$N@W's head! $E screams for a moment as terrifying images sear through $S "
                "mind!@n",
                "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead "
                "and slams into YOUR head! You scream for a moment as terrifying images sear through your mind!@n",
                "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead "
                "and slams into @c$N@W's head! $E screams for a moment as terrifying images sear through $S mind!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged ki into your brain as a flash of @bb@Bl@wue@W light shoots from your "
                "forehead and slams into @c$N@W's gut! $E screams for a moment as terrifying images sear through $S "
                "mind!@n",
                "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead "
                "and slams into YOUR gut! You scream for a moment as terrifying images sear through your mind!@n",
                "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead "
                "and slams into @c$N@W's gut! $E screams for a moment as terrifying images sear through $S mind!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou gather your charged ki into your brain as a flash of @bb@Bl@wue@W light shoots from your "
                "forehead and slams into @c$N@W's arm! $E screams for a moment as terrifying images sear through $S "
                "mind!@n",
                "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead "
                "and slams into YOUR arm! You scream for a moment as terrifying images sear through your mind!@n",
                "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead "
                "and slams into @c$N@W's arm! $E screams for a moment as terrifying images sear through $S mind!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou gather your charged ki into your brain as a flash of @bb@Bl@wue@W light shoots from your "
                "forehead and slams into @c$N@W's leg! $E screams for a moment as terrifying images sear through $S "
                "mind!@n",
                "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead "
                "and slams into YOUR leg! You scream for a moment as terrifying images sear through your mind!@n",
                "@C$n@W gathers $s charged ki into $s brain as a flash of @bb@Bl@wue@W light shoots from $s forehead "
                "and slams into @c$N@W's leg! $E screams for a moment as terrifying images sear through $S mind!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a psychic blast at $p@W!@n", "@C$n@W fires a psychic blast at $p@W!@n"),
)

SPECIAL_BEAM_CANNON = AttackText(
    dodge=ActMessages(
        "@C$N@W manages to dodge your special beam cannon, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W special beam cannon, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W special beam cannon, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your special beam cannon misses, flying through the air harmlessly!@n",
        "@C$n@W fires a special beam cannon at you, but misses!@n ",
        "@c$n@W fires a special beam cannon at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your special beam cannon misses, flying through the air harmlessly!@n",
        "@C$n@W fires a special beam cannon at you, but misses!@n",
        "@c$n@W fires a special beam cannon at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou place your index and middle fingers against your forehead and pool your charged ki there. "
                "Sparks and light surround your fingertips as the technique becomes ready. You point your fingers at "
                "@c$N@W and yell '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy "
                "fires from your fingers and slams into $S body!@n",
                "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks "
                "and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at YOU and "
                "yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires "
                "from the fingers and slams into YOUR body!@n",
                "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks "
                "and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at @c$N@W "
                "and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires "
                "from the fingers and slams into @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou place your index and middle fingers against your forehead and pool your charged ki there. "
                "Sparks and light surround your fingertips as the technique becomes ready. You point your fingers at "
                "@c$N@W and yell '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy "
                "fires from your fingers and slams into $S head!@n",
                "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks "
                "and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at YOU and "
                "yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires "
                "from the fingers and slams into YOUR head!@n",
                "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks "
                "and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at @c$N@W "
                "and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires "
                "from the fingers and slams into @c$N@W's head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou place your index and middle fingers against your forehead and pool your charged ki there. "
                "Sparks and light surround your fingertips as the technique becomes ready. You point your fingers at "
                "@c$N@W and yell '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy "
                "fires from your fingers and slams into $S gut!@n",
                "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks "
                "and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at YOU and "
                "yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires "
                "from the fingers and slams into YOUR gut!@n",
                "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks "
                "and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at @c$N@W "
                "and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires "
                "from the fingers and slams into @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou place your index and middle fingers against your forehead and pool your charged ki there. "
                "Sparks and light surround your fingertips as the technique becomes ready. You point your fingers at "
                "@c$N@W and yell '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy "
                "fires from your fingers and slams into $S arm!@n",
                "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks "
                "and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at YOU and "
                "yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires "
                "from the fingers and slams into YOUR arm!@n",
                "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks "
                "and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at @c$N@W "
                "and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires "
                "from the fingers and slams into @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou place your index and middle fingers against your forehead and pool your charged ki there. "
                "Sparks and light surround your fingertips as the technique becomes ready. You point your fingers at "
                "@c$N@W and yell '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy "
                "fires from your fingers and slams into $S leg!@n",
                "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks "
                "and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at YOU and "
                "yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires "
                "from the fingers and slams into YOUR leg!@n",
                "@C$n@W places $s index and middle fingers against $s forehead and pools $s charged ki there. Sparks "
                "and light surround the fingertips as the technique becomes ready. @C$n@W points $s fingers at @c$N@W "
                "and yells '@YS@yp@De@Yc@yi@Da@Yl @yB@De@Ya@ym @DC@Ya@yn@Dn@Yo@yn@W!' A spiraling beam of energy fires "
                "from the fingers and slams into @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a special beam cannon at $p@W!@n", "@C$n@W fires a special beam cannon at $p@W!@n"),
)

KOUSENGAN = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your kousengan!@n",
        "@WYou move quickly and block @C$n's@W kousengan!@n",
        "@C$N@W moves quickly and blocks @c$n's@W kousengan!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your kousengan, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W kousengan, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W kousengan, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your kousengan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kousengan at you, but misses!@n ",
        "@c$n@W fires a kousengan at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your kousengan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kousengan at you, but misses!@n",
        "@c$n@W fires a kousengan at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou look at @c$N@W and grin. Then bright @Mpink@W lasers shoot from your eyes and slam into $S "
                "chest!@n",
                "@C$n@W looks at YOU and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into YOUR "
                "chest!@n",
                "@C$n@W looks at @c$N@W and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into "
                "@c$N@W's chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou look at @c$N@W and grin. Then bright @Mpink@W lasers shoot from your eyes and slam into $S "
                "face!@n",
                "@C$n@W looks at YOU and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into YOUR "
                "face!@n",
                "@C$n@W looks at @c$N@W and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into "
                "@c$N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou look at @c$N@W and grin. Then bright @Mpink@W lasers shoot from your eyes and slam into $S "
                "gut!@n",
                "@C$n@W looks at YOU and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into YOUR "
                "gut!@n",
                "@C$n@W looks at @c$N@W and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into "
                "@c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou look at @c$N@W and grin. Then bright @Mpink@W lasers shoot from your eyes and slam into $S "
                "arm!@n",
                "@C$n@W looks at YOU and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into YOUR "
                "arm!@n",
                "@C$n@W looks at @c$N@W and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into "
                "@c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou look at @c$N@W and grin. Then bright @Mpink@W lasers shoot from your eyes and slam into $S "
                "leg!@n",
                "@C$n@W looks at YOU and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into YOUR "
                "leg!@n",
                "@C$n@W looks at @c$N@W and grins. Then bright @Mpink@W lasers shoot from $s eyes and slam into "
                "@c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a kousengan at $p@W!@n", "@C$n@W fires a kousengan at $p@W!@n"),
)

DEATHBEAM = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your deathbeam!@n",
        "@WYou move quickly and block @C$n's@W deathbeam!@n",
        "@C$N@W moves quickly and blocks @c$n's@W deathbeam!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your deathbeam, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W deathbeam, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W deathbeam, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your deathbeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a deathbeam at you, but misses!@n ",
        "@c$n@W fires a deathbeam at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your deathbeam misses, flying through the air harmlessly!@n",
        "@C$n@W fires a deathbeam at you, but misses!@n",
        "@c$n@W fires a deathbeam at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou move swiftly, drawing your charged ki to your index finger, and point at @c$N@W! You fire a "
                "@Rred@W Deathbeam from your finger which slams into $S body and explodes!@n",
                "@C$n@W moves swiftly, drawing charged ki to $s index finger, and point at you@W! $e fires a @Rred@W "
                "Deathbeam from $s finger which slams into your body and explodes!@n",
                "@C$n@W moves swiftly, drawing charged ki to $s index finger, and point at @c$N@W! $e fires a @Rred@W "
                "Deathbeam from $s finger which slams into @c$N@W's body and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou move swiftly, drawing your charged ki to your index finger, and point at @c$N@W! You fire a "
                "@Rred@W Deathbeam from your finger which slams into $S face and explodes!@n",
                "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at you@W! $e fires a @Rred@W "
                "Deathbeam from $s finger which slams into your face and explodes!@n",
                "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at @c$N@W! $e fires a @Rred@W "
                "Deathbeam from $s finger which slams into @c$N@W's face and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou move swiftly, drawing your charged ki to your index finger, and point at @c$N@W! You fire a "
                "@Rred@W Deathbeam from your finger which slams into $S gut and explodes!@n",
                "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at you@W! $e fires a @Rred@W "
                "Deathbeam from $s finger which slams into your gut and explodes!@n",
                "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at @c$N@W! $e fires a @Rred@W "
                "Deathbeam from $s finger which slams into @c$N@W's gut and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou move swiftly, drawing your charged ki to your index finger, and point at @c$N@W! You fire a "
                "@Rred@W Deathbeam from your finger which slams into $S arm and explodes!@n",
                "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at you@W! $e fires a @Rred@W "
                "Deathbeam from $s finger which slams into your arm and explodes!@n",
                "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at @c$N@W! $e fires a @Rred@W "
                "Deathbeam from $s finger which slams into @c$N@W's arm and explodes!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou move swiftly, drawing your charged ki to your index finger, and point at @c$N@W! You fire a "
                "@Rred@W Deathbeam from your finger which slams into $S leg and explodes!@n",
                "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at you@W! $e fires a @Rred@W "
                "Deathbeam from $s finger which slams into your leg and explodes!@n",
                "@C$n@W moves swiftly, drawing charged ki to $s index finger, and points at @c$N@W! $e fires a @Rred@W "
                "Deathbeam from $s finger which slams into @c$N@W's leg and explodes!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a deathbeam at $p@W!@n", "@C$n@W fires a deathbeam at $p@W!@n"),
)

SEISHOU = AttackText(
    dodge=ActMessages(
        "@C$N@W manages to dodge your Seishou Enko, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Seishou Enko, letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Seishou Enko, letting it fly harmlessly by!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Seishou Enko misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Seishou Enko at you, but misses!@n ",
        "@c$n@W fires a Seishou Enko at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Seishou Enko misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Seishou Enko at you, but misses!@n",
        "@c$n@W fires a Seishou Enko at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your mouth at @C$N@W and focus your charged ki. In an instant you fire a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S body with searing "
                "heat!@n",
                "@C$n @Waims $s mouth at YOU and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at YOU! Almost instantly it blasts into YOUR body with searing "
                "heat!@n",
                "@C$n @Waims $s mouth at @c$N@W and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S body with searing "
                "heat!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou aim your mouth at @C$N@W and focus your charged ki. In an instant you fire a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S head with searing "
                "heat!@n",
                "@C$n @Waims $s mouth at YOU and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at YOU! Almost instantly it blasts into YOUR head with searing "
                "heat!@n",
                "@C$n @Waims $s mouth at @c$N@W and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S head with searing "
                "heat!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your mouth at @C$N@W and focus your charged ki. In an instant you fire a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S gut with searing heat!@n",
                "@C$n @Waims $s mouth at YOU and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at YOU! Almost instantly it blasts into YOUR gut with searing "
                "heat!@n",
                "@C$n @Waims $s mouth at @c$N@W and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S gut with searing heat!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou aim your mouth at @C$N@W and focus your charged ki. In an instant you fire a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S arm with searing heat!@n",
                "@C$n @Waims $s mouth at YOU and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at YOU! Almost instantly it blasts into YOUR arm with searing "
                "heat!@n",
                "@C$n @Waims $s mouth at @c$N@W and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S arm with searing heat!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou aim your mouth at @C$N@W and focus your charged ki. In an instant you fire a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S leg with searing heat!@n",
                "@C$n @Waims $s mouth at YOU and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at YOU! Almost instantly it blasts into YOUR leg with searing "
                "heat!@n",
                "@C$n @Waims $s mouth at @c$N@W and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W "
                "@rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S leg with searing heat!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a Seishou Enko at $p@W!@n", "@C$n@W fires a Seishou Enko at $p@W!@n"),
    at_object_hidden=True,
)
