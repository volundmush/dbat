/*
 * Journeys through the OLC editors, to compare two builds:
 *
 *   dbat_test_olc [--transcript FILE] [--shard K/N] [PREFIX]
 *
 * A journey is a builder, made fresh in the fixture world, typing lines: commands that open the editors, then what
 * each menu asks for. Lines starting with @ are the journey's own doings:
 *   @2 LINE    the second builder (made on first use, an implementor) types LINE
 *   @pulse N   runs N pulses of the game
 * Each journey runs in its own process, on its own copy of the world, from the same fresh boot, with its own seed and
 * the clock stopped. After every line the transcript has what the builder was sent and the state its connection is
 * in, and what a watcher sees: an implementor standing by, who sees the game's log at its fullest; at the end, every file the journey changed, in full, and who and what is in the fixture's rooms.
 */
#include <array>
#include <functional>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <filesystem>
#include <string>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

#include "dbat/comm.hpp"
#include "dbat/consts/admlevel.hpp"
#include "dbat/consts/constates.hpp"
#include "dbat/consts/itemdata.hpp"
#include "dbat/consts/prefflags.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/db.hpp"
#include "dbat/descriptor_utils.hpp"
#include "dbat/game_world.hpp"
#include "dbat/handler.hpp"
#include "dbat/iterate.hpp"
#include "dbat/relocate.hpp"
#include "dbat/players.hpp"
#include "dbat/random.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/utils.hpp"
#include "dbat/world_audit.hpp"
#include "harness.hpp"
#include "scene_lang.hpp"

namespace {
  constexpr time_t TRANSCRIPT_TIME = 1700000000; /* the clock, stopped */
  constexpr int CASE_SECONDS       = 120;
  constexpr size_t SHOWN_IN_FULL   = 65536; /* longer changed files are shown by their hash */

  FILE *transcript;
  int cases, failures;


  struct journey {
    std::string name;
    std::vector<std::string> lines;
    int admlevel   = ADMLVL_IMPL;
    std::function<void(GameWorld *g, struct char_data *ch)> setup = nullptr; /* after the builder is made */
  };

  void zone_3(GameWorld *g, struct char_data *ch) { char_set_olc_zone(g, ch, zone_vnum{3}); }
  void zone_4(GameWorld *g, struct char_data *ch) { char_set_olc_zone(g, ch, zone_vnum{4}); }

  /* Ten more players, Guesta to Guestj, to fill a house's guest list */
  void ten_players(GameWorld *g, struct char_data *)
  {
    for (char last = 'a'; last <= 'j'; last++) {
      int pos                  = create_entry(g, str_format("Guest{:c}", last).c_str());
      g->player_table[pos].id = 5000 + (last - 'a');
    }
  }

  /* With RPP and zenni to spend */
  void rich(GameWorld *g, struct char_data *ch)
  {
    char_set_rp(ch, 400);
    char_set_gold(ch, 100000);
  }

  /* A mortal holding the remodeling droid, in a room that can be remodeled, or not */
  void droid_only(GameWorld *g, struct char_data *ch) { obj_to_char(g, read_object(g, obj_vnum{19094}), ch); }
  void with_droid(GameWorld *g, struct char_data *ch)
  {
    droid_only(g, ch);
    room_set_flag(g, char_get_in_room(ch), room_flag::canremodel, true);
  }
  void remodelable(GameWorld *g, struct char_data *ch) { room_set_flag(g, char_get_in_room(ch), room_flag::canremodel, true); }

  /* The journeys, from tests/scenes/olc.grid (PYTHON_PORT.md §8.1), which the Python port's harness reads too */
  std::vector<journey> journeys()
  {
    scene_lang::registry &r = scene_lang::scenes_registry();
    r.set_scope("olc"); /* the setups the journeys call, found only from olc.grid */
    r.bind<zone_3>("zone_3");
    r.bind<zone_4>("zone_4");
    r.bind<ten_players>("ten_players");
    r.bind<rich>("rich");
    r.bind<droid_only>("droid_only");
    r.bind<with_droid>("with_droid");
    r.bind<remodelable>("remodelable");
    r.set_scope("");
    std::vector<journey> out;
    for (scene_lang::entry &e : scene_lang::load_entries(DBAT_TEST_SCENES "/olc.grid")) {
      e.only_flags({});
      if (e.kind == "journey") {
        journey j{e.string_arg(0), {}};
        if (auto it = e.options.find("level"); it != e.options.end())
          j.admlevel = static_cast<int>(scene_lang::as_integer<long long>(it->second));
        if (e.has_setup)
          j.setup = [setup = e.setup](GameWorld *g, struct char_data *ch) { setup(g, ch, nullptr, {}); };
        out.push_back(std::move(j));
      } else if (e.kind == "line" && !out.empty()) {
        out.back().lines.push_back(e.string_arg(0));
      } else {
        scene_lang::fail(e.where + ": olc.grid has no " + e.kind + " here");
      }
    }
    return out;
  }

