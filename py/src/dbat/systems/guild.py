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
    SKILL_ABSORB,
    SKILL_BARRIER,
    SKILL_BEAM,
    SKILL_BLOCK,
    SKILL_BRAWL,
    SKILL_BREAKER,
    SKILL_CLUB,
    SKILL_CONCENTRATION,
    SKILL_CRUSHER,
    SKILL_DAGGER,
    SKILL_DDSLASH,
    SKILL_DEATHBEAM,
    SKILL_DODGE,
    SKILL_DUALBEAM,
    SKILL_ELBOW,
    SKILL_ERASER,
    SKILL_EXTRACT,
    SKILL_FINALFLASH,
    SKILL_FOCUS,
    SKILL_GALIKGUN,
    SKILL_GUN,
    SKILL_HEELDROP,
    SKILL_HELLFLASH,
    SKILL_INSTANTT,
    SKILL_KAMEHAMEHA,
    SKILL_KIBALL,
    SKILL_KIBLAST,
    SKILL_KICK,
    SKILL_KIENZAN,
    SKILL_KNEE,
    SKILL_KOUSENGAN,
    SKILL_MASENKO,
    SKILL_MIMIC,
    SKILL_MYSTICMUSIC,
    SKILL_PARRY,
    SKILL_PUNCH,
    SKILL_REGENERATE,
    SKILL_RENZO,
    SKILL_ROUNDHOUSE,
    SKILL_RUNIC,
    SKILL_SBC,
    SKILL_SEISHOU,
    SKILL_SENSE,
    SKILL_SHOGEKIHA,
    SKILL_SLAM,
    SKILL_SPEAR,
    SKILL_SWORD,
    SKILL_TABLE_SIZE,
    SKILL_TAILWHIP,
    SKILL_TELEPATHY,
    SKILL_TSKIN,
    SKILL_TSLASH,
    SKILL_TSUIHIDAN,
    SKILL_UPPERCUT,
    SKILL_WRAZOR,
    SKILL_WSPIKE,
    SKILL_ZANZOKEN,
    SKLEARN_CANT,
    SKLEARN_CLASS,
    SKLEARN_CROSSCLASS,
    act_to,
    aff_flag,
    find_flag,
    sensei_style,
    skill_flag,
    skill_kind,
    trade_flag,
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
    char_get_race,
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
    char_aff_flagged,
    char_can_grand_master,
    char_can_see,
    char_get_class,
    char_get_class_ranks,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_get_skills_base,
    char_get_skills_mod,
    char_get_skills_perf,
    char_is_android,
    char_is_andsix,
    char_is_animal,
    char_is_arlian,
    char_is_assassin,
    char_is_bardock,
    char_is_bio,
    char_is_blackguard,
    char_is_dabura,
    char_is_demon,
    char_is_dragon_disciple,
    char_is_duelist,
    char_is_dwarven_defender,
    char_is_eldritch_knight,
    char_is_evil,
    char_is_frieza,
    char_is_ginyu,
    char_is_good,
    char_is_halfbreed,
    char_is_hierophant,
    char_is_horizon_walker,
    char_is_hoshijin,
    char_is_human,
    char_is_icer,
    char_is_jinto,
    char_is_kabito,
    char_is_kai,
    char_is_kanassan,
    char_is_konatsu,
    char_is_krane,
    char_is_kurzak,
    char_is_loremaster,
    char_is_majin,
    char_is_mutant,
    char_is_mystic_theurge,
    char_is_nail,
    char_is_namek,
    char_is_neutral,
    char_is_npc,
    char_is_ogre,
    char_is_piccolo,
    char_is_roshi,
    char_is_saiba,
    char_is_saiyan,
    char_is_serpent,
    char_is_shadowdancer,
    char_is_tapion,
    char_is_thaumaturgist,
    char_is_truffle,
    char_is_tsuna,
    char_is_yardratian,
    char_set_skills_base,
    mob_index_of,
    mob_proto_of,
    send_to_char,
)
from dbat.flag_set import flag_from_index
from dbat.net.accounts import save_account
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data, flag_set, guild_data, guild_vnum, zone_data
from dbat.systems.class_ import highest_skill_value, level_exp
from dbat.systems.feats import feat_is_available
from dbat.systems.local_limits import gain_exp, gain_level
from dbat.systems.races import race_rpp_cost
from dbat.systems.search import get_char_vis, search_target
from dbat.systems.shop import npc_message
from dbat.systems.spec_procs import guild
from dbat.systems.spell_parser import find_skill_num, skill_type
from dbat.util.args import skip_spaces, take_arg
from dbat.util.cfloat import float32
from dbat.util.cint import cdiv, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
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
        return int(race_rpp_cost(char_get_race(ch)))
    if 91 <= level <= 95:
        return 3
    if 96 <= level <= 98:
        return 4
    if level == 99:
        return 5
    return 0


