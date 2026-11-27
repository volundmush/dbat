#pragma once
/*
 * Scenes as data (PYTHON_PORT.md §8.1): the scene files in tests/scenes/ are read by this, and by the Python port's
 * harness (py/src/dbat/harness/scenes.py), so both run the same cases.
 *
 * A data file is lines. Blank lines and lines starting with '#' are ignored. An entry starts with a header at the
 * start of a line: its kind, then its arguments ("strings", numbers and constants), its flags (other bare words)
 * and its options (name=value). The scene files (*.scenes) hold scenes:
 *
 *   scene "name" "what the attacker types" [fighting] [by_mob] [seeds=N]
 *
 * and the other drivers' grids (*.grid: commands, techniques, login, olc) hold their own kinds of entry, described
 * at the top of each.
 *
 * An entry's setup, if it has one, follows on indented lines, one statement to a line. A for, if, elif or else takes the more indented
 * lines after it as its block:
 *
 *   char_set_position(victim, POS_SLEEPING)        a call (the GameWorld is passed for you, never written)
 *   let box = holding(att, "case")                 a local, for the rest of the setup
 *   box = holding(att, "bag")                      a local set again
 *   nod().min_victim_position = POS_STANDING       a field of what a call gave
 *   world.time_info.day = 3                        a field of the world, by its path
 *   for c in others_of(att)                        a loop over a list, or one of the game's ranges, walked by the
 *       if char_is_npc(c) || !char_get_desc(c)       range's own rules (a snapshot, skipping whoever is gone)
 *           continue
 *       elif ...
 *       else ...
 *   break
 *
 * Expressions are integers, decimals, "strings" (with C escapes), true, false and nullptr, names, calls, lists
 * {a, b}, records {.name = "case", .type = ITEM_CONTAINER} (for a struct parameter whose fields are registered), and
 * C's operators: || && | == != < <= > >= + - * / % (C's integer semantics), ! and unary minus. `|` joins flags into a
 * list, for a flag_set. A name is a local, a role (att, victim, helper, android, chest, world) or a constant, enum
 * names spelled as in C++ (aff_flag::zanzoken).
 *
 * Functions are found in the scene file's own helpers first (scenes_PART.cpp's register_PART()), then the shared
 * ones (scene_bindings.cpp). Every name, function, argument count and field is checked when the file is read, so a
 * mistake fails at once rather than in some case.
 */
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <ranges>
#include <set>
#include <span>
#include <string>
#include <string_view>
#include <type_traits>
#include <typeindex>
#include <utility>
#include <variant>
#include <vector>

#include "dbat/consts/types.hpp"
#include "dbat/flag_set.hpp"
#include "dbat/vnum.hpp"

struct GameWorld;
struct char_data;
struct obj_data;
struct scene;

