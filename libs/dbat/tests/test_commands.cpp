/*
 * Runs every command, with awkward arguments, at several admin levels and in several states.
 * Each case forks from one booted game, so one crash can't hide another or spoil later cases.
 * test_commands [command]   runs one command only, and shows the sanitizer's whole report.
 */
#include <array>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <fcntl.h>
#include <sys/wait.h>
#include <string>
#include <unistd.h>

#include "dbat/comm.hpp"
#include "dbat/random.hpp"
#include "dbat/db.hpp"
#include "dbat/fight.hpp"
#include "dbat/handler.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/utils.hpp"
#include "dbat/world_audit.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/game_world.hpp"

#include "harness.hpp"

static const auto skipped = std::to_array<const char *const>({
    "copyover", /* replaces the process */
    "shutdown", /* ends the game on purpose */
});

/*
 * Commands with a failure nobody has fixed yet. They still run and still get reported, but don't
 * fail the test, so a new failure stands out. Remove a command from here when it's fixed.
 */
static const auto known_failures = std::to_array<const char *const>({
    "", /* none at the moment */
});

static const auto arguments = std::to_array<const char *const>({
    "",
    "xyzzy",
    "dummy",
    "victim",
    "chest",
    "sword",
    "self",
    "all",
    "-1",
    "0",
    "3",
    "300",
    "3034",
    "99999999999999999999",
    "dummy xyzzy -1",
    "victim 1 2 3",
    "sword chest",
    "%s%s%n$n$N@x",
    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
});

enum state { STANDING, SLEEPING, FIGHTING, DEAD, NUM_STATES };
static const std::array<const char *const, NUM_STATES> state_names = {{"standing", "sleeping", "fighting", "dead"}};

static constexpr auto levels = std::to_array<int>({ADMLVL_NONE, ADMLVL_GOD, ADMLVL_IMPL});

constexpr int CASE_SECONDS   = 10;
constexpr int MAX_SIGNATURES = 500;
constexpr int AUDIT_FAILED   = 3;

struct signature {
  std::array<char, 300> text = {{}};
  std::array<char, 300> example = {{}};
  int count{};
  bool known{};
};

/* --transcript: what each case did, to compare two builds (tools/cmdcompare.sh) */
constexpr time_t TRANSCRIPT_TIME = 1800000000;
static FILE *transcript          = nullptr;
static bool full_saves           = false; /* --full: saved files as they are, rather than a hash of each */
static unsigned long case_seed   = 0;
static std::array<char_data *, 8> transcript_chars;
static size_t num_transcript_chars = 0;

static std::array<signature, MAX_SIGNATURES> signatures;
static int num_signatures = 0;
static int cases          = 0;
static bool verbose       = false;

static bool is_known_failure(const char *command)
{
  for (size_t i = 0; i < known_failures.size(); i++)
    if (!strcmp(command, known_failures[i]))
      return true;
  return false;
}

static void record(const char *text, const char *example, bool known)
{
  for (int i = 0; i < num_signatures; i++)
    if (!strcmp(signatures[i].text.data(), text)) {
      signatures[i].count++;
      return;
    }
  if (num_signatures == MAX_SIGNATURES)
    return;
  snprintf(signatures[num_signatures].text.data(), sizeof(signatures[num_signatures].text), "%s", text);
  snprintf(signatures[num_signatures].example.data(), sizeof(signatures[num_signatures].example), "%s", example);
  signatures[num_signatures].known = known;
  signatures[num_signatures++].count = 1;
}

/* The sanitizer's summary, followed by the first frame of the game's own code. */
static void describe_report(const char *report_path, char *out, size_t size)
{
  std::array<char, 1024> line;
  std::array<char, 200> summary = {};
  std::array<char, 120> frame = {};
  FILE *fl = fopen(report_path, "r");

  if (!fl) {
    snprintf(out, size, "no report");
    return;
  }
  while (fgets(line.data(), sizeof(line), fl)) {
    char *at;

    if (verbose)
      fputs(line.data(), stdout);
    line[strcspn(line.data(), "\n")] = '\0';
    if (!summary[0] && !strncmp(line.data(), "AUDIT: ", 7))
      snprintf(summary.data(), sizeof(summary), "%s", line.data());
    if (!summary[0] && (at = strstr(line.data(), "runtime error:")))
      snprintf(summary.data(), sizeof(summary), "%s", at);
    if ((at = strstr(line.data(), "SUMMARY: ")) && !summary[0])
      snprintf(summary.data(), sizeof(summary), "%s", at + 9);
    if (!frame[0] && (at = strstr(line.data(), "/libs/dbat/src/")) && strstr(line.data(), " in ")) {
      char *in = strstr(line.data(), " in ");
      char *end = strchr(in + 4, ' ');

      if (end)
        *end = '\0';
      snprintf(frame.data(), sizeof(frame), "%s", in + 4);
    }
  }
  fclose(fl);
  snprintf(out, size, "%s [%s]", summary[0] ? summary.data() : "exited with no sanitizer report", frame.data());
}

