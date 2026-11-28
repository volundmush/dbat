/*
 * Runs each attack with chosen skill levels, perfections, defences and targets, so that their later branches
 * (block, dodge, miss, zanzoken, a hit on each part, an object as the target) are reached, for tools/cmdcompare.py
 * to compare two builds by. Each case forks from one booted game and has its own seed, with the clock stopped.
 *
 * test_techniques [--transcript FILE] [--full] [--shard K/N] [command]
 *   with no transcript, only checks that no case fails the world audit or a sanitizer;
 *   --full writes the players' saved files out whole, where otherwise each is a hash;
 *   --shard runs every Nth attack from the Kth (the scenes count after the attacks).
 */
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <string>
#include <sys/wait.h>
#include <unistd.h>

#include "dbat/act.informative.hpp"
#include "dbat/affect.hpp"
#include "dbat/consts/affflags.hpp"
#include "dbat/consts/attacks.hpp"
#include "dbat/consts/fightprefs.hpp"
#include "dbat/consts/materials.hpp"
#include "dbat/consts/mobflags.hpp"
#include "dbat/consts/playerflags.hpp"
#include "dbat/consts/prefflags.hpp"
#include "dbat/consts/bonus.hpp"
#include "dbat/consts/itemdata.hpp"
#include "dbat/consts/roomflags.hpp"
#include "dbat/consts/sectortypes.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/relocate.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/consts/races.hpp"
#include "dbat/consts/senseis.hpp"
#include "dbat/consts/skills.hpp"
#include "dbat/db.hpp"
#include "dbat/fight.hpp"
#include "dbat/handler.hpp"
#include "dbat/iterate.hpp"
#include "dbat/act.attack.hpp"
#include "dbat/act.offensive.hpp"
#include "dbat/random.hpp"
#include "dbat/utils.hpp"
#include "dbat/world_audit.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/game_world.hpp"
#include "harness.hpp"
#include "scene_kit.hpp"
#include "scene_lang.hpp"

constexpr time_t TRANSCRIPT_TIME = 1800000000;
constexpr int CASE_SECONDS       = 10;

/* The grid, from tests/scenes/techniques.grid (PYTHON_PORT.md §8.1), which the Python port's harness reads too: the
   attacks, the attackers, the targets, charges, skill levels and defences, how many perfections and seeds, and the
   situations */
namespace {
struct attacks_entry {
  std::string command;
  int skill;                        /* 0 for none */
  const scene_lang::function *beast; /* only mobs make it, when they fight, by do_COMMAND: a critter makes it in the attacker's place */
  bool area;                        /* it catches everyone, and takes no target: just the charge */
};
struct attackers_entry {
  std::string name;
  int race, sensei;
  bool armed; /* wields the fixture's sword, for the slashes */
};
/* Situations the grid never sets up, each tried with every attack, attacker and perfection */
struct situation {
  std::string name;
  std::string target; /* "" for none */
  bool fighting;      /* fighting the dummy when it starts */
  std::function<void(GameWorld *, char_data *, char_data *, std::span<const scene_lang::value>)> setup; /* given the attack's skill */
};
} // namespace
static std::vector<attacks_entry> attacks;
static std::vector<attackers_entry> attackers;
static std::vector<std::string> targets, charges;
static std::vector<int> skill_levels, defences;
static std::vector<situation> situations;
static int PERFECTIONS = 0, SEEDS = 0, SITUATION_SEEDS = 0, SCENE_SEEDS = 0;

static void load_grid()
{
  for (scene_lang::entry &e : scene_lang::load_entries(DBAT_TEST_SCENES "/techniques.grid", {"skill"})) {
    if (e.kind == "attack") {
      e.only_flags({"area", "beast"});
      const scene_lang::function *beast = nullptr;
      if (e.flags.contains("beast") && !(beast = scene_lang::scenes_registry().find_function("do_" + e.string_arg(0))))
        scene_lang::fail(e.where + ": no do_" + e.string_arg(0) + " is bound");
      attacks.push_back({e.string_arg(0), static_cast<int>(e.int_arg(1)), beast, e.flags.contains("area")});
    } else if (e.kind == "attacker") {
      e.only_flags({"armed"});
      attackers.push_back({e.string_arg(0), static_cast<int>(e.int_arg(1)), static_cast<int>(e.int_arg(2)), e.flags.contains("armed")});
    } else if (e.kind == "situation") {
      e.only_flags({"fighting"});
      situations.push_back({e.string_arg(0), e.string_arg(1), e.flags.contains("fighting"), e.setup});
    } else {
      e.only_flags({});
      if (e.kind == "target")
        targets.push_back(e.string_arg(0));
      else if (e.kind == "charge")
        charges.push_back(e.string_arg(0));
      else if (e.kind == "skill_level")
        skill_levels.push_back(static_cast<int>(e.int_arg(0)));
      else if (e.kind == "defence")
        defences.push_back(static_cast<int>(e.int_arg(0)));
      else if (e.kind == "perfections")
        PERFECTIONS = static_cast<int>(e.int_arg(0));
      else if (e.kind == "seeds")
        SEEDS = static_cast<int>(e.int_arg(0));
      else if (e.kind == "situation_seeds")
        SITUATION_SEEDS = static_cast<int>(e.int_arg(0));
      else if (e.kind == "scene_seeds")
        SCENE_SEEDS = static_cast<int>(e.int_arg(0));
      else
        scene_lang::fail(e.where + ": techniques.grid has no " + e.kind);
    }
  }
}

