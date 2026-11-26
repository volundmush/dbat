#pragma once
#include <optional>
#include <string_view>
#include <vector>
#include <string>
#include "dbat/extradesc.hpp"
#include "dbat/registry.hpp"
#include "dbat/consts/types.hpp"
#include "dbat/rooms.hpp"

int room_sect(GameWorld *g, std::optional<room_vnum> room);
int room_get_dmg(GameWorld *g, std::optional<room_vnum> room);
void room_set_dmg(GameWorld *g, std::optional<room_vnum> room, int v);
int room_get_geffect(GameWorld *g, std::optional<room_vnum> room);
void room_set_geffect(GameWorld *g, std::optional<room_vnum> room, int v);
int room_get_gravity(GameWorld *g, std::optional<room_vnum> room);
void room_set_gravity(GameWorld *g, std::optional<room_vnum> room, int v);
bool room_sunken(GameWorld *g, std::optional<room_vnum> room);

bool room_is_light(GameWorld *g, std::optional<room_vnum> room);

spec_proc_func room_get_spec(GameWorld *g, std::optional<room_vnum> room);

/* Minor Planet Defines */
bool room_planet_zenith(GameWorld *g, std::optional<room_vnum> room);

/* The room's flags, or null if there is no such room */
flag_set<room_flag> *room_get_room_flags(GameWorld *g, std::optional<room_vnum> room);
bool room_flagged(GameWorld *g, std::optional<room_vnum> loc, room_flag flag);
void room_set_flag(GameWorld *g, std::optional<room_vnum> room, room_flag flag, bool on);
bool room_flagged(const struct room_data *room, room_flag flag);
void room_set_flag(struct room_data *room, room_flag flag, bool on);
bool room_toggle_flag(struct room_data *room, room_flag flag);
bool room_exit_flagged(const struct room_direction_data *ex, exit_flag flag);

struct room_direction_data *room_get_dir_option(GameWorld *g, std::optional<room_vnum> room, int i);
void room_set_dir_option(GameWorld *g, std::optional<room_vnum> room, int i, struct room_direction_data *v); /* as below */
struct room_direction_data *room_get_dir_option(const struct room_data *room, int i);
/* Gives the room the exit v, a new'd one it now owns, or none (null), freeing the old one */
void room_set_dir_option(struct room_data *room, int i, struct room_direction_data *v);
/* An exit's keyword and description, or null for none */
std::string_view exit_keyword(const struct room_direction_data *exit);
std::string_view exit_description(const struct room_direction_data *exit);

int num_pc_in_room(GameWorld *g, struct room_data *room);
int cook_element(GameWorld *g, std::optional<room_vnum> room);
bool room_is_dark(GameWorld *g, std::optional<room_vnum> room);

/* The room an exit leads to, or none if there is no such exit. */
std::optional<room_vnum> room_get_exit_to_room(GameWorld *g, std::optional<room_vnum> room, int dir);

/* Field accessors */
const id_list &room_get_contents(const struct room_data *room);
const id_list &room_get_contents(GameWorld *g, std::optional<room_vnum> room);
std::string_view room_get_description(const struct room_data *room);
void room_set_description(struct room_data *room, std::string_view v);
std::string_view room_get_description(GameWorld *g, std::optional<room_vnum> room);
void room_set_description(GameWorld *g, std::optional<room_vnum> room, std::string_view v);
int room_get_dmg(const struct room_data *room);
const ex_desc_list &room_get_ex_description(const struct room_data *room);
const ex_desc_list &room_get_ex_description(GameWorld *g, std::optional<room_vnum> room);
spec_proc_func room_get_func(const struct room_data *room);
void room_set_func(GameWorld *g, std::optional<room_vnum> room, spec_proc_func v);
int room_get_geffect(const struct room_data *room);
int room_get_gravity(const struct room_data *room);
int8_t room_get_light(GameWorld *g, std::optional<room_vnum> room);
void room_set_light(GameWorld *g, std::optional<room_vnum> room, int8_t v);
std::string_view room_get_name(const struct room_data *room);
void room_set_name(struct room_data *room, std::string_view v);
std::string_view room_get_name(GameWorld *g, std::optional<room_vnum> room);
void room_set_name(GameWorld *g, std::optional<room_vnum> room, std::string_view v);
room_vnum room_get_number(const struct room_data *room);
void room_set_number(struct room_data *room, room_vnum v);
void room_set_number(GameWorld *g, std::optional<room_vnum> room, room_vnum v);
const id_list &room_get_people(const struct room_data *room);
const id_list &room_get_people(GameWorld *g, std::optional<room_vnum> room);
const std::vector<trig_vnum> &room_get_proto_script(const struct room_data *room);
std::vector<trig_vnum> &room_proto_script(struct room_data *room);
void room_set_proto_script(struct room_data *room, std::vector<trig_vnum> v);
const std::vector<trig_vnum> &room_get_proto_script(GameWorld *g, std::optional<room_vnum> room);
void room_set_proto_script(GameWorld *g, std::optional<room_vnum> room, std::vector<trig_vnum> v);
flag_set<room_flag> &room_get_room_flags(struct room_data *room);
const flag_set<room_flag> &room_get_room_flags(const struct room_data *room);
struct script_data *room_get_script(const struct room_data *room);
void room_set_script(struct room_data *room, struct script_data *v);
struct script_data *room_get_script(GameWorld *g, std::optional<room_vnum> room);
int room_get_sector_type(const struct room_data *room);
void room_set_sector_type(struct room_data *room, int v);
void room_set_sector_type(GameWorld *g, std::optional<room_vnum> room, int v);
int room_get_timed(GameWorld *g, std::optional<room_vnum> room);
void room_set_timed(GameWorld *g, std::optional<room_vnum> room, int v);
struct zone_data *room_get_zone(const struct room_data *room);
void room_set_zone(struct room_data *room, struct zone_data *v);
struct zone_data *room_get_zone(GameWorld *g, std::optional<room_vnum> room);
void room_set_zone(GameWorld *g, std::optional<room_vnum> room, struct zone_data *v);

/* A field's address, for code that fills the field in later or unlinks through it */
struct script_data **room_script_slot(struct room_data *room);
struct script_data **room_script_slot(GameWorld *g, std::optional<room_vnum> room);
ex_desc_list *room_ex_description_slot(struct room_data *room);
std::string *room_description_slot(struct room_data *room);
id_list *room_contents_slot(GameWorld *g, std::optional<room_vnum> room);
id_list *room_people_slot(GameWorld *g, std::optional<room_vnum> room);

/* The room numbered vnum, or null (for none, too). Every room_* lookup here takes "none" as well, as a room that doesn't exist. */
struct room_data *room_of(GameWorld *g, std::optional<room_vnum> vnum);
