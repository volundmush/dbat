"""Mobs answering what's said to them, as libs/dbat/src/entities/character_utils.cpp's mob_talk() and mob_respond():
hello, spar, goodbye and train."""

from __future__ import annotations

from dbat.consts import MobFlag, Sex
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act
from dbat.races import Race
from dbat.util.rng import rand_number

__all__ = ["mob_talk", "would_spar"]

# What a race says back to a hello: one at random
_HELLOS: dict[Race, tuple[str, ...]] = {
    Race.HUMAN: (
        "Yes, hello to you as well $N.",
        "Hello!",
        "Hi, $N, how are you doing?",
        "Greetings, $N. What are you up to?",
    ),
    Race.SAIYAN: (
        "Hmph, hi.",
        "Hello weakling.",
        "$N do all weaklings like you waste time in idle talk?",
        "$N, you are not welcome around me.",
    ),
    Race.ICER: (
        "Ha ha... Yes, hello.",
        "Ah a polite greeting. It's good to know your kind isn't totally worthless.",
        "$N, hello. Now leave me be.",
        "$N, you are below me. Now begone.",
    ),
    Race.KONATSU: (
        "Greetings, $N, may your travels be well.",
        "Hello.",
        "$N, hello.",
        "$N, it is nice to meet you.",
    ),
    Race.NAMEK: (
        "Hello.",
        "A peaceful greeting to you, $N.",
        "$N, hello. What is your business here?",
        "$N, greetings.",
    ),
    Race.ARLIAN: ("Peace, stranger.", "Stay out of my way.", "$N, what is your business here?", "...Hello."),
    Race.ANDROID: ("...",),
    Race.MAJIN: ("Ha ha...", "Hello. What candy you want to be?"),
    Race.TRUFFLE: ("Hello.", "$N, hello. You are a curious individual.", "$N, hello. What's your IQ?"),
}
_HELLOS[Race.HALFBREED] = _HELLOS[Race.HUMAN]
_TRUFFLE_TO_SAIYAN = "Ewww, dirty monkey..."

# What a mob says to a goodbye, by whether it's good and its sex: (to the other sex, to anyone else)
_GOODBYES: dict[tuple[bool, Sex], tuple[str, str]] = {
    (True, Sex.MALE): ("$N, goodbye babe.", "$N, goodbye."),
    (True, Sex.FEMALE): ("$N, goodbye...", "$N, bye."),
    (False, Sex.MALE): ("Goodbye. Eh heh heh.", "So long and good ridance."),
    (False, Sex.FEMALE): ("Goodbye then...", "$N, no one wanted you around anyway."),
}
_OTHER_SEX = {Sex.MALE: Sex.FEMALE, Sex.FEMALE: Sex.MALE}
_NEUTRAL_GOODBYES = {True: "$N, goodbye.", False: "Fine get lost."}

# What a mob says about training, by whether it's good, for levels below each bound
_TRAINING: dict[bool, tuple[tuple[int | None, str], ...]] = {
    True: (
        (5, "I really need to bust ass and train."),
        (10, "Training is good for the body. I think I may need to go workout myself."),
        (30, "I think I might need a little more training..."),
        (60, "I'm pretty tough already. Though I should probably work on my skills."),
        (None, "I'm on top of my game."),
    ),
    False: (
        (5, "Yes. I need to train so I can reach the top. Then everyone will have to listen to me!"),
        (10, "Well maybe I could use some more training."),
        (30, "Train? Yeah it has become harder to take what I want...."),
        (60, "Train? I don't need to train to take you!"),
        (None, "Training won't save you when I tire of your continued life."),
    ),
}


def mob_talk(ch: Character, speech: str) -> None:
    """The humanoid mobs in ch's room answer what ch said, in turn, until one wants the last word (or by chance)."""
    g = ch.world
    if ch.is_npc():
        return
    for mob in g.room_people(ch.in_room):
        if not mob.is_npc() or not mob.is_humanoid():
            continue
        last_word = not _mob_respond(ch, mob, speech)
        if rand_number(g, 1, 2) == 2 or last_word:  # (rolled whatever the answer)
            return


def _say(mob: Character, ch: Character, text: str) -> None:
    act(f"@w$n@W says, '@C{text}@W'@n", mob, vict=ch)


