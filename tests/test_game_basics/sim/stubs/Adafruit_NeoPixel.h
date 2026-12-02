#pragma once
#include <cstdint>
#include <vector>
#define NEO_GRB 0
#define NEO_KHZ800 0
struct Adafruit_NeoPixel {
  std::vector<uint32_t> px;
  std::vector<std::vector<uint32_t>> frames;
  int shows = 0;
  Adafruit_NeoPixel(uint16_t n, int, int) : px(n, 0) {}
  void begin() {}
  void setBrightness(uint8_t) {}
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
  void setPixelColor(uint16_t i, uint32_t c) { if (i < px.size()) px[i] = c; }
  void fill(uint32_t c = 0, uint16_t first = 0, uint16_t count = 0) {
    size_t end = count ? first + count : px.size();
    for (size_t i = first; i < end && i < px.size(); i++) px[i] = c;
  }
  void clear() { fill(0); }
  void show() {
    frames.push_back(px); shows++;
    if (g_fastMotion && g_fastMotion() && px.size() > 2) {   // only a one-LED change is allowed
      uint32_t bg = px[0] == px[1] ? px[0] : px[2];
      int odd = 0;
      for (uint32_t c : px) if (c != bg) odd++;
      if (odd > 1) g_showFastBad++;
    }
  }
  uint16_t numPixels() { return (uint16_t)px.size(); }
};
