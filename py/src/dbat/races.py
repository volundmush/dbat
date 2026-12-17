"""The races (PORT_HISTORY.md §8.6): a class each, `class Saiyan(Race)`, one shared instance each, reached as
`Race.SAIYAN`, `Race.by_id(1)` (the legacy files' number), `Race.by_key("saiyan")` and `Race.all()`.

A race's plain data are class attributes; where races behave differently, a method each overrides. The ids are only
for the files: compare races by identity (`ch.race is Race.SAIYAN`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, NamedTuple, cast

from dbat.consts import PlayerFlag, Sex, Size

if TYPE_CHECKING:
    from dbat.entities import Character
    from dbat.systems.transformations import TransformBonus

__all__ = ["GENOMES", "Race", "genome_by_id", "genome_id", "genome_name"]

SOFTCAP_FIXED = 0
SOFTCAP_VARIABLE = 1
SOFT_CAP_VARIABLE = (1500, 4500, 15000, 45000, 60000, 240000, 600000, 750000, 2400000, 4500000)
SOFT_CAP_FIXED = (500, 1500, 5000, 15000, 20000, 80000, 200000, 250000, 800000, 1500000)
SOFT_CAP_DEMON = (500, 1500, 5000, 25000, 40000, 100000, 250000, 300000, 1000000, 2000000)

_TWO_FORMS = (("first", 1), ("second", 2))
_THREE_FORMS = (("first", 1), ("second", 2), ("third", 3))
_FOUR_FORMS = (("first", 1), ("second", 2), ("third", 3), ("fourth", 4))


def _by_tier[T](items: tuple[T, ...], tier: int) -> T | None:
    return items[tier - 1] if 1 <= tier <= len(items) else None


class FormsMenu(NamedTuple):
    """What 'transform' alone shows: a header and a divider line, then a row per form by tier (each label followed
    by its base PL requirement), then the divider again."""

    header: str
    divider: str
    rows: tuple[str, ...]


def _plr(ch: Character, flag: PlayerFlag) -> bool:
    """A player's flag (an NPC, with no player data, has none)."""
    return ch.player_specials is not None and flag in ch.player_specials.player_flags


class Race:
    """A race's rules. Subclasses set the data and override what differs."""

    id: ClassVar[int]
    key: ClassVar[str]  # its name in a future save format
    name: ClassVar[str]  # as it's shown: "BioAndroid"
    pc_name: ClassVar[str]  # the old pc_race_types: "Bioandroid"
    lower_name: ClassVar[str]  # the old race_names: "bioandroid"
    abbrev: ClassVar[str]  # the old race_abbrevs: "Bio"
    playable: ClassVar[bool] = True
    mimicable: ClassVar[bool] = True
    people: ClassVar[bool] = True  # thinking folk, who spar of their own accord (not beasts, saibamen or machines)
    rpp_cost: ClassVar[int] = 0  # what choosing it costs (nothing: the old table is commented out)
    can_transform: ClassVar[bool] = False
    can_revert: ClassVar[bool] = False
    noisy_transformations: ClassVar[bool] = True
    size: ClassVar[Size]
    # Taken from the SRD under OGL, in metric: heights (cm) by sex; 2d(height_die) added; weights (kg) by sex; the
    # added height * weight_factor / 100 added to the weight
    heights: ClassVar[tuple[int, int, int]] = (141, 147, 135)
    height_die: ClassVar[int] = 26
    weights: ClassVar[tuple[int, int, int]] = (46, 54, 39)
    weight_factor: ClassVar[int] = 89
    body_parts: ClassVar[tuple[int, ...]]  # by wear position, 1 where the race has the part
    max_transform: ClassVar[int] = 0  # the highest form's tier
    forms_menu: ClassVar[FormsMenu | None] = None
    # by tier, from 1: what transforming to (and reverting from) each form says, to the actor and to the room
    transform_echoes: ClassVar[tuple[tuple[str, str], ...]] = ()
    revert_echoes: ClassVar[tuple[tuple[str, str], ...]] = ()

    _by_id: ClassVar[dict[int, Race]] = {}
    _by_key: ClassVar[dict[str, Race]] = {}

    HUMAN: ClassVar[Human]
    SAIYAN: ClassVar[Saiyan]
    ICER: ClassVar[Icer]
    KONATSU: ClassVar[Konatsu]
    NAMEK: ClassVar[Namekian]
    MUTANT: ClassVar[Mutant]
    KANASSAN: ClassVar[Kanassan]
    HALFBREED: ClassVar[Halfbreed]
    BIO: ClassVar[BioAndroid]
    ANDROID: ClassVar[Android]
    DEMON: ClassVar[Demon]
    MAJIN: ClassVar[Majin]
    KAI: ClassVar[Kai]
    TRUFFLE: ClassVar[Truffle]
    HOSHIJIN: ClassVar[Hoshijin]
    ANIMAL: ClassVar[Animal]
    SAIBA: ClassVar[Saiba]
    SERPENT: ClassVar[Serpent]
    OGRE: ClassVar[Ogre]
    YARDRATIAN: ClassVar[Yardratian]
    ARLIAN: ClassVar[Arlian]
    DRAGON: ClassVar[Dragon]
    MECHANICAL: ClassVar[Mechanical]
    SPIRIT: ClassVar[Spirit]

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        if "id" in cls.__dict__:
            race = cls()
            Race._by_id[cls.id] = race
            Race._by_key[cls.key] = race

    @classmethod
    def by_id(cls, n: int) -> Race | None:
        return Race._by_id.get(n)

    @classmethod
    def by_key(cls, key: str) -> Race | None:
        return Race._by_key.get(key)

    @classmethod
    def all(cls) -> list[Race]:
        """Every race, in the order of their ids."""
        return [Race._by_id[n] for n in sorted(Race._by_id)]

    def __str__(self) -> str:
        return self.name

    def matches(self, ch: Character) -> bool:
        """Whether ch's race is this one (for the tables that pair a test with what it brings)."""
        return ch.race is self

    # One shared instance each: copying one (a mob made from its prototype copies every field) keeps that instance,
    # so `is` still compares.
    def __copy__(self) -> Race:
        return self

    def __deepcopy__(self, memo: object) -> Race:
        return self

    def __repr__(self) -> str:
        return f"Race.{self.key.upper()}"

    def allows_sex(self, sex: Sex) -> bool:
        return True

    def soft_caps(self, ch: Character) -> tuple[int, ...]:
        return SOFT_CAP_FIXED

    def soft_cap_type(self, ch: Character) -> int:
        return SOFTCAP_FIXED

    def max_transform_tier(self, ch: Character) -> int:
        return self.max_transform

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        """The race's forms by tier; none for a race without them."""
        return []

    def form_names(self, ch: Character) -> tuple[tuple[str, int], ...]:
        """The names 'transform <form>' takes, with their tiers; none for a race without forms."""
        return {2: _TWO_FORMS, 3: _THREE_FORMS, 4: _FOUR_FORMS}.get(self.max_transform_tier(ch), ())

    def forms(self, ch: Character) -> FormsMenu | None:
        """The forms ch's 'transform' lists; None for a race without them."""
        return self.forms_menu

    def transform_echo(self, ch: Character, tier: int) -> tuple[str, str] | None:
        """What transforming to tier says (to ch, to the room); None for a form the race doesn't have."""
        return _by_tier(self.transform_echoes, tier)

    def revert_echo(self, ch: Character, tier: int) -> tuple[str, str] | None:
        """What reverting from tier says; None for nothing."""
        return _by_tier(self.revert_echoes, tier)

    def unlock_problem(self, ch: Character, tier: int) -> str | None:
        """Why ch can't reach the form of tier yet, beyond its cost; None for nothing."""
        return None

    def unlock_rpp_cost(self, ch: Character, tier: int) -> int:
        """The RPP unlocking the form of tier costs, once: 2 for the race's highest form, else 1."""
        return 2 if self.max_transform_tier(ch) == tier else 1

    def unlock_ps_cost(self, tier: int) -> int:
        """The practice points unlocking the form of tier costs, once."""
        return 0

    def has_tail(self) -> bool:
        return self in (Race.ICER, Race.BIO, Race.SAIYAN, Race.HALFBREED)


