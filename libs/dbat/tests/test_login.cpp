/*
 * Journeys through the login and chargen menus, each over a real connection (th_connect), to compare two builds:
 *
 *   dbat_test_login [--transcript FILE] [--shard K/N] [PREFIX]
 *
 * A journey is the lines a client types from connecting. Lines starting with @ are the client's own doings:
 *   @connect   connects again, as a new connection that the lines after it are typed at
 *   @leave     hangs up the current connection
 *   @pulse N   runs N pulses of the game
 * Each journey runs in its own process, from the same fresh boot, with its own seed and the clock stopped. After
 * every line the transcript has what the client was sent and the state its connection is in; at the end, the
 * account and player files the journey left, and who and what is in the fixture's rooms.
 */
#include <array>
#include <deque>
#include <functional>
#include <type_traits>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <string>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

#include "dbat/comm.hpp"
#include "dbat/config.hpp"
#include "dbat/consts/create.hpp"
#include "dbat/consts/constates.hpp"
#include "dbat/descriptor_utils.hpp"
#include "dbat/iterate.hpp"
#include "dbat/players.hpp"
#include "dbat/random.hpp"
#include "dbat/utils.hpp"
#include "dbat/ban.hpp"
#include "dbat/world_audit.hpp"
#include "dbat/game_world.hpp"
#include "harness.hpp"
#include "scene_lang.hpp"

namespace {
  constexpr time_t TRANSCRIPT_TIME = 1700000000; /* the clock, stopped */
  constexpr int CASE_SECONDS       = 120;

  FILE *transcript;
  int cases, failures;

  /* An answer to give whenever the connection is in this state, in turn */
  using answers = std::vector<std::pair<int, const char *>>;

  struct journey {
    const char *name;
    std::vector<const char *> lines;
    std::function<void(GameWorld *g)> setup = nullptr; /* before connecting */
    answers by_state = {};                 /* after the lines, answer by state until in the game */
    bool drive       = false;
    std::vector<const char *> after = {};  /* typed once in the game, as the lines are */
  };

  /* What a journey answers in a state it says nothing of; "1" for the rest (tests/scenes/login.grid) */
  answers DEFAULTS;

  /* An account already made, before connecting: Tester, with its password, these RPP and slots, and its first
     character if named */
  void account_file(int rpp, int slots, const char *first = "Empty")
  {
    system("mkdir -p user/P-T");
    FILE *fl = fopen("user/P-T/tester.usr", "w");
    if (!fl)
      return;
    fprintf(fl, "Tester\ntester<AT>example.com\nPa55word1\n%d\n%d\n%s\nEmpty\nEmpty\nEmpty\nEmpty\n1\n1\n0\n", slots, rpp, first);
    fclose(fl);
  }
  void rich_account(GameWorld *) { account_file(40, 3); }
  void full_account(GameWorld *) { account_file(40, 5); }
  void four_slot_account(GameWorld *) { account_file(5, 4); }
  /* The account's first slot holds Gonechar, whose player file is marked deleted (as one deleted with the fast wipe
     off leaves it) */
  void deleted_in_slot(GameWorld *g)
  {
    struct char_data *pc = new char_data();
    clear_char(pc);
    char_make_player_specials(pc);
    char_set_pc_name(pc, "Gonechar");
    char_set_race(pc, RACE_HUMAN);
    char_set_class(pc, CLASS_ROSHI);
    char_set_pfilepos(pc, create_entry(g, char_get_pc_name(pc)));
    init_char(g, pc);
    char_plr_set(pc, player_flag::deleted, true);
    save_char(g, pc);
    save_player_index(g);
    free_char(g, pc);
    account_file(40, 3, "Gonechar");
  }

  /* Base stats set by points (creation methods 2 and 3), with rerolling or not */
  void points_method_2(GameWorld *g)
  {
    CONFIG_CREATION_METHOD        = CEDIT_CREATION_METHOD_2;
    CONFIG_REROLL_PLAYER_CREATION = 1;
  }
  void points_method_2_no_reroll(GameWorld *g)
  {
    CONFIG_CREATION_METHOD        = CEDIT_CREATION_METHOD_2;
    CONFIG_REROLL_PLAYER_CREATION = 0;
  }
  void points_method_3(GameWorld *g) { CONFIG_CREATION_METHOD = CEDIT_CREATION_METHOD_3; }
  void reroll_method_1(GameWorld *g)
  {
    CONFIG_CREATION_METHOD        = CEDIT_CREATION_METHOD_1;
    CONFIG_REROLL_PLAYER_CREATION = 1;
  }

