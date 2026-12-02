// Host sim of the three Uno sketches (firmware/uno/{brain,track,lights}) wired as on the bench: Brain D1 -> Track D0
// and Lights D0, Track D1 -> Brain D7, 9600 baud. Each board runs its loop() on its own clock; the board furthest behind
// runs next. A fake rig turns the Track Uno's STEP pulses into two carriages between their switches (T2's END wire dead).
//   1. first boot, blank EEPROMs: homing, T1 measures the track; a Solo game, then a VS game on Hard, each to a win.
//   2. a reboot on that EEPROM: no measuring; sleep, the admin light test, STOP while homing (E0), a Solo game on Super.
//   3, 4. T2's DIR line dead (it always drives away from HOME), from power-up and from mid-game: the grinding is capped.
//   build/sim1 (T2_ON 0): track 2 off, the Track status relayed over the Brain's USB; T1 measured, Solo won, T2 still;
//   and T1's END knocked off its mount during the first-boot measure: the grinding is capped.
// Every boot is checked to run LED test, checks, homing, then attract; every game TM to reach the Track within ~25 ms
// of its press; a retarget while moving never drops the Track back to a slower step; the strips light before any command;
// in a game the strip's carriage follows T1's real position (>= 10 updates a second) and a press pops within ~60 ms.
// It prints the Brain's command stream, the Track status lines it acted on and the LCD, and runs the GIGA sim's
// flash-safety check on every frame the Lights Uno drew.   make -C firmware/uno/sim
#include "Arduino.h"
#include "Adafruit_NeoPixel.h"
#include "EEPROM.h"
#include "LiquidCrystal.h"
#include "SoftwareSerial.h"
#include <deque>
#include <functional>
#include <set>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
namespace brain {
#include "../brain/brain.ino"
}
namespace track {
#include "../track/track.ino"
}
namespace lights {
#include "../lights/lights.ino"
}

