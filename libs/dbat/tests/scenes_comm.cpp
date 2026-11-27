/* Scenes for test_techniques: see scene_kit.hpp. These are act.comm.cpp's. */
#include <array>
#include "scene_kit.hpp"
#include "scene_lang.hpp"

#include "dbat/config.hpp"
#include "dbat/act.comm.hpp"
#include "dbat/interpreter.hpp"

namespace {
  void languages_off(GameWorld *g) { CONFIG_ENABLE_LANGUAGES = false; }

  /* ... speaking a language, known this well */
  void speaks(struct char_data *ch, int language, int skill = 50)
  {
    char_set_skills_base(ch, language, skill);
    char_set_speaking(ch, language);
  }

  /* flag is a pref_flag (an int on a base from before pref_flag) */
  void prefers(GameWorld *g, struct char_data *ch, auto flag) { char_prf_set(g, ch, flag, true); }

  /* ... known by this account name */
  void account(struct char_data *ch, const char *user)
  {
    if (char_get_desc(ch))
      th_account(char_get_desc(ch)).user = user;
  }

  /* ... the victim known as Namek, and the helper as Help */
  void accounts(struct char_data *att, struct char_data *victim)
  {
    account(att, "Me");
    account(victim, "Namek");
    account(cast.helper, "Helper");
  }

  /* ... leading a group of the victim and the helper, with one of them asleep if asked */
  void party(GameWorld *g, struct char_data *att, struct char_data *victim, bool asleep = false)
  {
    group(g, att, victim);
    group(g, att, cast.helper);
    if (asleep)
      char_set_position(cast.helper, POS_SLEEPING);
  }

  /* ... with the victim and helper listening in, this well */
  void listeners(struct char_data *victim, int skill)
  {
    char_set_skills_base(victim, SKILL_LISTEN, skill);
    char_set_skills_base(cast.helper, SKILL_LISTEN, skill);
  }

  struct obj_data *thing(GameWorld *g, struct char_data *ch, const char *name, int type)
  {
    struct obj_data *obj = read_object(g, obj_vnum{70});
    obj_set_name(obj, name);
    obj_set_type_flag(obj, type);
    obj_to_char(g, obj, ch);
    return obj;
  }

  struct obj_data *held(GameWorld *g, struct char_data *ch, const char *name, int type)
  {
    struct obj_data *obj = read_object(g, obj_vnum{70});
    obj_set_name(obj, name);
    obj_set_type_flag(obj, type);
    equip_char(g, ch, obj, WEAR_WIELD2);
    return obj;
  }

  void board_here(GameWorld *g)
  {
    struct obj_data *obj = read_object(g, obj_vnum{70});
    obj_set_name(obj, "board");
    obj_set_type_flag(obj, ITEM_BOARD);
    obj_to_room(g, obj, ARENA);
  }

} // namespace

/* The scenes themselves are in scenes/comm.scenes; these are the helpers they call. */
void scene_lang::register_comm(registry &r)
{
  r.bind<accounts>("accounts");
  r.bind<board_here>("board_here");
  r.bind<held>("held");
  r.bind<languages_off>("languages_off");
  r.bind<listeners>("listeners");
  r.bind<party>("party", false);
  r.bind<prefers<pref_flag>>("prefers");
  r.bind<speaks>("speaks", 50);
  r.bind<thing>("thing");
}