def _mob_respond(ch: Character, mob: Character, speech: str) -> bool:
    """mob's answer to what ch said, to each thing it answers that the speech holds; False if no other mob should
    answer after it."""
    if ch.is_npc() or not mob.is_npc():
        return True
    if any(word in speech for word in ("hello", "greet", "Hello", "Greet")) and not mob.fighting:
        mob.world.send_to_room(mob.in_room, "\r\n")
        _hello(ch, mob)
    if ("spar" in speech or "Spar" in speech) and not mob.fighting:
        mob.world.send_to_room(mob.in_room, "\r\n")
        return _spar(ch, mob)
    if any(word in speech for word in ("goodbye", "Goodbye", "bye", "Bye")):
        mob.world.send_to_room(mob.in_room, "\r\n")
        _goodbye(ch, mob)
    if any(word in speech for word in ("train", "Train", "exercise", "Exercise")):
        mob.world.send_to_room(mob.in_room, "\r\n")
        _training(ch, mob)
    return True


def _hello(ch: Character, mob: Character) -> None:
    lines = _HELLOS.get(mob.race)
    if lines is None:
        _say(mob, ch, "Hmph, yeah hi.")
        return
    line = lines[0] if len(lines) == 1 else lines[rand_number(mob.world, 1, len(lines)) - 1]
    if mob.race is Race.TRUFFLE and ch.race is Race.SAIYAN:
        line = _TRUFFLE_TO_SAIYAN
    _say(mob, ch, line)


def _spar(ch: Character, mob: Character) -> bool:
    """Whether mob spars with ch; False when it agrees or calls it off (the last word)."""
    if mob.original == ch:
        _say(mob, ch, "$N, sure. I'll spar with you.")
        set_flag(mob, MobFlag.SPAR, True)
        return False
    refusal = _spar_refusal(ch, mob, gap=True)
    if refusal is not None:
        _say(mob, ch, refusal)
        return True
    if rand_number(mob.world, 1, 50) >= 40 and not has_flag(mob, MobFlag.SPAR):
        _say(mob, ch, "$N, maybe in a bit.")
        return True
    sparring = has_flag(mob, MobFlag.SPAR)
    _say(mob, ch, "$N, fine our match will wait till later then." if sparring else "$N, sure. I'll spar with you.")
    set_flag(mob, MobFlag.SPAR, not sparring)
    return False


def would_spar(mob: Character, ch: Character) -> bool:
    """Whether mob spars with ch unasked, when ch takes up a sparring stance: one of the thinking races, and none of
    the reasons it would refuse when asked, but for how far apart they are in power."""
    if not mob.is_npc() or ch.is_npc():
        return False
    if mob.original == ch:
        return True
    return mob.race.people and _spar_refusal(ch, mob, gap=False) is None


def _spar_refusal(ch: Character, mob: Character, *, gap: bool) -> str | None:
    """Why mob won't spar with ch, if it won't; gap: and whether one of them is too strong for the other."""
    if mob.total_level() <= 4:
        return "Spar? I prefer not to thank you..."
    if mob.alignment < 0:
        return "Spar? I don't play games, I play for blood..."
    if mob.remembers(ch):
        return "$N you will die by my hand!"
    if has_flag(mob, MobFlag.NOKILL):
        return "$N, I have no need to spar with you."
    if has_flag(mob, MobFlag.AGGRESSIVE):
        return "$N, I will kill you instead."
    if has_flag(mob, MobFlag.DUMMY):
        return "..."
    if gap and ch.effective_maximum_power_level() > mob.effective_maximum_power_level() * 2:
        return "$N, no way will I spar. I already know I would lose badly."
    if gap and mob.effective_maximum_power_level() > ch.effective_maximum_power_level() * 2:
        return "$N, you wouldn't last very long."
    if mob.current_power_level() < mob.effective_maximum_power_level() * 0.8:
        return "$N, I need to recover first."
    return None


def _goodbye(ch: Character, mob: Character) -> None:
    good = mob.alignment >= 0
    pair = _GOODBYES.get((good, mob.sex))
    if pair is None:
        _say(mob, ch, _NEUTRAL_GOODBYES[good])
    else:
        to_other, to_anyone = pair
        _say(mob, ch, to_other if ch.sex == _OTHER_SEX[mob.sex] else to_anyone)


def _training(ch: Character, mob: Character) -> None:
    if has_flag(mob, MobFlag.NOKILL):
        return
    level = mob.total_level()
    _say(mob, ch, next(text for below, text in _TRAINING[mob.alignment >= 0] if below is None or level < below))