namespace scene_lang {

/* A pointer to something of the game, with its type, so a field or a parameter can check it */
struct ref {
  std::type_index type = typeid(void);
  void *ptr            = nullptr;
};

/* A value of an enum class, with its type */
struct enum_value {
  std::type_index type = typeid(void);
  long long value      = 0;
};

/* A list, written {a, b, c}: for a parameter that is a vector, a pair or a flag_set */
struct value;
struct list_value {
  std::shared_ptr<const std::vector<value>> items;
  /* or a range of the game's (room_people() and the like), walked by its own rules: a snapshot when the walk starts,
     skipping whoever is gone or has moved by their turn. each(visit) stops when visit returns false. */
  std::function<void(const std::function<bool(const value &)> &)> each;
};

/* A record, written {.name = "case", .type = ITEM_CONTAINER}: for a parameter that is a struct whose fields are
   registered, each set as a field is set */
struct record_value {
  std::shared_ptr<const std::vector<std::pair<std::string, value>>> fields;
};

struct value : std::variant<std::monostate, long long, double, bool, std::string, ref, enum_value, list_value, record_value> {
  using variant::variant;
};

std::string describe(const value &v);
[[noreturn]] void fail(const std::string &what);

/* ---- converting values to and from C++ ---- */

template <class T> struct is_vnum : std::false_type {};
template <class Tag> struct is_vnum<vnum<Tag>> : std::true_type {};
template <class T> struct is_optional : std::false_type {};
template <class T> struct is_optional<std::optional<T>> : std::true_type {};
template <class T> struct is_vector : std::false_type {};
template <class T> struct is_vector<std::vector<T>> : std::true_type {};
template <class T> struct is_pair : std::false_type {};
template <class A, class B> struct is_pair<std::pair<A, B>> : std::true_type {};
template <class T> struct is_flag_set : std::false_type {};
template <class E> struct is_flag_set<flag_set<E>> : std::true_type {
  using type = E;
};

inline std::vector<value> as_list(const value &v);
/* sets obj's fields (a T, of this type) from a record */
void apply_record(std::type_index type, void *obj, const value &record);

template <class T> T from_value(const value &v);

template <class T> long long as_integer(const value &v)
{
  if (auto *i = std::get_if<long long>(&v))
    return *i;
  if (auto *d = std::get_if<double>(&v))
    return static_cast<long long>(*d);
  if (auto *b = std::get_if<bool>(&v))
    return *b;
  fail("an integer was wanted, not " + describe(v));
}

template <class T> T from_value(const value &v)
{
  using U = std::remove_cvref_t<T>;
  if constexpr (std::is_same_v<U, bool>) {
    if (auto *b = std::get_if<bool>(&v))
      return *b;
    return as_integer<long long>(v) != 0;
  } else if constexpr (std::is_enum_v<U> && !std::is_convertible_v<U, int>) { /* enum class */
    auto *e = std::get_if<enum_value>(&v);
    if (!e || e->type != typeid(U))
      fail(std::string("a ") + typeid(U).name() + " was wanted, not " + describe(v));
    return static_cast<U>(e->value);
  } else if constexpr (std::is_enum_v<U>) {
    return static_cast<U>(as_integer<long long>(v));
  } else if constexpr (std::is_integral_v<U>) {
    return static_cast<U>(as_integer<long long>(v));
  } else if constexpr (std::is_floating_point_v<U>) {
    if (auto *d = std::get_if<double>(&v))
      return static_cast<U>(*d);
    return static_cast<U>(as_integer<long long>(v));
  } else if constexpr (std::is_same_v<U, const char *>) {
    /* points into the value, which lives as long as the record or argument it is part of */
    auto *s = std::get_if<std::string>(&v);
    if (!s)
      fail("a string was wanted, not " + describe(v));
    return s->c_str();
  } else if constexpr (std::is_same_v<U, std::string>) {
    auto *s = std::get_if<std::string>(&v);
    if (!s)
      fail("a string was wanted, not " + describe(v));
    return *s;
  } else if constexpr (is_vnum<U>::value) {
    return U{static_cast<int>(as_integer<long long>(v))};
  } else if constexpr (is_optional<U>::value) {
    if (std::holds_alternative<std::monostate>(v))
      return std::nullopt;
    return from_value<typename U::value_type>(v);
  } else if constexpr (is_vector<U>::value) {
    /* from the list's own items, not a copy: a const char * element points into its value */
    U out;
    if (auto *l = std::get_if<list_value>(&v); l && l->items) {
      for (const value &item : *l->items)
        out.push_back(from_value<typename U::value_type>(item));
      return out;
    }
    if constexpr (std::is_same_v<typename U::value_type, const char *>)
      fail("a list of strings was wanted, not " + describe(v)); /* a range's would be gone before they are used */
    for (const value &item : as_list(v))
      out.push_back(from_value<typename U::value_type>(item));
    return out;
  } else if constexpr (is_pair<U>::value) {
    auto *l = std::get_if<list_value>(&v);
    if (!l || !l->items)
      fail("a pair {a, b} was wanted, not " + describe(v));
    const std::vector<value> &items = *l->items; /* its own items, so a string element stays alive */
    if (items.size() != 2)
      fail("a pair {a, b} was wanted, not a list of " + std::to_string(items.size()));
    return U{from_value<typename U::first_type>(items[0]), from_value<typename U::second_type>(items[1])};
  } else if constexpr (is_flag_set<U>::value) {
    U out;
    if (std::holds_alternative<enum_value>(v)) { /* one flag */
      out.set(from_value<typename is_flag_set<U>::type>(v));
      return out;
    }
    for (const value &item : as_list(v))
      out.set(from_value<typename is_flag_set<U>::type>(item));
    return out;
  } else if constexpr (std::is_class_v<U> && std::is_aggregate_v<U>) {
    U out{};
    apply_record(typeid(U), &out, v);
    return out;
  } else if constexpr (std::is_pointer_v<U>) {
    using P = std::remove_cv_t<std::remove_pointer_t<U>>;
    if (std::holds_alternative<std::monostate>(v))
      return nullptr;
    auto *r = std::get_if<ref>(&v);
    if (!r || r->type != typeid(P))
      fail(std::string("a ") + typeid(P).name() + " was wanted, not " + describe(v));
    return static_cast<U>(r->ptr);
  } else {
    static_assert(sizeof(U) == 0, "scene_lang: no conversion to this parameter type");
  }
}

template <class T> value to_value(T &&v)
{
  using U = std::remove_cvref_t<T>;
  if constexpr (std::is_same_v<U, value>)
    return v;
  else if constexpr (std::is_same_v<U, bool>)
    return v;
  else if constexpr (std::is_enum_v<U> && !std::is_convertible_v<U, int>)
    return enum_value{typeid(U), static_cast<long long>(v)};
  else if constexpr (std::is_integral_v<U> || std::is_enum_v<U>)
    return static_cast<long long>(v);
  else if constexpr (std::is_floating_point_v<U>)
    return static_cast<double>(v);
  else if constexpr (std::is_same_v<U, std::string> || std::is_same_v<U, std::string_view>)
    return std::string(v);
  else if constexpr (std::is_same_v<U, const char *> || std::is_same_v<U, char *>)
    return v ? value(std::string(v)) : value(std::monostate{});
  else if constexpr (is_vnum<U>::value)
    return static_cast<long long>(vnum_raw(v));
  else if constexpr (is_optional<U>::value)
    return v ? to_value(*v) : value(std::monostate{});
  else if constexpr (std::ranges::input_range<U>) {
    /* GCC at -O1 (the ASan preset) sees the range's copy as maybe uninitialized, wrongly */
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wmaybe-uninitialized"
    auto range = std::make_shared<U>(std::forward<T>(v));
    list_value l;
    l.each = [range](const std::function<bool(const value &)> &visit) {
      for (auto &&item : *range)
        if (!visit(to_value(item)))
          return;
    };
    return l;
#pragma GCC diagnostic pop
  } else if constexpr (std::is_pointer_v<U>)
    return v ? value(ref{typeid(std::remove_cv_t<std::remove_pointer_t<U>>), const_cast<void *>(static_cast<const void *>(v))})
             : value(std::monostate{});
  else
    static_assert(sizeof(U) == 0, "scene_lang: no conversion from this result type");
}

/* A parameter as the function wants it. Strings are kept alive for the call: a const char * or string_view points
   into the value. */
template <class P> decltype(auto) argument(const value &v)
{
  using U = std::remove_cvref_t<P>;
  if constexpr (std::is_lvalue_reference_v<P> && !std::is_const_v<std::remove_reference_t<P>> && std::is_class_v<U> &&
                !std::is_same_v<U, std::string>) {
    /* a game struct taken by reference (player_index_element &): the one the value points at, not a copy */
    U *ptr = from_value<U *>(v);
    if (!ptr)
      fail(std::string("a ") + typeid(U).name() + " was wanted, not nothing");
    return std::ref(*ptr);
  } else if constexpr (std::is_same_v<U, const char *> || std::is_same_v<U, char *>) {
    auto *s = std::get_if<std::string>(&v);
    if (!s)
      fail("a string was wanted, not " + describe(v));
    return s->c_str();
  } else if constexpr (std::is_same_v<U, std::string_view>) {
    auto *s = std::get_if<std::string>(&v);
    if (!s)
      fail("a string was wanted, not " + describe(v));
    return std::string_view(*s);
  } else {
    return from_value<U>(v);
  }
}

inline std::vector<value> as_list(const value &v)
{
  if (std::holds_alternative<std::monostate>(v))
    return {};
  auto *l = std::get_if<list_value>(&v);
  if (!l)
    fail("a list {...} was wanted, not " + describe(v));
  if (l->items)
    return *l->items;
  std::vector<value> out;
  l->each([&](const value &item) {
    out.push_back(item);
    return true;
  });
  return out;
}

/* ---- the functions, constants and fields scenes may use ---- */

struct function {
  size_t min_args = 0, max_args = 0;
  std::function<value(GameWorld *, std::span<const value>)> call;
};

struct field {
  std::function<void(void *, const value &)> set;
};

class registry {
public:
  /* f, as name. If its first parameter is a GameWorld *, the game is passed there and the scene doesn't write it.
     The last parameters may be left out, if their defaults are given here: bind<f>("name", default...). */
  template <auto F, class... Defaults> void bind(const std::string &name, Defaults... defaults)
  {
    add(name, F, std::make_tuple(value(to_value(defaults))...));
  }
  /* the same for a lambda or function object, with its parameters spelled out */
  template <class R, class... Args, class... Defaults>
  void bind_fn(const std::string &name, std::function<R(Args...)> fn, Defaults... defaults)
  {
    add_fn<R, Args...>(name, std::move(fn), std::vector<value>{value(to_value(defaults))...});
  }
  /* a function taking from min to max values as they are */
  void bind_raw(const std::string &name, size_t min, size_t max, std::function<value(GameWorld *, std::span<const value>)> fn)
  {
    functions_[scoped(name)] = function{min, max, std::move(fn)};
  }
  /* While a scene file's helpers are registered, its name, so they are found only from its own scenes, before the
     shared ones: two files may each have a seated_on() of their own */
  void set_scope(std::string part) { scope_ = std::move(part); }
  const function *find_function_from(std::string_view part, std::string_view name) const;
  void constant(const std::string &name, value v) { constants_[name] = std::move(v); }
  template <class E> void enum_constant(const std::string &name, E e) { constants_[name] = to_value(e); }
  /* a field, or a path of them ("time_info.day"), set by a function: set(S &, const value &) */
  template <class S, class F> void field_fn(const std::string &path, F set)
  {
    fields_[{std::type_index(typeid(S)), path}] = scene_lang::field{[set](void *obj, const value &v) { set(*static_cast<S *>(obj), v); }};
  }
    template <class S, class M> void field(const std::string &name, M S::*member)
  {
    fields_[{std::type_index(typeid(S)), name}] = scene_lang::field{[member](void *obj, const value &v) {
      static_cast<S *>(obj)->*member = from_value<M>(v);
    }};
  }

