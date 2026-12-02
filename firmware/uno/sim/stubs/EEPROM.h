#pragma once
#include "Arduino.h"
// One 1 KB EEPROM per board, blank (0xFF) at first; a byte that changes takes 3.3 ms.
struct FakeEEPROM {
  uint8_t m[3][1024];
  FakeEEPROM() { memset(m, 0xFF, sizeof m); }
  uint8_t read(int a) { return m[g_board][a]; }
  void update(int a, uint8_t v) { if (m[g_board][a] != v) { m[g_board][a] = v; g_now[g_board] += 3300; } }
  template <class T> T &get(int a, T &t) { memcpy(&t, m[g_board] + a, sizeof t); return t; }
  template <class T> const T &put(int a, const T &t) {
    for (size_t i = 0; i < sizeof t; i++) update(a + i, ((const uint8_t *)&t)[i]);
    return t;
  }
};
inline FakeEEPROM EEPROM;
