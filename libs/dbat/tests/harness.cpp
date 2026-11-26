#include <array>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <fcntl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>

#include "dbat/class.hpp"
#include "dbat/comm.hpp"
#include "dbat/config.hpp"
#include "dbat/db.hpp"
#include "dbat/descriptor.hpp"
#include "dbat/dg_event.hpp"
#include "dbat/dg_scripts.hpp"
#include "dbat/fileop.hpp"
#include "dbat/iterate.hpp"
#include "dbat/objsave.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/players.hpp"
#include "dbat/utils.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/game_world.hpp"
#include "dbat/descriptor_utils.hpp"

#include "harness.hpp"

#ifdef DBAT_COVERAGE
extern "C" void __gcov_dump(void);
#endif

constexpr room_vnum MAP_ROOM = room_vnum{300};

static std::array<char, PATH_MAX> temp_dir;
static const char *world_source = nullptr;

static void run(const char *format, const char *a, const char *b)
{
  std::array<char, PATH_MAX * 2 + 64> cmd;

  snprintf(cmd.data(), sizeof(cmd), format, a, b);
  if (system(cmd.data()) != 0) {
    file_print(stderr, "harness: '{}' failed\n", cmd.data());
    exit(2);
  }
}

/* The real one is 240KB of real rooms, so write one that's all the same room. */
static void write_surface_map(void)
{
  FILE *fl = fopen("surface.map", "w");

  if (!fl) {
    perror("harness: surface.map");
    exit(2);
  }
  for (int row = 0; row <= MAP_ROWS; row++) {
    for (int col = 0; col <= MAP_COLS; col++)
      file_print(fl, "{:d} ", MAP_ROOM);
    fputc('\n', fl);
  }
  fclose(fl);
}

/* As init_game() does. */
static void read_surface_map(GameWorld *g)
{
  FILE *fl = fopen("surface.map", "r");
  int vnum;

  for (int row = 0; row <= MAP_ROWS; row++)
    for (int col = 0; col <= MAP_COLS; col++)
      set_vnum_or_none(g->mapnums[row][col], fl && fscanf(fl, "%d", &vnum) == 1 && room_of(g, room_vnum{vnum}) ? vnum : -1);
  if (fl)
    fclose(fl);
}

void th_use_world(const char *directory)
{
  world_source = directory;
}

static GameWorld *boot_here(time_t when, const char *log_mode);
static void (*before_boot)(void);

GameWorld *th_boot(void)
{
  return th_boot_at(0);
}

GameWorld *th_boot_at(time_t when)
{
  const char *tmp = getenv("TMPDIR");
  std::array<char, PATH_MAX + 8> data_dir;

  snprintf(temp_dir.data(), sizeof(temp_dir), "%s/dbat-test.XXXXXX", tmp ? tmp : "/tmp");
  if (!mkdtemp(temp_dir.data())) {
    perror("harness: mkdtemp");
    exit(2);
  }
  /* in a directory called data, because the game opens ../data/surface.map */
  snprintf(data_dir.data(), sizeof(data_dir), "%s/data", temp_dir.data());
  if (mkdir(data_dir.data(), 0755) < 0) {
    perror("harness: mkdir");
    exit(2);
  }
  if (world_source)
    /* these two are large, and the game doesn't read them */
    run("tar -C '%s' --exclude=./assets.sqlite3 --exclude=./state -cf - . | tar -C '%s' -xf -", world_source, data_dir.data());
  else
    run("cp -r '%s/.' '%s'", DBAT_TEST_FIXTURE, data_dir.data());
  if (chdir(data_dir.data()) < 0) {
    perror("harness: chdir");
    exit(2);
  }
  if (!world_source)
    write_surface_map();
  if (before_boot) {
    before_boot();
    before_boot = nullptr;
  }
  return boot_here(when, "w");
}

/* The world booted last and not yet shut down, for th_abandon() */
static GameWorld *current_world;

/* Boots from the current directory. */
static GameWorld *boot_here(time_t when, const char *log_mode)
{
  GameWorld *g;

  logfile = fopen("test.log", log_mode);
  if (!logfile) {
    perror("harness: test.log");
    exit(2);
  }

  g = game_world_create();
  current_world  = g;
  g->pinned_time = when;
  CONFIG_CONFFILE = CONFIG_FILE;
  load_config(g);
  g->no_rent_check = 1;
  event_init(g);
  boot_db(g);
  topLoad(g);
  read_surface_map(g);
  return g;
}

static void free_game(GameWorld *g)
{
  close_all_sockets(g);
  game_world_free_contents(g);
  game_world_destroy(g);
  if (g == current_world)
    current_world = nullptr;
  fclose(logfile);
  logfile = nullptr;
}

