"""The texts of barrages."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText, Landing
from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

PSYCHIC_BARRAGE = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your psychic barrage!@n",
        "@WYou move quickly and block @C$n's@W psychic barrage!@n",
        "@C$N@W moves quickly and blocks @c$n's@W psychic barrage!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your psychic barrage, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W psychic barrage, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W psychic barrage, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your psychic barrage misses, flying through the air harmlessly!@n",
        "@C$n@W fires a psychic barrage at you, but misses!@n ",
        "@c$n@W fires a psychic barrage at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your psychic barrage misses, flying through the air harmlessly!@n",
        "@C$n@W fires a psychic barrage at you, but misses!@n",
        "@c$n@W fires a psychic barrage at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou close your eyes for a moment as your charged ki is pooled into your brain. Your eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and look at @c$N@W intensely. Invisible waves of psychic "
                "energy slam into $S body!@n",
                "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at YOU intensely. Invisible waves of psychic "
                "energy slam into YOUR body!@n",
                "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at @c$N@W intensely. Invisible waves of psychic "
                "energy slam into @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou close your eyes for a moment as your charged ki is pooled into your brain. Your eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and look at @c$N@W intensely. Invisible waves of psychic "
                "energy slam into $S head!@n",
                "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at YOU intensely. Invisible waves of psychic "
                "energy slam into YOUR head!@n",
                "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at @c$N@W intensely. Invisible waves of psychic "
                "energy slam into @c$N@W's head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou close your eyes for a moment as your charged ki is pooled into your brain. Your eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and look at @c$N@W intensely. Invisible waves of psychic "
                "energy slam into $S gut!@n",
                "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at YOU intensely. Invisible waves of psychic "
                "energy slam into YOUR gut!@n",
                "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at @c$N@W intensely. Invisible waves of psychic "
                "energy slam into @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou close your eyes for a moment as your charged ki is pooled into your brain. Your eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and look at @c$N@W intensely. Invisible waves of psychic "
                "energy slam into $S arm!@n",
                "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at YOU intensely. Invisible waves of psychic "
                "energy slam into YOUR arm!@n",
                "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at @c$N@W intensely. Invisible waves of psychic "
                "energy slam into @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou close your eyes for a moment as your charged ki is pooled into your brain. Your eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and look at @c$N@W intensely. Invisible waves of psychic "
                "energy slam into $S leg!@n",
                "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at YOU intensely. Invisible waves of psychic "
                "energy slam into YOUR leg!@n",
                "@C$n@W closes $s eyes for a moment as $s charged ki is pooled into $s brain. @C$n@W's eyes snap open, "
                "flashing with @bb@Bl@Wu@we @yl@Yi@Wg@wht@W, and looks at @c$N@W intensely. Invisible waves of psychic "
                "energy slam into @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a psychic barrage at $p@W!@n", "@C$n@W fires a psychic barrage at $p@W!@n"),
)

SCATTER_SHOT = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks every kiball of your scatter shot!@n",
        "@WYou move quickly and block every kiball of @C$n's@W scatter shot!@n",
        "@C$N@W moves quickly and blocks every kiball of @c$n's@W scatter shot!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your scatter shot kiballs, letting them slam into the surroundings!@n",
        "@WYou dodge @C$n's@W scatter shot kiballs, letting them slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W scatter shot kiballs, letting them slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but all the kiballs of your scatter shot miss, flying through the air harmlessly!@n",
        "@C$n@W fires scatter shot kiballs at you, but they miss!@n ",
        "@c$n@W fires scatter shot kiballs at @C$N@W, but somehow they miss!@n ",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou bring your charged ki to your palms and furiously begin to throw hundreds of kiballs at @C$N@W! "
                "The kiballs surround $M from every direction in a sphere, preventing $S escape! You hold out your "
                "hand and clench it dramatically as your @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against @C$N@W's body!@n",
                "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at YOU! The "
                "kiballs surround you from every direction in a sphere, preventing your escape! @C$n@W holds out $s "
                "hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against YOUR body!@n",
                "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at @C$N@W! "
                "The kiballs surround $M from every direction in a sphere, preventing $S escape! @C$n@W holds out $s "
                "hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against @C$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou bring your charged ki to your palms and furiously begin to throw hundreds of kiballs at @C$N@W! "
                "The kiballs surround $M from every direction in a sphere, preventing $S escape! You hold out your "
                "hand and clench it dramatically as your @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against @C$N@W's head!@n",
                "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at YOU! The "
                "kiballs surround you from every direction in a sphere, preventing your escape! @C$n@W holds out $s "
                "hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against YOUR head!@n",
                "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at @C$N@W! "
                "The kiballs surround $M from every direction in a sphere, preventing $S escape! @C$n@W holds out $s "
                "hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against @C$N@W's head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou bring your charged ki to your palms and furiously begin to throw hundreds of kiballs at @C$N@W! "
                "The kiballs surround $M from every direction in a sphere, preventing $S escape! You hold out your "
                "hand and clench it dramatically as your @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against @C$N@W's gut!@n",
                "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at YOU! The "
                "kiballs surround you from every direction in a sphere, preventing your escape! @C$n@W holds out $s "
                "hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against YOUR gut!@n",
                "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at @C$N@W! "
                "The kiballs surround $M from every direction in a sphere, preventing $S escape! @C$n@W holds out $s "
                "hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against @C$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou bring your charged ki to your palms and furiously begin to throw hundreds of kiballs at @C$N@W! "
                "The kiballs surround $M from every direction in a sphere, preventing $S escape! You hold out your "
                "hand and clench it dramatically as your @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against @C$N@W's arm!@n",
                "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at YOU! The "
                "kiballs surround you from every direction in a sphere, preventing your escape! @C$n@W holds out $s "
                "hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against YOUR arm!@n",
                "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at @C$N@W! "
                "The kiballs surround $M from every direction in a sphere, preventing $S escape! @C$n@W holds out $s "
                "hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against @C$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou bring your charged ki to your palms and furiously begin to throw hundreds of kiballs at @C$N@W! "
                "The kiballs surround $M from every direction in a sphere, preventing $S escape! You hold out your "
                "hand and clench it dramatically as your @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against @C$N@W's leg!@n",
                "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at YOU! The "
                "kiballs surround you from every direction in a sphere, preventing your escape! @C$n@W holds out $s "
                "hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against YOUR leg!@n",
                "@C$n@W brings $s charged ki to $s palms and furiously begins to throw hundreds of kiballs at @C$N@W! "
                "The kiballs surround $M from every direction in a sphere, preventing $S escape! @C$n@W holds out $s "
                "hand and clenches it dramatically as $s @yS@Yc@ra@Rt@yt@Yer @yS@Yh@ro@Rt@W kiballs close in and "
                "explode against @C$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a scatter shot at $p@W!@n", "@C$n@W fires a scatter shot at $p@W!@n"),
)

RENZOKOU = AttackText(
    parry=ActMessages(
        "@C$N@W deflects every shot of your renzokou energy dan, sending them flying away!@n",
        "@WYou deflect every shot @C$n's@W renzokou energy dan sending them flying away!@n",
        "@C$N@W deflects every shot of @c$n's@W renzokou energy dan sending them flying away!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks every renzokou energy dan shot with $S arms!@n",
        "@WYou move quickly and block @C$n's@W renzokou energy dan!@n",
        "@C$N@W moves quickly and blocks @c$n's@W renzokou energy dan with $S arms!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge all your renzokou energy dan shots, letting them slam into the surroundings!@n",
        "@WYou dodge all of @C$n's @Wrenzokou energy dan shots, letting them slam into the surroundings!@n",
        "@C$N@W manages to dodge all @c$n's@W renzokou energy dan shots, letting them slam into the surroundings!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but all your renzokou energy dan shots miss, flying through the air harmlessly!@n",
        "@C$n@W fires hundreds of renzokou energy dan shots at you, but misses!@n ",
        "@c$n@W fires hundreds of renzokou energy dan shots at @C$N@W, but somehow misses!@n ",
        True,
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but all your renzokou energy dan shots miss, flying through the air harmlessly!@n",
        "@C$n@W fires hundreds of renzokou energy dan shots at you, but misses!@n",
        "@c$n@W fires hundreds of renzokou energy dan shots at @C$N@W, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged energy into your hands as a golden glow appears around each. You slam your "
                "hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! All of the shots hit!",
                "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands "
                "forward rapidly firing hundreds of Renzokou Energy Dan shots at you! All of the shots hit!",
                "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands "
                "forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! All of the shots hit!",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou gather your charged energy into your hands as a golden glow appears around each. You slam your "
                "hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Most of the shots hit, "
                "but some of them are avoided by $M!",
                "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands "
                "forward rapidly firing hundreds of Renzokou Energy Dan shots at you! Most of the shots hit, but some "
                "of them you manage to avoid!",
                "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands "
                "forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Most of the shots hit, but some "
                "of them are avoided by $M!",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou gather your charged energy into your hands as a golden glow appears around each. You slam your "
                "hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! About half of the shots "
                "hit, the rest are avoided by $M!",
                "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands "
                "forward rapidly firing hundreds of Renzokou Energy Dan shots at you! About half of the shots hit, the "
                "rest you manage to avoid!",
                "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands "
                "forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! About half of the shots hit, "
                "the rest are avoided by $M!",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou gather your charged energy into your hands as a golden glow appears around each. You slam your "
                "hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Few of the shots hit, the "
                "rest are avoided by $M!",
                "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands "
                "forward rapidly firing hundreds of Renzokou Energy Dan shots at you! Few of the shots hit, the rest "
                "you manage to avoid!",
                "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands "
                "forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Few of the shots hit, the rest "
                "are avoided by $M!",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou gather your charged energy into your hands as a golden glow appears around each. You slam your "
                "hands forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Very few of the shots "
                "hit, the rest are avoided by $M!",
                "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands "
                "forward rapidly firing hundreds of Renzokou Energy Dan shots at you! Very few of the shots hit, the "
                "rest you manage to avoid!",
                "@w$n gathers charged energy into $s hands as a golden glow appears around each. $e slams $s hands "
                "forward rapidly firing hundreds of Renzokou Energy Dan shots at $N@W! Very few of the shots hit, the "
                "rest are avoided by $M!",
                True,
            ),
        ),
    ),
    at_object=(
        "@WYou fire hundreds of renzokou energy dan shots at $p@W!@n",
        "@C$n@W fires hundreds of renzokou energy dan shots at $p@W!@n",
    ),
    at_object_hidden=True,
)

TSUIHIDAN = AttackText(
    parry=ActMessages(
        "@C$N@W deflects your tsuihidan, sending it flying away!@n",
        "@WYou deflect @C$n's@W tsuihidan sending it flying away!@n",
        "@C$N@W deflects @c$n's@W tsuihidan sending it flying away!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks tsuihidan!@n",
        "@WYou move quickly and block @C$n's@W tsuihidan!@n",
        "@C$N@W moves quickly and blocks @c$n's@W tsuihidan!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your tsuihidan, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W tsuihidan, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W tsuihidan, letting it slam into the surroundings!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your tsuihidan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a tsuihidan at you, but misses!@n ",
        "@c$n@W fires a tsuihidan at @C$N@W, but somehow misses!@n ",
        True,
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your tsuihidan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a tsuihidan at you, but misses!@n",
        "@c$n@W fires a tsuihidan at @C$N@W, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large tsuihidan that slams into $s chest!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large tsuihidan that slams into your chest!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large tsuihidan that slams into $N@W's chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large tsuihidan that slams into $s face!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large tsuihidan that slams into your face!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large tsuihidan that slams into $N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large tsuihidan that slams into $s gut!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large tsuihidan that slams into your gut!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large tsuihidan that slams into $N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large tsuihidan that slams into $s arm!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large tsuihidan that slams into your arm!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large tsuihidan that slams into $N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash "
                "a large tsuihidan that slams into $s leg!@n",
                "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large tsuihidan that slams into your leg!@n",
                "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes "
                "a large tsuihidan that slams into $N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a tsuihidan at $p@W!@n", "@C$n@W fires a tsuihidan at $p@W!@n"),
    at_object_hidden=True,
)

TSUIHIDAN_SAPS = ActMessages(
    "@CYour tsuihidan hits a vital spot and seems to sap some of @c$N's@C stamina!@n",
    "@C$n's@C tsuihidan hits a vital spot and saps some of your stamina!@n",
    "@C$n's@C tsuihidan hits a vital spot and saps some of @c$N's@C stamina!",
    True,
)
