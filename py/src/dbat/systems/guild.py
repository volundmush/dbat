"""Guilds, as libs/dbat/src/systems/guild.cpp: assigning the guildmasters, and the training they give for guild()
(practice, gain, forget, study, grand); teach, the skill lists, and the guild listings immortals look at."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable

from dbat.commands.command import acmd, ported
from dbat.consts import (
    BONUS_MASOCHISTIC,
    MSG_TRAINER_DISLIKE_ALIGN,
    MSG_TRAINER_DISLIKE_CLASS,
    MSG_TRAINER_DISLIKE_RACE,
    MSG_TRAINER_MINLVL,
    MSG_TRAINER_NO_SEE_CH,
    MSG_TRAINER_NOT_OPEN,
    NUM_CLASSES,
    NUM_FEATS_DEFINED,
    NUM_TRADER_NAMES,
    SKILL_TABLE_SIZE,
    SKLEARN_CROSSCLASS,
    AffFlag,
    FindFlag,
    SkillFlag,
    SkillKind,
    TradeFlag,
    act_to,
)
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_bonuses,
    char_get_desc,
    char_get_exp,
    char_get_forgetcount,
    char_get_forgeting,
    char_get_gold,
    char_get_master,
    char_get_mimic,
    char_get_practice_points,
    char_get_rp,
    char_get_sdesc,
    char_get_skill_slots,
    char_set_exp,
    char_set_forgetcount,
    char_set_forgeting,
    char_set_gold,
    char_set_ingestLearned,
    char_set_practice_points,
    char_set_rp,
    char_set_skill_slots,
)
from dbat.entities.character_utils import (
    char_can_grand_master,
    char_can_see,
    char_get_class_ranks,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_get_skills_base,
    char_get_skills_mod,
    char_get_skills_perf,
    char_is_assassin,
    char_is_blackguard,
    char_is_dragon_disciple,
    char_is_duelist,
    char_is_dwarven_defender,
    char_is_eldritch_knight,
    char_is_evil,
    char_is_good,
    char_is_hierophant,
    char_is_horizon_walker,
    char_is_loremaster,
    char_is_mystic_theurge,
    char_is_neutral,
    char_is_npc,
    char_is_shadowdancer,
    char_is_thaumaturgist,
    char_set_skills_base,
    mob_index_of,
    mob_proto_of,
    send_to_char,
)
from dbat.entities.flags import has_flag
from dbat.net.accounts import save_account
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill, label_of
from dbat.structs import GameWorld, char_data, guild_data, guild_vnum, zone_data
from dbat.systems.class_ import highest_skill_value, level_exp
from dbat.systems.feats import feat_is_available
from dbat.systems.local_limits import gain_exp, gain_level
from dbat.systems.search import get_char_vis, search_target
from dbat.systems.shop import npc_message
from dbat.systems.spec_procs import guild
from dbat.util.args import skip_spaces, take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import add_commas, is_number, parse_int, until_nul
from dbat.vnum import raw_or_none, vnum_range

__all__ = [
    "assign_the_guilds",
    "count_guilds",
    "do_teach",
    "guild_command",
    "handle_ingest_learn",
    "list_guilds",
    "list_skills",
    "print_skills_by_type",
    "rpp_to_level",
    "show_guild",
    "slot_count",
]


def assign_the_guilds(g: GameWorld) -> None:
    """Each guild's master runs guild, the guild keeping any procedure the master had; and the commands the masters use
    are found."""
    from dbat.systems.shop import find_command

    g.cmd_say = find_command(g, "say")
    g.cmd_tell = find_command(g, "tell")
    for gd in g.guilds.all():
        if gd.gm is None:
            continue
        index = mob_index_of(g, gd.gm)
        assert index is not None  # the loader drops a guildmaster with no prototype
        if index.func is not None and index.func is not guild:
            gd.func = index.func
        index.func = guild


def rpp_to_level(ch: char_data) -> int:
    """(guild.cpp) The RPP the character's next level costs."""
    level = char_get_level(ch)
    if level == 2:
        return int(ch.race.rpp_cost)
    if 91 <= level <= 95:
        return 3
    if 96 <= level <= 98:
        return 4
    if level == 99:
        return 5
    return 0


# What a majin learns from ingesting someone who knows it (the C++'s 481-489, 517 and 535)
_INGESTIBLE = frozenset((Skill.KIENZAN, Skill.TRIBEAM, Skill.SPECIAL_BEAM_CANNON, Skill.FINAL_FLASH, Skill.CRUSHER_BALL,
                         Skill.DARKNESS_DRAGON_SLASH, Skill.PSYCHIC_BARRAGE, Skill.HELL_FLASH, Skill.HELL_SPEAR_BLAST,
                         Skill.WATER_RAZOR, Skill.ZEN_BLADE_STRIKE))  # fmt: skip

# The skills each counted once as a set: punches and kicks, and ki attacks
_BODY_SET = (Skill.PUNCH, Skill.KICK, Skill.ELBOW, Skill.KNEE)
_KI_SET = (Skill.KIBALL, Skill.KIBLAST, Skill.BEAM, Skill.SHOGEKIHA, Skill.RENZOKOU_ENERGY_DAN)


def slot_count(ch: char_data) -> int:
    """How many skill slots ch's skills take: the basic attacks one for each set, and a race's own skills none."""
    free_for = {
        Skill.TELEPATHY: ch.race is Race.KANASSAN or ch.race is Race.KAI,
        Skill.ABSORB: ch.race is Race.BIO or ch.race is Race.ANDROID,
        Skill.TAILWHIP: ch.race is Race.ICER,
        Skill.SEISHOU_ENKO: ch.race is Race.ARLIAN,
        Skill.REGENERATE: ch.race is Race.MAJIN or ch.race is Race.NAMEK or ch.race is Race.BIO,
    }
    known = {s for s in Skill if char_get_skill(ch, s) > 0}
    skills = -1 + sum(1 for i in known if i not in _BODY_SET and i not in _KI_SET and not free_for.get(i, False))
    if all(s in known for s in _BODY_SET):
        skills += 1
    if all(s in known for s in _KI_SET):
        skills += 1
    return skills