#define CHECK(cond)                                                          \
  do {                                                                       \
    if (!(cond)) {                                                           \
      printf("%s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #cond);        \
      fflush(stdout);                                                        \
      _exit(1);                                                              \
    }                                                                        \
  } while (0)
static bool starts(const std::string &s, const char *p) { return s.rfind(p, 0) == 0; }

// ---------------------------------------------------------------- the rig (Track Uno pins, track.ino)
const int STEP[2] = {2, 8}, DIR[2] = {3, 9}, EN[2] = {4, 10}, HOME_SW[2] = {5, 11}, END_SW[2] = {6, 13};
const int FORWARD = 2, STOP = 3, FASTER = 5, SLOWER = 4, REVERSE = 6;   // Brain buttons
struct Rig {
  long len = 33650;                     // switch to switch, both tracks
  long carriage[2] = {12000, 20000};
  int towardHome[2] = {HIGH, LOW};      // the DIR level that drives toward HOME: T1's is not the blank-EEPROM guess
  bool dirDead[2] = {false, false};     // the DIR wire is cut: the track always drives away from HOME
  bool endDead = false;                 // T1's END switch knocked off its mount: it never clicks
  long maxCarriage[2] = {0, 0}, grind[2] = {0, 0}, t2OutNoLen = 0, stepsEnOff = 0;   // grind: steps into the far end
  long pulses[2] = {0, 0}, enOn[2] = {0, 0};   // STEP pulses sent, EN switched on
} rig;

static void rigWrite(int b, int pin, int v) {
  if (b != TRACK) return;
  for (int t = 0; t < 2; t++) {
    if (pin == EN[t] && v == LOW) rig.enOn[t]++;
    if (pin != STEP[t] || g_pin[TRACK][pin] != LOW || v != HIGH) continue;
    rig.pulses[t]++;
    if (g_pin[TRACK][EN[t]] != LOW) { rig.stepsEnOff++; continue; }   // driver off: the motor does not turn
    int d = rig.dirDead[t] || g_pin[TRACK][DIR[t]] != rig.towardHome[t] ? 1 : -1;
    if (d > 0 && rig.carriage[t] >= rig.len) rig.grind[t]++;
    rig.carriage[t] = std::min(std::max(rig.carriage[t] + d, -50L), rig.len + 50);
    if (t == 1 && d > 0 && !track::trackLen) rig.t2OutNoLen++;
    rig.maxCarriage[t] = std::max(rig.maxCarriage[t], rig.carriage[t]);
  }
}
static int rigRead(int b, int pin) {   // NC switches: pressed (or a dead wire) reads HIGH
  if (b != TRACK) return -1;
  for (int t = 0; t < 2; t++) if (pin == HOME_SW[t]) return rig.carriage[t] <= 0;
  if (pin == END_SW[0]) return !rig.endDead && rig.carriage[0] >= rig.len;
  if (pin == END_SW[1]) return HIGH;   // T2's END wire is dead
  return -1;
}

// ---------------------------------------------------------------- three boards, one clock each
void (*const SETUPS[3])() = {brain::setup, track::setup, lights::setup};
void (*const LOOPS[3])() = {brain::loop, track::loop, lights::loop};
const unsigned LOOP_US[3] = {200, 40, 100};   // a pass of loop() on a 16 MHz Uno, roughly (plus what it waits on)
static long txOnLoops = 0, brainLoops = 0;
static std::vector<int> screens;   // the Brain's states, in order
static unsigned long long tmLagMax = 0, acceptMax = 0;   // a game TM: written -> at the Track; plate down -> counted
static int retargets = 0;
static unsigned long long followGapMax = 0, lastFollowUs = 0, popLagMax = 0, countUs[2];
static long followLagMax = 0, followPos = 0, lightsPresses[2];
static size_t popFrames[2] = {0, 0};   // frames on that strip when the Lights heard of a press (0: none waiting)
static int behind() {
  int b = 0;
  for (int i = 1; i < 3; i++) if (g_now[i] < g_now[b]) b = i;
  return b;
}
static double secs() { return g_now[g_board] / 1e6; }
static void tick() {
  int b = g_board = behind();
  bool moving[2];
  long target0[2];
  unsigned us0[2];
  for (int t = 0; t < 2; t++) { moving[t] = track::mode[t] == track::MOVE; target0[t] = track::target[t]; us0[t] = track::stepUs(t); }
  int dir0[2] = {track::dir[0], track::dir[1]};
  int counted[2] = {brain::presses[0], brain::presses[1]};
  LOOPS[b]();
  for (int t = 0; b == BRAIN && t < 2; t++)
    if (brain::presses[t] != counted[t]) countUs[t] = g_now[BRAIN];
  for (int t = 0; b == LIGHTS && t < 2; t++) {   // the first frame after the Lights hear of a press draws its pop
    if (lights::presses[t] != lightsPresses[t] && lights::presses[t]) popFrames[t] = lights::strips[t].frames.size();
    lightsPresses[t] = lights::presses[t];
    auto &f = lights::strips[t].frames;
    if (popFrames[t] && f.size() > popFrames[t]) { popLagMax = std::max(popLagMax, f[popFrames[t]].us - countUs[t]); popFrames[t] = 0; }
  }
  if (b == LIGHTS && lights::state == lights::ST_GAME && track::mode[0] == track::MOVE && track::steps[0] > 200) {   // the strip follows T1 (past a start from rest)
    if (lights::tracks[0].pos != followPos) {
      if (lastFollowUs) followGapMax = std::max(followGapMax, g_now[LIGHTS] - lastFollowUs);
      followLagMax = std::max(followLagMax, labs(track::pos[0] - brain::REST - lights::tracks[0].pos));
      lastFollowUs = g_now[LIGHTS];
      followPos = lights::tracks[0].pos;
    }
  } else if (b == LIGHTS) { lastFollowUs = 0; followPos = lights::tracks[0].pos; }
  for (int t = 0; b == TRACK && t < 2; t++)   // a new target the same way while moving: it keeps its speed (no new ramp)
    if (moving[t] && track::mode[t] == track::MOVE && track::dir[t] == dir0[t] && track::target[t] != target0[t] &&
        us0[t] < track::START_US) {
      retargets++;
      CHECK(track::stepUs(t) <= us0[t]);
    }
  g_now[b] += LOOP_US[b];
  if (b == BRAIN) { brainLoops++; txOnLoops += (g_ucsr0b[BRAIN] & _BV(TXEN0)) != 0; }
  if (b == BRAIN && (screens.empty() || screens.back() != brain::state)) screens.push_back(brain::state);
}
static bool runUntil(std::function<bool()> done, double maxS) {
  unsigned long long end = g_now[behind()] + (unsigned long long)(maxS * 1e6);
  while (!done()) {
    if (g_now[behind()] >= end) return false;
    tick();
  }
  return true;
}
static void runS(double s) { runUntil([] { return false; }, s); }
static bool in(brain::State s) { return brain::state == s; }

// ---------------------------------------------------------------- what the Brain says and hears
static const char *const KEYS[] = {"mode", "level", "calm", "bright", "winPresses", "menu", "pickLevel", "winner",
                                   "finale", "fault", "playing", "pos1", "pos2", "max1", "max2", "motion1", "motion2",
                                   "presses1", "presses2", "target1", "target2", "gs1", "gs2", "state"};
static const char *const STATES[] = {"BOOT", "SELFTEST", "CALIBRATE", "HOME", "MENU", "ATTRACT", "SLEEP", "GAME",
                                     "WIN", "RESET", "SETTINGS", "LIGHTTEST", "FAULT"};
static long shownL[24];
static int quietPos = 0, quietStatus = 0, brainLines = 0;
static std::set<long> finales;
static void onLine(int b, const std::string &l) {
  static std::string head;
  brainLines += b == BRAIN;
  if (b == BRAIN && l[0] == 'L') {   // a mirror line: printed when its value changes (not the resends, not positions)
    int i = l[1] - 'a';
    long v = atol(l.c_str() + 2);
    if (i == 11 || i == 12) { quietPos++; return; }
    if (v == shownL[i]) return;
    shownL[i] = v;
    if (i == 8) finales.insert(v);
    printf("[%8.3f] brain> %-9s  lights: %s = %s\n", secs(), l.c_str(), KEYS[i], i == 23 ? STATES[v] : std::to_string(v).c_str());
  } else if (b == BRAIN) {
    if (starts(l, "TM") && in(brain::ST_GAME)) tmLagMax = std::max(tmLagMax, g_brainToTrack.busyUntil - g_lineStartUs[BRAIN]);
    printf("[%8.3f] brain> %s\n", secs(), l.c_str());
  }
  else if (b == TRACK && l[0] == 'S') {   // a status line: printed when the switches, motions or sequence change
    if (l.compare(0, 9, head) == 0) { quietStatus++; return; }
    head = l.substr(0, 9);
    printf("[%8.3f] track< %s\n", secs(), l.c_str());
  } else if (b == TRACK) printf("[%8.3f] track< %s\n", secs(), l.c_str());
}
static void onLcd(const std::string &r0, const std::string &r1) {
  static std::string last;
  std::string s = "|" + r0 + "|" + r1 + "|";
  for (char &c : s) c = c == '\x01' ? '.' : c == '\x02' ? '*' : c == '\xFF' ? '#' : c;
  if (s != last) printf("[%8.3f] lcd    %s\n", secs(), s.c_str());
  last = s;
}
static std::string frameLabel() {
  std::string s = STATES[lights::state];
  return lights::state == lights::ST_WIN ? s + " finale " + std::to_string(lights::finale) : s;
}

static void boot() {
  g_onWrite = rigWrite;
  g_onRead = rigRead;
  g_onLine = onLine;
  g_onLcd = onLcd;
  g_frameLabel = frameLabel;
  g_analog[BRAIN][A0] = g_analog[BRAIN][A1] = 750;   // plates idle (10-bit; the GIGA bench read ~3,000 of 4,095)
  for (int b = 0; b < 3; b++) { g_board = b; SETUPS[b](); }
}
static void tap(int plate, double s = 0.4) {   // step on a plate and off
  g_analog[BRAIN][A0 + plate] = 300;
  runS(s);
  g_analog[BRAIN][A0 + plate] = 750;
  runS(0.3);
}
static void pressFor(int plate, int t) {   // stand on a plate until track t counts the press, then step off
  int n = brain::presses[t];
  unsigned long long down = g_now[BRAIN];
  g_analog[BRAIN][A0 + plate] = 300;
  CHECK(runUntil([&] { return brain::presses[t] > n; }, 2));
  acceptMax = std::max(acceptMax, g_now[BRAIN] - down);
  int row = brain::playingCount == 2 ? t : 1;   // the LCD shows the count at its next refresh, before the carriage arrives
  CHECK(runUntil([&] { return atoi(brain::lcdHave[row] + 13) == brain::presses[t]; }, 0.2));
  g_analog[BRAIN][A0 + plate] = 750;
  runS(0.3);
}
static void button(int pin, double s = 0.1) {
  g_pin[BRAIN][pin] = LOW;
  runS(s);
  g_pin[BRAIN][pin] = HIGH;
  runS(0.15);
}
static void stopped(int t) { CHECK(runUntil([t] { return !brain::tracks[t].running; }, 60)); }
static bool near(long a, long b, long tol) { return labs(a - b) <= tol; }
static void litBeforeCommands() {   // 0.75-0.95 s: no state from the Brain yet; a dim pattern of the Lights' own
  for (int s = 0; s < 2; s++) {
    int lit = 0, top = 0;
    for (auto &f : lights::strips[s].frames)
      for (uint32_t c : f.px)
        if (f.us > 750000 && f.us < 950000 && c) { lit++; top = std::max({top, int(c >> 16 & 255), int(c >> 8 & 255), int(c & 255)}); }
    CHECK(lit && top <= 40);
  }
}
static void bootOrder() {   // on its own: the LED test, the checks (link, switches, buttons, plates), homing, attract
  const std::vector<int> want = {brain::ST_BOOT, brain::ST_LIGHTTEST, brain::ST_SELFTEST, brain::ST_CALIBRATE,
                                 brain::ST_HOME, brain::ST_ATTRACT};
  printf("    boot:");
  for (size_t i = 0; i < want.size() && i < screens.size(); i++) printf(" %s", STATES[screens[i]]);
  puts("");
  CHECK(screens.size() >= want.size() && std::equal(want.begin(), want.end(), screens.begin()));
}

// ---------------------------------------------------------------- flash safety
// Turning points of a luminance signal: a change is a rise or a fall of >= `swing` whose darker end
// is below 80% of its brighter end (WCAG 2.3.1). A flash is a rise and a fall: 3 flashes = 6 changes.
struct Swings {
  int dir = 0;
  double lo = 9, hi = -9;
  std::deque<unsigned long long> at;   // change times within the last second
  unsigned long long overSince = 0;    // start of a run of > 3 flashes/s (0 = not over now)
  bool step(double y, unsigned long long us, double swing) {   // true = > 3 flashes in the last 1 s
    bool c = false;
    if (dir != 1) { lo = std::min(lo, y); if (y - lo >= swing && lo < 0.8 * y) { c = true; dir = 1; hi = y; } }
    if (dir != -1) { hi = std::max(hi, y); if (hi - y >= swing && y < 0.8 * hi) { c = true; dir = -1; lo = y; } }
    if (c) at.push_back(us);
    while (!at.empty() && us - at.front() >= 1000000) at.pop_front();
    return at.size() > 6;
  }
};
static double lumOf(uint32_t c) {
  return (0.2126 * (c >> 16 & 255) + 0.7152 * (c >> 8 & 255) + 0.0722 * (c & 255)) / 255;
}
// Per strip, on the frames as sent (after brightness), in any 1 s:
//  - the strip's mean relative luminance: <= 3 flashes of >= 0.1;
//  - each LED: a flash swings >= 10% of the brightest an LED gets (white at brightness 120); fail
//    when >= 25% of the LEDs pass 3 flashes/s, or any one LED does for more than 2 s in a row
//    (in the win show, the longest celebration: any LED at any moment);
//  - no 25% of the LEDs swinging between saturated red and dark more than 3 times.
static void checkFlashSafe(const Adafruit_NeoPixel &s, int strip) {
  const double LED_SWING = 0.1 * 121 / 255;
  size_t n = s.px.size();
  Swings mean;
  std::vector<Swings> led(n);
  std::vector<int> cls(n, 0);
  std::vector<std::deque<unsigned long long>> red(n);
  for (const Frame &f : s.frames) {
    double y = 0;
    for (uint32_t c : f.px) y += lumOf(c) / n;
    if (mean.step(y, f.us, 0.1)) {
      printf("strip %d: > 3 whole-strip flashes in 1 s at %.2f s (%s)\n", strip + 1, f.us / 1e6, f.label.c_str());
      CHECK(false);
    }
    size_t over = 0, reds = 0;
    for (size_t i = 0; i < n; i++) {
      Swings &w = led[i];
      if (w.step(lumOf(f.px[i]), f.us, LED_SWING)) {
        over++;
        if (starts(f.label, "WIN")) {   // the win show is held to: no LED over 3 flashes/s, ever
          printf("strip %d: LED %zu over 3 flashes/s at %.2f s (%s)\n", strip + 1, i, f.us / 1e6, f.label.c_str());
          CHECK(false);
        }
        if (!w.overSince) w.overSince = f.us;
        if (f.us - w.overSince > 2000000) {
          printf("strip %d: LED %zu over 3 flashes/s for > 2 s at %.2f s (%s)\n", strip + 1, i, f.us / 1e6, f.label.c_str());
          CHECK(false);
        }
      } else w.overSince = 0;
      int r = f.px[i] >> 16 & 255, g = f.px[i] >> 8 & 255, b = f.px[i] & 255;
      int k = (r >= 32 && g * 4 <= r && b * 4 <= r) ? 1 : (r <= 4 && g <= 4 && b <= 4) ? 2 : 0;
      if (k && cls[i] && k != cls[i]) red[i].push_back(f.us);
      if (k) cls[i] = k;
      while (!red[i].empty() && f.us - red[i].front() >= 1000000) red[i].pop_front();
      if (red[i].size() > 3) reds++;
    }
    if (over * 4 >= n) {
      printf("strip %d: %zu LEDs over 3 flashes/s at %.2f s (%s)\n", strip + 1, over, f.us / 1e6, f.label.c_str());
      CHECK(false);
    }
    if (reds * 4 >= n) {
      printf("strip %d: red/dark strobe on %zu LEDs at %.2f s (%s)\n", strip + 1, reds, f.us / 1e6, f.label.c_str());
      CHECK(false);
    }
  }
}


// ---------------------------------------------------------------- scenarios
static void firstBoot(uint8_t *eeprom) {
  srand(8);   // the Brain's random(2): this boot's two wins show finales 1 and 0, the reboot's shows 2
  boot();
  puts("--- first boot, blank EEPROMs: self-test, plate calibration, homing; T1 measures the track");
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 400));
  bootOrder();
  litBeforeCommands();
  long len = track::trackLen, stored = 0;
  memcpy(&stored, EEPROM.m[TRACK] + 2, sizeof stored);
  printf("    T1 measured %ld steps HOME to END (rig: %ld), EEPROM holds %ld; T2's soft END = %ld\n", len, rig.len,
         stored, len - 500);
  CHECK(near(len, rig.len, 20) && stored == len);
  CHECK(EEPROM.m[TRACK][0] == HIGH);   // T1 hit END first (homing): flipped its HOME direction, length not taken
  CHECK(rig.t2OutNoLen <= 2 * 100);    // before a length existed, T2 only backed off HOME
  CHECK(brain::tracks[0].maxPos == len - 200 && brain::tracks[1].maxPos == len - 700);
  for (int t = 0; t < 2; t++) CHECK(near(rig.carriage[t], 100, 10));

  puts("--- Solo, Easy (the defaults): plate 1 starts it, ten presses (WIN_PRESSES), the END click wins");
  tap(0);
  CHECK(in(brain::ST_GAME));
  runS(1.7);   // READY, SET, GO
  for (int i = 0; i < brain::cfg.winPresses; i++) { pressFor(0, 0); stopped(0); }
  CHECK(runUntil([] { return in(brain::ST_WIN); }, 30));
  CHECK(brain::winner == 1 && rig.carriage[0] >= rig.len && brain::presses[0] == 10);   // 10 presses, the END clicked
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 60));
  CHECK(near(rig.carriage[0], 100, 10) && brain::tracks[0].pos == 0);   // crept into HOME, backed off, re-zeroed

  puts("--- VS, Hard: STOP, the menu, VS, Hard; P1's track slides back while P2 races to T2's soft END");
  button(STOP);
  CHECK(in(brain::ST_MENU));
  button(FASTER);
  button(FORWARD);
  button(FASTER);
  button(FASTER);
  button(FORWARD);
  CHECK(in(brain::ST_ATTRACT) && brain::cfg.mode == brain::MODE_VS && brain::cfg.level == 2);
  tap(1);
  CHECK(in(brain::ST_GAME) && brain::playingCount == 2);
  runS(1.7);
  pressFor(0, 0);
  CHECK(brain::tracks[0].running && !brain::tracks[1].running);   // plate 1 moves track 1 only
  CHECK(runUntil([] { return brain::gs[0] == brain::GS_SLIDE; }, 10));
  for (int i = 0; i < brain::cfg.winPresses; i++) pressFor(1, 1);   // P2 presses on while T2 moves: each extends the move
  CHECK(runUntil([] { return in(brain::ST_WIN); }, 60));
  CHECK(retargets >= 3);
  long softEnd = track::trackLen - 500;
  printf("    P2 won at T2 = %ld steps (soft END %ld, rig END %ld); T1 slid back to %ld\n", rig.carriage[1], softEnd,
         rig.len, rig.carriage[0]);
  CHECK(brain::winner == 2 && near(rig.carriage[1], softEnd, 10) && rig.maxCarriage[1] < rig.len - 400);
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 60));
  for (int t = 0; t < 2; t++) CHECK(near(rig.carriage[t], 100, 10) && brain::tracks[t].pos == 0);
  memcpy(eeprom, EEPROM.m, sizeof EEPROM.m);
}

