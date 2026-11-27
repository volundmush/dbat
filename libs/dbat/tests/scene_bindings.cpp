/*
 * What the scene files may call (see scene_lang.hpp): the game's functions, the scene kit's helpers, each scene
 * file's own helpers, and the constants. A function must be bound here before a scene file can use it; the loader
 * says which is missing.
 */
#include "scene_lang.hpp"

/* every game header, so any game function can be bound */
#include "dbat/account.hpp"
#include "dbat/act.attack.hpp"
#include "dbat/act.comm.hpp"
#include "dbat/act.informative.hpp"
#include "dbat/act.item.hpp"
#include "dbat/act.misc.hpp"
#include "dbat/act.movement.hpp"
#include "dbat/act.offensive.hpp"
#include "dbat/act.other.hpp"
#include "dbat/act.social.hpp"
#include "dbat/act.wizard.hpp"
#include "dbat/aedit.hpp"
#include "dbat/affect.hpp"
#include "dbat/affected.hpp"
#include "dbat/alias.hpp"
#include "dbat/args.hpp"
#include "dbat/arrays.hpp"
#include "dbat/assedit.hpp"
#include "dbat/assemblies.hpp"
#include "dbat/auction.hpp"
#include "dbat/ban.hpp"
#include "dbat/boards.hpp"
#include "dbat/broadcast.hpp"
#include "dbat/cedit.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/characters.hpp"
#include "dbat/chargen_draft.hpp"
#include "dbat/class.hpp"
#include "dbat/cmdargs.hpp"
#include "dbat/combat.hpp"
#include "dbat/comm.hpp"
#include "dbat/command.hpp"
#include "dbat/con_states.hpp"
#include "dbat/config.hpp"
#include "dbat/context_help.hpp"
#include "dbat/copyover.hpp"
#include "dbat/db.hpp"
#include "dbat/descriptor.hpp"
#include "dbat/descriptor_utils.hpp"
#include "dbat/dg_event.hpp"
#include "dbat/dg_olc.hpp"
#include "dbat/dg_scripts.hpp"
#include "dbat/disabled.hpp"
#include "dbat/extract.hpp"
#include "dbat/extradesc.hpp"
#include "dbat/feats.hpp"
#include "dbat/fight.hpp"
#include "dbat/fileop.hpp"
#include "dbat/flag_set.hpp"
#include "dbat/format.hpp"
#include "dbat/game_world.hpp"
#include "dbat/gengld.hpp"
#include "dbat/genmob.hpp"
#include "dbat/genobj.hpp"
#include "dbat/genolc.hpp"
#include "dbat/genshp.hpp"
#include "dbat/genwld.hpp"
#include "dbat/genzon.hpp"
#include "dbat/graph.hpp"
#include "dbat/guild.hpp"
#include "dbat/guild_utils.hpp"
#include "dbat/handler.hpp"
#include "dbat/hedit.hpp"
#include "dbat/help.hpp"
#include "dbat/house.hpp"
#include "dbat/hsedit.hpp"
#include "dbat/improved-edit.hpp"
#include "dbat/index.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/iterate.hpp"
#include "dbat/local_limits.hpp"
#include "dbat/log.hpp"
#include "dbat/magic.hpp"
#include "dbat/mail.hpp"
#include "dbat/maputils.hpp"
#include "dbat/medit.hpp"
#include "dbat/mobact.hpp"
#include "dbat/modify.hpp"
#include "dbat/name_table.hpp"
#include "dbat/oasis_copy.hpp"
#include "dbat/oasis_delete.hpp"
#include "dbat/obj_edit.hpp"
#include "dbat/object_records.hpp"
#include "dbat/object_systems.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/objects.hpp"
#include "dbat/objsave.hpp"
#include "dbat/pfdefaults.hpp"
#include "dbat/players.hpp"
#include "dbat/races.hpp"
#include "dbat/random.hpp"
#include "dbat/registry.hpp"
#include "dbat/relocate.hpp"
#include "dbat/reset.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/rooms.hpp"
#include "dbat/screen.hpp"
#include "dbat/search.hpp"
#include "dbat/sedit.hpp"
#include "dbat/ship.hpp"
#include "dbat/shop.hpp"
#include "dbat/shop_utils.hpp"
#include "dbat/social.hpp"
#include "dbat/spec_assign.hpp"
#include "dbat/spec_procs.hpp"
#include "dbat/spell_parser.hpp"
#include "dbat/spells.hpp"
#include "dbat/statedit.hpp"
#include "dbat/stringutils.hpp"
#include "dbat/techniques.hpp"
#include "dbat/tedit.hpp"
#include "dbat/text_files.hpp"
#include "dbat/time.hpp"
#include "dbat/transformations.hpp"
#include "dbat/utils.hpp"
#include "dbat/vehicles.hpp"
#include "dbat/vnum.hpp"
#include "dbat/vnum_lookup.hpp"
#include "dbat/weather.hpp"
#include "dbat/world_audit.hpp"
#include "dbat/world_files.hpp"
#include "dbat/zone_utils.hpp"
#include "dbat/zones.hpp"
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
  r.bind<absorbed_by>("absorbed_by");
  r.bind<add_follower>("add_follower");
  r.bind<ash_burn>("ash_burn");
  r.bind<away>("away", -1);
  r.bind<char_from_room>("char_from_room");
  r.bind<char_get_idnum>("char_get_idnum");
  r.bind<char_get_level>("char_get_level");
  r.bind<char_plr_set>("char_plr_set");
  r.bind<char_prf_set>("char_prf_set");
  r.bind<char_set_accuracy>("char_set_accuracy");
  r.bind<char_set_admlevel>("char_set_admlevel");
  r.bind<char_set_aff_abils_con>("char_set_aff_abils_con");
  r.bind<char_set_aff_abils_dex>("char_set_aff_abils_dex");
  r.bind<char_set_aff_abils_intel>("char_set_aff_abils_intel");
  r.bind<char_set_aff_abils_wis>("char_set_aff_abils_wis");
  r.bind<char_set_alignment>("char_set_alignment");
  r.bind<char_set_arenawatch>("char_set_arenawatch");
  r.bind<char_set_barrier>("char_set_barrier");
  r.bind<char_set_bonuses>("char_set_bonuses");
  r.bind<char_set_class>("char_set_class");
  r.bind<char_set_class_level>("char_set_class_level");
  r.bind<char_set_con_cooldown>("char_set_con_cooldown");
  r.bind<char_set_conditions>("char_set_conditions");
  r.bind<char_set_ddesc>("char_set_ddesc");
  r.bind<char_set_defender>("char_set_defender");
  r.bind<char_set_defending>("char_set_defending");
  r.bind<char_set_drag>("char_set_drag");
  r.bind<char_set_dragged>("char_set_dragged");
  r.bind<char_set_exp>("char_set_exp");
  r.bind<char_set_feature>("char_set_feature");
  r.bind<char_set_fishstate>("char_set_fishstate");
  r.bind<char_set_genome>("char_set_genome");
  r.bind<char_set_gold>("char_set_gold");
  r.bind<char_set_idnum>("char_set_idnum");
  r.bind<char_set_limb_condition>("char_set_limb_condition");
  r.bind<char_set_original>("char_set_original");
  r.bind<char_set_powerattack>("char_set_powerattack");
  r.bind<char_set_practice_points>("char_set_practice_points");
  r.bind<char_set_preference>("char_set_preference");
  r.bind<char_set_race>("char_set_race");
  r.bind<char_set_rbank>("char_set_rbank");
  r.bind<char_set_rp>("char_set_rp");
  r.bind<char_set_skills_base>("char_set_skills_base");
  r.bind<char_to_room>("char_to_room");
  r.bind<command_interpreter>("command_interpreter");
  r.bind<crowded>("crowded");
  r.bind<decCurHealth>("decCurHealth");
  r.bind<decCurKI>("decCurKI");
  r.bind<drained>("drained");
  r.bind<empowered>("empowered");
  r.bind<fireshielded>("fireshielded");
  r.bind<getMaxKI>("getMaxKI");
  r.bind<getMaxPL>("getMaxPL");
  r.bind<grappled_by>("grappled_by", 1);
  r.bind<group>("group");
  r.bind<holding_as>("holding_as", -1);
  r.bind<laden>("laden");
  r.bind<level_exp>("level_exp");
  r.bind<mob_stock>("mob_stock");
  r.bind<moved>("moved");
  r.bind<obj_extra_set>("obj_extra_set");
  r.bind<obj_set_cost>("obj_set_cost");
  r.bind<obj_set_size>("obj_set_size");
  r.bind<obj_set_value>("obj_set_value");
  r.bind<obj_to_char>("obj_to_char");
  r.bind<obj_to_room>("obj_to_room");
  r.bind<off_hand>("off_hand");
  r.bind<read_mobile>("read_mobile");
  r.bind<read_object>("read_object");
  r.bind<room_set_geffect>("room_set_geffect");
  r.bind<static_cast<void (*)(GameWorld *, std::optional<room_vnum>, int)>(room_set_sector_type)>("room_set_sector_type");
  r.bind<room_stock>("room_stock");
  r.bind<set_fighting>("set_fighting");
  r.bind<stock>("stock");
  r.bind<surrounded>("surrounded", 0, value{}, "door");
  r.bind<thing_here>("thing_here", value{});
  r.bind<tired>("tired");
  r.bind<wearing>("wearing", -1);
  r.bind<wield>("wield", WEAR_WIELD1, value{});
  r.bind<char_get_equipment>("char_get_equipment");
  r.bind<char_mob_set>("char_mob_set");
  r.bind<char_set_charge>("char_set_charge");
  r.bind<char_set_combine>("char_set_combine");
  r.bind<char_set_con_sdcooldown>("char_set_con_sdcooldown");
  r.bind<char_set_grap>("char_set_grap");
  r.bind<char_set_grappled>("char_set_grappled");
  r.bind<char_set_grappling>("char_set_grappling");
  r.bind<char_set_health>("char_set_health");
  r.bind<char_set_speedboost>("char_set_speedboost");
  r.bind<decCurST>("decCurST");
  r.bind<defends>("defends");
  r.bind<dual>("dual", 100);
  r.bind<getCurKI>("getCurKI");
  r.bind<getCurST>("getCurST");
  r.bind<get_char_room_vis>("get_char_room_vis");
  r.bind<missile>("missile", TYPE_SLASH - TYPE_HIT, MATERIAL_STEEL, value{});
  r.bind<obj_set_type_flag>("obj_set_type_flag");
  r.bind<restoreLF>("restoreLF");
  r.bind<restoreVitals>("restoreVitals");
  r.bind<room_set_gravity>("room_set_gravity");
  r.bind<throw_ready>("throw_ready");
  r.bind<two_handed>("two_handed");
  r.bind<carries_as>("carries_as", "item70 tool");
  r.bind<char_get_in_room>("char_get_in_room");
  r.bind<char_get_name>("char_get_name");
  r.bind<char_is_npc>("char_is_npc");
  r.bind<char_set_skill_slots>("char_set_skill_slots");
  r.bind<gardening>("gardening", obj_vnum{250});
  r.bind<planters>("planters");
  r.bind<static_cast<decltype(room_people(nullptr, std::optional<room_vnum>{})) (*)(GameWorld *, std::optional<room_vnum>)>(room_people)>("room_people");
  r.bind<save_char>("save_char");
  r.bind<char_adm_set>("char_adm_set");
  r.bind<char_get_height>("char_get_height");
  r.bind<char_get_id>("char_get_id");
  r.bind<char_get_speedi>("char_get_speedi");
  r.bind<char_get_weight>("char_get_weight");
  r.bind<char_gold_carry>("char_gold_carry");
  r.bind<char_set_absorbs>("char_set_absorbs");
  r.bind<char_set_aura>("char_set_aura");
  r.bind<char_set_baseki>("char_set_baseki");
  r.bind<char_set_basepl>("char_set_basepl");
  r.bind<char_set_blocked>("char_set_blocked");
  r.bind<char_set_blocks>("char_set_blocks");
  r.bind<char_set_boosts>("char_set_boosts");
  r.bind<char_set_carried_by>("char_set_carried_by");
  r.bind<char_set_carrying>("char_set_carrying");
  r.bind<char_set_eavesdir>("char_set_eavesdir");
  r.bind<char_set_fury>("char_set_fury");
  r.bind<char_set_height>("char_set_height");
  r.bind<char_set_kaioken>("char_set_kaioken");
  r.bind<char_set_linker>("char_set_linker");
  r.bind<char_set_listenroom>("char_set_listenroom");
  r.bind<char_set_majinize>("char_set_majinize");
  r.bind<char_set_majinizer>("char_set_majinizer");
  r.bind<char_set_mindlink>("char_set_mindlink");
  r.bind<char_set_real_abils_cha>("char_set_real_abils_cha");
  r.bind<char_set_real_abils_dex>("char_set_real_abils_dex");
  r.bind<char_set_real_abils_intel>("char_set_real_abils_intel");
  r.bind<char_set_real_abils_str>("char_set_real_abils_str");
  r.bind<char_set_starphase>("char_set_starphase");
  r.bind<char_set_suppression>("char_set_suppression");
  r.bind<char_set_upgrade>("char_set_upgrade");
  r.bind<char_set_voice>("char_set_voice");
  r.bind<char_set_weight>("char_set_weight");
  r.bind<char_set_wimp_level>("char_set_wimp_level");
  r.bind<decCurLF>("decCurLF");
  r.bind<dragon_balls>("dragon_balls", 0);
  r.bind<enchanted>("enchanted");
  r.bind<equip_char>("equip_char");
  r.bind<exit_to>("exit_to", "");
  r.bind<getBasePL>("getBasePL");
  r.bind<getCurLF>("getCurLF");
  r.bind<getCurPL>("getCurPL");
  r.bind<getMaxLF>("getMaxLF");
  r.bind<getMaxPLTrans>("getMaxPLTrans");
  r.bind<getMaxST>("getMaxST");
  r.bind<incCurLF>("incCurLF");
  r.bind<medical_stock>("medical_stock");
  r.bind<obj_from_char>("obj_from_char");
  r.bind<obj_set_name>("obj_set_name");
  r.bind<obj_set_weight>("obj_set_weight");
  r.bind<renumber>("renumber");
  r.bind<repair_model>("repair_model");
  r.bind<static_cast<struct room_direction_data *(*)(GameWorld *, std::optional<room_vnum>, int)>(room_get_dir_option)>("room_get_dir_option");
  r.bind<room_set_light>("room_set_light");
  r.bind<scouter_on>("scouter_on", value{}, 0);
  r.bind<sense_memory_write>("sense_memory_write");
  r.bind<telepath>("telepath", true);
  r.bind<char_get_alias>("char_get_alias");
  r.bind<char_set_last_tell>("char_set_last_tell");
  r.bind<char_set_spam>("char_set_spam");
  r.bind<isname>("isname");
  r.bind<obj_set_action_description>("obj_set_action_description");
  r.bind<do_gen_comm>("do_gen_comm");
  r.bind<do_page>("do_page");
  r.bind<do_respond>("do_respond");
  r.bind<do_write>("do_write");
  r.bind<carry_drop>("carry_drop");
  r.bind<char_set_rdisplay>("char_set_rdisplay");
  r.bind<char_set_sits>("char_set_sits");
  r.bind<char_set_size>("char_set_size");
  r.bind<char_set_sleeptime>("char_set_sleeptime");
  r.bind<decCurHealthPercent>("decCurHealthPercent");
  r.bind<handle_teleport>("handle_teleport");
  r.bind<obj_aff_set>("obj_aff_set");
  r.bind<obj_set_kicharge>("obj_set_kicharge");
  r.bind<obj_set_sitting>("obj_set_sitting");
  r.bind<obj_set_user>("obj_set_user");
  r.bind<obj_wear_set>("obj_wear_set");
  r.bind<static_cast<struct zone_data *(*)(GameWorld *, std::optional<room_vnum>)>(room_get_zone)>("room_get_zone");
  r.bind<zone_set_flag>("zone_set_flag");
  r.bind<do_land>("do_land");
  r.bind<do_move>("do_move");
  r.bind<do_rest>("do_rest");
  r.bind<do_sit>("do_sit");
  r.bind<do_sleep>("do_sleep");
  r.bind<do_stand>("do_stand");
  r.bind<affect_total>("affect_total");
  r.bind<before_shenron>("before_shenron", 0);
  r.bind<char_get_desc>("char_get_desc");
  r.bind<char_set_aff_abils_str>("char_set_aff_abils_str");
  r.bind<char_set_altitude>("char_set_altitude");
  r.bind<char_set_asb>("char_set_asb");
  r.bind<char_set_backstabcool>("char_set_backstabcool");
  r.bind<char_set_basest>("char_set_basest");
  r.bind<char_set_combatexpertise>("char_set_combatexpertise");
  r.bind<char_set_dcount>("char_set_dcount");
  r.bind<char_set_distfea>("char_set_distfea");
  r.bind<char_set_droom>("char_set_droom");
  r.bind<char_set_forgetcount>("char_set_forgetcount");
  r.bind<char_set_forgeting>("char_set_forgeting");
  r.bind<char_set_invis_level>("char_set_invis_level");
  r.bind<char_set_lastpl>("char_set_lastpl");
  r.bind<char_set_mimic>("char_set_mimic");
  r.bind<char_set_raw_lifebonus>("char_set_raw_lifebonus");
  r.bind<char_set_real_abils_con>("char_set_real_abils_con");
  r.bind<char_set_real_abils_wis>("char_set_real_abils_wis");
  r.bind<char_set_regen>("char_set_regen");
  r.bind<char_set_relax_count>("char_set_relax_count");
  r.bind<char_set_trainagl>("char_set_trainagl");
  r.bind<char_set_traincon>("char_set_traincon");
  r.bind<char_set_trainint>("char_set_trainint");
  r.bind<char_set_trainspd>("char_set_trainspd");
  r.bind<char_set_trainstr>("char_set_trainstr");
  r.bind<char_set_trainwis>("char_set_trainwis");
  r.bind<creates>("creates", 0, 0);
  r.bind<desc_set_connected>("desc_set_connected");
  r.bind<exercises>("exercises", 0);
  r.bind<focuses>("focuses");
  r.bind<lasting>("lasting");
  r.bind<obj_set_scoutfreq>("obj_set_scoutfreq");
  r.bind<the_dead>("the_dead", "");
  r.bind<to_lift>("to_lift", 1);
  r.bind<trains>("trains", 0.3);
  r.bind<with_sensei>("with_sensei", true);
  r.bind<add_history>("add_history");
  r.bind<affect_to_char>("affect_to_char");
  r.bind<at_duel_table>("at_duel_table");
  r.bind<char_inventory>("char_inventory");
  r.bind<char_set_eye>("char_set_eye");
  r.bind<char_set_hairc>("char_set_hairc");
  r.bind<char_set_hairl>("char_set_hairl");
  r.bind<char_set_hairs>("char_set_hairs");
  r.bind<char_set_moltexp>("char_set_moltexp");
  r.bind<char_set_moltlevel>("char_set_moltlevel");
  r.bind<char_set_radar1>("char_set_radar1");
  r.bind<char_set_radar2>("char_set_radar2");
  r.bind<char_set_radar3>("char_set_radar3");
  r.bind<char_set_skills_perf>("char_set_skills_perf");
  r.bind<char_set_skin>("char_set_skin");
  r.bind<described>("described");
  r.bind<extract_obj>("extract_obj");
  r.bind<longer_help_table>("longer_help_table");
  r.bind<obj_ex_description_slot>("obj_ex_description_slot");
  r.bind<obj_get_name>("obj_get_name");
  r.bind<obj_get_vnum>("obj_get_vnum");
  r.bind<obj_set_posted_to>("obj_set_posted_to");
  r.bind<obj_set_short_description>("obj_set_short_description");
  r.bind<obj_to_obj>("obj_to_obj");
  r.bind<player_named>("player_named");
  r.bind<restricted_help_table>("restricted_help_table");
  r.bind<static_cast<decltype(room_contents(nullptr, std::optional<room_vnum>{})) (*)(GameWorld *, std::optional<room_vnum>)>(room_contents)>("room_contents");
  r.bind<room_ex_description_slot>("room_ex_description_slot");
  r.bind<room_of>("room_of");
  r.bind<static_cast<void (*)(GameWorld *, std::optional<room_vnum>, int, struct room_direction_data *)>(room_set_dir_option)>("room_set_dir_option");
  r.bind<room_set_dmg>("room_set_dmg");
  r.bind<toplist_of>("toplist_of");
  r.bind<char_get_player_specials>("char_get_player_specials");
  r.bind<char_set_alias>("char_set_alias");
  r.bind<char_set_desc>("char_set_desc");
  r.bind<char_set_freeze_level>("char_set_freeze_level");
  r.bind<char_set_ldesc>("char_set_ldesc");
  r.bind<char_set_sdesc>("char_set_sdesc");
  r.bind<copyover_check>("copyover_check");
  r.bind<each_desc>("each_desc");
  r.bind<game_now>("game_now");
  r.bind<static_cast<struct char_data *(*)(GameWorld *, mob_vnum)>(mob_proto_of)>("mob_proto_of");
  r.bind<static_cast<struct obj_data *(*)(GameWorld *, obj_vnum)>(obj_proto_of)>("obj_proto_of");
  r.bind<obj_set_level>("obj_set_level");
  r.bind<obj_set_lload>("obj_set_lload");
  r.bind<pindex_set_flag>("pindex_set_flag");
  r.bind<static_cast<int (*)(const char *)>(::remove)>("remove");
  r.bind<static_cast<void (*)(GameWorld *, std::optional<room_vnum>, std::string_view)>(room_set_description)>("room_set_description");
  r.bind<do_switch>("do_switch");
  r.bind<do_breath>("do_breath");
  r.bind<do_ram>("do_ram");
  r.bind<do_strike>("do_strike");
  r.bind<assemblyAddComponent>("assemblyAddComponent");
  r.bind<assemblyCreate>("assemblyCreate");
  r.bind<auction_obj>("auction_obj");
  r.bind<auction_set_buyer>("auction_set_buyer");
  r.bind<char_body_set>("char_body_set");
  r.bind<char_get_aff_abils_str>("char_get_aff_abils_str");
  r.bind<char_set_foodr>("char_set_foodr");
  r.bind<create_money>("create_money");
  r.bind<getEffMaxPL>("getEffMaxPL");
  r.bind<getMaxCarryWeight>("getMaxCarryWeight");
  r.bind<stop_auction>("stop_auction");
}

