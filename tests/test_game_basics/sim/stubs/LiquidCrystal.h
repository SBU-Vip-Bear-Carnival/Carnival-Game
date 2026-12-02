#pragma once
#include <string>
#include <vector>
struct LiquidCrystal {
  std::string row[2] = {std::string(16, ' '), std::string(16, ' ')};
  std::vector<std::string> history;
  int c = 0, r = 0;
  LiquidCrystal(int, int, int, int, int, int) {}
  void begin(int, int) {}
  void clear() { row[0] = row[1] = std::string(16, ' '); c = r = 0; }
  void setCursor(int col, int rw) { c = col; r = rw; }
  // ~210 us per byte on the real HD44780 in 4-bit mode: charge it to the virtual clock.
  size_t write(uint8_t ch) {
    g_us += 210;
    if (g_fastMotion && g_fastMotion()) g_lcdFast++;
    if (c >= 0 && c < 16) row[r][c] = (char)ch; c++; return 1; }
  void print(const char *s) { while (*s) write((uint8_t)*s++); history.push_back(row[r]); }
};
