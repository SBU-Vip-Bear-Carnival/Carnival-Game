#pragma once
#include "Arduino.h"
// ~210 us a byte on the real HD44780 in 4-bit mode: charged to the board's clock. g_onLcd: the sim logs each change.
inline void (*g_onLcd)(const std::string &r0, const std::string &r1) = nullptr;
struct LiquidCrystal {
  std::string row[2] = {std::string(16, ' '), std::string(16, ' ')};
  int c = 0, r = 0;
  LiquidCrystal(int, int, int, int, int, int) {}
  void begin(int, int) {}
  void createChar(uint8_t, uint8_t *) {}
  void setCursor(int col, int rw) { c = col; r = rw; }
  size_t write(uint8_t ch) {
    g_now[g_board] += 210;
    if (c >= 0 && c < 16) row[r][c] = (char)ch;
    c++;
    return 1;
  }
  void print(const char *s) { while (*s) write((uint8_t)*s++); if (g_onLcd) g_onLcd(row[0], row[1]); }
};
