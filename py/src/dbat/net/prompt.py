"""The prompt, as libs/dbat/src/net/prompt.cpp."""

# ruff: noqa: SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    CON_EXDESC,
    CON_PLAYING,
    HUNGER,
    MAX_PROMPT_LENGTH,
    POS_RESTING,
    POS_SITTING,
    POS_SLEEPING,
    THIRST,
    aff_flag,
    player_flag,
    pref_flag,
    song_types,
)
from dbat.db.etc.mail_file import has_mail
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_barrier,
    char_get_charge,
    char_get_combo,
    char_get_conditions,
    char_get_drag,
    char_get_exp,
    char_get_fury,
    char_get_gold,
    char_get_idnum,
    char_get_invis_level,
    char_get_kaioken,
    char_get_max_ki,
    char_get_position,
    char_get_powerattack,
    char_get_practice_points,
    char_get_sits,
    char_set_charge,
    obj_get_short_description,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_get_ki,
    char_get_level,
    char_get_name,
    char_is_halfbreed,
    char_is_npc,
    char_plr_flagged,
    char_prf_flagged,
    getCurHealth,
    getCurHealthPercent,
    getCurKI,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxKI,
    getMaxPL,
    getMaxPLTrans,
    getMaxST,
    has_group,
    isWeightedPL,
    report_party_health,
)
from dbat.structs import GameWorld, descriptor_data
from dbat.systems.class_ import level_exp
from dbat.util.cint import cdiv, int32, int64, nn
from dbat.util.formatting import str_format
from dbat.util.stringutils import CAP, add_commas

__all__ = ["make_prompt"]