def _table(name: str) -> list[TransformBonus]:
    from dbat.systems import races

    table: list[TransformBonus] = getattr(races, name)
    return table


class Human(Race):
    id, key, name = 0, "human", "Human"
    pc_name, lower_name, abbrev = "Human", "human", "Hum"
    can_transform = True
    can_revert = True
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 4

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("human_trans_bonus")

    transform_echoes = (
        (
            "@WYou spread your feet out and crouch slightly as a bright white aura bursts around your body. Torrents "
            "of white and blue energy burn upwards around your body while your muscles grow and become more defined at "
            "the same time. In a sudden rush of power you achieve @CSuper @cHuman @GFirst@W sending surrounding debris "
            "high into the sky!",
            "@C$n@W crouches slightly while spreading $s feet as a bright white aura bursts up around $s body. "
            "Torrents of white and blue energy burn upwards around $s body while $s muscles grow and become more "
            "defined at the same time. In a sudden rush of power debris is sent flying high into the air with $m "
            "achieving @CSuper @cHuman @GFirst@W!",
        ),  # 1
        (
            "@WSuddenly a bright white aura bursts into existance around your body, you feel the intensity of your "
            "hidden potential boil until it can't be contained any longer! Waves of ki shoot out from your aura "
            "streaking outwards in many directions. A roar that shakes everything in the surrounding area sounds right "
            "as your energy reaches its potential and you achieve @CSuper @cHuman @GSecond@W!",
            "@C$n@W is suddenly covered with a bright white aura as $e grits $s teeth, apparently struggling with the "
            "power boiling to the surface! Waves of ki shoot out from $s aura, streaking in several directions as a "
            "mighty roar shakes everything in the surrounding area. As $s aura calms $e smiles, having achieved "
            "@CSuper @cHuman @GSecond@W!",
        ),  # 2
        (
            "@WYou clench both of your fists as the bright white aura around your body is absorbed back into your "
            "flesh. As it is absorbed, your muscles triple in size and electricity crackles across your flesh. You "
            "grin as you feel the power of @CSuper @cHuman @GThird@W!",
            "@C$n@W clenches both of $s fists as the bright white aura around $s body is absorbed back into $s flesh. "
            "As it is absorbed, $s muscles triple in size and bright electricity crackles across $s flesh. $e smiles "
            "as $e achieves the power of @CSuper @cHuman @GThird@W!",
        ),  # 3
        (
            "@WYou grit your teeth and clench your fists as a sudden surge of power begins to tear through your body! "
            "Your muscles lose volume and gain mass, condensing into sleek hyper efficiency as a spectacular "
            "shimmering white aura flows over you, flashes of multicolored light flaring up in rising stars around "
            "your new form, a corona of glory! You feel your ultimate potential realized as you ascend to @CSuper "
            "@cHuman @GFourth@W!@n",
            "@C$n@W grits $s teeth and clenches $s fists as a sudden surge of power begins to tear through $s body! "
            "$n@W's muscles lose volume and gain mass, condensing into sleek hyper efficiency as a spectacular "
            "shimmering white aura flows over $m, flashes of multicolored light flare up in rising stars around $s new "
            "form, a corona of glory! $n@W smiles as his ultimate potential is realized as $e ascends to @CSuper "
            "@cHuman @GFourth@W!@n",
        ),  # 4
    )

    revert_echoes = (
        (
            "@wYou revert from @CSuper @cHuman @GFirst@w.@n",
            "@w$n@w reverts from @CSuper @cHuman @GFirst.@n",
        ),  # 1
        (
            "@wYou revert from @CSuper @cHuman @GSecond@w.@n",
            "@w$n@w reverts from @CSuper @cHuman @GSecond@w.@n",
        ),  # 2
        (
            "@wYou revert from @CSuper @cHuman @GThird@w.@n",
            "@w$n@w reverts from @CSuper @cHuman @GThird@w.@n",
        ),  # 3
        (
            "@wYou revert from @CSuper @cHuman @GFourth@w.@n",
            "@w$n@w reverts from @CSuper @cHuman @GFourth@w.@n",
        ),  # 4
    )

    forms_menu = FormsMenu(
        "              @YSuper @CHuman@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YSuper @CHuman @WFirst  ",
            "@YSuper @CHuman @WSecond ",
            "@YSuper @CHuman @WThird  ",
            "@YSuper @CHuman @WFourth ",
        ),
    )


