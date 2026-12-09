"""The texts of beasts' attacks."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText, Landing
from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

BREATH = AttackText(
    block=ActMessages(
        "",
        "@WYou move quickly and block @C$n's@W fiery breath!@n",
        "@C$N@W moves quickly and blocks @c$n's@W fiery breath!@n",
        True,
    ),
    dodge=ActMessages(
        "",
        "@WYou dodge the fiery jets of flames coming from @C$n's@W mouth!@n",
        "@C$N@W manages to dodge the fiery jets of flames coming from @c$n's@W mouth!@n",
        True,
    ),
    miss=ActMessages(
        "",
        "@C$n@W moves to breath flames on you, but misses!@n",
        "@c$n@W moves to breath flames on @C$N@W, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "",
                "@C$n@W aims $s mouth at you and opens it wide slowly. A high pitched sound can be heard as the mouth "
                "opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W "
                "breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto YOUR body!@n",
                "@C$n@W aims $s mouth at @c$N@W and opens it wide slowly. A high pitched sound can be heard as the "
                "mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly "
                "@C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto @c$N's@W body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "",
                "@C$n@W aims $s mouth at you and opens it wide slowly. A high pitched sound can be heard as the mouth "
                "opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W "
                "breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto YOUR face!@n",
                "@C$n@W aims $s mouth at @c$N@W and opens it wide slowly. A high pitched sound can be heard as the "
                "mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly "
                "@C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto @c$N's@W face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "",
                "@C$n@W aims $s mouth at you and opens it wide slowly. A high pitched sound can be heard as the mouth "
                "opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W "
                "breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto YOUR body!@n",
                "@C$n@W aims $s mouth at @c$N@W and opens it wide slowly. A high pitched sound can be heard as the "
                "mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly "
                "@C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto @c$N's@W body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "",
                "@C$n@W aims $s mouth at you and opens it wide slowly. A high pitched sound can be heard as the mouth "
                "opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W "
                "breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto YOUR arm!@n",
                "@C$n@W aims $s mouth at @c$N@W and opens it wide slowly. A high pitched sound can be heard as the "
                "mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly "
                "@C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto @c$N's@W arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "",
                "@C$n@W aims $s mouth at you and opens it wide slowly. A high pitched sound can be heard as the mouth "
                "opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W "
                "breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto YOUR leg!@n",
                "@C$n@W aims $s mouth at @c$N@W and opens it wide slowly. A high pitched sound can be heard as the "
                "mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly "
                "@C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto @c$N's@W leg!@n",
                True,
            ),
        ),
    ),
    at_object=("", "@C$n@W breathes flames on $p@W!@n"),
    at_object_hidden=True,
)

RAM = AttackText(
    block=ActMessages(
        "",
        "@WYou move quickly and block @C$n's@W body as $e tries to ram YOU!@n",
        "@C$N@W moves quickly and blocks @c$n's@W body as $e tries to ram $M!@n",
        True,
    ),
    dodge=ActMessages(
        "", "@WYou dodge @C$n's@W attempted ram!@n", "@C$N@W manages to dodge @c$n's@W attempted ram!@n", True
    ),
    miss=ActMessages(
        "", "@C$n@W moves to ram you, but misses!@n", "@c$n@W moves to ram @C$N@W, but somehow misses!@n", True
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "",
                "@C$n@W aims $s body at YOU and rams into YOUR body!@n",
                "@c$n@W aims $s body at @C$N@W and rams into $S body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "",
                "@C$n@W aims $s body at YOU and rams into YOUR face!@n",
                "@c$n@W aims $s body at @C$N@W and rams into $S face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "",
                "@C$n@W aims $s body at YOU and rams into YOUR body!@n",
                "@c$n@W aims $s body at @C$N@W and rams into $S body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "",
                "@C$n@W aims $s body at YOU and rams into YOUR arm!@n",
                "@c$n@W aims $s body at @C$N@W and rams into $S arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "",
                "@C$n@W aims $s body at YOU and rams into YOUR leg!@n",
                "@c$n@W aims $s body at @C$N@W and rams into $S leg!@n",
                True,
            ),
        ),
    ),
    at_object=("", "@C$n@W rams $p@W extremely hard!@n"),
    at_object_hidden=True,
)

FANG_STRIKE = AttackText(
    parry=ActMessages(
        "",
        "@WYou parry @C$n's@W fang strike with a punch of your own!@n",
        "@C$N@W parries @c$n's@W fang strike with a punch of $S own!@n",
        True,
    ),
    block=ActMessages(
        "",
        "@WYou move quickly and block @C$n's@W fang strike!@n",
        "@C$N@W moves quickly and blocks @c$n's@W fang strike!@n",
        True,
    ),
    dodge=ActMessages(
        "", "@WYou dodge @C$n's@W fang strike!@n", "@C$N@W manages to dodge @c$n's@W fang strike!@n", True
    ),
    miss=ActMessages(
        "",
        "@C$n@W moves to fang strike you, but misses!@n",
        "@c$n@W moves to fang strike @C$N@W, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "",
                "@C$n@W launches $s body at YOU and sinks $s fang strike into YOUR body!@n",
                "@c$n@W launches $s body at @C$N@W and sinks $s fang strike into $S body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "",
                "@C$n@W launches $s body at YOU and sinks $s fang strike into YOUR face!@n",
                "@c$n@W launches $s body at @C$N@W and sinks $s fang strike into $S face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "",
                "@C$n@W launches $s body at YOU and sinks $s fang strike into YOUR body!@n",
                "@c$n@W launches $s body at @C$N@W and sinks $s fang strike into $S body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "",
                "@C$n@W launches $s body at YOU and sinks $s fang strike into YOUR arm!@n",
                "@c$n@W launches $s body at @C$N@W and sinks $s fang strike into $S arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "",
                "@C$n@W launches $s body at YOU and sinks $s fang strike into YOUR leg!@n",
                "@c$n@W launches $s body at @C$N@W and sinks $s fang strike into $S leg!@n",
                True,
            ),
        ),
    ),
    at_object=("", "@C$n@W fang strikes $p@W extremely hard!@n"),
    at_object_hidden=True,
)

BITE = AttackText(
    miss_spent=ActMessages(
        "",
        "@C$n@W moves to bite you, but misses!@n",
        "@c$n@W moves to bite @C$N@W, but somehow misses!@n",
        True,
    ),
    parry=ActMessages(
        "@C$N@W parries your bite with a punch of their own!@n",
        "@WYou parry @C$n's@W bite with a punch of your own!@n",
        "@C$N@W parries @c$n's@W bite with a punch of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks your bite!@n",
        "@WYou move quickly and block @C$n's@W bite!@n",
        "@C$N@W moves quickly and blocks @c$n's@W bite!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your bite!@n",
        "@WYou dodge @C$n's@W bite!@n",
        "@C$N@W manages to dodge @c$n's@W bite!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou move to bite @C$N@W, but miss!@n",
        "@C$n@W moves to bite you, but misses!@n",
        "@c$n@W moves to bite @C$N@W, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou bite @C$N's@W face!@n", "@C$n@W bites your face!@n", "@c$n@W bites into $N's face!@n", True
            ),
        ),
        Landing(
            HitSpot.HEAD, ActMessages("@WYou bite @C$N@W!@n", "@C$n@W bites you!@n", "@C$n@W bites @c$N@W!@n", True)
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou bite @C$N's@W body!@n",
                "@C$n@W bites you on the body, sending blood flying!@n",
                "@C$n@W bites @c$N@W on the body, sending blood flying!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou bite @C$N's@W arm!@n",
                "@C$n@W bites you on the arm!@n",
                "@C$n@W bites @c$N@W on the arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou bite @C$N's@W leg!@n", "@C$n@W bites into your leg!@n", "@c$n@W bites into @c$N's@W leg!@n", True
            ),
        ),
    ),
    at_object=("@WYou bite $p@W extremely hard!@n", "@C$n@W bites $p@W extremely hard!@n"),
    at_object_hidden=True,
)