# The skills each counted once as a set: punches and kicks, and ki attacks
_BODY_SET = (SKILL_PUNCH, SKILL_KICK, SKILL_ELBOW, SKILL_KNEE)
_KI_SET = (SKILL_KIBALL, SKILL_KIBLAST, SKILL_BEAM, SKILL_SHOGEKIHA, SKILL_RENZO)


def slot_count(ch: char_data) -> int:
    """How many skill slots ch's skills take: the basic attacks one for each set, and a race's own skills none."""
    free_for = {
        SKILL_TELEPATHY: char_is_kanassan(ch) or char_is_kai(ch),
        SKILL_ABSORB: char_is_bio(ch) or char_is_android(ch),
        SKILL_TAILWHIP: char_is_icer(ch),
        SKILL_SEISHOU: char_is_arlian(ch),
        SKILL_REGENERATE: char_is_majin(ch) or char_is_namek(ch) or char_is_bio(ch),
    }
    known = {i for i in range(SKILL_TABLE_SIZE) if char_get_skill(ch, i) > 0}
    skills = -1 + sum(1 for i in known if i not in _BODY_SET and i not in _KI_SET and not free_for.get(i, False))
    if all(s in known for s in _BODY_SET):
        skills += 1
    if all(s in known for s in _KI_SET):
        skills += 1
    return skills


def _calculate_skill_cost(g: GameWorld, ch: char_data, skill: int) -> int:
    """The practice sessions a step in the skill costs: by its tier and how well it is known."""
    flags = g.spell_info[skill].flags
    base = char_get_skills_base(ch, skill)
    if flags.test(skill_flag.tier2):
        cost = 8
    elif flags.test(skill_flag.tier3):
        cost = 15
    elif flags.test(skill_flag.tier4):
        cost = 200 if base == 0 else 25
    elif flags.test(skill_flag.tier5):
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

    if char_get_forgeting(ch) != 0:
        cost += 6
    if skill == SKILL_RUNIC:
        cost += 6
    if skill == SKILL_EXTRACT:
        cost += 3
    hoshijin_skills = (
        SKILL_PUNCH,
        SKILL_KICK,
        SKILL_KNEE,
        SKILL_ELBOW,
        SKILL_UPPERCUT,
        SKILL_ROUNDHOUSE,
        SKILL_SLAM,
        SKILL_HEELDROP,
        SKILL_DAGGER,
        SKILL_SWORD,
        SKILL_CLUB,
        SKILL_GUN,
        SKILL_SPEAR,
        SKILL_BRAWL,
    )
    if char_is_hoshijin(ch) and skill in hoshijin_skills:
        cost += 5
    if skill == SKILL_INSTANTT:
        cost = 2000 if base == 0 else 50
    if skill == SKILL_MYSTICMUSIC:
        cost = int(cost * 1.5)
    return cost


