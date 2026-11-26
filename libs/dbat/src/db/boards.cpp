/* ************************************************************************
*   File: boards.c                                      Part of CircleMUD *
*  Usage: handling of multiple bulletin boards                            *
*                                                                         *
*  All rights reserved.  See license.doc for complete information.        *
*                                                                         *
*  Copyright (C) 1993, 94 by the Trustees of the Johns Hopkins University *
*  CircleMUD is based on DikuMUD, Copyright (C) 1990, 1991.               *
************************************************************************ */

/* Any ITEM_BOARD object is a board; its file etc/boards/<vnum> is created the
   first time it is looked at. The object's values give the read, write and
   remove levels. A poster can always remove their own messages. Messages
   cannot be removed while someone is still writing them. */

#include <array>
#include <cstddef>
#include <cstdlib>

#include <algorithm>
#include <chrono>
#include <filesystem>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "dbat/args.hpp"
#include "dbat/iterate.hpp"
#include "dbat/boards.hpp"
#include "dbat/utils.hpp"
#include "dbat/comm.hpp"
#include "dbat/db.hpp"
#include "dbat/broadcast.hpp"
#include "dbat/config.hpp"
#include "dbat/io/paths.hpp"
#include "dbat/io/reader.hpp"
#include "dbat/io/writer.hpp"
#include "dbat/fileop.hpp"
#include "dbat/stringutils.hpp"
#include "dbat/log.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/game_world.hpp"


/* Boards whose new posts are announced, and whose last visit is kept in the player's lboard[]. */
struct special_board {
  obj_vnum vnum;
  int lboard;                /* index into char lboard[] */
  time_t GameWorld::*newest; /* where in GameWorld the time of the newest post is kept */
  bool admin_only;           /* announce to admins only */
  std::string_view label{};
};
static const auto special_boards = std::to_array<special_board>({
    {obj_vnum{3092}, 0, &GameWorld::BOARDNEWMORT, false, "Mortal"    },
    {obj_vnum{3098}, 1, &GameWorld::BOARDNEWIMM,  true,  "Immortal"  },
    {obj_vnum{3099}, 3, &GameWorld::BOARDNEWDUO,  true,  "Punishment"},
    {obj_vnum{3090}, 4, &GameWorld::BOARDNEWBUI,  true,  "Builder"   },
});

static const struct special_board *find_special_board(obj_vnum vnum)
{
  for (size_t i = 0; i < std::size(special_boards); i++)
    if (special_boards[i].vnum == vnum)
      return &special_boards[i];
  return nullptr;
}

static time_t *special_board_newest(GameWorld *g, const struct special_board *sb)
{
  return &(g->*sb->newest);
}

/* Records that ch has just looked at a special board. */
static void mark_board_visited(GameWorld *g, struct char_data *ch, obj_vnum vnum)
{
  const struct special_board *sb = find_special_board(vnum);

  if (sb)
    char_set_lboard(ch, sb->lboard, game_now(g));
}

/* Records a new post on a special board and tells everyone who hasn't seen it yet. */
static void announce_new_post(GameWorld *g, obj_vnum vnum)
{
  const struct special_board *sb = find_special_board(vnum);

  if (sb)
    *special_board_newest(g, sb) = game_now(g);
  save_mud_time(g, &g->time_info);
  if (!sb)
    return;

  for (descriptor_data *d : each_desc(g)) {
    if (!desc_is_playing(d) || char_plr_flagged(d->character, player_flag::writing))
      continue;
    if (sb->admin_only && char_get_admlevel(d->character) < 1)
      continue;
    if (*special_board_newest(g, sb) > char_get_lboard(d->character, sb->lboard))
      send_to_char(g, d->character, "\r\n@GThere is a new {} Board Post.@n\r\n", sb->label);
  }
}

