#pragma once

/* Runs a whole game inside a test: no sockets, no real data/ files. */
#include <ctime>
#include <optional>
#include <string>
#include <string_view>
#include <type_traits>
#include <vector>
#include <initializer_list>

#include "dbat/consts/types.hpp"

/* A vnum as the game prints it, -1 for none: for a getter that gives an int on one tree and an optional on another */
inline int printed_vnum(int v) { return v; }
template <typename V> int printed_vnum(const std::optional<V> &v) { return v ? vnum_raw(*v) : -1; }
/* Stores raw, -1 as none, into a field that is an int on one tree and an optional vnum on another */
template <typename F> void set_vnum_or_none(F &field, int raw)
{
  if constexpr (std::is_same_v<F, int>)
    field = raw;
  else
    field = vnum_or_none<typename F::value_type>(raw);
}
/* No room, as either tree has it: -1 while room_vnum is an int, an empty optional once it is a vnum<Tag>. A room
   field or getter compares equal to it when it holds none. */
inline const auto NO_ROOM = [] {
  if constexpr (std::is_same_v<room_vnum, int>)
    return -1;
  else
    return std::optional<room_vnum>{};
}();
/* The rooms numbered, as either tree's room_vnum */
inline std::vector<room_vnum> rooms_of(std::initializer_list<int> numbers)
{
  std::vector<room_vnum> rooms;
  for (int n : numbers)
    rooms.push_back(room_vnum{n});
  return rooms;
}

/* The test sources are built against older trees too (tools/cmdcompare.py), so they reach a connection's account
   through these, whichever way the tree keeps it: on the descriptor itself, or as its acct. */
template <class D>
auto &th_account(D *d)
{
  if constexpr (requires { d->acct; })
    return d->acct;
  else
    return *d;
}

template <class D>
void th_empty_slots(D *d)
{
  if constexpr (requires { d->acct.slots; })
    d->acct.slots.fill("Empty");
  else
    d->tmp1 = d->tmp2 = d->tmp3 = d->tmp4 = d->tmp5 = "Empty";
}

template <class D>
void th_save_account(GameWorld *g, D *d)
{
  if constexpr (requires { save_account(d); })
    save_account(d);
  else
    userWrite(g, d, 0, 0, 0, "index");
}

/* Copies the fixture world to a temp directory, enters it, and boots a game there. */
GameWorld *th_boot(void);

/* The same, with the game's clock pinned to when from the start, so that the boot repeats exactly. */
GameWorld *th_boot_at(time_t when);

/* Where th_boot() copies its world from, instead of the fixture. The directory is only ever read. */
void th_use_world(const char *directory);

/* Frees the game and removes the temp directory. */
void th_shutdown(GameWorld *g);

/* Called once by the next boot, after copying the world and before reading any of it. */
void th_before_boot(void (*hook)(void));

/* Gets rid of the temp directory after a game that can't be freed, as it never finished booting. */
void th_abandon(void);

/* Frees the game, leaving the temp directory, from which th_start_again() can boot another. */
void th_stop(GameWorld *g);
GameWorld *th_start_again(time_t when);

/* Logs a new player in, the way character creation and the menus do. */
struct char_data *th_player(GameWorld *g, const char *name, int admlevel);

/* The same, with a chosen race and sensei. */
struct char_data *th_player_as(GameWorld *g, const char *name, int admlevel, int race, int sensei);

/*
 * Connects the way a real client does, returning the connection and setting *peer to the client's end
 * of its socket. Everything on it goes through the game's real input and output code. Returns nullptr
 * if the game refuses the connection.
 */
struct descriptor_data *th_connect(GameWorld *g, int *peer);

/* Sends bytes down a real connection and runs them. Returns false if the game closed the connection. */
bool th_send(GameWorld *g, struct descriptor_data *d, int peer, const char *bytes, size_t length);

/* Logs in a copy of a player who has a save file, the way the menus do. Returns nullptr if they can't load. */
struct char_data *th_existing_player(GameWorld *g, const char *name);

/* Queues a line of input for ch and runs it, as if it had just been typed. */
void th_type(GameWorld *g, struct char_data *ch, const char *line);

/* The same, for whoever is at this connection, whatever state it's in. */
void th_type_at(GameWorld *g, struct descriptor_data *d, const char *line);

/* Everything sent to ch since the last call to th_take_output. */
/* A script error's context ("[trig #...]") as " [trig ...]": each engine writes it its own way, so comparisons
   between builds leave it out */
std::string th_mask_script_context(std::string_view text);
void th_mask_script_context(struct descriptor_data *d);
/* What ch has been sent since it was last taken, its script errors' context masked */
const char *th_output(struct char_data *ch);
void th_take_output(GameWorld *g, struct char_data *ch);
void th_take_output_at(GameWorld *g, struct descriptor_data *d);

/* Ends a forked child at once, keeping its coverage counts, which _exit() alone would lose. */
[[noreturn]] void th_exit(int status);

/* Runs n pulses of the game. */
void th_pulses(GameWorld *g, int n);

/* The whole of a file, or nothing if it can't be read. */
std::string th_file_text(const char *path);

/*
 * For a transcript of cases, to compare two builds: writes to stdout the generator's state, what each of chars was
 * sent, the files each saves (as a hash of each unless full), and who and what is in the fixture's rooms.
 */
void th_write_case_record(GameWorld *g, struct char_data *const *chars, size_t num_chars, bool full);