void th_shutdown(GameWorld *g)
{
  free_game(g);
  if (getenv("TH_KEEP")) { /* for looking at what a run left behind */
    file_print(stdout, "kept {}\n", temp_dir.data());
    return;
  }
  if (chdir("/") == 0)
    run("rm -rf '%s'%s", temp_dir.data(), "");
}

void th_before_boot(void (*hook)(void))
{
  before_boot = hook;
}

void th_abandon(void)
{
  /* Half booted, or stopped mid-pulse, its contents can't be taken apart safely; deleting the world frees its tables
   * and rooms, which were most of what each refused input used to leak. */
  if (current_world) {
    game_world_destroy(current_world);
    current_world = nullptr;
  }
  if (logfile) {
    fclose(logfile);
    logfile = nullptr;
  }
  if (chdir("/") == 0)
    run("rm -rf '%s'%s", temp_dir.data(), "");
}

void th_stop(GameWorld *g)
{
  free_game(g);
}

GameWorld *th_start_again(time_t when)
{
  return boot_here(when, "a");
}

struct char_data *th_player(GameWorld *g, const char *name, int admlevel)
{
  return th_player_as(g, name, admlevel, RACE_HUMAN, CLASS_ROSHI);
}

static struct descriptor_data *new_test_descriptor(GameWorld *g)
{
  struct descriptor_data *d;

  d = add_descriptor(g, open("/dev/null", O_RDWR), "test"); /* for the few messages that skip the output buffer */
  desc_set_connected(d, CON_PLAYING); /* as it was made: the caller puts the player in the game */
  th_account(d).user       = "Test";
  th_account(d).pass       = "Test";
  th_account(d).email      = "Test";
  th_empty_slots(d);
  th_account(d).customfile = 1;
  return d;
}

struct char_data *th_existing_player(GameWorld *g, const char *name)
{
  struct descriptor_data *d = new_test_descriptor(g);
  struct char_data *ch;

  ch = new char_data();
  clear_char(ch);
  char_make_player_specials(ch);
  char_set_desc(ch, d);
  d->character = ch;
  if (load_char(g, name, ch) < 0) {
    close_socket(g, d);
    return nullptr;
  }
  enter_player_game(g, d);
  desc_set_connected(d, CON_PLAYING);
  th_take_output(g, ch);
  return ch;
}

struct char_data *th_player_as(GameWorld *g, const char *name, int admlevel, int race, int sensei)
{
  struct descriptor_data *d = new_test_descriptor(g);
  struct char_data *ch;

  ch = new char_data();
  clear_char(ch);
  char_make_player_specials(ch);
  char_set_desc(ch, d);
  d->character = ch;
  char_set_pc_name(ch, name);
  char_set_race(ch, race);
  char_set_class(ch, sensei);
  char_set_pfilepos(ch, create_entry(g, char_get_pc_name(ch)));
  init_char(g, ch);
  char_set_time_birth(ch, game_now(g) - birth_age(g, ch)); /* what the first load would do anyway */
  save_char(g, ch);
  save_player_index(g);

  enter_player_game(g, d);
  desc_set_connected(d, CON_PLAYING);
  if (char_get_level(ch) == 0)
    do_start(g, ch);
  admin_set(g, ch, admlevel);
  th_take_output(g, ch);
  return ch;
}

struct descriptor_data *th_connect(GameWorld *g, int *peer)
{
  std::array<int, 2> ends;

  if (socketpair(AF_UNIX, SOCK_STREAM, 0, ends.data()) < 0) {
    perror("harness: socketpair");
    exit(2);
  }
  fcntl(ends[0], F_SETFL, O_NONBLOCK);
  fcntl(ends[1], F_SETFL, O_NONBLOCK);
  game_add_connection(g, ends[0], "127.0.0.1");
  *peer = ends[1];
  /* a new connection goes on the front, and a refused one is closed */
  if (g->descriptors.newest() && desc_socket(g->descriptors.newest()) == ends[0])
    return g->descriptors.newest();
  close(ends[1]);
  return nullptr;
}

bool th_send(GameWorld *g, struct descriptor_data *d, int peer, const char *bytes, size_t length)
{
  if (write(peer, bytes, length) < 0)
    return true; /* the client's buffer is full: as far as the game knows, nothing was sent */
  if (game_read_input(g, d) < 0) {
    close_socket(g, d);
    return false;
  }
  if (d->character)
    char_set_wait(d->character, 0);
  game_process_commands(g);
  return true;
}

void th_type(GameWorld *g, struct char_data *ch, const char *line)
{
  th_type_at(g, char_get_desc(ch), line);
}

