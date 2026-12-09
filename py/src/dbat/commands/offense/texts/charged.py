"""The texts of charged balls."""

from __future__ import annotations

from dbat.combat.engine.charged import BallText
from dbat.net.messages import ActMessages

GENOCIDE = BallText(
    fail=(
        "@WYou raise one arm above your head and pour your charged ki there. A large swirling pink ball of energy "
        "begins to form above your raised hand. You lose concentration and the ball of energy dissipates!@n",
        "@C$n@W raises one arm above $s head and pours $s charged ki there. A large swirling pink ball of energy "
        "begins to form above $s raised hand. @C$n@W loses concentration and the ball of energy dissipates!@n",
    ),
    formed=ActMessages(
        "@WYou raise one arm above your head and pour your charged ki there. A large swirling pink ball of energy "
        "begins to form above your raised hand. You grin viciously as the @mG@Me@wn@mo@Mc@wi@md@Me@W attack is "
        "complete and you toss it at @c$N@W!@n",
        "@C$n@W raises one arm above $s head and pours $s charged ki there. A large swirling pink ball of energy "
        "begins to form above $s raised hand. @C$n@W grins viciously as the @mG@Me@wn@mo@Mc@wi@md@Me@W attack is "
        "complete and $e tosses it at YOU!@n",
        "@C$n@W raises one arm above $s head and pours $s charged ki there. A large swirling pink ball of energy "
        "begins to form above $s raised hand. @C$n@W grins viciously as the @mG@Me@wn@mo@Mc@wi@md@Me@W attack is "
        "complete and $e tosses it at @c$N@W!@n",
        True,
    ),
)

GENKI_DAMA = BallText(
    fail=(
        "@WYou raise both your arms upwards and begin to pool your charged ki there. You also start calling on the ki "
        "of all living beings in the vicinity who are willing to help. Your concentration wavers though and you waste "
        "the energy you have!@n",
        "@C$n@W raises both $s arms upwards and begin to pool $s charged ki there. @C$n@W also starts calling on the "
        "ki of all living beings in the vicinity who are willing to help. @C$n@W's concentration wavers though and $e "
        "wastes the energy $e has!@n",
    ),
    formed=ActMessages(
        "@WYou raise both your arms upwards and begin to pool your charged ki there. You also start calling on the ki "
        "of all living beings in the vicinity who are willing to help. A large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W forms "
        "above your hands, when it is finished you lob it toward @c$N@W!@n",
        "@C$n@W raises both $s arms upwards and begin to pool $s charged ki there. @C$n@W also starts calling on the "
        "ki of all living beings in the vicinity who are willing to help. A large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W "
        "forms above $s hands, when it is finished $e lobs it toward YOU!@n",
        "@C$n@W raises both $s arms upwards and begin to pool $s charged ki there. @C$n@W also starts calling on the "
        "ki of all living beings in the vicinity who are willing to help. A large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W "
        "forms above $s hands, when it is finished $e lobs it toward @c$N@W!@n",
        True,
    ),
)