def _calculate_skill_cost(g: GameWorld, ch: char_data, skill: Skill) -> int:
    """The practice sessions a step in the skill costs: by its tier and how well it is known."""
    flags = skill.flags
    base = char_get_skills_base(ch, skill)
    if SkillFlag.TIER2 in flags:
        cost = 8
    elif SkillFlag.TIER3 in flags:
        cost = 15
    elif SkillFlag.TIER4 in flags:
        cost = 200 if base == 0 else 25
    elif SkillFlag.TIER5 in flags:
        cost = 300 if base == 0 else 40
    else:
        cost = 4

    if base > 90:
        cost += 12
    elif base > 80:
        cost += 10
    elif base > 70:
        cost += 8
    elif base > 50:
        cost += 6
    elif base > 40:
        cost += 2
    elif base > 30:
        cost += 1

    if char_get_forgeting(ch) is not None:
        cost += 6
    if skill == Skill.RUNIC:
        cost += 6
    if skill == Skill.EXTRACT:
        cost += 3
    hoshijin_skills = (
        Skill.PUNCH,
        Skill.KICK,
        Skill.KNEE,
        Skill.ELBOW,
        Skill.UPPERCUT,
        Skill.ROUNDHOUSE,
        Skill.SLAM,
        Skill.HEELDROP,
        Skill.DAGGER,
        Skill.SWORD,
        Skill.CLUB,
        Skill.GUN,
        Skill.SPEAR,
        Skill.BRAWL,
    )
    if ch.race is Race.HOSHIJIN and skill in hoshijin_skills:
        cost += 5
    if skill == Skill.INSTANT_TRANSMISSION:
        cost = 2000 if base == 0 else 50
    if skill == Skill.MYSTIC_MUSIC:
        cost = int(cost * 1.5)
    return cost


def handle_ingest_learn(g: GameWorld, ch: char_data, vict: char_data) -> None:
    """A majin ingesting vict: ch's skills that vict knows too improve, and some of vict's ki skills are learned."""
    send_to_char(g, ch, "@YAll your current skills improve somewhat!@n\r\n")
    for i in Skill:  # (the C++ also left out 141, common speech: never a skill)
        if char_get_skills_base(ch, i) > 0 and char_get_skills_base(vict, i) > 0:
            send_to_char(g, ch, "@YYou gained a lot of new knowledge about @y{}@Y!@n\r\n", i.label)
            if char_get_skills_base(ch, i) + 10 < 100:
                char_set_skills_base(ch, i, char_get_skills_base(ch, i) + 10)
            elif 0 < char_get_skills_base(ch, i) < 100:
                char_set_skills_base(ch, i, char_get_skills_base(ch, i) + 1)
            else:
                char_set_skills_base(ch, i, 100)
        if i in _INGESTIBLE and char_get_skills_base(ch, i) <= 0 and char_get_skills_base(vict, i) > 0:
            char_set_skills_base(ch, i, char_get_skills_base(ch, i) + rand_number(g, 10, 25))
            send_to_char(g, ch, "@YYou learned @y{}@Y from ingesting your target!@n\r\n", i.label)
            char_set_skill_slots(ch, char_get_skill_slots(ch) + 1)
            char_set_ingestLearned(ch, 1)


