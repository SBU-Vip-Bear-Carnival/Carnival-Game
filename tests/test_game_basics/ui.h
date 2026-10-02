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
void lcdTick(unsigned long now) {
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

enum LedPattern { LED_SOLID, LED_BAR, LED_BLINK, LED_BAR_BLINK };
struct LedWant { LedPattern p; uint32_t color; int lit; } ledWant = {LED_SOLID, 0, 0};
struct LedSig { LedPattern p; uint32_t color; int lit, phase; } ledHave = {LED_SOLID, 1, -1, -1};
unsigned long ledLastMs = 0;

uint32_t RED() { return Adafruit_NeoPixel::Color(60, 0, 0); }
uint32_t GREEN() { return Adafruit_NeoPixel::Color(0, 60, 0); }
uint32_t BLUE() { return Adafruit_NeoPixel::Color(0, 0, 60); }
uint32_t AMBER() { return Adafruit_NeoPixel::Color(60, 30, 0); }
uint32_t ORANGE() { return Adafruit_NeoPixel::Color(60, 20, 0); }
uint32_t PURPLE() { return Adafruit_NeoPixel::Color(60, 0, 60); }
uint32_t CYAN() { return Adafruit_NeoPixel::Color(0, 40, 40); }
uint32_t GREY() { return Adafruit_NeoPixel::Color(20, 20, 20); }

void ledSet(LedPattern p, uint32_t color, int lit) {
  ledWant.p = p; ledWant.color = color; ledWant.lit = lit;
}

void ledTick(unsigned long now) {
  if (now - ledLastMs < LED_MIN_INTERVAL_MS) return;
  ledLastMs = now;
  int phase = (int)((now / 250) & 1);
  if (ledWant.p == LED_SOLID || ledWant.p == LED_BAR) phase = 0;   // no blink = no redraw on phase
  if (ledHave.p == ledWant.p && ledHave.color == ledWant.color && ledHave.lit == ledWant.lit &&
      ledHave.phase == phase) return;
  ledHave.p = ledWant.p; ledHave.color = ledWant.color; ledHave.lit = ledWant.lit;
  ledHave.phase = phase;
  strip.clear();
  if (ledWant.p == LED_SOLID || (ledWant.p == LED_BLINK && phase)) {
    strip.fill(ledWant.color);
  } else if (ledWant.p == LED_BAR || (ledWant.p == LED_BAR_BLINK && phase)) {
    for (int i = 0; i < ledWant.lit && i < LED_COUNT; i++) strip.setPixelColor(i, ledWant.color);
  }
  strip.show();
}

// ponytail: blocking colour check with delay(), setup() only - a dead colour channel shows here.
void ledSelfTest() {
  uint32_t cols[3] = {RED(), GREEN(), BLUE()};
  for (int i = 0; i < 3; i++) { strip.fill(cols[i]); strip.show(); delay(300); }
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