class Saiyan(Race):
    id, key, name = 1, "saiyan", "Saiyan"
    pc_name, lower_name, abbrev = "Saiyan", "saiyan", "Sai"
    can_transform = True
    can_revert = True
    size = Size.MEDIUM
    heights, height_die, weights, weight_factor = (140, 147, 135), 26, (46, 54, 39), 89
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)

    def max_transform_tier(self, ch: Character) -> int:
        return 2 if _plr(ch, PlayerFlag.LSSJ) else 4

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("saiyan_trans_bonus_legendary" if _plr(ch, PlayerFlag.LSSJ) else "saiyan_trans_bonus")

    transform_echoes = (
        (
            "@WSomething inside your mind snaps as your rage spills over! Lightning begins to strike the ground all "
            "around you as you feel torrents of power rushing through every fiber of your being. Your hair suddenly "
            "turns golden as your eyes change to the color of emeralds. In a final rush of power a golden aura rushes "
            "up around your body! You have become a @CSuper @YSaiyan@W!@n",
            "@C$n@W screams in rage as lightning begins to crash all around! $s hair turns golden and $s eyes change "
            "to an emerald color as a bright golden aura bursts up around $s body! As $s energy stabilizes $e wears a "
            "fierce look upon $s face, having transformed into a @CSuper @YSaiyan@W!@n",
        ),  # 1
        (
            "@WBlinding rage burns through your mind as a sudden eruption of energy surges forth! A golden aura bursts "
            "up around your body, glowing as bright as the sun. Rushing winds rocket out from your body in every "
            "direction as bolts of electricity begin to crackle in your aura. As your aura dims you are left standing "
            "confidently, having achieved @CSuper @YSaiyan @GSecond@W!@n",
            "@C$n@W stands up straight with $s head back as $e releases an ear piercing scream! A blindingly bright "
            "golden aura bursts up around $s body, glowing as bright as the sun. As rushing winds begin to rocket out "
            "from $m in every direction, bolts of electricity flash and crackle in $s aura. As $s aura begins to dim "
            "$e is left standing confidently, having achieved @CSuper @YSaiyan @GSecond@W!@n",
        ),  # 2
        (
            "@WElectricity begins to crackle around your body as your aura grows explosively! You yell as your "
            "powerlevel begins to skyrocket while your hair grows to multiple times the length it was previously. Your "
            "muscles become incredibly dense instead of growing in size, preserving your speed. Finally your irises "
            "appear just as your transformation becomes complete, having achieved @CSuper @YSaiyan @GThird@W!@n",
            "@WElectricity begins to crackle around @C$n@W, as $s aura grows explosively! $e yells as the energy "
            "around $m skyrockets and $s hair grows to multiple times its previous length. $e smiles as $s irises "
            "appear and $s muscles tighten up. $s transformation complete, $e now stands confidently, having achieved "
            "@CSuper @YSaiyan @GThird@W!@n",
        ),  # 3
        (
            "@WHaving absorbed enough blutz waves, your body begins to transform! Red fur grows over certain parts of "
            "your skin as your hair grows longer and unkempt. A red outline forms around your eyes while the irises of "
            "those very same eyes change to an amber color. Energy crackles about your body violently as you achieve "
            "the peak of saiyan perfection, @CSuper @YSaiyan @GFourth@W!@n",
            "@WHaving absorbed enough blutz waves, @C$n@W's body begins to transform! Red fur grows over certain parts "
            "of $s skin as $s hair grows longer and unkempt. A red outline forms around $s eyes while the irises of "
            "those very same eyes change to an amber color. Energy crackles about $s body violently as $e achieves the "
            "peak of saiyan perfection, @CSuper @YSaiyan @GFourth@W!@n",
        ),  # 4
    )

    revert_echoes = (
        (
            "@wYou revert from @CSuper @cSaiyan @GFirst@w.@n",
            "@w$n@w reverts from @CSuper @cSaiyan @GFirst.@n",
        ),  # 1
        (
            "@wYou revert from @CSuper @cSaiyan @GSecond@w.@n",
            "@w$n@w reverts from @CSuper @cSaiyan @GSecond@w.@n",
        ),  # 2
        (
            "@wYou revert from @CSuper @cSaiyan @GThird@w.@n",
            "@w$n@w reverts from @CSuper @cSaiyan @GThird@w.@n",
        ),  # 3
        (
            "@wYou revert from @CSuper @cSaiyan @GFourth@w.@n",
            "@w$n@w reverts from @CSuper @cSaiyan @GFourth@w.@n",
        ),  # 4
    )

    forms_menu = FormsMenu(
        "              @YSuper @CSaiyan@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YSuper @CSaiyan @WFirst  ",
            "@YSuper @CSaiyan @WSecond ",
            "@YSuper @CSaiyan @WThird  ",
            "@YSuper @CSaiyan @WFourth ",
        ),
    )

    legendary_menu = FormsMenu(
        "                @YSuper @CSaiyan@n\r\n",
        "@b-------------------------------------------------@n\r\n",
        (
            "@YSuper @CSaiyan @WFirst   ",
            "@YLegendary @CSuper Saiyan ",
        ),
    )

    legendary_transform = (
        "@WYou roar and then stand at your full height. You flex every muscle in your body as you feel your strength "
        "grow! Your eyes begin to glow @wwhite@W with energy, your hair turns @Ygold@W, and at the same time a "
        "@wbright @Yg@yo@Yl@yd@Ye@yn@W aura flashes up around your body! You release your "
        "@YL@ye@Dg@We@wn@Yd@ya@Dr@Yy@W power upon the universe!@n",
        "@C$n @Wroars and then stands at $s full height. Then $s muscles start to buldge and grow as $e flexes them! "
        "Suddenly $s eyes begin to glow @wwhite@W with energy, $s hair turns @Ygold@W, and at the same time a @wbright "
        "@Yg@yo@Yl@yd@Ye@yn@W aura flashes up around $s body! @C$n@W releases $s @YL@ye@Dg@We@wn@Yd@ya@Dr@Yy@W power "
        "upon the universe!@n",
    )

    legendary_revert = (
        "@wYou revert from your @YLegendary @CSuper Saiyan@w form.@n",
        "@w$n@w reverts from $s @YLegendary @CSuper Saiyan@w form@w.@n",
    )

    def forms(self, ch: Character) -> FormsMenu | None:
        return self.legendary_menu if _plr(ch, PlayerFlag.LSSJ) else self.forms_menu

    def transform_echo(self, ch: Character, tier: int) -> tuple[str, str] | None:
        if tier == 2 and _plr(ch, PlayerFlag.LSSJ):
            return self.legendary_transform
        return _by_tier(self.transform_echoes, tier)

    def revert_echo(self, ch: Character, tier: int) -> tuple[str, str] | None:
        if tier == 2 and _plr(ch, PlayerFlag.LSSJ):
            return self.legendary_revert
        return _by_tier(self.revert_echoes, tier)