@ported("do_teach")
def do_teach(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg:
        send_to_char(g, ch, "What skill are you wanting to teach?\r\n")
        return
    skill = Skill.find(arg)
    if skill is None:
        send_to_char(g, ch, "@MThat is not a valid skill!@n\r\n")
        return
    if char_get_skills_base(ch, skill) < 101:
        send_to_char(g, ch, "You are not a Grand Master in that skill!\r\n")
        send_to_char(g, ch, "@wSyntax: teach (skill) (target)@n\r\n")
        return
    if not arg2:
        send_to_char(g, ch, "@wWho are you wanting to teach @C{}@w to?@n\r\n", skill.label)
        send_to_char(g, ch, "@wSyntax: teach (skill) (target)@n\r\n")
        return
    vict = get_char_vis(g, ch, search_target(arg2), FindFlag.CHAR_ROOM)
    if vict is None:
        send_to_char(g, ch, "@wTeach who?@n\r\n")
        send_to_char(g, ch, "@wSyntax: teach (skill) (target)@n\r\n")
        return

    cost = _calculate_skill_cost(g, vict, skill)
    free = False
    if char_get_skills_base(ch, skill) >= 103:
        cost = int(cost * 0.5)
        if rand_number(g, 1, 4) == 4:
            free = True
    elif char_get_skills_base(ch, skill) == 102:
        cost = int(cost * 0.5)
    else:
        cost = int(cost * 0.75)
    if cost == 0:  # Just to be sure
        cost = 1

    if char_get_master(g, vict) is None or char_get_master(g, vict) is not ch:
        send_to_char(g, ch, "They must be following you in order for you to teach them.\r\n")
        return
    if char_get_forgeting(vict) == skill:
        send_to_char(g, ch, "They are trying to forget that skill!\r\n")
        return
    if char_get_practice_points(g, vict) < cost:
        send_to_char(g, ch, "They do not have enough practice sessions for you to teach them.\r\n")
        return
    if char_get_skills_base(vict, skill) >= 80:
        send_to_char(g, ch, "You can not teach them anymore.\r\n")
        return
    if char_get_skills_base(vict, skill) <= 0:
        send_to_char(g, ch, "They do not even know the basics. It's a waste of your teaching skills.\r\n")
        return
    name = skill.label
    act(
        g,
        str_format("@YYou instruct @y$N@Y in the finer points of @C{}@Y.@n\r\n", name),
        True,
        ch,
        None,
        vict,
        act_target(act_to.actor),
    )
    act(
        g,
        str_format("@y$n@Y instructs you in the finer points of @C{}@Y.@n\r\n", name),
        True,
        ch,
        None,
        vict,
        act_target(act_to.vict),
    )
    act(
        g,
        str_format("@y$n@Y instructs @y$N@Y in the finer points of @C{}@Y.@n\r\n", name),
        True,
        ch,
        None,
        vict,
        act_target(act_to.notvict),
    )
    char_set_skills_base(vict, skill, char_get_skills_base(vict, skill) + 1)
    if not free:
        char_set_practice_points(g, vict, char_get_practice_points(g, vict) - cost)
    else:
        send_to_char(g, ch, "@GYou teach your lesson so well that it cost them nothing to learn from you!@n\r\n")
        send_to_char(g, vict, "@GYour teacher taught you the lesson so well that it cost you nothing!@n\r\n")


def print_skills_by_type(g: GameWorld, ch: char_data, sktype: SkillKind, argument: str) -> str:
    """The skills ch knows, those named by part, or known at least so well. (Only SKILL lists anything: a character
    holds no spells, and no entry was ever of another kind, the languages included.)"""
    buf = ""
    count = 0
    arg, _ = take_arg(argument)
    for i in Skill if sktype == SkillKind.SKILL else ():
        known = char_get_skill(ch, i)
        if arg:
            if (parse_int(arg) <= 0 and until_nul(arg) not in i.label) or parse_int(arg) > char_get_skill(ch, i):
                known = 0
        if known == 0:
            continue
        mod = char_get_skills_mod(ch, i)
        buf2 = str_format(" (base {:d} + bonus {:d})", char_get_skills_base(ch, i), mod) if mod else ""
        count += 1
        canknow = highest_skill_value(char_get_level(ch), char_get_skill(ch, i))
        perf = char_get_skills_perf(ch, i)
        buf += str_format(
            "@y(@Y{:>2d}@y) @W{:<30}  @y(@Y{:>2d}@y) @C{:>3d}@D/@c{:>3d}   {}@n{}{}\r\n",
            count,
            i.label,
            count,
            char_get_skill(ch, i),
            canknow,
            ("@ROver Charge" if perf == 1 else "@BAccurate" if perf == 2 else "@GEfficient") if perf > 0 else "",
            " @D(@YGrand Master@D)@n" if char_get_skills_base(ch, i) > 100 else "",
            buf2,
        )
    return buf


def list_skills(g: GameWorld, ch: char_data, arg: str) -> None:
    """What ch knows, as practice shows it away from a guild."""
    points = char_get_practice_points(g, ch)
    buf2 = str_format("You have {:d} practice session{} remaining.\r\n", points, "" if points == 1 else "s")
    buf2 += "\r\nYou know the following skills:     @CKnown@D/@cPrac. Max@n\r\n@w-------------------------------------------------------@n\r\n"
    buf2 += print_skills_by_type(g, ch, SkillKind.SKILL, arg)
    buf2 += str_format("\r\n@DSkill Slots@W: @M{:d}@W/@m{:d}", slot_count(ch), char_get_skill_slots(ch))
    send_to_char(g, ch, buf2)


def _trade_flagged(guild: guild_data, flag: TradeFlag) -> bool:
    return flag in guild.with_who


def _tell(g: GameWorld, keeper: char_data, text: str) -> None:
    acmd("do_tell")(g, keeper, text, g.cmd_tell, 0)


def _is_guild_open(g: GameWorld, keeper: char_data, guild: guild_data, msg: bool) -> bool:
    if not (guild.open > g.time_info.hours and guild.close < g.time_info.hours):
        return True
    if msg:
        acmd("do_say")(g, keeper, MSG_TRAINER_NOT_OPEN, g.cmd_tell, 0)
    return False


def _is_guild_ok_char(g: GameWorld, keeper: char_data, ch: char_data, guild: guild_data) -> bool:
    if not char_can_see(g, keeper, ch):
        acmd("do_say")(g, keeper, MSG_TRAINER_NO_SEE_CH, g.cmd_say, 0)
        return False
    if char_get_level(ch) < guild.minlvl:
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_TRAINER_MINLVL))
        return False
    if (
        (char_is_good(ch) and _trade_flagged(guild, TradeFlag.NOGOOD))
        or (char_is_evil(ch) and _trade_flagged(guild, TradeFlag.NOEVIL))
        or (char_is_neutral(ch) and _trade_flagged(guild, TradeFlag.NONEUTRAL))
    ):
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_TRAINER_DISLIKE_ALIGN))
        return False
    if char_is_npc(ch):
        return False

    noes = (
        (Sensei.ROSHI.matches, TradeFlag.NOWIZARD), (Sensei.PICCOLO.matches, TradeFlag.NOCLERIC), (Sensei.KRANE.matches, TradeFlag.NOROGUE),
        (Sensei.NAIL.matches, TradeFlag.NOFIGHTER), (Sensei.GINYU.matches, TradeFlag.NOPALADIN), (Sensei.FRIEZA.matches, TradeFlag.NOSORCERER),
        (Sensei.TAPION.matches, TradeFlag.NODRUID), (Sensei.ANDSIX.matches, TradeFlag.NOBARD), (Sensei.DABURA.matches, TradeFlag.NORANGER),
        (Sensei.BARDOCK.matches, TradeFlag.NOMONK), (Sensei.KABITO.matches, TradeFlag.NOBARBARIAN), (Sensei.JINTO.matches, TradeFlag.NOARCANE_ARCHER),
        (Sensei.TSUNA.matches, TradeFlag.NOARCANE_TRICKSTER), (Sensei.KURZAK.matches, TradeFlag.NOARCHMAGE),
        (char_is_assassin, TradeFlag.NOASSASSIN), (char_is_blackguard, TradeFlag.NOBLACKGUARD),
        (char_is_dragon_disciple, TradeFlag.NODRAGON_DISCIPLE), (char_is_duelist, TradeFlag.NODUELIST),
        (char_is_dwarven_defender, TradeFlag.NODWARVEN_DEFENDER), (char_is_eldritch_knight, TradeFlag.NOELDRITCH_KNIGHT),
        (char_is_hierophant, TradeFlag.NOHIEROPHANT), (char_is_horizon_walker, TradeFlag.NOHORIZON_WALKER),
        (char_is_loremaster, TradeFlag.NOLOREMASTER), (char_is_mystic_theurge, TradeFlag.NOMYSTIC_THEURGE),
        (char_is_shadowdancer, TradeFlag.NOSHADOWDANCER), (char_is_thaumaturgist, TradeFlag.NOTHAUMATURGIST),
    )  # fmt: skip
    onlies = (
        (Sensei.ROSHI.matches, TradeFlag.ONLYWIZARD), (Sensei.PICCOLO.matches, TradeFlag.ONLYCLERIC), (Sensei.KRANE.matches, TradeFlag.ONLYROGUE),
        (Sensei.BARDOCK.matches, TradeFlag.ONLYMONK), (Sensei.GINYU.matches, TradeFlag.ONLYPALADIN), (Sensei.NAIL.matches, TradeFlag.ONLYFIGHTER),
        (Sensei.FRIEZA.matches, TradeFlag.ONLYSORCERER), (Sensei.TAPION.matches, TradeFlag.ONLYDRUID), (Sensei.ANDSIX.matches, TradeFlag.ONLYBARD),
        (Sensei.DABURA.matches, TradeFlag.ONLYRANGER), (Sensei.KABITO.matches, TradeFlag.ONLYBARBARIAN),
        (Sensei.JINTO.matches, TradeFlag.ONLYARCANE_ARCHER), (Sensei.TSUNA.matches, TradeFlag.ONLYARCANE_TRICKSTER),
        (Sensei.KURZAK.matches, TradeFlag.ONLYARCHMAGE), (char_is_assassin, TradeFlag.ONLYASSASSIN),
        (char_is_blackguard, TradeFlag.ONLYBLACKGUARD), (char_is_dragon_disciple, TradeFlag.ONLYDRAGON_DISCIPLE),
        (char_is_duelist, TradeFlag.ONLYDUELIST), (char_is_dwarven_defender, TradeFlag.ONLYDWARVEN_DEFENDER),
        (char_is_eldritch_knight, TradeFlag.ONLYELDRITCH_KNIGHT), (char_is_hierophant, TradeFlag.ONLYHIEROPHANT),
        (char_is_horizon_walker, TradeFlag.ONLYHORIZON_WALKER), (char_is_loremaster, TradeFlag.ONLYLOREMASTER),
        (char_is_mystic_theurge, TradeFlag.ONLYMYSTIC_THEURGE), (char_is_shadowdancer, TradeFlag.ONLYSHADOWDANCER),
        (char_is_thaumaturgist, TradeFlag.ONLYTHAUMATURGIST),
    )  # fmt: skip
    if any(is_(ch) and _trade_flagged(guild, flag) for is_, flag in noes) or any(
        not is_(ch) and _trade_flagged(guild, flag) for is_, flag in onlies
    ):
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_TRAINER_DISLIKE_CLASS))
        return False
    races = (
        (Race.HUMAN.matches, TradeFlag.NOHUMAN), (Race.SAIYAN.matches, TradeFlag.NOSAIYAN), (Race.ICER.matches, TradeFlag.NOICER),
        (Race.KONATSU.matches, TradeFlag.NOKONATSU), (Race.NAMEK.matches, TradeFlag.NONAMEK), (Race.MUTANT.matches, TradeFlag.NOMUTANT),
        (Race.KANASSAN.matches, TradeFlag.NOKANASSAN), (Race.ANDROID.matches, TradeFlag.NOANDROID), (Race.BIO.matches, TradeFlag.NOBIO),
        (Race.DEMON.matches, TradeFlag.NODEMON), (Race.MAJIN.matches, TradeFlag.NOMAJIN), (Race.KAI.matches, TradeFlag.NOKAI),
        (Race.TRUFFLE.matches, TradeFlag.NOTRUFFLE), (Race.HOSHIJIN.matches, TradeFlag.NOGOBLIN), (Race.ANIMAL.matches, TradeFlag.NOANIMAL),
        (Race.SAIBA.matches, TradeFlag.NOORC), (Race.SERPENT.matches, TradeFlag.NOSNAKE), (Race.OGRE.matches, TradeFlag.NOTROLL),
        (Race.HALFBREED.matches, TradeFlag.NOHALFBREED), (Race.YARDRATIAN.matches, TradeFlag.NOMINOTAUR), (Race.ARLIAN.matches, TradeFlag.NOKOBOLD),
    )  # fmt: skip
    if any(is_(ch) and _trade_flagged(guild, flag) for is_, flag in races):
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_TRAINER_DISLIKE_RACE))
        return False
    return True