/* All the scenes, in order. Built on first use: the scene files' lists are built when the program starts, in an
   order between files that isn't known, so they mustn't be copied before main(). */
static const std::vector<scene> &all_scenes()
{
  static const std::vector<scene> all_of_them = [] {
    std::vector<scene> all;
    /* the parts in order: those converted to data (PYTHON_PORT.md §8.1) from tests/scenes/PART.scenes, the rest from
       their scenes_PART.cpp */
    for (const auto &[part, list] : std::initializer_list<std::pair<const char *, std::span<const scene>>>{
             {"offense", {}}, {"dispatchers", {}}, {"informative", {}},
             {"items_wizard", {}}, {"other", {}}, {"misc", {}},
             {"wizard", {}}, {"items", {}}, {"comm", {}}, {"movement", {}},
             {"social", {}}}) {
      if (!list.empty()) {
        all.insert(all.end(), list.begin(), list.end());
        continue;
      }
      std::vector<scene> loaded = scene_lang::load_scenes(std::string(DBAT_TEST_SCENES "/") + part + ".scenes");
      all.insert(all.end(), loaded.begin(), loaded.end());
    }
    return all;
  }();
  return all_of_them;
}

static FILE *transcript = nullptr;
static bool full_saves  = false;
static int failures     = 0;
static int cases        = 0;

static unsigned long seed_for(const std::string &what)
{
  unsigned long h = 14695981039346656037UL;

  for (char c : what)
    h = (h ^ (unsigned char)c) * 1099511628211UL;
  return h % 2147483646UL + 1; /* the generator needs 1 .. 2^31-2 */
}

static void audit_problem(void *, const char *problem)
{
  file_print(stdout, "AUDIT: {}\n", problem);
}

/* sit is a situation, or null for the grid's plain setup */
static void play(GameWorld *g, struct char_data *att, struct char_data *victim, int a, int level, int perf, int defence,
                 const char *target, const char *charge, const struct situation *sit, unsigned long seed)
{
  std::string name        = "dummy";
  struct char_data *dummy = get_char_room_vis(g, att, name, nullptr);

  struct char_data *beast = nullptr;
  if (attacks[a].beast) { /* with no descriptor, it sees nothing and saves nothing: the rooms' record has it */
    beast = att = read_mobile(g, mob_vnum{310});
    char_to_room(g, att, ARENA);
  }
  auto chars = std::to_array<char_data *>({beast ? victim : att, victim});
  size_t n_chars            = beast ? 1 : 2;

  circle_srandom(g, seed);
  if (attacks[a].skill) {
    char_set_skills_base(att, attacks[a].skill, (int8_t)level);
    char_set_skills_perf(att, attacks[a].skill, (int8_t)perf);
  }
  char_set_skills_base(victim, SKILL_BLOCK, (int8_t)defence);
  char_set_skills_base(victim, SKILL_DODGE, (int8_t)defence);
  char_set_skills_base(victim, SKILL_PARRY, (int8_t)defence);
  restoreVitals(att, false);
  restoreVitals(victim, false);
  char_set_charge(att, getMaxKI(g, att));
  if (attacks[a].command == "bite") { /* only mutants with the venom genome bite */
    char_set_race(att, RACE_MUTANT);
    char_set_genome(att, 1, 7);
  }
  if (sit)
    sit->setup(g, att, victim, std::array<scene_lang::value, 1>{scene_lang::value(static_cast<long long>(attacks[a].skill))});
  if ((sit ? sit->fighting : !*target) && dummy) {
    set_fighting(g, att, dummy);
    set_fighting(g, dummy, att);
  }
  if (attacks[a].area)
    target = "";
  if (beast && !strcmp(target, "namek")) /* a mob knows players by name */
    target = "victim";
  std::string line = str_format("{} {} {}", attacks[a].command, target, charge);
  if (beast)
    attacks[a].beast->call(g, std::array<scene_lang::value, 4>{scene_lang::to_value(att), scene_lang::value(str_format("{} {}", target, charge)),
                                                           scene_lang::value(0LL), scene_lang::value(0LL)});
  else
    th_type(g, att, line.c_str());
  th_pulses(g, 1);
  if (world_audit(g, audit_problem, nullptr))
    th_exit(3);
  if (transcript)
    th_write_case_record(g, chars.data(), n_chars, full_saves);
  fflush(stdout);
}