def handle_ingest_learn(g: GameWorld, ch: char_data, vict: char_data) -> None:
    """A majin ingesting vict: ch's skills that vict knows too improve, and some of vict's ki skills are learned."""
    send_to_char(g, ch, "@YAll your current skills improve somewhat!@n\r\n")
    for i in range(SKILL_TABLE_SIZE):
        if char_get_skills_base(ch, i) > 0 and char_get_skills_base(vict, i) > 0 and i != 141:
            send_to_char(g, ch, "@YYou gained a lot of new knowledge about @y{}@Y!@n\r\n", g.spell_info[i].name)
            if char_get_skills_base(ch, i) + 10 < 100:
                char_set_skills_base(ch, i, char_get_skills_base(ch, i) + 10)
            elif 0 < char_get_skills_base(ch, i) < 100:
                char_set_skills_base(ch, i, char_get_skills_base(ch, i) + 1)
            else:
                char_set_skills_base(ch, i, 100)
        if (
            (481 <= i <= 489 or i in (517, 535))
            and char_get_skills_base(ch, i) <= 0
            and char_get_skills_base(vict, i) > 0
        ):
            char_set_skills_base(ch, i, char_get_skills_base(ch, i) + rand_number(g, 10, 25))
            send_to_char(g, ch, "@YYou learned @y{}@Y from ingesting your target!@n\r\n", g.spell_info[i].name)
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
    skill = find_skill_num(g, arg, flag_set(skill_kind, [skill_kind.skill]))
    if skill < 0 or skill >= SKILL_TABLE_SIZE:
        send_to_char(g, ch, "@MThat is not a valid skill!@n\r\n")
        return
    if char_get_skills_base(ch, skill) < 101:
        send_to_char(g, ch, "You are not a Grand Master in that skill!\r\n")
        send_to_char(g, ch, "@wSyntax: teach (skill) (target)@n\r\n")
        return
    if not arg2:
        send_to_char(g, ch, "@wWho are you wanting to teach @C{}@w to?@n\r\n", g.spell_info[skill].name)
        send_to_char(g, ch, "@wSyntax: teach (skill) (target)@n\r\n")
        return
    vict = get_char_vis(g, ch, search_target(arg2), find_flag.char_room)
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
    name = g.spell_info[skill].name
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