static void audit_problem(void *, const char *problem)
{
  file_print(stdout, "AUDIT: {}\n", problem);
}

static void play_case(GameWorld *g, struct char_data *ch, struct char_data *victim, enum state state, const char *line)
{
  std::string name        = "dummy";
  struct char_data *dummy = get_char_room_vis(g, ch, name, nullptr);

  switch (state) {
    case STANDING:
    case NUM_STATES:
      break;
    case SLEEPING:
      char_set_position(ch, POS_SLEEPING);
      break;
    case FIGHTING:
      if (dummy) {
        set_fighting(g, ch, dummy);
        set_fighting(g, dummy, ch);
      }
      break;
    case DEAD:
      char_set_position(ch, POS_DEAD);
      break;
  }
  (void)victim;
  th_type(g, ch, line);
  th_pulses(g, 3);
  if (world_audit(g, audit_problem, nullptr)) {
    th_exit(AUDIT_FAILED);
  }
}

/* The same seed for a case whatever else runs, so that a shard of the commands sees what the whole run does */
static unsigned long seed_for(const char *command, size_t player, int state, size_t argument)
{
  unsigned long h = 14695981039346656037UL;

  for (const char *c = command; *c; c++)
    h = (h ^ (unsigned char)*c) * 1099511628211UL;
  h = (h ^ (player * 31 + (size_t)state * 7 + argument)) * 1099511628211UL;
  return h % 2147483646UL + 1; /* the generator needs 1 .. 2^31-2 */
}

static void run_case(GameWorld *g, struct char_data *ch, struct char_data *victim, enum state state,
                     const char *command, const char *argument)
{
  std::array<char, 512> line;
  std::array<char, 512> example;
  std::array<char, 64> report;
  int status;
  pid_t pid;

  snprintf(line.data(), sizeof(line), "%s %s", command, argument);
  snprintf(example.data(), sizeof(example), "'%s' level %d %s", line.data(), char_get_admlevel(ch), state_names[state]);
  snprintf(report.data(), sizeof(report), "case-%ld.txt", (long)getpid());
  cases++;
  fflush(nullptr);

  pid = fork();
  if (pid < 0) {
    perror("fork");
    exit(2);
  }
  if (pid == 0) {
    int fd = open(report.data(), O_WRONLY | O_CREAT | O_TRUNC, 0644);

    dup2(fd, STDOUT_FILENO);
    dup2(fd, STDERR_FILENO);
    alarm(CASE_SECONDS);
    if (transcript)
      circle_srandom(g, case_seed);
    play_case(g, ch, victim, state, line.data());
    if (transcript)
      th_write_case_record(g, transcript_chars.data(), num_transcript_chars, full_saves);
    fflush(stdout);
    th_exit(0);
  }

  waitpid(pid, &status, 0);
  if (transcript) {
    file_print(transcript, "######## {} | {}\n{}", example.data(), WIFEXITED(status) ? WEXITSTATUS(status) : -WTERMSIG(status),
               th_file_text(report.data()));
    fflush(transcript);
  }
  if (WIFEXITED(status) && WEXITSTATUS(status) == 0)
    return;

  if (WIFSIGNALED(status) && WTERMSIG(status) == SIGALRM) {
    std::array<char, 64> text;

    snprintf(text.data(), sizeof(text), "hang: still running after %d seconds", CASE_SECONDS);
    record(text.data(), example.data(), is_known_failure(command));
  } else {
    std::array<char, 300> text;

    describe_report(report.data(), text.data(), sizeof(text));
    if (WIFSIGNALED(status) && strstr(text.data(), "no sanitizer report"))
      snprintf(text.data(), sizeof(text), "killed by signal %d", WTERMSIG(status));
    record(text.data(), example.data(), is_known_failure(command));
  }
}