/* Runs play() in a child, with its output to a file, and records what it said under what */
template <class Play> static void fork_case(const std::string &what, Play play)
{
  std::array<char, 64> report;
  int status;
  pid_t pid;

  snprintf(report.data(), sizeof(report), "case-%ld.txt", (long)getpid());
  cases++;
  fflush(nullptr);
  if ((pid = fork()) < 0) {
    perror("fork");
    exit(2);
  }
  if (pid == 0) {
    int fd = open(report.data(), O_WRONLY | O_CREAT | O_TRUNC, 0644);

    dup2(fd, STDOUT_FILENO);
    dup2(fd, STDERR_FILENO);
    alarm(CASE_SECONDS);
    play(seed_for(what));
    th_exit(0);
  }
  waitpid(pid, &status, 0);
  int outcome = WIFEXITED(status) ? WEXITSTATUS(status) : -WTERMSIG(status);
  if (transcript) {
    file_print(transcript, "######## {} | {:d}\n{}", what, outcome, th_file_text(report.data()));
    fflush(transcript);
  }
  if (outcome) {
    failures++;
    file_print(stdout, "FAIL ({:d}): {}\n{}", outcome, what, th_file_text(report.data()));
  }
}

static void run_case(GameWorld *g, struct char_data *att, struct char_data *victim, int a, int level, int perf,
                     int defence, const char *target, const char *charge, const struct situation *sit, int seed)
{
  std::string what = str_format("{} {} {} by {} at skill {:d} perfection {:d} against defence {:d}{}{}, seed {:d}",
                                attacks[a].command, target, charge, char_get_name(att), level, perf, defence,
                                sit ? ", " : "", sit ? sit->name : std::string(), seed);

  fork_case(what, [&](unsigned long s) { play(g, att, victim, a, level, perf, defence, target, charge, sit, s); });
}

static void play_scene(GameWorld *g, struct char_data *att, struct char_data *victim, const struct scene &sc,
                       unsigned long seed)
{
  std::string name          = "dummy";
  struct char_data *dummy   = get_char_room_vis(g, att, name, nullptr);
  auto chars = std::to_array<char_data *>({att, victim, cast.helper});

  if (sc.by_mob) { /* with no descriptor, it sees nothing and saves nothing: the rooms' record has it */
    att = read_mobile(g, mob_vnum{310});
    char_to_room(g, att, ARENA);
    chars[0] = victim; /* and the player it stands in for stays out of it */
    chars[1] = cast.helper;
  }
  circle_srandom(g, seed);
  char_set_skills_base(victim, SKILL_BLOCK, 0);
  char_set_skills_base(victim, SKILL_DODGE, 0);
  char_set_skills_base(victim, SKILL_PARRY, 0);
  restoreVitals(att, false);
  restoreVitals(victim, false);
  char_set_charge(att, getMaxKI(g, att));
  sc.setup(g, att, victim);
  if (sc.fighting && dummy) {
    set_fighting(g, att, dummy);
    set_fighting(g, dummy, att);
  }
  if (sc.by_mob)
    do_attack(g, att, sc.line, 0, 0);
  else
    th_type(g, att, sc.line.c_str());
  th_pulses(g, 1);
  if (world_audit(g, audit_problem, nullptr))
    th_exit(3);
  if (transcript)
    th_write_case_record(g, chars.data(), sc.by_mob ? 2 : 3, full_saves);
  fflush(stdout);
}

static void run_scene(GameWorld *g, struct char_data *att, struct char_data *victim, const struct scene &sc, int seed)
{
  std::string what = str_format("{} by {}, {}, seed {:d}", sc.line, char_get_name(att), sc.name, seed);

  fork_case(what, [&](unsigned long s) { play_scene(g, att, victim, sc, s); });
}

static void place(GameWorld *g, struct char_data *ch, room_vnum vnum)
{
  char_from_room(g, ch);
  char_to_room(g, ch, vnum);
}