static void reboot(uint8_t *eeprom) {
  memcpy(EEPROM.m, eeprom, sizeof EEPROM.m);
  long len = 0;
  memcpy(&len, EEPROM.m[TRACK] + 2, sizeof len);
  srand(1);
  boot();
  puts("--- reboot on that EEPROM: homing only (the stored length), the last game picked (VS, Hard)");
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 120));
  CHECK(track::trackLen == len && rig.maxCarriage[0] < rig.len / 2);   // T1 never drove to END
  CHECK(brain::cfg.mode == brain::MODE_VS && brain::cfg.level == 2);

  puts("--- idle in attract the Brain sends nothing (its TX stays off: the Track and Lights can be uploaded)");
  runS(1);
  int lines = brainLines;
  runS(60);
  CHECK(brainLines == lines && !(g_ucsr0b[BRAIN] & _BV(TXEN0)));

  puts("--- 10 minutes in attract: sleep; a plate wakes it and starts no game");
  CHECK(runUntil([] { return in(brain::ST_SLEEP); }, 610));
  tap(0);
  CHECK(in(brain::ST_ATTRACT));

  puts("--- staff: STOP + REVERSE 3 s opens the admin panel; Light test; Re-home, STOP while homing = E0, FORWARD");
  g_pin[BRAIN][STOP] = g_pin[BRAIN][REVERSE] = LOW;
  runS(3.2);
  g_pin[BRAIN][STOP] = g_pin[BRAIN][REVERSE] = HIGH;
  runS(0.2);
  CHECK(in(brain::ST_SETTINGS));
  while (brain::setIndex != brain::SI_LIGHTS) button(FASTER);
  button(FORWARD);
  CHECK(in(brain::ST_LIGHTTEST));
  CHECK(runUntil([] { return in(brain::ST_SETTINGS); }, 15));
  button(FASTER);
  button(FORWARD);
  CHECK(in(brain::ST_HOME));
  runS(0.1);   // homing from REST takes ~0.4 s
  button(STOP, 0.05);
  CHECK(in(brain::ST_FAULT) && brain::faultCode == 0);
  runS(3);
  button(FORWARD);
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 120));

  puts("--- Solo, Super: both plates in turn; between presses the track slides back");
  button(STOP);
  button(SLOWER);
  button(FORWARD);
  button(FASTER);
  button(FORWARD);
  CHECK(in(brain::ST_ATTRACT) && brain::cfg.mode == brain::MODE_SOLO && brain::cfg.level == 3);
  tap(0);
  runS(1.7);
  bool slid = false;
  for (int i = 0; in(brain::ST_GAME) && brain::gs[0] != brain::GS_FINISH; i++) {
    CHECK(i < 40);
    pressFor(i % 2, 0);
    stopped(0);
    runUntil([&] { return (slid |= brain::gs[0] == brain::GS_SLIDE) || brain::gs[0] == brain::GS_FINISH; }, 1.5);
    runS(0.3);
  }
  CHECK(slid);
  CHECK(runUntil([] { return in(brain::ST_WIN); }, 30));
  CHECK(brain::winner == 1 && rig.carriage[0] >= rig.len);
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 60));

  puts("--- lost count: the carriage is shoved to 1,000 steps from END; the next move hits END at speed = E7, re-home");
  tap(0);
  runS(1.7);
  pressFor(0, 0);
  stopped(0);
  rig.carriage[0] = rig.len - 1000;
  pressFor(0, 0);
  CHECK(runUntil([] { return in(brain::ST_HOME); }, 30) && brain::lcdHave[1] == std::string("E7: re-homing   "));
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 120) && near(rig.carriage[0], 100, 10));
}

