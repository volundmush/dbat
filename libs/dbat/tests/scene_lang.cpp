/* Reads and runs the scene files: see scene_lang.hpp. */
#include "scene_lang.hpp"

#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <format>
#include <fstream>

#include "scene_kit.hpp"

namespace scene_lang {

std::string describe(const value &v)
{
  struct {
    std::string operator()(std::monostate) const { return "nothing"; }
    std::string operator()(long long i) const { return std::format("the integer {}", i); }
    std::string operator()(double d) const { return std::format("the number {}", d); }
    std::string operator()(bool b) const { return b ? "true" : "false"; }
    std::string operator()(const std::string &s) const { return "the string \"" + s + "\""; }
    std::string operator()(const ref &r) const { return std::string("a ") + r.type.name(); }
    std::string operator()(const enum_value &e) const { return std::format("{} {}", e.type.name(), e.value); }
  } d;
  return std::visit(d, v);
}

void fail(const std::string &what)
{
  std::fprintf(stderr, "scene_lang: %s\n", what.c_str());
  std::fflush(stderr);
  std::exit(2);
}

const function *registry::find_function(std::string_view name) const
{
  auto it = functions_.find(name);
  return it == functions_.end() ? nullptr : &it->second;
}

const value *registry::find_constant(std::string_view name) const
{
  auto it = constants_.find(name);
  return it == constants_.end() ? nullptr : &it->second;
}

const field *registry::find_field(std::type_index type, std::string_view name) const
{
  auto it = fields_.find({type, std::string(name)});
  return it == fields_.end() ? nullptr : &it->second;
}

bool registry::has_field_named(std::string_view name) const
{
  for (const auto &[key, f] : fields_)
    if (key.second == name)
      return true;
  return false;
}

namespace {

/* ---- the program ---- */

enum class role { att, victim, helper, android, chest };

struct expr;
using expr_ptr = std::unique_ptr<expr>;

struct expr {
  enum class kind { literal, local, role, call, binary, negate } k;
  value literal{};
  size_t local = 0;
  scene_lang::role who{};
  const function *fn = nullptr;
  std::string fn_name;
  std::vector<expr_ptr> args;
  char op = 0;
};

struct statement {
  enum class kind { eval, let, assign } k;
  expr_ptr e;               /* what is evaluated, or assigned */
  size_t local = 0;         /* let */
  expr_ptr target;          /* assign: the thing whose field is set */
  std::string field_name;   /* assign */
  int line = 0;
};

struct program {
  std::vector<statement> statements;
  size_t locals = 0;
  std::string where;
};

/* ---- reading ---- */

class parser {
public:
  parser(std::string_view text, std::string where, std::map<std::string, size_t, std::less<>> &locals)
      : s_(text), where_(std::move(where)), locals_(locals)
  {
  }

  statement parse_statement()
  {
    statement st;
    skip();
    if (word_ahead("let")) {
      pos_ += 3;
      skip();
      std::string name = identifier();
      if (name.empty())
        error("a name after let");
      expect('=');
      st.k = statement::kind::let;
      st.e = parse_expr();
      auto [it, added] = locals_.try_emplace(name, locals_.size());
      st.local         = it->second;
    } else {
      expr_ptr e = parse_expr();
      skip();
      if (peek() == '.') {
        pos_++;
        std::string field = identifier();
        if (field.empty() || !scenes_registry().has_field_named(field))
          error("a field that the registry knows, after '.', not \"" + field + "\"");
        expect('=');
        st.k          = statement::kind::assign;
        st.target     = std::move(e);
        st.field_name = field;
        st.e          = parse_expr();
      } else {
        st.k = statement::kind::eval;
        st.e = std::move(e);
      }
    }
    skip();
    if (pos_ != s_.size())
      error("the end of the statement");
    return st;
  }

private:
  char peek() const { return pos_ < s_.size() ? s_[pos_] : '\0'; }
  void skip()
  {
    while (pos_ < s_.size() && isspace(static_cast<unsigned char>(s_[pos_])))
      pos_++;
  }
  bool word_ahead(std::string_view w) const
  {
    return s_.substr(pos_, w.size()) == w && (pos_ + w.size() == s_.size() || !is_name_char(s_[pos_ + w.size()]));
  }
  static bool is_name_char(char c) { return isalnum(static_cast<unsigned char>(c)) || c == '_'; }
  [[noreturn]] void error(const std::string &wanted) const
  {
    fail(std::format("{}: wanted {} at \"{}\"", where_, wanted, std::string(s_.substr(pos_))));
  }
  void expect(char c)
  {
    skip();
    if (peek() != c)
      error(std::string("'") + c + "'");
    pos_++;
  }

