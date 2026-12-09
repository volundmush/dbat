"""The strikes' texts."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText, Landing
from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

UPPERCUT = AttackText(
    parry=ActMessages(
        "@C$N@W parries your uppercut with a punch of $S own!@n",
        "@WYou parry @C$n's@W uppercut with a punch of your own!@n",
        "@C$N@W parries @c$n's@W uppercut with a punch of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks your uppercut!@n",
        "@WYou move quickly and block @C$n's@W uppercut!@n",
        "@C$N@W moves quickly and blocks @c$n's@W uppercut!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your uppercut!@n",
        "@WYou dodge @C$n's@W uppercut!@n",
        "@C$N@W manages to dodge @c$n's@W uppercut!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your uppercut misses!@n",
        "@C$n@W throws an uppercut at you but somehow misses!@n",
        "@c$n@W throws an uppercut at @C$N@W but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou leap up and launch an uppercut into @C$N's@W body!@n",
                "@C$n@W leaps up and launches an uppercut into your body!@n",
                "@c$n@W leaps up and launches an uppercut into @C$N's@W body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou smash an uppercut into @C$N's@W chin!@n",
                "@C$n@W smashes an uppercut into your chin!@n",
                "@c$n@W smashes an uppercut into @C$N's@W chin!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou uppercut @C$N@W, hitting $M directly in chest!@n",
                "@C$n@W uppercuts you, hitting you directly in the chest!@n",
                "@c$n@W uppercuts @C$N@W, hitting $M directly in the chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYour poorly aimed uppercut hits @C$N@W in the arm!@n",
                "@C$n@W poorly aims an uppercut and hits you in the arm!@n",
                "@c$n@W poorly aims an uppercut and hits @C$N@W in the arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou slam an uppercut into @C$N's@W leg!@n",
                "@C$n@W slams an uppercut into your leg!@n",
                "@c$n@W slams an uppercut into @C$N's@W leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou uppercut $p@W as hard as you can!@n", "@C$n@W uppercuts $p@W extremely hard!@n"),
    at_object_hidden=True,
)

ROUNDHOUSE = AttackText(
    parry=ActMessages(
        "@C$N@W parries your roundhouse with a punch of $S own!@n",
        "@WYou parry @C$n's@W roundhouse with a punch of your own!@n",
        "@C$N@W parries @c$n's@W roundhouse with a punch of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks your roundhouse!@n",
        "@WYou move quickly and block @C$n's@W roundhouse!@n",
        "@C$N@W moves quickly and blocks @c$n's@W roundhouse!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your roundhouse!@n",
        "@WYou dodge @C$n's@W roundhouse!@n",
        "@C$N@W manages to dodge @c$n's@W roundhouse!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your roundhouse misses!@n",
        "@C$n@W throws a roundhouse at you but somehow misses!@n",
        "@c$n@W throws a roundhouse at @C$N@W but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou spin in mid air and land a kick into @C$N's@W body!@n",
                "@C$n@W spins in mid air and lands a kick into your body!@n",
                "@c$n@W spins in mid air and lands a kick into @C$N's@W body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou spin a fierce roundhouse into @C$N's@W gut!@n",
                "@C$n@W spins a fierce roundhouse into your gut!@n",
                "@c$n@W spins a fierce roundhouse into @C$N's@W gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou throw a roundhouse at @C$N@W, hitting $M directly in the neck!@n",
                "@C$n@W throws a roundhouse at you, hitting YOU directly in the neck!@n",
                "@c$n@W throws a roundhouse at @C$N@W, hitting $M directly in the face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYour poorly aimed roundhouse hits @C$N@W in the arm!@n",
                "@C$n@W poorly aims a roundhouse and hits you in the arm!@n",
                "@c$n@W poorly aims a roundhouse and hits @C$N@W in the arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou slam a roundhouse into @C$N's@W leg!@n",
                "@C$n@W slams a roundhouse into your leg!@n",
                "@c$n@W slams a roundhouse into @C$N's@W leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou roundhouse $p@W as hard as you can!@n", "@C$n@W roundhouses $p@W extremely hard!@n"),
    at_object_hidden=True,
)

ELBOW = AttackText(
    parry=ActMessages(
        "@C$N@W parries your elbow with an elbow of $S own!@n",
        "@WYou parry @C$n's@W elbow with one of your own!@n",
        "@C$N@W parries @c$n's@W elbow with an elbow of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W blocks your elbow strike!@n",
        "@WYou block @C$n's@W elbow strike!@n",
        "@C$N@W blocks @c$n's@W elbow strike!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W dodges your elbow strike!@n",
        "@WYou dodge @C$n's@W elbow strike!@n",
        "@C$N@W dodges @c$n's@W elbow strike!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it, your elbow strike misses!@n",
        "@C$n@W throws an elbow strike at you, but thankfully misses!@n",
        "@c$n@W throws an elbow strike at @C$N@W, but misses!@n",
        True,
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it, your elbow strike misses!@n",
        "@C$n@W throws an elbow strike at you, but thankfully misses!@n",
        "@c$n@W throws an elbow strike at @C$N@W, but misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou slam your elbow into @C$N's@W body!@n",
                "@C$n@W slams $s elbow into your body!@n",
                "@c$n@W slams $s elbow into @C$N's@W body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou slam your elbow into @C$N's@W face!@n",
                "@C$n@W slams $s elbow into your face!@n",
                "@c$n@W slams $s elbow into @C$N's@W face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou land your elbow against @C$N's@W gut!@n",
                "@C$n@W lands $s elbow against your gut!@n",
                "@C$n@W lands $s elbow against @C$N's@W gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou land your elbow against @C$N's@W leg!@n",
                "@C$n@W lands $s elbow against your leg!@n",
                "@C$n@W lands $s elbow against @C$N's@W leg!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou land your elbow against @C$N's@W arm!@n",
                "@C$n@W lands $s elbow against your arm!@n",
                "@C$n@W lands $s elbow against @C$N's@W arm!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou elbow strike $p@W as hard as you can!@n", "@C$n@W elbow strikes $p@W extremely hard!@n"),
    at_object_hidden=True,
)

KICK = AttackText(
    parry=ActMessages(
        "@C$N@W parries your kick with a kick of $S own!@n",
        "@WYou parry @C$n's@W kick with one of your own!@n",
        "@C$N@W parries @c$n's@W kick with a kick of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W blocks your kick!@n", "@WYou block @C$n's@W kick!@n", "@C$N@W blocks @c$n's@W kick!@n", True
    ),
    dodge=ActMessages(
        "@C$N@W dodges your kick!@n", "@WYou dodge @C$n's@W kick!@n", "@C$N@W dodges @c$n's@W kick!@n", True
    ),
    miss=ActMessages(
        "@WYou can't believe it, your kick misses!@n",
        "@C$n@W throws a kick at you, but thankfully misses!@n",
        "@c$n@W throws a kick at @C$N@W, but misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou slam your foot into @C$N's@W body!@n",
                "@C$n@W slams $s foot into your body!@n",
                "@c$n@W slams $s foot into @C$N's@W body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou slam your foot into @C$N's@W face!@n",
                "@C$n@W slams $s foot into your face!@n",
                "@c$n@W slams $s foot into @C$N's@W face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou land your foot against @C$N's@W gut!@n",
                "@C$n@W lands $s foot against your gut!@n",
                "@C$n@W lands $s foot against @C$N's@W gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou land your foot against @C$N's@W leg!@n",
                "@C$n@W lands $s foot against your leg!@n",
                "@C$n@W lands $s foot against @C$N's@W leg!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou land your foot against @C$N's@W arm!@n",
                "@C$n@W lands $s foot against your arm!@n",
                "@C$n@W lands $s foot against @C$N's@W arm!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou kick $p@W as hard as you can!@n", "@C$n@W kicks $p@W extremely hard!@n"),
    at_object_hidden=True,
)

KNEE = AttackText(
    parry=ActMessages(
        "@C$N@W parries your knee with a knee of $S own!@n",
        "@WYou parry @C$n's@W knee with one of your own!@n",
        "@C$N@W parries @c$n's@W knee with a knee of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W blocks your knee strike!@n",
        "@WYou block @C$n's@W knee strike!@n",
        "@C$N@W blocks @c$n's@W knee strike!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W dodges your knee strike!@n",
        "@WYou dodge @C$n's@W knee strike!@n",
        "@C$N@W dodges @c$n's@W knee strike!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it, your knee strike misses!@n",
        "@C$n@W throws a knee strike at you, but thankfully misses!@n",
        "@c$n@W throws a knee strike at @C$N@W, but misses!@n",
        True,
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it, your  knee strike misses!@n",
        "@C$n@W throws a knee strike at you, but thankfully misses!@n",
        "@c$n@W throws a knee strike at @C$N@W, but misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou slam your knee into @C$N's@W body!@n",
                "@C$n@W slams $s knee into your body!@n",
                "@c$n@W slams $s knee into @C$N's@W body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou slam your knee into @C$N's@W face!@n",
                "@C$n@W slams $s knee into your face!@n",
                "@c$n@W slams $s knee into @C$N's@W face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou land your knee against @C$N's@W gut!@n",
                "@C$n@W lands $s knee against your gut!@n",
                "@C$n@W lands $s knee against @C$N's@W gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou land your knee against @C$N's@W leg!@n",
                "@C$n@W lands $s knee against your leg!@n",
                "@C$n@W lands $s knee against @C$N's@W leg!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou land your knee against @C$N's@W arm!@n",
                "@C$n@W lands $s knee against your arm!@n",
                "@C$n@W lands $s knee against @C$N's@W arm!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou knee strike $p@W as hard as you can!@n", "@C$n@W knee strikes $p@W extremely hard!@n"),
    at_object_hidden=True,
)

PUNCH = AttackText(
    parry=ActMessages(
        "@C$N@W parries your punch with a punch of $S own!@n",
        "@WYou parry @C$n's@W punch with a punch of your own!@n",
        "@C$N@W parries @c$n's@W punch with a punch of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks your punch!@n",
        "@WYou move quickly and block @C$n's@W punch!@n",
        "@C$N@W moves quickly and blocks @c$n's@W punch!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your punch!@n",
        "@WYou dodge @C$n's@W punch!@n",
        "@C$N@W manages to dodge @c$n's@W punch!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your punch misses!@n",
        "@C$n@W throws a punch at you but somehow misses!@n",
        "@c$n@W throws a punch at @C$N@W but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou slam your fist into @C$N's@W body!@n",
                "@C$n@W slams $s fist into your body!@n",
                "@c$n@W slams $s fist into @C$N's@W body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou slam your fist into @C$N's@W face!@n",
                "@C$n@W slams $s fist into your face!@n",
                "@c$n@W slams $s fist into @C$N's@W face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou punch @C$N@W directly in the gut!@n",
                "@C$n@W punches you directly in the gut!@n",
                "@c$n@W punches @C$N@W directly in the gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou punch @C$N@W in the arm!@n",
                "@C$n@W punches you in the arm!@n",
                "@c$n@W punches @C$N@W in the arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou punch @C$N@W in the leg!@n",
                "@C$n@W punches you in the leg!@n",
                "@c$n@W punches @C$N@W in the arm!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou punch $p@W as hard as you can!@n", "@C$n@W punches $p@W extremely hard!@n"),
    at_object_hidden=True,
)

HEELDROP = AttackText(
    parry=ActMessages(
        "@C$N@W parries your heeldrop with a punch of $S own!@n",
        "@WYou parry @C$n's@W heeldrop with a punch of your own!@n",
        "@C$N@W parries @c$n's@W heeldrop with a punch of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks your heeldrop!@n",
        "@WYou move quickly and block @C$n's@W heeldrop!@n",
        "@C$N@W moves quickly and blocks @c$n's@W heeldrop!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your heeldrop!@n",
        "@WYou dodge @C$n's@W heeldrop!@n",
        "@C$N@W manages to dodge @c$n's@W heeldrop!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your heeldrop misses!@n",
        "@C$n@W moves to heeldrop you, but misses!@n",
        "@c$n@W moves to heeldrop @C$N@W, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou disappear, appearing above @C$N@W you spin and heeldrop $M in the face!@n",
                "@C$n@W disappears, only to appear above you, spinning quickly and heeldropping you in the face!@n",
                "@c$n@W disappears, only to appear above @C$N@W, spinning quickly and heeldropping $M in the face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou disappear, reappearing in front of @C$N@W, you flip upside down and slam your heel into the top "
                "of $S head!@n",
                "@C$n@W disappears, reappearing in front of you, $e flips upside down and slams $s heel into the top "
                "of your head!@n",
                "@c$n@W disappears, reappearing in front of @C$N@W, $e flips upside down and slams $s heel into the "
                "top of @C$N@W's head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou fly at @C$N@W, heeldropping $S gut as you fly!@n",
                "@C$n@W flies at you, heeldropping your gut as $e flies!@n",
                "@c$n@W flies at @C$N@W, heeldropping $S gut as $e flies!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou heeldrop @C$N@W, hitting $M in the arm!@n",
                "@C$n@W heeldrops you, hitting you in the arm!@n",
                "@c$n@W heeldrops @C$N@W, hitting $M in the arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou heeldrop @C$N's@W leg!@n",
                "@C$n@W heeldrops your leg!@n",
                "@c$n@W heeldrops @C$N's@W leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou heeldrop $p@W as hard as you can!@n", "@C$n@W heeldrops $p@W extremely hard!@n"),
    at_object_hidden=True,
)

SLAM = AttackText(
    parry=ActMessages(
        "@C$N@W parries your slam with a punch of $S own!@n",
        "@WYou parry @C$n's@W slam with a punch of your own!@n",
        "@C$N@W parries @c$n's@W slam with a punch of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks your slam!@n",
        "@WYou move quickly and block @C$n's@W slam!@n",
        "@C$N@W moves quickly and blocks @c$n's@W slam!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your slam!@n",
        "@WYou dodge @C$n's@W slam!@n",
        "@C$N@W manages to dodge @c$n's@W slam!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your slam misses!@n",
        "@C$n@W moves to slam you with both $s fists, but misses!@n",
        "@c$n@W moves to slam @C$N@W with both $s fists, but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou disappear, appearing above @C$N@W and slam a double fisted blow into $M!@n",
                "@C$n@W disappears, only to appear above you, slamming a double fisted blow into you!@n",
                "@c$n@W disappears, only to appear above @C$N@W, slamming a double fisted blow into $M!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou disappear, reappearing in front of @C$N@W, you grab $M! Spinning you send $M flying into the "
                "ground!@n",
                "@C$n@W disappears, reappearing in front of you, and $e grabs you! Spinning quickly $e sends you "
                "flying into the ground!@n",
                "@c$n@W disappears, reappearing in front of @C$N@W, and grabs $M! Spinning quickly $e sends $M flying "
                "into the ground!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou fly at @C$N@W, slamming both your fists into $S gut as you fly!@n",
                "@C$n@W flies at you, slamming both $s fists into your gut as $e flies!@n",
                "@c$n@W flies at @C$N@W, slamming both $s fists into $S gut as $e flies!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou slam both your fists into @C$N@W, hitting $M in the arm!@n",
                "@C$n@W slams both $s fists into you, hitting you in the arm!@n",
                "@c$n@W slams both $s fists into @C$N@W, hitting $M in the arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou slam both your fists into @C$N's@W leg!@n",
                "@C$n@W slams both $s fists into your leg!@n",
                "@c$n@W slams both $s fists into @C$N's@W leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou slam $p@W as hard as you can!@n", "@C$n@W slams $p@W extremely hard!@n"),
    at_object_hidden=True,
)

TAILWHIP = AttackText(
    parry=ActMessages(
        "@C$N@W parries your tailwhip with a punch of $S own!@n",
        "@WYou parry @C$n's@W tailwhip with a punch of your own!@n",
        "@C$N@W parries @c$n's@W tailwhip with a punch of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks your tailwhip!@n",
        "@WYou move quickly and block @C$n's@W tailwhip!@n",
        "@C$N@W moves quickly and blocks @c$n's@W tailwhip!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your tailwhip!@n",
        "@WYou dodge @C$n's@W tailwhip!@n",
        "@C$N@W manages to dodge @c$n's@W tailwhip!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your tailwhip misses!@n",
        "@C$n@W throws a tailwhip at you but somehow misses!@n",
        "@c$n@W throws a tailwhip at @C$N@W but somehow misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou spin to swing your tail and slam it into @c$N@W's body!@n",
                "@C$n@W spins to swing $s tail and slams it into YOUR body!@n",
                "@C$n@W spins to swing $s tail and slams it into @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou flip forward and slam your tail into the top of @c$N@W's head brutally!@n",
                "@C$n@W flips forward and slams $s tail into the top of YOUR head brutally!@n",
                "@C$n@W flips forward and slams $s tail into the top of @c$N@W's head brutally!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou swing your tail and manage to slam it into @c$N@W's gut!@n",
                "@C$n@W swings $s tail and manages to slam it into YOUR gut!@n",
                "@C$n@W swings $s tail and manages to slam it into @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou swing your tail and manage to slam it into @c$N@W's arm!@n",
                "@C$n@W swings $s tail and manages to slam it into YOUR arm!@n",
                "@C$n@W swings $s tail and manages to slam it into @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou swing your tail and manage to slam it into @c$N@W's leg!@n",
                "@C$n@W swings $s tail and manages to slam it into YOUR leg!@n",
                "@C$n@W swings $s tail and manages to slam it into @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou tailwhip $p@W as hard as you can!@n", "@C$n@W tailwhips $p@W extremely hard!@n"),
    at_object_hidden=True,
)

HEADBUTT = AttackText(
    parry=ActMessages(
        "@C$N@W parries your headbutt with an attack of $S own!@n",
        "@WYou parry @C$n's@W headbutt with an attack of your own!@n",
        "@C$N@W parries @c$n's@W headbutt with an attack of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W blocks your headbutt!@n", "@WYou block @C$n's@W headbutt!@n", "@C$N@W blocks @c$n's@W headbutt!@n", True
    ),
    dodge=ActMessages(
        "@C$N@W dodges your headbutt!@n", "@WYou dodge @C$n's@W headbutt!@n", "@C$N@W dodges @c$n's@W headbutt!@n", True
    ),
    miss=ActMessages(
        "@WYou can't believe it, your headbutt misses!@n",
        "@C$n@W throws a headbutt at you, but thankfully misses!@n",
        "@c$n@W throws a headbutt at @C$N@W, but misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou grab @c$N@W by the shoulders and slam your head into $S chest!@n",
                "@C$n@W grabs YOU by the shoulders and slams $s head into YOUR chest!@n",
                "@C$n@W grabs @c$N@W by the shoulders and slams $s head into @c$N's@W chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou grab @c$N@W by the shoulders and slam your head into $S face!@n",
                "@C$n@W grabs YOU by the shoulders and slams $s head into YOUR face!@n",
                "@C$n@W grabs @c$N@W by the shoulders and slams $s head into @c$N's@W face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou grab @c$N@W by the shoulders and slam your head into $S chest!@n",
                "@C$n@W grabs YOU by the shoulders and slams $s head into YOUR chest!@n",
                "@C$n@W grabs @c$N@W by the shoulders and slams $s head into @c$N's@W chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou grab @c$N@W and barely manage to slam your head into $S leg!@n",
                "@C$n@W grabs YOU and barely manages to slam $s head into YOUR leg!@n",
                "@C$n@W grabs @c$N@W and barely manages to slam $s head into @c$N's@W leg!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou grab @c$N@W and barely manage to slam your head into $S arm!@n",
                "@C$n@W grabs YOU and barely manages to slam $s head into YOUR arm!@n",
                "@C$n@W grabs @c$N@W and barely manages to slam $s head into @c$N's@W arm!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou headbutt $p@W as hard as you can!@n", "@C$n@W headbutt $p@W extremely hard!@n"),
    at_object_hidden=True,
)

BASH = AttackText(
    parry=ActMessages(
        "@C$N@W parries your bash with an attack of $S own!@n",
        "@WYou parry @C$n's@W bash with an attack of your own!@n",
        "@C$N@W parries @c$n's@W bash with an attack of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W blocks your bash!@n", "@WYou block @C$n's@W bash!@n", "@C$N@W blocks @c$n's@W bash!@n", True
    ),
    dodge=ActMessages(
        "@C$N@W dodges your bash!@n", "@WYou dodge @C$n's@W bash!@n", "@C$N@W dodges @c$n's@W bash!@n", True
    ),
    miss=ActMessages(
        "@WYou can't believe it, your bash misses!@n",
        "@C$n@W throws a bash at you, but thankfully misses!@n",
        "@c$n@W throws a bash at @C$N@W, but misses!@n",
        True,
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WBending over slightly you aim your body at @c$N@W and instantly launch yourself toward $M at full "
                "speed! You slam into $S body with a crashing impact!@n",
                "@C$n@W bends over slightly aiming $s body at YOU and then instantly launches $mself toward YOU at "
                "full speed! @C$n@W slams into YOUR body with a crashing impact!@n",
                "@C$n@W bends over slightly aiming $s body at @c$N@W and then instantly launches $mself toward $M at "
                "full speed! @C$n@W slams into $S body with a crashing impact!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WBending over slightly you aim your body at @c$N@W and instantly launch yourself toward $M at full "
                "speed! You slam into $S head with a crashing impact!@n",
                "@C$n@W bends over slightly aiming $s body at YOU and then instantly launches $mself toward YOU at "
                "full speed! @C$n@W slams into YOUR head with a crashing impact!@n",
                "@C$n@W bends over slightly aiming $s body at @c$N@W and then instantly launches $mself toward $M at "
                "full speed! @C$n@W slams into $S head with a crashing impact!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WBending over slightly you aim your body at @c$N@W and instantly launch yourself toward $M at full "
                "speed! You slam into $S gut with a crashing impact!@n",
                "@C$n@W bends over slightly aiming $s body at YOU and then instantly launches $mself toward YOU at "
                "full speed! @C$n@W slams into YOUR gut with a crashing impact!@n",
                "@C$n@W bends over slightly aiming $s body at @c$N@W and then instantly launches $mself toward $M at "
                "full speed! @C$n@W slams into $S gut with a crashing impact!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WBending over slightly you aim your body at @c$N@W and instantly launch yourself toward $M at full "
                "speed! You slam into $S leg with a crashing impact!@n",
                "@C$n@W bends over slightly aiming $s body at YOU and then instantly launches $mself toward YOU at "
                "full speed! @C$n@W slams into YOUR leg with a crashing impact!@n",
                "@C$n@W bends over slightly aiming $s body at @c$N@W and then instantly launches $mself toward $M at "
                "full speed! @C$n@W slams into $S leg with a crashing impact!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WBending over slightly you aim your body at @c$N@W and instantly launch yourself toward $M at full "
                "speed! You slam into $S arm with a crashing impact!@n",
                "@C$n@W bends over slightly aiming $s body at YOU and then instantly launches $mself toward YOU at "
                "full speed! @C$n@W slams into YOUR arm with a crashing impact!@n",
                "@C$n@W bends over slightly aiming $s body at @c$N@W and then instantly launches $mself toward $M at "
                "full speed! @C$n@W slams into $S arm with a crashing impact!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou bash $p@W as hard as you can!@n", "@C$n@W bash $p@W extremely hard!@n"),
    at_object_hidden=True,
)

SLAM_CRATER = ActMessages(
    "@W$N@W slams into the ground forming a large crater with $S body!@n",
    "@WYou slam into the ground forming a large crater with your body!@n",
    "@W$N@W slams into the ground forming a large crater with $S body!@n",
    True,
)

ROGAFUFUKEN = AttackText(
    parry=ActMessages(
        "@C$N@W parries your rogafufuken with a punch of $s own!@n",
        "@WYou parry @C$n's@W rogafufuken with a punch of your own!@n",
        "@C$N@W parries @c$n's@W rogafufuken with a punch of $s own!@n",
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks your rogafufuken!@n",
        "@WYou move quickly and block @C$n's@W rogafufuken!@n",
        "@C$N@W moves quickly and blocks @c$n's@W rogafufuken!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your rogafufuken!@n",
        "@WYou dodge @C$n's@W rogafufuken!@n",
        "@C$N@W manages to dodge @c$n's@W rogafufuken!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your rogafufuken misses!@n",
        "@C$n@W fires a rogafufuken at you, but misses!@n ",
        "@c$n@W fires a rogafufuken at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your rogafufuken misses!@n",
        "@C$n@W fires a rogafufuken at you, but misses!@n",
        "@c$n@W fires a rogafufuken at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou pour your charged energy into your hands and feet. A @rr@Re@wd@W glow trails behind the "
                "movements of either as you leap towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. You "
                "unleash a flurry of hand strikes on @c$N@W's body!@n",
                "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements "
                "of either as $e leaps towards YOU while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a "
                "flurry of hand strikes on YOUR body!@n",
                "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements "
                "of either as $e leaps towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a "
                "flurry of hand strikes on @c$N@W's body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou pour your charged energy into your hands and feet. A @rr@Re@wd@W glow trails behind the "
                "movements of either as you leap towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. You "
                "unleash a flurry of hand strikes on @c$N@W's face!@n",
                "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements "
                "of either as $e leaps towards YOU while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a "
                "flurry of hand strikes on YOUR face!@n",
                "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements "
                "of either as $e leaps towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a "
                "flurry of hand strikes on @c$N@W's face!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou pour your charged energy into your hands and feet. A @rr@Re@wd@W glow trails behind the "
                "movements of either as you leap towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. You "
                "unleash a flurry of hand strikes on @c$N@W's gut!@n",
                "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements "
                "of either as $e leaps towards YOU while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a "
                "flurry of hand strikes on YOUR gut!@n",
                "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements "
                "of either as $e leaps towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a "
                "flurry of hand strikes on @c$N@W's gut!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou pour your charged energy into your hands and feet. A @rr@Re@wd@W glow trails behind the "
                "movements of either as you leap towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. You "
                "unleash a flurry of hand strikes on @c$N@W's arm!@n",
                "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements "
                "of either as $e leaps towards YOU while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a "
                "flurry of hand strikes on YOUR arm!@n",
                "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements "
                "of either as $e leaps towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a "
                "flurry of hand strikes on @c$N@W's arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou pour your charged energy into your hands and feet. A @rr@Re@wd@W glow trails behind the "
                "movements of either as you leap towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. You "
                "unleash a flurry of hand strikes on @c$N@W's leg!@n",
                "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements "
                "of either as $e leaps towards YOU while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a "
                "flurry of hand strikes on YOUR leg!@n",
                "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements "
                "of either as $e leaps towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a "
                "flurry of hand strikes on @c$N@W's leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire a rogafufuken at $p@W!@n", "@C$n@W fires a rogafufuken at $p@W!@n"),
)