def print_skills_by_type(g: GameWorld, ch: char_data, sktype: flag_set[skill_kind], argument: str) -> str:
    """The skills (or languages) of that kind ch knows, those named by part, or known at least so well."""
    buf = ""
    count = 0
    arg, _ = take_arg(argument)
    for i in range(SKILL_TABLE_SIZE):
        t = g.spell_info[i].skilltype
        if t != sktype:
            continue
        known = char_get_skill(ch, i)
        if arg:
            if (parse_int(arg) <= 0 and until_nul(arg) not in g.spell_info[i].name) or parse_int(arg) > char_get_skill(
                ch, i
            ):
                known = 0
        if known == 0:
            continue
        if t.test(skill_kind.lang):
            buf += str_format(
                "{:<20}  ({})\r\n", g.spell_info[i].name, "known" if char_get_skills_base(ch, i) else "unknown"
            )
        elif t.test(skill_kind.skill):
            mod = char_get_skills_mod(ch, i)
            buf2 = str_format(" (base {:d} + bonus {:d})", char_get_skills_base(ch, i), mod) if mod else ""
            count += 1
            canknow = highest_skill_value(char_get_level(ch), char_get_skill(ch, i))
            perf = char_get_skills_perf(ch, i)
            buf += str_format(
                "@y(@Y{:>2d}@y) @W{:<30}  @y(@Y{:>2d}@y) @C{:>3d}@D/@c{:>3d}   {}@n{}{}\r\n",
                count,
                g.spell_info[i].name,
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
    buf2 += print_skills_by_type(g, ch, flag_set(skill_kind, [skill_kind.skill]), arg)
    buf2 += str_format("\r\n@DSkill Slots@W: @M{:d}@W/@m{:d}", slot_count(ch), char_get_skill_slots(ch))
    send_to_char(g, ch, buf2)


def _trade_flagged(guild: guild_data, flag: trade_flag) -> bool:
    return guild.with_who.test(flag)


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
        (char_is_good(ch) and _trade_flagged(guild, trade_flag.nogood))
        or (char_is_evil(ch) and _trade_flagged(guild, trade_flag.noevil))
        or (char_is_neutral(ch) and _trade_flagged(guild, trade_flag.noneutral))
    ):
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_TRAINER_DISLIKE_ALIGN))
        return False
    if char_is_npc(ch):
        return False

    noes = (
        (char_is_roshi, trade_flag.nowizard), (char_is_piccolo, trade_flag.nocleric), (char_is_krane, trade_flag.norogue),
        (char_is_nail, trade_flag.nofighter), (char_is_ginyu, trade_flag.nopaladin), (char_is_frieza, trade_flag.nosorcerer),
        (char_is_tapion, trade_flag.nodruid), (char_is_andsix, trade_flag.nobard), (char_is_dabura, trade_flag.noranger),
        (char_is_bardock, trade_flag.nomonk), (char_is_kabito, trade_flag.nobarbarian), (char_is_jinto, trade_flag.noarcane_archer),
        (char_is_tsuna, trade_flag.noarcane_trickster), (char_is_kurzak, trade_flag.noarchmage),
        (char_is_assassin, trade_flag.noassassin), (char_is_blackguard, trade_flag.noblackguard),
        (char_is_dragon_disciple, trade_flag.nodragon_disciple), (char_is_duelist, trade_flag.noduelist),
        (char_is_dwarven_defender, trade_flag.nodwarven_defender), (char_is_eldritch_knight, trade_flag.noeldritch_knight),
        (char_is_hierophant, trade_flag.nohierophant), (char_is_horizon_walker, trade_flag.nohorizon_walker),
        (char_is_loremaster, trade_flag.noloremaster), (char_is_mystic_theurge, trade_flag.nomystic_theurge),
        (char_is_shadowdancer, trade_flag.noshadowdancer), (char_is_thaumaturgist, trade_flag.nothaumaturgist),
    )  # fmt: skip
    onlies = (
        (char_is_roshi, trade_flag.onlywizard), (char_is_piccolo, trade_flag.onlycleric), (char_is_krane, trade_flag.onlyrogue),
        (char_is_bardock, trade_flag.onlymonk), (char_is_ginyu, trade_flag.onlypaladin), (char_is_nail, trade_flag.onlyfighter),
        (char_is_frieza, trade_flag.onlysorcerer), (char_is_tapion, trade_flag.onlydruid), (char_is_andsix, trade_flag.onlybard),
        (char_is_dabura, trade_flag.onlyranger), (char_is_kabito, trade_flag.onlybarbarian),
        (char_is_jinto, trade_flag.onlyarcane_archer), (char_is_tsuna, trade_flag.onlyarcane_trickster),
        (char_is_kurzak, trade_flag.onlyarchmage), (char_is_assassin, trade_flag.onlyassassin),
        (char_is_blackguard, trade_flag.onlyblackguard), (char_is_dragon_disciple, trade_flag.onlydragon_disciple),
        (char_is_duelist, trade_flag.onlyduelist), (char_is_dwarven_defender, trade_flag.onlydwarven_defender),
        (char_is_eldritch_knight, trade_flag.onlyeldritch_knight), (char_is_hierophant, trade_flag.onlyhierophant),
        (char_is_horizon_walker, trade_flag.onlyhorizon_walker), (char_is_loremaster, trade_flag.onlyloremaster),
        (char_is_mystic_theurge, trade_flag.onlymystic_theurge), (char_is_shadowdancer, trade_flag.onlyshadowdancer),
        (char_is_thaumaturgist, trade_flag.onlythaumaturgist),
    )  # fmt: skip
    if any(is_(ch) and _trade_flagged(guild, flag) for is_, flag in noes) or any(
        not is_(ch) and _trade_flagged(guild, flag) for is_, flag in onlies
    ):
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_TRAINER_DISLIKE_CLASS))
        return False
    races = (
        (char_is_human, trade_flag.nohuman), (char_is_saiyan, trade_flag.nosaiyan), (char_is_icer, trade_flag.noicer),
        (char_is_konatsu, trade_flag.nokonatsu), (char_is_namek, trade_flag.nonamek), (char_is_mutant, trade_flag.nomutant),
        (char_is_kanassan, trade_flag.nokanassan), (char_is_android, trade_flag.noandroid), (char_is_bio, trade_flag.nobio),
        (char_is_demon, trade_flag.nodemon), (char_is_majin, trade_flag.nomajin), (char_is_kai, trade_flag.nokai),
        (char_is_truffle, trade_flag.notruffle), (char_is_hoshijin, trade_flag.nogoblin), (char_is_animal, trade_flag.noanimal),
        (char_is_saiba, trade_flag.noorc), (char_is_serpent, trade_flag.nosnake), (char_is_ogre, trade_flag.notroll),
        (char_is_halfbreed, trade_flag.nohalfbreed), (char_is_yardratian, trade_flag.nominotaur), (char_is_arlian, trade_flag.nokobold),
    )  # fmt: skip
    if any(is_(ch) and _trade_flagged(guild, flag) for is_, flag in races):
        _tell(g, keeper, str_format("{} {}", char_get_name(ch), MSG_TRAINER_DISLIKE_RACE))
        return False
    return True