void board_login_notices(GameWorld *g, struct char_data *ch)
{
  bool admin = char_get_admlevel(ch) >= 1;

  if (admin && g->BOARDNEWIMM > char_get_lboard(ch, 1))
    send_to_char(g, ch, "\r\n@GMake sure to check the immortal board, there is a new post there.@n\r\n");
  if (admin && g->BOARDNEWCOD > char_get_lboard(ch, 2))
    send_to_char(g, ch, "\r\n@GMake sure to check the request file, it has been updated.@n\r\n");
  if (admin && g->BOARDNEWBUI > char_get_lboard(ch, 4))
    send_to_char(g, ch, "\r\n@GMake sure to check the builder board, there is a new post there.@n\r\n");
  if (admin && g->BOARDNEWDUO > char_get_lboard(ch, 3))
    send_to_char(g, ch, "\r\n@GMake sure to check punishment board, there is a new post there.@n\r\n");
  if (g->BOARDNEWMORT > char_get_lboard(ch, 0))
    send_to_char(g, ch, "\r\n@GThere is a new bulletin board post.@n\r\n");
}

/* The prototype of a board's object, or NULL if it has none. */
static struct obj_data *board_proto(GameWorld *g, obj_vnum vnum)
{
  return obj_proto_of(g, vnum);
}

static std::string board_path(obj_vnum vnum)
{
  return str_format("{}{:d}", BOARD_DIRECTORY, vnum);
}

/* The memory[] bucket for a message. A deleted poster has id -1, which can make the sum negative. */
static int memory_slot(GameWorld *g, const struct board_msg *msg)
{
  int slot = (msg->timestamp % BOARD_MEMORY_SLOTS + get_id_by_name(g, msg->name) % BOARD_MEMORY_SLOTS) % BOARD_MEMORY_SLOTS;

  return slot < 0 ? slot + BOARD_MEMORY_SLOTS : slot;
}

/* True if a player's editor is currently writing into this message. */
static bool message_being_written(GameWorld *g, const struct board_msg *msg)
{
  for (descriptor_data *d : each_desc(g))
    if (!d->connected && d->str == &msg->data)
      return true;
  return false;
}

/* Saved messages: finished ones. Unfinished ones are written when their author saves them. */
static bool message_saveable(GameWorld *g, const struct board_msg *msg)
{
  return !msg->data.empty() && !message_being_written(g, msg);
}

static void free_message(struct board_msg *msg)
{
  delete msg;
}

static void free_memory(struct board_memory *mem)
{
  delete mem;
}

static void add_message_head(struct board_info *board, struct board_msg *msg)
{
  msg->prev = nullptr;
  msg->next = board->messages;
  if (board->messages)
    board->messages->prev = msg;
  board->messages = msg;
}

static void add_message_tail(struct board_info *board, struct board_msg *msg)
{
  struct board_msg *last = board->messages;

  msg->next = nullptr;
  if (!last) {
    msg->prev       = nullptr;
    board->messages = msg;
    return;
  }
  while (last->next)
    last = last->next;
  last->next = msg;
  msg->prev  = last;
}

static void unlink_message(struct board_info *board, struct board_msg *msg)
{
  struct board_msg *temp;

  REMOVE_FROM_DOUBLE_LIST(msg, board->messages, next, prev);
}

/* The n'th message (1-based), counted from the newest, or from the oldest if from_oldest. */
static struct board_msg *nth_message(struct board_info *board, int n, bool from_oldest)
{
  struct board_msg *msg = board->messages;

  if (n < 1 || !msg)
    return nullptr;
  if (from_oldest)
    while (msg->next)
      msg = msg->next;
  for (; msg && n != 1; n--)
    msg = from_oldest ? msg->prev : msg->next;
  return msg;
}

static struct board_msg *new_message(GameWorld *g, struct char_data *ch, std::string_view subject)
{
  struct board_msg *msg;

  msg            = new board_msg();
  msg->name      = char_get_name(ch);
  msg->timestamp = game_now(g);
  msg->subject   = subject;
  return msg;
}

static bool has_read(GameWorld *g, struct board_info *board, const struct board_msg *msg, struct char_data *ch)
{
  for (struct board_memory *mem = board->memory[memory_slot(g, msg)]; mem; mem = mem->next)
    if (mem->name == char_get_name(ch) && mem->timestamp == msg->timestamp)
      return true;
  return false;
}

