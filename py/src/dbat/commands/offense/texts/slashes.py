"""The texts of slashes."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText, CutText, Landing, SeverText
from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

TWIN_SLASH = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your twin slash!@n",
        "@WYou move quickly and block @C$n's@W twin slash!@n",
        "@C$N@W moves quickly and blocks @c$n's@W twin slash!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your twin slash, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W twin slash, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W twin slash, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your twin slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a twin slash at you, but misses!@n ",
        "@c$n@W fires a twin slash at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your twin slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a twin slash at you, but misses!@n",
        "@c$n@W fires a twin slash at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou channel your charged ki into the blade of your sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W "
                "energy burns around the blade as you draw it up to attack. Two blindingly quick slashes connect with "
                "@c$N@W's body as you fly past, leaving a green after-image behind!@n",
                "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy "
                "burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with YOUR "
                "body as $e flies past, leaving a green after-image behind!@n",
                "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy "
                "burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with "
                "@c$N@W's body as $e flies past, leaving a green after-image behind!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou channel your charged ki into the blade of your sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W "
                "energy burns around the blade as you draw it up to attack. Two blindingly quick slashes connect with "
                "@c$N@W's face as you fly past, leaving a green after-image behind!@n",
                "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy "
                "burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with YOUR "
                "face as $e flies past, leaving a green after-image behind!@n",
                "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy "
                "burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with "
                "@c$N@W's face as $e flies past, leaving a green after-image behind!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou channel your charged ki into the blade of your sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W "
                "energy burns around the blade as you draw it up to attack. Two blindingly quick slashes connect with "
                "@c$N@W's gut as you fly past, leaving a green after-image behind!@n",
                "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy "
                "burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with YOUR "
                "gut as $e flies past, leaving a green after-image behind!@n",
                "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy "
                "burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with "
                "@c$N@W's gut as $e flies past, leaving a green after-image behind!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou channel your charged ki into the blade of your sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W "
                "energy burns around the blade as you draw it up to attack. Two blindingly quick slashes connect with "
                "@c$N@W's arm as you fly past, leaving a green after-image behind!@n",
                "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy "
                "burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with YOUR "
                "arm as $e flies past, leaving a green after-image behind!@n",
                "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy "
                "burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with "
                "@c$N@W's arm as $e flies past, leaving a green after-image behind!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou channel your charged ki into the blade of your sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W "
                "energy burns around the blade as you draw it up to attack. Two blindingly quick slashes connect with "
                "@c$N@W's leg as you fly past, leaving a green after-image behind!@n",
                "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy "
                "burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with YOUR "
                "leg as $e flies past, leaving a green after-image behind!@n",
                "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy "
                "burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with "
                "@c$N@W's leg as $e flies past, leaving a green after-image behind!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a twin slash at $p@W!@n", "@C$n@W fires a twin slash at $p@W!@n"),
)

PHOENIX_SLASH = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your Phoenix Slash!@n",
        "@WYou move quickly and block @C$n's@W Phoenix Slash!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Phoenix Slash!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your Phoenix Slash, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Phoenix Slash, letting it letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Phoenix Slash, letting it fly harmlessly by!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Phoenix Slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Phoenix Slash at you, but misses!@n ",
        "@c$n@W fires a Phoenix Slash at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Phoenix Slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Phoenix Slash at you, but misses!@n",
        "@c$n@W fires a Phoenix Slash at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou pour your charged ki into your sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surround the "
                "entire sword in the same instant that you pull the blade back and extend it behind your body. "
                "Suddenly you swing the blade forward toward @c$N@W, unleashing a large wave of flames! The flames "
                "take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs $S body in flames "
                "a moment later!@n",
                "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the "
                "entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly "
                "$e swings the blade forward toward YOU, unleashing a large wave of flames! The flames take the shape "
                "of a large phoenix soaring towards YOU! The Phoenix Slash engulfs YOUR body in flames a moment "
                "later!@n",
                "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the "
                "entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly "
                "$e swings the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the "
                "shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs @c$N@W's body in flames a "
                "moment later!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou pour your charged ki into your sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surround the "
                "entire sword in the same instant that you pull the blade back and extend it behind your body. "
                "Suddenly you swing the blade forward toward @c$N@W, unleashing a large wave of flames! The flames "
                "take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs $S head in flames "
                "a moment later!@n",
                "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the "
                "entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly "
                "$e swings the blade forward toward YOU, unleashing a large wave of flames! The flames take the shape "
                "of a large phoenix soaring towards YOU! The Phoenix Slash engulfs YOUR head in flames a moment "
                "later!@n",
                "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the "
                "entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly "
                "$e swings the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the "
                "shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs @c$N@W's head in flames a "
                "moment later!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou pour your charged ki into your sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surround the "
                "entire sword in the same instant that you pull the blade back and extend it behind your body. "
                "Suddenly you swing the blade forward toward @c$N@W, unleashing a large wave of flames! The flames "
                "take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs $S gut in flames "
                "a moment later!@n",
                "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the "
                "entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly "
                "$e swings the blade forward toward YOU, unleashing a large wave of flames! The flames take the shape "
                "of a large phoenix soaring towards YOU! The Phoenix Slash engulfs YOUR gut in flames a moment "
                "later!@n",
                "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the "
                "entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly "
                "$e swings the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the "
                "shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs @c$N@W's gut in flames a "
                "moment later!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou pour your charged ki into your sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surround the "
                "entire sword in the same instant that you pull the blade back and extend it behind your body. "
                "Suddenly you swing the blade forward toward @c$N@W, unleashing a large wave of flames! The flames "
                "take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs $S arm in flames "
                "a moment later!@n",
                "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the "
                "entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly "
                "$e swings the blade forward toward YOU, unleashing a large wave of flames! The flames take the shape "
                "of a large phoenix soaring towards YOU! The Phoenix Slash engulfs YOUR arm in flames a moment "
                "later!@n",
                "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the "
                "entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly "
                "$e swings the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the "
                "shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs @c$N@W's arm in flames a "
                "moment later!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou pour your charged ki into your sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surround the "
                "entire sword in the same instant that you pull the blade back and extend it behind your body. "
                "Suddenly you swing the blade forward toward @c$N@W, unleashing a large wave of flames! The flames "
                "take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs $S leg in flames "
                "a moment later!@n",
                "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the "
                "entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly "
                "$e swings the blade forward toward YOU, unleashing a large wave of flames! The flames take the shape "
                "of a large phoenix soaring towards YOU! The Phoenix Slash engulfs YOUR leg in flames a moment "
                "later!@n",
                "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the "
                "entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly "
                "$e swings the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the "
                "shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs @c$N@W's leg in flames a "
                "moment later!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a Phoenix Slash at $p@W!@n", "@C$n@W fires a Phoenix Slash at $p@W!@n"),
)

DARKNESS_DRAGON_SLASH = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your Darkness Dragon Slash!@n",
        "@WYou move quickly and block @C$n's@W Darkness Dragon Slash!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Darkness Dragon Slash!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your Darkness Dragon Slash, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Darkness Dragon Slash, letting it letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Darkness Dragon Slash, letting it fly harmlessly by!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Darkness Dragon Slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Darkness Dragon Slash at you, but misses!@n ",
        "@c$n@W fires a Darkness Dragon Slash at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Darkness Dragon Slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Darkness Dragon Slash at you, but misses!@n",
        "@c$n@W fires a Darkness Dragon Slash at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou channel your charged ki into the blade of your sword. The energy takes the form of "
                "@md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging your sword at @c$N@W "
                "you unleash a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into "
                "@c$N@W's body!@n",
                "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W "
                "@mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at YOU $e unleashes a "
                "serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into YOUR body!@n",
                "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W "
                "@mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at @c$N@W $e unleashes a "
                "serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou channel your charged ki into the blade of your sword. The energy takes the form of "
                "@md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging your sword at @c$N@W "
                "you unleash a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into "
                "@c$N@W's head!@n",
                "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W "
                "@mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at YOU $e unleashes a "
                "serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into YOUR head!@n",
                "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W "
                "@mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at @c$N@W $e unleashes a "
                "serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou channel your charged ki into the blade of your sword. The energy takes the form of "
                "@md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging your sword at @c$N@W "
                "you unleash a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into "
                "@c$N@W's gut!@n",
                "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W "
                "@mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at YOU $e unleashes a "
                "serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into YOUR gut!@n",
                "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W "
                "@mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at @c$N@W $e unleashes a "
                "serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou channel your charged ki into the blade of your sword. The energy takes the form of "
                "@md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging your sword at @c$N@W "
                "you unleash a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into "
                "@c$N@W's arm!@n",
                "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W "
                "@mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at YOU $e unleashes a "
                "serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into YOUR arm!@n",
                "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W "
                "@mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at @c$N@W $e unleashes a "
                "serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou channel your charged ki into the blade of your sword. The energy takes the form of "
                "@md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging your sword at @c$N@W "
                "you unleash a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into "
                "@c$N@W's leg!@n",
                "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W "
                "@mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at YOU $e unleashes a "
                "serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into YOUR leg!@n",
                "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W "
                "@mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at @c$N@W $e unleashes a "
                "serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a Darkness Dragon Slash at $p@W!@n", "@C$n@W fires a Darkness Dragon Slash at $p@W!@n"),
)

KIENZAN = AttackText(
    dodge=ActMessages(
        "@C$N@W manages to dodge your kienzan, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W kienzan, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W kienzan, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your kienzan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kienzan at you, but misses!@n ",
        "@c$n@W fires a kienzan at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your kienzan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kienzan at you, but misses!@n",
        "@c$n@W fires a kienzan at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise your hand above your head and pool your charged ki above your flattened palm. Slowly a "
                "golden spinning disk of energy grows from the ki. With the attack complete you shout "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throw it! You watch as it slices into @c$N@W's body!@n",
                "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden "
                "spinning disk of energy grows from the ki. With the attack complete $e shouts "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into YOUR body!@n",
                "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden "
                "spinning disk of energy grows from the ki. With the attack complete $e shouts "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou raise your hand above your head and pool your charged ki above your flattened palm. Slowly a "
                "golden spinning disk of energy grows from the ki. With the attack complete you shout "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throw it! You watch as it slices into @c$N@W's neck!@n",
                "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden "
                "spinning disk of energy grows from the ki. With the attack complete $e shouts "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into YOUR neck!@n",
                "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden "
                "spinning disk of energy grows from the ki. With the attack complete $e shouts "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into @c$N@W's neck!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise your hand above your head and pool your charged ki above your flattened palm. Slowly a "
                "golden spinning disk of energy grows from the ki. With the attack complete you shout "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throw it! You watch as it slices into @c$N@W's gut!@n",
                "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden "
                "spinning disk of energy grows from the ki. With the attack complete $e shouts "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into YOUR gut!@n",
                "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden "
                "spinning disk of energy grows from the ki. With the attack complete $e shouts "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou raise your hand above your head and pool your charged ki above your flattened palm. Slowly a "
                "golden spinning disk of energy grows from the ki. With the attack complete you shout "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throw it! You watch as it slices into @c$N@W's arm!@n",
                "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden "
                "spinning disk of energy grows from the ki. With the attack complete $e shouts "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into YOUR arm!@n",
                "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden "
                "spinning disk of energy grows from the ki. With the attack complete $e shouts "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou raise your hand above your head and pool your charged ki above your flattened palm. Slowly a "
                "golden spinning disk of energy grows from the ki. With the attack complete you shout "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throw it! You watch as it slices into @c$N@W's leg!@n",
                "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden "
                "spinning disk of energy grows from the ki. With the attack complete $e shouts "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into YOUR leg!@n",
                "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden "
                "spinning disk of energy grows from the ki. With the attack complete $e shouts "
                "'@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a kienzan at $p@W!@n", "@C$n@W fires a kienzan at $p@W!@n"),
)

ZEN = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your Zen Blade Strike!@n",
        "@WYou move quickly and block @C$n's@W Zen Blade Strike!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Zen Blade Strike!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your Zen Blade Strike, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Zen Blade Strike, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Zen Blade Strike, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Zen Blade Strike misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Zen Blade Strike at you, but misses!@n ",
        "@c$n@W fires a Zen Blade Strike at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Zen Blade Strike misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Zen Blade Strike at you, but misses!@n",
        "@c$n@W fires a Zen Blade Strike at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@CRaising your blade above your head, and closing your eyes, you focus ki into its edge. The edge of "
                "the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of "
                "lighting begin to arc from the blade in all directions as you open your eyes and instantly move past "
                "@g$N's@C body while slashing with the pure energy of your resolve! A large explosion of energy erupts "
                "across $S body!@n",
                "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft "
                "blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade "
                "in all directions as $e opens $s eyes and instantly moves past YOUR body while slashing with the pure "
                "energy of $s resolve! A large explosion of energy erupts across YOUR body!@n",
                "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft "
                "blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade "
                "in all directions as $e opens $s eyes and instantly moves past @g$N's@C body while slashing with the "
                "pure energy of $s resolve! A large explosion of energy erupts across @g$N's@C body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@CRaising your blade above your head, and closing your eyes, you focus ki into its edge. The edge of "
                "the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of "
                "lighting begin to arc from the blade in all directions as you open your eyes and instantly move past "
                "@g$N's@C body while slashing with the pure energy of your resolve! A large explosion of energy erupts "
                "across $S head!@n",
                "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft "
                "blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade "
                "in all directions as $e opens $s eyes and instantly moves past YOUR body while slashing with the pure "
                "energy of $s resolve! A large explosion of energy erupts across YOUR head!@n",
                "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft "
                "blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade "
                "in all directions as $e opens $s eyes and instantly moves past @g$N's@C body while slashing with the "
                "pure energy of $s resolve! A large explosion of energy erupts across @g$N's@C head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@CRaising your blade above your head, and closing your eyes, you focus ki into its edge. The edge of "
                "the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of "
                "lighting begin to arc from the blade in all directions as you open your eyes and instantly move past "
                "@g$N's@C body while slashing with the pure energy of your resolve! A large explosion of energy erupts "
                "across $S body!@n",
                "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft "
                "blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade "
                "in all directions as $e opens $s eyes and instantly moves past YOUR body while slashing with the pure "
                "energy of $s resolve! A large explosion of energy erupts across YOUR body!@n",
                "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft "
                "blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade "
                "in all directions as $e opens $s eyes and instantly moves past @g$N's@C body while slashing with the "
                "pure energy of $s resolve! A large explosion of energy erupts across @g$N's@C body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@CRaising your blade above your head, and closing your eyes, you focus ki into its edge. The edge of "
                "the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of "
                "lighting begin to arc from the blade in all directions as you open your eyes and instantly move past "
                "@g$N's@C body while slashing with the pure energy of your resolve! A large explosion of energy erupts "
                "across $S arm!@n",
                "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft "
                "blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade "
                "in all directions as $e opens $s eyes and instantly moves past YOUR body while slashing with the pure "
                "energy of $s resolve! A large explosion of energy erupts across YOUR arm!@n",
                "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft "
                "blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade "
                "in all directions as $e opens $s eyes and instantly moves past @g$N's@C body while slashing with the "
                "pure energy of $s resolve! A large explosion of energy erupts across @g$N's@C arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@CRaising your blade above your head, and closing your eyes, you focus ki into its edge. The edge of "
                "the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of "
                "lighting begin to arc from the blade in all directions as you open your eyes and instantly move past "
                "@g$N's@C body while slashing with the pure energy of your resolve! A large explosion of energy erupts "
                "across $S leg!@n",
                "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft "
                "blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade "
                "in all directions as $e opens $s eyes and instantly moves past YOUR body while slashing with the pure "
                "energy of $s resolve! A large explosion of energy erupts across YOUR leg!@n",
                "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft "
                "blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade "
                "in all directions as $e opens $s eyes and instantly moves past @g$N's@C body while slashing with the "
                "pure energy of $s resolve! A large explosion of energy erupts across @g$N's@C leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a Zen Blade Strike at $p@W!@n", "@C$n@W fires a Zen Blade Strike at $p@W!@n"),
)

TWIN_SLASH_TAIL = ActMessages(
    "@rYou cut off $S tail!@n", "@rYour tail is cut off!@n", "@R$N@r's tail is cut off!@n", True
)

TWIN_SLASH_HEAD = CutText(
    ActMessages(
        "@R$N@r has $S head cut off by the attack!@n",
        "@rYou have your head cut off by the attack!@n",
        "@R$N@r has $S head cut off by the attack!@n",
        True,
    ),
    ActMessages(
        "@R$N@r has $S head cut off by the attack but regenerates a moment later!@n",
        "@rYou have your head cut off by the attack but regenerate a moment later!@n",
        "@R$N@r has $S head cut off by the attack but regenerates a moment later!@n",
        True,
    ),
    True,
)

TWIN_SLASH_ARMS = SeverText(
    ActMessages(
        "@RYour attack severs $N's left arm!@n",
        "@R$n's attack severs your left arm!@n",
        "@R$N's left arm is severed in the attack!@n",
        True,
    ),
    ActMessages(
        "@RYour attack severs $N's right arm!@n",
        "@R$n's attack severs your right arm!@n",
        "@R$N's right arm is severed in the attack!@n",
        True,
    ),
    True,
)

TWIN_SLASH_LEGS = SeverText(
    ActMessages(
        "@RYour attack severs $N's left leg!@n",
        "@R$n's attack severs your left leg!@n",
        "@R$N's left leg is severed in the attack!@n",
        True,
    ),
    ActMessages(
        "@RYour attack severs $N's right leg!@n",
        "@R$n's attack severs your right leg!@n",
        "@R$N's right leg is severed in the attack!@n",
        True,
    ),
    True,
)

KIENZAN_BODY = CutText(
    ActMessages(
        "@R$N@r is cut in half by the attack!@n",
        "@rYou are cut in half by the attack!@n",
        "@R$N@r is cut in half by the attack!@n",
        True,
    ),
    ActMessages(
        "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
        "@rYou are cut in half by the attack but regenerate a moment later!@n",
        "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
        True,
    ),
    False,
)

KIENZAN_TAIL = ActMessages("@rYou cut off $S tail!@n", "@rYour tail is cut off!@n", "@R$N@r's tail is cut off!@n", True)

KIENZAN_HEAD = CutText(
    ActMessages(
        "@R$N@r has $S head cut off by the attack!@n",
        "@rYou have your head cut off by the attack!@n",
        "@R$N@r has $S head cut off by the attack!@n",
        True,
    ),
    ActMessages(
        "@R$N@r has $S head cut off by the attack but regenerates a moment later!@n",
        "@rYou have your head cut off by the attack but regenerate a moment later!@n",
        "@R$N@r has $S head cut off by the attack but regenerates a moment later!@n",
        True,
    ),
    True,
)

KIENZAN_ARMS = SeverText(
    ActMessages(
        "@RYour attack severs $N's left arm!@n",
        "@R$n's attack severs your left arm!@n",
        "@R$N's left arm is severed in the attack!@n",
        True,
    ),
    ActMessages(
        "@RYour attack severs $N's right arm!@n",
        "@R$n's attack severs your right arm!@n",
        "@R$N's right arm is severed in the attack!@n",
        True,
    ),
    False,
)

KIENZAN_LEGS = SeverText(
    ActMessages(
        "@RYour attack severs $N's left leg!@n",
        "@R$n's attack severs your left leg!@n",
        "@R$N's left leg is severed in the attack!@n",
        True,
    ),
    ActMessages(
        "@RYour attack severs $N's right leg!@n",
        "@R$n's attack severs your right leg!@n",
        "@R$N's right leg is severed in the attack!@n",
        True,
    ),
    False,
)
