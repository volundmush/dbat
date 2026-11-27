/* Scenes for test_techniques: see scene_kit.hpp */
#include <array>
#include "scene_kit.hpp"
#include "scene_lang.hpp"

#include "dbat/act.wizard.hpp"
#include "dbat/consts/adminflags.hpp"
#include "dbat/consts/zoneflags.hpp"
#include "dbat/descriptor_utils.hpp"
#include "dbat/fileop.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/players.hpp"
#include "dbat/zone_utils.hpp"

namespace {
  /* ... an immortal of this level, with the powers it brings */
  void imm(GameWorld *g, struct char_data *att, int level = ADMLVL_IMPL)
  {
    admin_set(g, att, level);
  }

  /* ... with this as the news file */
  void news_file(const char *text)
  {
    if (FILE *fl = fopen("text/news", "w")) {
      fputs(text, fl);
      fclose(fl);
    }
  }

  constexpr const char *NEWS = "#1 First news\nThe first.\nThe first.\nTHE FIRST.\nAnd more.\n#2 Second news\nThe second.\n#x Broken\nNothing.\n#3 Third\nThe third.\n";

  /* ... with a lockout file of these names, or of count made up ones, or none */
  void lockout_file(std::vector<const char *> names, int count = 0)
  {
    std::optional<std::string> path = player_path(INTRO_FILE, "lockout");
    if (!path)
      return;
    const char *fname = path->c_str();
    remove(fname);
    if (names.size() == 0 && count < 0)
      return;
    if (FILE *fl = fopen(fname, "w")) {
      for (const char *name : names)
        fprintf(fl, "%s\n", name);
      for (int i = 0; i < count; i++)
        fprintf(fl, "Locked%d\n", i);
      fclose(fl);
    }
  }

  /* ... with a user file for this account name, which ch plays unless asked */
  void account_named(GameWorld *g, struct char_data *ch, const char *user, bool playing = true)
  {
    struct descriptor_data *d = char_get_desc(ch);
    th_account(d).user        = user;
    th_save_account(g, d);
    if (!playing)
      th_account(d).user.clear();
  }

  /* ... carrying something one of a kind, with no prototype */
  struct obj_data *one_of_a_kind(GameWorld *g, struct char_data *att)
  {
    struct obj_data *obj = create_obj(g);
    set_vnum_or_none(obj->item_number, -1);
    obj_set_in_room(obj, NO_ROOM);
    obj_set_name(obj, "head");
    obj_set_short_description(obj, "a bloody head");
    obj_set_type_flag(obj, ITEM_OTHER);
    obj_wear_set(obj, wear_flag::take, true);
    add_unique_id(g, obj);
    obj_to_char(g, obj, att);
    return obj;
  }

  /* ... a thing here of this type, for stat to show */
  struct obj_data *typed(GameWorld *g, struct char_data *att, int type)
  {
    struct obj_data *obj = holding(g, att, "thing", type);
    for (int i = 0; i < 12; i++)
      obj_set_value(obj, i, i == 6 || i == 7 || i == 8 ? 0 : 1);
    return obj;
  }

  void seated_on(struct char_data *ch, struct obj_data *seat)
  {
    char_set_sits(ch, seat);
    obj_set_sitting(seat, ch);
  }

  struct char_data *the_dummy(GameWorld *g)
  {
    for (char_data *c : room_people(g, ARENA))
      if (char_is_npc(c) && isname("dummy", char_get_alias(c)))
        return c;
    return nullptr;
  }

  /* flag is a zone_flag (an int on a base from before zone_flag) */
  void flag_zone(GameWorld *g, room_vnum room, auto flag)
  {
    zone_set_flag(room_get_zone(g, room), flag, true);
  }

  void key_exit(GameWorld *g, int key)
  {
    exit_to(g, NORTH, room_vnum{300});
    set_vnum_or_none(room_get_dir_option(g, ARENA, NORTH)->key, key);
    room_get_dir_option(g, ARENA, NORTH)->keyword = "door";
  }

} // namespace

/* The scenes themselves are in scenes/wizard.scenes; these are the helpers they call. */
void scene_lang::register_wizard(registry &r)
{
  r.constant("NEWS", to_value(NEWS));
  r.bind<account_named>("account", true);
  r.bind<flag_zone<zone_flag>>("flag_zone");
  r.bind<imm>("imm", ADMLVL_IMPL);
  r.bind<key_exit>("key_exit");
  r.bind<lockout_file>("lockout_file", 0);
  r.bind<news_file>("news_file");
  r.bind<one_of_a_kind>("one_of_a_kind");
  r.bind<the_dummy>("the_dummy");
  r.bind<seated_on>("seated_on");
  r.bind<typed>("typed");
}