  /* a name, with C++'s :: in it (aff_flag::zanzoken) */
  std::string identifier()
  {
    skip();
    size_t start = pos_;
    while (pos_ < s_.size() && (is_name_char(s_[pos_]) || (s_[pos_] == ':' && pos_ + 1 < s_.size() && s_[pos_ + 1] == ':'))) {
      if (s_[pos_] == ':')
        pos_++;
      pos_++;
    }
    if (start < s_.size() && isdigit(static_cast<unsigned char>(s_[start])))
      return {};
    return std::string(s_.substr(start, pos_ - start));
  }

  expr_ptr parse_expr()
  {
    expr_ptr left = parse_term();
    for (;;) {
      skip();
      char c = peek();
      if (c != '+' && c != '-')
        return left;
      pos_++;
      left = binary(c, std::move(left), parse_term());
    }
  }
  expr_ptr parse_term()
  {
    expr_ptr left = parse_unary();
    for (;;) {
      skip();
      char c = peek();
      if (c != '*' && c != '/' && c != '%')
        return left;
      pos_++;
      left = binary(c, std::move(left), parse_unary());
    }
  }
  static expr_ptr binary(char op, expr_ptr l, expr_ptr r)
  {
    auto e = std::make_unique<expr>(expr{expr::kind::binary});
    e->op  = op;
    e->args.push_back(std::move(l));
    e->args.push_back(std::move(r));
    return e;
  }
  expr_ptr parse_unary()
  {
    skip();
    if (peek() == '-') {
      pos_++;
      auto e = std::make_unique<expr>(expr{expr::kind::negate});
      e->args.push_back(parse_unary());
      return e;
    }
    return parse_primary();
  }
  expr_ptr literal(value v)
  {
    auto e     = std::make_unique<expr>(expr{expr::kind::literal});
    e->literal = std::move(v);
    return e;
  }
  expr_ptr parse_primary()
  {
    skip();
    char c = peek();
    if (c == '(') {
      pos_++;
      expr_ptr e = parse_expr();
      expect(')');
      return e;
    }
    if (c == '"')
      return literal(string_literal());
    if (isdigit(static_cast<unsigned char>(c)))
      return number();
    std::string name = identifier();
    if (name.empty())
      error("a value");
    skip();
    if (peek() == '(') {
      pos_++;
      auto e     = std::make_unique<expr>(expr{expr::kind::call});
      e->fn_name = name;
      e->fn      = scenes_registry().find_function(name);
      if (!e->fn)
        error("a function the registry knows, not \"" + name + "\"");
      skip();
      if (peek() != ')')
        for (;;) {
          e->args.push_back(parse_expr());
          skip();
          if (peek() == ',') {
            pos_++;
            continue;
          }
          break;
        }
      expect(')');
      if (e->args.size() < e->fn->min_args || e->args.size() > e->fn->max_args)
        error(std::format("{} to {} arguments to {}, not {}", e->fn->min_args, e->fn->max_args, name, e->args.size()));
      return e;
    }
    if (name == "true" || name == "false")
      return literal(name == "true");
    if (name == "nullptr")
      return literal(std::monostate{});
    static const std::map<std::string, scene_lang::role, std::less<>> roles = {
        {"att", role::att}, {"victim", role::victim}, {"helper", role::helper}, {"android", role::android}, {"chest", role::chest}};
    if (auto it = locals_.find(name); it != locals_.end()) {
      auto e   = std::make_unique<expr>(expr{expr::kind::local});
      e->local = it->second;
      return e;
    }
    if (auto it = roles.find(name); it != roles.end()) {
      auto e = std::make_unique<expr>(expr{expr::kind::role});
      e->who = it->second;
      return e;
    }
    if (const value *v = scenes_registry().find_constant(name))
      return literal(*v);
    error("a local, a role or a constant, not \"" + name + "\"");
  }