class Icer(Race):
    id, key, name = 2, "icer", "Icer"
    pc_name, lower_name, abbrev = "Icer", "icer", "Ice"
    mimicable = False
    can_transform = True
    can_revert = True
    size = Size.MEDIUM
    heights, height_die, weights, weight_factor = (100, 111, 95), 10, (17, 18, 16), 18
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 4

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("icer_trans_bonus")

    transform_echoes = (
        (
            "@WYou yell with pain as your body begins to grow and power surges within! Your legs expand outward to "
            "triple their previous length. Soon after your arms, chest, and head follow. Your horns grow longer and "
            "curve upwards while lastly your tail expands. You are left confidently standing, having completed your "
            "@GFirst @cTransformation@W.@n",
            "@C$n@W yells with pain as $s body begins to grow and power surges outward! $s legs expand outward to "
            "triple their previous length. Soon after $s arms, chest, and head follow. $s horns grow longer and curve "
            "upwards while lastly $s tail expands. $e is left confidently standing, having completed $s @GFirst "
            "@cTransformation@W.@n",
        ),  # 1
        (
            "@WYou yell as pain envelopes your body and a dark aura bursts up! The back of your head stretches out "
            "growing multiple spikes along its edges as it grows. In addition to this your shoulders stretch out "
            "forming pointed ridges. You cackle as lastly your nose disappears and your face becomes more lizard like. "
            "Energy swirls around your body as you realize your @GSecond @cTransformation@W.@n",
            "@C$n@W yells as pain envelopes $s body and a dark aura bursts up around $m! The back of $s head stretches "
            "out growing multiple spikes along its edges as it grows. In addition to this $s shoulders stretch out "
            "forming pointed ridges. $e cackles as lastly $s nose disappears and $s face becomes more lizard like. "
            "Energy swirls around $s body as $e realizes $s @GSecond @cTransformation@W.@n",
        ),  # 2
        (
            "@WA blinding light surrounds your body while your rising power begins to rip up the ground beneath you! "
            "Your skin and torso shell begin to crack as your new body struggles to free its self. Huge chunks of "
            "debris lift free of the ground as your power begins to rise to unbelievable heights. Suddenly your old "
            "skin and torso shell burst off from your body, leaving a sleek form glowing where they had been. "
            "Everything comes crashing down as your power evens out, leaving you with your @GThird @cTransformation "
            "@Wcompleted!@n",
            "@WA blinding light surrounds @C$n@W's body while $s rising power begins to rip up the ground beneath $m! "
            "$s skin and torso shell begin to crack as $s new body struggles to free its self. Huge chunks of debris "
            "lift free of the ground as $s power begins to rise to unbelievable heights. Suddenly $s old skin and "
            "torso shell burst off from $s body, leaving a sleek form glowing where they had been. Everything comes "
            "crashing down as @C$n@W's power evens out, leaving $m with $s @GThird @cTransformation @Wcompleted!@n",
        ),  # 3
        (
            "@WA feeling of complete power courses through your viens as your body begins to change radically! You "
            "triple in height while a hard shell forms over your entire torso. Hard bones grow out from your head "
            "forming four ridges that jut outward. A hard covering grows up over your mouth and nose completing the "
            "transformation! A dark crimson aura flames around your body as you realize your @GFourth "
            "@cTransformation@W!@n",
            "@C$n@W's body begins to change radically! $e triples in height while a hard shell forms over $s entire "
            "torso. Hard bones grow out from $s head forming four ridges that jut outward. A hard covering grows up "
            "over $s mouth and nose completing the transformation! A dark crimson aura flames around @C$n@W's body as "
            "$e realizes $s @GFourth @cTransformation@W!@n",
        ),  # 4
    )

    revert_echoes = (
        (
            "@wYou revert from @CTransform @GFirst@w.@n",
            "@w$n@w reverts from @CTransform @GFirst.@n",
        ),  # 1
        (
            "@wYou revert from @CTransform @GSecond@w.@n",
            "@w$n@w reverts from @CTransform @GSecond@w.@n",
        ),  # 2
        (
            "@wYou revert from @CTransform @GThird@w.@n",
            "@w$n@w reverts from @CTransform @GThird@w.@n",
        ),  # 3
        (
            "@wYou revert from @CTransform @GFourth@w.@n",
            "@w$n@w reverts from @CTransform @GFourth@w.@n",
        ),  # 4
    )

    forms_menu = FormsMenu(
        "              @YTransform@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YTransform @WFirst  ",
            "@YTransform @WSecond ",
            "@YTransform @WThird  ",
            "@YTransform @WFourth ",
        ),
    )


class Konatsu(Race):
    id, key, name = 3, "konatsu", "Konatsu"
    pc_name, lower_name, abbrev = "Konatsu", "konatsu", "Kon"
    can_transform = True
    can_revert = True
    size = Size.MEDIUM
    heights, height_die, weights, weight_factor = (121, 124, 109), 20, (52, 59, 45), 125
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("konatsu_trans_bonus")

    transform_echoes = (
        (
            "@WA dark shadowy aura with flecks of white energy begins to burn around your body! Strength and agility "
            "can be felt rising up within as your form becomes blurred and ethereal looking. You smile as you realize "
            "your @GFirst @DShadow @BForm@W!@n",
            "@WA dark shadowy aura with flecks of white energy begins to burn around @C$n@W's body! $s form becomes "
            "blurred and ethereal-looking as $s muscles become strong and lithe. $e smiles as $e achieves $s @GFirst "
            "@DShadow @BForm@W!@n",
        ),  # 1
        (
            "@WThe shadowy aura surrounding your body burns larger than ever as dark bolts of purple electricity "
            "crackles across your skin. Your eyes begin to glow white as shockwaves of power explode outward! All the "
            "shadows in the immediate area are absorbed into your aura in an instant as you achieve your @GSecond "
            "@DShadow @BForm@W!@n",
            "@WThe shadowy aura surrounding @C$n@W's body burns larger than ever as dark bolts of purple electricity "
            "crackles across $s skin. $s eyes begin to glow white as shockwaves of power explode outward! All the "
            "shadows in the immediate area are absorbed into $s aura in an instant as $e achieves $s @GSecond @DShadow "
            "@BForm@W!@n",
        ),  # 2
        (
            "@WThe shadowy aura around you explodes outward as your power begins to rise!  You're overcome with a "
            "sudden realization, that the shadows are an extension of yourself, that light isn't needed for your "
            "shadows to bloom.  With this newfound wisdom comes ability and power!  The color in your aura drains as "
            "the shadows slide inward and cling to your body like a second, solid black skin!  Shockwaves roll off of "
            "you in quick succession, pelting the surrounding area harshly!  Accompanying the waves, a pool of "
            "darkness blossoms underneath you, slowly spreading the shadows to the whole area, projecting onto any "
            "surface nearby!  Purple and black electricity crackle in your solid white aura, and you grin as you "
            "realize your @GThird @DShadow @BForm@W!@n",
            "@WThe shadowy aura around $n explodes outward as $s power begins to rise!  Realization dawns on $s face, "
            "followed shortly by confidence! The color in $s aura drains as the shadows slide inward to cling to $s "
            "body like a second, solid black skin! Shockwaves roll off of $n in quick succession, pelting the "
            "surrounding area harshly!  Accompanying the waves, a pool of darkness blossoms underneath them, slowly "
            "spreading the shadows to the whole area, projecting onto any surface nearby! Purple and black electricity "
            "crackle in $s solid white aura, and he grins as $e realizes $s @GThird @DShadow @BForm@W!@n",
        ),  # 3
    )

    revert_echoes = (
        (
            "@wYou revert from @CShadow @GFirst@w.@n",
            "@w$n@w reverts from @CShadow @GFirst.@n",
        ),  # 1
        (
            "@wYou revert from @CShadow @GSecond@w.@n",
            "@w$n@w reverts from @CShadow @GSecond@w.@n",
        ),  # 2
        (
            "@wYou revert from @CShadow @GThird@w.@n",
            "@w$n@w reverts from @CShadow @GThird@w.@n",
        ),  # 3
    )

    forms_menu = FormsMenu(
        "              @YShadow@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YShadow @WFirst  ",
            "@YShadow @WSecond ",
            "@YShadow @WThird  ",
        ),
    )


