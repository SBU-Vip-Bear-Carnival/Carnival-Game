// Host sim of the merged M5P sketch (firmware/m5p/carnival): one board, one clock, the step ISR running inside the main
// loop's time. A fake rig turns the STEP pulses into two carriages between their switches and wires
// every pin as the E10 pin table does, so a wrong pin in the sketch fails a scenario. Same scenarios as firmware/uno/sim:
//   1. first boot, blank flash: homing, both tracks measure their length at once; a Solo game, then a VS game on Hard, each to a win.
//   2. a reboot on that flash: no measuring (a new upload on it measures again); sleep, the admin light test, STOP while homing (E0), a Solo game on Super.
//   3, 4. T2's DIR line dead (it always drives away from HOME), from power-up and from mid-game: the grinding is capped.
//   build/sim1 (T2_ON 0): track 2 off; T1 measured, Solo won, T2 still; T1's END knocked off its mount in the first-boot
//   measure: the grinding is capped; plate calibration on the 12-bit range (a foot at boot, an unplugged plate = E8).
// Every boot is checked to run LED test, checks, homing, then attract; the plates read as the M5P's 4.7k pull-up makes them
// (12-bit); every move from rest is preceded by the TMC2209 settings on that driver's pin (valid CRC); a retarget while
// moving never drops back to a slower step; in a game the strip's carriage follows T1's real position and a press pops
// within ~80 ms. New for one chip: while a track moves, a loop pass writes at most one strip, and no step comes later than
// its period plus one 1.05 ms show(); a flash save is one page erase. The core's clock loses time to every show() (the
// library resets SysTick), so game timers run ~6% slow: the sim's waits allow for it.   make -C firmware/m5p/sim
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
#include "../carnival/carnival.ino"

