#pragma once
#include "dbat/consts/types.hpp"

bool copy_object(GameWorld *g, struct obj_data *to, struct obj_data *from);
bool save_objects(GameWorld *g, struct zone_data *vznum);
std::optional<obj_vnum> add_object(GameWorld *g, struct obj_data *, obj_vnum ovnum); /* the vnum, or none if it failed */
std::optional<obj_vnum> delete_object(GameWorld *g, std::optional<obj_vnum>); /* the vnum, or none if there was none */