static void deadDirAtBoot(uint8_t *eeprom) {
  memcpy(EEPROM.m, eeprom, sizeof EEPROM.m);
  rig.carriage[1] = 100;   // parked at the start, where every game leaves it
  rig.dirDead[1] = true;
  boot();
  puts("--- T2's DIR dead from power-up: homing drives it away from HOME; the seek gives up a track length later (E3)");
  CHECK(runUntil([] { return in(brain::ST_FAULT); }, 120));
  runS(5);
  printf("    T2 ground %ld steps into its far end, then stopped; LCD |%s|%s|\n", rig.grind[1], brain::lcdHave[0], brain::lcdHave[1]);
  CHECK(brain::faultCode == 3 && rig.grind[1] <= 1500 && track::failed[1] && track::mode[1] == track::IDLE);
}

static void deadDirInGame(uint8_t *eeprom) {
  memcpy(EEPROM.m, eeprom, sizeof EEPROM.m);
  boot();
  puts("--- T2's DIR dies mid-game (VS, Hard): its slide and return toward HOME drive it away; 200 past HOME by count = E3");
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 120));
  tap(1);
  runS(1.7);
  pressFor(1, 1);
  stopped(1);
  rig.dirDead[1] = true;
  CHECK(runUntil([] { return in(brain::ST_FAULT); }, 90));
  runS(5);
  printf("    T2 gave up at %ld steps by count (carriage %ld, far end %ld), ground %ld; LCD |%s|%s|\n", track::pos[1],
         rig.carriage[1], rig.len, rig.grind[1], brain::lcdHave[0], brain::lcdHave[1]);
  CHECK(brain::faultCode == 3 && rig.grind[1] <= 1500 && track::pos[1] >= -2 * 100 - 1 && track::mode[1] == track::IDLE);
}