#define CHECK(cond)                                                          \
  do {                                                                       \
    if (!(cond)) {                                                           \
      printf("%s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #cond);        \
      fflush(stdout);                                                        \
      _exit(1);                                                              \
    }                                                                        \
  } while (0)
static bool starts(const std::string &s, const char *p) { return s.rfind(p, 0) == 0; }

// ---------------------------------------------------------------- the rig (the E10 pin table)
const int STEP[2] = {PC8, PA10}, DIR[2] = {PC9, PA14}, EN[2] = {PA15, PA13}, HOME_SW[2] = {PD3, PC3}, END_SW[2] = {PD2, PC2};
const int FORWARD = PB8, STOP = PC10, SLOWER = PB9, FASTER = PB15, REVERSE = PC12;   // buttons
// A plate is the bottom of the board's 4.7k pull-up to 3.3 V: ~27k idle reads 3,500 of 4,095, a foot (~4k) 1,900.
const int PLATE_IDLE = 3500, PLATE_FOOT = 1900;
struct Rig {
  long len = 33650;                     // switch to switch, both tracks
  long carriage[2] = {12000, 20000};
  int towardHome[2] = {HIGH, LOW};      // the DIR level that drives toward HOME: T1's is not the blank-flash guess
  bool dirDead[2] = {false, false};     // the DIR wire is cut: the track always drives away from HOME
  bool endDead = false;                 // T1's END switch knocked off its mount: it never clicks
  long lose[2] = {0, 0};                // steps to drop on a seek once the track is measured (the return to HOME at speed)
  long t2Short = 0;                     // T2's END sits this many steps nearer than T1's
  long maxCarriage[2] = {0, 0}, grind[2] = {0, 0}, stepsEnOff = 0;   // grind: steps into the far end
  long pulses[2] = {0, 0}, enOn[2] = {0, 0};   // STEP pulses sent, EN switched on
} rig;
static long lenOf(int t) { return rig.len - (t ? rig.t2Short : 0); }   // where that track's END is
static unsigned long long lastEdge[2];
static long long stepLateMax = 0;   // the latest a step came, beyond its cruise period
static long hiccups = 0, cruiseSteps = 0;
static std::vector<unsigned> touchUs[2], releaseUs[2];   // the step period (us) each time a carriage reached / left HOME
static bool needCfg[2], cfgSeen[2];   // a move from rest needs the driver's settings first
static unsigned long long passStartUs, startLagMax = 0;   // a game move's first step, from the start of the pass that began it

static void rigWrite(int pin, int v) {
  for (int t = 0; t < 2; t++) {
    if (pin == EN[t] && v == LOW) rig.enOn[t]++;
    if (pin != STEP[t] || g_pin[pin] != LOW || v != HIGH) continue;
    if (needCfg[t]) {   // the move began after that driver's UART writes
      CHECK(cfgSeen[t]);
      needCfg[t] = false;
      if (state == ST_GAME) startLagMax = std::max(startLagMax, g_now - passStartUs);
    }
    rig.pulses[t]++;
    CHECK(trk::mode[t] != trk::MEASURE || trk::stepUs(t) >= 700);   // the measured leg never goes faster than the game's top cruise
    if (trk::mode[t] == trk::MOVE && trk::stepUs(t) == trk::cruise[t] && trk::steps[t] > 1) {   // not a move's first step
      long long late = (long long)(g_now - lastEdge[t]) - trk::cruise[t];   // beyond the cruise period
      stepLateMax = std::max(stepLateMax, late);
      cruiseSteps++;
      hiccups += late > 400;
      CHECK(late <= 1300);   // one 1.05 ms show() (plus the core's clock losing a ms of it), never two in a row
    }
    lastEdge[t] = g_now;
    if (g_pin[EN[t]] != LOW) { rig.stepsEnOff++; continue; }   // driver off: the motor does not turn
    if (rig.lose[t] > 0 && trk::mode[t] == trk::SEEK && trk::trackLen[t]) { rig.lose[t]--; continue; }   // a step lost
    int d = rig.dirDead[t] || g_pin[DIR[t]] != rig.towardHome[t] ? 1 : -1;
    if (d > 0 && rig.carriage[t] >= lenOf(t)) rig.grind[t]++;
    long was = rig.carriage[t];
    rig.carriage[t] = std::min(std::max(rig.carriage[t] + d, -50L), lenOf(t) + 50);
    if (was > 0 && rig.carriage[t] <= 0) touchUs[t].push_back(trk::stepUs(t));
    if (was <= 0 && rig.carriage[t] > 0) releaseUs[t].push_back(trk::stepUs(t));
    rig.maxCarriage[t] = std::max(rig.maxCarriage[t], rig.carriage[t]);
  }
}
static int rigRead(int pin) {   // NC switches: pressed (or a dead wire) reads HIGH
  for (int t = 0; t < 2; t++) if (pin == HOME_SW[t]) return rig.carriage[t] <= 0;
  if (pin == END_SW[0]) return !rig.endDead && rig.carriage[0] >= rig.len;
  if (pin == END_SW[1]) return rig.carriage[1] >= lenOf(1);
  return -1;
}
static void rigTmc(int pin, const uint8_t *d) {   // one TMC2209 write datagram: the Uno's settings, a valid CRC8
  CHECK(pin == PD9 || pin == PD8);
  uint8_t crc = 0;
  for (int i = 0; i < 7; i++)
    for (int j = 0; j < 8; j++) crc = ((crc >> 7) ^ ((d[i] >> j) & 1)) ? (crc << 1) ^ 0x07 : crc << 1;
  uint32_t v = (uint32_t)d[3] << 24 | d[4] << 16 | d[5] << 8 | d[6];
  CHECK(crc == d[7] && d[0] == 0x05 && d[1] == 0);
  if (d[2] == 0x80) CHECK(v == 0x1C0);                              // GCONF
  else if (d[2] == 0x90) CHECK(v == 0x00011309);                    // IHOLD_IRUN: run 19 = 0.61 A, hold 9
  else if (d[2] == 0xEC) { CHECK(v == 0x15020053); cfgSeen[pin == PD9 ? 0 : 1] = true; }   // CHOPCONF: 8 microsteps
  else CHECK(false);
}

// ---------------------------------------------------------------- one board
const unsigned LOOP_US = 60;   // a pass of loop() on the 64 MHz M0+ apart from what it charges (LCD, ADC, show, UART)
static long brainLoops = 0;
static std::vector<int> screens;   // the game's states, in order
static unsigned long long acceptMax = 0, countUs[2], lastFollowUs = 0, followGapMax = 0, popLagMax = 0;
static unsigned long long passMax = 0;   // the longest single loop pass
static int retargets = 0;
static long followLagMax = 0;
static size_t popFrames[2] = {0, 0};   // frames on that strip when the press counted (0: none waiting)
static std::set<long> finales;
static const char *const STATES[] = {"BOOT", "SELFTEST", "CALIBRATE", "HOME", "MENU", "ATTRACT", "SLEEP", "GAME",
                                     "WIN", "RESET", "SETTINGS", "LIGHTTEST", "FAULT"};
static double secs() { return g_now / 1e6; }
static void tick() {
  if (trk::mode[0] == trk::IDLE && trk::mode[1] == trk::IDLE) { needCfg[0] = needCfg[1] = true; cfgSeen[0] = cfgSeen[1] = false; }
  bool moving[2];
  long target0[2];
  unsigned us0[2];
  for (int t = 0; t < 2; t++) { moving[t] = trk::mode[t] == trk::MOVE; target0[t] = trk::target[t]; us0[t] = trk::stepUs(t); }
  int dir0[2] = {trk::dir[0], trk::dir[1]};
  int counted[2] = {presses[0], presses[1]};
  bool anyMoving = moving[0] || moving[1];
  size_t frames0[2] = {strips[0].frames.size(), strips[1].frames.size()};
  int shows0 = g_shows;
  unsigned long long t0 = passStartUs = g_now;
  loop();
  passMax = std::max(passMax, g_now - t0);
  if (g_shows - shows0 > 1) CHECK(!(anyMoving && (trk::mode[0] == trk::MOVE || trk::mode[1] == trk::MOVE)));   // one strip a pass
  for (int t = 0; t < 2; t++) {
    if (presses[t] != counted[t]) { countUs[t] = g_now; if (presses[t]) popFrames[t] = strips[t].frames.size(); }
    auto &f = strips[t].frames;
    if (popFrames[t] && f.size() > popFrames[t]) { popLagMax = std::max(popLagMax, f[popFrames[t]].us - countUs[t]); popFrames[t] = 0; }
  }
  if (strips[0].frames.size() != frames0[0] && state == ST_GAME && trk::mode[0] == trk::MOVE && trk::steps[0] > 200) {   // the strip follows T1
    if (lastFollowUs) followGapMax = std::max(followGapMax, g_now - lastFollowUs);
    followLagMax = std::max(followLagMax, labs(trk::pos[0] - REST - tracks[0].pos));
    lastFollowUs = g_now;
  } else if (state != ST_GAME || trk::mode[0] != trk::MOVE) lastFollowUs = 0;
  for (int t = 0; t < 2; t++)   // a new target the same way while moving: it keeps its speed (no new ramp)
    if (moving[t] && trk::mode[t] == trk::MOVE && trk::dir[t] == dir0[t] && trk::target[t] != target0[t] && us0[t] < START_US) {
      retargets++;
      CHECK(trk::stepUs(t) <= us0[t]);
    }
  advance(LOOP_US);
  brainLoops++;
  if (screens.empty() || screens.back() != state) {
    screens.push_back(state);
    printf("[%8.3f] screen %s%s\n", secs(), STATES[state], state == ST_WIN ? (" finale " + std::to_string(finale)).c_str() : "");
    if (state == ST_WIN) finales.insert(finale);
  }
}
static bool runUntil(std::function<bool()> done, double maxS) {
  unsigned long long end = g_now + (unsigned long long)(maxS * 1e6);
  while (!done()) {
    if (g_now >= end) return false;
    tick();
  }
  return true;
}
static void runS(double s) { runUntil([] { return false; }, s); }
static bool in(State s) { return state == s; }

static void onLcd(const std::string &r0, const std::string &r1) {
  static std::string last;
  std::string s = "|" + r0 + "|" + r1 + "|";
  for (char &c : s) c = c == '\x01' ? '.' : c == '\x02' ? '*' : c == '\xFF' ? '#' : c;
  if (s != last) printf("[%8.3f] lcd    %s\n", secs(), s.c_str());
  last = s;
}
static std::string frameLabel() {
  std::string s = STATES[state];
  return state == ST_WIN ? s + " finale " + std::to_string(finale) : s;
}

static void checkPinTable() {   // the E10 pin table: what the sketch handed the core
  const int lcd[6] = {PD6, PB3, PB5, PB4, PB7, PB6};   // RS, E, D4, D5, D6, D7
  for (int i = 0; i < 6; i++) CHECK(g_lcdPins[i] == lcd[i]);
  CHECK(strips[0].pin == PC11 && strips[1].pin == PC14);
  const int btn[5] = {FORWARD, STOP, SLOWER, FASTER, REVERSE}, plate[2] = {PA1, PA2};
  for (int i = 0; i < 5; i++) CHECK(BTN_PIN[i] == btn[i]);
  for (int i = 0; i < 2; i++) CHECK(PLATE_PIN[i] == plate[i]);
}
static void boot() {
  g_onWrite = rigWrite;
  g_onRead = rigRead;
  g_onTmc = rigTmc;
  g_onLcd = onLcd;
  g_frameLabel = frameLabel;
  g_analog[PA1] = g_analog[PA2] = PLATE_IDLE;
  setup();
  CHECK(g_adcBits == 12);   // analogReadResolution(12) was called
  checkPinTable();
}
static void tap(int plate, double s = 0.4) {   // step on a plate and off
  g_analog[PA1 + plate] = PLATE_FOOT;
  runS(s);
  g_analog[PA1 + plate] = PLATE_IDLE;
  runS(0.3);
}
static void pressFor(int plate, int t) {   // stand on a plate until track t counts the press, then step off
  int n = presses[t];
  unsigned long long down = g_now;
  g_analog[PA1 + plate] = PLATE_FOOT;
  CHECK(runUntil([&] { return presses[t] > n; }, 2));
  acceptMax = std::max(acceptMax, g_now - down);
  int row = playingCount == 2 ? t : 1;   // the LCD shows the count at its next refresh, before the carriage arrives
  CHECK(runUntil([&] { return atoi(lcdHave[row] + 13) == presses[t]; }, 0.2));
  g_analog[PA1 + plate] = PLATE_IDLE;
  runS(0.3);
}
static void button(int pin, double s = 0.1) {
  g_pin[pin] = LOW;
  runS(s);
  g_pin[pin] = HIGH;
  runS(0.15);
}
static void stopped(int t) { CHECK(runUntil([t] { return !tracks[t].running; }, 60)); }
static bool near(long a, long b, long tol) { return labs(a - b) <= tol; }
static void bootOrder() {   // on its own: the LED test, the checks (switches, buttons, plates), homing, attract
  const std::vector<int> want = {ST_BOOT, ST_LIGHTTEST, ST_SELFTEST, ST_CALIBRATE, ST_HOME, ST_ATTRACT};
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
// Homing: fast into HOME (550 us/step), then the back-off at START_US, where HOME's release sets zero. n1, n2: how many times
// each carriage reached HOME since power-up (T1 once more after a measure; a track that starts on HOME has none).
static void checkTouches(size_t n1, size_t n2) {
  printf("    HOME reached / left at (us/step): T1");
  for (int t = 0; t < 2; t++) {
    if (t) printf("  T2");
    for (unsigned us : touchUs[t]) printf(" %u", us);
    printf(" /");
    for (unsigned us : releaseUs[t]) printf(" %u", us);
  }
  puts("");
  for (int t = 0; t < 2; t++) {
    size_t n = t ? n2 : n1;
    CHECK(touchUs[t].size() == n);
    for (unsigned us : touchUs[t]) CHECK(us == 550);   // the seeks: faster than the measured leg
    CHECK(!releaseUs[t].empty());
    for (unsigned us : releaseUs[t]) CHECK(us == START_US);
  }
}

static void firstBoot(uint8_t *flash) {
  srand(8);   // random(2): this boot's two wins show finales 1 and 0, the reboot's shows 2
  boot();
  puts("--- first boot, blank flash: self-test, plate calibration, homing; both tracks measure at once");
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 400));
  bootOrder();
  printf("    boot to attract: %.0f s\n", secs());
  CHECK(secs() < 100);   // 106 s with every seek at 700 us
  checkTouches(2, 2);   // each track: seek, measure, seek again (T2 started on the HOME side, so no turn)
  long len = trk::trackLen[0];
  printf("    T1 measured %ld steps HOME to END (rig: %ld); %d page erases\n", len, rig.len, g_flashErases);
  CHECK(near(len, rig.len, 20));
  CHECK(g_flash[EE_HOME] == HIGH);   // T1 hit END first (homing): flipped its HOME direction, length not taken
  CHECK(g_flashErases == 1);         // T1's flipped direction: the lengths are not saved
  CHECK(tracks[0].maxPos == len - 200 && near(tracks[1].maxPos, tracks[0].maxPos, 5));   // both tracks run the same distance to END
  for (int t = 0; t < 2; t++) CHECK(near(rig.carriage[t], 100, 10));

  puts("--- Solo, Easy (the defaults): plate 1 starts it, ten presses (WIN_PRESSES), the END click wins");
  tap(0);
  CHECK(in(ST_GAME));
  runS(1.9);   // READY, SET, GO
  for (int i = 0; i < cfg.winPresses; i++) { pressFor(0, 0); stopped(0); }
  CHECK(runUntil([] { return in(ST_WIN); }, 30));
  CHECK(winner == 1 && rig.carriage[0] >= rig.len && presses[0] == 10);   // 10 presses, the END clicked
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 60));
  CHECK(near(rig.carriage[0], 100, 10) && tracks[0].pos == 0);   // crept into HOME, backed off, re-zeroed

  puts("--- VS, Hard: STOP, the menu, VS, Hard; P1's track slides back while P2 races to T2's END");
  button(STOP);
  CHECK(in(ST_MENU));
  button(FASTER);
  button(FORWARD);
  button(FASTER);
  button(FASTER);
  button(FORWARD);
  CHECK(in(ST_ATTRACT) && cfg.mode == MODE_VS && cfg.level == 2);
  CHECK(g_flashErases == 2);   // the menu pick (mode and level together): one more
  tap(1);
  CHECK(in(ST_GAME) && playingCount == 2);
  runS(1.9);
  pressFor(0, 0);
  CHECK(tracks[0].running && !tracks[1].running);   // plate 1 moves track 1 only
  CHECK(runUntil([] { return gs[0] == GS_SLIDE; }, 10));
  for (int i = 0; i < cfg.winPresses; i++) pressFor(1, 1);   // P2 presses on while T2 moves: each extends the move
  CHECK(runUntil([] { return in(ST_WIN); }, 60));
  CHECK(retargets >= 3);
  printf("    P2 won at T2 = %ld steps (rig END %ld); T1 slid back to %ld\n", rig.carriage[1], rig.len, rig.carriage[0]);
  CHECK(winner == 2 && rig.carriage[1] >= rig.len);   // the END click
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 60));
  for (int t = 0; t < 2; t++) CHECK(near(rig.carriage[t], 100, 10) && tracks[t].pos == 0);
  memcpy(flash, g_flash, sizeof g_flash);
}