  /* For the network journeys: a game with room for one, and one that bans the clients' address */
  void one_player_game(GameWorld *g) { CONFIG_MAX_PLAYING = 1; }
  void banned_address(GameWorld *g)
  {
    auto *ban = new ban_list_element();
    /* a char array or a std::string, as cmdcompare builds this against trees with either */
    [](auto &site) {
      if constexpr (std::is_array_v<std::remove_reference_t<decltype(site)>>)
        strcpy(site, "127.0.0.1");
      else
        site = "127.0.0.1";
    }(ban->site);
    ban->type   = BAN_ALL;
    ban->next   = g->ban_list;
    g->ban_list = ban;
  }
  /* The journeys, from tests/scenes/login.grid (PYTHON_PORT.md §8.1), which the Python port's harness reads too. Their
     texts are kept here, as the journeys hold them as C strings. */
  std::vector<journey> JOURNEYS;
  std::deque<std::string> texts;

  const char *kept(std::string t) { return texts.emplace_back(std::move(t)).c_str(); }

  void load_journeys()
  {
    /* the setups the journeys call, found only from login.grid */
    scene_lang::registry &r = scene_lang::scenes_registry();
    r.set_scope("login");
    r.bind<rich_account>("rich_account");
    r.bind<full_account>("full_account");
    r.bind<four_slot_account>("four_slot_account");
    r.bind<deleted_in_slot>("deleted_in_slot");
    r.bind<points_method_2>("points_method_2");
    r.bind<points_method_2_no_reroll>("points_method_2_no_reroll");
    r.bind<points_method_3>("points_method_3");
    r.bind<reroll_method_1>("reroll_method_1");
    r.bind<one_player_game>("one_player_game");
    r.bind<banned_address>("banned_address");
    r.set_scope("");
    for (scene_lang::entry &e : scene_lang::load_entries(DBAT_TEST_SCENES "/login.grid")) {
      if (e.kind == "journey") {
        e.only_flags({"drive"});
        journey j{kept(e.string_arg(0)), {}};
        j.drive = e.flags.contains("drive");
        if (e.has_setup)
          j.setup = [setup = e.setup](GameWorld *g) { setup(g, nullptr, nullptr, {}); };
        JOURNEYS.push_back(std::move(j));
        continue;
      }
      e.only_flags({});
      if (e.kind == "default_answer") {
        DEFAULTS.emplace_back(static_cast<int>(e.int_arg(0)), kept(e.string_arg(1)));
        continue;
      }
      if (JOURNEYS.empty())
        scene_lang::fail(e.where + ": a " + e.kind + " before any journey");
      journey &j = JOURNEYS.back();
      if (e.kind == "line")
        j.lines.push_back(kept(e.string_arg(0)));
      else if (e.kind == "answer")
        j.by_state.emplace_back(static_cast<int>(e.int_arg(0)), kept(e.string_arg(1)));
      else if (e.kind == "after")
        j.after.push_back(kept(e.string_arg(0)));
      else
        scene_lang::fail(e.where + ": login.grid has no " + e.kind);
    }
  }

  unsigned long seed_for(const std::string &what)
  {
    unsigned long h = 5381;
    for (char c : what)
      h = h * 33 + (unsigned char)c;
    return h;
  }

  /* One client: the game's end of the connection and the client's */
  struct client {
    struct descriptor_data *d{};
    int peer = -1;
  };

  /* What the game has sent the client */
  std::string received(GameWorld *g, client &c)
  {
    std::string got;
    std::array<char, 32768> buffer;
    ssize_t length;
    if (!c.d || c.peer < 0)
      return got;
    if (!desc_output(c.d).empty() && game_send_output(g, c.d) < 0)
      return got;
    while ((length = read(c.peer, buffer.data(), sizeof(buffer))) > 0)
      got.append(buffer.data(), length);
    return got;
  }

  bool still_connected(GameWorld *g, const client &c)
  {
    for (descriptor_data *d : each_desc(g))
      if (d == c.d)
        return true;
    return false;
  }

  void connect(GameWorld *g, client &c)
  {
    c.d = th_connect(g, &c.peer);
    file_print(stdout, "@connect\n{}\n", received(g, c));
  }

  void leave(GameWorld *g, client &c)
  {
    if (c.peer >= 0)
      close(c.peer);
    c.peer = -1;
    th_pulses(g, 1); /* the game notices the hang-up */
    c.d = nullptr;
    file_print(stdout, "@leave\n");
  }

  /* A hash of a file's text, to show what was saved without the whole of it */
  unsigned long hash_of(const std::string &text)
  {
    unsigned long h = 14695981039346656037UL;
    for (char c : text)
      h = (h ^ (unsigned char)c) * 1099511628211UL;
    return h;
  }

