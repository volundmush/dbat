"""Mobs answering what's said to them, as libs/dbat/src/entities/character_utils.cpp's mob_talk() and mob_respond():
hello, spar, goodbye and train."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import SEX_FEMALE, SEX_MALE, act_to, mob_flag
from dbat.entities.accessors import char_get_alignment, char_get_fighting, char_get_in_room, char_get_sex
from dbat.entities.character_utils import (
    char_get_level,
    char_get_original,
    char_is_android,
    char_is_arlian,
    char_is_halfbreed,
    char_is_human,
    char_is_humanoid,
    char_is_icer,
    char_is_konatsu,
    char_is_majin,
    char_is_namek,
    char_is_npc,
    char_is_saiyan,
    char_is_truffle,
    char_mob_flagged,
    char_mob_set,
    getCurPL,
    getEffMaxPL,
)
from dbat.entities.iterate import room_people
from dbat.net.messages import act, act_target, send_to_room
from dbat.structs import GameWorld, char_data
from dbat.util.rng import rand_number

__all__ = ["mob_talk"]


def mob_talk(g: GameWorld, ch: char_data, speech: str) -> None:
    vict = None
    stop = 1
    if char_is_npc(ch):
        return
    for tch in room_people(g, ch.in_room):
        if not char_is_npc(tch):
            continue
        if not char_is_humanoid(tch):
            continue
        if stop == 0:
            continue
        vict = tch
        stop = int(_mob_respond(g, ch, vict, speech))
        if rand_number(g, 1, 2) == 2:
            stop = 0


def _mob_respond(g: GameWorld, ch: char_data | None, vict: char_data | None, speech: str) -> bool:
    if ch is not None and vict is not None:  # noqa: SIM102 - as the C++ nests them
        if not char_is_npc(ch) and char_is_npc(vict):
            if (
                "hello" in speech or "greet" in speech or "Hello" in speech or "Greet" in speech
            ) and not char_get_fighting(g, vict):
                send_to_room(g, char_get_in_room(vict), "\r\n")
                if char_is_human(vict) or char_is_halfbreed(vict):
                    _roll1 = rand_number(g, 1, 4)
                    if _roll1 == 1:
                        act(
                            g,
                            "@w$n@W says, '@CYes, hello to you as well $N.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    elif _roll1 == 2:
                        act(g, "@w$n@W says, '@CHello!@W'@n", True, vict, None, ch, act_target(act_to.room))
                    elif _roll1 == 3:
                        act(
                            g,
                            "@w$n@W says, '@CHi, $N, how are you doing?@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    elif _roll1 == 4:
                        act(
                            g,
                            "@w$n@W says, '@CGreetings, $N. What are you up to?@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                elif char_is_saiyan(vict):
                    _roll2 = rand_number(g, 1, 4)
                    if _roll2 == 1:
                        act(g, "@w$n@W says, '@CHmph, hi.@W'@n", True, vict, None, ch, act_target(act_to.room))
                    elif _roll2 == 2:
                        act(g, "@w$n@W says, '@CHello weakling.@W'@n", True, vict, None, ch, act_target(act_to.room))
                    elif _roll2 == 3:
                        act(
                            g,
                            "@w$n@W says, '@C$N do all weaklings like you waste time in idle talk?@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    elif _roll2 == 4:
                        act(
                            g,
                            "@w$n@W says, '@C$N, you are not welcome around me.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                elif char_is_icer(vict):
                    _roll3 = rand_number(g, 1, 4)
                    if _roll3 == 1:
                        act(
                            g,
                            "@w$n@W says, '@CHa ha... Yes, hello.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    elif _roll3 == 2:
                        act(
                            g,
                            "@w$n@W says, '@CAh a polite greeting. It's good to know your kind isn't totally worthless.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    elif _roll3 == 3:
                        act(
                            g,
                            "@w$n@W says, '@C$N, hello. Now leave me be.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    elif _roll3 == 4:
                        act(
                            g,
                            "@w$n@W says, '@C$N, you are below me. Now begone.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                elif char_is_konatsu(vict):
                    _roll4 = rand_number(g, 1, 4)
                    if _roll4 == 1:
                        act(
                            g,
                            "@w$n@W says, '@CGreetings, $N, may your travels be well.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    elif _roll4 == 2:
                        act(g, "@w$n@W says, '@CHello.@W'@n", True, vict, None, ch, act_target(act_to.room))
                    elif _roll4 == 3:
                        act(g, "@w$n@W says, '@C$N, hello.@W'@n", True, vict, None, ch, act_target(act_to.room))
                    elif _roll4 == 4:
                        act(
                            g,
                            "@w$n@W says, '@C$N, it is nice to meet you.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                elif char_is_namek(vict):
                    _roll5 = rand_number(g, 1, 4)
                    if _roll5 == 1:
                        act(g, "@w$n@W says, '@CHello.@W'@n", True, vict, None, ch, act_target(act_to.room))
                    elif _roll5 == 2:
                        act(
                            g,
                            "@w$n@W says, '@CA peaceful greeting to you, $N.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    elif _roll5 == 3:
                        act(
                            g,
                            "@w$n@W says, '@C$N, hello. What is your business here?@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    elif _roll5 == 4:
                        act(g, "@w$n@W says, '@C$N, greetings.@W'@n", True, vict, None, ch, act_target(act_to.room))
                elif char_is_arlian(vict):
                    _roll6 = rand_number(g, 1, 4)
                    if _roll6 == 1:
                        act(g, "@w$n@W says, '@CPeace, stranger.@W'@n", True, vict, None, ch, act_target(act_to.room))
                    elif _roll6 == 2:
                        act(
                            g, "@w$n@W says, '@CStay out of my way.@W'@n", True, vict, None, ch, act_target(act_to.room)
                        )
                    elif _roll6 == 3:
                        act(
                            g,
                            "@w$n@W says, '@C$N, what is your business here?@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    elif _roll6 == 4:
                        act(g, "@w$n@W says, '@C...Hello.@W'@n", True, vict, None, ch, act_target(act_to.room))
                elif char_is_android(vict):
                    act(g, "@w$n@W says, '@C...@W'@n", True, vict, None, ch, act_target(act_to.room))
                elif char_is_majin(vict):
                    _roll7 = rand_number(g, 1, 2)
                    if _roll7 == 1:
                        act(g, "@w$n@W says, '@CHa ha...@W'@n", True, vict, None, ch, act_target(act_to.room))
                    elif _roll7 == 2:
                        act(
                            g,
                            "@w$n@W says, '@CHello. What candy you want to be?@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                elif char_is_truffle(vict):
                    _roll8 = rand_number(g, 1, 3)
                    if _roll8 == 1:
                        if char_is_saiyan(ch):
                            act(
                                g,
                                "@w$n@W says, '@CEwww, dirty monkey...@W'@n",
                                True,
                                vict,
                                None,
                                ch,
                                act_target(act_to.room),
                            )
                        else:
                            act(g, "@w$n@W says, '@CHello.@W'@n", True, vict, None, ch, act_target(act_to.room))
                    elif _roll8 == 2:
                        if char_is_saiyan(ch):
                            act(
                                g,
                                "@w$n@W says, '@CEwww, dirty monkey...@W'@n",
                                True,
                                vict,
                                None,
                                ch,
                                act_target(act_to.room),
                            )
                        else:
                            act(
                                g,
                                "@w$n@W says, '@C$N, hello. You are a curious individual.@W'@n",
                                True,
                                vict,
                                None,
                                ch,
                                act_target(act_to.room),
                            )
                    elif _roll8 == 3:
                        if char_is_saiyan(ch):
                            act(
                                g,
                                "@w$n@W says, '@CEwww, dirty monkey...@W'@n",
                                True,
                                vict,
                                None,
                                ch,
                                act_target(act_to.room),
                            )
                        else:
                            act(
                                g,
                                "@w$n@W says, '@C$N, hello. What's your IQ?@W'@n",
                                True,
                                vict,
                                None,
                                ch,
                                act_target(act_to.room),
                            )
                else:
                    act(g, "Hmph, yeah hi.", True, vict, None, ch, act_target(act_to.room))
            if ("spar" in speech or "Spar" in speech) and not char_get_fighting(g, vict):
                send_to_room(g, char_get_in_room(vict), "\r\n")
                if char_get_original(g, vict) == ch:
                    act(
                        g,
                        "@w$n@W says, '@C$N, sure. I'll spar with you.@W'@n",
                        True,
                        vict,
                        None,
                        ch,
                        act_target(act_to.room),
                    )
                    char_mob_set(vict, mob_flag.spar, True)
                    return False
                if char_get_level(vict) > 4 and char_get_alignment(vict) >= 0:
                    remember = int(vict.mob_specials.memory.contains(ch.idnum))
                    if remember == True:  # noqa: E712
                        act(
                            g,
                            "@w$n@W says, '@C$N you will die by my hand!@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                        return True
                    if char_mob_flagged(vict, mob_flag.nokill):
                        act(
                            g,
                            "@w$n@W says, '@C$N, I have no need to spar with you.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                        return True
                    if char_mob_flagged(vict, mob_flag.aggressive):
                        act(
                            g,
                            "@w$n@W says, '@C$N, I will kill you instead.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                        return True
                    if char_mob_flagged(vict, mob_flag.dummy):
                        act(g, "@w$n@W says, '@C...@W'@n", True, vict, None, ch, act_target(act_to.room))
                        return True
                    if getEffMaxPL(g, ch) > getEffMaxPL(g, vict) * 2:
                        act(
                            g,
                            "@w$n@W says, '@C$N, no way will I spar. I already know I would lose badly.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                        return True
                    if getEffMaxPL(g, vict) > getEffMaxPL(g, ch) * 2:
                        act(
                            g,
                            "@w$n@W says, '@C$N, you wouldn't last very long.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                        return True
                    if getCurPL(g, vict) < getEffMaxPL(g, vict) * 0.8:
                        act(
                            g,
                            "@w$n@W says, '@C$N, I need to recover first.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                        return True
                    if rand_number(g, 1, 50) >= 40 and not char_mob_flagged(vict, mob_flag.spar):
                        act(
                            g, "@w$n@W says, '@C$N, maybe in a bit.@W'@n", True, vict, None, ch, act_target(act_to.room)
                        )
                        return True
                    if char_mob_flagged(vict, mob_flag.spar):
                        act(
                            g,
                            "@w$n@W says, '@C$N, fine our match will wait till later then.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                        char_mob_set(vict, mob_flag.spar, False)
                    else:
                        act(
                            g,
                            "@w$n@W says, '@C$N, sure. I'll spar with you.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                        char_mob_set(vict, mob_flag.spar, True)
                    return False
                if char_get_level(vict) > 4 and char_get_alignment(vict) < 0:
                    act(
                        g,
                        "@w$n@W says, '@CSpar? I don't play games, I play for blood...@W'@n",
                        True,
                        vict,
                        None,
                        ch,
                        act_target(act_to.room),
                    )
                    return True
                act(
                    g,
                    "@w$n@W says, '@CSpar? I prefer not to thank you...@W'@n",
                    True,
                    vict,
                    None,
                    ch,
                    act_target(act_to.room),
                )
                return True
            if "goodbye" in speech or "Goodbye" in speech or "bye" in speech or "Bye" in speech:
                send_to_room(g, char_get_in_room(vict), "\r\n")
                if char_get_alignment(vict) >= 0:
                    if char_get_sex(vict) == SEX_MALE:
                        if char_get_sex(ch) == SEX_FEMALE:
                            act(
                                g,
                                "@w$n@W says, '@C$N, goodbye babe.@W'@n",
                                True,
                                vict,
                                None,
                                ch,
                                act_target(act_to.room),
                            )
                        else:
                            act(g, "@w$n@W says, '@C$N, goodbye.@W'@n", True, vict, None, ch, act_target(act_to.room))
                    elif char_get_sex(vict) == SEX_FEMALE:
                        if char_get_sex(ch) == SEX_MALE:
                            act(g, "@w$n@W says, '@C$N, goodbye...@W'@n", True, vict, None, ch, act_target(act_to.room))
                        else:
                            act(g, "@w$n@W says, '@C$N, bye.@W'@n", True, vict, None, ch, act_target(act_to.room))
                    else:
                        act(g, "@w$n@W says, '@C$N, goodbye.@W'@n", True, vict, None, ch, act_target(act_to.room))
                if char_get_alignment(vict) < 0:
                    if char_get_sex(vict) == SEX_MALE:
                        if char_get_sex(ch) == SEX_FEMALE:
                            act(
                                g,
                                "@w$n@W says, '@CGoodbye. Eh heh heh.@W'@n",
                                True,
                                vict,
                                None,
                                ch,
                                act_target(act_to.room),
                            )
                        else:
                            act(
                                g,
                                "@w$n@W says, '@CSo long and good ridance.@W'@n",
                                True,
                                vict,
                                None,
                                ch,
                                act_target(act_to.room),
                            )
                    elif char_get_sex(vict) == SEX_FEMALE:
                        if char_get_sex(ch) == SEX_MALE:
                            act(
                                g, "@w$n@W says, '@CGoodbye then...@W'@n", True, vict, None, ch, act_target(act_to.room)
                            )
                        else:
                            act(
                                g,
                                "@w$n@W says, '@C$N, no one wanted you around anyway.@W'@n",
                                True,
                                vict,
                                None,
                                ch,
                                act_target(act_to.room),
                            )
                    else:
                        act(g, "@w$n@W says, '@CFine get lost.@W'@n", True, vict, None, ch, act_target(act_to.room))
            if "train" in speech or "Train" in speech or "exercise" in speech or "Exercise" in speech:
                send_to_room(g, char_get_in_room(vict), "\r\n")
                if char_get_alignment(vict) >= 0 and not char_mob_flagged(vict, mob_flag.nokill):
                    if char_get_level(vict) > 4 and char_get_level(vict) < 10:
                        act(
                            g,
                            "@w$n@W says, '@CTraining is good for the body. I think I may need to go workout myself.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    if char_get_level(vict) >= 10 and char_get_level(vict) < 30:
                        act(
                            g,
                            "@w$n@W says, '@CI think I might need a little more training...@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    if char_get_level(vict) >= 30 and char_get_level(vict) < 60:
                        act(
                            g,
                            "@w$n@W says, '@CI'm pretty tough already. Though I should probably work on my skills.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    if char_get_level(vict) >= 60:
                        act(
                            g,
                            "@w$n@W says, '@CI'm on top of my game.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    if char_get_level(vict) < 5:
                        act(
                            g,
                            "@w$n@W says, '@CI really need to bust ass and train.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                if char_get_alignment(vict) < 0 and not char_mob_flagged(vict, mob_flag.nokill):
                    if char_get_level(vict) > 4 and char_get_level(vict) < 10:
                        act(
                            g,
                            "@w$n@W says, '@CWell maybe I could use some more training.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    if char_get_level(vict) >= 10 and char_get_level(vict) < 30:
                        act(
                            g,
                            "@w$n@W says, '@CTrain? Yeah it has become harder to take what I want....@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    if char_get_level(vict) >= 30 and char_get_level(vict) < 60:
                        act(
                            g,
                            "@w$n@W says, '@CTrain? I don't need to train to take you!@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    if char_get_level(vict) >= 60:
                        act(
                            g,
                            "@w$n@W says, '@CTraining won't save you when I tire of your continued life.@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
                    if char_get_level(vict) < 5:
                        act(
                            g,
                            "@w$n@W says, '@CYes. I need to train so I can reach the top. Then everyone will have to listen to me!@W'@n",
                            True,
                            vict,
                            None,
                            ch,
                            act_target(act_to.room),
                        )
            return True
    return True
