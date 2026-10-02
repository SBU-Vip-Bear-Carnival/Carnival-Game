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
  void setPixelColor(uint16_t i, uint32_t c) { if (i < px.size()) px[i] = c; }
  void fill(uint32_t c = 0, uint16_t first = 0, uint16_t count = 0) {
    size_t end = count ? first + count : px.size();
    for (size_t i = first; i < end && i < px.size(); i++) px[i] = c;
  }
  void clear() { fill(0); }
  void show() { frames.push_back(px); shows++; }
  uint16_t numPixels() { return (uint16_t)px.size(); }
};
