// carnival.ino: the whole game on one BIGTREETECH Manta M5P V1.0 (STM32G0B1RET6, STM32duino core). The three Uno sketches
// merged: this file, game.h, admin.h, plates.h, panel.h (the Brain: the GIGA carnival game, ported), track.h (the Track:
// two TMC2209 drivers, stepped from a timer ISR) and lights.h (the Lights). The serial links between them are plain calls.
// Pins (the E10 pin table; Marlin's pins_BTT_MANTA_M5P_V1_0.h agrees):
//   Buttons to GND (INPUT_PULLUP), EXP2: PB8 FORWARD, PC10 STOP, PB9 SLOWER, PB15 FASTER, PC12 REVERSE. Never EXP2-8: MCU reset.
//   LCD 16x2, 4-bit, EXP1: RS PD6, E PB3, D4-D7 PB5 PB4 PB7 PB6.   Plates: TH0 PA1, TH1 PA2 (plate to GND; the board's 4.7k
//   pull-up to 3.3 V is the divider).   Strips: RGB1 PC11, RGB2 PC14.   Tracks: M1 and M2 (track.h).
// Settings and the Track's learned HOME direction and length live in the chip's flash-emulated EEPROM: one page, one erase a
// save. Nothing calls delay() but the TMC2209 setup before a move.
// Serial (USB, 115200): the GIGA's console keys and m<track> <steps> (admin.h; h lists them). Not ported from the GIGA: the
// lights.html tuning, LED align and the jog test, VIRTUAL_TRACK
// (TRACK_COUNT is T2_ON), the double-tap homing (the Track homes; E2/E4/E5 -> E3).
#include <LiquidCrystal.h>
#include <SoftwareSerial.h>
#include <EEPROM.h>
#include <Adafruit_NeoPixel.h>

#ifndef WIN_PRESSES
#define WIN_PRESSES 10   // presses to win by default (a hop is a tenth of the track, 2026-11-24); admin: 3-30
#endif
#ifndef T2_ON
#define T2_ON 1   // 1: both tracks, VS (all four switches and M2 checked on the M5P, 2026-12-02); 0: track 1 only, Solo
#endif

// --- pins ---
#define BTN_PINS {PB8, PC10, PB9, PB15, PC12}   // FORWARD, STOP, SLOWER, FASTER, REVERSE
#define LCD_PINS PD6, PB3, PB5, PB4, PB7, PB6   // RS, E, D4, D5, D6, D7
#define PLATE_PINS {PA1, PA2}                   // TH0, TH1

// --- tuning (the GIGA's config/tuning.h; the plate numbers are its 12-bit ones: analogReadResolution(12)) ---
const int NUM_TRACKS = 1 + T2_ON, TRACK_LEDS = 30;
const long REST = 100;          // the game's 0: the Track's HOME back-off. maxPos stops REST short of END, then creeps
const long SOFT_MARGIN = 500;   // track.h: a track without a working END has its soft END this short of T1's length
const unsigned long START_US = 1500;              // track.h: creeps into a switch at this
const unsigned long CRUISE_US[3] = {1000, 850, 700};   // game speed slow, normal, fast. Bench 2026-11-24: 400 lost
                                                       // >1,600 steps a race (stealthChop, 0.61 A); 1000 (the measure) none
const unsigned long PLATE_READ_MS = 5, PLATE_DEBOUNCE_MS = 50, PLATE_MIN_PRESS_MS = 100;
const unsigned long PLATE_RELEASE_MS = 150, PLATE_REARM_MS = 2000;
const int PLATE_IDLE_MAX = 3400, PLATE_FALLBACK_THRESHOLD = 200, PLATE_UNPLUGGED = 4000;   // open reads 4095
const unsigned long CAL_MS = 2000, CAL_STEP_OFF_MS = 10000;
const int PLATE_NOISE_PERCENT = 15;
const char *const LEVEL_NAMES[4] = {"Easy", "Medium", "Hard", "Super"};
const unsigned long LEVEL_GRACE_MS[4] = {0, 2000, 1000, 500}, LEVEL_SLIDE_US[4] = {0, 10000, 5000, 2500};
const unsigned long SOLO_PAIR_MS = 300, GAME_IDLE_MS = 30000, SLEEP_MS = 600000;
const unsigned long COUNT_STEP_MS = 800, FINALE_MS = 4000, BREATH_MS = 1200;   // lights anim_table.h defaults
const unsigned long SPLASH_MS = 1000, CHECK_MS = 700, WARN_MS = 2000;
const unsigned long BUTTON_DEBOUNCE_MS = 20, LCD_MIN_INTERVAL_MS = 100;

// --- flash: one page, held in RAM; eePut() fills it, eeprom_buffer_flush() is the one erase ---
const int EE_CFG = 0, EE_HOME = 16, EE_LEN = 20, EE_BUILD = 24;   // the Settings; the Track's HOME levels (2 bytes), length (4 bytes); the build that measured it
const char BUILD[] = __DATE__ " " __TIME__;   // a new upload is a new stamp: the Track measures again (track.h begin)
void eeGet(int a, void *p, size_t n) { for (size_t i = 0; i < n; i++) ((uint8_t *)p)[i] = eeprom_buffered_read_byte(a + i); }
void eePut(int a, const void *p, size_t n) { for (size_t i = 0; i < n; i++) eeprom_buffered_write_byte(a + i, ((const uint8_t *)p)[i]); }

