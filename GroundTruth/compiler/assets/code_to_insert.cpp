for (auto& item: m_items)
{
  auto loc = item.location();
  if(loc.source == nullptr)
    continue;
  auto name = loc.source->name();
  auto& src = loc.source->source();
  static std::map<std::string, char> m;

  char key[1024];
  sprintf(key, "%s:%d:%d", name.c_str(), loc.start, loc.end);
  if (name == "--CODEGEN--" && m.find(key) == m.end())
  {
    m[key] = 1;
    auto substr = src.substr(loc.start, loc.end - loc.start);
    auto p = substr.c_str();
    if (strstr(p, "function ") != p) {
      continue;
    }

    auto out = std::string();
    for (auto& c: substr)
    {
      if (c == '\\')
        out += "\\\\";
      else if (c == '"')
        out += "\\\"";
      else if (c == '\b')
        out += "\\b";
      else if (c == '\f')
        out += "\\f";
      else if (c == '\n')
        out += "\\n";
      else if (c == '\r')
        out += "\\r";
      else if (c == '\t')
        out += "\\t";
      else if (c == '\v')
        out += "\\v";
      else
        out += c;
    }
    cout << key << endl;
    cout << out << endl;
  }
}