static void oneTrack(uint8_t *eeprom) {
  g_statusOverUsb = true;
  boot();
  puts("--- T2 off (T2_ON 0), no D7 wire (the Track status reaches the Brain over USB): first boot homes and measures T1");
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 300));
  bootOrder();
  litBeforeCommands();
  printf("    T1 measured %ld steps (rig: %ld)\n", track::trackLen, rig.len);
  CHECK(near(track::trackLen, rig.len, 20));
  puts("--- the menu offers Solo and Settings only");
  button(STOP);
  std::set<std::string> seen;
  for (int i = 0; i < 3; i++) { seen.insert(brain::lcdWant[1]); button(FASTER); }
  CHECK(seen.size() == 2 && seen.count("> Solo          ") && seen.count("> Settings      "));
  while (brain::menuItem() != 0) button(FASTER);
  button(FORWARD);
  button(FORWARD);
  CHECK(in(brain::ST_ATTRACT) && brain::cfg.mode == brain::MODE_SOLO);
  puts("--- Solo on T1, either plate, pressing on while the carriage moves (each press a new target, no new ramp)");
  tap(1);
  runS(1.7);
  for (int i = 0; i < brain::cfg.winPresses; i++) { pressFor(i % 2, 0); runS(0.5); }
  CHECK(retargets >= 3);
  CHECK(runUntil([] { return in(brain::ST_WIN); }, 30));
  CHECK(brain::winner == 1 && rig.carriage[0] >= rig.len);
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 60));
  puts("--- bench commands TF and TM2 from USB: T1 goes, T2 stays");
  for (const char *p = "TF\nTM21 5000 400\n"; *p; p++) g_brainToTrack.put(*p, g_now[g_board]);
  runS(1);
  printf("    T2: %ld STEP pulses, EN switched on %ld times; T1 at %ld\n", rig.pulses[1], rig.enOn[1], rig.carriage[0]);
  CHECK(rig.pulses[1] == 0 && rig.enOn[1] == 0 && rig.carriage[0] > 300);
  memcpy(eeprom, EEPROM.m, sizeof EEPROM.m);
}