def _is_guild_ok(g: GameWorld, keeper: char_data, ch: char_data, guild: guild_data) -> bool:
    return _is_guild_open(g, keeper, guild, True) and _is_guild_ok_char(g, keeper, ch, guild)


def _does_guild_know(g: GameWorld, guild: guild_data, skill: Skill) -> bool:
    return guild.skills[skill.id]


def _does_guild_know_feat(g: GameWorld, guild: guild_data, i: int) -> bool:
    return 0 <= i < NUM_FEATS_DEFINED and guild.feats[i]


def _what_does_guild_know(g: GameWorld, guild: guild_data, ch: char_data) -> None:
    points = char_get_practice_points(g, ch)
    buf2 = str_format("You have {:d} practice session{} remaining.\r\n", points, "" if points == 1 else "s")
    buf2 += "You can practice these skills:     @CKnown@D/@cPrac. Max    @GPS Cost@n\r\n@w-------------------------------------------------------------@n\r\n"

    count = 0
    for i in Skill:  # not spell_sort_info[]
        if _does_guild_know(g, guild, i):
            # every skill was learnable cross-class by every class (the old table's only value)
            k = SKLEARN_CROSSCLASS if any(char_get_class_ranks(ch, j) > 0 for j in range(NUM_CLASSES)) else 0
            canknow = highest_skill_value(char_get_level(ch), k)
            count += 1
            cost = _calculate_skill_cost(g, ch, i)
            buf2 += str_format(
                "@y(@Y{:>2d}@y) @W{:<30} @y(@Y{:>2d}@y) @C{:d}@D/@c{:>3d}        @g{:d}{}@n\r\n",
                count,
                i.label,
                count,
                char_get_skills_base(ch, i),
                canknow,
                cost,
                "  @D(@YGrand Master@D)@n" if char_get_skills_base(ch, i) > 100 else "",
            )

    for sortpos in range(1, NUM_FEATS_DEFINED + 1):
        i = g.feat_sort_info[sortpos]
        if (
            _does_guild_know_feat(g, guild, i)
            and feat_is_available(ch, i, 0)
            and g.feat_list[i].in_game
            and g.feat_list[i].can_learn
        ):
            buf2 += str_format("@b{:<20}@n\r\n", g.feat_list[i].name)

    if g.config_info.play.enable_languages:
        buf2 += "\r\nand the following languages:\r\n"  # (none follow: no entry was ever a language)

    send_to_char(g, ch, buf2)