  /* Every file under dir, with its length and hash, in name order */
  void list_files(const std::string &dir)
  {
    DIR *d = opendir(dir.c_str());
    if (!d)
      return;
    std::vector<std::string> names;
    while (struct dirent *e = readdir(d))
      if (e->d_name[0] != '.')
        names.push_back(e->d_name);
    closedir(d);
    std::sort(names.begin(), names.end());
    for (const std::string &name : names) {
      std::string path = dir + "/" + name;
      DIR *sub         = opendir(path.c_str());
      if (sub) {
        closedir(sub);
        list_files(path);
        continue;
      }
      std::string text = th_file_text(path.c_str());
      file_print(stdout, "== file {}: {} bytes, hash {:x}\n", path, text.size(), hash_of(text));
    }
  }

  void audit_problem(void *, const char *problem) { file_print(stdout, "AUDIT: {}\n", problem); }

  /* The next answer for this state: the journey's own in turn, then the defaults in turn, then "1" */
  const char *answer_for(const journey &j, int state, const std::vector<size_t> &used)
  {
    size_t n = used[state];
    for (const answers *list : std::initializer_list<const answers *>{&j.by_state, &DEFAULTS})
      for (const auto &[st, text] : *list)
        if (st == state && n-- == 0)
          return text;
    return "1";
  }

  void type(GameWorld *g, client &c, const char *line)
  {
    std::string typed = std::string(line) + "\r\n";
    bool open         = th_send(g, c.d, c.peer, typed.data(), typed.size());
    file_print(stdout, "> {}\n{}", line, open ? received(g, c) : std::string("(closed)\n"));
    if (open && still_connected(g, c))
      file_print(stdout, "\n[state {:d}]\n", desc_get_connected(c.d));
  }

  /* Answers by state, until in the game, gone, or the same answer has gone round too long */
  void drive(GameWorld *g, client &c, const journey &j)
  {
    std::vector<size_t> used(256);
    int last = -1, repeats = 0;
    for (int step = 0; step < 200 && c.d && still_connected(g, c); step++) {
      int state = desc_get_connected(c.d);
      if (state == CON_PLAYING)
        return;
      repeats = state == last ? repeats + 1 : 0;
      last    = state;
      if (repeats > 40) {
        file_print(stdout, "(stuck in state {:d})\n", state);
        return;
      }
      const char *line = answer_for(j, state, used);
      used[state]++;
      type(g, c, line);
    }
  }

  /* text with C's escapes (\\r \\n \\t \\b \\\\ \\xNN) made the bytes they stand for */
  std::string unescape(std::string_view text)
  {
    std::string out;
    for (size_t i = 0; i < text.size(); i++) {
      if (text[i] != '\\' || i + 1 == text.size()) {
        out += text[i];
        continue;
      }
      switch (char e = text[++i]) {
        case 'r': out += '\r'; break;
        case 'n': out += '\n'; break;
        case 't': out += '\t'; break;
        case 'b': out += '\b'; break;
        case 'x':
          out += (char)std::stoi(std::string(text.substr(i + 1, 2)), nullptr, 16);
          i += 2;
          break;
        default: out += e; break;
      }
    }
    return out;
  }

  /* A long text as its length, hash and last bytes */
  std::string summary(const std::string &text)
  {
    std::string tail = text.substr(text.size() > 120 ? text.size() - 120 : 0);
    return str_format("({:d} bytes, hash {:x}; ending: {})\n", text.size(), hash_of(text), tail);
  }

  /* Sends bytes exactly as they are, shown as label */
  void send_bytes(GameWorld *g, client &c, const char *label, const std::string &bytes, bool summarized)
  {
    bool open       = th_send(g, c.d, c.peer, bytes.data(), bytes.size());
    std::string got = open ? received(g, c) : std::string("(closed)\n");
    file_print(stdout, "> {}\n{}", label, summarized && open ? summary(got) : got);
    if (open && still_connected(g, c))
      file_print(stdout, "\n[state {:d}]\n", desc_get_connected(c.d));
  }