static void rapidFeet(uint8_t *eeprom) {   // lights.ino: a press re-pops at most every 333 ms
  memcpy(EEPROM.m, eeprom, sizeof EEPROM.m);
  boot();
  puts("--- Solo, alternating feet at full speed for 4 s: every press counts, the strip still flashes <= 3 times a second");
  CHECK(runUntil([] { return in(brain::ST_ATTRACT); }, 120));
  tap(0);
  runS(1.7);
  int n = brain::presses[0];
  for (int i = 0; i < 26; i++) {   // each foot 110 ms down, then off 190 ms (its release needs 150)
    g_analog[BRAIN][A0 + i % 2] = 300;
    runS(0.11);
    g_analog[BRAIN][A0 + i % 2] = 750;
    runS(0.04);
  }
  printf("    %d presses counted in 3.9 s\n", brain::presses[0] - n);
  CHECK(in(brain::ST_GAME) && brain::presses[0] - n >= 12);
}

static void endNeverClicks(uint8_t *) {
  rig.towardHome[0] = LOW;   // the blank-EEPROM guess is right: homing finds HOME, then measures toward END
  rig.endDead = true;
  boot();
  puts("--- first boot, T1's END never clicks: the measure gives up 35,000 steps from HOME (LEN_MAX), E3, nothing stored");
  CHECK(runUntil([] { return in(brain::ST_FAULT); }, 200));
  runS(5);
  printf("    T1 ground %ld steps past its real end, then stopped; LCD |%s|%s|\n", rig.grind[0], brain::lcdHave[0],
         brain::lcdHave[1]);
  CHECK(brain::faultCode == 3 && rig.grind[0] <= 1500 && track::failed[0] && !track::trackLen && rig.pulses[1] == 0);
}

