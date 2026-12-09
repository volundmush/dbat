"""The texts of throwing."""

from __future__ import annotations

from dbat.net.messages import ActMessages

# Something thrown at someone (the third is the room's, told before the second, the victim's)
THING = ActMessages(
    "You throw $p at $N@n full speed, and watch it smash into $M!",
    "$n@n throws $p at you full speed. You reel as it smashes into your body!",
    "$n@n throws $p at $N@n full speed, and watches it smash into $M!",
    True,
)
PIERCES = ActMessages(
    "You pull out and throw $p at $N@n full speed, and watch it sink into $M!",
    "$n@n pulls out and throws $p at you full speed. You reel as it sink into your body!",
    "$n@n pulls out and throws $p at $N@n full speed, and watches it sink into $M!",
    True,
)
SLASHES = ActMessages(
    "You pull out and throw $p at $N@n full speed, and watch it sink into $M!",
    "$n@n pulls out and throws $p at you full speed. You reel as it sink into your body!",
    "$n@n pulls out and throws $p at $N@n full speed, and watches it sink into $M!",
    True,
)
CRUSHES = ActMessages(
    "You swing $p overhead and throw it at $N@n full speed, and watch it slam into $M!",
    "$n@n swings $p overhead and throws it at you full speed. You reel as it slam into your body!",
    "$n@n swings $p overhead and throws it at $N@n full speed, and watches it slam into $M!",
    True,
)
STABS = ActMessages(
    "You bring $p over your shoulder and throw it at $N@n full speed, and watch it sink into $M!",
    "$n@n brings $p over $s shoulder and throws $p at you full speed. You reel as it sink into your body!",
    "$n@n brings $p over $s shoulder and throws it at $N@n full speed, and watches it sink into $M!",
    True,
)
GUN = ActMessages(
    "You pull out and throw $p at $N@n full speed, and watch it hit $M!",
    "$n@n pulls out and throws $p at you full speed. You reel as it hits your body!",
    "$n@n pulls out and throws $p at $N@n full speed, and watches it hit $M!",
    True,
)
NOTHING = ActMessages()  # (quirk: any other weapon)
ENERGIZED = ActMessages(
    "You charge $p with the energy in your fingertips! As it begins to @Yglow a bright hot @Rred@n you throw $p at "
    "$N@n full speed, and watch it smash into $M!",
    "$n@n charges $p with the energy in $s fingertips! As it begins to @Yglow a bright hot @Rred@n $e throws $p at "
    "YOU@n full speed, and watches it smash into YOU!!",
    "$n@n charges $p with the energy in $s fingertips! As it begins to @Yglow a bright hot @Rred@n $e throws $p at "
    "$N@n full speed, and watches it smash into $M!",
    True,
)
MELTS = ActMessages(
    "You throw $p at $N@n, but it melts before touching $M!",
    "$n@n throws $p at you, but it melts before touching you!",
    "$n@n throws $p at $N@n, but it melts before touching $M!",
    True,
)
DODGED = ActMessages(
    "You throw $p at $N@n, but $E manages to dodge it easily!",
    "$n@n throws $p at you, but you easily dodge it.",
    "$n@n throws $p at $N@n, but $E manages to dodge it easily!",
    True,
)
MISSES = ActMessages(
    "You throw $p at $N@n, but unfortunately miss!",
    "$n@n throws $p at you, but thankfully misses you.",
    "$n@n throws $p at $N@n, but unfortunately misses!",
    True,
)
BREAKS = ActMessages(
    "You smile as $p breaks on $N's@n face!",
    "$n@n smiles as $p breaks on your face!",
    "$n@n smiles as $p breaks on $N's@n face!",
    True,
)

# A critical hit, by what it hits
METAL = ActMessages(
    "@RSome pieces of metal are sent flying!@n",
    "@RSome pieces of metal are sent flying!@n",
    "@RSome pieces of metal are sent flying!@n",
    True,
)
GOO = ActMessages(
    "@RA wide hole is left in $S gooey flesh!@n",
    "@RA wide hole is left is your gooey flesh!@n",
    "@RA wide hole is left in $N@R's gooey flesh@n",
    True,
)
BLOOD = ActMessages(
    "@RBlood flies out from the impact!@n",
    "@RBlood flies out from the impact!@n",
    "@RBlood flies out from the impact!@n",
    True,
)
BURNS = ActMessages("@R$N@R is burned by it!@n", "@RYou are burned by it!@n", "@R$N@R is burned by it!@n", True)

# Someone thrown: as the thrower grabs, then as the one thrown flies at the target
SLIPS = ActMessages(
    "@WYou try to grab @C$N@W and throw them, but they manage to dodge your attempt!@n",
    "@C$n@W tries to @RGRAB@W you and @RTHROW@W you, but you manage to dodge the attempt!@n",
    "@C$n@W tries to @RGRAB@W @c$N@W and @RTHROW@W $M, but $E manages to dodge the attempt!@n",
    True,
)
GRABS = ActMessages(
    "@WYou grab @C$N@W and spinning around quickly you throw $M!@n",
    "@C$n@W grabs YOU and spinning around quickly $e throws you!@n",
    "@C$n@W grabs @c$N@W and spinning around quickly $e throws $M!@n",
    True,
)
FLUNG_DODGED = ActMessages(
    "@WThrown through the air, YOU fly at @c$N@W, but $E manages to dodge and you manage recover your bearings a "
    "moment later!@n",
    "@WThrown through the air, @C$n@W flies at YOU, but you manage to dodge and @C$n@W recovers $s bearings a moment "
    "later!@n",
    "@WThrown through the air, @C$n@W flies at @c$N@W, but $E manages to dodge and @C$n@W recovers $s bearings a "
    "moment later!@n",
    True,
)
FLUNG_MISSES = ActMessages(
    "@WThrown through the air, YOU fly at @c$N@W, but the throw is a miss! You manage recover your bearings a moment "
    "later!@n",
    "@WThrown through the air, @C$n@W flies at YOU, but the throw is a miss! @C$n@W recovers $s bearings a moment "
    "later!@n",
    "@WThrown through the air, @C$n@W flies at @c$N@W, but the throw is a miss! @C$n@W recovers $s bearings a moment "
    "later!@n",
    True,
)
FLUNG_HITS = ActMessages(
    "@WThrown through the air, YOU fly at @c$N@W and smash into $M!@n",
    "@WThrown through the air, @C$n@W flies at YOU and smashes into YOU!@n",
    "@WThrown through the air, @C$n@W flies at @c$N@W and smashes into $M!@n",
    True,
)