  const function *find_function(std::string_view name) const;
  const value *find_constant(std::string_view name) const;
  const scene_lang::field *find_field(std::type_index type, std::string_view name) const;
  bool has_field_named(std::string_view name) const;

private:
  template <class R, class... Args, class Tuple> void add(const std::string &name, R (*f)(Args...), Tuple defaults)
  {
    std::vector<value> d;
    std::apply([&](auto &&...v) { (d.push_back(v), ...); }, defaults);
    add_fn<R, Args...>(name, std::function<R(Args...)>(f), std::move(d));
  }

  template <class R, class... Args> void add_fn(const std::string &name, std::function<R(Args...)> fn, std::vector<value> defaults)
  {
    using first               = std::tuple_element_t<0, std::tuple<Args..., void>>;
    constexpr bool takes_game = sizeof...(Args) > 0 && std::is_pointer_v<first> && std::is_same_v<std::remove_cv_t<std::remove_pointer_t<first>>, GameWorld>;
    constexpr size_t written  = sizeof...(Args) - (takes_game ? 1 : 0);
    function out;
    out.max_args = written;
    out.min_args = written - defaults.size();
    out.call     = [fn = std::move(fn), defaults = std::move(defaults)](GameWorld *g, std::span<const value> given) -> value {
      std::vector<value> args(given.begin(), given.end());
      for (size_t i = args.size(); i < written; i++)
        args.push_back(defaults[i - (written - defaults.size())]);
      return invoke<takes_game, R, Args...>(fn, g, args, std::make_index_sequence<written>{});
    };
    functions_[scoped(name)] = std::move(out);
  }
  std::string scoped(const std::string &name) const { return scope_.empty() ? name : scope_ + "::" + name; }

