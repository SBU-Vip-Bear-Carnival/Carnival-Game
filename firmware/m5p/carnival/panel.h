#pragma once
// The control panel: 5 buttons (INPUT_PULLUP, pressed = LOW) and the 16x2 LCD. Nothing blocks.
// From the GIGA's hardware/panel.h; row texts may come from flash (F("...")) to spare the Uno's RAM.

enum { BTN_FORWARD, BTN_STOP, BTN_SLOWER, BTN_FASTER, BTN_REVERSE };
const int BTN_PIN[5] = BTN_PINS;
const char *const BTN_NAMES[5] = {"FORWARD", "STOP", "SLOWER", "FASTER", "REVERSE"};
struct Btn { int lastRaw, stable; unsigned long lastChangeMs; bool event; } btns[5];

void buttonsBegin() {
  for (int i = 0; i < 5; i++) {
    pinMode(BTN_PIN[i], INPUT_PULLUP);
    // A button held at boot reads LOW here, so it gives no event until released and pressed again.
    btns[i].lastRaw = btns[i].stable = digitalRead(BTN_PIN[i]);
    btns[i].lastChangeMs = 0;
    btns[i].event = false;
  }
}

void readButtons(unsigned long now) {
  for (int i = 0; i < 5; i++) {
    Btn &b = btns[i];
    int raw = digitalRead(BTN_PIN[i]);
    if (raw != b.lastRaw) { b.lastRaw = raw; b.lastChangeMs = now; }
    if (raw != b.stable && now - b.lastChangeMs >= BUTTON_DEBOUNCE_MS) {
      b.stable = raw;
      if (raw == LOW) b.event = true;
    }
  }
}

bool takeButton(int i) {
  bool e = btns[i].event;
  btns[i].event = false;
  return e;
}

bool stopHeld() { return digitalRead(BTN_PIN[BTN_STOP]) == LOW; }

LiquidCrystal lcd(LCD_PINS);
char lcdWant[2][17], lcdHave[2][17];
unsigned long lcdLastMs = 0, lcdHoldMs = 0;   // lcdHoldMs: a notice stays up until then
// Glyph '\x01': an empty progress cell ('\xFF' is the built-in full block).
uint8_t GLYPH_BOX[8] = {0x1F, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1F, 0};

void lcdBegin() {
  lcd.begin(16, 2);
  lcd.createChar(1, GLYPH_BOX);
}

void lcdSet(int row, const char *text) {
  int i = 0;
  for (; i < 16 && text[i]; i++) lcdWant[row][i] = text[i];
  for (; i < 16; i++) lcdWant[row][i] = ' ';
  lcdWant[row][16] = 0;
}
void lcdSet(int row, const __FlashStringHelper *text) {
  char b[17];
  strncpy_P(b, (PGM_P)text, 16);
  b[16] = 0;
  lcdSet(row, b);
}

template <class A, class B> void lcdShow(A l1, B l2) { lcdSet(0, l1); lcdSet(1, l2); }

// Rewrites only rows that changed, at most every LCD_MIN_INTERVAL_MS, never clear() (no flicker).
void lcdTick(unsigned long now) {
  if (now < lcdHoldMs || now - lcdLastMs < LCD_MIN_INTERVAL_MS) return;
  for (int r = 0; r < 2; r++) {
    if (strcmp(lcdWant[r], lcdHave[r]) == 0) continue;
    lcd.setCursor(0, r);
    lcd.print(lcdWant[r]);
    memcpy(lcdHave[r], lcdWant[r], 17);
    lcdLastMs = now;
  }
}

// Show this now and keep it up WARN_MS, whatever the next screen asks for meanwhile.
template <class A, class B> void lcdNotice(A l1, B l2, unsigned long now) {
  lcdShow(l1, l2);
  lcdHoldMs = 0;
  lcdLastMs = now - LCD_MIN_INTERVAL_MS;
  lcdTick(now);
  lcdHoldMs = now + WARN_MS;
}