static void reboot(uint8_t *flash) {
  memcpy(g_flash, flash, sizeof g_flash);
  srand(1);
  rig.lose[0] = rig.lose[1] = 300;   // a few hundred steps lost on each return to HOME after the measure: no fault
  boot();   // the carriages were moved by hand: T1 sits 12,000 steps from HOME, T2 20,000
  puts("--- reboot on that flash, carriages moved by hand: both tracks measure again, the last game picked (VS, Hard)");
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 120));
  printf("    boot to attract: %.0f s\n", secs());
  CHECK(secs() < 100);
  checkTouches(2, 2);
  for (int t = 0; t < 2; t++) CHECK(near(trk::trackLen[t], rig.len, 20) && rig.maxCarriage[t] >= rig.len);   // each drove to its END
  CHECK(cfg.mode == MODE_VS && cfg.level == 2);
  CHECK(g_flashErases == 0);   // nothing to save

  puts("--- 10 minutes in attract: sleep; a plate wakes it and starts no game");
  double attractAt = secs();
  CHECK(runUntil([] { return in(ST_SLEEP); }, 650));
  printf("    SLEEP_MS is 600 s: %.0f s of real time (every show() costs the core's clock ~0.55 ms: it runs %.1f%% slow)\n",
         secs() - attractAt, 100 * (secs() - attractAt - 600) / (secs() - attractAt));
  tap(0);
  CHECK(in(ST_ATTRACT));

  puts("--- staff: STOP + REVERSE 3 s opens the admin panel; Light test; Re-home, STOP while homing = E0, FORWARD");
  g_pin[STOP] = g_pin[REVERSE] = LOW;
  runS(3.5);
  g_pin[STOP] = g_pin[REVERSE] = HIGH;
  runS(0.2);
  CHECK(in(ST_SETTINGS));
  while (setIndex != SI_LIGHTS) button(FASTER);
  button(FORWARD);
  CHECK(in(ST_LIGHTTEST));
  CHECK(runUntil([] { return in(ST_SETTINGS); }, 15));
  button(FASTER);
  button(FORWARD);
  CHECK(in(ST_HOME));
  runS(0.02);   // homing from REST takes ~0.3 s
  button(STOP, 0.05);
  CHECK(in(ST_FAULT) && faultCode == 0);
  runS(3);
  button(FORWARD);
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 120));

  puts("--- Solo, Super: both plates in turn; between presses the track slides back");
  button(STOP);
  button(SLOWER);
  button(FORWARD);
  button(FASTER);
  button(FORWARD);
  CHECK(in(ST_ATTRACT) && cfg.mode == MODE_SOLO && cfg.level == 3);
  tap(0);
  runS(1.9);
  bool slid = false;
  for (int i = 0; in(ST_GAME) && gs[0] != GS_FINISH; i++) {
    CHECK(i < 40);
    pressFor(i % 2, 0);
    stopped(0);
    runUntil([&] { return (slid |= gs[0] == GS_SLIDE) || gs[0] == GS_FINISH; }, 1.5);
    runS(0.3);
  }
  CHECK(slid);
  CHECK(runUntil([] { return in(ST_WIN); }, 30));
  CHECK(winner == 1 && rig.carriage[0] >= rig.len);
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 60));

  puts("--- lost count: the carriage is shoved to 1,000 steps from END; the next move hits END at speed = E7, re-home");
  tap(0);
  runS(1.9);
  pressFor(0, 0);
  stopped(0);
  rig.carriage[0] = rig.len - 1000;
  pressFor(0, 0);
  CHECK(runUntil([] { return in(ST_HOME); }, 30) && lcdHave[1] == std::string("E7: re-homing   "));
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 120) && near(rig.carriage[0], 100, 10));
}

