#pragma once
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <memory>
#include <optional>
#include <ranges>
#include <type_traits>
#include <utility>
#include <vector>

#include "dbat/character_utils.hpp"
#include "dbat/characters.hpp"
#include "dbat/descriptor.hpp"
#include "dbat/dg_scripts.hpp"
#include "dbat/game_world.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/room_utils.hpp"

/*
 * Walking the game's entities. Include this from .cpp files only, as it includes game_world.hpp.
 *
 *   for (char_data *ch : room_people(g, room)) { ... }
 *   room_people_each(g, room, [&](char_data *ch) { ...; return true; });  (false stops; a void lambda never stops)
 *
 * Each range takes a snapshot of its members when the loop starts, then visits them in order, skipping any that has
 * been destroyed, or is no longer where it was, by the time its turn comes. Members added during the loop are not
 * visited. So a loop may extract, move or create entities freely, including the ones it hasn't reached yet. How the
 * snapshot is taken is private to this file, so that the way entities are stored can change without touching a loop.
 *
 * Each range is a std::ranges::input_range, so the standard algorithms and views work on it:
 *
 *   auto awake = std::ranges::count_if(room_people(g, room), [](char_data *ch) { return AWAKE(ch); });
 *   for (char_data *ch : room_people(g, room) | std::views::filter(is_player)) { ... }
 *
 * An algorithm that hands back an iterator (find_if and the like) can't be given a range made on the spot, since the
 * snapshot is gone when it returns; find_first() is for that.
 */

namespace dbat_iter {

/* Where an object is. An object is still in the list being walked if this hasn't changed. */
struct obj_place {
  std::optional<room_vnum> room{};
  long carried_by{}, worn_by{}, in_obj{};
  bool operator==(const obj_place &) const = default;
};

inline obj_place place_of(const obj_data *o)
{
  const char_data *carrier = obj_get_carried_by(o), *wearer = obj_get_worn_by(o);
  const obj_data *container = obj_get_in_obj(o);
  return {obj_get_in_room(o), carrier ? char_get_id(carrier) : 0, wearer ? char_get_id(wearer) : 0,
          container ? obj_get_id(container) : 0};
}

/* The members of a list as they were when it was taken: each one's id, and where it was. */
template <typename T, typename Key, typename Resolve, typename Where> class snapshot {
  struct entry {
    long id{};
    Key key{};
  };
  std::vector<entry> entries_;
  Resolve resolve_; /* id -> entity, or null if it no longer exists */
  Where where_;     /* entity -> where it is now, compared with the key it was taken with */

public:
  snapshot(Resolve resolve, Where where) : resolve_(std::move(resolve)), where_(std::move(where)) {}
  snapshot(snapshot &&) = default;
  /* Lambdas that capture can't be assigned, but a view of a snapshot made on the spot needs it moved into place. */
  snapshot &operator=(snapshot &&other) noexcept
  {
    if (this != &other) {
      std::destroy_at(this);
      std::construct_at(this, std::move(other));
    }
    return *this;
  }
  void add(long id, Key key) { entries_.push_back({id, key}); }

  class iterator {
    const snapshot *s_{};
    std::size_t i_{};
    T *current_{};

    void settle()
    {
      for (; i_ < s_->entries_.size(); ++i_) {
        const entry &e = s_->entries_[i_];
        if ((current_ = s_->resolve_(e.id)) && s_->where_(current_) == e.key)
          return;
      }
      current_ = nullptr;
    }

  public:
    using value_type      = T *;
    using difference_type = std::ptrdiff_t;

    iterator() = default;
    iterator(const snapshot *s, std::size_t i) : s_(s), i_(i) { settle(); }
    T *operator*() const { return current_; }
    iterator &operator++()
    {
      ++i_;
      settle();
      return *this;
    }
    void operator++(int) { ++*this; }
    bool operator==(const iterator &other) const { return i_ == other.i_; }
  };

  iterator begin() const { return {this, 0}; }
  iterator end() const { return {this, entries_.size()}; }
};

template <typename T, typename Key, typename Resolve, typename Where> auto make_snapshot(Resolve resolve, Where where)
{
  return snapshot<T, Key, Resolve, Where>(std::move(resolve), std::move(where));
}

inline auto char_snapshot(GameWorld *g)
{
  return make_snapshot<char_data, std::optional<room_vnum>>([g](long id) { return char_by_id(g, id); },
                                             [](const char_data *ch) { return char_get_in_room(ch); });
}

inline auto obj_snapshot(GameWorld *g)
{
  return make_snapshot<obj_data, obj_place>([g](long id) { return obj_by_id(g, id); }, place_of);
}

static_assert(std::ranges::viewable_range<decltype(char_snapshot(nullptr))>);
static_assert(std::ranges::viewable_range<decltype(obj_snapshot(nullptr))>);

/* The characters in list, which must be one room's people. */
inline auto chars_in_room_list(GameWorld *g, const id_list &list)
{
  auto s = char_snapshot(g);
  list.each([&](long id) {
    if (const char_data *ch = char_by_id(g, id))
      s.add(id, char_get_in_room(ch));
  });
  return s;
}

/* The objects in list: a room's contents, an inventory or a container's. */
inline auto objs_in_content_list(GameWorld *g, const id_list &list)
{
  auto s = obj_snapshot(g);
  list.each([&](long id) {
    if (const obj_data *o = obj_by_id(g, id))
      s.add(id, place_of(o));
  });
  return s;
}

template <typename Fn, typename T> bool call_each(Fn &fn, T *x)
{
  if constexpr (std::is_void_v<std::invoke_result_t<Fn &, T *>>) {
    fn(x);
    return true;
  } else
    return fn(x);
}

template <typename Range, typename Fn> bool each(Range &&range, Fn &fn)
{
  for (auto *x : range)
    if (!call_each(fn, x))
      return false;
  return true;
}

} // namespace dbat_iter