class Namekian(Race):
    id, key, name = 4, "namekian", "Namekian"
    pc_name, lower_name, abbrev = "Namekian", "namekian", "Nam"
    mimicable = False
    can_transform = True
    can_revert = True
    size = Size.MEDIUM
    heights, height_die, weights, weight_factor = (137, 140, 135), 20, (40, 45, 36), 89
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 4

    def allows_sex(self, sex: Sex) -> bool:
        return sex == Sex.NEUTRAL

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("namekian_trans_bonus")

    transform_echoes = (
        (
            "@WYou crouch down and clench your fists as your muscles begin to bulge! Sweat pours down your body as the "
            "ground beneath your feet cracks and warps under the pressure of your rising ki! With a sudden burst that "
            "sends debris flying you realize a new plateau in your power, having achieved @CSuper @gNamek @GFirst@W!@n",
            "@C$n @Wcrouches down and clenches $s fists as $s muscles begin to bulge! Sweat pours down $s body as the "
            "ground beneath $s feet cracks and warps under the pressure of  $s rising ki! With a sudden burst that "
            "sends debris flying $e seems to realize a new plateau in $s power, having achieved @CSuper @gNamek "
            "@GFirst@W!@n",
        ),  # 1
        (
            "@WYou gasp in shock as a power within your body that you had not been aware of begins to surge to the "
            "surface! Your muscles grow larger as energy crackles between your antennae intensely! A shockwave of "
            "energy explodes outward as you achieve a new plateau in power, @CSuper @gNamek @GSecond@W!@n",
            "@C$n @Wgasps in shock as a power within $s body begins to surge out! $s muscles grow larger as energy "
            "crackles between $s antennae intensely! A shockwave of energy explodes outward as $e achieves a new "
            "plateau in power, @CSuper @gNamek @GSecond@W!@n",
        ),  # 2
        (
            "@WA fierce clear aura bursts up around your body as you struggle to control a growing power within! "
            "Energy leaks off of your aura at an astounding rate filling the air around you with small orbs of ki. As "
            "your power begins to level off the ambient ki hovering around you is absorbed inward in a sudden shock "
            "that leaves your skin glowing! You have achieved a rare power, @CSuper @gNamek @GThird@W!@n",
            "@WA fierce clear aura bursts up around @C$n@W's body as $e struggles to control $s own power! Energy "
            "leaks off of $s aura at an astounding rate filling the air around $m with small orbs of ki. As $s power "
            "begins to level off the ambient ki hovering around $m is absorbed inward in a sudden shock that leaves $s "
            "skin glowing! $e has achieved a rare power, @CSuper @gNamek @GThird@W!@n",
        ),  # 3
        (
            "@WAn inner calm fills your mind as your power surges higher than ever before. Complete clarity puts "
            "everything once questioned into perspective. While this inner calm is filling your mind, an outer storm "
            "of energy erupts around your body! The storm of energy boils and crackles while growing larger. You have "
            "achieved @CSuper @gNamek @GFourth@W, a mystery of the ages.@n",
            "@C$n@W smiles calmly as a look of complete understand fills $s eyes. While $e remains perfectly calm and "
            "detached a massivly powerful storm of energy erupts from his body. This storm of energy shimmers with the "
            "colors of the rainbow and boils and crackles with awesome power! $s smile disappears as he realizes a "
            "mysterious power of the ages, @CSuper @gNamek @GFourth@W!@n",
        ),  # 4
    )

    revert_echoes = (
        (
            "@wYou revert from @CSuper @cNamek @GFirst@w.@n",
            "@w$n@w reverts from @CSuper @cNamek @GFirst.@n",
        ),  # 1
        (
            "@wYou revert from @CSuper @cNamek @GSecond@w.@n",
            "@w$n@w reverts from @CSuper @cNamek @GSecond@w.@n",
        ),  # 2
        (
            "@wYou revert from @CSuper @cNamek @GThird@w.@n",
            "@w$n@w reverts from @CSuper @cNamek @GThird@w.@n",
        ),  # 3
        (
            "@wYou revert from @CSuper @cNamek @GFourth@w.@n",
            "@w$n@w reverts from @CSuper @cNamek @GFourth@w.@n",
        ),  # 4
    )

    forms_menu = FormsMenu(
        "              @YSuper @CNamek@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YSuper @CNamek @WFirst  ",
            "@YSuper @CNamek @WSecond ",
            "@YSuper @CNamek @WThird  ",
            "@YSuper @CNamek @WFourth ",
        ),
    )


class Mutant(Race):
    id, key, name = 5, "mutant", "Mutant"
    pc_name, lower_name, abbrev = "Mutant", "mutant", "Mut"
    can_transform = True
    can_revert = True
    size = Size.MEDIUM
    heights, height_die, weights, weight_factor = (141, 150, 140), 10, (46, 54, 39), 89
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("mutant_trans_bonus")

    transform_echoes = (
        (
            "@WYour flesh grows tougher as power surges up from within. Your fingernails grow longer, sharper, and "
            "more claw-like. Lastly your muscles double in size as you achieve your @GFirst @mMutation@W!@n",
            "@C$n@W flesh grows tougher as power surges up around $m. $s fingernails grow longer, sharper, and more "
            "claw-like. Lastly $s muscles double in size as $e achieves $s @GFirst @mMutation@W!@n",
        ),  # 1
        (
            "@WSpikes grow out from your elbows as your power begins to climb to new heights. The muscles along your "
            "forearms grow to double their former size as the spikes growing from your elbows flatten and sharpen into "
            "blades. You have achieved your @GSecond @mMutation@W!@n",
            "@WSpikes grow out from @C$n@W's elbows as $s power begins to climb to new heights. The muscles along $s "
            "forearms grow to double their former size as the spikes growing from $s elbows flatten and sharpen into "
            "blades. $e has achieved your @GSecond @mMutation@W!@n",
        ),  # 2
        (
            "@WA dark cyan aura bursts up around your body as the ground begins to crack beneath you! You scream out "
            "in pain as your power begins to explode! Two large spikes grow out from your shoulder blades as you reach "
            "your @GThird @mMutation!@n",
            "@WA dark cyan aura bursts up around @C$n@W's body as the ground begins to crack beneath $m and $e screams "
            "out in pain as $s power begins to explode! Two large spikes grow out from $s shoulder blades as $e "
            "reaches $s @GThird @mMutation!@n",
        ),  # 3
    )

    revert_echoes = (
        (
            "@wYou revert from @CMutate @GFirst@w.@n",
            "@w$n@w reverts from @CMutate @GFirst.@n",
        ),  # 1
        (
            "@wYou revert from @CMutate @GSecond@w.@n",
            "@w$n@w reverts from @CMutate @GSecond@w.@n",
        ),  # 2
        (
            "@wYou revert from @CMutate @GThird@w.@n",
            "@w$n@w reverts from @CMutate @GThird@w.@n",
        ),  # 3
    )

    forms_menu = FormsMenu(
        "              @YMutate@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YMutate @WFirst  ",
            "@YMutate @WSecond ",
            "@YMutate @WThird  ",
        ),
    )


