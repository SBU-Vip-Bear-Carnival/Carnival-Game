// lights.ino: Lights Uno (A3). The GIGA game's light shows (lights.h, ported) on two WS2812B strips: strip 1 on D8,
// strip 2 on A0 (330R each, rev U3), 35 LEDs each: LEDs 0-4 show the track's state,
// LED 5 is at HOME and LED 34 at END. Every frame is drawn here from the game state the Brain sends on D0 at 9600, one
// variable a line: L<key><value>, key 'a' + its index in MIRROR (brain.ino mirror()). Never pixels: 9600 baud is
// ~960 bytes a second. The times a show runs from (a state, a press, a grace) are stamped here as the value arrives.
// Until the first state arrives it shows the self-test's dim rainbow: a dark strip means power or data wiring.
// Not ported from the GIGA: the live tuning from tools/lights.html and its previews (the knobs are the anim_table.h
// defaults), LED align (fixed: 5 to 34).
#include <Adafruit_NeoPixel.h>

const int LED_COUNT = 35, STATUS_LEDS = 5;
const long TRACK_STEPS_BENCH = 33650;   // places the carriage until the Track Uno has measured the track
const unsigned long LEVEL_GRACE_MS[4] = {0, 2000, 1000, 500}, HURRY_MS = 500, BREATH_MS = 1200, LED_FRAME_MS = 25;

// The light-show knobs (the GIGA's anim.h), fixed at their defaults.
#define X(g, n, group, label, type, lo, hi, def) A_##g##_##n,
enum {
#include "anim_table.h"
  A_N };
#undef X
#define X(g, n, group, label, type, lo, hi, def) def,
const uint16_t anim[A_N] = {
#include "anim_table.h"
};
#undef X
float pct(int i) { return anim[i] / 100.0f; }
#define LEVEL_HUE (anim + A_level_easy)   // Easy..Super
#define CHUNK_HUE (anim + A_paint_c1)     // the 5 stretches
#define COUNT_STEP_MS ((unsigned long)anim[A_count_step_ms])   // READY, SET (this long each), then GO
#define FINALE_MS ((unsigned long)anim[A_win_ms])              // win show: a finale, then 2 rainbow breaths

// The game state, as the Brain has it (brain.ino, game.h).
enum State { ST_BOOT, ST_SELFTEST, ST_CALIBRATE, ST_HOME, ST_MENU, ST_ATTRACT, ST_SLEEP, ST_GAME, ST_WIN, ST_RESET,
             ST_SETTINGS, ST_LIGHTTEST, ST_FAULT };
enum { MODE_SOLO, MODE_VS };
enum { GS_RETURN, GS_IDLE, GS_FORWARD, GS_SLIDE, GS_FINISH };
struct { long mode, level, calm, brightness, winPresses; int8_t ledFirst[2], ledLast[2]; } cfg =
    {0, 0, 0, 120, 10, {STATUS_LEDS, STATUS_LEDS}, {LED_COUNT - 1, LED_COUNT - 1}};
struct Track { long pos, maxPos, motion; } tracks[2];   // motion: 0 stopped, 1 toward END, 2 toward HOME
long state = ST_SELFTEST, menuIndex, pickLevel, winner, finale, faultCode, playingCount = 1, presses[2], fwdTarget[2], gs[2];
unsigned long stateEnteredMs, goMs, pressMs[2], graceMs[2];
long *const MIRROR[] = {&cfg.mode, &cfg.level, &cfg.calm, &cfg.brightness, &cfg.winPresses, &menuIndex, &pickLevel,
                        &winner, &finale, &faultCode, &playingCount, &tracks[0].pos, &tracks[1].pos, &tracks[0].maxPos,
                        &tracks[1].maxPos, &tracks[0].motion, &tracks[1].motion, &presses[0], &presses[1],
                        &fwdTarget[0], &fwdTarget[1], &gs[0], &gs[1], &state};
const int NV = sizeof MIRROR / sizeof *MIRROR;

#include "lights.h"

char line[16];
byte len;

void onLine() {
  int i = line[1] - 'a';
  if (line[0] != 'L' || i < 0 || i >= NV) return;   // Track commands and noise
  long v = atol(line + 2), *p = MIRROR[i];
  if (*p == v) return;   // the Brain's round of resends: no restart
  unsigned long now = millis();
  if (p == &state) { stateEnteredMs = now; goMs = now + 2 * COUNT_STEP_MS; }   // a game: READY, SET, then GO
  for (int s = 0; s < 2; s++) {
    if (p == &presses[s] && now - pressMs[s] >= 333) pressMs[s] = now;   // at most 3 pops a second (flash-safe), whatever the stepping rate
    if (p == &gs[s] && v == GS_IDLE) graceMs[s] = now;
  }
  *p = v;
}

void readLink() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') { line[len] = 0; if (len) onLine(); len = 0; }
    else if (len < sizeof line - 1) line[len++] = c;
  }
}

void setup() {
  Serial.begin(9600);
  pinMode(0, INPUT_PULLUP);
  for (auto &s : strips) s.begin();
}

void loop() {
  static unsigned long lastFrameMs;
  readLink();
  unsigned long now = millis();
  if (now - lastFrameMs < LED_FRAME_MS) return;
  lastFrameMs = now;
  for (int s = 0; s < 2; s++) { draw(s, now); readLink(); }   // a frame takes the Uno tens of ms: read in between
}
