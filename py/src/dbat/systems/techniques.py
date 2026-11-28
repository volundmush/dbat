"""What the ki and physical attacks share, as libs/dbat/src/systems/techniques.cpp: zanzoken, position, charge and
targeting, burns, the scenery an impact wrecks, fireshields, an android's absorbing, being knocked down, broken arms.
The C++'s out-parameters come back as a tuple."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    BONUS_FIREPRONE,
    BONUS_FIREPROOF,
    POS_RESTING,
    POS_SITTING,
    POS_SLEEPING,
    SECT_INSIDE,
    SECT_UNDERWATER,
    SECT_WATER_NOSWIM,
    SECT_WATER_SWIM,
    SKILL_ABSORB,
    act_to,
    aff_flag,
    find_flag,
)
from dbat.entities.accessors import (
    char_get_aff_abils_con,
    char_get_bonuses,
    char_get_fighting,
    char_get_limb_condition,
    char_set_limb_condition,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_aff_set,
    char_get_skill,
    char_get_speedi,
    char_has_arms,
    char_is_android,
    char_is_demon,
    char_is_icer,
    char_is_npc,
    getCurPL,
    getCurST,
    getMaxKI,
    incCurKI,
    send_to_char,
)
from dbat.entities.room_utils import room_contents_slot, room_get_geffect, room_sect, room_set_geffect
from dbat.structs import GameWorld, char_data, id_list, obj_data, room_vnum
from dbat.util.cint import cdiv, int32
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import parse_int
lazy from dbat.net.messages import act, act_target
lazy from dbat.systems.fight import impact_sound
lazy from dbat.systems.search import get_char_vis, get_obj_in_list_vis, search_target

__all__ = [
    "tech_handle_android_absorb",
    "tech_handle_arms",
    "tech_handle_burn",
    "tech_handle_charge",
    "tech_handle_crashdown",
    "tech_handle_fireshield",
    "tech_handle_posmodifier",
    "tech_handle_targeting",
    "tech_handle_zanzoken",
    "tech_impact_scenery",
]


def tech_handle_zanzoken(g: GameWorld, ch: char_data, vict: char_data, name: str) -> bool:
    """Whether the attack goes on: False when vict's zanzoken avoids it."""
    if (
        ((not char_is_npc(vict) and char_is_icer(vict) and rand_number(g, 1, 30) >= 28) or char_aff_flagged(vict, aff_flag.zanzoken))
        and getCurST(g, vict) >= 1 and vict.position != POS_SLEEPING
    ):  # fmt: skip
        if not char_aff_flagged(ch, aff_flag.zanzoken) or (
            char_aff_flagged(ch, aff_flag.zanzoken)
            and char_get_speedi(g, ch) + rand_number(g, 1, 5) < char_get_speedi(g, vict) + rand_number(g, 1, 5)
        ):
            act(
                g,
                str_format("@C$N@c disappears, avoiding your {} before reappearing!@n", name),
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                str_format("@cYou disappear, avoiding @C$n's@c {} before reappearing!@n", name),
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                str_format("@C$N@c disappears, avoiding @C$n's@c {} before reappearing!@n", name),
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            if char_aff_flagged(ch, aff_flag.zanzoken):
                char_aff_set(ch, aff_flag.zanzoken, False)
            char_aff_set(vict, aff_flag.zanzoken, False)
            return False
        act(
            g,
            "@C$N@c disappears, trying to avoid your attack but your zanzoken is faster!@n",
            False,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        act(
            g,
            "@cYou zanzoken to avoid the attack but @C$n's@c zanzoken is faster!@n",
            False,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
        act(
            g,
            "@C$N@c disappears, trying to avoid @C$n's@c attack but @C$n's@c zanzoken is faster!@n",
            False,
            ch,
            None,
            vict,
            act_target(act_to.notvict),
        )
        char_aff_set(vict, aff_flag.zanzoken, False)
        char_aff_set(ch, aff_flag.zanzoken, False)
    return True


def tech_handle_posmodifier(vict: char_data, pry: int, blk: int, dge: int, prob: int) -> tuple[int, int, int, int]:
    """The defenses and the attack's chance, as vict's position changes them: (pry, blk, dge, prob). Sleeping falls
    through to resting, and resting to sitting."""
    pos = vict.position
    if pos == POS_SLEEPING:
        pry = blk = dge = 0
        prob += 50
    if pos in (POS_SLEEPING, POS_RESTING):
        pry, blk, dge = cdiv(pry, 4), cdiv(blk, 4), cdiv(dge, 4)
        prob += 25
    if pos in (POS_SLEEPING, POS_RESTING, POS_SITTING):
        pry, blk, dge = cdiv(pry, 2), cdiv(blk, 2), cdiv(dge, 2)
        prob += 10
    return pry, blk, dge, prob


def tech_handle_charge(g: GameWorld, ch: char_data, arg: str, minimum: float, attperc: float) -> tuple[bool, float]:
    """The share of their charge an attack uses, by the percentage they asked for: (whether it's acceptable, the
    share)."""
    if arg:
        adjust = float(parse_int(arg)) * 0.01
        if adjust < 0.01 or adjust > 1.00:
            send_to_char(
                g,
                ch,
                "If you are going to supply a percentage of your charge to use then use an acceptable number (1-100)\r\n",
            )
            return False, attperc
        if minimum <= adjust < attperc:
            attperc = adjust
        elif adjust < minimum:
            attperc = minimum
    return True, attperc


def tech_handle_targeting(g: GameWorld, ch: char_data, arg: str) -> tuple[bool, char_data | None, obj_data | None]:
    """Who or what an attack is aimed at: someone here by that name, else whoever they're fighting, else something here
    by that name. (whether there is one, the victim, the object)"""
    vict = get_char_vis(g, ch, search_target(arg), find_flag.char_room) if arg else None
    if vict is None:
        foe = char_get_fighting(g, ch)
        if foe is not None and foe.in_room == ch.in_room:
            return True, foe, None
        obj = get_obj_in_list_vis(g, ch, search_target(arg), room_contents_slot(g, ch.in_room) or id_list())
        if obj is None:
            send_to_char(g, ch, "Nothing around here by that name.\r\n")
            return False, None, None
        return True, None, obj
    return True, vict, None


def tech_handle_burn(g: GameWorld, ch: char_data, vict: char_data, face: int) -> None:
    if (
        not char_aff_flagged(vict, aff_flag.burned)
        and rand_number(g, 1, 4) == face
        and not char_is_demon(vict)
        and not char_get_bonuses(vict, BONUS_FIREPROOF)
    ):
        send_to_char(g, vict, "@RYou are burned by the attack!@n\r\n")
        send_to_char(g, ch, "@RThey are burned by the attack!@n\r\n")
        char_aff_set(vict, aff_flag.burned, True)
    elif char_get_bonuses(vict, BONUS_FIREPROOF) or char_is_demon(vict):
        send_to_char(g, ch, "@RThey appear to be fireproof!@n\r\n")
    elif char_get_bonuses(vict, BONUS_FIREPRONE):
        send_to_char(g, vict, "@RYou are extremely flammable and are burned by the attack!@n\r\n")
        send_to_char(g, ch, "@RThey are easily burned!@n\r\n")
        char_aff_set(vict, aff_flag.burned, True)


# The scenery an impact wrecks: (to ch, to the room if it differs); an empty one is nothing, and outdoors' second is
# lava, if the ground is quiet
_OUTDOORS = (
    ("Debris is thrown into the air and showers down thunderously!", ""),
    ("Lava spews up through cracks in the ground, roaring into the sky as a large column of molten rock!", ""),
    ("A cloud of dust envelopes the entire area!", ""), ("The surrounding area roars and shudders from the impact!", ""),
    ("The ground shatters apart from the stress of the impact!", ""),
    ("The explosion continues to burn spreading out and devouring some more of the ground before dying out.", ""),
    ("", ""), ("", ""),
)  # fmt: skip
_UNDERWATER = (
    ("The water churns violently!", ""), ("Large bubbles rise from the movement!", ""),
    ("The water collapses in on the hole created!", "The water collapses in on the hole create!"),
)  # fmt: skip
_WATER = (
    ("A huge column of water erupts from the impact!", ""), ("The impact briefly causes a swirling vortex of water!", ""),
    ("A huge depression forms in the water and erupts into a wave from the impact!", ""),
)  # fmt: skip
_INSIDE = (
    ("Debris is thrown into the air and showers down thunderously!", ""),
    ("The structure of the surrounding room cracks and quakes from the blast!", ""),
    ("Parts of the ceiling collapse, crushing into the floor!", ""),
    ("The surrounding area roars and shudders from the impact!", ""),
    ("The ground shatters apart from the stress of the impact!", ""),
    ("The walls of the surrounding room crack in the same instant!", ""), ("", ""), ("", ""),
)  # fmt: skip


def tech_impact_scenery(
    g: GameWorld, ch: char_data, vict: char_data | None, where: room_vnum | None, lava: int, water_too: bool = False
) -> None:
    def show(sc: tuple[str, str]) -> None:
        if not sc[0]:
            return
        act(g, sc[0], True, ch, None, vict, act_target(act_to.actor))
        act(g, sc[1] or sc[0], True, ch, None, vict, act_target(act_to.room))

    sect = room_sect(g, where)

    if sect != SECT_INSIDE and (water_too or sect not in (SECT_UNDERWATER, SECT_WATER_SWIM, SECT_WATER_NOSWIM)):
        impact_sound(g, ch, "@wA loud roar is heard nearby!@n\r\n")
        roll = rand_number(g, 1, 8)
        if roll != 2:
            show(_OUTDOORS[roll - 1])
        elif rand_number(g, 1, 4) == 4 and room_get_geffect(g, where) == 0:
            room_set_geffect(g, where, lava)
            show(_OUTDOORS[1])
    if sect == SECT_UNDERWATER:
        show(_UNDERWATER[rand_number(g, 1, 3) - 1])
    if sect in (SECT_WATER_SWIM, SECT_WATER_NOSWIM):
        show(_WATER[rand_number(g, 1, 3) - 1])
    if sect == SECT_INSIDE:
        impact_sound(g, ch, "@wA loud roar is heard nearby!@n\r\n")
        show(_INSIDE[rand_number(g, 1, 8) - 1])


def tech_handle_fireshield(g: GameWorld, ch: char_data, vict: char_data, part: str) -> None:
    from dbat.systems.combat import hurt

    if (
        getCurPL(g, vict) > 0
        and not char_aff_flagged(vict, aff_flag.spirit)
        and char_aff_flagged(vict, aff_flag.fireshield)
        and not char_get_bonuses(ch, BONUS_FIREPROOF)
        and not char_is_demon(ch)
    ):
        part_name = part or "body"
        act(
            g,
            str_format("@c$N's@W fireshield burns your {}!@n", part_name),
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        act(
            g,
            str_format("@C$n's@W {} is burned by your fireshield!@n", part_name),
            True,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
        act(
            g,
            str_format("@c$n's@W {} is burned by @C$N's@W fireshield!@n", part_name),
            True,
            ch,
            None,
            vict,
            act_target(act_to.notvict),
        )
        dmg = int(getMaxKI(g, vict) * 0.02)
        vict.lastattack += 1000
        hurt(g, 0, 0, vict, ch, None, dmg, 0)
        if char_get_bonuses(ch, BONUS_FIREPRONE):
            send_to_char(g, ch, "@RYou are extremely flammable and are burned by the attack!@n\r\n")
            send_to_char(g, vict, "@RThey are easily burned!@n\r\n")
            char_aff_set(ch, aff_flag.burned, True)
        elif char_get_aff_abils_con(ch) < axion_dice(g, 0):
            send_to_char(g, ch, "@RYou are badly burned!@n\r\n")
            send_to_char(g, vict, "@RThey are burned!@n\r\n")
            char_aff_set(ch, aff_flag.burned, True)
    elif (
        getCurPL(g, vict) > 0
        and not char_aff_flagged(vict, aff_flag.spirit)
        and char_aff_flagged(vict, aff_flag.fireshield)
        and (char_get_bonuses(ch, BONUS_FIREPROOF) or char_is_demon(ch))
    ):
        send_to_char(g, vict, "@RThey appear to be fireproof!@n\r\n")


def tech_handle_android_absorb(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    if char_is_android(vict) and char_has_arms(g, vict) and char_get_skill(vict, SKILL_ABSORB) > rand_number(g, 1, 140):
        act(
            g,
            "@C$N@W absorbs your ki attack and all your charged ki with $S hand!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        act(
            g,
            "@WYou absorb @C$n's@W ki attack and all $s charged ki with your hand!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
        act(
            g,
            "@C$N@W absorbs @c$n's@W ki attack and all $s charged ki with $S hand!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.notvict),
        )
        amot = int32(ch.charge)  # (an int in the C++)
        if char_is_npc(ch):
            amot = int32(cdiv(getMaxKI(g, ch), 20))
        if vict.charge + amot > getMaxKI(g, vict):
            incCurKI(g, vict, getMaxKI(g, vict) - vict.charge, True)
            vict.charge = getMaxKI(g, vict)
        else:
            vict.charge += amot
        return True
    return False


def tech_handle_crashdown(g: GameWorld, ch: char_data, vict: char_data) -> None:
    from dbat.systems.combat import handle_knockdown

    if char_aff_flagged(vict, aff_flag.flying):
        act(g, "@w$N@w is knocked out of the air!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@wYou are knocked out of the air!@n", True, ch, None, vict, act_target(act_to.vict))
        act(g, "@w$N@w is knocked out of the air!@n", True, ch, None, vict, act_target(act_to.notvict))
        char_aff_set(vict, aff_flag.flying, False)
        vict.altitude = 0
        vict.position = POS_SITTING
    else:
        handle_knockdown(g, vict)


def tech_handle_arms(g: GameWorld, ch: char_data) -> bool:
    if not char_has_arms(g, ch):
        send_to_char(g, ch, "You have no available arms!\r\n")
        return False
    if 0 < char_get_limb_condition(ch, 0) < 50 and char_get_limb_condition(ch, 1) < 0:
        send_to_char(g, ch, "Using your broken right arm has damaged it more!@n\r\n")
        char_set_limb_condition(ch, 0, char_get_limb_condition(ch, 0) - rand_number(g, 3, 5))
        if char_get_limb_condition(ch, 0) < 0:
            act(g, "@RYour right arm has fallen apart!@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@r$n@R's right arm has fallen apart!@n", True, ch, None, None, act_target(act_to.room))
    elif 0 < char_get_limb_condition(ch, 1) < 50 and char_get_limb_condition(ch, 0) < 0:
        send_to_char(g, ch, "Using your broken left arm has damaged it more!@n\r\n")
        char_set_limb_condition(ch, 1, char_get_limb_condition(ch, 1) - rand_number(g, 3, 5))
        if char_get_limb_condition(ch, 1) < 0:
            act(g, "@RYour left arm has fallen apart!@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@r$n@R's left arm has fallen apart!@n", True, ch, None, None, act_target(act_to.room))
    return True
