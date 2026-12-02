// Host-side stand-in for the Arduino core: a virtual clock, a pin table and a fake track.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <sstream>
#include <vector>

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
static const int A0 = 76, A1 = 77, A2 = 78;
typedef uint8_t byte;

inline unsigned long long g_us = 0;
inline bool g_inLoop = false;
inline int g_delayInLoop = 0;
inline unsigned long millis() { return (unsigned long)(g_us / 1000); }
inline unsigned long micros() { return (unsigned long)g_us; }
inline void delay(unsigned long ms) {
  g_us += (unsigned long long)ms * 1000;
  if (g_inLoop) g_delayInLoop++;
}
inline void delayMicroseconds(unsigned int us) { g_us += us; }
inline long map(long x, long inMin, long inMax, long outMin, long outMax) {
  return (x - inMin) * (outMax - outMin) / (inMax - inMin) + outMin;
}

inline int g_pin[128];
inline bool g_driven[128];
inline int g_analog[128];
struct PinInit {
  PinInit() {
    for (int i = 0; i < 128; i++) { g_pin[i] = HIGH; g_driven[i] = false; g_analog[i] = 0; }
    g_analog[A0] = 3000; g_analog[A1] = 3000;   // bench idle 2,500-3,080 (2026-10-02)
  }
};
inline PinInit g_pinInit;

struct World {
  long len = 3000;
  long carriage[2] = {1500, 1500};
  int trueHomeDir[2] = {LOW, LOW};
  long steps[2] = {0, 0};
  long minPos[2] = {1500, 1500};
  bool enLowSeen[2] = {false, false};
  int stepPin[2] = {-1, -1}, dirPin[2] = {-1, -1}, enPin[2] = {-1, -1}, homePin[2] = {-1, -1},
      endPin[2] = {-1, -1};
  unsigned long long lastDirUs[2] = {0, 0};
  int violations = 0;
  int limitPressed = -1;            // boot() copies config LIMIT_PRESSED
  bool limitsLoose = false;         // NC wire/ground off: both switches read pressed
  bool recordSteps = false;
  std::vector<unsigned long long> stepTimes;   // track 1 step edges, when recordSteps
  std::vector<long> stepPos;                   // track 1 carriage after each recorded step
};
// Set by the sim: true while a track runs faster than START_US. LCD bytes and non-dot LED frames
// then count as faults (they block the loop for ms on the real board).
inline bool (*g_fastMotion)() = nullptr;
inline int g_lcdFast = 0, g_showFastBad = 0;
inline World g_world;

inline void pinMode(int pin, int mode) {
  if (pin < 0 || pin >= 128) return;
  if (mode == INPUT_PULLUP && !g_driven[pin]) g_pin[pin] = HIGH;
}
inline void digitalWrite(int pin, int v) {
  if (pin < 0 || pin >= 128) return;
  World &w = g_world;
  for (int t = 0; t < 2; t++) {
    if (pin == w.stepPin[t] && g_pin[pin] == LOW && v == HIGH) {
      w.carriage[t] += (g_pin[w.dirPin[t]] == w.trueHomeDir[t]) ? -1 : +1;
      if (w.carriage[t] < -50) w.carriage[t] = -50;
      if (w.carriage[t] > w.len + 50) w.carriage[t] = w.len + 50;
      w.steps[t]++;
      if (t == 0 && w.recordSteps) { w.stepTimes.push_back(g_us); w.stepPos.push_back(w.carriage[t]); }
      if (w.carriage[t] < w.minPos[t]) w.minPos[t] = w.carriage[t];
      if (g_us - w.lastDirUs[t] < 50000) w.violations++;
    }
    if (pin == w.dirPin[t] && g_pin[pin] != v) w.lastDirUs[t] = g_us;
    if (pin == w.enPin[t] && v == LOW) w.enLowSeen[t] = true;
  }
  g_pin[pin] = v;
}
inline int digitalRead(int pin) {
  if (pin < 0 || pin >= 128) return HIGH;
  World &w = g_world;
  for (int t = 0; t < 2; t++) {
    bool on = w.limitsLoose || (pin == w.homePin[t] ? w.carriage[t] <= 0 : w.carriage[t] >= w.len);
    if (pin == w.homePin[t] || pin == w.endPin[t]) return on ? w.limitPressed : !w.limitPressed;
  }
  return g_pin[pin];
}
inline int analogRead(int pin) { return (pin < 0 || pin >= 128) ? 0 : g_analog[pin]; }
inline void analogReadResolution(int) {}

struct FakeSerial {
  std::string out, in;
  size_t inPos = 0;
  std::vector<uint8_t> raw;
  void begin(unsigned long) {}
  template <typename T> void print(T v) { std::ostringstream s; s << v; out += s.str(); }
  void print(double v, int digits) {
    char b[64]; snprintf(b, sizeof b, "%.*f", digits, v); out += b;
  }
  void println() { out += "\r\n"; }
  template <typename T> void println(T v) { print(v); println(); }
  void println(double v, int digits) { print(v, digits); println(); }
  int available() { return (int)(in.size() - inPos); }
  int read() { return inPos < in.size() ? (uint8_t)in[inPos++] : -1; }
  size_t write(const uint8_t *b, size_t n) { raw.insert(raw.end(), b, b + n); return n; }
  size_t write(uint8_t b) { raw.push_back(b); return 1; }
};
inline FakeSerial Serial, Serial1;