static void newUpload(uint8_t *flash) {
  memcpy(g_flash, flash, sizeof g_flash);
  g_flash[EE_BUILD] ^= 1;   // the stamp an older build left
  boot();
  puts("--- a new upload on that flash: the old length is dropped, homing measures the tracks again");
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 400));
  int32_t stored = 0;
  memcpy(&stored, g_flash + EE_LEN, sizeof stored);
  printf("    T1 drove %ld of %ld steps, measured %ld, flash holds %d\n", rig.maxCarriage[0], rig.len, trk::trackLen[0], stored);
  CHECK(rig.maxCarriage[0] > rig.len / 2 && near(trk::trackLen[0], rig.len, 20) && stored == trk::trackLen[0]);
  CHECK(!memcmp(g_flash + EE_BUILD, BUILD, sizeof BUILD));   // this build's stamp: its reboots keep the length
}

static void deadDirAtBoot(uint8_t *flash) {
  memcpy(g_flash, flash, sizeof g_flash);
  rig.carriage[1] = 100;   // parked at the start, where every game leaves it
  rig.dirDead[1] = true;
  boot();
  puts("--- T2's DIR dead from power-up: homing drives it away from HOME; the seek gives up a track length later (E3)");
  CHECK(runUntil([] { return in(ST_FAULT); }, 120));
  runS(5);
  printf("    T2 ground %ld steps into its far end, then stopped; LCD |%s|%s|\n", rig.grind[1], lcdHave[0], lcdHave[1]);
  CHECK(faultCode == 3 && rig.grind[1] <= 1500 && trk::failed[1] && trk::mode[1] == trk::IDLE);
}