/* Every character in the game, NPCs and players alike. */
inline auto each_char(GameWorld *g)
{
  auto s = dbat_iter::make_snapshot<char_data, int>([g](long id) { return char_by_id(g, id); },
                                                   [](const char_data *) { return 0; });
  g->characters.visit([&s](long id, const auto *) { s.add(id, 0); });
  return s;
}

/* Every object in the game, wherever it is. */
inline auto each_obj(GameWorld *g)
{
  auto s = dbat_iter::make_snapshot<obj_data, int>([g](long id) { return obj_by_id(g, id); },
                                                  [](const obj_data *) { return 0; });
  g->objects.visit([&s](long id, const auto *) { s.add(id, 0); });
  return s;
}

/* Everyone in g->combat_list or g->affect_list, newest first; one who has left it by their turn is passed over. These
 * are found through the list itself, not by id: a player at the menu is unregistered, but their affects still wear
 * off. free_char() takes everyone out of both lists. */
inline auto each_member_of(const id_table<char_data> *list)
{
  auto s = dbat_iter::make_snapshot<char_data, int>([list](long id) { return list->find(id); },
                                                    [](const char_data *) { return 0; });
  list->visit([&s](long id, const char_data *) { s.add(id, 0); });
  return s;
}
inline auto each_fighting(GameWorld *g) { return each_member_of(&g->combat_list); }
inline auto each_affected(GameWorld *g) { return each_member_of(&g->affect_list); }

/* Every connection, playing or not. */
inline auto each_desc(GameWorld *g)
{
  auto s = dbat_iter::make_snapshot<descriptor_data, int>([g](long num) { return g->descriptors.find(num); },
                                                          [](const descriptor_data *) { return 0; });
  g->descriptors.visit([&s](long num, const descriptor_data *) { s.add(num, 0); });
  return s;
}

/* The characters in a room. */
inline auto room_people(GameWorld *g, std::optional<room_vnum> room)
{
  return dbat_iter::chars_in_room_list(g, room_get_people(g, room));
}

/* The objects lying in a room. */
inline auto room_contents(GameWorld *g, std::optional<room_vnum> room)
{
  return dbat_iter::objs_in_content_list(g, room_get_contents(g, room));
}

/* The same, for code holding the room itself */
inline auto room_people(GameWorld *g, const room_data *room)
{
  static const id_list none;
  return dbat_iter::chars_in_room_list(g, room ? room_get_people(room) : none);
}
inline auto room_contents(GameWorld *g, const room_data *room)
{
  static const id_list none;
  return dbat_iter::objs_in_content_list(g, room ? room_get_contents(room) : none);
}

/* What a character carries, not what it wears. */
inline auto char_inventory(GameWorld *g, const char_data *ch)
{
  return dbat_iter::objs_in_content_list(g, char_get_inventory(ch));
}

/* What is inside a container. */
inline auto obj_contents(GameWorld *g, const obj_data *obj)
{
  return dbat_iter::objs_in_content_list(g, obj_get_contains(obj));
}

/* The objects in list: any of the three lists above, for code that is handed one. */
inline auto obj_list(GameWorld *g, const id_list &list)
{
  return dbat_iter::objs_in_content_list(g, list);
}

/* The characters in list, which must be a room's people, for code that is handed one. */
inline auto char_list(GameWorld *g, const id_list &list)
{
  return dbat_iter::chars_in_room_list(g, list);
}

/* The list obj is in: a room's contents, an inventory or a container's; null if it is in none (worn, or nowhere). */
inline const id_list *list_of(GameWorld *g, const obj_data *obj)
{
  if (obj_get_in_room(obj))
    return &room_get_contents(g, obj_get_in_room(obj));
  if (const char_data *carrier = obj_get_carried_by(obj))
    return &char_get_inventory(carrier);
  if (const obj_data *container = obj_get_in_obj(obj))
    return &obj_get_contains(container);
  return nullptr;
}

/* What follows obj in the list it is in, newest first, or ch among the people in its room, as the old next_content
 * and next_in_room did; null at the end. */
