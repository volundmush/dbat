"""The texts of water."""

from __future__ import annotations

from dbat.combat.engine.text import AttackText, Landing
from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

WATER_RAZOR = AttackText(
    dodge=ActMessages(
        "@C$N@W manages to dodge your Water Razor, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Water Razor, letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Water Razor, letting it fly harmlessly by!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Water Razor misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Water Razor at you, but misses!@n ",
        "@c$n@W fires a Water Razor at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Water Razor misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Water Razor at you, but misses!@n",
        "@c$n@W fires a Water Razor at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise your hand toward @c$N@W with the palm open as if you are ready to grab the air between "
                "the two of you. You then focus your ki into $S body and close your hand in an instant! The @Bwater@W "
                "in $S body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides!@n",
                "@C$n@W raises $s hand toward YOU with the palm open as if $e is ready to grab the air between the two "
                "of you. $e then focus $s ki into YOUR body and close $s hand in an instant! The @Bwater@W in your "
                "body instantly takes the shape of millions of microscopic @Dblades@W that cut up YOUR insides!@n",
                "@C$n@W raises $s hand toward @c$N@W with the palm open as if $e is ready to grab the air between the "
                "two of them. $e then focus $s ki into @c$N's@W body and close $s hand in an instant! The @Bwater@W in "
                "@c$N's@W body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S "
                "insides!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@WYou raise your hand toward @c$N@W with the palm open as if you are ready to grab the air between "
                "the two of you. You then focus your ki into $S body and close your hand in an instant! The @Bwater@W "
                "in $S body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides! "
                "Blood sprays out in a mist from every pore of $S body!@n",
                "@C$n@W raises $s hand toward YOU with the palm open as if $e is ready to grab the air between the two "
                "of you. $e then focus $s ki into YOUR body and close $s hand in an instant! The @Bwater@W in your "
                "body instantly takes the shape of millions of microscopic @Dblades@W that cut up YOUR insides! Blood "
                "sprays out of your pores into a fine mist!@n",
                "@C$n@W raises $s hand toward @c$N@W with the palm open as if $e is ready to grab the air between the "
                "two of them. $e then focus $s ki into @c$N's@W body and close $s hand in an instant! The @Bwater@W in "
                "@c$N's@W body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides! "
                "Blood sprays out of $S pores into a fine mist!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@WYou raise your hand toward @c$N@W with the palm open as if you are ready to grab the air between "
                "the two of you. You then focus your ki into $S body and close your hand in an instant! The @Bwater@W "
                "in $S body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides! "
                "Blood sprays out in a mist from every pore of $S body!@n",
                "@C$n@W raises $s hand toward YOU with the palm open as if $e is ready to grab the air between the two "
                "of you. $e then focus $s ki into YOUR body and close $s hand in an instant! The @Bwater@W in your "
                "body instantly takes the shape of millions of microscopic @Dblades@W that cut up YOUR insides! Blood "
                "sprays out of your pores into a fine mist!@n",
                "@C$n@W raises $s hand toward @c$N@W with the palm open as if $e is ready to grab the air between the "
                "two of them. $e then focus $s ki into @c$N's@W body and close $s hand in an instant! The @Bwater@W in "
                "@c$N's@W body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides! "
                "Blood sprays out of $S pores into a fine mist!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@WYou raise your hand toward @c$N@W with the palm open as if you are ready to grab the air between "
                "the two of you. You then focus your ki into $S body and close your hand in an instant! The @Bwater@W "
                "in $S body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides!@n",
                "@C$n@W raises $s hand toward YOU with the palm open as if $e is ready to grab the air between the two "
                "of you. $e then focus $s ki into YOUR body and close $s hand in an instant! The @Bwater@W in your "
                "body instantly takes the shape of millions of microscopic @Dblades@W that cut up YOUR insides!@n",
                "@C$n@W raises $s hand toward @c$N@W with the palm open as if $e is ready to grab the air between the "
                "two of them. $e then focus $s ki into @c$N's@W body and close $s hand in an instant! The @Bwater@W in "
                "@c$N's@W body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S "
                "insides!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@WYou raise your hand toward @c$N@W with the palm open as if you are ready to grab the air between "
                "the two of you. You then focus your ki into $S body and close your hand in an instant! The @Bwater@W "
                "in $S body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides!@n",
                "@C$n@W raises $s hand toward YOU with the palm open as if $e is ready to grab the air between the two "
                "of you. $e then focus $s ki into YOUR body and close $s hand in an instant! The @Bwater@W in your "
                "body instantly takes the shape of millions of microscopic @Dblades@W that cut up YOUR insides!@n",
                "@C$n@W raises $s hand toward @c$N@W with the palm open as if $e is ready to grab the air between the "
                "two of them. $e then focus $s ki into @c$N's@W body and close $s hand in an instant! The @Bwater@W in "
                "@c$N's@W body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S "
                "insides!@n",
                True,
            ),
        ),
    ),
)