// --- settings ---
const uint8_t SETTINGS_VERSION = 3;   // bump when the struct or a default changes: an older save is ignored
const uint8_t WIN_MIN = 3, WIN_MAX = 30;
struct Settings {
  uint8_t version;
  uint8_t pressPercent;   // plate pressed = below this % of its idle (50-90; lower = harder press)
  uint8_t winPresses;     // presses to win (WIN_MIN-WIN_MAX)
  uint8_t speed;          // game speed: 0 slow, 1 normal, 2 fast
  uint8_t calm;           // lights: 0 Party, 1 Calm (no sparkles, slower, half brightness)
  uint8_t brightness;     // 30-120
  uint8_t mode, level;    // the last game picked in the menu: Solo/VS, Easy..Super
};
static_assert(sizeof(Settings) <= EE_HOME, "the Settings overlap the Track's bytes");
const Settings DEFAULTS = {SETTINGS_VERSION, 75, WIN_PRESSES, 2, 0, 120, 0, 0};   // 75: the 4.7k TH pull-up needs it to count the same press force (~7.8 kOhm) the Uno did at 60
Settings cfg = DEFAULTS, savedCfg = DEFAULTS;   // savedCfg: what is in flash (an edit reverts to it)

void loadSettings() {
  Settings s;
  eeGet(EE_CFG, &s, sizeof s);
  if (s.version != SETTINGS_VERSION) return;
  if (s.winPresses < WIN_MIN || s.winPresses > WIN_MAX) s.winPresses = WIN_PRESSES;
  cfg = savedCfg = s;
}

void saveSettings() {   // staff only (an admin save, a menu pick)
  if (!memcmp(&cfg, &savedCfg, sizeof cfg)) return;
  savedCfg = cfg;
  eePut(EE_CFG, &cfg, sizeof cfg);
  eeprom_buffer_flush();
}

#include "panel.h"
#include "plates.h"
#include "track.h"

// --- the Track, as the GIGA's track.h: steps from the game's 0 (REST past HOME) ---
struct Track {
  long pos, maxPos, startPos;
  bool running, towardHome, hitLimit, fastHit, home, end;
  char mode;
  long legSteps() const { return labs(pos - startPos); }   // steps into this move
} tracks[2];
long trackLen = 0;   // T1 HOME to END, from trk:: (0 = not measured yet)

void trackGo(int t, long target, unsigned long us) {   // the GIGA's trackMove; STOP held: nothing moves
  Track &k = tracks[t];
  k.hitLimit = k.fastHit = false;
  k.running = target != k.pos && btns[BTN_STOP].stable != LOW;
  if (!k.running) return;
  k.towardHome = target < k.pos;
  k.startPos = k.pos;
  trk::moveTo(t, target + REST, us);
}
void trackMoveTo(int t, long target, unsigned long us) { trackGo(t, constrain(target, 0L, tracks[t].maxPos), us); }
void trackCreep(int t, bool towardHome) { trackGo(t, towardHome ? -60000L : 60000L, START_US); }   // into a switch

void stopTracks() {
  if (!tracks[0].running && !tracks[1].running) return;
  trk::stopAll();
  tracks[0].running = tracks[1].running = false;
}

void trackHome() {
  trk::homeAll();
  for (Track &k : tracks) { k.running = true; k.hitLimit = k.fastHit = false; }
}

// The Track's state, as the Uno's status line gave it: switches and positions, each carriage's motion (trk::status), the length.
void readTrack() {
  noInterrupts();   // one instant, as the line was
  long at[2] = {trk::pos[0], trk::pos[1]};
  char mode[2] = {trk::status(0), trk::status(1)};
  bool home[2] = {trk::homeHit(0), trk::homeHit(1)}, end[2] = {trk::endHit(0), trk::endHit(1)};
  trackLen = trk::trackLen;
  interrupts();
  for (int t = 0; t < 2; t++) {
    Track &k = tracks[t];
    if (at[t] - REST != k.pos) k.towardHome = at[t] - REST < k.pos;
    k.pos = at[t] - REST;
    k.maxPos = trackLen ? trackLen - (trk::HAS_END[t] ? 0 : SOFT_MARGIN) - 2 * REST : 0;
    k.home = home[t];
    k.end = end[t];
    k.mode = mode[t];
    k.running = k.mode == 'F' || k.mode == 'R' || k.mode == 'H';
    k.hitLimit = k.mode == 'X' || k.mode == '!';
    if (k.mode == '!') k.fastHit = true;
  }
}

#include "game.h"

int motionOf(int t) { return tracks[t].running ? 1 + tracks[t].towardHome : 0; }   // 1 toward END, 2 toward HOME (lights.h)

#include "lights.h"
#include "admin.h"

void setup() { gameSetup(); }

void loop() { gameLoop(); }