/* Records that ch has read msg. Returns true if that is new. */
static bool mark_read(GameWorld *g, struct board_info *board, const struct board_msg *msg, struct char_data *ch)
{
  struct board_memory *mem;
  int slot;

  if (has_read(g, board, msg, ch))
    return false;

  slot = memory_slot(g, msg);
  mem                 = new board_memory();
  mem->name           = char_get_name(ch);
  mem->timestamp      = msg->timestamp;
  mem->next           = board->memory[slot];
  board->memory[slot] = mem;
  return true;
}

/* Reads "Board File" level line: read write remove count version. Missing fields get defaults. */
static void parse_header(GameWorld *g, std::string_view line, std::array<int, 5> &t, obj_vnum vnum, const std::string &path)
{
  io::fields f(line);
  for (int i = 0; i < 5; i++)
    if (!f.number(t[i]))
      break;
  int found = f.count();

  if (found == 5)
    return;
  if (found == 4) {
    mud_log("Parse error on board [vnum: {:d}], file '{}' - attempting to correct [4] args expecting 5.", vnum, path);
    t[4] = 1;
  } else {
    mud_log("Parse error on board [vnum: {:d}], file '{}' - attempting to correct [< 4] args expecting 5.", vnum, path);
    t[0] = t[1] = t[2] = CONFIG_LEVEL_CAP;
    t[3]               = -1;
    t[4]               = CURRENT_BOARD_VER;
  }
}

/* "S<slot> <reader> <timestamp>": a read record. Kept only if it still matches a loaded message,
   so messages must be loaded first. Records are dropped silently: deleted messages are normal. */
static void parse_memory_line(GameWorld *g, struct board_info *board, std::string_view line)
{
  std::string reader;
  int slot = 0, timestamp = 0;

  io::fields f(line.substr(1));
  if (!(f.number(slot) && f.word(reader, 127) && f.number(timestamp)))
    return;
  if (slot < 0 || slot >= BOARD_MEMORY_SLOTS)
    return;

  struct board_msg *msg;
  for (msg = board->messages; msg; msg = msg->next)
    if (msg->timestamp == timestamp && memory_slot(g, msg) == slot)
      break;
  if (!msg)
    return;

  auto *mem           = new board_memory();
  mem->name           = reader;
  mem->timestamp      = timestamp;
  mem->next           = board->memory[slot];
  board->memory[slot] = mem;
}

/* After a "#<n>" line: poster, timestamp, subject, then the text up to '~'. The poster and the timestamp are read
   as fscanf("%s\n") and fscanf("%ld\n") read them, so the whitespace after each goes too (quirk: the subject loses
   the spaces it starts with, and blank lines before it). */
static io::loaded<bool> parse_message(io::text_reader &in, struct board_info *board)
{
  std::string_view rest = in.text().substr(in.position());
  io::fields f(rest);
  std::string poster;
  long long timestamp = 0;
  bool read           = f.word(poster, 127) && f.number(timestamp);
  std::string_view after = f.rest();
  if (read)
    after = after.substr(std::min(after.find_first_not_of(" \t\n\r\v\f"), after.size()));
  in.bytes(rest.size() - after.size());
  if (!read) {
    mud_log("Parse error in message for board [vnum: {:d}].  Skipping.", board->vnum);
    return false;
  }
  std::string subject(in.line().value_or(""));

  io::loaded<std::string> data = in.tilde_string(str_format("board {:d}'s message", board->vnum));
  if (!data)
    return std::unexpected(data.error());
  auto *msg      = new board_msg();
  msg->name      = poster;
  msg->timestamp = timestamp;
  msg->subject   = subject;
  msg->data      = std::move(*data);
  add_message_tail(board, msg);
  return true;
}