class Kanassan(Race):
    id, key, name = 6, "kanassan", "Kanassan"
    pc_name, lower_name, abbrev = "Kanassan", "kanassan", "Kan"
    size = Size.MEDIUM
    heights, height_die, weights, weight_factor = (135, 135, 135), 15, (37, 39, 36), 63
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)

    def soft_caps(self, ch: Character) -> tuple[int, ...]:
        return SOFT_CAP_DEMON


class Halfbreed(Race):
    id, key, name = 7, "halfbreed", "Halfbreed"
    pc_name, lower_name, abbrev = "Halfbreed", "halfbreed", "H-B"
    can_transform = True
    can_revert = True
    size = Size.MEDIUM
    heights, height_die, weights, weight_factor = (141, 147, 135), 30, (59, 68, 50), 125
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("halfbreed_trans_bonus")

    transform_echoes = Saiyan.transform_echoes

    revert_echoes = Saiyan.revert_echoes

    legendary_transform = Saiyan.legendary_transform

    legendary_revert = Saiyan.legendary_revert

    transform_echo = Saiyan.transform_echo

    revert_echo = Saiyan.revert_echo

    forms_menu = FormsMenu(
        "              @YSuper @CSaiyan@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YSuper @CSaiyan @WFirst  ",
            "@YSuper @CSaiyan @WSecond ",
            "@YSuper @CSaiyan @WThird  ",
        ),
    )


class BioAndroid(Race):
    id, key, name = 8, "bioandroid", "BioAndroid"
    pc_name, lower_name, abbrev = "Bioandroid", "bioandroid", "Bio"
    mimicable = False
    can_transform = True
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 4

    def soft_caps(self, ch: Character) -> tuple[int, ...]:
        return SOFT_CAP_VARIABLE

    def soft_cap_type(self, ch: Character) -> int:
        return SOFTCAP_VARIABLE

    def form_names(self, ch: Character) -> tuple[tuple[str, int], ...]:
        return (("mature", 1), ("semi-perfect", 2), ("perfect", 3), ("super-perfect", 4))

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("bio_trans_bonus")

    def unlock_problem(self, ch: Character, tier: int) -> str | None:
        return "You need to absorb something to transform!\r\n" if tier > 3 - ch.absorbs else None

    transform_echoes = (
        (
            "@gYou bend over as @rpain@g wracks your body! Your limbs begin to grow out, becoming more defined and "
            "muscular. As your limbs finish growing outward you feel a painful sensation coming from your back as a "
            "long tail with a spike grows out of your back! As the pain subsides you stand up straight and a current "
            "of power shatters part of the ground beneath you. You have @rmatured@g beyond your @Gl@ga@Dr@gv@Ga@ge "
            "stage!@n",
            "@W$n @gbends over as a @rpainful@g look covers $s face! $s limbs begin to grow out, becoming more defined "
            "and muscular. As $s limbs finish growing outward $e screams as a long tail with a spike grows rips out of "
            "$s back! As $e calms $e stands up straight and a current of power shatters part of the ground beneath $m. "
            "$e has @rmatured@g beyond $s @Gl@ga@Dr@gv@Ga@ge stage!@n",
        ),  # 1
        (
            "@WYour exoskeleton begins to glow spectacularly while the shape of your body begins to change. Your tail "
            "shrinks slightly. Your hands, feet, and facial features become more refined. While your body colors "
            "change slightly. The crests on your head change, standing up straighter on either side of your head as "
            "well. As you finish transforming a wave of power floods your being. You have achieved your "
            "@gSemi@D-@GPerfect @BForm@W!@n",
            "@C$n@W's exoskeleton begins to glow spectacularly while the shape of $s body begins to change. $s tail "
            "shrinks slightly. $s hands, feet, and facial features become more refined. While $s body colors change "
            "slightly. The crests on $s head change, standing up straighter on either side of $s head as well. As $e "
            "finishes transforming a wave of power rushes out from $m. $e has achieved $s @gSemi@D-@GPerfect "
            "@BForm@W!@n",
        ),  # 2
        (
            "@WYour whole body is engulfed in blinding light as your exoskeleton begins to change shape! Your hands, "
            "feet, and facial features become more refined and humanoid. While your colors change, becoming more "
            "subdued and neutral. A bright golden aura bursts up around your body as you achieve your @GPerfect "
            "@BForm@W!@n",
            "@C$n@W whole body is engulfed in blinding light as $s exoskeleton begins to change shape! $s hands, feet, "
            "and facial features become more refined and humanoid. While $s colors change, becoming more subdued and "
            "neutral. A bright golden aura bursts up around $s body as $e achieves $s @GPerfect @BForm@W!@n",
        ),  # 3
        (
            "@WA rush of power explodes from your perfect body, crushing nearby debris and sending dust billowing in "
            "all directions. Electricity crackles throughout your aura intensely while your muscles grow slightly "
            "larger but incredibly dense. You smile as you realize that you have taken your perfect form beyond "
            "imagination. You are now @CSuper @GPerfect@W!@n",
            "@WA rush of power explodes from @C$n@W's perfect body, crushing nearby debris and sending dust billowing "
            "in all directions. Electricity crackles throughout $s aura intensely while $s muscles grow slightly "
            "larger but incredibly dense. $e smiles as $e has taken $s perfect form beyond imagination. $e is now "
            "@CSuper @GPerfect@W!@n",
        ),  # 4
    )

    forms_menu = FormsMenu(
        "              @YPerfection@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YMature        ",
            "@YSemi-Perfect  ",
            "@YPerfect       ",
            "@YSuper Perfect ",
        ),
    )


class Android(Race):
    id, key, name = 9, "android", "Android"
    pc_name, lower_name, abbrev = "Android", "android", "And"
    can_transform = True
    noisy_transformations = False
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 6

    def soft_caps(self, ch: Character) -> tuple[int, ...]:
        return SOFT_CAP_FIXED if _plr(ch, PlayerFlag.ABSORB) else SOFT_CAP_VARIABLE

    def soft_cap_type(self, ch: Character) -> int:
        return SOFTCAP_FIXED if _plr(ch, PlayerFlag.ABSORB) else SOFTCAP_VARIABLE

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("android_trans_bonus_sense" if _plr(ch, PlayerFlag.SENSEM) else "android_trans_bonus")

    def unlock_rpp_cost(self, ch: Character, tier: int) -> int:
        return 0 if tier == 1 else 5 if tier == 6 else 1  # the first is free in RPP: it costs PS instead

    def unlock_ps_cost(self, tier: int) -> int:
        return 50 if tier == 1 else 0

    def form_names(self, ch: Character) -> tuple[tuple[str, int], ...]:
        return (("1.0", 1), ("2.0", 2), ("3.0", 3), ("4.0", 4), ("5.0", 5), ("6.0", 6))

    transform_echoes = (
        (
            "@WYou stop for a moment as the nano-machines within your body reprogram and restructure you. You are now "
            "more powerful and efficient!@n",
            "@C$n @Wstops for a moment as the nano-machines within $s body reprogram and restructure $m. $e is now "
            "more powerful and efficient!@n",
        ),
    ) * 6  # the same for every upgrade

    forms_menu = FormsMenu(
        "              @YUpgrade@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@Y1.0 ",
            "@Y2.0 ",
            "@Y3.0 ",
            "@Y4.0 ",
            "@Y5.0 ",
            "@Y6.0 ",
        ),
    )


