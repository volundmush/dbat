"""The texts of blows with weapons."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText
from dbat.net.messages import ActMessages

# Each style's hits, by Mark (typos and all)
SLASHING = (
    ActMessages(
        "@WYou slash @C$N@W across the stomach!@n",
        "@c$n@W slashes you across the stomach!@n",
        "@c$n@W slashes @C$N@W across the stomach!@n",
        True,
    ),
    ActMessages(
        "@WYou slash @C$N@W across the arm!@n",
        "@c$n@W slashes you across the arm!@n",
        "@c$n@W slashes @C$N@W across the arm!@n",
        True,
    ),
    ActMessages(
        "@WYou slash @C$N@W across the leg!@n",
        "@c$n@W slashes you across the leg!@n",
        "@c$n@W slashes @C$N@W across the leg!@n",
        True,
    ),
    ActMessages(
        "@WYou slash @C$N@W across the face!@n",
        "@c$n@W slashes you across the face!@n",
        "@c$n@W slashes @C$N@W across the face!@n",
        True,
    ),
    ActMessages(
        "@WYou slash @C$N@W across the chest!@n",
        "@c$n@W slashes you across the chest!@n",
        "@c$n@W slashes @C$N@W across the chest!@n",
        True,
    ),
)
PIERCING_MAIN = (
    ActMessages(
        "@WYou pierce @C$N's@W stomach!@n", "@c$n@W pierces your stomach!@n", "@c$n@W pierces @C$N's@W stomach!@n", True
    ),
    ActMessages("@WYou pierce @C$N's@W arm!@n", "@c$n@W pierces your arm!@n", "@c$n@W pierces @C$N's@W arm!@n", True),
    ActMessages("@WYou pierce @C$N's@W leg!@n", "@c$n@W pierces your leg!@n", "@c$n@W pierces @C$N's@W leg!@n", True),
    ActMessages(
        "@WYou pierce @C$N's@W face!@n", "@c$n@W pierces your face!@n", "@c$n@W pierces @C$N's@W face!@n", True
    ),
    ActMessages(
        "@WYou pierce @C$N's@W chest!@n", "@c$n@W pierces your chest!@n", "@c$n@W pierces @C$N's@W chest!@n", True
    ),
)
PIERCING_OFF = (
    ActMessages(
        "@WYou pierce @C$N's@W stomach!@n", "@c$n@W pierces your stomach!@n", "@c$n@W pierces @C$N's@W stomach!@n", True
    ),
    ActMessages("@WYou pierce @C$N's@W arm!@n", "@c$n@W pierces your arm!@n", "@c$n@W pierces @C$N'@W arm!@n", True),
    ActMessages("@WYou pierce @C$N's@W leg!@n", "@c$n@W pierces your leg!@n", "@c$n@W pierces @C$N's@W leg!@n", True),
    ActMessages(
        "@WYou pierce @C$N's@W face!@n", "@c$n@W pierces your face!@n", "@c$n@W pierces @C$N's@W face!@n", True
    ),
    ActMessages(
        "@WYou pierce @C$N's@W chest!@n", "@c$n@W pierces your chest!@n", "@c$n@W pierces @C$N's@W chest!@n", True
    ),
)
CRUSHING_MAIN = (
    ActMessages(
        "@WYou crush @C$N's@W chest!@n", "@c$n@W crushes your chest!@n", "@c$n@W crushes @C$N's@W chest@n", True
    ),
    ActMessages("@WYou crush @C$N's@W arm!@n", "@c$n@W crushes your arm!@n", "@c$n@W crushes @C$N's@W arm!@n", True),
    ActMessages("@WYou crush @C$N's@W leg!@n", "@c$n@W crushes your leg!@n", "@c$n@W crushes @C$N's@W leg!@n", True),
    ActMessages(
        "@WYou crush @C$N@W in the face!@n",
        "@c$n@W crushes you in the face!@n",
        "@c$n@W crushes @C$N@W in the face!@n",
        True,
    ),
    ActMessages(
        "@WYou crush @C$N's@W stomach!@n", "@c$n@W crushes your stomach!@n", "@c$n@W crushes @C$N's@W stomach@n", True
    ),
)
CRUSHING_OFF = (
    ActMessages(
        "@WYou crush @C$N's@W stomach!@n", "@c$n@W crushes your stomach!@n", "@c$n@W crushes @C$N's@W stomach!@n", True
    ),
    ActMessages("@WYou crush @C$N's@W arm!@n", "@c$n@W crushes your arm!@n", "@c$n@W crushes @C$N's@W arm!@n", True),
    ActMessages("@WYou crush @C$N's@W leg!@n", "@c$n@W crushes your leg!@n", "@c$n@W crushes @C$N's@W leg!@n", True),
    ActMessages("@WYou crush @C$N's@W face!@n", "@c$n@W crushes your face!@n", "@c$n@W crushes @C$N'@W face!@n", True),
    ActMessages(
        "@WYou crush @C$N's@W chest!@n", "@c$n@W crushes your chest!@n", "@c$n@W crushes @C$N's@W chest!@n", True
    ),
)
STABBING_MAIN = (
    ActMessages("@WYou stab @C$N's@W chest!@n", "@c$n@W stabs your chest!@n", "@c$n@W stabs @C$N's@W chest!@n", True),
    ActMessages("@WYou stab @C$N's@W arm!@n", "@c$n@W stabs your arm!@n", "@c$n@W stabs @C$N's@W arm!@n", True),
    ActMessages("@WYou stab @C$N's@W leg!@n", "@c$n@W stabs your leg!@n", "@c$n@W stabs @C$N's@W leg!@n", True),
    ActMessages(
        "@WYou stab @C$N@W in the face!@n",
        "@c$n@W stabs you in the face!@n",
        "@c$n@W stabs @C$N@W in the face!@n",
        True,
    ),
    ActMessages(
        "@WYou stab @C$N's@W stomach!@n", "@c$n@W stabs your stomach!@n", "@c$n@W stabs @C$N's@W stomach@n", True
    ),
)
STABBING_OFF = (
    ActMessages(
        "@WYou stab @C$N's@W stomach!@n", "@c$n@W stabs your stomach!@n", "@c$n@W stabs @C$N's@W stomach!@n", True
    ),
    ActMessages("@WYou stab @C$N's@W arm!@n", "@c$n@W stabs your arm!@n", "@c$n@W stabs @C$N's@W arm!@n", True),
    ActMessages("@WYou stab @C$N's@W leg!@n", "@c$n@W stabs your leg!@n", "@c$n@W stabs @C$N's@W leg!@n", True),
    ActMessages("@WYou stab @C$N's@W face!@n", "@c$n@W stabs your face!@n", "@c$n@W stabs @C$N'@W face!@n", True),
    ActMessages("@WYou stab @C$N's@W chest!@n", "@c$n@W stabs your chest!@n", "@c$n@W stabs @C$N's@W chest!@n", True),
)
SHOOTING_MAIN = (
    ActMessages(
        "@WYou blast @C$N's@W chest!@n", "@c$n@W blasts your chest!@n", "@c$n@W blasts @C$N's@W chest!@n", True
    ),
    ActMessages("@WYou blast @C$N's@W arm!@n", "@c$n@W blasts your arm!@n", "@c$n@W blasts @C$N's@W arm!@n", True),
    ActMessages("@WYou blast @C$N's@W leg!@n", "@c$n@W blasts your leg!@n", "@c$n@W blasts @C$N's@W leg!@n", True),
    ActMessages(
        "@WYou blast @C$N@W in the face!@n",
        "@c$n@W blasts you in the face!@n",
        "@c$n@W blasts @C$N@W in the face!@n",
        True,
    ),
    ActMessages(
        "@WYou blast @C$N's@W stomach!@n", "@c$n@W blasts your stomach!@n", "@c$n@W blasts @C$N's@W stomach@n", True
    ),
)
SHOOTING_OFF = (
    ActMessages(
        "@WYou blast @C$N's@W stomach!@n", "@c$n@W blasts your stomach!@n", "@c$n@W blasts @C$N's@W stomach!@n", True
    ),
    ActMessages("@WYou blast @C$N's@W arm!@n", "@c$n@W blasts your arm!@n", "@c$n@W blasts @C$N's@W arm!@n", True),
    ActMessages("@WYou blast @C$N's@W leg!@n", "@c$n@W blasts your leg!@n", "@c$n@W blasts @C$N's@W leg!@n", True),
    ActMessages("@WYou blast @C$N's@W face!@n", "@c$n@W blasts your face!@n", "@c$n@W blasts @C$N'@W face!@n", True),
    ActMessages(
        "@WYou blast @C$N's@W chest!@n", "@c$n@W blasts your chest!@n", "@c$n@W blasts @C$N's@W chest!@n", True
    ),
)
BRAWLING_MAIN = (
    ActMessages(
        "@WYou whack @C$N's@W chest!@n", "@c$n@W whacks your chest!@n", "@c$n@W whacks @C$N's@W chest!@n", True
    ),
    ActMessages("@WYou whack @C$N's@W arm!@n", "@c$n@W whacks your arm!@n", "@c$n@W whacks @C$N's@W arm!@n", True),
    ActMessages("@WYou whack @C$N's@W leg!@n", "@c$n@W whacks your leg!@n", "@c$n@W whacks @C$N's@W leg!@n", True),
    ActMessages(
        "@WYou whack @C$N@W in the face!@n",
        "@c$n@W whacks you in the face!@n",
        "@c$n@W whacks @C$N@W in the face!@n",
        True,
    ),
    ActMessages(
        "@WYou whack @C$N's@W stomach!@n", "@c$n@W whacks your stomach!@n", "@c$n@W whacks @C$N's@W stomach@n", True
    ),
)
BRAWLING_OFF = (
    ActMessages(
        "@WYou whack @C$N's@W stomach!@n", "@c$n@W whacks your stomach!@n", "@c$n@W whacks @C$N's@W stomach!@n", True
    ),
    ActMessages("@WYou whack @C$N's@W arm!@n", "@c$n@W whacks your arm!@n", "@c$n@W whacks @C$N's@W arm!@n", True),
    ActMessages("@WYou whack @C$N's@W leg!@n", "@c$n@W whacks your leg!@n", "@c$n@W whacks @C$N's@W leg!@n", True),
    ActMessages("@WYou whack @C$N's@W face!@n", "@c$n@W whacks your face!@n", "@c$n@W whacks @C$N'@W face!@n", True),
    ActMessages(
        "@WYou whack @C$N's@W chest!@n", "@c$n@W whacks your chest!@n", "@c$n@W whacks @C$N's@W chest!@n", True
    ),
)

WEAPON = AttackText(
    parry=ActMessages(
        "@C$N@W intercepts and parries your attack with $S own!@n",
        "@WYou intercept and parry @C$n's@W attack with one of your own!@n",
        "@C$N@W intercepts and parries @c$n's@W attack with one of $S own!@n",
        True,
    ),
    block=ActMessages(
        "@C$N@W moves quickly and blocks your attack!@n",
        "@WYou move quickly and block @C$n's@W attack!@n",
        "@C$N@W moves quickly and blocks @c$n's@W attack!@n",
        True,
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your attack!@n",
        "@WYou dodge @C$n's@W attack!@n",
        "@C$N@W manages to dodge @c$n's@W attack!@n",
        True,
    ),
    miss=ActMessages(
        "@WYou can't believe it but your attack misses!@n",
        "@C$n@W moves to attack you, but misses!@n",
        "@c$n@W moves to attack @C$N@W, but somehow misses!@n",
        True,
    ),
    at_object=("@WYou attack $p@W as hard as you can!@n", "@C$n@W attacks $p@W extremely hard!@n"),
    at_object_hidden=True,
)

FIRESHIELD_BURNS = ActMessages(
    "@c$N's@W fireshield burns your weapon!@n",
    "@C$n's@W weapon is burned by your fireshield!@n",
    "@c$n's@W weapon is burned by @C$N's@W fireshield!@n",
    True,
)

WEAPON_HANDLED = (
    "@GYour superior handling prevents @C$p@G from being damaged.@n",
    "@g$n's@G superior handling prevents @C$p@G from being damaged.@n",
)

WEAPON_SHATTERS = ActMessages(
    "@RYour @C$p@R shatters on @r$N's@R body!@n",
    "@r$n's@R @C$p@R shatters on YOUR body!@n",
    "@r$n's@R @C$p@R shatters on @r$N's@R body!@n",
    True,
)

WEAPON_CRACKS = ActMessages(
    "@RYour @C$p@R cracks loudly from striking @r$N's@R body!@n",
    "@r$n's@R @C$p@R cracks loudly from striking YOUR body!@n",
    "@r$n's@R @C$p@R cracks loudly from striking @r$N's@R body!@n",
    True,
)

WEAPON_CHIPS = ActMessages(
    "@RYour @C$p@R chips from striking @r$N's@R body!@n",
    "@r$n's@R @C$p@R cracks from striking YOUR body!@n",
    "@r$n's@R @C$p@R cracks from striking @r$N's@R body!@n",
    True,
)

WEAPON_PIECE = ActMessages(
    "@RYour @C$p@R loses a piece from striking @r$N's@R body!@n",
    "@r$n's@R @C$p@R loses a piece from striking YOUR body!@n",
    "@r$n's@R @C$p@R loses a piece from striking @r$N's@R body!@n",
    True,
)

WEAPON_NICK = ActMessages(
    "@RYour @C$p@R has a nick in it from hitting @r$N's@R body!@n",
    "@r$n's@R @C$p@R has a nick in it from hitting YOUR body!@n",
    "@r$n's@R @C$p@R has a nick in it from hitting @r$N's@R body!@n",
    True,
)

DISARMED = ActMessages(
    "@y$N@Y manages to disarm you! The @w$p@Y falls from your grasp!@n",
    "@YYou manage to disarm @R$n@Y! The @w$p@Y falls from $s grasp!@n",
    "@y$N@Y manages to disarm @R$n@Y! The @w$p@Y falls from $s grasp!@n",
    True,
)

DISARM_SAVED = ActMessages(
    "@y$N@Y almost disarms you, but your handling of @w$p@Y saves it from slipping from your grasp!@n",
    "@YYou almost disarm @R$n@Y, but $s handling of @w$p@Y saves it from slipping from $s grasp!@n",
    "@y$N@Y almost disarms @R$n@Y, but $s handling of @w$p@Y saves it from slipping from $s grasp!@n",
    True,
)

BACKSTAB = ActMessages(
    "@RYou manage to sneak behind @r$N@R and stab $M in the back!@n",
    "@RYou feel @r$n's@R dagger thrust into your back unexpectedly!@n",
    "@r$n@R sneaks up behind @r$N@R and stabs $M in the back!@n",
    True,
)

BEHEADED = ActMessages(
    "@R$N's@r head is cut off in the attack!@n",
    "@RYOUR head is cut off in the attack!@n",
    "@R$N's@rhead is cut off in the attack!@n",
    True,
)
