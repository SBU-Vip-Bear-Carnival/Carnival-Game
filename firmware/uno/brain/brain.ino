// brain.ino: Brain Uno (A2). The GIGA carnival game (firmware/carnival: game.h, admin.h, plates.h, panel.h, ported
// here): it reads the plates and buttons, runs the game and the admin panel on the LCD, and commands the Track Uno
// (motion, homing) and the Lights Uno (the shows).
//   Buttons to GND (INPUT_PULLUP): D2 FORWARD, D3 STOP, D4 SLOWER, D5 FASTER, D6 REVERSE
//   LCD 16x2, 4-bit: RS D9, E D10, D4-D7 on D11 D12 D13 A2.   Plates: 5V -> 10k -> A0 (A1) -> plate -> GND
//   Link: D1 (TX) -> Track D0 and Lights D0, 9600, one command per line. D7 <- Track D1 status lines (or the Mac relays
//   them over USB to D0, which is read too).
// TX is switched on only while sending, so the Brain never holds the shared line between commands:
// the Brain never fights an upload. But Track D0 and Lights D0 share one wire (rev U3), so pull it to upload either one.
// To the Track: TH, TM, TS with a sequence digit (track.ino); its status says where each carriage is.
// To the Lights: L<key><value>, one game variable a line (key 'a' + its index in mirror()), sent on change, and all of
// them again after each new screen, so a restarted Lights Uno catches up at the next screen (idle, the Brain keeps
// quiet). Lights lines go one at a time into an empty TX buffer, rounds 100 ms apart (the carriages and presses at
// once): a TM never waits behind more than one. Settings live in EEPROM. Nothing calls delay().
// Not ported from the GIGA: the Serial console and the lights.html tuning (D1 is the command line), LED align and the
// jog test, VIRTUAL_TRACK (TRACK_COUNT is T2_ON), the double-tap homing (the Track Uno homes; E2/E4/E5 -> E3).
#include <LiquidCrystal.h>
#include <SoftwareSerial.h>
#include <EEPROM.h>

#ifndef WIN_PRESSES
#define WIN_PRESSES 10   // presses to win by default (Lionel, 2026-11-24: a hop is a tenth of the track); admin: 3-30
#endif
#ifndef T2_ON
#define T2_ON 0   // 0: track 1 only, Solo (track 2's DIR and END wires are dead, 2026-11-24); 1: both, VS. As track.ino.
#endif

// --- pins ---
#define BTN_PINS {2, 3, 4, 5, 6}               // FORWARD, STOP, SLOWER, FASTER, REVERSE
#define LCD_PINS 9, 10, 11, 12, 13, A2         // RS, E, D4, D5, D6, D7
#define PLATE_PINS {A0, A1}
SoftwareSerial trackLink(7, 8);                // RX D7 from the Track Uno; D8 is a spare TX

// --- tuning (the GIGA's config/tuning.h; plate numbers / 4 for the 10-bit ADC) ---
const int NUM_TRACKS = 1 + T2_ON, TRACK_LEDS = 30;
const long REST = 100;          // the game's 0: the Track Uno's HOME back-off. maxPos stops REST short of END, then creeps
const long SOFT_MARGIN = 500;   // track.ino: T2's soft END is this short of T1's length
const unsigned long START_US = 1500;              // track.ino: creeps into a switch at this
const unsigned long CRUISE_US[3] = {1000, 850, 700};   // game speed slow, normal, fast. Bench 2026-11-24: 400 lost
                                                       // >1,600 steps a race (stealthChop, 0.61 A); 1000 (the measure) none