static void finish() {
  for (int s = 0; s < 2; s++) checkFlashSafe(lights::strips[s], s);
  CHECK(g_txLost == 0 && g_delays[BRAIN] == 0 && rig.stepsEnOff == 0);
  printf("    input: plate down -> counted <= %llu ms, game TM written -> at the Track <= %llu ms, %d retargets kept speed\n",
         acceptMax / 1000, tmLagMax / 1000, retargets);
  CHECK(acceptMax <= 115000 && tmLagMax <= 27000);   // 100 ms, plus the 5 ms reads and an LCD row write
  printf("    strip: T1's carriage updated every <= %llu ms in a move, <= %ld steps behind; a press pops <= %llu ms after it counts\n",
         followGapMax / 1000, followLagMax, popLagMax / 1000);
  CHECK(followGapMax <= 110000 && followLagMax <= 300 && popLagMax <= 60000);
  printf("    flash-safe: %zu + %zu light frames. Brain TX on in %.0f%% of its loops. Not shown: %d position lines, "
         "%d repeated status lines. Win finales:", lights::strips[0].frames.size(), lights::strips[1].frames.size(),
         100.0 * txOnLoops / brainLoops, quietPos, quietStatus);
  for (long f : finales) printf(" %ld", f);
  puts("");
  CHECK(100.0 * txOnLoops / brainLoops < 30);
}

int main() {
  uint8_t *eeprom = (uint8_t *)mmap(nullptr, sizeof EEPROM.m, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANON, -1, 0);
  int fails = 0;
  using Fn = void (*)(uint8_t *);
  std::vector<Fn> both = {firstBoot, reboot, deadDirAtBoot, deadDirInGame}, one = {oneTrack, rapidFeet, endNeverClicks};
  for (Fn fn : T2_ON ? both : one) {   // one process each: a reboot starts every board from scratch
    fflush(stdout);
    pid_t pid = fork();
    if (pid == 0) { fn(eeprom); finish(); fflush(stdout); _exit(0); }
    int st = 0;
    waitpid(pid, &st, 0);
    fails += !(WIFEXITED(st) && WEXITSTATUS(st) == 0);
  }
  puts(fails ? "FAIL" : T2_ON ? "PASS: first boot measured the track; Solo, VS and Super games won; T2's dead DIR capped "
                                 "(E3); all light frames flash-safe"
                               : "PASS (T2 off): boot = LED test, checks, homing, attract; T1 measured, Solo won on T1, T2 "
                                 "took 0 steps; END never clicking capped (E3); all light frames flash-safe");
  return fails != 0;
}