static void deadDirInGame(uint8_t *flash) {
  memcpy(g_flash, flash, sizeof g_flash);
  boot();
  puts("--- T2's DIR dies mid-game (VS, Hard): its slide and return toward HOME drive it away; 200 past HOME by count = E3");
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 120));
  tap(1);
  runS(1.9);
  pressFor(1, 1);
  stopped(1);
  rig.dirDead[1] = true;
  CHECK(runUntil([] { return in(ST_FAULT); }, 90));
  runS(5);
  printf("    T2 gave up at %ld steps by count (carriage %ld, far end %ld), ground %ld; LCD |%s|%s|\n", trk::pos[1],
         rig.carriage[1], rig.len, rig.grind[1], lcdHave[0], lcdHave[1]);
  CHECK(faultCode == 3 && rig.grind[1] <= 1500 && trk::pos[1] >= -2 * 100 - 1 && trk::mode[1] == trk::IDLE);
}

static void shortT2(uint8_t *flash) {
  memcpy(g_flash, flash, sizeof g_flash);
  rig.t2Short = 300;
  boot();
  puts("--- T2's END 300 steps nearer than T1's (VS, Hard): T2 measures its own length and P2 wins at its END");
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 400));
  printf("    T2 measured %ld steps (its END at %ld), maxPos %ld\n", trk::trackLen[1], lenOf(1), tracks[1].maxPos);
  CHECK(near(trk::trackLen[1], lenOf(1), 20) && near(tracks[1].maxPos, lenOf(1) - 2 * REST, 25));
  tap(1);
  CHECK(in(ST_GAME) && playingCount == 2);
  runS(1.9);
  for (int i = 0; i < cfg.winPresses; i++) pressFor(1, 1);
  CHECK(runUntil([] { return in(ST_WIN); }, 60));
  printf("    P2 won at T2 = %ld steps (its END at %ld)\n", rig.carriage[1], lenOf(1));
  CHECK(winner == 2 && near(rig.carriage[1], lenOf(1), 10));   // its own END click, not past it
}

