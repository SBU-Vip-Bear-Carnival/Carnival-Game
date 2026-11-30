// Host stand-in for the STM32duino core, one M5P in one process (sim.cpp). One clock, in us. HardwareTimer ticks run the
// sketch's ISR whenever the clock passes a tick, unless interrupts are off (then one tick stays pending, as on the chip).
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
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

// Pin names as the core spells them: PA1 ... PD9. Only the pins the game uses (the E10 pin table); 16 to a port.
#define PIN_OF(port, n) (((port) - 'A') * 16 + (n))
const int PA1 = PIN_OF('A', 1), PA2 = PIN_OF('A', 2), PA10 = PIN_OF('A', 10), PA13 = PIN_OF('A', 13), PA14 = PIN_OF('A', 14), PA15 = PIN_OF('A', 15);
const int PB3 = PIN_OF('B', 3), PB4 = PIN_OF('B', 4), PB5 = PIN_OF('B', 5), PB6 = PIN_OF('B', 6), PB7 = PIN_OF('B', 7), PB8 = PIN_OF('B', 8);
const int PB9 = PIN_OF('B', 9), PB15 = PIN_OF('B', 15), PC2 = PIN_OF('C', 2), PC3 = PIN_OF('C', 3), PC8 = PIN_OF('C', 8), PC9 = PIN_OF('C', 9);
const int PC10 = PIN_OF('C', 10), PC11 = PIN_OF('C', 11), PC12 = PIN_OF('C', 12), PC14 = PIN_OF('C', 14), PD2 = PIN_OF('D', 2), PD3 = PIN_OF('D', 3);
const int PD6 = PIN_OF('D', 6), PD8 = PIN_OF('D', 8), PD9 = PIN_OF('D', 9);
#undef PIN_OF

inline unsigned long long g_now;   // us
inline int g_delays, g_irqOff;
inline bool g_inIsr, g_irqPending, g_timerOn;
inline unsigned long long g_nextTick, g_tickUs;
inline void (*g_isr)() = nullptr;
const unsigned ISR_US = 6;   // an ISR's entry, the HAL dispatch and its body, ~400 cycles at 64 MHz: taken from the main loop
inline void advance(unsigned long long us) {   // main-loop time passes (or an ISR's own delay); the timer ticks in it
  if (g_inIsr) { g_now += us; return; }
  unsigned long long end = g_now + us;
  while (g_timerOn && g_nextTick <= end) {
    unsigned long long at = g_nextTick;
    g_nextTick += g_tickUs;
    if (g_irqOff) { g_irqPending = true; continue; }
    g_now = at;
    g_inIsr = true;
    g_isr();
    g_inIsr = false;
    end += g_now - at + ISR_US;
  }
  g_now = end;
}
inline unsigned long long g_lost;   // us the core's clock has lost to NeoPixel's show(), which resets SysTick (see Adafruit_NeoPixel.h)
inline unsigned long millis() { return (unsigned long)((g_now - g_lost) / 1000); }
inline unsigned long micros() { return (unsigned long)(g_now - g_lost); }
inline void delay(unsigned long ms) { g_delays++; advance(ms * 1000ULL); }
inline void delayMicroseconds(unsigned us) { advance(us); }
inline void noInterrupts() { g_irqOff++; }
inline void interrupts() {
  if (--g_irqOff == 0 && g_irqPending) { g_irqPending = false; g_inIsr = true; g_isr(); g_inIsr = false; g_now += ISR_US; }
}
inline long random(long n) { return rand() % n; }
inline void randomSeed(unsigned long) {}

enum { MICROSEC_FORMAT = 1 };
const int TIM6 = 6;
struct HardwareTimer {
  HardwareTimer(int) {}
  void setOverflow(uint32_t n, int) { g_tickUs = n; }
  void attachInterrupt(void (*f)()) { g_isr = f; }
  void resume() { g_timerOn = true; g_nextTick = g_now + g_tickUs; }
};

// The sim's rig answers the switch pins and sees the STEP / DIR / EN writes.
inline int g_pin[64], g_analog[64];   // g_analog: 12-bit counts
inline int g_adcBits = 10;            // the core's default until the sketch calls analogReadResolution()
inline void (*g_onWrite)(int pin, int v) = nullptr;
inline int (*g_onRead)(int pin) = nullptr;   // -1: the pin's own level
inline void pinMode(int pin, int mode) { if (mode == INPUT_PULLUP) g_pin[pin] = HIGH; }
inline void digitalWrite(int pin, int v) {
  if (g_onWrite) g_onWrite(pin, v);
  g_pin[pin] = v;
}
inline int digitalRead(int pin) {
  int v = g_onRead ? g_onRead(pin) : -1;
  return v < 0 ? g_pin[pin] : v;
}
inline void analogReadResolution(int bits) { g_adcBits = bits; }
inline int analogRead(int pin) { advance(25); return g_analog[pin] >> (12 - g_adcBits); }   // a conversion on the G0 ADC

// The USB serial: a test types into `in` and reads what the sketch answered from `out` (one "\n" a println).
struct FakeSerial {
  std::string in, out;
  void begin(unsigned long) {}
  int available() { return (int)in.size(); }
  int read() { int c = (uint8_t)in[0]; in.erase(0, 1); return c; }
  int availableForWrite() { return 4096; }   // room for any reply
  void println(const char *s) { out += s; out += '\n'; }
};
inline FakeSerial Serial;