  expr_ptr number()
  {
    size_t start = pos_;
    bool decimal = false;
    while (pos_ < s_.size() && (isdigit(static_cast<unsigned char>(s_[pos_])) || s_[pos_] == '.')) {
      decimal |= s_[pos_] == '.';
      pos_++;
    }
    std::string text(s_.substr(start, pos_ - start));
    if (decimal)
      return literal(std::strtod(text.c_str(), nullptr));
    return literal(std::strtoll(text.c_str(), nullptr, 10));
  }

  std::string string_literal()
  {
    pos_++; /* the opening quote */
    std::string out;
    while (pos_ < s_.size() && s_[pos_] != '"') {
      char c = s_[pos_++];
      if (c != '\\') {
        out += c;
        continue;
      }
      if (pos_ >= s_.size())
        error("an escape");
      char e = s_[pos_++];
      switch (e) {
      case 'n': out += '\n'; break;
      case 'r': out += '\r'; break;
      case 't': out += '\t'; break;
      case '0': out += '\0'; break;
      case '\\': out += '\\'; break;
      case '"': out += '"'; break;
      case 'x': {
        if (pos_ + 2 > s_.size())
          error("two hex digits after \\x");
        out += static_cast<char>(std::strtol(std::string(s_.substr(pos_, 2)).c_str(), nullptr, 16));
        pos_ += 2;
        break;
      }
      default: error("a known escape");
      }
    }
    if (pos_ >= s_.size())
      error("the closing quote");
    pos_++;
    return out;
  }