def make_prompt(g: GameWorld, d: descriptor_data) -> str:
    """The prompt for d: the editor's, or a player's (what they asked to see), or a switched immortal's mob's name.
    Truncated at MAX_PROMPT_LENGTH - 1 characters, at the end."""
    prompt: str = ""
    flagged = False
    ch = d.character
    if d.str is not None:
        ch = nn(ch)
        if d.connected == CON_EXDESC:
            prompt = "Enter Description(/h for editor help)> "
        elif char_plr_flagged(ch, player_flag.writing) and not char_plr_flagged(ch, player_flag.mailing):
            prompt = "Enter Message(/h for editor help)> "
        elif char_plr_flagged(ch, player_flag.mailing):
            prompt = "Enter Mail Message(/h for editor help)> "
        else:
            prompt = "Enter Message> "
    elif d.connected == CON_PLAYING and not char_is_npc(nn(ch)):
        ch = nn(ch)
        if char_get_invis_level(g, ch):
            prompt += str_format("i{:d} ", char_get_invis_level(g, ch))
        if char_prf_flagged(g, ch, pref_flag.dispauto) and char_get_level(ch) >= 500:
            if int64(getCurPL(g, ch) << 2) < getEffMaxPL(g, ch):
                prompt += str_format("PL: {:d} ", getCurPL(g, ch))
            if int64(getCurST(g, ch) << 2) < getMaxST(g, ch):
                prompt += str_format("STA: {:d} ", (getCurST(g, ch)))
            if int64(char_get_ki(ch) << 2) < char_get_max_ki(ch):
                prompt += str_format("KI: {:d} ", char_get_ki(ch))
        else:
            prompt += "@w"
            if char_plr_flagged(ch, player_flag.selfd):
                prompt += str_format(
                    "@D[@RSELF-D@r: @w{}@D]@n", ("READY" if char_plr_flagged(ch, player_flag.selfd2) else "PREP")
                )
                flagged = True
            if (
                char_is_halfbreed(ch)
                and not char_plr_flagged(ch, player_flag.fury)
                and char_prf_flagged(g, ch, pref_flag.fury)
            ):
                prompt += str_format("@D[@mFury@W: @r{:d}@D]@w", char_get_fury(ch))
                flagged = True
            if (
                char_is_halfbreed(ch)
                and char_plr_flagged(ch, player_flag.fury)
                and char_prf_flagged(g, ch, pref_flag.fury)
            ):
                prompt += "@D[@mFury@W: @rENGAGED@D]@w"
                flagged = True
            if (
                has_mail(g, char_get_idnum(ch))
                and not char_prf_flagged(g, ch, pref_flag.nmwarn)
                and (char_get_admlevel(ch) > 0)
            ):
                prompt += "CHECK MAIL - "
                flagged = True
            if char_get_kaioken(ch) > 0 and char_get_admlevel(ch) > 0:
                prompt += str_format("KAIOKEN X{:d} - ", char_get_kaioken(ch))
                flagged = True
            if char_get_powerattack(ch) > 0:
                prompt += str_format("{} - ", song_types[char_get_powerattack(ch)])
                flagged = True
            if char_get_kaioken(ch) > 0 and char_get_admlevel(ch) <= 0:
                prompt += str_format("KAIOKEN X{:d} - ", char_get_kaioken(ch))
                flagged = True
            if (
                has_mail(g, char_get_idnum(ch))
                and (char_get_admlevel(ch) <= 0)
                and not char_prf_flagged(g, ch, pref_flag.nmwarn)
            ):
                prompt += "CHECK MAIL - "
                flagged = True
            if d.snooping and d.snooping.character is not None:
                prompt += str_format("Snooping: ({}) - ", char_get_name(d.snooping.character))
                flagged = True
            dragged = char_get_drag(g, ch)
            if dragged is not None:
                prompt += str_format("Dragging: ({}) - ", char_get_name(dragged))
                flagged = True
            if char_prf_flagged(g, ch, pref_flag.buildwalk):
                prompt += "BUILDWALKING - "
                flagged = True
            if char_aff_flagged(ch, aff_flag.flying) and not char_prf_flagged(g, ch, pref_flag.nodec):
                prompt += "FLYING - "
                flagged = True
            if char_aff_flagged(ch, aff_flag.hide) and not char_prf_flagged(g, ch, pref_flag.nodec):
                prompt += "HIDING - "
                flagged = True
            if char_plr_flagged(ch, player_flag.spar) and not char_prf_flagged(g, ch, pref_flag.nodec):
                prompt += "SPARRING - "
                flagged = True
            if char_plr_flagged(ch, player_flag.noshout):
                prompt += "MUTED - "
                flagged = True
            if char_get_combo(ch) == 51:
                prompt += "Combo (Bash) - "
                flagged = True
            if char_get_combo(ch) == 52:
                prompt += "Combo (Headbutt) - "
                flagged = True
            if char_get_combo(ch) == 56:
                prompt += "Combo (Tailwhip) - "
                flagged = True
            if char_get_combo(ch) == 0:
                prompt += "Combo (Punch) - "
                flagged = True
            if char_get_combo(ch) == 1:
                prompt += "Combo (Kick) - "
                flagged = True
            if char_get_combo(ch) == 2:
                prompt += "Combo (Elbow) - "
                flagged = True
            if char_get_combo(ch) == 3:
                prompt += "Combo (Knee) - "
                flagged = True
            if char_get_combo(ch) == 4:
                prompt += "Combo (Roundhouse) - "
                flagged = True
            if char_get_combo(ch) == 5:
                prompt += "Combo (Uppercut) - "
                flagged = True
            if char_get_combo(ch) == 6:
                prompt += "Combo (Slam) - "
                flagged = True
            if char_get_combo(ch) == 8:
                prompt += "Combo (Heeldrop) - "
                flagged = True
            if char_prf_flagged(g, ch, pref_flag.afk) and not char_prf_flagged(g, ch, pref_flag.nodec):
                prompt += "AFK - "
                flagged = True
            if char_plr_flagged(ch, player_flag.fishing) and not char_prf_flagged(g, ch, pref_flag.nodec):
                prompt += "FISHING -"
                flagged = True
            if flagged:
                prompt += "@n\n"
            if (char_get_sits(g, ch) and char_plr_flagged(ch, player_flag.healt)) and not char_prf_flagged(
                g, ch, pref_flag.nodec
            ):
                prompt += "@c<@CFloating inside a healing tank@c>@n\r\n"
                flagged = True
            if (char_get_sits(g, ch) and char_get_position(ch) == POS_SITTING) and not char_prf_flagged(
                g, ch, pref_flag.nodec
            ):
                prompt += str_format("Sitting on: {}\r\n", obj_get_short_description(nn(char_get_sits(g, ch))))
                flagged = True
            if (char_get_sits(g, ch) and char_get_position(ch) == POS_RESTING) and not char_prf_flagged(
                g, ch, pref_flag.nodec
            ):
                prompt += str_format("Resting on: {}\r\n", obj_get_short_description(nn(char_get_sits(g, ch))))
                flagged = True
            if (char_get_sits(g, ch) and char_get_position(ch) == POS_SLEEPING) and not char_prf_flagged(
                g, ch, pref_flag.nodec
            ):
                prompt += str_format("Sleeping on: {}\r\n", obj_get_short_description(nn(char_get_sits(g, ch))))
                flagged = True
            if char_aff_flagged(ch, aff_flag.position) and not char_prf_flagged(g, ch, pref_flag.nodec):
                prompt += "(Best Position)\r\n"
                flagged = True
            if float(char_get_charge(ch)) < getMaxKI(g, ch) * 0.01 and char_get_charge(ch) > 0:
                char_set_charge(ch, 0)
            if char_get_charge(ch) > 0:
                charge = char_get_charge(ch)
                if not char_prf_flagged(g, ch, pref_flag.nodec) and not char_prf_flagged(g, ch, pref_flag.disperc):
                    if charge >= getMaxKI(g, ch):
                        prompt += "@CCharge @D[@G==@D<@RMAX@D>@G===@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.95:
                        prompt += "@CCharge @D[@G=========-@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.9:
                        prompt += "@CCharge @D[@G=========@g-@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.85:
                        prompt += "@CCharge @D[@G========-@g-@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.80:
                        prompt += "@CCharge @D[@G========@g--@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.75:
                        prompt += "@CCharge @D[@G=======-@g--@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.70:
                        prompt += "@CCharge @D[@G=======@g---@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.65:
                        prompt += "@CCharge @D[@G======-@g---@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.60:
                        prompt += "@CCharge @D[@G======@g----@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.55:
                        prompt += "@CCharge @D[@G=====-@g----@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.50:
                        prompt += "@CCharge @D[@G=====@g-----@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.45:
                        prompt += "@CCharge @D[@G====-@g-----@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.40:
                        prompt += "@CCharge @D[@G====@g------@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.35:
                        prompt += "@CCharge @D[@G===-@g------@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.30:
                        prompt += "@CCharge @D[@G===@g-------@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.25:
                        prompt += "@CCharge @D[@G==-@g-------@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.20:
                        prompt += "@CCharge @D[@G==@g--------@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.15:
                        prompt += "@CCharge @D[@G=-@g--------@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.10:
                        prompt += "@CCharge @D[@G=@g---------@D]@n\n"
                    elif float(charge) >= getMaxKI(g, ch) * 0.05:
                        prompt += "@CCharge @D[@G-@g---------@D]@n\n"
                    else:
                        prompt += "@CCharge @D[@g----------@D]@n\n"
                if char_prf_flagged(g, ch, pref_flag.disperc) and not char_prf_flagged(g, ch, pref_flag.nodec):
                    if char_get_charge(ch) > 0:
                        perc = cdiv(char_get_charge(ch) * 100, getMaxKI(g, ch))
                        prompt += str_format("@D[@BCharge@Y: @C{:d}{}@D]@n\n", perc, "%")
                if char_prf_flagged(g, ch, pref_flag.nodec):
                    if charge > 0:
                        perc = cdiv(charge * 100, getMaxKI(g, ch))
                        prompt += str_format("Ki is charged to {:d} percent.\n", perc)
            if char_aff_flagged(ch, aff_flag.fireshield):
                prompt += "@D(@rF@RI@YR@rE@RS@YH@rI@RE@YL@rD@D)@n\n"
            if char_aff_flagged(ch, aff_flag.sanctuary):
                if char_prf_flagged(g, ch, pref_flag.disperc) and not char_prf_flagged(g, ch, pref_flag.nodec):
                    if char_get_barrier(ch) > 0:
                        perc = cdiv(char_get_barrier(ch) * 100, getMaxKI(g, ch))
                        prompt += str_format("@D[@GBarrier@Y: @B{:d}{}@D]@n\n", perc, "%")
                if not char_prf_flagged(g, ch, pref_flag.nodec) and not char_prf_flagged(g, ch, pref_flag.disperc):
                    if float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.75:
                        prompt += "@BBarrier @D[@C==MAX==@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.70:
                        prompt += "@BBarrier @D[@C=======@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.65:
                        prompt += "@BBarrier @D[@C======-@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.60:
                        prompt += "@BBarrier @D[@C======@c-@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.55:
                        prompt += "@BBarrier @D[@C=====-@c-@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.50:
                        prompt += "@BBarrier @D[@C=====@c--@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.45:
                        prompt += "@BBarrier @D[@C====-@c--@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.40:
                        prompt += "@BBarrier @D[@C====@c---@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.35:
                        prompt += "@BBarrier @D[@C===-@c---@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.30:
                        prompt += "@BBarrier @D[@C===@c----@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.25:
                        prompt += "@BBarrier @D[@C==-@c----@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.20:
                        prompt += "@BBarrier @D[@C==@c-----@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.15:
                        prompt += "@BBarrier @D[@C=-@c-----@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.10:
                        prompt += "@BBarrier @D[@C=@c------@D]@n\n"
                    elif float(char_get_barrier(ch)) >= getMaxKI(g, ch) * 0.05:
                        prompt += "@BBarrier @D[@C-@c------@D]@n\n"
                    elif float(char_get_barrier(ch)) < getMaxKI(g, ch) * 0.05:
                        prompt += "@BBarrier @D[@C--Low-@D]@n\n"
                if char_prf_flagged(g, ch, pref_flag.nodec):
                    if char_get_barrier(ch) > 0:
                        perc = cdiv(char_get_barrier(ch) * 100, getMaxKI(g, ch))
                        prompt += str_format("A barrier charged to {:d} percent surrounds you.@n\n", perc)
            if not char_prf_flagged(g, ch, pref_flag.disperc):
                if char_prf_flagged(g, ch, pref_flag.disphp):
                    col = "n"
                    if getMaxPL(g, ch) > getMaxPLTrans(g, ch):
                        col = "g"
                    elif isWeightedPL(g, ch):
                        col = "m"
                    elif getCurHealthPercent(g, ch) > 0.5:
                        col = "c"
                    elif getCurHealthPercent(g, ch) > 0.1:
                        col = "y"
                    elif getCurHealthPercent(g, ch) <= 0.1:
                        col = "r"
                    prompt += str_format("@D[@RPL@n@Y: @{}{}@D]@n", col, add_commas(getCurPL(g, ch)))
            elif char_prf_flagged(g, ch, pref_flag.disphp):
                perc = (float(getCurHealth(g, ch)) / float(getMaxPLTrans(g, ch))) * 100
                col = "n"
                if perc > 100:
                    col = "g"
                elif perc >= 70:
                    col = "c"
                elif perc >= 51:
                    col = "Y"
                elif perc >= 20:
                    col = "y"
                else:
                    col = "r"
                prompt += str_format("@D[@RPL@n@Y: @{}{:d}{}@D]@n", col, int(perc), "@w%")
            if not char_prf_flagged(g, ch, pref_flag.disperc):
                if char_prf_flagged(g, ch, pref_flag.dispki) and getCurKI(g, ch) > cdiv(getMaxKI(g, ch), 2):
                    prompt += str_format("@D[@CKI@Y: @c{}@D]@n", add_commas(getCurKI(g, ch)))
                elif char_prf_flagged(g, ch, pref_flag.dispki) and getCurKI(g, ch) > cdiv(getMaxKI(g, ch), 10):
                    prompt += str_format("@D[@CKI@Y: @y{}@D]@n", add_commas(getCurKI(g, ch)))
                elif char_prf_flagged(g, ch, pref_flag.dispki) and getCurKI(g, ch) <= cdiv(getMaxKI(g, ch), 10):
                    prompt += str_format("@D[@CKI@Y: @r{}@D]@n", add_commas(getCurKI(g, ch)))
            elif char_prf_flagged(g, ch, pref_flag.dispki):
                power = getCurKI(g, ch)
                maxpower = getMaxKI(g, ch)
                perc = 0
                if power <= 0:
                    power = 1
                if maxpower <= 0:
                    maxpower = 1
                perc = int32(cdiv(power * 100, maxpower))
                if perc > 100:
                    prompt += str_format("@D[@CKI@n@Y: @G{:d}{}@D]@n", perc, "@w%")
                elif perc >= 70:
                    prompt += str_format("@D[@CKI@n@Y: @c{:d}{}@D]@n", perc, "@w%")
                elif perc >= 51:
                    prompt += str_format("@D[@CKI@n@Y: @Y{:d}{}@D]@n", perc, "@w%")
                elif perc >= 20:
                    prompt += str_format("@D[@CKI@n@Y: @y{:d}{}@D]@n", perc, "@w%")
                else:
                    prompt += str_format("@D[@CKI@n@Y: @r{:d}{}@D]@n", perc, "@w%")
            if not char_prf_flagged(g, ch, pref_flag.disperc):
                if char_prf_flagged(g, ch, pref_flag.dispmove) and getCurST(g, ch) > cdiv(getMaxST(g, ch), 2):
                    prompt += str_format("@D[@GSTA@Y: @c{}@D]@n", add_commas(getCurST(g, ch)))
                elif char_prf_flagged(g, ch, pref_flag.dispmove) and getCurST(g, ch) > cdiv(getMaxST(g, ch), 10):
                    prompt += str_format("@D[@GSTA@Y: @y{}@D]@n", add_commas(getCurST(g, ch)))
                elif char_prf_flagged(g, ch, pref_flag.dispmove) and getCurST(g, ch) <= cdiv(getMaxST(g, ch), 10):
                    prompt += str_format("@D[@GSTA@Y: @r{}@D]@n", add_commas(getCurST(g, ch)))
            elif char_prf_flagged(g, ch, pref_flag.dispmove):
                power = getCurST(g, ch)
                maxpower = getMaxST(g, ch)
                perc = 0
                if power <= 0:
                    power = 1
                if maxpower <= 0:
                    maxpower = 1
                perc = int32(cdiv(power * 100, maxpower))
                if perc > 100:
                    prompt += str_format("@D[@GSTA@n@Y: @G{:d}{}@D]@n", perc, "@w%")
                elif perc >= 70:
                    prompt += str_format("@D[@GSTA@n@Y: @c{:d}{}@D]@n", perc, "@w%")
                elif perc >= 51:
                    prompt += str_format("@D[@GSTA@n@Y: @Y{:d}{}@D]@n", perc, "@w%")
                elif perc >= 20:
                    prompt += str_format("@D[@GSTA@n@Y: @y{:d}{}@D]@n", perc, "@w%")
                else:
                    prompt += str_format("@D[@GSTA@n@Y: @r{:d}{}@D]@n", perc, "@w%")
            if char_prf_flagged(g, ch, pref_flag.disptnl) and char_get_level(ch) < 100:
                prompt += str_format(
                    "@D[@yTNL@Y: @W{}@D]@n", add_commas(level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch))
                )
            if char_prf_flagged(g, ch, pref_flag.distime):
                prompt += str_format(
                    "@D[@W{:>2d} {}@D]@n",
                    (12 if (g.time_info.hours % 12 == 0) else (g.time_info.hours % 12)),
                    ("PM" if g.time_info.hours >= 12 else "AM"),
                )
            if char_prf_flagged(g, ch, pref_flag.disgold):
                prompt += str_format("@D[@YZen@y: @W{}@D]@n", add_commas(char_get_gold(ch)))
            if char_prf_flagged(g, ch, pref_flag.disprac):
                prompt += str_format("@D[@mPS@y: @W{}@D]@n", add_commas(char_get_practice_points(g, ch)))
            if char_prf_flagged(g, ch, pref_flag.dishuth):
                hun = char_get_conditions(g, ch, HUNGER)
                thir = char_get_conditions(g, ch, THIRST)
                prompt += "\n@D[@mHung@y:"
                if hun >= 48:
                    prompt += " @WFull@D]@n"
                elif hun >= 40:
                    prompt += " @WAlmost Full@D]@n"
                elif hun >= 30:
                    prompt += " @WNeed Snack@D]@n"
                elif hun >= 20:
                    prompt += " @WHungry@D]@n"
                elif hun >= 15:
                    prompt += " @WVery Hungry@D]@n"
                elif hun >= 10:
                    prompt += " @WAlmost Starving@D]@n"
                elif hun >= 5:
                    prompt += " @WNear Starving@D]@n"
                elif hun >= 0:
                    prompt += " @WStarving@D]@n"
                else:
                    prompt += " @WN/A@D]@n"
                if thir >= 48:
                    prompt += "@D[@mThir@y: @WQuenched@D]@n"
                elif thir >= 40:
                    prompt += "@D[@mThir@y: @WNeed Sip@D]@n"
                elif thir >= 30:
                    prompt += "@D[@mThir@y: @WNeed Drink@D]@n"
                elif thir >= 20:
                    prompt += "@D[@mThir@y: @WThirsty@D]@n"
                elif thir >= 15:
                    prompt += "@D[@mThir@y: @WVery Thirsty@D]@n"
                elif thir >= 10:
                    prompt += "@D[@mThir@y: @WAlmost Dehydrated@D]@n"
                elif thir >= 5:
                    prompt += "@D[@mThir@y: @WNear Dehydration@D]@n"
                elif thir >= 0:
                    prompt += "@D[@mThir@y: @WDehydrated@D]@n"
                else:
                    prompt += "@D[@mThir@y: @WN/A@D]@n"
            if has_group(g, ch) and not char_prf_flagged(g, ch, pref_flag.ghealth):
                prompt += str_format("\n{}", report_party_health(g, ch))
            prompt += "\n"
        if len(prompt) < 5:
            prompt += ">\n"
    elif d.connected == CON_PLAYING and char_is_npc(nn(ch)):
        name = char_get_name(nn(ch))
        prompt = str_format("{}>\n", CAP(name))
    if len(prompt) >= MAX_PROMPT_LENGTH:
        prompt = prompt[: MAX_PROMPT_LENGTH - 1]  # the room process_output() keeps for it
    return prompt