static void oneTrack(uint8_t *flash) {
  boot();
  puts("--- T2 off (T2_ON 0): first boot homes and measures T1");
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 300));
  bootOrder();
  printf("    T1 measured %ld steps (rig: %ld)\n", trk::trackLen[0], rig.len);
  CHECK(near(trk::trackLen[0], rig.len, 20));
  CHECK(rig.pulses[1] == 0 && rig.enOn[1] == 0);
  for (auto &w : g_tmcWrites) CHECK(w.first == PD9);   // T2's driver is never written either
  puts("--- the menu offers Solo and Settings only");
  button(STOP);
  std::set<std::string> seen;
  for (int i = 0; i < 3; i++) { seen.insert(lcdWant[1]); button(FASTER); }
  CHECK(seen.size() == 2 && seen.count("> Solo          ") && seen.count("> Settings      "));
  while (menuItem() != 0) button(FASTER);
  button(FORWARD);
  button(FORWARD);
  CHECK(in(ST_ATTRACT) && cfg.mode == MODE_SOLO);
  puts("--- Solo on T1, either plate, pressing on while the carriage moves (each press a new target, no new ramp)");
  tap(1);
  runS(1.9);
  for (int i = 0; i < cfg.winPresses; i++) { pressFor(i % 2, 0); runS(0.5); }
  CHECK(retargets >= 3);
  CHECK(runUntil([] { return in(ST_WIN); }, 30));
  CHECK(winner == 1 && rig.carriage[0] >= rig.len);
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 60));
  CHECK(rig.pulses[1] == 0 && rig.enOn[1] == 0);
  memcpy(flash, g_flash, sizeof g_flash);
}