class Demon(Race):
    id, key, name = 10, "demon", "Demon"
    pc_name, lower_name, abbrev = "Demon", "demon", "Dem"
    mimicable = False
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)

    def soft_caps(self, ch: Character) -> tuple[int, ...]:
        return SOFT_CAP_DEMON


class Majin(Race):
    id, key, name = 11, "majin", "Majin"
    pc_name, lower_name, abbrev = "Majin", "majin", "Maj"
    mimicable = False
    can_transform = True
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def soft_caps(self, ch: Character) -> tuple[int, ...]:
        return SOFT_CAP_VARIABLE

    def soft_cap_type(self, ch: Character) -> int:
        return SOFTCAP_VARIABLE

    def form_names(self, ch: Character) -> tuple[tuple[str, int], ...]:
        return (("affinity", 1), ("super", 2), ("true", 3))

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("majin_trans_bonus")

    def unlock_problem(self, ch: Character, tier: int) -> str | None:
        if tier != 2:
            return None
        if ch.absorbs > 0:
            return "You need to ingest someone before you can use that form.\r\n"
        if ch.level + ch.level_adj + ch.race_level < 50:  # char_get_level()
            return "You must be at least level 50 to reach that form.\r\n"
        return None

    def unlock_rpp_cost(self, ch: Character, tier: int) -> int:
        return 1 if tier == 1 else 2 if tier in (2, 3) else 0

    transform_echoes = (
        (
            "@WA dark pink aura bursts up around your body as images of good and evil fill your mind! You feel the "
            "power within your body growing intensely, reflecting your personal alignment as your body changes!@n",
            "@WA dark pink aura bursts up around @C$n@W's body as images of good and evil fill $s mind! $e feels the "
            "power within $s body growing intensely, reflecting $s personal alignment as $s body changes!@n",
        ),  # 1
        (
            "@WAn intense pink aura surrounds your body as it begins to change, taking on the characteristics of those "
            "you have ingested! Explosions of pink energy burst into existence all around you as your power soars to "
            "sights unseen!@n",
            "@WAn intense pink aura surrounds @C$n@W's body as it begins to change, taking on the characteristics of "
            "those $e has ingested! Explosions of pink energy burst into existence all around $m as $s power soars to "
            "sights unseen!@n",
        ),  # 2
        (
            "@WRipples of intense pink energy rush upwards around your body as it begins to morph into its truest "
            "form! The ground beneath your feet forms into a crater from the very pressure of your rising ki! "
            "Earthquakes shudder throughout the area as your finish morphing!@n",
            "@WRipples of intense pink energy rush upwards around @C$n@W's body as it begins to morph into its truest "
            "form! The ground beneath $s feet forms into a crater from the very pressure of $s rising ki! Earthquakes "
            "shudder throughout the area as $e finishes morphing!@n",
        ),  # 3
    )

    forms_menu = FormsMenu(
        "              @YMorph@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YMorph @WAffinity ",
            "@YMorph @WSuper    ",
            "@YMorph @WTrue     ",
        ),
    )


class Kai(Race):
    id, key, name = 12, "kai", "Kai"
    pc_name, lower_name, abbrev = "Kai", "kai", "Kai"
    can_transform = True
    can_revert = True
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("kai_trans_bonus")

    transform_echoes = (
        (
            "@WThoughts begin to flow through your mind of events throughout your life. The progression leads up to "
            "more recent events and finally to this very moment. All of it's significance overwhelms you momentarily "
            "and your motivation and drive increase. As your attention is drawn back to your surroundings, you feel as "
            "though your thinking, senses, and reflexes have sharpened dramatically.  At the core of your being, a "
            "greater depth of power can be felt.@n",
            "@W$n@W's face tenses, it becoming clear momentarily that they are deep in thought. After a brief lapse in "
            "focus, their attention seems to return to their surroundings. Though it's not apparent why they were so "
            "distracted, something definitely seems different about $m.@n",
        ),  # 1
        (
            "@WYou feel a sudden rush of emotion, escalating almost to a loss of control as your thoughts race. Your "
            "heart begins to beat fast as memories mix with the raw emotion. A faint blue glow begins to surround you. "
            "As your emotions level off, you feel a deeper understanding of the universe as you know it. You visibly "
            "calm back down to an almost steely eyed resolve as you assess your surroundings. The blue aura wicks "
            "around you for a few moments and then dissipates. Thought it's full impact is not yet clear to you, you "
            "are left feeling as though both your power and inner strength have turned into nearly bottomless wells.@n",
            "@W$n@W's appears to be hit by some sudden pangs of agony, their face contorted in pain.  After a moment a "
            "faint blue aura appears around them, glowing brighter as time passes. You can feel something in the pit "
            "of your stomach, letting you know that something very significant is changing around you. Before long "
            "$n@W's aura fades, leaving a very determined looking person in your presence.@n",
        ),  # 2
        (
            "@WYour minds' eye becomes overwhelmed by secrets unimaginable. The threads of the very universe become "
            "visible in your heightened state of awareness. Reaching out, a single thread vibrates, producing a @Rred "
            "@Wcolor -- yours. Your fingertips brush against it and your senses become clouded by a vast expanse of "
            "white color and noise. As your vision and hearing return, you understand the threads tying every living "
            "being together. Your awareness has expanded beyond comprehension!@n",
            "@C$n@W's eyes grow wide, mouth agape. $s body begins to shiver uncontrollably! $s arms reaches out "
            "cautiously before falling back down to $s side. $s face relaxes visibly, features returning to a normal "
            "state. $s irises remain larger than before, a slight smile softening $s gaze.@n",
        ),  # 3
    )

    revert_echoes = (
        (
            "@wYou revert from @CMystic @GFirst@w.@n",
            "@w$n@w reverts from @CMystic @GFirst.@n",
        ),  # 1
        (
            "@wYou revert from @CMystic @GSecond@w.@n",
            "@w$n@w reverts from @CMystic @GSecond@w.@n",
        ),  # 2
        (
            "@wYou revert from @CMystic @GThird@w.@n",
            "@w$n@w reverts from @CMystic @GThird@w.@n",
        ),  # 3
    )

    forms_menu = FormsMenu(
        "              @YMystic@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YMystic @WFirst     ",
            "@YMystic @WSecond    ",
            "@YMystic @WThird     ",
        ),
    )