/* the world's own fields that scenes set, by their path: world.time_info.day = 3 */
#define WORLD_FIELD(path) \
  r.field_fn<GameWorld>(#path, [](GameWorld &w, const value &v) { w.path = from_value<std::remove_cvref_t<decltype(w.path)>>(v); })

void register_world(registry &r)
{
  WORLD_FIELD(DRAGONR);
  WORLD_FIELD(EDRAGON_uid);
  WORLD_FIELD(INTERESTTIME);
  WORLD_FIELD(MAJIN_ALLOWED);
  WORLD_FIELD(NEWSUPDATE);
  WORLD_FIELD(SHENRON);
  WORLD_FIELD(boot_time);
  WORLD_FIELD(circle_restrict);
  WORLD_FIELD(config_info.advance.allow_multiclass);
  WORLD_FIELD(config_info.play.disp_closed_doors);
  WORLD_FIELD(config_info.play.enable_compression);
  WORLD_FIELD(config_info.play.level_can_shout);
  WORLD_FIELD(config_info.play.tunnel_size);
  WORLD_FIELD(config_info.room_nums.donation_room_1);
  WORLD_FIELD(config_info.room_nums.donation_room_2);
  WORLD_FIELD(config_info.room_nums.donation_room_3);
  WORLD_FIELD(copyover_timer);
  WORLD_FIELD(curbid);
  WORLD_FIELD(time_info.day);
  WORLD_FIELD(time_info.hours);
  WORLD_FIELD(weather_info.change);
  WORLD_FIELD(weather_info.sky);
}

/* scene_kit.hpp's helpers */
void register_kit(registry &r)
{
  r.field("exit_info", &room_direction_data::exit_info);
  r.field("keyword", &room_direction_data::keyword);
  r.field("dclock", &room_direction_data::dclock);
  r.field("dcskill", &room_direction_data::dcskill);
  r.field("dcmove", &room_direction_data::dcmove);
  r.field("min_level", &zone_data::min_level);
  r.field("snooping", &descriptor_data::snooping);
  r.field("location", &obj_affected_type::location);
  r.field("modifier", &obj_affected_type::modifier);
  r.field("character", &descriptor_data::character);
  r.field("poofin", &player_special_data::poofin);
  r.field("poofout", &player_special_data::poofout);
  r.field("snoop_by", &descriptor_data::snoop_by);
  r.field("type", &affected_type::type);
  r.field("duration", &affected_type::duration);
  r.field("modifier", &affected_type::modifier);
  r.field("location", &affected_type::location);
  r.field("bitvector", &affected_type::bitvector);
  r.field("max_level", &zone_data::max_level);
  r.constant("ARENA", to_value(ARENA));
  r.constant("std::nullopt", value{});
  r.constant("NO_ROOM", value{});
  /* range(a, b): a, a + 1, ... b - 1, for a for */
  r.bind_fn("range", std::function<value(long long, long long)>([](long long from, long long to) {
    auto items = std::make_shared<std::vector<value>>();
    for (long long i = from; i < to; i++)
      items->push_back(i);
    return value(list_value{std::move(items)});
  }));
  r.bind<holding>("holding", -1);
  r.bind<others_of>("others_of");
  r.bind<snoop_first>("snoop_first");
  r.bind<first_named>("first_named");
  r.bind<first_vnum>("first_vnum");
  r.bind<is_snooped>("is_snooped");
  r.bind<desc_character>("desc_character");
  r.bind<clear_help_table>("clear_help_table");
  r.bind<room_described>("room_described");
  r.bind<player_index>("player_index");
  r.bind<affect_of>("affect_of");
  r.bind<first_obj_in>("first_obj_in");
  r.bind<first_carried>("first_carried");
  r.bind<clear_arena>("clear_arena", value{});
  r.bind<fresh_affect>("fresh_affect");
  r.bind<th_type>("th_type");
  /* cont_value(flag, ...): any number of container flags */
  r.bind_raw("cont_value", 1, 8, [](GameWorld *, std::span<const value> flags) {
    flag_set<container_flag> set;
    for (const value &f : flags)
      set.set(from_value<container_flag>(f));
    return to_value(static_cast<int>(set.word(0)));
  });
}

} // namespace

registry &scenes_registry()
{
  static registry r = [] {
    registry made;
    register_constants(made);
    register_game(made);
    register_world(made);
    register_kit(made);
    made.set_scope("social");
    register_social(made);
    made.set_scope("items");
    register_items(made);
    made.set_scope("wizard");
    register_wizard(made);
    made.set_scope("informative");
    register_informative(made);
    made.set_scope("dispatchers");
    register_dispatchers(made);
    made.set_scope("movement");
    register_movement(made);
    made.set_scope("comm");
    register_comm(made);
    made.set_scope("other");
    register_other(made);
    made.set_scope("items_wizard");
    register_items_wizard(made);
    made.set_scope("offense");
    register_offense(made);
    made.set_scope("misc");
    register_misc(made);
    made.set_scope("");
    return made;
  }();
  return r;
}

} // namespace scene_lang