static void rapidFeet(uint8_t *flash) {   // a press re-pops at most every 333 ms
  memcpy(g_flash, flash, sizeof g_flash);
  boot();
  puts("--- Solo, alternating feet at full speed for 4 s: every press counts, the strip still flashes <= 3 times a second");
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 120));
  tap(0);
  runS(1.9);
  int n = presses[0];
  for (int i = 0; i < 23; i++) {   // each foot 130 ms down (a press counts after 100 ms of the core's clock, ~107 real), then off 210 ms (its release needs 150)
    g_analog[PA1 + i % 2] = PLATE_FOOT;
    runS(0.13);
    g_analog[PA1 + i % 2] = PLATE_IDLE;
    runS(0.04);
  }
  printf("    %d presses counted in 3.9 s\n", presses[0] - n);
  CHECK(in(ST_GAME) && presses[0] - n >= 12);
}

static void plateRange(uint8_t *flash) {   // calibration on the 12-bit range
  memcpy(g_flash, flash, sizeof g_flash);
  boot();
  g_analog[PA1] = 120;    // a foot on plate 1 at boot
  g_analog[PA2] = 4095;   // plate 2 unplugged: the pin reads the pull-up
  puts("--- calibration, 12-bit: a foot on plate 1 (asked to step off), plate 2 unplugged (E8, fallback threshold)");
  CHECK(runUntil([] { return in(ST_CALIBRATE); }, 20));
  runS(3);
  CHECK(strncmp(lcdHave[0], "Step off plate 1", 16) == 0);
  g_analog[PA1] = PLATE_IDLE;   // above PLATE_IDLE_MAX: the idle is capped there
  CHECK(runUntil([] { return in(ST_HOME); }, 20));
  printf("    plate 1 idle %d, press below %d; plate 2 threshold %d; LCD |%s|%s|\n", plates[0].idle, plates[0].threshold,
         plates[1].threshold, lcdHave[0], lcdHave[1]);
  CHECK(plates[0].idle == PLATE_IDLE_MAX && plates[0].threshold == PLATE_IDLE_MAX * cfg.pressPercent / 100);
  CHECK(plates[1].threshold == PLATE_FALLBACK_THRESHOLD && strncmp(lcdHave[1], "E8 check plate 2", 16) == 0);
  CHECK(PLATE_FOOT < plates[0].threshold && PLATE_IDLE > plates[0].threshold);   // the rig's foot counts, its idle does not
}

static void endNeverClicks(uint8_t *) {
  rig.towardHome[0] = LOW;   // the blank-flash guess is right: homing finds HOME, then measures toward END
  rig.endDead = true;
  boot();
  puts("--- first boot, T1's END never clicks: the measure gives up 35,000 steps from HOME (LEN_MAX), E3, nothing stored");
  CHECK(runUntil([] { return in(ST_FAULT); }, 200));
  runS(5);
  printf("    T1 ground %ld steps past its real end, then stopped; LCD |%s|%s|\n", rig.grind[0], lcdHave[0], lcdHave[1]);
  CHECK(faultCode == 3 && rig.grind[0] <= 1500 && trk::failed[0] && !trk::trackLen[0] && rig.pulses[1] == 0);
}