/* see accompanying document for board file format */
static io::loaded<struct board_info *> load_board(GameWorld *g, obj_vnum board_vnum)
{
  std::string path                 = board_path(board_vnum);
  io::loaded<io::text_reader> file = io::text_reader::open(path);
  if (!file) {
    mud_log("Request to open board [vnum {:d}] failed - unable to open file '{}'.", board_vnum, path);
    return nullptr;
  }
  if (file->line().value_or("") != "Board File") {
    mud_log("Invalid board file '{}' [vnum: {:d}] - failed to load.", path, board_vnum);
    return nullptr;
  }

  /* oddly enough, most errors in board files can be ignored, setting defaults */
  std::array<int, 5> t = {};
  parse_header(g, file->line().value_or(""), t, board_vnum, path);
  if (t[4] != CURRENT_BOARD_VER) {
    mud_log("SYSERR: Board file '{}' [vnum: {:d}] is format version {:d}; only version {:d} is supported. Not loaded.",
            path, board_vnum, t[4], CURRENT_BOARD_VER);
    return nullptr;
  }

  auto *board = new board_info();
  board->vnum = board_vnum;

  /* if the object exists, the object trumps the board file settings */
  struct obj_data *obj = board_proto(g, board_vnum);
  if (!obj) {
    mud_log("No associated object exists when attempting to create a board [vnum {:d}].", board_vnum);
    /* auto delete only if the file hasn't been modified in the last 7 days */
    std::error_code ec;
    auto modified = std::filesystem::last_write_time(path, ec);
    if (!ec && std::filesystem::file_time_type::clock::now() - modified > std::chrono::days(7)) {
      mud_log("Deleting old board file '{}' [vnum {:d}].  7 days without modification & no associated object.", path, board_vnum);
      std::filesystem::remove(path, ec);
      delete board;
      return nullptr;
    }
    board->read_lvl   = t[0];
    board->write_lvl  = t[1];
    board->remove_lvl = t[2];
    board->version    = t[4];
    mud_log("Board vnum {:d}, Version {:d}", board->vnum, board->version);
  } else {
    if (t[0] != obj_get_value(obj, VAL_BOARD_READ) ||
        t[1] != obj_get_value(obj, VAL_BOARD_WRITE) ||
        t[2] != obj_get_value(obj, VAL_BOARD_ERASE)) {
      mud_log("Mismatch in board <-> object read/write/remove settings for board [vnum: {:d}]. Correcting.", board_vnum);
    }
    board->read_lvl   = obj_get_value(obj, VAL_BOARD_READ);
    board->write_lvl  = obj_get_value(obj, VAL_BOARD_WRITE);
    board->remove_lvl = obj_get_value(obj, VAL_BOARD_ERASE);
    board->version    = t[4];
  }
  board->num_messages = t[3];

  int msg_num = 0;
  while (std::optional<std::string_view> line = file->line()) {
    if (line->starts_with('S'))
      parse_memory_line(g, board, *line);
    else if (line->starts_with('#')) {
      io::loaded<bool> read = parse_message(*file, board);
      if (!read) {
        delete board;
        return std::unexpected(read.error());
      }
      msg_num += *read;
    }
  }

  if (msg_num != board->num_messages) {
    mud_log("Board [vnum: {:d}] message count ({:d}) not equal to actual message count ({:d}). Correcting.",
            board->vnum, board->num_messages, msg_num);
    board->num_messages = msg_num;
  }
  /* rewrite the file, which also repairs anything corrected above */
  save_board(g, board);
  return board;
}

static bool is_number_name(std::string_view name)
{
  return !name.empty() && std::ranges::all_of(name, [](unsigned char c) { return isdigit(c) != 0; });
}

void init_boards(GameWorld *g)
{
  if (!io::ensure_directory(BOARD_DIRECTORY)) {
    mud_log("Unable to open/create directory '{}' - Exiting", BOARD_DIRECTORY);
    exit(1);
  }

  std::optional<std::vector<std::string>> names = io::list_directory(BOARD_DIRECTORY);
  if (!names) {
    mud_log("Funny, no board files found.\n");
    return;
  }

  /* board files are named by vnum; skip ".cvsignore" and anything else */
  for (const std::string &name : *names) {
    if (!is_number_name(until_nul(name)))
      continue;
    io::loaded<struct board_info *> board = load_board(g, obj_vnum{parse_int(name)});
    if (!board) {
      mud_log("SYSERR: {}", board.error().text());
      exit(1);
    }
    if (*board) {
      (*board)->next = g->bboards;
      g->bboards     = *board;
    }
  }

  int boards = 0, messages = 0;
  for (struct board_info *board = g->bboards; board; board = board->next, boards++)
    for (struct board_msg *msg = board->messages; msg; msg = msg->next)
      messages++;
  mud_log("There are {:d} boards located; {:d} messages", boards, messages);
}

