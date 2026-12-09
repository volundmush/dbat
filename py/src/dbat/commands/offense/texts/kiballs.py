"""The texts of kiballs."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText, Landing
from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

CRUSHER = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your crusher ball!@n",
        "@WYou move quickly and block @C$n's@W crusher ball!@n",
        "@C$N@W moves quickly and blocks @c$n's@W crusher ball!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your crusher ball, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W crusher ball, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W crusher ball, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your crusher ball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a crusher ball at you, but misses!@n ",
        "@c$n@W fires a crusher ball at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your crusher ball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a crusher ball at you, but misses!@n",
        "@c$n@W fires a crusher ball at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou zoom up into the air higher than @c$N@W and raise your hand. Charged @rred@W ki pools above "
                "that hand in a large blazing ball. Looking down on @c$N@W you slam your hand into the ball of energy "
                "while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into $S "
                "body!@n",
                "@C$n@W zooms up into the air higher than you and raises $s hand. Charged @rred@W ki pools above that "
                "hand in a large blazing ball. Looking down on YOU $e slams $s hand into the ball of energy while "
                "shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into YOUR body!@n",
                "@C$n@W zooms up into the air higher than @c$N@W and raises $s hand. Charged @rred@W ki pools above "
                "that hand in a large blazing ball. Looking down on @c$N@W $e slams $s hand into the ball of energy "
                "while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into @c$N@W's "
                "body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou zoom up into the air higher than @c$N@W and raise your hand. Charged @rred@W ki pools above "
                "that hand in a large blazing ball. Looking down on @c$N@W you slam your hand into the ball of energy "
                "while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into $S "
                "face!@n",
                "@C$n@W zooms up into the air higher than you and raises $s hand. Charged @rred@W ki pools above that "
                "hand in a large blazing ball. Looking down on YOU $e slams $s hand into the ball of energy while "
                "shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into YOUR face!@n",
                "@C$n@W zooms up into the air higher than @c$N@W and raises $s hand. Charged @rred@W ki pools above "
                "that hand in a large blazing ball. Looking down on @c$N@W $e slams $s hand into the ball of energy "
                "while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into @c$N@W's "
                "face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou zoom up into the air higher than @c$N@W and raise your hand. Charged @rred@W ki pools above "
                "that hand in a large blazing ball. Looking down on @c$N@W you slam your hand into the ball of energy "
                "while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into $S "
                "gut!@n",
                "@C$n@W zooms up into the air higher than you and raises $s hand. Charged @rred@W ki pools above that "
                "hand in a large blazing ball. Looking down on YOU $e slams $s hand into the ball of energy while "
                "shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into YOUR gut!@n",
                "@C$n@W zooms up into the air higher than @c$N@W and raises $s hand. Charged @rred@W ki pools above "
                "that hand in a large blazing ball. Looking down on @c$N@W $e slams $s hand into the ball of energy "
                "while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into @c$N@W's "
                "gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou zoom up into the air higher than @c$N@W and raise your hand. Charged @rred@W ki pools above "
                "that hand in a large blazing ball. Looking down on @c$N@W you slam your hand into the ball of energy "
                "while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into $S "
                "arm!@n",
                "@C$n@W zooms up into the air higher than you and raises $s hand. Charged @rred@W ki pools above that "
                "hand in a large blazing ball. Looking down on YOU $e slams $s hand into the ball of energy while "
                "shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into YOUR arm!@n",
                "@C$n@W zooms up into the air higher than @c$N@W and raises $s hand. Charged @rred@W ki pools above "
                "that hand in a large blazing ball. Looking down on @c$N@W $e slams $s hand into the ball of energy "
                "while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into @c$N@W's "
                "arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou zoom up into the air higher than @c$N@W and raise your hand. Charged @rred@W ki pools above "
                "that hand in a large blazing ball. Looking down on @c$N@W you slam your hand into the ball of energy "
                "while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into $S "
                "leg!@n",
                "@C$n@W zooms up into the air higher than you and raises $s hand. Charged @rred@W ki pools above that "
                "hand in a large blazing ball. Looking down on YOU $e slams $s hand into the ball of energy while "
                "shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into YOUR leg!@n",
                "@C$n@W zooms up into the air higher than @c$N@W and raises $s hand. Charged @rred@W ki pools above "
                "that hand in a large blazing ball. Looking down on @c$N@W $e slams $s hand into the ball of energy "
                "while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into @c$N@W's "
                "leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a crusher ball at $p@W!@n", "@C$n@W fires a crusher ball at $p@W!@n"),
)

BLESSED_HAMMER = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@n!@n",
        "@WYou move quickly and block @C$n's@W @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@n!@n",
        "@C$N@W moves quickly and blocks @c$n's@W @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@n!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W, letting it slam into the "
        "surroundings!@n",
        "@WYou dodge @C$n's@W @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W, letting it slam into the "
        "surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W misses, flying through the air "
        "harmlessly!@n",
        "@C$n@W fires a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W at you, but misses!@n ",
        "@c$n@W fires a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W misses, flying through the air "
        "harmlessly!@n",
        "@C$n@W fires a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W at you, but misses!@n",
        "@c$n@W fires a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WFocusing your attention on @R$N@W, you reach back and form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer "
                "before hurling it with all your might into their chest!@n",
                "@C$n@W narrows $s eyes and focuses $s energy. They reach back to form an @ne@Dt@nh@De@nr@De@na@Dl "
                "@Whammer which they hurl at you with all their @Rmight@W into YOUR chest!@n",
                "@C$n@W narrows their eyes at @c$N@W. $n reaches back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer "
                "which they hurl at @c$N@W with all their might into @c$N@W's chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WFocusing your attention on @R$N@W, you reach back and form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer "
                "before hurling it with all your might into their face!@n",
                "@C$n@W narrows $s eyes and focuses $s energy. They reach back to form an @ne@Dt@nh@De@nr@De@na@Dl "
                "@Whammer which they hurl at you with all their @Rmight@W into YOUR face!@n",
                "@C$n@W narrows their eyes at @c$N@W. $n reaches back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer "
                "which they hurl at @c$N@W with all their might into @c$N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WFocusing your attention on @R$N@W, you reach back and form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer "
                "before hurling it with all your might into their gut!@n",
                "@C$n@W narrows $s eyes and focuses $s energy. They reach back to form an @ne@Dt@nh@De@nr@De@na@Dl "
                "@Whammer which they hurl at you with all their @Rmight@W into YOUR gut!@n",
                "@C$n@W narrows their eyes at @c$N@W. $n reaches back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer "
                "which they hurl at @c$N@W with all their might into @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WFocusing your attention on @R$N@W, you reach back and form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer "
                "before hurling it with all your might into their arm!@n",
                "@C$n@W narrows $s eyes and focuses $s energy. They reach back to form an @ne@Dt@nh@De@nr@De@na@Dl "
                "@Whammer which they hurl at you with all their @Rmight@W into YOUR arm!@n",
                "@C$n@W narrows their eyes at @c$N@W. $n reaches back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer "
                "which they hurl at @c$N@W with all their might into @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WFocusing your attention on @R$N@W, you reach back and form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer "
                "before hurling it with all your might into their leg!@n",
                "@C$n@W narrows $s eyes and focuses $s energy. They reach back to form an @ne@Dt@nh@De@nr@De@na@Dl "
                "@Whammer which they hurl at you with all their @Rmight@W into YOUR leg!@n",
                "@C$n@W narrows their eyes at @c$N@W. $n reaches back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer "
                "which they hurl at @c$N@W with all their might into @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=(
        "@WYou fire a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr at $p@W!@n",
        "@C$n@W fires a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr at $p@W!@n",
    ),
)

DEATHBALL = AttackText(
    dodge=ActMessages(
        "@C$N@W manages to dodge your deathball, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W deathball, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W deathball, letting it slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your deathball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a deathball at you, but misses!@n ",
        "@c$n@W fires a deathball at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your deathball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a deathball at you, but misses!@n",
        "@c$n@W fires a deathball at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise your hand with its index finger extended upwards. Your charged ki begins to pool above "
                "that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous "
                "size as you look down on @c$N@W. You move the hand that formed the attack and point at $M as the "
                "@rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above you follows the movement! It descends on $M and crushes into $S "
                "body before exploding into a massive blast!@n",
                "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool "
                "above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an "
                "enormous size as $e looks down on YOU. @C$n@W moves the hand that formed the attack and points at YOU "
                "as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on YOU and crushes "
                "into YOUR body before exploding into a massive blast!@n",
                "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool "
                "above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an "
                "enormous size as $e looks down on @c$N@W. @C$n@W moves the hand that formed the attack and points at "
                "@c$N@W as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on @c$N@W and "
                "crushes into $S body before exploding into a massive blast!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou raise your hand with its index finger extended upwards. Your charged ki begins to pool above "
                "that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous "
                "size as you look down on @c$N@W. You move the hand that formed the attack and point at $M as the "
                "@rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above you follows the movement! It descends on $M and crushes into $S "
                "head before exploding into a massive blast!@n",
                "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool "
                "above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an "
                "enormous size as $e looks down on YOU. @C$n@W moves the hand that formed the attack and points at YOU "
                "as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on YOU and crushes "
                "into YOUR head before exploding into a massive blast!@n",
                "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool "
                "above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an "
                "enormous size as $e looks down on @c$N@W. @C$n@W moves the hand that formed the attack and points at "
                "@c$N@W as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on @c$N@W and "
                "crushes into $S head before exploding into a massive blast!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise your hand with its index finger extended upwards. Your charged ki begins to pool above "
                "that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous "
                "size as you look down on @c$N@W. You move the hand that formed the attack and point at $M as the "
                "@rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above you follows the movement! It descends on $M and crushes into $S "
                "gut before exploding into a massive blast!@n",
                "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool "
                "above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an "
                "enormous size as $e looks down on YOU. @C$n@W moves the hand that formed the attack and points at YOU "
                "as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on YOU and crushes "
                "into YOUR gut before exploding into a massive blast!@n",
                "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool "
                "above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an "
                "enormous size as $e looks down on @c$N@W. @C$n@W moves the hand that formed the attack and points at "
                "@c$N@W as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on @c$N@W and "
                "crushes into $S gut before exploding into a massive blast!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou raise your hand with its index finger extended upwards. Your charged ki begins to pool above "
                "that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous "
                "size as you look down on @c$N@W. You move the hand that formed the attack and point at $M as the "
                "@rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above you follows the movement! It descends on $M and crushes into $S "
                "arm before exploding into a massive blast!@n",
                "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool "
                "above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an "
                "enormous size as $e looks down on YOU. @C$n@W moves the hand that formed the attack and points at YOU "
                "as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on YOU and crushes "
                "into YOUR arm before exploding into a massive blast!@n",
                "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool "
                "above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an "
                "enormous size as $e looks down on @c$N@W. @C$n@W moves the hand that formed the attack and points at "
                "@c$N@W as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on @c$N@W and "
                "crushes into $S arm before exploding into a massive blast!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou raise your hand with its index finger extended upwards. Your charged ki begins to pool above "
                "that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous "
                "size as you look down on @c$N@W. You move the hand that formed the attack and point at $M as the "
                "@rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above you follows the movement! It descends on $M and crushes into $S "
                "leg before exploding into a massive blast!@n",
                "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool "
                "above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an "
                "enormous size as $e looks down on YOU. @C$n@W moves the hand that formed the attack and points at YOU "
                "as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on YOU and crushes "
                "into YOUR leg before exploding into a massive blast!@n",
                "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool "
                "above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an "
                "enormous size as $e looks down on @c$N@W. @C$n@W moves the hand that formed the attack and points at "
                "@c$N@W as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on @c$N@W and "
                "crushes into $S leg before exploding into a massive blast!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a deathball at $p@W!@n", "@C$n@W fires a deathball at $p@W!@n"),
)

SPIRITBALL = AttackText(
    parry=ActMessages(
        "@C$N@W deflects your Spirit Ball, sending it flying away!@n",
        "@WYou deflect @C$n's@W Spirit Ball sending it flying away!@n",
        "@C$N@W deflects @c$n's@W Spirit Ball sending it flying away!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks the Spirit Ball!@n",
        "@WYou move quickly and block @C$n's@W Spirit Ball!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Spirit Ball!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your Spirit Ball, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Spirit Ball, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Spirit Ball, letting it slam into the surroundings!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your spirit ball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a spirit ball at you, but misses!@n ",
        "@c$n@W fires a spirit ball at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your spirit ball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a spirit ball at you, but misses!@n",
        "@c$n@W fires a spirit ball at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise your palm upward with your arm bent in front of you. Your charged ki slowly begins to "
                "creep up your arm and form a large glowing orb of energy above your upraised palm. With your "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted you move your hand with index and middle fingers pointing at "
                "@c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into $S body, and explodes with a "
                "load roar!@n",
                "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to "
                "creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at "
                "YOU! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at you, slamming into YOUR body, and explodes with a "
                "load roar!@n",
                "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to "
                "creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at "
                "@c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into @c$N@W's body, and explodes with "
                "a load roar!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou raise your palm upward with your arm bent in front of you. Your charged ki slowly begins to "
                "creep up your arm and form a large glowing orb of energy above your upraised palm. With your "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted you move your hand with index and middle fingers pointing at "
                "@c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into $S head, and explodes with a "
                "load roar!@n",
                "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to "
                "creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at "
                "YOU! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at you, slamming into YOUR head, and explodes with a "
                "load roar!@n",
                "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to "
                "creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at "
                "@c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into @c$N@W's head, and explodes with "
                "a load roar!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise your palm upward with your arm bent in front of you. Your charged ki slowly begins to "
                "creep up your arm and form a large glowing orb of energy above your upraised palm. With your "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted you move your hand with index and middle fingers pointing at "
                "@c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into $S gut, and explodes with a load "
                "roar!@n",
                "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to "
                "creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at "
                "YOU! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at you, slamming into YOUR gut, and explodes with a load "
                "roar!@n",
                "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to "
                "creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at "
                "@c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into @c$N@W's gut, and explodes with "
                "a load roar!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou raise your palm upward with your arm bent in front of you. Your charged ki slowly begins to "
                "creep up your arm and form a large glowing orb of energy above your upraised palm. With your "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted you move your hand with index and middle fingers pointing at "
                "@c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into $S arm, and explodes with a load "
                "roar!@n",
                "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to "
                "creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at "
                "YOU! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at you, slamming into YOUR arm, and explodes with a load "
                "roar!@n",
                "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to "
                "creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at "
                "@c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into @c$N@W's arm, and explodes with "
                "a load roar!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou raise your palm upward with your arm bent in front of you. Your charged ki slowly begins to "
                "creep up your arm and form a large glowing orb of energy above your upraised palm. With your "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted you move your hand with index and middle fingers pointing at "
                "@c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into $S leg, and explodes with a load "
                "roar!@n",
                "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to "
                "creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at "
                "YOU! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at you, slamming into YOUR leg, and explodes with a load "
                "roar!@n",
                "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to "
                "creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s "
                "@yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at "
                "@c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into @c$N@W's leg, and explodes with "
                "a load roar!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a spirit ball at $p@W!@n", "@C$n@W fires a spirit ball at $p@W!@n"),
)

KIBALL = AttackText(
    parry=ActMessages(
        "@C$N@W deflects your kiball, sending it flying away!@n",
        "@WYou deflect @C$n's@W kiball sending it flying away!@n",
        "@C$N@W deflects @c$n's@W kiball sending it flying away!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks kiball!@n",
        "@WYou move quickly and block @C$n's@W kiball!@n",
        "@C$N@W moves quickly and blocks @c$n's@W kiball!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your kiball, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W kiball, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W kiball, letting it slam into the surroundings!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your kiball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow kiball at you, but misses!@n",
        "@c$n@W fires a bright yellow kiball at @C$N@W, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou hold out your hand towards @C$N@W, and fire a bright yellow kiball! The kiball slams into $M "
                "quickly and explodes with roaring light!@n",
                "@c$n@W holds out $s hand towards you, and fires a bright yellow kiball! The kiball slams into you "
                "quickly and explodes with roaring light!@n",
                "@c$n@W holds out $s hand towards @C$N@W, and fires a bright yellow kiball! The kiball slams into $M "
                "quickly and explodes with roaring light!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou hold out your hand towards @C$N@W, and fire a bright yellow kiball! The kiball slams into $S "
                "face and explodes, shrouding $S head with smoke!@n",
                "@c$n@W holds out $s hand towards you, and fires a bright yellow kiball! The kiball slams into your "
                "face and explodes, leaving you choking on smoke!@n",
                "@c$n@W holds out $s hand towards @C$N@W, and fires a bright yellow kiball! The kiball slams into $S "
                "face and explodes, shrouding $S head with smoke!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou hold out your hand towards @C$N@W, and fire a bright yellow kiball! The kiball slams into $S "
                "body and explodes with a loud roar!@n",
                "@c$n@W holds out $s hand towards you, and fires a bright yellow kiball! The kiball slams into your "
                "body and explodes with a loud roar!@n",
                "@c$n@W holds out $s hand towards @C$N@W, and fires a bright yellow kiball! The kiball slams into $S "
                "body and explodes with a loud roar!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou hold out your hand towards @C$N@W, and fire a bright yellow kiball! The kiball grazes $S arm "
                "and explodes shortly after!@n",
                "@c$n@W holds out $s hand towards you, and fires a bright yellow kiball! The kiball grazes your arm "
                "and explodes shortly after!@n",
                "@c$n@W holds out $s hand towards @C$N@W, and fires a bright yellow kiball! The kiball grazes $S arm "
                "and explodes shortly after!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou hold out your hand towards @C$N@W, and fire a bright yellow kiball! The kiball grazes $S leg "
                "and explodes shortly after!@n",
                "@c$n@W holds out $s hand towards you, and fires a bright yellow kiball! The kiball grazes your leg "
                "and explodes shortly after!@n",
                "@c$n@W holds out $s hand towards @C$N@W, and fires a bright yellow kiball! The kiball grazes $S leg "
                "and explodes shortly after!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a kiball at $p@W!@n", "@C$n@W fires a kiball at $p@W!@n"),
    at_object_hidden=True,
)