  std::string_view s_;
  size_t pos_ = 0;
  std::string where_;
  std::map<std::string, size_t, std::less<>> &locals_;
};

/* ---- running ---- */

struct frame {
  GameWorld *g;
  char_data *att, *victim;
  std::vector<value> locals;
};

value eval(const expr &e, frame &f, const program &p);

value arithmetic(char op, const value &l, const value &r, const program &p)
{
  auto integer = [](const value &v) -> std::optional<long long> {
    if (auto *i = std::get_if<long long>(&v))
      return *i;
    if (auto *b = std::get_if<bool>(&v))
      return *b ? 1 : 0;
    return std::nullopt;
  };
  auto number = [&](const value &v) -> std::optional<double> {
    if (auto *d = std::get_if<double>(&v))
      return *d;
    if (auto i = integer(v))
      return static_cast<double>(*i);
    return std::nullopt;
  };
  if (auto a = integer(l), b = integer(r); a && b) {
    switch (op) {
    case '+': return *a + *b;
    case '-': return *a - *b;
    case '*': return *a * *b;
    case '/':
      if (!*b)
        fail(p.where + ": division by zero");
      return *a / *b;
    case '%':
      if (!*b)
        fail(p.where + ": division by zero");
      return *a % *b;
    }
  }
  auto a = number(l), b = number(r);
  if (!a || !b || op == '%')
    fail(std::format("{}: can't {} {} and {}", p.where, op, describe(l), describe(r)));
  switch (op) {
  case '+': return *a + *b;
  case '-': return *a - *b;
  case '*': return *a * *b;
  default: return *a / *b;
  }
}

value eval(const expr &e, frame &f, const program &p)
{
  switch (e.k) {
  case expr::kind::literal: return e.literal;
  case expr::kind::local: return f.locals[e.local];
  case expr::kind::role:
    switch (e.who) {
    case role::att: return to_value(f.att);
    case role::victim: return to_value(f.victim);
    case role::helper: return to_value(cast.helper);
    case role::android: return to_value(cast.android);
    case role::chest: return to_value(cast.chest);
    }
    return std::monostate{};
  case expr::kind::call: {
    std::vector<value> args;
    args.reserve(e.args.size());
    for (const expr_ptr &a : e.args)
      args.push_back(eval(*a, f, p));
    return e.fn->call(f.g, args);
  }
  case expr::kind::binary: return arithmetic(e.op, eval(*e.args[0], f, p), eval(*e.args[1], f, p), p);
  case expr::kind::negate: {
    value v = eval(*e.args[0], f, p);
    if (auto *i = std::get_if<long long>(&v))
      return -*i;
    if (auto *d = std::get_if<double>(&v))
      return -*d;
    fail(p.where + ": can't negate " + describe(v));
  }
  }
  return std::monostate{};
}

void run(const program &p, GameWorld *g, char_data *att, char_data *victim)
{
  frame f{g, att, victim, std::vector<value>(p.locals)};
  for (const statement &st : p.statements) {
    switch (st.k) {
    case statement::kind::eval: eval(*st.e, f, p); break;
    case statement::kind::let: f.locals[st.local] = eval(*st.e, f, p); break;
    case statement::kind::assign: {
      value target = eval(*st.target, f, p);
      auto *r      = std::get_if<ref>(&target);
      if (!r || !r->ptr)
        fail(std::format("{}:{}: .{} of {}", p.where, st.line, st.field_name, describe(target)));
      const field *fd = scenes_registry().find_field(r->type, st.field_name);
      if (!fd)
        fail(std::format("{}:{}: {} has no field {}", p.where, st.line, r->type.name(), st.field_name));
      fd->set(r->ptr, eval(*st.e, f, p));
      break;
    }
    }
  }
}

/* the quoted strings and words of a header line */
std::vector<std::string> header_words(std::string_view text, const std::string &where)
{
  std::vector<std::string> out;
  size_t i = 0;
  while (i < text.size()) {
    if (isspace(static_cast<unsigned char>(text[i]))) {
      i++;
      continue;
    }
    if (text[i] == '"') {
      /* find the closing quote, then read the string the way a setup's string literal is read */
      size_t j = i + 1;
      while (j < text.size() && text[j] != '"')
        j += text[j] == '\\' ? 2 : 1;
      if (j >= text.size())
        fail(where + ": a header's string has no closing quote");
      std::string raw(text.substr(i, j + 1 - i));
      /* parse it as an expression, which is a string literal */
      std::map<std::string, size_t, std::less<>> locals;
      statement st = parser(raw, where, locals).parse_statement();
      out.push_back(std::get<std::string>(st.e->literal));
      i = j + 1;
    } else {
      size_t j = i;
      while (j < text.size() && !isspace(static_cast<unsigned char>(text[j])))
        j++;
      out.emplace_back(text.substr(i, j - i));
      i = j;
    }
  }
  return out;
}

} // namespace

std::vector<scene> load_scenes(const std::string &path)
{
  std::ifstream in(path, std::ios::binary);
  if (!in)
    fail("can't read " + path);
  std::vector<scene> out;
  std::shared_ptr<program> current;
  std::map<std::string, size_t, std::less<>> locals;
  std::string text;
  int n = 0;
  auto finish = [&] {
    if (current && !current->statements.empty()) {
      current->locals = locals.size();
      out.back().setup = [p = current](GameWorld *g, char_data *att, char_data *victim) { run(*p, g, att, victim); };
    }
    current.reset();
    locals.clear();
  };
  while (std::getline(in, text)) {
    n++;
    std::string where = std::format("{}:{}", path, n);
    size_t first      = text.find_first_not_of(" \t");
    if (first == std::string::npos || text[first] == '#')
      continue;
    if (first == 0) {
      finish();
      std::vector<std::string> words = header_words(text, where);
      if (words.size() < 3 || words[0] != "scene")
        fail(where + ": wanted scene \"name\" \"line\" [fighting] [by_mob] [seeds=N]");
      scene sc{words[1], words[2], false, nullptr, false, 0};
      for (size_t i = 3; i < words.size(); i++) {
        if (words[i] == "fighting")
          sc.fighting = true;
        else if (words[i] == "by_mob")
          sc.by_mob = true;
        else if (words[i].starts_with("seeds="))
          sc.seeds = std::atoi(words[i].c_str() + 6);
        else
          fail(where + ": unknown flag " + words[i]);
      }
      out.push_back(std::move(sc));
      current        = std::make_shared<program>();
      current->where = path + ": scene \"" + words[1] + "\" \"" + words[2] + "\"";
      out.back().setup = [](GameWorld *, char_data *, char_data *) {};
      continue;
    }
    if (!current)
      fail(where + ": a setup line before any scene");
    statement st = parser(std::string_view(text).substr(first), where, locals).parse_statement();
    st.line      = n;
    current->statements.push_back(std::move(st));
  }
  finish();
  return out;
}

} // namespace scene_lang