/* Creates an empty board for an object that has no board file yet, and adds it to bboards. */
struct board_info *create_new_board(GameWorld *g, obj_vnum board_vnum)
{
  struct board_info *board;
  struct obj_data *obj;

  std::string path = board_path(board_vnum);
  std::error_code ec;
  if (std::filesystem::exists(path, ec)) {
    mud_log("Preexisting board file when attempting to create new board [vnum: {:d}]. Attempting to correct.", board_vnum);
    std::filesystem::remove(path, ec);
  }

  board = new board_info();
  if (!(obj = board_proto(g, board_vnum))) {
    mud_log("Creating board [vnum: {:d}] though no associated object with that vnum can be found. Using defaults.", board_vnum);
    board->read_lvl   = CONFIG_LEVEL_CAP;
    board->write_lvl  = CONFIG_LEVEL_CAP;
    board->remove_lvl = CONFIG_LEVEL_CAP;
  } else {
    board->read_lvl   = obj_get_value(obj, VAL_BOARD_READ);
    board->write_lvl  = obj_get_value(obj, VAL_BOARD_WRITE);
    board->remove_lvl = obj_get_value(obj, VAL_BOARD_ERASE);
  }
  board->vnum    = board_vnum;
  board->version = CURRENT_BOARD_VER;

  if (!save_board(g, board)) {
    mud_log("Hm. Error while creating new board file [vnum: {:d}]. Unable to create new file.", board_vnum);
    delete board;
    return nullptr;
  }
  board->next = g->bboards;
  g->bboards     = board;
  return board;
}

/* Frees every board, at shutdown. */
void clear_boards(GameWorld *g)
{
  struct board_info *board, *next_board;
  struct board_msg *msg, *next_msg;
  struct board_memory *mem, *next_mem;

  for (board = g->bboards; board; board = next_board) {
    next_board = board->next;
    for (msg = board->messages; msg; msg = next_msg) {
      next_msg = msg->next;
      free_message(msg);
    }
    for (int slot = 0; slot < BOARD_MEMORY_SLOTS; slot++)
      for (mem = board->memory[slot]; mem; mem = next_mem) {
        next_mem = mem->next;
        free_memory(mem);
      }
    delete board;
  }
  g->bboards = nullptr;
}

static struct board_info *locate_or_create_board(GameWorld *g, obj_vnum board_vnum)
{
  struct board_info *board = locate_board(g, board_vnum);

  if (!board) {
    mud_log("Creating new board - board #{:d}", board_vnum);
    board = create_new_board(g, board_vnum);
  }
  return board;
}

obj_vnum board_vnum_of(GameWorld *g, const struct obj_data *obj)
{
  return obj_get_vnum(g, obj).value_or(obj_vnum{-1});
}

struct board_info *locate_board(GameWorld *g, obj_vnum board_vnum)
{
  for (struct board_info *board = g->bboards; board; board = board->next)
    if (board->vnum == board_vnum)
      return board;
  return nullptr;
}