void th_type_at(GameWorld *g, struct descriptor_data *d, const char *line)
{
  std::array<char, MAX_INPUT_LENGTH> limited;

  /* process_input() never lets a longer line through */
  snprintf(limited.data(), sizeof(limited), "%s", line);
  write_to_q(limited.data(), &d->input, false);
  if (d->character)
    char_set_wait(d->character, 0);
  game_process_commands(g);
}

std::string th_mask_script_context(std::string_view text)
{
  static constexpr std::string_view mark = " [trig #", masked = " [trig ...]";
  std::string out;

  for (size_t at = 0;;) {
    size_t found = text.find(mark, at);
    if (found == std::string_view::npos) {
      out += text.substr(at);
      return out;
    }
    size_t line_end = text.find('\n', found);
    if (line_end == std::string_view::npos)
      line_end = text.size();
    if (line_end > found && text[line_end - 1] == '\r')
      line_end--;
    /* a builder's copy is wrapped in "[ ... ]", which stays */
    size_t wrapper = text.substr(0, line_end).rfind(" ]");
    size_t end     = wrapper != std::string_view::npos && wrapper > found ? wrapper : line_end;
    out += text.substr(at, found - at);
    out += masked;
    at = end;
  }
}

void th_mask_script_context(struct descriptor_data *d)
{
  if (!desc_output(d).contains(" [trig #"))
    return;
  desc_rewrite_output(d, th_mask_script_context(desc_output(d))); /* never longer than what it masks */
}

const char *th_output(struct char_data *ch)
{
  th_mask_script_context(char_get_desc(ch));
  return desc_output(char_get_desc(ch)).data(); /* the buffer's own text, which ends in a NUL */
}

void th_take_output(GameWorld *g, struct char_data *ch)
{
  th_take_output_at(g, char_get_desc(ch));
}

void th_take_output_at(GameWorld *g, struct descriptor_data *d)
{
  desc_discard_output(g, d);
}

void th_exit(int status)
{
  fflush(nullptr);
#ifdef DBAT_FUZZ
  if (status) /* an audit that failed, which a fuzzer only sees as a crash */
    abort();
#endif
#ifdef DBAT_COVERAGE
  __gcov_dump();
#endif
  _exit(status);
}

void th_pulses(GameWorld *g, int n)
{
  while (n-- > 0) {
    game_process_commands(g);
    game_finish_descriptors(g);
    game_heartbeat(g, ++g->pulse);
  }
}

std::string th_file_text(const char *path)
{
  std::string text;
  std::array<char, 4096> chunk;
  size_t n;

  if (FILE *fl = fopen(path, "r")) {
    while ((n = fread(chunk.data(), 1, sizeof(chunk), fl)) > 0)
      text.append(chunk.data(), n);
    fclose(fl);
  }
  return text;
}

/* text, or unless full only a hash of it */
static std::string saved_text(const std::string &text, bool full)
{
  if (full)
    return text;
  unsigned long h = 14695981039346656037UL;
  for (char c : text)
    h = (h ^ (unsigned char)c) * 1099511628211UL;
  return str_format("{:d} bytes, hash {:x}\n", text.size(), h);
}

void th_write_case_record(GameWorld *g, struct char_data *const *chars, size_t num_chars, bool full)
{
  file_print(stdout, "rng {:d}\n", g->rng_seed);
  for (size_t i = 0; i < num_chars; i++) {
    struct char_data *ch = chars[i];

    file_print(stdout, "== {} sees:\n{}\n", char_get_name(ch), th_output(ch));
    Crash_crashsave(g, ch);
    save_char(g, ch);
    if (std::optional<std::string> path = player_path(PLR_FILE, char_get_name(ch)))
      file_print(stdout, "== {} saved: {}", char_get_name(ch), saved_text(th_file_text(path->c_str()), full));
    if (std::optional<std::string> path = player_path(NEW_OBJ_FILES, char_get_name(ch)))
      file_print(stdout, "== {} carries: {}", char_get_name(ch), saved_text(th_file_text(path->c_str()), full));
  }
  for (int n = 300; n < 400; n++) {
    const room_vnum v{n};
    if (!room_of(g, v))
      continue;
    std::string line;
    for (char_data *who : room_people(g, v))
      line += str_format(" {}({:d}/{:d}/{:d} pos {:d}{}{})", char_get_name(who), getCurPL(g, who), getCurKI(g, who),
                         getCurST(g, who), char_get_position(who), char_get_fighting(g, who) ? " fighting " : "",
                         char_get_fighting(g, who) ? char_get_name(char_get_fighting(g, who)) : "");
    for (obj_data *obj : room_contents(g, v))
      line += str_format(" #{:d}", printed_vnum(obj_get_vnum(g, obj)));
    if (!line.empty())
      file_print(stdout, "== room {:d}:{}\n", v, line);
  }
}