  /* Each argument is converted into storage first, so a parameter taken by reference (std::string &) has
     something to refer to for the call */
  template <class P> using stored = std::remove_cvref_t<decltype(argument<P>(std::declval<const value &>()))>;

  template <bool TakesGame, class R, class... Args, size_t... I>
  static value invoke(const std::function<R(Args...)> &fn, GameWorld *g, const std::vector<value> &args, std::index_sequence<I...>)
  {
    using params = std::tuple<Args...>;
    constexpr size_t skip = TakesGame ? 1 : 0;
    std::tuple<stored<std::tuple_element_t<I + skip, params>>...> storage{argument<std::tuple_element_t<I + skip, params>>(args[I])...};
    auto call = [&]() -> decltype(auto) {
      if constexpr (TakesGame)
        return fn(g, std::get<I>(storage)...);
      else
        return fn(std::get<I>(storage)...);
    };
    if constexpr (std::is_void_v<R>) {
      call();
      return std::monostate{};
    } else {
      return to_value(call());
    }
  }

  std::map<std::string, function, std::less<>> functions_;
  std::string scope_;
  std::map<std::string, value, std::less<>> constants_;
  std::map<std::pair<std::type_index, std::string>, scene_lang::field> fields_;
};

/* The registry the scenes use: the game's functions, the scene kit's helpers, and the constants */
registry &scenes_registry();

/* Every constant in dbat/consts/ (scene_constants.cpp, written by tools/gen_scene_constants.py) */
void register_constants(registry &r);

/* Each converted scene file's own helpers, bound in that file (scenes_PART.cpp) */
void register_social(registry &r);
void register_items(registry &r);
void register_wizard(registry &r);
void register_informative(registry &r);
void register_dispatchers(registry &r);
void register_movement(registry &r);
void register_comm(registry &r);
void register_other(registry &r);
void register_items_wizard(registry &r);
void register_offense(registry &r);
void register_misc(registry &r);

/* An entry of a data file: a header (its kind, then its arguments: "strings", numbers and constants; its flags:
   other bare words; and its options: name=value), and the setup on the indented lines after it, if any. A scene is
   the entry `scene "name" "line" [fighting] [by_mob] [seeds=N]`; the other drivers' grids are entries too. */
struct entry {
  std::string kind;
  std::vector<value> args;
  std::set<std::string, std::less<>> flags;
  std::map<std::string, value, std::less<>> options;
  bool has_setup = false;
  /* runs the setup, the driver's inputs (load_entries' inputs, in order) given */
  std::function<void(GameWorld *g, char_data *att, char_data *victim, std::span<const value> inputs)> setup;
  std::string where;

  std::string string_arg(size_t i) const;
  long long int_arg(size_t i) const;
  void only_flags(std::initializer_list<std::string_view> allowed) const;
};

/* The entries of one file, in order, checked against the registry. inputs are names the setups may use, given
   when each is run (a situation's skill). */
std::vector<entry> load_entries(const std::string &path, const std::vector<std::string> &inputs = {});

/* The scenes of one file, in order */
std::vector<scene> load_scenes(const std::string &path);

} // namespace scene_lang