bool save_board(GameWorld *g, struct board_info *board)
{
  if (!board)
    return false;

  io::text_writer out(board_path(board->vnum));
  int saved = 0, i = 1;
  for (struct board_msg *msg = board->messages; msg; msg = msg->next)
    if (message_saveable(g, msg))
      saved++;
  out.print("Board File\n{:d} {:d} {:d} {:d} {:d}\n", board->read_lvl, board->write_lvl, board->remove_lvl, saved, CURRENT_BOARD_VER);

  for (struct board_msg *msg = board->messages; msg; msg = msg->next)
    if (message_saveable(g, msg))
      out.print("#{:d}\n{}\n{:d}\n{}\n{}~\n", i++, msg->name, static_cast<long>(msg->timestamp), msg->subject, msg->data);

  for (int slot = 0; slot < BOARD_MEMORY_SLOTS; slot++)
    for (struct board_memory *mem = board->memory[slot]; mem; mem = mem->next)
      out.print("S{:d} {} {:d}\n", slot, mem->name, mem->timestamp);

  if (!out.commit()) {
    mud_log("Hm. Error while creating attempting to save board [vnum: {:d}].  Unable to create file '{}'", board->vnum, out.path());
    return false;
  }
  return true;
}

static void send_board_banner(GameWorld *g, struct char_data *ch, const struct obj_data *obj, obj_vnum board_vnum)
{
  if (!obj) {
    mud_log("SYSERR: DEFUNCT BOARD VNUM {:d}.", board_vnum);
    send_to_char(g, ch, "@W                  This is a bulletin board.\r\n");
    send_to_char(g, ch, "@rO@b============================================================================@rO@n\n");
    send_to_char(g, ch, "     @D[@GX@D] means you have read the message, @D[@RX@D] means you have not.\r\n     @WUsage@D:@CREAD@D/@cREMOVE @D<@Wmessg #@D>@W, @CRESPOND @D<@Wmessg #@D>@W, @CWRITE @D<@Wheader@D>@W.@n\r\n     @CVieworder@W, this changes the order in which posts are listed to you.@n\r\n");
    return;
  }
  send_to_char(g, ch, "@W                  This is the {:>20}\r\n", obj_get_short_description(obj));
  send_to_char(g, ch, "@rO@b============================================================================@rO@n\n     @D[@GX@D] means you have read the message, @D[@RX@D] means you have not.\r\n     @WUsage@D:@CREAD@D/@cREMOVE @D<@Wmessg #@D>@W, @CRESPOND @D<@Wmessg #@D>@W, @CWRITE @D<@Wheader@D>@W.@n\r\n     @CVieworder@W, this changes the order in which posts are listed to you.@n\r\n     @D----------------------------------------------------------------\n");
}

void show_board(GameWorld *g, obj_vnum board_vnum, struct char_data *ch)
{
  struct board_info *board;
  struct obj_data *obj;
  bool oldest_first = char_prf_flagged(g, ch, pref_flag::vieworder);
  std::string name;
  int count = 0;

  if (char_is_npc(ch)) {
    send_to_char(g, ch, "Gosh.. now .. if only mobs could read.. you'd be doing good.\r\n");
    return;
  }
  if (!(board = locate_or_create_board(g, board_vnum))) {
    send_to_char(g, ch, "Error: Your board could not be found. Please report.\n");
    return;
  }
  if (char_get_admlevel(ch) < board->read_lvl) {
    send_to_char(g, ch, "You try but fail to understand the holy words.\r\n");
    return;
  }

  obj = board_proto(g, board_vnum);
  send_board_banner(g, ch, obj, board_vnum);

  if (!board->num_messages || !board->messages) {
    send_to_char(g, ch, "                  @WThe board is empty.@n\r\n");
    return;
  }
  send_to_char(g, ch, "                  @WThere {} {:d} {} on the board.@n\r\n", (board->num_messages == 1) ? "is" : "are", board->num_messages, (board->num_messages == 1) ? "message" : "messages");

  for (struct board_msg *msg = nth_message(board, 1, oldest_first); msg; msg = oldest_first ? msg->prev : msg->next) {
    name = msg->name;
    send_to_char(g, ch, "@D[{}] (@C{:>2d}@D) : @W{:>6.10} @D(@G{:<10}@D) ::@w {:<45}\r\n", has_read(g, board, msg, ch) ? "@GX@D" : "@RX@D", ++count, asctime_text(msg->timestamp), CAP(name), msg->subject);
  }
  send_to_char(g, ch, "@rO@b============================================================================@rO@n\n");

  if (obj)
    mark_board_visited(g, ch, board_vnum);
  save_char(g, ch);
}

