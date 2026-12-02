#pragma once
// 16x2 LCD, LED strip and DFPlayer audio. Nothing here blocks except the setup()-only helpers.

LiquidCrystal lcd(LCD_RS, LCD_E, LCD_D4, LCD_D5, LCD_D6, LCD_D7);
Adafruit_NeoPixel strip(LED_COUNT, LED_PIN, NEO_GRB + NEO_KHZ800);

// ponytail: '\xFF' is the HD44780's built-in solid block; a custom glyph only if a clone lacks it.
const char BLOCK = '\xFF';

char lcdWant[2][17], lcdHave[2][17];
unsigned long lcdLastMs = 0;

void lcdSet(int row, const char *text) {
  int i = 0;
  for (; i < 16 && text[i]; i++) lcdWant[row][i] = text[i];
  for (; i < 16; i++) lcdWant[row][i] = ' ';
  lcdWant[row][16] = 0;
}

void lcdShow(const char *l1, const char *l2) { lcdSet(0, l1); lcdSet(1, l2); }

void lcdWriteRow(int row) {
  lcd.setCursor(0, row);
  lcd.print(lcdWant[row]);
  memcpy(lcdHave[row], lcdWant[row], 17);
}

// Rewrites only rows that changed, at most every LCD_MIN_INTERVAL_MS, never clear() (no flicker).
// A row write blocks ~3.7 ms, so nothing is written while a motor runs faster than START_US.
void lcdTick(unsigned long now, bool fastMotion) {
  if (fastMotion) return;
  bool diff = strcmp(lcdWant[0], lcdHave[0]) != 0 || strcmp(lcdWant[1], lcdHave[1]) != 0;
  if (!diff || now - lcdLastMs < LCD_MIN_INTERVAL_MS) return;
  for (int r = 0; r < 2; r++)
    if (strcmp(lcdWant[r], lcdHave[r]) != 0) lcdWriteRow(r);
  lcdLastMs = now;
}

// setup() only: write now, ignoring the rate limit.
void lcdNow(const char *l1, const char *l2) {
  lcdShow(l1, l2);
  lcdWriteRow(0);
  lcdWriteRow(1);
  lcdLastMs = millis();
}

// LED_DOT_WHITE: dim white strip + one LED at the carriage in `color`. LED_DOT: only that LED.
// LED_RAINBOW: animated, drawn only while no motor runs (show() blocks ~1 ms). LED_WIN: rainbow chase
// then 3 white flashes, timed from ledSet() (motors are stopped in ST_WIN).
enum LedPattern { LED_SOLID, LED_DOT, LED_DOT_WHITE, LED_RAINBOW, LED_WIN };
struct LedWant { LedPattern p; uint32_t color; int at; } ledWant = {LED_SOLID, 0, 0};
struct LedSig { LedPattern p; uint32_t color; int at; } ledHave = {LED_SOLID, 1, -1};
unsigned long ledLastMs = 0, ledSetMs = 0;
const unsigned long LED_ANIM_MS = 30, WIN_CHASE_MS = 1800, WIN_FLASH_MS = 80;

uint32_t RED() { return Adafruit_NeoPixel::Color(60, 0, 0); }
uint32_t GREEN() { return Adafruit_NeoPixel::Color(0, 60, 0); }
uint32_t BLUE() { return Adafruit_NeoPixel::Color(0, 0, 60); }
uint32_t AMBER() { return Adafruit_NeoPixel::Color(60, 30, 0); }
uint32_t ORANGE() { return Adafruit_NeoPixel::Color(60, 20, 0); }
uint32_t PURPLE() { return Adafruit_NeoPixel::Color(60, 0, 60); }
uint32_t CYAN() { return Adafruit_NeoPixel::Color(0, 40, 40); }
uint32_t WHITE() { return Adafruit_NeoPixel::Color(255, 255, 255); }
uint32_t DIM_WHITE() { return Adafruit_NeoPixel::Color(18, 18, 18); }

