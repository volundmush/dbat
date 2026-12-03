"""The prompt, as libs/dbat/src/net/prompt.cpp."""

# ruff: noqa: SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.combat.kinds import AttackKind
from dbat.consts import (
    MAX_PROMPT_LENGTH,
    AdminLevel,
    AffFlag,
    Condition,
    ConnectionState,
    PlayerFlag,
    Position,
    PrefFlag,
)
from dbat.db.etc.mail_file import has_mail
from dbat.entities.flags import has_flag
from dbat.races import Race
from dbat.structs import GameWorld, descriptor_data
from dbat.systems.class_ import level_exp
from dbat.util.asserts import nn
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
        if d.connected == ConnectionState.EXDESC:
            prompt = "Enter Description(/h for editor help)> "
        elif has_flag(ch, PlayerFlag.WRITING) and not has_flag(ch, PlayerFlag.MAILING):
            prompt = "Enter Message(/h for editor help)> "
        elif has_flag(ch, PlayerFlag.MAILING):
            prompt = "Enter Mail Message(/h for editor help)> "
        else:
            prompt = "Enter Message> "
    elif d.connected == ConnectionState.PLAYING and not nn(ch).is_npc():
        ch = nn(ch)
        if ch.invis_level:
            prompt += str_format("i{:d} ", ch.invis_level)
        if has_flag(ch, PrefFlag.DISPAUTO) and ch.total_level() >= 500:
            if ch.current_power_level() * 4 < ch.effective_maximum_power_level():
                prompt += str_format("PL: {:d} ", ch.current_power_level())
            if ch.current_stamina() * 4 < ch.maximum_stamina():
                prompt += str_format("STA: {:d} ", (ch.current_stamina()))
            if ch.ki() * 4 < ch.max_ki:
                prompt += str_format("KI: {:d} ", ch.ki())
        else:
            prompt += "@w"
            if has_flag(ch, PlayerFlag.SELFD):
                prompt += str_format(
                    "@D[@RSELF-D@r: @w{}@D]@n", ("READY" if has_flag(ch, PlayerFlag.SELFD2) else "PREP")
                )
                flagged = True
            if ch.race is Race.HALFBREED and not has_flag(ch, PlayerFlag.FURY) and has_flag(ch, PrefFlag.FURY):
                prompt += str_format("@D[@mFury@W: @r{:d}@D]@w", ch.fury)
                flagged = True
            if ch.race is Race.HALFBREED and has_flag(ch, PlayerFlag.FURY) and has_flag(ch, PrefFlag.FURY):
                prompt += "@D[@mFury@W: @rENGAGED@D]@w"
                flagged = True
            if has_mail(g, ch.idnum) and not has_flag(ch, PrefFlag.NMWARN) and (ch.admlevel >= AdminLevel.IMMORTAL):
                prompt += "CHECK MAIL - "
                flagged = True
            if ch.kaioken > 0 and ch.admlevel >= AdminLevel.IMMORTAL:
                prompt += str_format("KAIOKEN X{:d} - ", ch.kaioken)
                flagged = True
            if ch.song is not None:
                prompt += str_format("{} - ", ch.song.label)
                flagged = True
            if ch.kaioken > 0 and ch.admlevel < AdminLevel.IMMORTAL:
                prompt += str_format("KAIOKEN X{:d} - ", ch.kaioken)
                flagged = True
            if has_mail(g, ch.idnum) and (ch.admlevel < AdminLevel.IMMORTAL) and not has_flag(ch, PrefFlag.NMWARN):
                prompt += "CHECK MAIL - "
                flagged = True
            if d.snooping and d.snooping.character is not None:
                prompt += str_format("Snooping: ({}) - ", d.snooping.character.display_name())
                flagged = True
            dragged = ch.drag
            if dragged is not None:
                prompt += str_format("Dragging: ({}) - ", dragged.display_name())
                flagged = True
            if has_flag(ch, PrefFlag.BUILDWALK):
                prompt += "BUILDWALKING - "
                flagged = True
            if has_flag(ch, AffFlag.FLYING) and not has_flag(ch, PrefFlag.NODEC):
                prompt += "FLYING - "
                flagged = True
            if has_flag(ch, AffFlag.HIDE) and not has_flag(ch, PrefFlag.NODEC):
                prompt += "HIDING - "
                flagged = True
            if has_flag(ch, PlayerFlag.SPAR) and not has_flag(ch, PrefFlag.NODEC):
                prompt += "SPARRING - "
                flagged = True
            if has_flag(ch, PlayerFlag.NOSHOUT):
                prompt += "MUTED - "
                flagged = True
            if ch.combo is AttackKind.BASH:
                prompt += "Combo (Bash) - "
                flagged = True
            if ch.combo is AttackKind.HEADBUTT:
                prompt += "Combo (Headbutt) - "
                flagged = True
            if ch.combo is AttackKind.TAILWHIP:
                prompt += "Combo (Tailwhip) - "
                flagged = True
            if ch.combo is AttackKind.PUNCH:
                prompt += "Combo (Punch) - "
                flagged = True
            if ch.combo is AttackKind.KICK:
                prompt += "Combo (Kick) - "
                flagged = True
            if ch.combo is AttackKind.ELBOW:
                prompt += "Combo (Elbow) - "
                flagged = True
            if ch.combo is AttackKind.KNEE:
                prompt += "Combo (Knee) - "
                flagged = True
            if ch.combo is AttackKind.ROUNDHOUSE:
                prompt += "Combo (Roundhouse) - "
                flagged = True
            if ch.combo is AttackKind.UPPERCUT:
                prompt += "Combo (Uppercut) - "
                flagged = True
            if ch.combo is AttackKind.SLAM:
                prompt += "Combo (Slam) - "
                flagged = True
            if ch.combo is AttackKind.HEELDROP:
                prompt += "Combo (Heeldrop) - "
                flagged = True
            if has_flag(ch, PrefFlag.AFK) and not has_flag(ch, PrefFlag.NODEC):
                prompt += "AFK - "
                flagged = True
            if has_flag(ch, PlayerFlag.FISHING) and not has_flag(ch, PrefFlag.NODEC):
                prompt += "FISHING -"
                flagged = True
            if flagged:
                prompt += "@n\n"
            if (ch.sits and has_flag(ch, PlayerFlag.HEALT)) and not has_flag(ch, PrefFlag.NODEC):
                prompt += "@c<@CFloating inside a healing tank@c>@n\r\n"
                flagged = True
            if (ch.sits and ch.position == Position.SITTING) and not has_flag(ch, PrefFlag.NODEC):
                prompt += str_format("Sitting on: {}\r\n", nn(ch.sits).short_description)
                flagged = True
            if (ch.sits and ch.position == Position.RESTING) and not has_flag(ch, PrefFlag.NODEC):
                prompt += str_format("Resting on: {}\r\n", nn(ch.sits).short_description)
                flagged = True
            if (ch.sits and ch.position == Position.SLEEPING) and not has_flag(ch, PrefFlag.NODEC):
                prompt += str_format("Sleeping on: {}\r\n", nn(ch.sits).short_description)
                flagged = True
            if has_flag(ch, AffFlag.POSITION) and not has_flag(ch, PrefFlag.NODEC):
                prompt += "(Best Position)\r\n"
                flagged = True
            if float(ch.charge) < ch.maximum_ki() * 0.01 and ch.charge > 0:
                ch.charge = 0
            if ch.charge > 0:
                charge = ch.charge
                if not has_flag(ch, PrefFlag.NODEC) and not has_flag(ch, PrefFlag.DISPERC):
                    if charge >= ch.maximum_ki():
                        prompt += "@CCharge @D[@G==@D<@RMAX@D>@G===@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.95:
                        prompt += "@CCharge @D[@G=========-@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.9:
                        prompt += "@CCharge @D[@G=========@g-@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.85:
                        prompt += "@CCharge @D[@G========-@g-@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.80:
                        prompt += "@CCharge @D[@G========@g--@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.75:
                        prompt += "@CCharge @D[@G=======-@g--@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.70:
                        prompt += "@CCharge @D[@G=======@g---@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.65:
                        prompt += "@CCharge @D[@G======-@g---@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.60:
                        prompt += "@CCharge @D[@G======@g----@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.55:
                        prompt += "@CCharge @D[@G=====-@g----@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.50:
                        prompt += "@CCharge @D[@G=====@g-----@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.45:
                        prompt += "@CCharge @D[@G====-@g-----@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.40:
                        prompt += "@CCharge @D[@G====@g------@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.35:
                        prompt += "@CCharge @D[@G===-@g------@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.30:
                        prompt += "@CCharge @D[@G===@g-------@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.25:
                        prompt += "@CCharge @D[@G==-@g-------@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.20:
                        prompt += "@CCharge @D[@G==@g--------@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.15:
                        prompt += "@CCharge @D[@G=-@g--------@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.10:
                        prompt += "@CCharge @D[@G=@g---------@D]@n\n"
                    elif float(charge) >= ch.maximum_ki() * 0.05:
                        prompt += "@CCharge @D[@G-@g---------@D]@n\n"
                    else:
                        prompt += "@CCharge @D[@g----------@D]@n\n"
                if has_flag(ch, PrefFlag.DISPERC) and not has_flag(ch, PrefFlag.NODEC):
                    if ch.charge > 0:
                        perc = ch.charge * 100 // ch.maximum_ki()
                        prompt += str_format("@D[@BCharge@Y: @C{:d}{}@D]@n\n", perc, "%")
                if has_flag(ch, PrefFlag.NODEC):
                    if charge > 0:
                        perc = charge * 100 // ch.maximum_ki()
                        prompt += str_format("Ki is charged to {:d} percent.\n", perc)
            if has_flag(ch, AffFlag.FIRESHIELD):
                prompt += "@D(@rF@RI@YR@rE@RS@YH@rI@RE@YL@rD@D)@n\n"
            if has_flag(ch, AffFlag.SANCTUARY):
                if has_flag(ch, PrefFlag.DISPERC) and not has_flag(ch, PrefFlag.NODEC):
                    if ch.barrier > 0:
                        perc = ch.barrier * 100 // ch.maximum_ki()
                        prompt += str_format("@D[@GBarrier@Y: @B{:d}{}@D]@n\n", perc, "%")
                if not has_flag(ch, PrefFlag.NODEC) and not has_flag(ch, PrefFlag.DISPERC):
                    if float(ch.barrier) >= ch.maximum_ki() * 0.75:
                        prompt += "@BBarrier @D[@C==MAX==@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.70:
                        prompt += "@BBarrier @D[@C=======@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.65:
                        prompt += "@BBarrier @D[@C======-@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.60:
                        prompt += "@BBarrier @D[@C======@c-@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.55:
                        prompt += "@BBarrier @D[@C=====-@c-@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.50:
                        prompt += "@BBarrier @D[@C=====@c--@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.45:
                        prompt += "@BBarrier @D[@C====-@c--@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.40:
                        prompt += "@BBarrier @D[@C====@c---@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.35:
                        prompt += "@BBarrier @D[@C===-@c---@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.30:
                        prompt += "@BBarrier @D[@C===@c----@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.25:
                        prompt += "@BBarrier @D[@C==-@c----@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.20:
                        prompt += "@BBarrier @D[@C==@c-----@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.15:
                        prompt += "@BBarrier @D[@C=-@c-----@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.10:
                        prompt += "@BBarrier @D[@C=@c------@D]@n\n"
                    elif float(ch.barrier) >= ch.maximum_ki() * 0.05:
                        prompt += "@BBarrier @D[@C-@c------@D]@n\n"
                    elif float(ch.barrier) < ch.maximum_ki() * 0.05:
                        prompt += "@BBarrier @D[@C--Low-@D]@n\n"
                if has_flag(ch, PrefFlag.NODEC):
                    if ch.barrier > 0:
                        perc = ch.barrier * 100 // ch.maximum_ki()
                        prompt += str_format("A barrier charged to {:d} percent surrounds you.@n\n", perc)
            if not has_flag(ch, PrefFlag.DISPERC):
                if has_flag(ch, PrefFlag.DISPHP):
                    col = "n"
                    if ch.maximum_power_level() > ch.maximum_power_level_in_form():
                        col = "g"
                    elif ch.is_weighted_power_level():
                        col = "m"
                    elif ch.current_health_percent() > 0.5:
                        col = "c"
                    elif ch.current_health_percent() > 0.1:
                        col = "y"
                    elif ch.current_health_percent() <= 0.1:
                        col = "r"
                    prompt += str_format("@D[@RPL@n@Y: @{}{}@D]@n", col, add_commas(ch.current_power_level()))
            elif has_flag(ch, PrefFlag.DISPHP):
                perc = (float(ch.current_health()) / float(ch.maximum_power_level_in_form())) * 100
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
            if not has_flag(ch, PrefFlag.DISPERC):
                if has_flag(ch, PrefFlag.DISPKI) and ch.current_ki() > ch.maximum_ki() // 2:
                    prompt += str_format("@D[@CKI@Y: @c{}@D]@n", add_commas(ch.current_ki()))
                elif has_flag(ch, PrefFlag.DISPKI) and ch.current_ki() > ch.maximum_ki() // 10:
                    prompt += str_format("@D[@CKI@Y: @y{}@D]@n", add_commas(ch.current_ki()))
                elif has_flag(ch, PrefFlag.DISPKI) and ch.current_ki() <= ch.maximum_ki() // 10:
                    prompt += str_format("@D[@CKI@Y: @r{}@D]@n", add_commas(ch.current_ki()))
            elif has_flag(ch, PrefFlag.DISPKI):
                power = ch.current_ki()
                maxpower = ch.maximum_ki()
                perc = 0
                if power <= 0:
                    power = 1
                if maxpower <= 0:
                    maxpower = 1
                perc = power * 100 // maxpower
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
            if not has_flag(ch, PrefFlag.DISPERC):
                if has_flag(ch, PrefFlag.DISPMOVE) and ch.current_stamina() > ch.maximum_stamina() // 2:
                    prompt += str_format("@D[@GSTA@Y: @c{}@D]@n", add_commas(ch.current_stamina()))
                elif has_flag(ch, PrefFlag.DISPMOVE) and ch.current_stamina() > ch.maximum_stamina() // 10:
                    prompt += str_format("@D[@GSTA@Y: @y{}@D]@n", add_commas(ch.current_stamina()))
                elif has_flag(ch, PrefFlag.DISPMOVE) and ch.current_stamina() <= ch.maximum_stamina() // 10:
                    prompt += str_format("@D[@GSTA@Y: @r{}@D]@n", add_commas(ch.current_stamina()))
            elif has_flag(ch, PrefFlag.DISPMOVE):
                power = ch.current_stamina()
                maxpower = ch.maximum_stamina()
                perc = 0
                if power <= 0:
                    power = 1
                if maxpower <= 0:
                    maxpower = 1
                perc = power * 100 // maxpower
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
            if has_flag(ch, PrefFlag.DISPTNL) and ch.total_level() < 100:
                prompt += str_format("@D[@yTNL@Y: @W{}@D]@n", add_commas(level_exp(ch, ch.total_level() + 1) - ch.exp))
            if has_flag(ch, PrefFlag.DISTIME):
                prompt += str_format(
                    "@D[@W{:>2d} {}@D]@n",
                    (12 if (g.time_info.hours % 12 == 0) else (g.time_info.hours % 12)),
                    ("PM" if g.time_info.hours >= 12 else "AM"),
                )
            if has_flag(ch, PrefFlag.DISGOLD):
                prompt += str_format("@D[@YZen@y: @W{}@D]@n", add_commas(ch.gold))
            if has_flag(ch, PrefFlag.DISPRAC):
                prompt += str_format("@D[@mPS@y: @W{}@D]@n", add_commas(ch.practice_points))
            if has_flag(ch, PrefFlag.DISHUTH):
                hun = ch.condition(Condition.HUNGER)
                thir = ch.condition(Condition.THIRST)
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
            if ch.has_group() and not has_flag(ch, PrefFlag.GHEALTH):
                prompt += str_format("\n{}", ch.party_health_report())
            prompt += "\n"
        if len(prompt) < 5:
            prompt += ">\n"
    elif d.connected == ConnectionState.PLAYING and nn(ch).is_npc():
        name = nn(ch).display_name()
        prompt = str_format("{}>\n", CAP(name))
    if len(prompt) >= MAX_PROMPT_LENGTH:
        prompt = prompt[: MAX_PROMPT_LENGTH - 1]  # the room process_output() keeps for it
    return prompt