void board_display_msg(GameWorld *g, obj_vnum board_vnum, struct char_data *ch, int arg)
{
  struct board_info *board;
  struct board_msg *msg;
  std::string name;
  bool added;

  if (char_is_npc(ch)) {
    send_to_char(g, ch, "Silly mob - reading is for pcs!\r\n");
    return;
  }
  if (!(board = locate_or_create_board(g, board_vnum))) {
    send_to_char(g, ch, "Error: Your board could not be found. Please report.\n");
    return;
  }
  if (char_get_admlevel(ch) < board->read_lvl) {
    send_to_char(g, ch, "You try but fail to understand the holy words.\r\n");
    return;
  }
  if (!board->messages) {
    send_to_char(g, ch, "The board is empty!\r\n");
    return;
  }
  if (!board_proto(g, board_vnum))
    send_to_imm(g, "Error with {:d} board, object doesn't exist.", board_vnum);

  if (arg < 1) {
    send_to_char(g, ch, "You must specify the (positive) number of the message to be read!\r\n");
    return;
  }
  if (!(msg = nth_message(board, arg, char_prf_flagged(g, ch, pref_flag::vieworder)))) {
    send_to_char(g, ch, "That message exists only in your imagination.\r\n");
    return;
  }

  added = mark_read(g, board, msg, ch);

  name = msg->name;
  send_to_char(g, ch, "@r_____________________________________________________________________________@n\r\n\r\n@gMessage @W[@Y{:>2d}@W] @D: @c{:>6.10} @D(@C{}@D)\r\n@GTopic        @D: @w{}\r\n@r-------------------------------------------------------------------------@n\r\n\r\n{}\n@r_____________________________________________________________________________@n\r\n",
               arg,
               asctime_text(msg->timestamp),
               CAP(name),
               msg->subject,
               !msg->data.empty() ? msg->data.c_str() : "Looks like this message is empty.");

  if (board_proto(g, board_vnum))
    mark_board_visited(g, ch, board_vnum);
  /* really it's not so important to save after each view even if something WAS updated */
  if (added)
    save_board(g, board);
}

/* Shared by write and respond: puts msg on the board and opens the editor on its text. */
static void start_post(GameWorld *g, struct board_info *board, struct board_msg *msg, struct char_data *ch)
{
  board->num_messages = MAX(board->num_messages + 1, 1);
  add_message_head(board, msg);
  char_plr_set(ch, player_flag::writing, true);
  string_write(char_get_desc(ch), &msg->data, MAX_MESSAGE_LENGTH, board->vnum.value + BOARD_MAGIC);
  announce_new_post(g, board->vnum);
}

void write_board_message(GameWorld *g, obj_vnum board_vnum, struct char_data *ch, std::string_view arg)
{
  struct board_info *board;

  if (char_is_npc(ch)) {
    send_to_char(g, ch, "Orwellian police thwart your attempt at free speech.\r\n");
    return;
  }
  if (!char_get_desc(ch))
    return;
  if (!(board = locate_board(g, board_vnum))) {
    send_to_char(g, ch, "Error: Your board could not be found. Please report.\n");
    mud_log("Error in write_board_msg - board #{:d}", board_vnum);
    return;
  }
  if (char_get_admlevel(ch) < board->write_lvl) {
    send_to_char(g, ch, "You are not holy enough to write on this board.\r\n");
    return;
  }

  std::string subject(skip_spaces(arg));
  if (subject.size() > 45) {
    send_to_char(g, ch, "Your subject can only be 45 characters long(including colorcode).\r\n");
    return;
  }
  act(g, "@C$n@w starts writing on the board.@n", true, ch, nullptr, nullptr, act_to::room);
  delete_doubledollar(subject);

  send_to_char(g, ch, "Write your message.  (/s saves /h for help)\r\n");
  start_post(g, board, new_message(g, ch, !subject.empty() ? subject.c_str() : "No Subject"), ch);
}