class Truffle(Race):
    id, key, name = 13, "truffle", "Truffle"
    pc_name, lower_name, abbrev = "Truffle", "truffle", "Tru"
    can_transform = True
    size = Size.SMALL
    heights, height_die, weights, weight_factor = (40, 50, 45), 16, (16, 24, 9), 8
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def trans_table(self, ch: Character) -> list[TransformBonus]:
        return _table("truffle_trans_bonus")

    transform_echoes = (
        (
            "@WYour mind accelerates working through the mysteries of the universe while at the same time your body "
            "begins to change! Innate nano-technology within your body begins to activate, forming flexible metal "
            "plating across parts of your skin!@n",
            "@C$n@W begins to write complicated calculations in the air as though $e were possessed while at the same "
            "time $s body begins to change! Innate nano-technology within $s body begins to activate, forming flexible "
            "metal plating across parts of $s skin!@n",
        ),  # 1
        (
            "@WComplete understanding of every physical thing floods your mind as the nano-technology within you "
            "continues to change your body! Your eyes change; becoming glassy, hard, and glowing. Your muscles merge "
            "with a nano-fiber strengthening them at the molecular level! Finally your very bones become plated in "
            "nano-metals that have yet to be invented naturally!@n",
            "@C$n@.s nano-technology continues to change $s body! $s eyes change; becoming glassy, hard, and glowing. "
            "$s muscles merge with a nano-fiber strengthening them at the molecular level! Finally $s very bones "
            "become plated in nano-metals that have yet to be invented naturally!@n",
        ),  # 2
        (
            "@WYou have reached the final stage of enlightenment and the nano-technology thriving inside you begin to "
            "initiate the changes! Your neural pathways become refined, your reflexes honed, your auditory and ocular "
            "senses sharpening far beyond normal levels! Your gravitational awareness improves, increasing sensitivity "
            "and accuracy in your equilibrum!@n",
            "@C$n begins to mumble quietly, slowly at first and gradually picking up speed. A glint is seen from $s "
            "eyes and $s arms reach outwards briefly as $e appears to catch his balance. $s arms drop back to $s sides "
            "as balance is regained, a vicious smile on $s face.@n",
        ),  # 3
    )

    forms_menu = FormsMenu(
        "              @YAscend@n\r\n",
        "@b------------------------------------------------@n\r\n",
        (
            "@YAscend @WFirst  ",
            "@YAscend @WSecond ",
            "@YAscend @WThird ",
        ),
    )


class Hoshijin(Race):
    id, key, name = 14, "hoshijin", "Hoshijin"
    pc_name, lower_name, abbrev = "Hoshijin", "hoshijin", "Hos"
    mimicable = False
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)


class Animal(Race):
    id, key, name = 15, "animal", "Animal"
    pc_name, lower_name, abbrev = "animal", "animal", "Ict"
    playable = False
    mimicable = False
    people = False
    size = Size.FINE
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Saiba(Race):
    id, key, name = 16, "saiba", "Saiba"
    pc_name, lower_name, abbrev = "Saiba", "saiba", "Sab"
    playable = False
    mimicable = False
    people = False
    size = Size.LARGE
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Serpent(Race):
    id, key, name = 17, "serpent", "Serpent"
    pc_name, lower_name, abbrev = "Serpent", "serpent", "Ser"
    playable = False
    mimicable = False
    people = False
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Ogre(Race):
    id, key, name = 18, "ogre", "Ogre"
    pc_name, lower_name, abbrev = "Ogre", "ogre", "Trl"
    playable = False
    mimicable = False
    size = Size.LARGE
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Yardratian(Race):
    id, key, name = 19, "yardratian", "Yardratian"
    pc_name, lower_name, abbrev = "Yardratian", "yardratian", "Dra"
    playable = False
    mimicable = False
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Arlian(Race):
    id, key, name = 20, "arlian", "Arlian"
    pc_name, lower_name, abbrev = "Arlian", "arlian", "Arl"
    mimicable = False
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 0, 1, 1, 0, 0, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)


class Dragon(Race):
    id, key, name = 21, "dragon", "Dragon"
    pc_name, lower_name, abbrev = "Dragon", "dragon", "Mnd"
    playable = False
    mimicable = False
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Mechanical(Race):
    id, key, name = 22, "mechanical", "Mechanical"
    pc_name, lower_name, abbrev = "mechanical", "mechanical", "Mec"
    playable = False
    mimicable = False
    people = False
    size = Size.MEDIUM
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)


class Spirit(Race):
    id, key, name = 23, "spirit", "Spirit"
    pc_name, lower_name, abbrev = "Spirit", "spirit", "Spi"
    playable = False
    mimicable = False
    size = Size.TINY
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)


Race.HUMAN = cast(Human, Race.by_id(0))
Race.SAIYAN = cast(Saiyan, Race.by_id(1))
Race.ICER = cast(Icer, Race.by_id(2))
Race.KONATSU = cast(Konatsu, Race.by_id(3))
Race.NAMEK = cast(Namekian, Race.by_id(4))
Race.MUTANT = cast(Mutant, Race.by_id(5))
Race.KANASSAN = cast(Kanassan, Race.by_id(6))
Race.HALFBREED = cast(Halfbreed, Race.by_id(7))
Race.BIO = cast(BioAndroid, Race.by_id(8))
Race.ANDROID = cast(Android, Race.by_id(9))
Race.DEMON = cast(Demon, Race.by_id(10))
Race.MAJIN = cast(Majin, Race.by_id(11))
Race.KAI = cast(Kai, Race.by_id(12))
Race.TRUFFLE = cast(Truffle, Race.by_id(13))
Race.HOSHIJIN = cast(Hoshijin, Race.by_id(14))
Race.ANIMAL = cast(Animal, Race.by_id(15))
Race.SAIBA = cast(Saiba, Race.by_id(16))
Race.SERPENT = cast(Serpent, Race.by_id(17))
Race.OGRE = cast(Ogre, Race.by_id(18))
Race.YARDRATIAN = cast(Yardratian, Race.by_id(19))
Race.ARLIAN = cast(Arlian, Race.by_id(20))
Race.DRAGON = cast(Dragon, Race.by_id(21))
Race.MECHANICAL = cast(Mechanical, Race.by_id(22))
Race.SPIRIT = cast(Spirit, Race.by_id(23))


# What a bio-android can have the genomes of, by the numbers the files and menus have (from 1)
GENOMES: tuple[Race, ...] = (
    Race.HUMAN,
    Race.SAIYAN,
    Race.NAMEK,
    Race.ICER,
    Race.TRUFFLE,
    Race.ARLIAN,
    Race.KAI,
    Race.KONATSU,
)


def genome_by_id(n: int) -> Race | None:
    """The genome of that number; None for a number without one."""
    return GENOMES[n - 1] if 1 <= n <= len(GENOMES) else None


def genome_id(race: Race) -> int:
    return GENOMES.index(race) + 1


def genome_name(race: Race) -> str:
    """A genome's name: its race's, but for the Nameks'."""
    return "Namek" if race is Race.NAMEK else race.name
