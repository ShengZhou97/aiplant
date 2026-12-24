// 最小 JSON：写一层的对象、从一层的对象里按名字取值（M5，课程第 27 课）
//
// 我们的消息都是“一层”的：{"v":1,"air_c":21.5,"leak":false}。
// 所以只要：① 拼出这样的字符串；② 从这样的字符串里按名字取数字 / 真假 / 文字。
// 嵌套的对象和数组：取值时会整个跳过（不会被骗），但取不出来。

#pragma once
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

class JsonOut {
 public:
  JsonOut(char* buf, size_t cap) : buf_(buf), cap_(cap) { put('{'); }
  JsonOut& num(const char* key, float v, int decimals = 1) {
    char t[24]; snprintf(t, sizeof t, "%.*f", decimals, v); return raw(key, t);
  }
  JsonOut& integer(const char* key, long v) { char t[16]; snprintf(t, sizeof t, "%ld", v); return raw(key, t); }
  JsonOut& boolean(const char* key, bool v) { return raw(key, v ? "true" : "false"); }
  JsonOut& str(const char* key, const char* v) {
    keyPart(key); put('"');
    for (const char* p = v; *p; p++) {             // 引号和反斜杠要转义；控制字符直接丢掉
      if (*p == '"' || *p == '\\') { put('\\'); put(*p); }
      else if ((unsigned char)*p >= 0x20) put(*p);
    }
    put('"'); return *this;
  }
  // 结束；返回字符串长度。放不下返回 0（宁可不发，也不发半截）
  size_t end() { put('}'); if (pos_ < cap_) buf_[pos_] = 0; else ok_ = false; return ok_ ? pos_ : 0; }

 private:
  JsonOut& raw(const char* key, const char* v) { keyPart(key); while (*v) put(*v++); return *this; }
  void keyPart(const char* key) { if (!first_) put(','); first_ = false; put('"'); while (*key) put(*key++); put('"'); put(':'); }
  void put(char c) { if (pos_ + 1 < cap_) buf_[pos_++] = c; else ok_ = false; }
  char* buf_; size_t cap_; size_t pos_ = 0; bool first_ = true, ok_ = true;
};

namespace json {

// 在一层对象里找 key，找到就把值的开头和长度给出来
inline bool find(const char* s, size_t n, const char* key, const char*& v, size_t& vn) {
  size_t i = 0, kl = strlen(key);
  auto ws = [&]() { while (i < n && (s[i] == ' ' || s[i] == '\n' || s[i] == '\r' || s[i] == '\t')) i++; };
  auto skipString = [&]() -> bool {   // i 指着开头的引号
    i++;
    while (i < n && s[i] != '"') { if (s[i] == '\\') i++; i++; }
    if (i >= n) return false;
    i++; return true;
  };
  ws();
  if (i >= n || s[i] != '{') return false;
  i++;
  while (true) {
    ws();
    if (i < n && s[i] == '}') return false;
    if (i >= n || s[i] != '"') return false;
    size_t ks = i + 1;
    if (!skipString()) return false;
    size_t ke = i - 1;
    ws();
    if (i >= n || s[i] != ':') return false;
    i++; ws();
    size_t vs = i;
    if (i < n && s[i] == '"') { if (!skipString()) return false; }
    else if (i < n && (s[i] == '{' || s[i] == '[')) {   // 嵌套：数括号跳过
      int depth = 0;
      while (i < n) {
        if (s[i] == '"') { if (!skipString()) return false; continue; }
        if (s[i] == '{' || s[i] == '[') depth++;
        if (s[i] == '}' || s[i] == ']') { depth--; if (depth == 0) { i++; break; } }
        i++;
      }
    } else { while (i < n && s[i] != ',' && s[i] != '}' && s[i] != ' ' && s[i] != '\n') i++; }
    if (ke - ks == kl && strncmp(s + ks, key, kl) == 0) { v = s + vs; vn = i - vs; return vn > 0; }
    ws();
    if (i < n && s[i] == ',') { i++; continue; }
    return false;
  }
}

inline bool getNumber(const char* s, size_t n, const char* key, float& out) {
  const char* v; size_t vn;
  if (!find(s, n, key, v, vn) || vn >= 24) return false;
  char t[24]; memcpy(t, v, vn); t[vn] = 0;
  char* end; float f = strtof(t, &end);
  if (end == t || *end != 0) return false;   // 不是一个完整的数字（比如 "21" 带了引号）就不要
  out = f; return true;
}
inline bool getBool(const char* s, size_t n, const char* key, bool& out) {
  const char* v; size_t vn;
  if (!find(s, n, key, v, vn)) return false;
  if (vn == 4 && strncmp(v, "true", 4) == 0) { out = true; return true; }
  if (vn == 5 && strncmp(v, "false", 5) == 0) { out = false; return true; }
  return false;
}
inline bool getString(const char* s, size_t n, const char* key, char* out, size_t cap) {
  const char* v; size_t vn;
  if (!find(s, n, key, v, vn) || vn < 2 || v[0] != '"') return false;
  size_t o = 0, whole = 0;   // whole = 到哪里为止都是完整的字（一个汉字占 3 个字节，不能切一半）
  for (size_t i = 1; i + 1 < vn && o + 1 < cap; i++) {
    if (v[i] == '\\') i++;
    out[o++] = v[i];
    if (i + 2 >= vn || ((uint8_t)v[i + 1] & 0xC0) != 0x80) whole = o;   // 下一个字节不是“接着上一个字”的
  }
  out[whole] = 0; return true;
}

}  // namespace json
