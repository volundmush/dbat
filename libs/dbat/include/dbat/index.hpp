#pragma once
#include "dbat/consts/types.hpp"

/* A prototype's entry in its index: a mob's, an object's or a trigger's, numbered by its family's vnum */
template <typename V> struct basic_index {
  V vnum{};       /* virtual number of this mob/obj/trigger */
  int number{};   /* number of existing units of this mob/obj	*/
  SPECIAL(*func){};

  struct trig_data *proto{}; /* for triggers... the trigger     */
};

using index_data      = basic_index<int>; /* an object's, while its vnums are ints */
using mob_index_data  = basic_index<mob_vnum>;
using trig_index_data = basic_index<trig_vnum>;
