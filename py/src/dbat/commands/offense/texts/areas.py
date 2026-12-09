"""The texts of attacks on everyone."""

from __future__ import annotations

from dbat.combat.engine.area import AreaText
from dbat.net.messages import ActMessages

EXPLOSION_VANISH = ActMessages(
    "@C$N@c disappears, avoiding the explosion before reappearing elsewhere!@n",
    "@cYou disappear, avoiding the explosion before reappearing elsewhere!@n",
    "@C$N@c disappears, avoiding the explosion before reappearing elsewhere!@n",
)
EXPLOSION_ESCAPE = ActMessages(
    "@c$N@W manages to escape the explosion!@n",
    "@WYou manage to escape the explosion!@n",
    "@c$N@W manages to escape the explosion!@n",
    True,
)
EXPLOSION_HIT = ActMessages(
    "@R$N@r is caught by the explosion!@n",
    "@RYou are caught by the explosion!@n",
    "@R$N@r is caught by the explosion!@n",
    True,
)

BAKUHATSUHA = AreaText(
    fail=ActMessages(
        "@WYou raise your hand with index and middle fingers extended upwards. You try releasing your charged ki in a "
        "@yB@Ya@Wk@wuh@ya@Yt@Ws@wuh@ya@W but mess up and waste the ki!@n",
        "",
        "@C$n@W raises $s hand with index and middle fingers extended upwards. @C$n@W tries releasing $s charged ki in "
        "a @yB@Ya@Wk@wuh@ya@Yt@Ws@wuh@ya@W but messes up and wastes the ki!@n",
    ),
    launch=ActMessages(
        "@WYou raise your hand with index and middle fingers extended upwards. A sudden burst rushes up from the "
        "ground as your charged ki explodes in the form of a @yB@Ya@Wk@wuh@ya@Yt@Ws@wuh@ya@W!@n",
        "",
        "@C$n@W raises $s hand with index and middle fingers extended upwards. A sudden burst rushes up from the "
        "ground as $s charged ki explodes in the form of a @yB@Ya@Wk@wuh@ya@Yt@Ws@wuh@ya@W!@n",
    ),
    vanish=EXPLOSION_VANISH,
    escape=EXPLOSION_ESCAPE,
    hit=EXPLOSION_HIT,
)

HELL_SPEAR = AreaText(
    fail=ActMessages(
        "@WYou fly up higher in the air while holding your hand up above your head. Your charged ki is condensed and "
        "materialized in the grasp of your raised hand forming a spear of energy. The spear dissolves as you screw up "
        "the technique!@n",
        "",
        "@C$n@W flies up higher in the air while holding $s hand up above $s head. @C$n@W's charged ki is condensed "
        "and materialized in the grasp of $s raised hand forming a spear of energy. The spear dissolves as $e screws "
        "up the technique!@n",
    ),
    launch=ActMessages(
        "@WYou fly up higher in the air while holding your hand above your head. Your charged ki is condensed and "
        "materialized in the grasp of your raised hand forming a spear of energy. Grinning evilly you aim the spear at "
        "the ground below and throw it. As the red spear of energy slams into the ground your laughter rings "
        "throughout the area, and the @rH@Re@Dl@Wl @rS@Rp@De@Wa@wr B@rl@Ra@Ds@wt@W erupts with a roar!@n",
        "",
        "@C$n@W flies up higher in the air while holding $s hand above $s head. @C$n@W's charged ki is condensed and "
        "materialized in the grasp of $s raised hand forming a spear of energy. Grinning evilly $e aims the spear at "
        "the ground below and throws it. As the red spear of energy slams into the ground $s laughter rings throughout "
        "the area, and the @rH@Re@Dl@Wl @rS@Rp@De@Wa@wr B@rl@Ra@Ds@wt@W erupts with a roar!@n",
    ),
    vanish=EXPLOSION_VANISH,
    escape=EXPLOSION_ESCAPE,
    hit=EXPLOSION_HIT,
)

KAKUSANHA = AreaText(
    fail=ActMessages(
        "@WYou pour your charged ki into your hands and bring them both forward quickly. @yG@Yo@Wl@wden@W orbs of "
        "energy form at the extent of your palms. You fire one massive beam of @yg@Yo@Wl@wden @Wenergy from combining "
        "both orbs. The beam flies forward a short distance before you swing your arms upward and the beam follows "
        "suit. The beam flies off harmlessly through the air as you lose control over it!@n",
        "",
        "@C$n@W pours $s charged ki into $s hands and brings them both forward quickly. @yG@Yo@Wl@wden@W orbs of "
        "energy form at the extent of $s palms. @C$n@W fires one massive beam of @yg@Yo@Wl@wden @Wenergy from "
        "combining both orbs. The beam flies forward a short distance before $e swings $s arms upward and the beam "
        "follows suit. The beam flies off harmlessly through the air as $e loses control over it!@n",
    ),
    launch=ActMessages(
        "@WYou pour your charged ki into your hands and bring them both forward quickly. @yG@Yo@Wl@wden@W orbs of "
        "energy form at the extent of your palms. You fire one massive beam of @yg@Yo@Wl@wden @Wenergy from combining "
        "both orbs. The beam flies forward a short distance before you swing your arms upward and the beam follows "
        "suit. Above your targets the beam breaks apart into five separate pieces that follow their victims!@n",
        "",
        "@C$n@W pours $s charged ki into $s hands and brings them both forward quickly. @yG@Yo@Wl@wden@W orbs of "
        "energy form at the extent of $s palms. @C$n@W fires one massive beam of @yg@Yo@Wl@wden @Wenergy from "
        "combining both orbs. The beam flies forward a short distance before $e swings $s arms upward and the beam "
        "follows suit. Above you the beam breaks apart into five separate pieces that follow their victims!@n",
    ),
    vanish=ActMessages(
        "@C$N@c disappears, avoiding the beam chasing $M!@n",
        "@cYou disappear, avoiding the beam chasing you!@n",
        "@C$N@c disappears, avoiding the beam chasing $M!@n",
    ),
    escape=ActMessages(
        "@c$N@W manages to escape the attack!@n",
        "@WYou manage to escape the attack!@n",
        "@c$N@W manages to escape the attack!@n",
        True,
    ),
    hit=ActMessages(
        "@R$N@r is slammed by one of the beams!@n",
        "@RYou are slammed by one of the beams!@n",
        "@R$N@r is slammed by one of the beams!@n",
        True,
    ),
)