WATER_SPIKES = AttackText(
    block=ActMessages(
        "@C$N@W moves quickly and blocks your water spikes!@n",
        "@WYou move quickly and block @C$n's@W water spikes!@n",
        "@C$N@W moves quickly and blocks @c$n's@W water spikes!@n",
    ),
    dodge=ActMessages(
        "@C$N@W manages to dodge your water spikes, letting them slam into the surroundings!@n",
        "@WYou dodge @C$n's@W water spikes, letting them slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W water spikes, letting them slam into the surroundings!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your water spikes miss, flying through the air harmlessly!@n",
        "@C$n@W fire water spikes at you, but misses!@n ",
        "@c$n@W fire water spikes at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your water spikes miss, flying through the air harmlessly!@n",
        "@C$n@W fires water spikes at you, but misses!@n",
        "@c$n@W fires water spikes at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@CYou slam both your hands together in front of you, palms flat. As you pull them apart ki flows from "
                "your palms and forms into a giant ball of water. You raise your hand above your head with the ball of "
                "water. You command the water to form several sharp spikes which freeze upon forming. The spikes then "
                "launch at @R$N@C and slam into $S chest!@n",
                "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows "
                "from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the "
                "ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The "
                "spikes then launch at @RYOU@C and slam into YOUR chest!@n",
                "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows "
                "from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the "
                "ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The "
                "spikes then launch at @R$N@C and slam into $s chest!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@CYou slam both your hands together in front of you, palms flat. As you pull them apart ki flows from "
                "your palms and forms into a giant ball of water. You raise your hand above your head with the ball of "
                "water. You command the water to form several sharp spikes which freeze upon forming. The spikes then "
                "launch at @R$N@C and slam into $S head!@n",
                "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows "
                "from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the "
                "ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The "
                "spikes then launch at @RYOU@C and slam into YOUR head!@n",
                "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows "
                "from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the "
                "ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The "
                "spikes then launch at @R$N@C and slam into $s head!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@CYou slam both your hands together in front of you, palms flat. As you pull them apart ki flows from "
                "your palms and forms into a giant ball of water. You raise your hand above your head with the ball of "
                "water. You command the water to form several sharp spikes which freeze upon forming. The spikes then "
                "launch at @R$N@C and slam into $S body!@n",
                "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows "
                "from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the "
                "ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The "
                "spikes then launch at @RYOU@C and slam into YOUR body!@n",
                "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows "
                "from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the "
                "ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The "
                "spikes then launch at @R$N@C and slam into $s body!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@CYou slam both your hands together in front of you, palms flat. As you pull them apart ki flows from "
                "your palms and forms into a giant ball of water. You raise your hand above your head with the ball of "
                "water. You command the water to form several sharp spikes which freeze upon forming. The spikes then "
                "launch at @R$N@C and slam into $S arm!@n",
                "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows "
                "from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the "
                "ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The "
                "spikes then launch at @RYOU@C and slam into YOUR arm!@n",
                "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows "
                "from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the "
                "ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The "
                "spikes then launch at @R$N@C and slam into $s arm!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@CYou slam both your hands together in front of you, palms flat. As you pull them apart ki flows from "
                "your palms and forms into a giant ball of water. You raise your hand above your head with the ball of "
                "water. You command the water to form several sharp spikes which freeze upon forming. The spikes then "
                "launch at @R$N@C and slam into $S leg!@n",
                "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows "
                "from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the "
                "ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The "
                "spikes then launch at @RYOU@C and slam into YOUR leg!@n",
                "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows "
                "from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the "
                "ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The "
                "spikes then launch at @R$N@C and slam into $s leg!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire water spikes at $p@W!@n", "@C$n@W fires water spikes at $p@W!@n"),
)