# The skills a sensei needs trained before a tier 4 skill: the test, the skills (at 40), and what's said
_TIER4_NEEDS: tuple[tuple[Callable[[char_data], bool], tuple[Skill, ...], str], ...] = (
    (Sensei.ROSHI.matches, (Skill.KAMEHAMEHA, Skill.KIENZAN), "Kamehameha and Kienzan"),
    (Sensei.TSUNA.matches, (Skill.WATER_RAZOR, Skill.WATER_SPIKES), "Water Razor and Water Spikes"),
    (Sensei.PICCOLO.matches, (Skill.MASENKO, Skill.SPECIAL_BEAM_CANNON), "Masenko and Special Beam Cannon"),
    (Sensei.FRIEZA.matches, (Skill.DEATHBEAM, Skill.KIENZAN), "Deathbeam and Kienzan"),
    (Sensei.GINYU.matches, (Skill.CRUSHER_BALL, Skill.ERASER_CANNON), "Crusher Ball and Eraser Cannon"),
    (Sensei.BARDOCK.matches, (Skill.GALIK_GUN, Skill.FINAL_FLASH), "Galik Gun and Final Flash"),
    (Sensei.TAPION.matches, (Skill.TWIN_SLASH, Skill.DARKNESS_DRAGON_SLASH), "Twin Slash and Darkness Dragon Slash"),
    (Sensei.NAIL.matches, (Skill.MASENKO, Skill.KOUSENGAN), "Masenko and Kousengan"),
    (Race.ANDROID.matches, (Skill.DUAL_BEAM, Skill.HELL_FLASH), "Dual Beam and Hell Flash"),
    (Sensei.JINTO.matches, (Skill.STAR_BREAKER,), "Star Breaker"),
)


def _prereq_pass(g: GameWorld, ch: char_data, snum: Skill) -> bool:
    """Whether ch has trained what the skill needs first, saying what if not."""

    def below(*skills_at: tuple[Skill, int]) -> bool:
        return any(char_get_skills_base(ch, s) < at for s, at in skills_at)

    def refuse(text: str) -> bool:
        send_to_char(g, ch, text)
        return False

    flags = snum.flags
    if snum in (Skill.KOUSENGAN, Skill.TSUIHIDAN, Skill.RENZOKOU_ENERGY_DAN, Skill.SHOGEKIHA):
        if below((Skill.KIBALL, 40), (Skill.KIBLAST, 40), (Skill.BEAM, 40)):
            return refuse(
                "You can not train that skill until you at least have trained Kiball, Kiblast, and Beam to Skill LVL 40."
            )
    elif snum == Skill.INSTANT_TRANSMISSION:
        if below((Skill.FOCUS, 90), (Skill.CONCENTRATION, 90), (Skill.ZANZOKEN, 90)):
            return refuse(
                "You can not train instant transmission until you have Focus, Concentration, and Zanzoken up to Skill LVL 90."
            )
    elif snum == Skill.SLAM:
        if below((Skill.UPPERCUT, 50)):
            return refuse("You can not train that skill until you at least have trained uppercut to Skill LVL 50.")
    elif snum == Skill.UPPERCUT:
        if below((Skill.ELBOW, 40)):
            return refuse("You can not train that skill until you at least have trained elbow to Skill LVL 40.")
    elif snum == Skill.HEELDROP:
        if below((Skill.ROUNDHOUSE, 50)):
            return refuse("You can not train that skill until you at least have trained roundhouse to Skill LVL 50.")
    elif snum == Skill.ROUNDHOUSE:
        if below((Skill.KNEE, 40)):
            return refuse("You can not train that skill until you at least have trained knee to Skill LVL 40.")
    elif snum in (Skill.KIBALL, Skill.KIBLAST, Skill.BEAM):
        if below((Skill.FOCUS, 30)):
            return refuse("You can not train that skill until you at least have trained focus to Skill LVL 30.")
    elif SkillFlag.TIER2 in flags or SkillFlag.TIER3 in flags:
        if snum not in (Skill.BASH, Skill.HEADBUTT) and below(
            (Skill.TSUIHIDAN, 40), (Skill.RENZOKOU_ENERGY_DAN, 40), (Skill.SHOGEKIHA, 40)
        ):
            return refuse(
                "You can not train that skill until you at least have trained Tsuihidan, Renzokou Energy Dan, and Shogekiha to Skill LVL 40."
            )
    elif SkillFlag.TIER4 in flags:
        for is_, skills, names in _TIER4_NEEDS:
            if is_(ch) and below(*((s, 40) for s in skills)):
                return refuse(
                    str_format(
                        "You can not train that skill until you at least have trained {} to Skill LVL 40.", names
                    )
                )
    elif SkillFlag.TIER5 in flags:
        if below((Skill.FOCUS, 60), (Skill.CONCENTRATION, 80)):
            return refuse(
                "You can not train that skill until you at least have trained focus to Skill LVL 60 and concentration to Skill LVL 80."
            )
    return True