void board_respond(GameWorld *g, obj_vnum board_vnum, struct char_data *ch, int mnum)
{
  struct board_info *board;
  struct board_msg *msg, *other;
  std::string subject;

  if (!char_get_desc(ch))
    return;
  if (!(board = locate_board(g, board_vnum))) {
    send_to_char(g, ch, "Error: Your board could not be found. Please report.\n");
    mud_log("Error in board_respond - board #{:d}", board_vnum);
    return;
  }
  if (char_get_admlevel(ch) < board->write_lvl) {
    send_to_char(g, ch, "You are not holy enough to write on this board.\r\n");
    return;
  }
  if (char_get_admlevel(ch) < board->read_lvl) {
    send_to_char(g, ch, "You are not holy enough to respond to this board.\r\n");
    return;
  }
  if (char_prf_flagged(g, ch, pref_flag::vieworder))
    mnum = (board->num_messages - mnum) + 1;
  if (mnum < 1 || mnum > board->num_messages || !(other = nth_message(board, mnum, false))) {
    send_to_char(g, ch, "You can only respond to an actual message.\r\n");
    return;
  }

  /* a subject longer than a board file line can hold would not load back */
  subject = str_format("Re: {}", other->subject);
  msg     = new_message(g, ch, subject.c_str());

  send_to_char(g, ch, "Write your message.  (/s saves /h for help)\r\n\r\n");
  act(g, "@C$n@w starts writing on the board.@n", true, ch, nullptr, nullptr, act_to::room);

  msg->data = str_format("\t@D------- @cQuoted message @D-------@w\r\n{}\t@D   ------- @cEnd Quote @D-------@w\r\n", other->data);
  write_to_output(g, char_get_desc(ch), msg->data);
  start_post(g, board, msg, ch);
}

/* Called when the author aborts: removes the message whose text is being edited at data. */
bool board_discard_message(struct board_info *board, const std::string *data)
{
  if (!board)
    return false;
  for (struct board_msg *msg = board->messages; msg; msg = msg->next) {
    if (&msg->data != data)
      continue;
    unlink_message(board, msg);
    free_message(msg);
    board->num_messages--;
    return true;
  }
  return false;
}

void remove_board_msg(GameWorld *g, obj_vnum board_vnum, struct char_data *ch, int arg)
{
  struct board_info *board;
  struct board_msg *msg;
  struct obj_data *obj;
  std::string buf;

  if (char_is_npc(ch)) {
    send_to_char(g, ch, "Nuts.. looks like you forgot your eraser back in mobland...\r\n");
    return;
  }
  if (!(board = locate_board(g, board_vnum))) {
    send_to_char(g, ch, "Error: Your board could not be found. Please report.\n");
    mud_log("Error in Board_remove_msg - board #{:d}", board_vnum);
    return;
  }
  if (arg < 1) {
    send_to_char(g, ch, "You must specify the (positive) number of the message to be read!\r\n");
    return;
  }
  if (char_prf_flagged(g, ch, pref_flag::vieworder))
    arg = board->num_messages - arg + 1;
  if (!(msg = nth_message(board, arg, false))) {
    send_to_char(g, ch, "That message exists only in your imagination.\r\n");
    return;
  }
  if (!(obj = board_proto(g, board_vnum))) {
    mud_log("Board doesn't exists! Weird.");
    return;
  }
  if (!obj_extra_flagged(obj, extra_flag::cboard) && char_get_admlevel(ch) < board->remove_lvl && msg->name != char_get_name(ch)) {
    send_to_char(g, ch, "You can't remove other people's messages.\r\n");
    return;
  }
  if (message_being_written(g, msg)) {
    send_to_char(g, ch, "At least wait until the author is finished before removing it!\r\n");
    return;
  }

  unlink_message(board, msg);
  free_message(msg);
  board->num_messages--;
  send_to_char(g, ch, "Message removed.\r\n");
  buf = str_format("$n just removed message {:d}.", arg);
  act(g, buf, false, ch, nullptr, nullptr, act_to::room);
  save_board(g, board);
}
