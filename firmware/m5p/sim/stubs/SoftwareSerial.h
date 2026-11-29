#pragma once
#include "Arduino.h"
#include <unistd.h>
#include <vector>
// The TMC2209 UART lines: write-only, one pin each (rx == tx: STM32duino's half-duplex mode), 19200 baud = 521 us a
// byte. The core sends from the TIMER_SERIAL interrupt, so a write with interrupts off would hang: the sim fails it.
inline std::vector<std::pair<int, std::vector<uint8_t>>> g_tmcWrites;   // tx pin, datagram
inline void (*g_onTmc)(int pin, const uint8_t *d) = nullptr;
struct SoftwareSerial {
  int rx, tx;
  long baud = 0;
  SoftwareSerial(int rx, int tx) : rx(rx), tx(tx) {}
  void begin(long b) { baud = b; }
  void end() {}
  void setInterruptPriority(uint32_t, uint32_t) {}
  size_t write(const uint8_t *d, size_t n) {
    if (g_irqOff || baud != 19200 || rx != tx) { printf("SoftwareSerial: write with interrupts off, or not 19200 baud / one pin\n"); _exit(1); }
    advance(521 * n);
    g_tmcWrites.push_back({tx, std::vector<uint8_t>(d, d + n)});
    if (g_onTmc) g_onTmc(tx, d);
    return n;
  }
};