  /* The network journeys' own lines, or false for one that isn't */
  bool network_line(GameWorld *g, client &c, const char *line)
  {
    int n = 0, length = 0, skip = 0;
    if (!strncmp(line, "@raw ", 5)) {
      send_bytes(g, c, line, unescape(line + 5), false);
    } else if (!strncmp(line, "@fill ", 6) && sscanf(line + 6, "%d %n", &n, &skip) == 1) {
      send_bytes(g, c, line, std::string(n, line[6 + skip]), true);
    } else if (!strncmp(line, "@lines ", 7) && sscanf(line + 7, "%d %n", &n, &skip) == 1) {
      std::string all;
      while (n-- > 0)
        all += std::string(line + 7 + skip) + "\r\n";
      send_bytes(g, c, line, all, true);
    } else if (!strncmp(line, "@output ", 8) && sscanf(line + 8, "%d %d", &n, &length) == 2) {
      /* text for the client straight into its output, n pieces of length (each ending in a newline) */
      while (n-- > 0)
        write_to_output(g, c.d, std::string(length - 2, 'o') + "\r\n");
      file_print(stdout, "> {}\n{}", line, summary(received(g, c)));
    } else if (!strncmp(line, "@text ", 6) && sscanf(line + 6, "%d %n", &n, &skip) == 1) {
      /* one text of n copies of a piece, straight into the client's output */
      std::string piece = unescape(line + 6 + skip), text;
      while (n-- > 0)
        text += piece;
      write_to_output(g, c.d, text);
      std::string got = received(g, c);
      file_print(stdout, "> {}\n{}", line, got.size() > 400 ? summary(got) : got);
    } else if (!strncmp(line, "@colours ", 9)) {
      /* one text of n colour codes, which grows past the pending buffer when they are turned into ANSI */
      n = atoi(line + 9);
      std::string text;
      while (n-- > 0)
        text += "@R";
      write_to_output(g, c.d, text);
      file_print(stdout, "> {}\n{}", line, summary(received(g, c)));
    } else if (!strncmp(line, "@stall ", 7)) {
      /* sends n times without the client reading: the socket fills */
      for (n = atoi(line + 7); n > 0 && still_connected(g, c) && !desc_output(c.d).empty(); n--)
        game_send_output(g, c.d);
      file_print(stdout, "{}\n{} bytes still waiting\n", line, still_connected(g, c) ? desc_output(c.d).size() : 0);
    } else if (!strcmp(line, "@eof")) {
      /* the client closes its sending side: the game reads the end of the stream */
      shutdown(c.peer, SHUT_WR);
      bool open = game_read_input(g, c.d) >= 0;
      if (!open)
        close_socket(g, c.d);
      file_print(stdout, "> {}\n{}\n", line, open ? "(still open)" : "(closed)");
    } else if (!strcmp(line, "@drain")) {
      std::string got;
      for (int round = 0; round < 100 && still_connected(g, c) && !desc_output(c.d).empty(); round++)
        got += received(g, c);
      file_print(stdout, "> {}\n{}", line, summary(got));
    } else if (!strncmp(line, "@sndbuf ", 8)) {
      n = atoi(line + 8);
      setsockopt(desc_socket(c.d), SOL_SOCKET, SO_SNDBUF, &n, sizeof(n));
      setsockopt(c.peer, SOL_SOCKET, SO_RCVBUF, &n, sizeof(n));
      file_print(stdout, "{}\n", line);
    } else if (!strcmp(line, "@show")) {
      file_print(stdout, "> {}\n{}", line, received(g, c));
    } else
      return false;
    return true;
  }

  void play(GameWorld *g, const journey &j, unsigned long seed)
  {
    circle_srandom(g, seed);
    if (j.setup)
      j.setup(g);
    client c;
    connect(g, c);
    auto lines = [&](const std::vector<const char *> &list) {
    for (const char *line : list) {
      if (!strcmp(line, "@connect")) {
        connect(g, c);
        continue;
      }
      if (!strcmp(line, "@leave")) {
        leave(g, c);
        continue;
      }
      if (!strncmp(line, "@pulse ", 7)) {
        th_pulses(g, atoi(line + 7));
        file_print(stdout, "{}\n", line);
        continue;
      }
      if (!c.d || !still_connected(g, c)) {
        file_print(stdout, "> {}\n(closed)\n", line);
        continue;
      }
      if (!network_line(g, c, line))
        type(g, c, line);
    }
    };
    lines(j.lines);
    if (j.drive)
      drive(g, c, j);
    lines(j.after);
    file_print(stdout, "rng {:d}\n", g->rng_seed);
    list_files("user");
    list_files("plrfiles");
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
    std::string own = str_format("{}/dbat-login-{:d}-{:d}", getenv("TMPDIR") ? getenv("TMPDIR") : "/tmp", getpid(), cases);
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

int main(int argc, char **argv)
{
  load_journeys();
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

  GameWorld *g = th_boot_at(TRANSCRIPT_TIME);
  int i        = 0;
  for (const journey &j : JOURNEYS) {
    if (i++ % shards != shard || (only && strncmp(j.name, only, strlen(only))))
      continue;
    run(g, j);
  }
  if (transcript)
    fclose(transcript);
  file_print(stdout, "{:d} cases, {:d} failed\n", cases, failures);
  th_shutdown(g);
  return failures != 0;
}