def _handle_forget(g: GameWorld, keeper: char_data, guild: guild_data, ch: char_data, argument: str) -> None:
    text = skip_spaces(argument)
    if not text:
        send_to_char(g, ch, "What skill do you want to start to forget?\r\n")
        return
    skill_num = Skill.find(text)
    if skill_num is None:
        send_to_char(g, ch, "@MThat is not a valid skill!@n\r\n")
        return
    if char_get_skills_base(ch, skill_num) > 30:
        send_to_char(g, ch, "@MYou can not forget that skill, you know too much about it.@n\r\n")
        return
    if skill_num == Skill.MIMIC and char_get_mimic(ch) is not None:
        send_to_char(g, ch, "@MYou can not forget mimic while you are using it!\r\n")
    elif skill_num == Skill.FOCUS:
        send_to_char(g, ch, "@MYou can not forget such a fundamental skill!@n\r\n")
    elif char_get_skills_base(ch, skill_num) <= 0:
        send_to_char(g, ch, "@MYou can not forget a skill you don't know!@n\r\n")
    elif char_get_forgeting(ch) == skill_num:
        send_to_char(g, ch, "@MYou stop forgetting {}@n\r\n", skill_num.label)
        char_set_forgetcount(ch, 0)
        char_set_forgeting(ch, None)
    elif (forgetting := char_get_forgeting(ch)) is not None:
        send_to_char(
            g,
            ch,
            "@MYou stop forgetting {}, and start trying to forget {}.@n\r\n",
            forgetting.label,
            skill_num.label,
        )
        char_set_forgetcount(ch, 0)
        char_set_forgeting(ch, skill_num)
    else:
        send_to_char(g, ch, "@MYou start trying to forget {}.@n\r\n", skill_num.label)
        char_set_forgetcount(ch, 0)
        char_set_forgeting(ch, skill_num)


def _handle_grand(g: GameWorld, keeper: char_data, guild: guild_data, ch: char_data, argument: str) -> None:
    text = skip_spaces(argument)
    if not char_can_grand_master(ch):
        send_to_char(g, ch, "Your race can not become a Grand Master in a skill through this process.\r\n")
        return
    if not text:
        send_to_char(g, ch, "What skill do you want to become a Grand Master in?")
        return
    skill_num = Skill.find(text)
    if skill_num is None:
        send_to_char(g, ch, "@MThat is not a valid skill!@n\r\n")
        return
    if not _does_guild_know(g, guild, skill_num):
        _tell(g, keeper, npc_message(guild.no_such_skill, char_get_name(ch)))
        return
    base = char_get_skills_base(ch, skill_num)
    if base <= 0:
        send_to_char(g, ch, "You do not know that skill!\r\n")
        return
    if base < 100:
        send_to_char(g, ch, "You haven't even mastered that skill. How can you become a Grand Master in it?\r\n")
        return
    if base >= 103:
        send_to_char(
            g,
            ch,
            "You have already become a Grand Master in that skill and have progessed as far as possible in it.\r\n",
        )
        return
    if char_get_practice_points(g, ch) < 1000:
        send_to_char(g, ch, "You need at least 1,000 practice sessions to rank up beyond 100 in a skill.\r\n")
        return
    if base == 100:
        send_to_char(g, ch, "@YYou have ascended to Grand Master in the skill, @C{}@Y.\r\n", skill_num.label)
    else:
        send_to_char(g, ch, "@YYou have ranked up in your Grand Mastery of the skill, @C{}@Y.\r\n", skill_num.label)
    char_set_skills_base(ch, skill_num, base + 1)
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) - 1000)


# The most of sense some senseis can practice: the test and the limit
_SENSE_LIMITS: tuple[tuple[Callable[[char_data], bool], int], ...] = (
    (Sensei.TAPION.matches, 75), (Sensei.DABURA.matches, 75), (Sensei.JINTO.matches, 75), (Sensei.TSUNA.matches, 75),
    (Sensei.FRIEZA.matches, 50), (Sensei.ANDSIX.matches, 50), (Sensei.KURZAK.matches, 50), (Sensei.GINYU.matches, 50), (Sensei.BARDOCK.matches, 50),
)  # fmt: skip


def _forgetting_along(g: GameWorld, ch: char_data) -> None:
    """A step more forgotten of what ch is trying to forget, and it gone at the fifth."""
    char_set_forgetcount(ch, char_get_forgetcount(ch) + 1)
    forgetting = char_get_forgeting(ch)
    if char_get_forgetcount(ch) >= 5 and forgetting is not None:
        char_set_skills_base(ch, forgetting, 0)
        send_to_char(g, ch, "@MYou have finally forgotten what little you knew of {}@n\r\n", forgetting.label)
        char_set_forgeting(ch, None)
        char_set_forgetcount(ch, 0)
        save_char(g, ch)