def _is_guild_ok(g: GameWorld, keeper: char_data, ch: char_data, guild: guild_data) -> bool:
    return _is_guild_open(g, keeper, guild, True) and _is_guild_ok_char(g, keeper, ch, guild)


def _does_guild_know(g: GameWorld, guild: guild_data, i: int) -> bool:
    return 0 <= i < SKILL_TABLE_SIZE and guild.skills[i]


def _does_guild_know_feat(g: GameWorld, guild: guild_data, i: int) -> bool:
    return 0 <= i < NUM_FEATS_DEFINED and guild.feats[i]


def _what_does_guild_know(g: GameWorld, guild: guild_data, ch: char_data) -> None:
    points = char_get_practice_points(g, ch)
    buf2 = str_format("You have {:d} practice session{} remaining.\r\n", points, "" if points == 1 else "s")
    buf2 += "You can practice these skills:     @CKnown@D/@cPrac. Max    @GPS Cost@n\r\n@w-------------------------------------------------------------@n\r\n"

    count = 0
    for i in range(SKILL_TABLE_SIZE):  # not spell_sort_info[]
        if _does_guild_know(g, guild, i) and skill_type(g, i) == flag_set(skill_kind, [skill_kind.skill]):
            k = 0
            for j in range(NUM_CLASSES):
                if char_get_class_ranks(ch, j) > 0 and g.spell_info[i].can_learn_skill[j] > SKLEARN_CANT:
                    k = g.spell_info[i].can_learn_skill[j]
            canknow = highest_skill_value(char_get_level(ch), k)
            count += 1
            cost = _calculate_skill_cost(g, ch, i)
            buf2 += str_format(
                "@y(@Y{:>2d}@y) @W{:<30} @y(@Y{:>2d}@y) @C{:d}@D/@c{:>3d}        @g{:d}{}@n\r\n",
                count,
                g.spell_info[i].name,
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
        buf2 += "\r\nand the following languages:\r\n"
        for i in range(SKILL_TABLE_SIZE):
            if _does_guild_know(g, guild, i) and skill_type(g, i).test(skill_kind.lang):
                canknow = 0
                for j in range(NUM_CLASSES):
                    canknow = max(canknow, g.spell_info[i].can_learn_skill[j])
                canknow = highest_skill_value(char_get_level(ch), canknow)
                if char_get_skills_base(ch, i) < canknow:
                    buf2 += str_format(
                        "{:<20} {}\r\n", g.spell_info[i].name, "known" if char_get_skills_base(ch, i) else "unknown"
                    )

    send_to_char(g, ch, buf2)


# The skills a sensei needs trained before a tier 4 skill: the test, the skills (at 40), and what's said
_TIER4_NEEDS: tuple[tuple[Callable[[char_data], bool], tuple[int, ...], str], ...] = (
    (char_is_roshi, (SKILL_KAMEHAMEHA, SKILL_KIENZAN), "Kamehameha and Kienzan"),
    (char_is_tsuna, (SKILL_WRAZOR, SKILL_WSPIKE), "Water Razor and Water Spikes"),
    (char_is_piccolo, (SKILL_MASENKO, SKILL_SBC), "Masenko and Special Beam Cannon"),
    (char_is_frieza, (SKILL_DEATHBEAM, SKILL_KIENZAN), "Deathbeam and Kienzan"),
    (char_is_ginyu, (SKILL_CRUSHER, SKILL_ERASER), "Crusher Ball and Eraser Cannon"),
    (char_is_bardock, (SKILL_GALIKGUN, SKILL_FINALFLASH), "Galik Gun and Final Flash"),
    (char_is_tapion, (SKILL_TSLASH, SKILL_DDSLASH), "Twin Slash and Darkness Dragon Slash"),
    (char_is_nail, (SKILL_MASENKO, SKILL_KOUSENGAN), "Masenko and Kousengan"),
    (char_is_android, (SKILL_DUALBEAM, SKILL_HELLFLASH), "Dual Beam and Hell Flash"),
    (char_is_jinto, (SKILL_BREAKER,), "Star Breaker"),
)


def _prereq_pass(g: GameWorld, ch: char_data, snum: int) -> bool:
    """Whether ch has trained what the skill needs first, saying what if not."""

    def below(*skills_at: tuple[int, int]) -> bool:
        return any(char_get_skills_base(ch, s) < at for s, at in skills_at)

    def refuse(text: str) -> bool:
        send_to_char(g, ch, text)
        return False

    flags = g.spell_info[snum].flags
    if snum in (SKILL_KOUSENGAN, SKILL_TSUIHIDAN, SKILL_RENZO, SKILL_SHOGEKIHA):
        if below((SKILL_KIBALL, 40), (SKILL_KIBLAST, 40), (SKILL_BEAM, 40)):
            return refuse(
                "You can not train that skill until you at least have trained Kiball, Kiblast, and Beam to Skill LVL 40."
            )
    elif snum == SKILL_INSTANTT:
        if below((SKILL_FOCUS, 90), (SKILL_CONCENTRATION, 90), (SKILL_ZANZOKEN, 90)):
            return refuse(
                "You can not train instant transmission until you have Focus, Concentration, and Zanzoken up to Skill LVL 90."
            )
    elif snum == SKILL_SLAM:
        if below((SKILL_UPPERCUT, 50)):
            return refuse("You can not train that skill until you at least have trained uppercut to Skill LVL 50.")
    elif snum == SKILL_UPPERCUT:
        if below((SKILL_ELBOW, 40)):
            return refuse("You can not train that skill until you at least have trained elbow to Skill LVL 40.")
    elif snum == SKILL_HEELDROP:
        if below((SKILL_ROUNDHOUSE, 50)):
            return refuse("You can not train that skill until you at least have trained roundhouse to Skill LVL 50.")
    elif snum == SKILL_ROUNDHOUSE:
        if below((SKILL_KNEE, 40)):
            return refuse("You can not train that skill until you at least have trained knee to Skill LVL 40.")
    elif snum in (SKILL_KIBALL, SKILL_KIBLAST, SKILL_BEAM):
        if below((SKILL_FOCUS, 30)):
            return refuse("You can not train that skill until you at least have trained focus to Skill LVL 30.")
    elif flags.test(skill_flag.tier2) or flags.test(skill_flag.tier3):
        if snum not in (530, 531) and below((SKILL_TSUIHIDAN, 40), (SKILL_RENZO, 40), (SKILL_SHOGEKIHA, 40)):
            return refuse(
                "You can not train that skill until you at least have trained Tsuihidan, Renzokou Energy Dan, and Shogekiha to Skill LVL 40."
            )
    elif flags.test(skill_flag.tier4):
        for is_, skills, names in _TIER4_NEEDS:
            if is_(ch) and below(*((s, 40) for s in skills)):
                return refuse(
                    str_format(
                        "You can not train that skill until you at least have trained {} to Skill LVL 40.", names
                    )
                )
    elif flags.test(skill_flag.tier5):
        if below((SKILL_FOCUS, 60), (SKILL_CONCENTRATION, 80)):
            return refuse(
                "You can not train that skill until you at least have trained focus to Skill LVL 60 and concentration to Skill LVL 80."
            )
    return True


def _handle_forget(g: GameWorld, keeper: char_data, guild: guild_data, ch: char_data, argument: str) -> None:
    text = skip_spaces(argument)
    if not text:
        send_to_char(g, ch, "What skill do you want to start to forget?\r\n")
        return
    skill_num = find_skill_num(g, text, flag_set(skill_kind, [skill_kind.skill]))
    if skill_num < 0 or skill_num >= SKILL_TABLE_SIZE:
        send_to_char(g, ch, "@MThat is not a valid skill!@n\r\n")
        return
    if char_get_skills_base(ch, skill_num) > 30:
        send_to_char(g, ch, "@MYou can not forget that skill, you know too much about it.@n\r\n")
        return
    if skill_num == SKILL_MIMIC and char_get_mimic(ch) > 0:
        send_to_char(g, ch, "@MYou can not forget mimic while you are using it!\r\n")
    elif skill_num == SKILL_FOCUS:
        send_to_char(g, ch, "@MYou can not forget such a fundamental skill!@n\r\n")
    elif char_get_skills_base(ch, skill_num) <= 0:
        send_to_char(g, ch, "@MYou can not forget a skill you don't know!@n\r\n")
    elif char_get_forgeting(ch) == skill_num:
        send_to_char(g, ch, "@MYou stop forgetting {}@n\r\n", g.spell_info[skill_num].name)
        char_set_forgetcount(ch, 0)
        char_set_forgeting(ch, 0)
    elif char_get_forgeting(ch) != 0:
        send_to_char(
            g,
            ch,
            "@MYou stop forgetting {}, and start trying to forget {}.@n\r\n",
            g.spell_info[char_get_forgeting(ch)].name,
            g.spell_info[skill_num].name,
        )
        char_set_forgetcount(ch, 0)
        char_set_forgeting(ch, skill_num)
    else:
        send_to_char(g, ch, "@MYou start trying to forget {}.@n\r\n", g.spell_info[skill_num].name)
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
    skill_num = find_skill_num(g, text, flag_set(skill_kind, [skill_kind.skill]))
    if skill_num < 0 or skill_num >= SKILL_TABLE_SIZE:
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
        send_to_char(
            g, ch, "@YYou have ascended to Grand Master in the skill, @C{}@Y.\r\n", g.spell_info[skill_num].name
        )
    else:
        send_to_char(
            g, ch, "@YYou have ranked up in your Grand Mastery of the skill, @C{}@Y.\r\n", g.spell_info[skill_num].name
        )
    char_set_skills_base(ch, skill_num, base + 1)
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) - 1000)


