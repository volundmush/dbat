/*
 * What the scene files may call (see scene_lang.hpp): the game's functions, the scene kit's helpers, each scene
 * file's own helpers, and the constants. A function must be bound here before a scene file can use it; the loader
 * says which is missing.
 */
#include "scene_lang.hpp"

#include "dbat/act.social.hpp"
#include "scene_kit.hpp"

namespace scene_lang {

namespace {

/* the game's own functions */
void register_game(registry &r)
{
  r.bind<admin_set>("admin_set");
  r.bind<assign_affect>("assign_affect");
  r.bind<char_aff_set>("char_aff_set");
  r.bind<char_set_position>("char_set_position");
  r.bind<char_set_sex>("char_set_sex");
  r.bind<do_gmote>("do_gmote");
  r.bind<do_insult>("do_insult");
  r.bind<static_cast<void (*)(GameWorld *, std::optional<room_vnum>, room_flag, bool)>(room_set_flag)>("room_set_flag");
}

/* scene_kit.hpp's helpers */
void register_kit(registry &r)
{
  r.constant("ARENA", to_value(ARENA));
  r.bind<holding>("holding", -1);
}

} // namespace

registry &scenes_registry()
{
  static registry r = [] {
    registry made;
    register_constants(made);
    register_game(made);
    register_kit(made);
    register_social(made);
    return made;
  }();
  return r;
}

} // namespace scene_lang