const unsigned long LINK_MS = 2000;               // homing with no Track status this long = E3
const unsigned long PLATE_READ_MS = 5, PLATE_DEBOUNCE_MS = 50, PLATE_MIN_PRESS_MS = 100;
const unsigned long PLATE_RELEASE_MS = 150, PLATE_REARM_MS = 2000;
const int PLATE_IDLE_MAX = 850, PLATE_FALLBACK_THRESHOLD = 50, PLATE_UNPLUGGED = 1000;   // open reads 1023
const unsigned long CAL_MS = 2000, CAL_STEP_OFF_MS = 10000;
const int PLATE_NOISE_PERCENT = 15;
const char *const LEVEL_NAMES[4] = {"Easy", "Medium", "Hard", "Super"};
const unsigned long LEVEL_GRACE_MS[4] = {0, 2000, 1000, 500}, LEVEL_SLIDE_US[4] = {0, 10000, 5000, 2500};
const unsigned long SOLO_PAIR_MS = 300, GAME_IDLE_MS = 30000, SLEEP_MS = 600000;
const unsigned long COUNT_STEP_MS = 800, FINALE_MS = 4000, BREATH_MS = 1200;   // lights anim_table.h defaults
const unsigned long SPLASH_MS = 1000, CHECK_MS = 700, WARN_MS = 2000;
const unsigned long BUTTON_DEBOUNCE_MS = 20, LCD_MIN_INTERVAL_MS = 100;

// --- settings (EEPROM; the GIGA kept them in flash) ---
const uint8_t SETTINGS_VERSION = 2;   // bump when the struct or a default changes: an older save is ignored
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
const Settings DEFAULTS = {SETTINGS_VERSION, 60, WIN_PRESSES, 2, 0, 120, 0, 0};
Settings cfg = DEFAULTS, savedCfg = DEFAULTS;   // savedCfg: what is in EEPROM (an edit reverts to it)

void loadSettings() {
  Settings s;
  EEPROM.get(0, s);
  if (s.version != SETTINGS_VERSION) return;
  if (s.winPresses < WIN_MIN || s.winPresses > WIN_MAX) s.winPresses = WIN_PRESSES;
  cfg = savedCfg = s;
}

void saveSettings() {   // staff only (an admin save, a menu pick)
  if (!memcmp(&cfg, &savedCfg, sizeof cfg)) return;
  savedCfg = cfg;
  EEPROM.put(0, cfg);
}

#include "panel.h"
#include "plates.h"

// --- the Track Uno, as the GIGA's track.h: steps from the game's 0 (REST past HOME) ---
struct Track {
  long pos, maxPos, startPos;
  bool running, towardHome, hitLimit, fastHit, home, end;
  char mode;
  long legSteps() const { return labs(pos - startPos); }   // steps into this move
} tracks[2];
long trackLen = 0;   // T1 HOME to END, from the Track Uno (0 = not measured yet)
char seq = '0';      // the last command's sequence digit: a status line with another one is older
unsigned long lastStatusMs = 0;

void send(const char *cmd) {   // TX on; loop() lets go of the line once the last byte is out
  UCSR0B |= _BV(TXEN0);
  Serial.println(cmd);
}

void trackSend(char c, int t = 0, long to = 0, unsigned long us = 0) {
  if (++seq > '9') seq = '0';
  char b[24];
  if (c == 'M') snprintf_P(b, sizeof b, PSTR("TM%d%c %ld %lu"), t + 1, seq, to + REST, us);
  else snprintf_P(b, sizeof b, PSTR("T%c%c"), c, seq);
  send(b);
}

void trackGo(int t, long target, unsigned long us) {   // the GIGA's trackMove; STOP held: nothing moves or is sent
  Track &k = tracks[t];
  k.hitLimit = k.fastHit = false;
  k.running = target != k.pos && btns[BTN_STOP].stable != LOW;
  if (!k.running) return;
  k.towardHome = target < k.pos;
  k.startPos = k.pos;
  trackSend('M', t, target, us);
}
void trackMoveTo(int t, long target, unsigned long us) { trackGo(t, constrain(target, 0L, tracks[t].maxPos), us); }
void trackCreep(int t, bool towardHome) { trackGo(t, towardHome ? -60000L : 60000L, START_US); }   // into a switch

void stopTracks() {
  if (!tracks[0].running && !tracks[1].running) return;
  trackSend('S');
  tracks[0].running = tracks[1].running = false;
}