# The most of sense some senseis can practice: the test and the limit
_SENSE_LIMITS: tuple[tuple[Callable[[char_data], bool], int], ...] = (
    (char_is_tapion, 75), (char_is_dabura, 75), (char_is_jinto, 75), (char_is_tsuna, 75),
    (char_is_frieza, 50), (char_is_andsix, 50), (char_is_kurzak, 50), (char_is_ginyu, 50), (char_is_bardock, 50),
)  # fmt: skip


def _forgetting_along(g: GameWorld, ch: char_data) -> None:
    """A step more forgotten of what ch is trying to forget, and it gone at the fifth."""
    char_set_forgetcount(ch, char_get_forgetcount(ch) + 1)
    if char_get_forgetcount(ch) >= 5:
        char_set_skills_base(ch, char_get_forgeting(ch), 0)
        send_to_char(
            g,
            ch,
            "@MYou have finally forgotten what little you knew of {}@n\r\n",
            g.spell_info[char_get_forgeting(ch)].name,
        )
        char_set_forgeting(ch, 0)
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
    if char_aff_flagged(ch, aff_flag.shocked):
        send_to_char(g, ch, "You can not practice while your mind is shocked!\r\n")
        return
    skill_num = find_skill_num(g, text, flag_set(skill_kind, [skill_kind.skill]))
    if skill_num < 0 or skill_num >= SKILL_TABLE_SIZE:
        send_to_char(g, ch, "@MThat is not a valid skill!@n\r\n")
        return
    if until_nul(text) in sensei_style[char_get_class(ch)]:
        skill_num = 539
    if skill_num == char_get_forgeting(ch):
        send_to_char(g, ch, "You can't practice that! You are trying to forget it!@n\r\n")
        return

    # Does the GM know the skill the player wants to learn?
    if not _does_guild_know(g, guild, skill_num):
        _tell(g, keeper, npc_message(guild.no_such_skill, char_get_name(ch)))
        return
    # Can the player learn the skill if the GM knows it?
    if not g.spell_info[skill_num].skilltype.test(skill_kind.skill):
        _tell(g, keeper, npc_message(guild.no_such_skill, char_get_name(ch)))
        return
    learntype = 0
    for i in range(NUM_CLASSES):
        learntype = max(learntype, g.spell_info[skill_num].can_learn_skill[i])
    if learntype == SKLEARN_CANT:
        _tell(g, keeper, npc_message(guild.no_such_skill, char_get_name(ch)))
        return
    if learntype not in (SKLEARN_CROSSCLASS, SKLEARN_CLASS):
        mud_log("Unknown SKLEARN type for skill {:d} in practice", skill_num)
        send_to_char(g, ch, "You can't learn that.\r\n")
        return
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
        and skill_num in (SKILL_PARRY, SKILL_ZANZOKEN, SKILL_DODGE, SKILL_BARRIER, SKILL_BLOCK, SKILL_TSKIN)
    ):
        send_to_char(g, ch, "You cannot increase that skill again because it would deny you the pain you enjoy.\r\n")
        return
    if skill_num == SKILL_SENSE and any(base >= most and is_(ch) for is_, most in _SENSE_LIMITS):
        send_to_char(g, ch, "You cannot practice that anymore.\r\n")
        return
    if base >= 100:
        send_to_char(g, ch, "You know everything about that skill.\r\n")
        return
    if base == 0:
        if slot_count(ch) >= char_get_skill_slots(ch):
            send_to_char(g, ch, "You already know the maximum number of skills you can for the time being!\r\n")
            return
        if skill_num != 539:
            send_to_char(g, ch, "You practice and master the basics!\r\n")
        else:
            send_to_char(g, ch, "You practice the basics of {}\r\n", sensei_style[char_get_class(ch)])
        char_set_skills_base(ch, skill_num, base + rand_number(g, 10, 25))
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) - pointcost)
        if char_get_forgeting(ch) != 0 and char_get_skills_base(ch, char_get_forgeting(ch)) < 30:
            _forgetting_along(g, ch)
        elif char_get_skills_base(ch, char_get_forgeting(ch)) < 30:
            char_set_forgeting(ch, 0)
        return
    if skill_num != 539:
        send_to_char(g, ch, "You practice for a while and manage to advance your technique. ({:d})\r\n", base + 1)
    else:
        send_to_char(g, ch, "You practice the basics of {}. ({:d})\r\n", sensei_style[char_get_class(ch)], base + 1)
    char_set_skills_base(ch, skill_num, base + 1)
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) - pointcost)
    if char_get_skills_base(ch, skill_num) >= 100:
        send_to_char(g, ch, "You learned a lot by mastering that skill.\r\n")
        if char_is_konatsu(ch) and skill_num == SKILL_PARRY:
            char_set_skills_base(ch, skill_num, char_get_skills_base(ch, skill_num) + 5)
        gain_exp(g, ch, cdiv(level_exp(ch, char_get_level(ch) + 1), 20))
    if char_get_forgeting(ch) != 0:
        _forgetting_along(g, ch)