def _handle_practice(g: GameWorld, keeper: char_data, guild: guild_data, ch: char_data, argument: str) -> None:
    text = skip_spaces(argument)
    if not text:
        _what_does_guild_know(g, guild, ch)
        return
    if char_get_practice_points(g, ch) <= 0:
        send_to_char(g, ch, "You do not seem to be able to practice now.\r\n")
        return
    if has_flag(ch, AffFlag.SHOCKED):
        send_to_char(g, ch, "You can not practice while your mind is shocked!\r\n")
        return
    skill_num = Skill.find(text)
    if skill_num is None:
        send_to_char(g, ch, "@MThat is not a valid skill!@n\r\n")
        return
    if until_nul(text) in ch.sensei.style:
        skill_num = Skill.FIGHTING_ARTS
    if skill_num == char_get_forgeting(ch):
        send_to_char(g, ch, "You can't practice that! You are trying to forget it!@n\r\n")
        return

    # Does the GM know the skill the player wants to learn?
    if not _does_guild_know(g, guild, skill_num):
        _tell(g, keeper, npc_message(guild.no_such_skill, char_get_name(ch)))
        return
    learntype = SKLEARN_CROSSCLASS  # every skill's, in the old table
    highest = highest_skill_value(char_get_level(ch), learntype)
    pointcost = _calculate_skill_cost(g, ch, skill_num)
    if char_get_practice_points(g, ch) < pointcost:
        send_to_char(
            g,
            ch,
            "You need {:d} practice session{} to increase that skill.\r\n",
            pointcost,
            "" if pointcost == 1 else "s",
        )
        return
    if not _prereq_pass(g, ch, skill_num):
        return
    base = char_get_skills_base(ch, skill_num)
    if base >= highest:
        send_to_char(g, ch, "You cannot increase that skill again until you progress further.\r\n")
        return
    if (
        base >= 75
        and char_get_bonuses(ch, BONUS_MASOCHISTIC) > 0
        and skill_num in (Skill.PARRY, Skill.ZANZOKEN, Skill.DODGE, Skill.BARRIER, Skill.BLOCK, Skill.TOUGH_SKIN)
    ):
        send_to_char(g, ch, "You cannot increase that skill again because it would deny you the pain you enjoy.\r\n")
        return
    if skill_num == Skill.SENSE and any(base >= most and is_(ch) for is_, most in _SENSE_LIMITS):
        send_to_char(g, ch, "You cannot practice that anymore.\r\n")
        return
    if base >= 100:
        send_to_char(g, ch, "You know everything about that skill.\r\n")
        return
    if base == 0:
        if slot_count(ch) >= char_get_skill_slots(ch):
            send_to_char(g, ch, "You already know the maximum number of skills you can for the time being!\r\n")
            return
        if skill_num is not Skill.FIGHTING_ARTS:
            send_to_char(g, ch, "You practice and master the basics!\r\n")
        else:
            send_to_char(g, ch, "You practice the basics of {}\r\n", ch.sensei.style)
        char_set_skills_base(ch, skill_num, base + rand_number(g, 10, 25))
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) - pointcost)
        forgetting = char_get_forgeting(ch)
        # (the C++ also "stopped" forgetting skill 0 when it forgot nothing: no change)
        if forgetting is not None and char_get_skills_base(ch, forgetting) < 30:
            _forgetting_along(g, ch)
        return
    if skill_num is not Skill.FIGHTING_ARTS:
        send_to_char(g, ch, "You practice for a while and manage to advance your technique. ({:d})\r\n", base + 1)
    else:
        send_to_char(g, ch, "You practice the basics of {}. ({:d})\r\n", ch.sensei.style, base + 1)
    char_set_skills_base(ch, skill_num, base + 1)
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) - pointcost)
    if char_get_skills_base(ch, skill_num) >= 100:
        send_to_char(g, ch, "You learned a lot by mastering that skill.\r\n")
        if ch.race is Race.KONATSU and skill_num == Skill.PARRY:
            char_set_skills_base(ch, skill_num, char_get_skills_base(ch, skill_num) + 5)
        gain_exp(g, ch, level_exp(ch, char_get_level(ch) + 1) // 20)
    if char_get_forgeting(ch) is not None:
        _forgetting_along(g, ch)


def _handle_gain(g: GameWorld, keeper: char_data, guild: guild_data, ch: char_data, argument: str) -> None:
    whichclass = ch.sensei
    rpp_cost = rpp_to_level(ch)
    if char_get_level(ch) < 100 and char_get_exp(ch) >= level_exp(ch, char_get_level(ch) + 1):
        if char_get_rp(ch) < rpp_cost:
            send_to_char(g, ch, "You need at least {:d} RPP to gain the next level.\r\n", rpp_cost)
        else:
            char_set_rp(ch, char_get_rp(ch) - rpp_cost)
            nn(char_get_desc(ch)).acct.rpp = char_get_rp(ch)
            save_account(char_get_desc(ch))
            send_to_char(g, ch, "@D(@cRPP@W: @w-{:d}@D)@n\n\n", rpp_cost)
            gain_level(g, ch, whichclass)
    else:
        send_to_char(g, ch, "You are not yet ready for further advancement.\r\n")


def _handle_study(g: GameWorld, keeper: char_data, guild: guild_data, ch: char_data, argument: str) -> None:
    expcost, goldcost, reward = 25000, 750, 25
    level = char_get_level(ch)
    goldadjust = expadjust = 0
    if level >= 100:
        goldadjust = 500
        expcost = 0
    else:
        steps = (
            (91, 450, 12500),
            (81, 400, 10000),
            (71, 350, 7500),
            (61, 300, 5000),
            (51, 250, 2500),
            (41, 200, 0),
            (31, 150, 0),
            (21, 100, 0),
            (11, 50, 0),
        )
        step = next((s for s in steps if level >= s[0]), None)
        if step is not None:
            _, goldadjust, expadjust = step
    goldcost += goldadjust
    expcost += expadjust

    fail = False
    if char_get_exp(ch) < expcost:
        send_to_char(
            g, ch, "You do not have enough experience to study. @D[@wCost@W: @G{}@D]@n\r\n", add_commas(expcost)
        )
        fail = True
    if char_get_gold(ch) < goldcost:
        send_to_char(g, ch, "You do not have enough zenni to study. @D[@wCost@W: @Y{}@D]@n\r\n", add_commas(goldcost))
        fail = True
    if fail:
        return

    char_set_exp(ch, char_get_exp(ch) - expcost)
    char_set_gold(ch, char_get_gold(ch) - goldcost)
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) + 25)
    act(g, "@c$N@W spends time lecturing you on various subjects.@n", True, ch, None, keeper, act_target(act_to.actor))
    act(
        g, "@c$N@W spends time lecturing @C$n@W on various subjects.@n", True, ch, None, keeper, act_target(act_to.room)
    )
    send_to_char(
        g,
        ch,
        "@wYou have gained {:d} practice sessions in exchange for {} EXP and {} zenni.\r\n",
        reward,
        add_commas(expcost),
        add_commas(goldcost),
    )