KOTEIRU = AttackText(
    dodge=ActMessages(
        "@C$N@W manages to dodge your Koteiru Bakuha, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Koteiru Bakuha, letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Koteiru Bakuha, letting it fly harmlessly by!@n",
    ),
    miss=ActMessages(
        "@WYou can't believe it but your Koteiru Bakuha misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Koteiru Bakuha at you, but misses!@n ",
        "@c$n@W fires a Koteiru Bakuha at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=ActMessages(
        "@WYou can't believe it but your Koteiru Bakuha misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Koteiru Bakuha at you, but misses!@n",
        "@c$n@W fires a Koteiru Bakuha at @C$N@W, but somehow misses!@n",
    ),
    landings=(
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@CYou hold your hands outstretched in front of your body and with your ki begin to create turbulent "
                "waters that hover around your body. You begin a sort of dance as you control the water more and more "
                "until you have created a huge floating wave. In an instant you swing the wave at @W$N@C! As the wave "
                "slams into $S chest it freezes solid around $M!@n",
                "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulent "
                "waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and "
                "more until $e has created a huge floating wave. In an instant $e swings the wave at YOU! As the wave "
                "slams into YOUR chest it freezes solid around YOU!@n",
                "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulent "
                "waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and "
                "more until $e has created a huge floating wave. In an instant $e swings the wave at @W$N@C! As the "
                "wave slams into $S chest it freezes solid around @W$N@C!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.HEAD,
            ActMessages(
                "@CYou hold your hands outstretched in front of your body and with your ki begin to create turbulent "
                "waters that hover around your body. You begin a sort of dance as you control the water more and more "
                "until you have created a huge floating wave. In an instant you swing the wave at @W$N@C! As the wave "
                "slams into $S head it freezes solid around $M!@n",
                "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulent "
                "waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and "
                "more until $e has created a huge floating wave. In an instant $e swings the wave at YOU! As the wave "
                "slams into YOUR head it freezes solid around YOU!@n",
                "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulent "
                "waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and "
                "more until $e has created a huge floating wave. In an instant $e swings the wave at @W$N@C! As the "
                "wave slams into $S head it freezes solid around @W$N@C!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.BODY,
            ActMessages(
                "@CYou hold your hands outstretched in front of your body and with your ki begin to create turbulent "
                "waters that hover around your body. You begin a sort of dance as you control the water more and more "
                "until you have created a huge floating wave. In an instant you swing the wave at @W$N@C! As the wave "
                "slams into $S gut it freezes solid around $M!@n",
                "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulent "
                "waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and "
                "more until $e has created a huge floating wave. In an instant $e swings the wave at YOU! As the wave "
                "slams into YOUR gut it freezes solid around YOU!@n",
                "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulent "
                "waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and "
                "more until $e has created a huge floating wave. In an instant $e swings the wave at @W$N@C! As the "
                "wave slams into $S gut it freezes solid around @W$N@C!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.ARM,
            ActMessages(
                "@CYou hold your hands outstretched in front of your body and with your ki begin to create turbulent "
                "waters that hover around your body. You begin a sort of dance as you control the water more and more "
                "until you have created a huge floating wave. In an instant you swing the wave at @W$N@C! As the wave "
                "slams into $S arm it freezes solid around $M!@n",
                "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulent "
                "waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and "
                "more until $e has created a huge floating wave. In an instant $e swings the wave at YOU! As the wave "
                "slams into YOUR arm it freezes solid around YOU!@n",
                "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulent "
                "waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and "
                "more until $e has created a huge floating wave. In an instant $e swings the wave at @W$N@C! As the "
                "wave slams into $S arm it freezes solid around @W$N@C!@n",
                True,
            ),
        ),
        Landing(
            HitSpot.LEG,
            ActMessages(
                "@CYou hold your hands outstretched in front of your body and with your ki begin to create turbulent "
                "waters that hover around your body. You begin a sort of dance as you control the water more and more "
                "until you have created a huge floating wave. In an instant you swing the wave at @W$N@C! As the wave "
                "slams into $S leg it freezes solid around $M!@n",
                "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulent "
                "waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and "
                "more until $e has created a huge floating wave. In an instant $e swings the wave at YOU! As the wave "
                "slams into YOUR leg it freezes solid around YOU!@n",
                "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulent "
                "waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and "
                "more until $e has created a huge floating wave. In an instant $e swings the wave at @W$N@C! As the "
                "wave slams into $S leg it freezes solid around @W$N@C!@n",
                True,
            ),
        ),
    ),
    at_object=("@WYou fire Koteiru Bakuha at $p@W!@n", "@C$n@W fires Koteiru Bakuha at $p@W!@n"),
)