uint32_t rainbowAt(int i, uint16_t shift) {
  return strip.gamma32(strip.ColorHSV((uint16_t)(i * 65535L / LED_COUNT) + shift, 255, 255));
}

void ledSet(LedPattern p, uint32_t color, int at) {
  if (p != ledWant.p) ledSetMs = millis();
  ledWant.p = p; ledWant.color = color; ledWant.at = at;
}

// LED index for a track position: LED 0 = home (the start switch), LED_COUNT-1 = the finish.
int ledAt(long pos, long span) {
  if (span <= 0) span = TRACK_STEPS_BENCH;
  if (pos < 0) pos = 0;
  if (pos > span) pos = span;
  return (int)((pos * (LED_COUNT - 1) + span / 2) / span);
}

void ledTick(unsigned long now, bool motorRunning) {
  if (ledWant.p == LED_RAINBOW || ledWant.p == LED_WIN) {
    if (motorRunning || now - ledLastMs < LED_ANIM_MS) return;
    ledLastMs = now;
    ledHave.p = ledWant.p;
    unsigned long t = now >= ledSetMs ? now - ledSetMs : 0;   // ledSet may read a later millis()
    if (ledWant.p == LED_RAINBOW) {
      for (int i = 0; i < LED_COUNT; i++) strip.setPixelColor(i, rainbowAt(i, (uint16_t)(now * 40)));
    } else if (t < WIN_CHASE_MS) {
      for (int i = 0; i < LED_COUNT; i++) strip.setPixelColor(i, rainbowAt(i, (uint16_t)(t * 80)));
    } else {
      long k = (long)((t - WIN_CHASE_MS) / WIN_FLASH_MS);   // white, off, white, off, white, off
      if (k < 6 && k % 2 == 0) strip.fill(WHITE());
      else strip.clear();
    }
    strip.show();
    return;
  }
  if (now - ledLastMs < LED_MIN_INTERVAL_MS) return;
  if (ledHave.p == ledWant.p && ledHave.color == ledWant.color && ledHave.at == ledWant.at) return;
  ledLastMs = now;
  ledHave.p = ledWant.p; ledHave.color = ledWant.color; ledHave.at = ledWant.at;
  strip.clear();
  if (ledWant.p == LED_SOLID) strip.fill(ledWant.color);
  else {
    if (ledWant.p == LED_DOT_WHITE) strip.fill(DIM_WHITE());
    strip.setPixelColor(ledWant.at, ledWant.color);
  }
  strip.show();
}

// ponytail: blocking colour check with delay(), setup() only - a dead colour channel shows here.
void ledSelfTest() {
  uint32_t cols[3] = {RED(), GREEN(), BLUE()};
  for (int i = 0; i < 3; i++) { strip.fill(cols[i]); strip.show(); delay(300); }
  for (int i = 0; i < LED_COUNT; i++) {   // rainbow sweep 0 -> 28: every LED, in order
    strip.clear(); strip.setPixelColor(i, rainbowAt(i, 0)); strip.show(); delay(25);
  }
  strip.clear();
  strip.show();
}

// ponytail: raw 10-byte DFPlayer frames instead of a library; AUDIO_ENABLED=false until wired.
void dfSend(uint8_t cmd, uint16_t param) {
  if (!AUDIO_ENABLED) return;
  uint8_t hi = param >> 8, lo = param & 0xFF;
  uint16_t chk = (uint16_t)(0 - (0xFF + 0x06 + cmd + 0 + hi + lo));
  uint8_t f[10] = {0x7E, 0xFF, 0x06, cmd, 0x00, hi, lo, (uint8_t)(chk >> 8), (uint8_t)(chk & 0xFF),
                   0xEF};
  Serial1.write(f, 10);
}
void dfPlay(int n) { dfSend(0x03, n); }
void dfVolume(int v) { dfSend(0x06, v); }