int main(int argc, char **argv)
{
  int shard = 0, shards = 1, arg = 1;

  while (arg < argc && !strncmp(argv[arg], "--", 2)) {
    if (!strcmp(argv[arg], "--transcript")) {
      if (arg + 1 >= argc || !(transcript = fopen(argv[arg + 1], "w"))) {
        perror("--transcript");
        return 2;
      }
      arg += 2;
    } else if (!strcmp(argv[arg], "--full")) {
      full_saves = true;
      arg++;
    } else if (!strcmp(argv[arg], "--shard")) {
      if (arg + 1 >= argc || sscanf(argv[arg + 1], "%d/%d", &shard, &shards) != 2 || shards < 1 || shard < 0 ||
          shard >= shards)
        return 2;
      arg += 2;
    } else
      return 2;
  }
  const char *only = argc > arg ? argv[arg] : nullptr;
  /* COMMAND may be a list, by commas: "instant,leave" runs both, in the shard's order */
  auto chosen = [only](std::string_view command) {
    std::string_view rest = only;
    while (!rest.empty()) {
      size_t comma = rest.find(',');
      if (rest.substr(0, comma) == command)
        return true;
      if (comma == std::string_view::npos)
        break;
      rest.remove_prefix(comma + 1);
    }
    return false;
  };
  load_grid();

  GameWorld *g                 = th_boot_at(TRANSCRIPT_TIME);
  struct char_data *victim     = th_player_as(g, "Victim", ADMLVL_NONE, RACE_NAMEK, CLASS_PICCOLO);
  const size_t n_attackers = attackers.size();
  std::vector<char_data *> att(n_attackers);

  char_set_class_level(victim, 20); /* past the newbie shield */
  place(g, victim, ARENA);
  for (size_t i = 0; i < n_attackers; i++) {
    att[i] = th_player_as(g, attackers[i].name.c_str(), ADMLVL_NONE, attackers[i].race, attackers[i].sensei);
    char_set_class_level(att[i], 20);
    place(g, att[i], ARENA);
    if (attackers[i].armed)
      equip_char(g, att[i], read_object(g, obj_vnum{301}), WEAR_WIELD1);
    th_take_output(g, att[i]);
  }
  th_take_output(g, victim);
  cast.chest = read_object(g, obj_vnum{300}); /* to aim at */
  obj_to_room(g, cast.chest, ARENA);
  cast.android = th_player_as(g, "Andy", ADMLVL_NONE, RACE_ANDROID, CLASS_ANDSIX);
  char_set_class_level(cast.android, 20);
  place(g, cast.android, room_vnum{300});
  th_take_output(g, cast.android);

  for (int a = 0; a < (int)(attacks.size()); a++) {
    if (a % shards != shard || (only && !chosen(attacks[a].command)))
      continue;
    for (size_t who = 0; who < n_attackers; who++)
      for (int level : skill_levels)
        for (int perf = 0; perf < PERFECTIONS; perf++)
          for (int defence : defences)
            for (const std::string &target : targets)
              for (const std::string &charge : charges)
                for (int seed = 0; seed < SEEDS; seed++)
                  run_case(g, att[who], victim, a, level, perf, defence, target.c_str(), charge.c_str(), nullptr, seed);
    for (const struct situation &sit : situations)
      for (size_t who = 0; who < n_attackers; who++)
        for (int perf = 0; perf < PERFECTIONS; perf++)
          for (int seed = 0; seed < SITUATION_SEEDS; seed++) {
            cast.helper = att[(who + 1) % n_attackers];
            run_case(g, att[who], victim, a, 75, perf, 0, sit.target.c_str(), "", &sit, seed);
          }
  }
  const std::vector<scene> &scenes = all_scenes();
  const int n_attacks = static_cast<int>(attacks.size());
  for (int i = 0; i < (int)scenes.size(); i++) {
    std::string_view command = scenes[i].by_mob ? "attack" : std::string_view(scenes[i].line).substr(0, std::string_view(scenes[i].line).find(' '));
    if ((n_attacks + i) % shards != shard || (only && !chosen(command)))
      continue;
    for (size_t who = 0; who < n_attackers; who++)
      for (int seed = 0; seed < (scenes[i].seeds ? scenes[i].seeds : SCENE_SEEDS); seed++) {
        cast.helper = att[(who + 1) % n_attackers];
        run_scene(g, att[who], victim, scenes[i], seed);
      }
  }
  if (transcript)
    fclose(transcript);
  file_print(stdout, "{:d} cases, {:d} failed\n", cases, failures);
  fflush(stdout);
  th_shutdown(g);
  return failures != 0;
}
