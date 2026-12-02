// Host stand-in for the Arduino AVR core, three Unos in one process (sim.cpp): each board has its own clock, pins,
// Serial and EEPROM, picked by g_board while that board runs. Serial lines carry bytes at 9600 baud (1.04 ms a byte).
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
static const int A0 = 14, A1 = 15, A2 = 16, A3 = 17;
typedef uint8_t byte;
#define PI 3.1415926535897932384626433832795
#define constrain(x, lo, hi) ((x) < (lo) ? (lo) : (x) > (hi) ? (hi) : (x))
class __FlashStringHelper;   // one address space here: flash strings are plain strings
#define F(s) (reinterpret_cast<const __FlashStringHelper *>(s))
#define PSTR(s) (s)
#define PGM_P const char *
#define snprintf_P snprintf
#define strcpy_P strcpy
#define strncpy_P strncpy
inline char *ltoa(long v, char *b, int) { snprintf(b, 12, "%ld", v); return b; }

enum { BRAIN, TRACK, LIGHTS };
inline int g_board = BRAIN;
inline unsigned long long g_now[3];   // each board's clock, us
inline int g_delays[3];
inline unsigned long millis() { return (unsigned long)(g_now[g_board] / 1000); }
inline unsigned long micros() { return (unsigned long)g_now[g_board]; }
inline void delay(unsigned long ms) { g_now[g_board] += ms * 1000ULL; g_delays[g_board]++; }
inline void delayMicroseconds(unsigned us) { g_now[g_board] += us; }
inline long random(long n) { return rand() % n; }
inline void randomSeed(unsigned long) {}

// Pins D0-D13, A0-A5. The sim's rig answers the Track Uno's switch pins and sees its STEP/DIR/EN writes.
inline int g_pin[3][20], g_analog[3][20];
inline void (*g_onWrite)(int board, int pin, int v) = nullptr;
inline int (*g_onRead)(int board, int pin) = nullptr;   // -1: the pin's own level
inline void pinMode(int pin, int mode) { if (mode == INPUT_PULLUP) g_pin[g_board][pin] = HIGH; }
inline void digitalWrite(int pin, int v) {
  if (g_onWrite) g_onWrite(g_board, pin, v);
  g_pin[g_board][pin] = v;
}
inline int digitalRead(int pin) {
  int v = g_onRead ? g_onRead(g_board, pin) : -1;
  return v < 0 ? g_pin[g_board][pin] : v;
}
inline int analogRead(int pin) { g_now[g_board] += 112; return g_analog[g_board][pin]; }

struct Wire {   // one UART line at 9600
  std::deque<std::pair<unsigned long long, char>> q;   // arrival time, byte
  unsigned long long busyUntil = 0;
  void put(char c, unsigned long long now) { busyUntil = std::max(busyUntil, now) + 1042; q.push_back({busyUntil, c}); }
  bool ready(unsigned long long now) const { return !q.empty() && q.front().first <= now; }
  int available(unsigned long long now) const {
    int n = 0;
    for (auto &b : q) { if (b.first > now) break; n++; }
    return n;
  }
  int read(unsigned long long now) {
    if (!ready(now)) return -1;
    int c = (uint8_t)q.front().second;
    q.pop_front();
    return c;
  }
  int pending(unsigned long long now) const {   // bytes still being sent
    int n = 0;
    for (auto it = q.rbegin(); it != q.rend() && it->first > now; ++it) n++;
    return n;
  }
};
// Brain D1 -> Track D0 and Lights D0 (one line, two listeners); Track D1 -> Brain D7.
inline Wire g_brainToTrack, g_brainToLights, g_trackToBrain, g_usbToBrain;
inline bool g_statusOverUsb = false;   // no Track D1 -> Brain D7 wire: the Mac relays the status to the Brain's USB
inline int g_txLost = 0;   // Brain bytes written with TX switched off: lost on the real board
inline unsigned long long g_lineStartUs[3];   // when each board began writing its current line
#define SERIAL_TX_BUFFER_SIZE 64
inline void (*g_onLine)(int board, const std::string &line) = nullptr;

// The UART registers the Brain switches its TX with (only TXEN0 is kept; TXC0 = its line is idle).
inline uint8_t g_ucsr0b[3];
#define TXEN0 3
#define UDRIE0 5
#define TXC0 6
#define _BV(b) (1 << (b))
#define UCSR0B g_ucsr0b[g_board]
#define UCSR0A (g_brainToTrack.busyUntil <= g_now[g_board] ? _BV(TXC0) : 0)

struct FakeSerial {
  std::string partial[3];
  void begin(unsigned long) { g_ucsr0b[g_board] |= _BV(TXEN0); }
  Wire *rx() { return g_board == TRACK ? &g_brainToTrack : g_board == LIGHTS ? &g_brainToLights : &g_usbToBrain; }
  size_t write(uint8_t c) {
    int b = g_board;
    unsigned long long &now = g_now[b];
    if (b == BRAIN) {
      if (!(g_ucsr0b[b] & _BV(TXEN0))) { g_txLost++; return 1; }
      while (g_brainToTrack.pending(now) >= 63) now += 100;   // the 64-byte TX buffer is full: write() waits
      g_brainToTrack.put(c, now);
      g_brainToLights.put(c, now);
    } else if (b == TRACK) (g_statusOverUsb ? g_usbToBrain : g_trackToBrain).put(c, now);
    if (partial[b].empty() && c != '\n' && c != '\r') g_lineStartUs[b] = now;
    if (c == '\n') { if (g_onLine) g_onLine(b, partial[b]); partial[b].clear(); }
    else if (c != '\r') partial[b] += (char)c;
    return 1;
  }
  void print(const char *s) { while (*s) write(*s++); }
  void print(char *s) { print((const char *)s); }
  void print(char c) { write(c); }
  template <class T> void print(T v) { print(std::to_string(v).c_str()); }
  void println() { print("\r\n"); }
  template <class T> void println(T v) { print(v); println(); }
  int available() { return rx() ? rx()->available(g_now[g_board]) : 0; }
  int read() { return rx() ? rx()->read(g_now[g_board]) : -1; }
  int availableForWrite() { return 63 - g_brainToTrack.pending(g_now[g_board]); }
};
inline FakeSerial Serial;