_GUILD_COMMANDS: dict[str, Callable[[GameWorld, char_data, guild_data, char_data, str], None]] = {
    "practice": _handle_practice,
    "gain": _handle_gain,
    "forget": _handle_forget,
    "study": _handle_study,
    "grand": _handle_grand,
}


def guild_command(g: GameWorld, ch: char_data, keeper: char_data, guild: guild_data, cmd: int, argument: str) -> bool:
    """What guild() does with a command once the master is found awake: whether it took it."""
    handle = _GUILD_COMMANDS.get(g.complete_cmd_info[cmd].command)
    if handle is None:
        return False
    if not _is_guild_ok(g, keeper, ch, guild):
        return True
    handle(g, keeper, guild, ch, argument)
    return True


def _guild_customer_string(g: GameWorld, guild: guild_data, detailed: bool) -> str:

    buf = ""
    for gindex in range(NUM_TRADER_NAMES):
        flag = nn(TradeFlag.from_bit(gindex))
        if detailed:
            if not _trade_flagged(guild, flag):
                buf += str_format(", {}", TradeFlag.labels()[gindex])
        else:
            buf += "_" if _trade_flagged(guild, flag) else TradeFlag.labels()[gindex][:1]
    return buf


def _list_all_guilds(g: GameWorld, ch: char_data) -> None:
    buf = "Virtual   G.Master\tCharge   Members\r\n----------------------------------------------------------------------\r\n"
    for gm_nr in g.guilds.all():
        buf1 = "<NONE>" if gm_nr.gm is None else str_format("{:>6d}", raw_or_none(nn(mob_index_of(g, gm_nr.gm)).vnum))
        buf += str_format(
            "{:>6d}\t{}\t\t{:>5.2f}\t{}\r\n",
            raw_or_none(gm_nr.vnum),
            buf1,
            gm_nr.charge,
            _guild_customer_string(g, gm_nr, False),
        )
    send_to_char(g, ch, buf)


def _list_detailed_guild(g: GameWorld, ch: char_data, gm_nr: guild_data) -> None:
    master = mob_index_of(g, gm_nr.gm)
    buf1 = (
        str_format("{:>6d}   ", raw_or_none(master.vnum)) if master is not None else "<NONE>"
    )  # a guild with no master, which this once dereferenced
    buf = str_format(" Guild Master: {}\r\n", buf1)
    buf += str_format(" Hours: {:>4d} to {:>4d},  Surcharge: {:>5.2f}\r\n", gm_nr.open, gm_nr.close, gm_nr.charge)
    buf += str_format(" Min Level will train: {:d}\r\n", gm_nr.minlvl)
    buf += str_format(" Whom will train: {}\r\n", _guild_customer_string(g, gm_nr, True))
    # now for the REAL reason why someone would want to see a Guild :)
    buf += " The GM can teach the following:\r\n"
    buf += "".join(str_format(" {} \r\n", label_of(i)) for i in range(SKILL_TABLE_SIZE) if gm_nr.skills[i])
    send_to_char(g, ch, buf)


def show_guild(g: GameWorld, ch: char_data, arg: str) -> None:
    """The list of guilds, or one in detail, by its vnum."""
    if not arg:
        _list_all_guilds(g, ch)
        return
    number = guild_vnum(parse_int(arg)) if is_number(arg) else None  # parse_vnum(), strict
    if number is not None and number.value > 0:
        guild = g.guilds.find(number)
        if guild is None:
            send_to_char(g, ch, "Illegal guild master number.\n\r")
            return
        _list_detailed_guild(g, ch, guild)


def list_guilds(g: GameWorld, ch: char_data, rnum: zone_data | None, asked: vnum_range) -> None:
    """List all guilds in a zone."""
    range_ = vnum_range(rnum.bot, rnum.top) if rnum is not None else asked
    counter = 0
    send_to_char(g, ch, "Index VNum    Guild Master\r\n----- ------- ---------------------------------------------\r\n")
    if not any(True for _ in g.guilds.all()):
        return
    for i in g.guilds.all():
        if range_.holds(i.vnum):
            counter += 1
            send_to_char(g, ch, "@g{:>4d}@n) [@c{:<5d}@n]", counter, raw_or_none(i.vnum))
            send_to_char(
                g,
                ch,
                " @c[@y{:d}@c]@y {}@n",
                -1 if i.gm is None else raw_or_none(nn(mob_index_of(g, i.gm)).vnum),
                "" if i.gm is None else char_get_sdesc(nn(mob_proto_of(g, i.gm))),
            )
            send_to_char(g, ch, "\r\n")
    if counter == 0:
        send_to_char(g, ch, "None found.\r\n")


def count_guilds(g: GameWorld, range_: vnum_range) -> int:
    return sum(1 for guild in g.guilds.all() if range_.holds(guild.vnum))
