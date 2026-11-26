#pragma once
#include <expected>
#include <string_view>
#include <vector>

#include "dbat/zones.hpp"
#include "dbat/consts/types.hpp"
#include "dbat/db.hpp"

/* The new zone, with its files written, or why it couldn't be made, as the builder is told */
std::expected<zone_data *, std::string_view> create_new_zone(GameWorld *g, zone_vnum vzone_num, room_vnum bottom, room_vnum top);
void remove_room_zone_commands(GameWorld *g, struct zone_data *zone, room_vnum room_num);
bool save_zone(GameWorld *g, struct zone_data *zone_num);
/* The commands in a list, not counting the 'S' that ends it */
int count_commands(const std::vector<reset_com> &list);
/* Puts a copy of newcmd at pos in list */
void add_cmd_to_list(std::vector<reset_com> *list, const struct reset_com *newcmd, int pos);
/* A list with no commands: just the 'S' that ends every one */
std::vector<reset_com> empty_cmd_list();
bool new_command(struct zone_data *zone, int pos);
void delete_zone_command(struct zone_data *zone, int pos);
/* The zone whose numbers hold vnum, of any family */
struct zone_data *find_zone_by_thing(GameWorld *g, int vnum);
template <typename Tag> struct zone_data *find_zone_by_thing(GameWorld *g, vnum<Tag> v) { return find_zone_by_thing(g, v.value); }
inline struct zone_data *find_zone_by_thing(GameWorld *g, std::optional<room_vnum> v) { return find_zone_by_thing(g, raw_or_none(v)); } /* none, as -1: no zone */

/* Make delete_zone() */