  unsigned long seed_for(const std::string &what)
  {
    unsigned long h = 5381;
    for (char c : what)
      h = h * 33 + (unsigned char)c;
    return h;
  }

  /* A hash of a file's text, to show what was saved without the whole of it */
  unsigned long hash_of(const std::string &text)
  {
    unsigned long h = 14695981039346656037UL;
    for (char c : text)
      h = (h ^ (unsigned char)c) * 1099511628211UL;
    return h;
  }

  const auto MADE_BY_LOGIN = std::to_array<const char *const>({"plrfiles/", "intro/", "sense/", "user/", "test.log"});

  /* Every file under here that differs from the same file under original, or that it lacks, in name order; then
     every file the original has that is gone */
  void changed_files(const std::filesystem::path &original)
  {
    namespace fs = std::filesystem;
    std::vector<std::string> here, gone;
    for (const fs::directory_entry &e : fs::recursive_directory_iterator("."))
      if (e.is_regular_file())
        here.push_back(e.path().lexically_relative(".").string());
    for (const fs::directory_entry &e : fs::recursive_directory_iterator(original))
      if (e.is_regular_file() && !fs::exists(e.path().lexically_relative(original)))
        gone.push_back(e.path().lexically_relative(original).string());
    std::sort(here.begin(), here.end());
    std::sort(gone.begin(), gone.end());
    for (const std::string &name : here) {
      /* the report, and the files making the builders writes, the same in every journey */
      if (name.starts_with("case-") || std::ranges::any_of(MADE_BY_LOGIN, [&](const char *dir) { return name.starts_with(dir); }))
        continue;
      std::string text = th_file_text(name.c_str());
      fs::path before  = original / name;
      if (fs::exists(before) && th_file_text(before.c_str()) == text)
        continue;
      if (text.size() > SHOWN_IN_FULL)
        file_print(stdout, "== {} {}: {} bytes, hash {:x}\n", fs::exists(before) ? "changed" : "new", name, text.size(), hash_of(text));
      else
        file_print(stdout, "== {} {}: {} bytes\n{}\n== end\n", fs::exists(before) ? "changed" : "new", name, text.size(), text);
    }
    for (const std::string &name : gone)
      file_print(stdout, "== gone {}\n", name);
  }

  void audit_problem(void *, const char *problem) { file_print(stdout, "AUDIT: {}\n", problem); }

  bool still_connected(GameWorld *g, struct descriptor_data *d)
  {
    for (descriptor_data *other : each_desc(g))
      if (other == d)
        return true;
    return false;
  }

  /* What ch has been sent since last time, and the state its connection is in */
  void show_output(GameWorld *g, const char *who, struct char_data *ch)
  {
    struct descriptor_data *d = char_get_desc(ch);
    if (!d || !still_connected(g, d)) {
      file_print(stdout, "{}(no connection)\n", who);
      return;
    }
    if (*who && !*th_output(ch)) /* the others are shown only when they're sent something */
      return;
    file_print(stdout, "{}{}\n[state {:d}]\n", who, th_output(ch), desc_get_connected(d));
    th_take_output(g, ch);
  }

  /* A builder, who sees the whole of the game's log */
  struct char_data *builder(GameWorld *g, const char *name, int admlevel)
  {
    struct char_data *ch = th_player(g, name, admlevel);
    char_prf_set(g, ch, pref_flag::log1, true);
    char_prf_set(g, ch, pref_flag::log2, true);
    th_take_output(g, ch);
    return ch;
  }