def _handle_gain(g: GameWorld, keeper: char_data, guild: guild_data, ch: char_data, argument: str) -> None:
    whichclass = char_get_class(ch)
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
    from dbat.systems.shop import trade_letters

    buf = ""
    for gindex in range(NUM_TRADER_NAMES):
        flag = nn(flag_from_index(trade_flag, gindex))
        if detailed:
            if not _trade_flagged(guild, flag):
                buf += str_format(", {}", trade_letters[gindex])
        else:
            buf += "_" if _trade_flagged(guild, flag) else trade_letters[gindex][:1]
    return buf


def _list_all_guilds(g: GameWorld, ch: char_data) -> None:
    buf = "Virtual   G.Master\tCharge   Members\r\n----------------------------------------------------------------------\r\n"
    for gm_nr in g.guilds.all():
        buf1 = "<NONE>" if gm_nr.gm is None else str_format("{:>6d}", raw_or_none(nn(mob_index_of(g, gm_nr.gm)).vnum))
        buf += str_format(
            "{:>6d}\t{}\t\t{:>5.2f}\t{}\r\n",
            raw_or_none(gm_nr.vnum),
            buf1,
            float32(gm_nr.charge),
            _guild_customer_string(g, gm_nr, False),
        )
    send_to_char(g, ch, buf)


def _list_detailed_guild(g: GameWorld, ch: char_data, gm_nr: guild_data) -> None:
    master = mob_index_of(g, gm_nr.gm)
    buf1 = (
        str_format("{:>6d}   ", raw_or_none(master.vnum)) if master is not None else "<NONE>"
    )  # a guild with no master, which this once dereferenced
    buf = str_format(" Guild Master: {}\r\n", buf1)
    buf += str_format(
        " Hours: {:>4d} to {:>4d},  Surcharge: {:>5.2f}\r\n", gm_nr.open, gm_nr.close, float32(gm_nr.charge)
    )
    buf += str_format(" Min Level will train: {:d}\r\n", gm_nr.minlvl)
    buf += str_format(" Whom will train: {}\r\n", _guild_customer_string(g, gm_nr, True))
    # now for the REAL reason why someone would want to see a Guild :)
    buf += " The GM can teach the following:\r\n"
    buf += "".join(
        str_format(" {} \r\n", g.spell_info[i].name) for i in range(SKILL_TABLE_SIZE) if _does_guild_know(g, gm_nr, i)
    )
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
