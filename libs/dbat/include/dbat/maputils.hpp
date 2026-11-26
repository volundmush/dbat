#pragma once
#include "dbat/consts/types.hpp"

constexpr int MAP_ROWS = 199;
constexpr int MAP_COLS = 199;

struct mapstruct {
  int x{};
  int y{};
};
typedef struct mapstruct MapStruct;

void printmap(GameWorld *g, std::optional<room_vnum> rnum, struct char_data *ch, int type, std::optional<obj_vnum> vnum); /* vnum: the viewer's ship, if any */

void update_space(GameWorld *g);