inline obj_data *obj_next_in_list(GameWorld *g, const obj_data *obj)
{
  const id_list *list = list_of(g, obj);
  long next           = list ? list->after(obj_get_id(obj)) : 0;
  return next ? obj_by_id(g, next) : nullptr;
}
inline char_data *char_next_in_room(GameWorld *g, const char_data *ch)
{
  long next = room_get_people(g, char_get_in_room(ch)).after(char_get_id(ch));
  return next ? char_by_id(g, next) : nullptr;
}

/* The members of list from start on, newest first: what the old linked lists gave by following start. If start isn't
 * a member, just start. */
inline auto obj_list_from(GameWorld *g, const id_list &list, obj_data *start)
{
  auto s = dbat_iter::obj_snapshot(g);
  if (!start)
    return s;
  if (!list.contains(obj_get_id(start))) {
    s.add(obj_get_id(start), dbat_iter::place_of(start));
    return s;
  }
  bool on = false;
  list.each([&](long id) {
    on = on || id == obj_get_id(start);
    if (const obj_data *o = on ? obj_by_id(g, id) : nullptr)
      s.add(id, dbat_iter::place_of(o));
  });
  return s;
}
inline auto char_list_from(GameWorld *g, const id_list &list, char_data *start)
{
  auto s = dbat_iter::char_snapshot(g);
  if (!start)
    return s;
  bool on = false;
  list.each([&](long id) {
    on = on || id == char_get_id(start);
    if (const char_data *ch = on ? char_by_id(g, id) : nullptr)
      s.add(id, char_get_in_room(ch));
  });
  return s;
}

/* The newest member of a list, as the head of the old linked lists was, or null if it is empty. */
inline obj_data *first_obj(GameWorld *g, const id_list &list) { return list ? obj_by_id(g, list.newest()) : nullptr; }
inline char_data *first_char(GameWorld *g, const id_list &list) { return list ? char_by_id(g, list.newest()) : nullptr; }

/* The characters following ch. */
inline auto char_followers(GameWorld *g, const char_data *ch)
{
  auto master_id = [g](const char_data *f) {
    const char_data *m = char_get_master(g, f);
    return m ? static_cast<long>(char_get_id(m)) : 0L;
  };
  auto s = dbat_iter::make_snapshot<char_data, long>([g](long id) { return char_by_id(g, id); }, master_id);
  char_get_followers(ch).each([&](long id) {
    if (const char_data *f = char_by_id(g, id))
      s.add(id, master_id(f));
  });
  return s;
}

/* How many members range has. */
template <typename Range> std::size_t count_members(Range &&range)
{
  std::size_t n = 0;
  for ([[maybe_unused]] auto *x : range)
    n++;
  return n;
}

/* The first member of range for which pred is true, or null. */
template <typename Range, typename Pred> auto find_first(Range &&range, Pred &&pred) -> decltype(*range.begin())
{
  for (auto *x : range)
    if (pred(x))
      return x;
  return nullptr;
}

/* The same, as closures: fn(entity) returns false to stop, or returns nothing to see them all. Each returns false if
 * fn stopped it. */
template <typename Fn> bool char_iter_all(GameWorld *g, Fn &&fn) { return dbat_iter::each(each_char(g), fn); }
template <typename Fn> bool obj_iter_all(GameWorld *g, Fn &&fn) { return dbat_iter::each(each_obj(g), fn); }
template <typename Fn> bool desc_iter_all(GameWorld *g, Fn &&fn) { return dbat_iter::each(each_desc(g), fn); }
template <typename Fn>
bool room_people_each(GameWorld *g, std::optional<room_vnum> room, Fn &&fn)
{
  return dbat_iter::each(room_people(g, room), fn);
}
template <typename Fn>
bool room_contents_each(GameWorld *g, std::optional<room_vnum> room, Fn &&fn)
{
  return dbat_iter::each(room_contents(g, room), fn);
}
template <typename Fn> bool char_inventory_each(GameWorld *g, const char_data *ch, Fn &&fn)
{
  return dbat_iter::each(char_inventory(g, ch), fn);
}
template <typename Fn> bool obj_contents_each(GameWorld *g, const obj_data *obj, Fn &&fn)
{
  return dbat_iter::each(obj_contents(g, obj), fn);
}
template <typename Fn> bool char_followers_each(GameWorld *g, const char_data *ch, Fn &&fn)
{
  return dbat_iter::each(char_followers(g, ch), fn);
}

/* What a character wears: fn(obj, wear position) for each occupied position, in position order. */
template <typename Fn> bool char_equipment_each(const char_data *ch, Fn &&fn)
{
  for (int pos = 0; pos < NUM_WEARS; pos++) {
    obj_data *obj = char_get_equipment(ch, pos);
    if (!obj)
      continue;
    if constexpr (std::is_void_v<std::invoke_result_t<Fn &, obj_data *, int>>)
      fn(obj, pos);
    else if (!fn(obj, pos))
      return false;
  }
  return true;
}
