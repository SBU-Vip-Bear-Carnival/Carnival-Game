#pragma once
#include <cstdint>
#include <string>
#include <vector>
#include "Arduino.h"
#define NEO_GRB 0
#define NEO_KHZ800 0
// The sim's strip. show() costs the frame's float maths, then 35 LEDs x 30 us with interrupts off (the core's SysTick path). g_frameLabel: what the frame shows, for the flash check.
inline std::string (*g_frameLabel)() = nullptr;
inline int g_shows;   // show() calls so far (the sim checks at most one per loop pass while a track moves)
struct Frame { unsigned long long us; std::vector<uint32_t> px; std::string label; };
struct Adafruit_NeoPixel {
  std::vector<uint32_t> px;
  std::vector<Frame> frames;   // every show(), after brightness, with its time
  uint8_t bright = 0;
  int pin;
  Adafruit_NeoPixel(uint16_t n, int pin, int) : px(n, 0), pin(pin) {}
  void begin() {}
  void setBrightness(uint8_t b) { bright = b + 1; }   // the library stores b + 1 too
  static uint32_t Color(uint8_t r, uint8_t g, uint8_t b) {
    return (uint32_t)r << 16 | (uint32_t)g << 8 | b;
  }
  // Same maths as the library's ColorHSV (hue 0-65535), and a plain gamma 2.6 table stand-in.
  static uint32_t ColorHSV(uint16_t hue, uint8_t sat = 255, uint8_t val = 255) {
    uint8_t r, g, b;
    hue = (hue * 1530L + 32768) / 65536;
    if (hue < 510) { b = 0; if (hue < 255) { r = 255; g = hue; } else { r = 510 - hue; g = 255; } }
    else if (hue < 1020) { r = 0; if (hue < 765) { g = 255; b = hue - 510; } else { g = 1020 - hue; b = 255; } }
    else if (hue < 1530) { g = 0; if (hue < 1275) { r = hue - 1020; b = 255; } else { r = 255; b = 1530 - hue; } }
    else { r = 255; g = b = 0; }
    uint32_t v1 = 1 + val;
    uint16_t s1 = 1 + sat;
    uint8_t s2 = 255 - sat;
    return ((((((r * s1) >> 8) + s2) * v1) & 0xff00) << 8) | (((((g * s1) >> 8) + s2) * v1) & 0xff00) |
           (((((b * s1) >> 8) + s2) * v1) >> 8);
  }
  static uint8_t gamma8(uint8_t x) { return (uint8_t)(255.0 * __builtin_pow(x / 255.0, 2.6) + 0.5); }
  static uint32_t gamma32(uint32_t c) {
    return (uint32_t)gamma8(c >> 16 & 255) << 16 | (uint32_t)gamma8(c >> 8 & 255) << 8 | gamma8(c & 255);
  }
  void setPixelColor(uint16_t i, uint8_t r, uint8_t g, uint8_t b) {
    if (bright) { r = r * bright >> 8; g = g * bright >> 8; b = b * bright >> 8; }
    if (i < px.size()) px[i] = Color(r, g, b);
  }
  void setPixelColor(uint16_t i, uint32_t c) { setPixelColor(i, c >> 16 & 255, c >> 8 & 255, c & 255); }
  void clear() { for (auto &p : px) p = 0; }
  void show() {
    advance(5000);   // the frame's soft-float maths on the M0+ (no FPU): a guess, ~300,000 cycles
    frames.push_back({g_now, px, g_frameLabel ? g_frameLabel() : ""});
    g_shows++;
    unsigned long long clock = g_now - g_lost;
    noInterrupts();   // 35 LEDs x 30 us: the ISR waits
    advance(1050);
    // The library's STM32 path times the bits on SysTick, then writes SysTick->VAL (which clears it) and the one pending
    // tick adds a ms: the core's clock reads the next whole ms, so it loses 0.05-1.05 ms a show.
    g_lost = g_now - (clock / 1000 + 1) * 1000;
    interrupts();
  }
};