static bool is_skipped(const char *command)
{
  for (size_t i = 0; i < skipped.size(); i++)
    if (!strcmp(command, skipped[i]))
      return true;
  return false;
}

static void place(GameWorld *g, struct char_data *ch, room_vnum vnum)
{
  char_from_room(g, ch);
  char_to_room(g, ch, vnum);
}

static int by_count(const void *a, const void *b)
{
  return ((const struct signature *)b)->count - ((const struct signature *)a)->count;
}

/*
 * test_commands [command]
 * test_commands --transcript FILE [--full] [--shard K/N] [command]
 *   writes what each case did to FILE, every case with its own seed and the clock stopped, to compare two builds;
 *   --full writes the players' saved files out whole, where otherwise each is a hash;
 *   --shard runs every Nth command from the Kth, to share the work between processes
 */
int main(int argc, char **argv)
{
  int shard = 0, shards = 1, arg = 1;

  while (arg < argc && !strncmp(argv[arg], "--", 2)) {
    if (!strcmp(argv[arg], "--transcript")) {
      if (arg + 1 >= argc || !(transcript = fopen(argv[arg + 1], "w"))) {
        perror(argv[arg + 1]);
        return 2;
      }
    } else if (!strcmp(argv[arg], "--full")) {
      full_saves = true;
      arg--;
    } else if (!strcmp(argv[arg], "--shard")) {
      if (arg + 1 >= argc || sscanf(argv[arg + 1], "%d/%d", &shard, &shards) != 2 || shards < 1 || shard < 0 || shard >= shards)
        return 2;
    } else
      return 2;
    arg += 2;
  }

  GameWorld *g             = transcript ? th_boot_at(TRANSCRIPT_TIME) : th_boot();
  struct char_data *victim = th_player(g, "Victim", ADMLVL_NONE);
  std::array<char_data *, levels.size()> players;
  const char *only         = argc > arg ? argv[arg] : nullptr;
  const size_t num_players = players.size();
  int new_failures = 0;

  verbose = only != nullptr;
  place(g, victim, room_vnum{301});
  for (size_t i = 0; i < num_players; i++) {
    std::array<char, 32> name;

    snprintf(name.data(), sizeof(name), "Tester%c", (char)('A' + i));
    players[i] = th_player(g, name.data(), levels[i]);
    place(g, players[i], room_vnum{301});
    obj_to_char(g, read_object(g, obj_vnum{301}), players[i]);
    obj_to_char(g, read_object(g, obj_vnum{302}), players[i]);
    obj_to_char(g, read_object(g, obj_vnum{300}), players[i]);
  }

  if (transcript) {
    transcript_chars[num_transcript_chars++] = victim;
    for (size_t i = 0; i < num_players; i++)
      transcript_chars[num_transcript_chars++] = players[i];
    for (size_t i = 0; i < num_transcript_chars; i++)
      th_take_output(g, transcript_chars[i]); /* what logging in sent them */
  }

  for (int c = 1; g->complete_cmd_info[c].command[0] != '\n'; c++) {
    const char *command = g->complete_cmd_info[c].command.data(); /* the table's names end at a '\0' */

    if (is_skipped(command) || !strcmp(command, "RESERVED") || (only && strcmp(only, command)) || c % shards != shard)
      continue;
    for (size_t p = 0; p < num_players; p++)
      for (int s = 0; s < NUM_STATES; s++)
        for (size_t a = 0; a < arguments.size(); a++) {
          case_seed = seed_for(command, p, s, a);
          run_case(g, players[p], victim, (enum state)s, command, arguments[a]);
        }
  }
  if (transcript)
    fclose(transcript);

  qsort(signatures.data(), num_signatures, sizeof(signatures[0]), by_count);
  for (int i = 0; i < num_signatures; i++) {
    file_print(stdout, "{:>5d} {} {}\n       e.g. {}\n", signatures[i].count, signatures[i].known ? "known" : "NEW  ",
               signatures[i].text, signatures[i].example);
    if (!signatures[i].known)
      new_failures++;
  }
  file_print(stdout, "{:d} cases, {:d} distinct failures, {:d} of them new\n", cases, num_signatures, new_failures);
  fflush(stdout);
  th_shutdown(g);
  return new_failures != 0;
}