  void play(GameWorld *g, const journey &j, unsigned long seed)
  {
    circle_srandom(g, seed);
    struct char_data *watcher = builder(g, "Watcher", ADMLVL_IMPL);
    struct char_data *ch      = builder(g, "Builder", j.admlevel);
    struct char_data *second  = nullptr;
    if (j.setup)
      j.setup(g, ch);
    th_take_output(g, ch);
    th_take_output(g, watcher);
    for (const std::string &text : j.lines) {
      const char *line = text.c_str();
      if (!strncmp(line, "@pulse ", 7)) {
        th_pulses(g, atoi(line + 7));
        file_print(stdout, "{}\n", line);
        show_output(g, "", ch);
        show_output(g, "w: ", watcher);
        continue;
      }
      if (!strncmp(line, "@2 ", 3)) {
        if (!second) {
          second = builder(g, "Second", ADMLVL_IMPL);
        }
        file_print(stdout, "2> {}\n", line + 3);
        th_type_at(g, char_get_desc(second), line + 3);
        show_output(g, "2: ", second);
        show_output(g, "", ch);
        show_output(g, "w: ", watcher);
        continue;
      }
      file_print(stdout, "> {}\n", line);
      th_type_at(g, char_get_desc(ch), line);
      show_output(g, "", ch);
      if (second)
        show_output(g, "2: ", second);
      show_output(g, "w: ", watcher);
    }
    file_print(stdout, "rng {:d}\n", g->rng_seed);
    if (world_audit(g, audit_problem, nullptr))
      th_exit(3);
  }

  void run(GameWorld *g, const journey &j)
  {
    std::array<char, 64> report;
    int status;
    snprintf(report.data(), sizeof(report), "case-%ld.txt", (long)getpid());
    cases++;
    fflush(nullptr);
    std::filesystem::path original = std::filesystem::current_path();
    std::string own = str_format("{}/dbat-olc-{:d}-{:d}", getenv("TMPDIR") ? getenv("TMPDIR") : "/tmp", getpid(), cases);
    pid_t pid = fork();
    if (pid < 0) {
      perror("fork");
      exit(2);
    }
    if (pid == 0) {
      /* each journey plays in its own copy of the world, so the files one saves aren't there for the next */
      std::string copy = str_format("mkdir -p '{}/data' && cp -r . '{}/data'", own, own);
      if (system(copy.c_str()) != 0 || chdir((own + "/data").c_str()) < 0)
        th_exit(2);
      int fd = open(report.data(), O_WRONLY | O_CREAT | O_TRUNC, 0644);
      dup2(fd, STDOUT_FILENO);
      dup2(fd, STDERR_FILENO);
      alarm(CASE_SECONDS);
      play(g, j, seed_for(j.name));
      fflush(nullptr);
      changed_files(original);
      th_exit(0);
    }
    waitpid(pid, &status, 0);
    std::string report_path = own + "/data/" + report.data();
    std::string text        = th_file_text(report_path.c_str());
    std::string cleanup     = str_format("rm -rf '{}'", own);
    if (system(cleanup.c_str()) != 0)
      perror("rm");
    int outcome = WIFEXITED(status) ? WEXITSTATUS(status) : -WTERMSIG(status);
    if (transcript) {
      file_print(transcript, "######## {} | {:d}\n{}", j.name, outcome, text);
      fflush(transcript);
    }
    if (outcome) {
      failures++;
      file_print(stdout, "FAIL ({:d}): {}\n{}", outcome, j.name, text);
    }
  }
} // namespace

/* Every context help entry gives its own number, so a journey asking for help shows which one the editor chose */
static void write_context_help()
{
  FILE *file = fopen("text/contexthelp", "w");
  if (!file) {
    perror("text/contexthelp");
    exit(2);
  }
  for (int context = 0; context < 200; context++) /* past the last; the game passes over those */
    fprintf(file, "#%d\nContext help %d.~\n", context, context);
  fclose(file);
}

int main(int argc, char **argv)
{
  int shard = 0, shards = 1, arg = 1;

  while (arg < argc && !strncmp(argv[arg], "--", 2)) {
    if (!strcmp(argv[arg], "--transcript") && arg + 1 < argc) {
      if (!(transcript = fopen(argv[arg + 1], "w"))) {
        perror("--transcript");
        return 2;
      }
      arg += 2;
    } else if (!strcmp(argv[arg], "--shard") && arg + 1 < argc && sscanf(argv[arg + 1], "%d/%d", &shard, &shards) == 2 && shards > 0 && shard >= 0 &&
               shard < shards) {
      arg += 2;
    } else {
      return 2;
    }
  }
  const char *only = argc > arg ? argv[arg] : nullptr;

  th_before_boot(write_context_help);
  GameWorld *g = th_boot_at(TRANSCRIPT_TIME);
  int i        = 0;
  for (const journey &j : journeys()) {
    if (i++ % shards != shard || (only && !j.name.starts_with(only)))
      continue;
    run(g, j);
  }
  if (transcript)
    fclose(transcript);
  file_print(stdout, "{:d} cases, {:d} failed\n", cases, failures);
  th_shutdown(g);
  return failures != 0;
}
