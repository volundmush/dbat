#pragma once
#include <array>
#include <string>
#include <string_view>
#include "dbat/consts/types.hpp"

/* New Dynamic boards v2.4 -PjD (dughi@imaxx.net) */
#define BOARD_DIRECTORY "etc/boards" SLASH
constexpr int MAX_MESSAGE_LENGTH = 4096;    /* arbitrary -- change if needed */
constexpr int BOARD_MAGIC        = 1048575; /* added to a board vnum in descriptor mail_to; see modify.c */
constexpr int CURRENT_BOARD_VER  = 2;       /* the only board file format still supported */
constexpr int BOARD_MEMORY_SLOTS = 301;     /* buckets of "who has read what" records */

/* One message. Doubly linked, newest first, so forward or back is simple. */
struct board_msg {
  time_t timestamp{};
  std::string subject{};
  std::string data{}; /* empty until its author first saves it */
  struct board_msg *next{};
  struct board_msg *prev{};
  std::string name{}; /* poster */
};

/* One "reader has read the message with this timestamp" record, hashed by message. */
struct board_memory {
  int timestamp{};
  struct board_memory *next{};
  std::string name{}; /* reader */
};

struct board_info {
  int read_lvl{};     /* min level to read messages on this board */
  int write_lvl{};    /* min level to write messages on this board */
  int remove_lvl{};   /* min level to remove messages from this board */
  int num_messages{}; /* num messages of this board */
  obj_vnum vnum{};
  struct board_info *next{};
  struct board_msg *messages{};
  int version{};
  std::array<board_memory *, BOARD_MEMORY_SLOTS> memory{};
};


void init_boards(GameWorld *g);
struct board_info *create_new_board(GameWorld *g, obj_vnum board_vnum);
struct board_info *locate_board(GameWorld *g, obj_vnum board_vnum);
/* The vnum of a board object's board. quirk: one with no prototype is board -1, which is made if need be */
obj_vnum board_vnum_of(GameWorld *g, const struct obj_data *obj);
bool save_board(GameWorld *g, struct board_info *board);
void clear_boards(GameWorld *g);

void show_board(GameWorld *g, obj_vnum board_vnum, struct char_data *ch);
void board_display_msg(GameWorld *g, obj_vnum board_vnum, struct char_data *ch, int arg);
void write_board_message(GameWorld *g, obj_vnum board_vnum, struct char_data *ch, std::string_view arg);
void board_respond(GameWorld *g, obj_vnum board_vnum, struct char_data *ch, int mnum);
void remove_board_msg(GameWorld *g, obj_vnum board_vnum, struct char_data *ch, int arg);

bool board_discard_message(struct board_info *board, const std::string *data);
void board_login_notices(GameWorld *g, struct char_data *ch);

