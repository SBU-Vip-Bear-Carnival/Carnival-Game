#pragma once
#include "Arduino.h"
// The Brain's D7 listens to the Track Uno; the Track Uno's two TMC2209 lines only write (~87 us a byte at 115200,
// interrupts off, so the write stalls that board).
struct SoftwareSerial {
  SoftwareSerial(int, int) {}
  void begin(long) {}
  size_t write(const uint8_t *, size_t n) { g_now[g_board] += 87 * n; return n; }
  int available() { return g_board == BRAIN ? g_trackToBrain.available(g_now[BRAIN]) : 0; }
  int read() { return g_trackToBrain.read(g_now[BRAIN]); }
};