STAR_NOVA = AreaText(
    fail=ActMessages(
        "@WYou gather your charged energy and clench your upheld fists at either side of your body while crouching "
        "down. A hot glow of energy begins to form around your body before you lose your concentration and fail to "
        "create a @yS@Yt@Wa@wr @cN@Co@Wv@wa@W!@n",
        "",
        "@C$n@W gathers $s charged energy and clenches $s upheld fists at either side of $s body while crouching down. "
        "A hot glow of energy begins to form around $s body before $e seems to lose $s concentration and fail to "
        "create a @yS@Yt@Wa@wr @cN@Co@Wv@wa@W!@n",
    ),
    launch=ActMessages(
        "@WYou gather your charged energy and clench your upheld fists at either side of your body while crouching "
        "down. A hot glow of energy begins to form around your body in the shape of a sphere! Suddenly a shockwave of "
        "heat and energy erupts out into the surrounding area as your glorious @yS@Yt@Wa@wr @cN@Co@Wv@wa@W is born!@n",
        "",
        "@C$n@W gathers $s charged energy and clenches $s upheld fists at either side of $s body while crouching down. "
        "A hot glow of energy begins to form around $s body in the shape of a sphere! Suddenly a shockwave of heat and "
        "energy erupts out into the surrounding area as @C$n's@W glorious @yS@Yt@Wa@wr @cN@Co@Wv@wa@W is born!@n",
    ),
    vanish=EXPLOSION_VANISH,
    escape=EXPLOSION_ESCAPE,
    hit=EXPLOSION_HIT,
)

LIGHT = AreaText(
    fail=ActMessages(
        "@WYou quickly bring your hands in front of your body and cup them a short distance from each other. A flash "
        "of @Ggreen @Ylight@W can be seen as your ki is condensed between your hands before a @Yg@yo@Yl@yd@Ye@yn@W orb "
        "of ki replaces the green light. Your concentration waivers however and the energy slips away from your "
        "control harmlessly!@n",
        "@C$n@W quickly brings $s hands in front of $s body and cups them a short distance from each other. A flash of "
        "@Ggreen @Ylight@W can be seen as ki is condensed between $s hands before a @Yg@yo@Yl@yd@Ye@yn@W orb of ki "
        "replaces the green light. Suddenly $s concentration seems to waiver and the energy slips away from $s control "
        "harmlessly!@n",
        "@C$n@W quickly brings $s hands in front of $s body and cups them a short distance from each other. A flash of "
        "@Ggreen @Ylight@W can be seen as ki is condensed between $s hands before a @Yg@yo@Yl@yd@Ye@yn@W orb of ki "
        "replaces the green light. Suddenly $s concentration seems to waiver and the energy slips away from $s control "
        "harmlessly!@n",
        True,
    ),
    launch=ActMessages(
        "@WYou quickly bring your hands in front of your body and cup them a short distance from each other. A flash "
        "of @Ggreen @Ylight@W can be seen as your ki is condensed between your hands before a @Yg@yo@Yl@yd@Ye@yn@W orb "
        "of ki replaces the green light. You shout @r'@YLIGHT GRENADE@r'@W as the orb launches from your hands at "
        "@C$N@W!@n",
        "@C$n@W quickly brings $s hands in front of $s body and cups them a short distance from each other. A flash of "
        "@Ggreen @Ylight@W can be seen as ki is condensed between $s hands before a @Yg@yo@Yl@yd@Ye@yn@W orb of ki "
        "replaces the green light. @C$n shouts @r'@YLIGHT GRENADE@r'@W as the orb launches from $s hands at YOU!@n",
        "@C$n@W quickly brings $s hands in front of $s body and cups them a short distance from each other. A flash of "
        "@Ggreen @Ylight@W can be seen as ki is condensed between $s hands before a @Yg@yo@Yl@yd@Ye@yn@W orb of ki "
        "replaces the green light. @C$n shouts @r'@YLIGHT GRENADE@r'@W as the orb launches from $s hands at @c$N@W!@n",
        True,
    ),
    vanish=EXPLOSION_VANISH,
    escape=EXPLOSION_ESCAPE,
    hit=ActMessages(
        "@R$N@r is hit by the light grenade which explodes all around $m!@n",
        "@RYou are hit by the light grenade which explodes all around you!@n",
        "@R$N@r is hit by the light grenade which explodes all around $m!@n",
        True,
    ),
)
LIGHT_DODGED = ActMessages(
    "@c$N@W manages to dodge the light grenade!@n",
    "@WYou manages to dodge the light grenade!@n",
    "@c$N@W manages to dodge the light grenade!@n",
    True,
)
LIGHT_CAUGHT = ActMessages(
    "@R$N@r is caught by the light grenade's explosion!@n",
    "@RYou are caught by the light grenade's explosion!@n",
    "@R$N@r is caught by the light grenade's explosion!@n",
    True,
)