// The USB console: type keys, read the replies. Every `say` waits a bit for the loop to act on them.
static void say(const char *keys, double s = 0.3) { Serial.in += keys; runS(s); }
static bool said(const char *s) { return Serial.out.find(s) != std::string::npos; }
static void console(uint8_t *flash) {
  memcpy(g_flash, flash, sizeof g_flash);
  boot();
  puts("--- USB console: d, r, m1 (idle only), x stops like STOP, a Solo game after a long m move is still won");
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 120));
  cfg.mode = savedCfg.mode = MODE_SOLO;   // whatever the flash says
  cfg.level = savedCfg.level = 0;
  CHECK(Serial.out.empty());   // nothing printed unasked: boot, checks, homing
  char want[80];
  say("d\n");
  printf("    d: %s", Serial.out.c_str());
  snprintf(want, sizeof want, "track %ld steps", trk::trackLen[0]);
  CHECK(said("attract") && said(want));
  snprintf(want, sizeof want, "T1 HOME - END - pos %ld/%ld homed 1 mode -", tracks[0].pos, tracks[0].maxPos);
  CHECK(said(want));
  CHECK(!T2_ON || said("T2 HOME "));   // every track's line, not just the first 128 bytes
  rig.carriage[0] = rig.len;   // END clicks; the count is untouched
  runS(0.05);
  Serial.out.clear();
  say("d\n");
  CHECK(said("T1 HOME - END hit pos "));
  rig.carriage[0] = 5000;      // shoved off the start: r finds HOME again
  say("r\n", 0.05);
  CHECK(in(ST_HOME));
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 60) && near(rig.carriage[0], REST, 10));
  say("m1 20000\n");
  CHECK(tracks[0].running);
  stopped(0);
  printf("    m1 20000: T1 pos %ld, carriage %ld\n", tracks[0].pos, rig.carriage[0]);
  CHECK(tracks[0].pos == 20000 && near(rig.carriage[0], 20000 + REST, 10));
  say("m1 0\n", 2);
  CHECK(tracks[0].running);
  say("x\n", 0.2);   // the STOP button's path: it stops, and attract goes to the menu
  CHECK(!tracks[0].running && in(ST_MENU));
  long at = rig.carriage[0];
  runS(1);
  CHECK(rig.carriage[0] == at && at > REST + 1000 && at < 20000);
  say("ff");   // FORWARD twice: the saved game, Solo Easy
  CHECK(in(ST_ATTRACT));
  say("af", 0.1);   // admin, edit the first setting
  CHECK(in(ST_SETTINGS) && editing);
  say("m1 0\n", 1);
  CHECK(tracks[0].running);
  say("x\n", 0.2);   // STOP while editing: the edit goes back, the carriage stops
  CHECK(!tracks[0].running && in(ST_SETTINGS) && !editing);
  say("x\n");
  CHECK(in(ST_ATTRACT));
  cfg.speed = 0;      // slow: the longest return, from the far end (~34 s)
  say("m1 99999\n");
  stopped(0);
  CHECK(tracks[0].pos == tracks[0].maxPos);
  tap(0);
  CHECK(in(ST_GAME));
  Serial.out.clear();
  say("m1 5000\n");
  printf("    m1 in a game: %s", Serial.out.c_str());
  CHECK(said("only when idle") && trk::target[0] == REST);   // refused: the return to 0 goes on
  Serial.out.clear();
  CHECK(runUntil([] { return gs[0] == GS_IDLE; }, 60));
  for (int i = 0; i < cfg.winPresses; i++) { pressFor(0, 0); stopped(0); }
  CHECK(runUntil([] { return in(ST_WIN); }, 60));
  CHECK(winner == 1 && rig.carriage[0] >= rig.len);
  CHECK(runUntil([] { return in(ST_ATTRACT); }, 90));
  CHECK(Serial.out.empty());   // a whole game, and not a byte unasked
}

static void finish() {
  for (int s = 0; s < 2; s++) checkFlashSafe(strips[s], s);
  CHECK(rig.stepsEnOff == 0);
  printf("    input: plate down -> counted <= %llu ms, a game move's first step <= %llu ms after the pass that counted it (the drivers' UART writes come first)\n",
         acceptMax / 1000, startLagMax / 1000);
  CHECK(acceptMax <= (T2_ON ? 180000 : 150000) && startLagMax <= 100000);   // 100 ms of the core's clock (~107 real), plus a loop pass; the pass that starts a move writes the drivers' UART (19 ms a driver)
  printf("    steps: %ld at cruise, the latest %lld us beyond its period (a show() stalls the ISR ~1.05 ms), %ld of them > 0.4 ms late; "
         "longest loop pass %llu us\n", cruiseSteps, stepLateMax, hiccups, passMax);
  printf("    strip: T1's carriage updated every <= %llu ms in a move, <= %ld steps behind; a press pops <= %llu ms after it counts\n",
         followGapMax / 1000, followLagMax, popLagMax / 1000);
  CHECK(followGapMax <= 110000 && followLagMax <= 300 && popLagMax <= 80000);
  printf("    flash-safe: %zu + %zu light frames. %d flash page erases. Win finales:", strips[0].frames.size(),
         strips[1].frames.size(), g_flashErases);
  for (long f : finales) printf(" %ld", f);
  puts("");
}

int main() {
  uint8_t *flash = (uint8_t *)mmap(nullptr, sizeof g_flash, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANON, -1, 0);
  memset(g_flash, 0xFF, sizeof g_flash);   // blank
  int fails = 0;
  using Fn = void (*)(uint8_t *);
  std::vector<Fn> both = {firstBoot, reboot, newUpload, deadDirAtBoot, deadDirInGame, shortT2, console}, one = {oneTrack, rapidFeet, plateRange, endNeverClicks, console};
  for (Fn fn : T2_ON ? both : one) {   // one process each: a reboot starts from scratch
    fflush(stdout);
    pid_t pid = fork();
    if (pid == 0) { fn(flash); finish(); fflush(stdout); _exit(0); }
    int st = 0;
    waitpid(pid, &st, 0);
    fails += !(WIFEXITED(st) && WEXITSTATUS(st) == 0);
  }
  puts(fails ? "FAIL" : T2_ON ? "PASS: first boot measured both tracks; Solo, VS and Super games won; T2's dead DIR capped "
                                 "(E3); all light frames flash-safe"
                               : "PASS (T2 off): boot = LED test, checks, homing, attract; T1 measured, Solo won on T1, T2 "
                                 "took 0 steps; END never clicking capped (E3); all light frames flash-safe");
  return fails != 0;
}