void trackHome() {
  trackSend('H');
  for (Track &k : tracks) { k.running = true; k.hitLimit = k.fastHit = false; }
}

// S<h1><e1><h2><e2><m1><m2><level><q> <pos1> <pos2> <length>: switches and positions always; a carriage's motion only
// from a line that answers the last command (q == seq), so a line sent before the Track Uno read it can't undo it.
void readTrack(unsigned long now) {   // from D7, and from USB (D0) when the Mac relays it (no D7 wire)
  static char lines[2][40];
  static byte lens[2];
  for (int s = 0; s < 2; s++) while (s ? Serial.available() : trackLink.available()) {
    char c = s ? Serial.read() : trackLink.read(), *ln = lines[s];
    byte &n = lens[s];
    if (c != '\n') { if (c != '\r' && n < sizeof lines[s] - 1) ln[n++] = c; continue; }
    ln[n] = 0;
    n = 0;
    if (ln[0] != 'S' || strlen(ln) < 15) continue;
    char *p = ln + 9;
    long at[2];
    at[0] = strtol(p, &p, 10);
    at[1] = strtol(p, &p, 10);
    trackLen = strtol(p, &p, 10);
    for (int t = 0; t < 2; t++) {
      Track &k = tracks[t];
      if (at[t] - REST != k.pos) k.towardHome = at[t] - REST < k.pos;
      k.pos = at[t] - REST;
      k.maxPos = trackLen ? trackLen - (t ? SOFT_MARGIN : 0) - 2 * REST : 0;
      k.home = ln[1 + 2 * t] == '1';
      k.end = ln[2 + 2 * t] == '1';
      if (ln[8] != seq) continue;
      k.mode = ln[5 + t];
      k.running = k.mode == 'F' || k.mode == 'R' || k.mode == 'H';
      k.hitLimit = k.mode == 'X' || k.mode == '!';
      if (k.mode == '!') k.fastHit = true;
    }
    lastStatusMs = now;
  }
}

#include "game.h"

// --- the Lights Uno draws the GIGA shows from these (lights.ino MIRROR, same order) ---
int motionOf(int t) { return tracks[t].running ? 1 + tracks[t].towardHome : 0; }   // 1 toward END, 2 toward HOME

void mirror() {
  const long cur[] = {cfg.mode, cfg.level, cfg.calm, cfg.brightness, cfg.winPresses, menuIndex, pickLevel, winner, finale,
                      faultCode, playingCount, tracks[0].pos, tracks[1].pos, tracks[0].maxPos, tracks[1].maxPos,
                      motionOf(0), motionOf(1), presses[0], presses[1], fwdTarget[0], fwdTarget[1], gs[0], gs[1], state};
  const int n = sizeof cur / sizeof *cur;
  static long sent[n];
  static unsigned long roundMs;
  static bool open;   // a round: every changed value once, lowest index first (the state last: its show needs the rest)
  bool live = cur[11] != sent[11] || cur[12] != sent[12] || cur[17] != sent[17] || cur[18] != sent[18];
  if (!open && !live && millis() - roundMs < 100) return;   // the carriages and presses go at once: the strip follows
  if (!open) { open = true; roundMs = millis(); }
  if (Serial.availableForWrite() < SERIAL_TX_BUFFER_SIZE - 1) return;   // still sending: a TM goes before the next line
  int i = 0;
  while (i < n && cur[i] == sent[i]) i++;
  if (i == n) { open = false; return; }
  char b[16];
  snprintf_P(b, sizeof b, PSTR("L%c%ld"), 'a' + i, cur[i]);
  send(b);
  if (i == n - 1)   // a new screen: all again after it (an unchanged value restarts nothing there)
    for (int j = 0; j < n - 1; j++) sent[j] = cur[j] + 1;
  sent[i] = cur[i];
}

#include "admin.h"

void setup() { gameSetup(); }

void loop() {
  gameLoop();
  if (!(UCSR0B & _BV(UDRIE0)) && (UCSR0A & _BV(TXC0))) UCSR0B &= ~_BV(TXEN0);   // the last byte is out: let go of the line
}
