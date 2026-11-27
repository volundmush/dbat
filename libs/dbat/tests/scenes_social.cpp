/* Scenes for test_techniques: see scene_kit.hpp. These are act.social.cpp's: the socials (the fixture has only nod),
   gemote, and insult, which no command reaches. */
#include <array>
#include <map>
#include "scene_kit.hpp"
#include "scene_lang.hpp"

#include "dbat/act.comm.hpp"
#include "dbat/act.social.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/social.hpp"

namespace {
  struct social_messg *nod(GameWorld *g) { return &g->soc_mess_list[0]; }

  /* ... nod made into a social of body parts too */
  void bodily(GameWorld *g)
  {
    nod(g)->char_body_found   = "You nod at $N's $t.";
    nod(g)->others_body_found = "$n nods at $N's $t.";
    nod(g)->vict_body_found   = "$n nods at your $t.";
  }

  /* ... nod with this message gone */
  void without(GameWorld *g, social_message social_messg::*text)
  {
    (nod(g)->*text).reset();
  }

  void sexes(struct char_data *att, struct char_data *victim, int a, int v)
  {
    char_set_sex(att, a);
    char_set_sex(victim, v);
  }

} // namespace

/* The scenes themselves are in scenes/social.scenes; these are the helpers they call. */
void scene_lang::register_social(registry &r)
{
  r.bind<nod>("nod");
  r.bind<bodily>("bodily");
  r.bind_fn("without", std::function<void(GameWorld *, std::string)>([](GameWorld *g, std::string field) {
    static const std::map<std::string, social_message social_messg::*> fields = {
        {"char_auto", &social_messg::char_auto},       {"not_found", &social_messg::not_found},
        {"char_obj_found", &social_messg::char_obj_found}, {"char_found", &social_messg::char_found},
        {"others_auto", &social_messg::others_auto}};
    auto it = fields.find(field);
    if (it == fields.end())
      fail("without(): no such message: " + field);
    without(g, it->second);
  }));
  r.bind<sexes>("sexes");
  r.field("min_victim_position", &social_messg::min_victim_position);
  r.field("others_no_arg", &social_messg::others_no_arg);
}


