// Host-side simulation of test_game_basics: runs the real sketch against a fake track.
// make -C tests/test_game_basics/sim test
#include "Arduino.h"
#include "../test_game_basics.ino"
#include <functional>
#include <set>
#include <sys/wait.h>
#include <unistd.h>

#define CHECK(cond)                                                          \
  do {                                                                       \
    if (!(cond)) {                                                           \
      printf("%s:%d: %s\n", __FILE__, __LINE__, #cond);                      \
      fflush(stdout);                                                        \
      _exit(1);                                                              \
    }                                                                        \
  } while (0)

static void boot(World w) {
  g_world = w;
  g_world.stepPin[0] = T1_STEP; g_world.dirPin[0] = T1_DIR; g_world.enPin[0] = T1_EN;
  g_world.homePin[0] = T1_HOME_PIN; g_world.endPin[0] = T1_END_PIN;
  g_world.stepPin[1] = T2_STEP; g_world.dirPin[1] = T2_DIR; g_world.enPin[1] = T2_EN;
  g_world.homePin[1] = T2_HOME_PIN; g_world.endPin[1] = T2_END_PIN;
  g_world.limitPressed = LIMIT_PRESSED;
  g_fastMotion = [] {
    for (int t = 0; t < NUM_TRACKS; t++)
      if (tracks[t].running && rampUs(tracks[t]) < START_US) return true;
    return false;
  };
  setup();
}
static unsigned g_tickUs = 100;   // virtual time per loop(); 5 for scenarios that time steps
static void runMs(unsigned long ms) {
  unsigned long long end = g_us + (unsigned long long)ms * 1000;
  while (g_us < end) { g_inLoop = true; loop(); g_inLoop = false; g_us += g_tickUs; }
}
static bool runUntil(std::function<bool()> pred, unsigned long maxMs) {
  unsigned long long end = g_us + (unsigned long long)maxMs * 1000;
  while (g_us < end) {
    if (pred()) return true;
    g_inLoop = true; loop(); g_inLoop = false; g_us += g_tickUs;
  }
  return pred();
}
static void pressButton(int job) {
  int p = BTN_PINS[job];
  g_pin[p] = LOW; g_driven[p] = true; runMs(60);
  g_pin[p] = HIGH; g_driven[p] = false; runMs(60);
}
static void platePress(int i, int value, unsigned long holdMs) {
  g_analog[PLATE_PINS[i]] = value; runMs(holdMs);
  g_analog[PLATE_PINS[i]] = 3000; runMs(20);
}
static bool has(const std::string &hay, const char *needle) { return hay.find(needle) != std::string::npos; }
static bool starts(const std::string &s, const char *p) { return s.rfind(p, 0) == 0; }
static bool historyStarts(const char *p) {
  for (auto &r : lcd.history) if (starts(r, p)) return true;
  return false;
}
static bool historyHas(const char *row) {
  for (auto &r : lcd.history) if (r == row) return true;
  return false;
}
static bool allColor(const std::vector<uint32_t> &f, uint32_t c) {
  for (uint32_t p : f) if (p != c) return false;
  return !f.empty();
}
static bool anyFrame(uint32_t c) {
  for (auto &f : strip.frames) if (allColor(f, c)) return true;
  return false;
}
static int distinctColors(const std::vector<uint32_t> &f) {
  return (int)std::set<uint32_t>(f.begin(), f.end()).size();
}
static void finish() {
  CHECK(g_world.violations == 0);
  CHECK(g_delayInLoop == 0);
  CHECK(g_lcdFast == 0);       // no LCD byte while a track runs faster than START_US
  CHECK(g_showFastBad == 0);   // only one-LED strip redraws while fast
}
static bool toMenu() { return runUntil([] { return state == ST_MENU; }, 60000); }
static void sendSerial(const char *s) { Serial.in += s; runMs(5); }
static long maxCarriage = -999, minCarriage = 999999;
static void track(unsigned long ms) {
  unsigned long long end = g_us + (unsigned long long)ms * 1000;
  while (g_us < end) {
    g_inLoop = true; loop(); g_inLoop = false; g_us += 100;
    if (g_world.carriage[0] > maxCarriage) maxCarriage = g_world.carriage[0];
    if (g_world.carriage[0] < minCarriage) minCarriage = g_world.carriage[0];
  }
}
static void selectMenu(const char *label) {
  for (int i = 0; i < 10 && !starts(lcd.row[1], label); i++) pressButton(BTN_FASTER);
  CHECK(starts(lcd.row[1], label));
  pressButton(BTN_FORWARD);
}

static void boot_clean() {
  boot(World());
  CHECK(toMenu());
  CHECK(state == ST_MENU);
  CHECK(tracks[0].maxPos == 2800);
  CHECK(tracks[0].pos == 0);
  CHECK(g_world.carriage[0] == 100);
  CHECK(Serial.out.find("READY") != std::string::npos);
  CHECK(has(Serial.out, "2800"));
  if (T1_EN >= 0) CHECK(g_world.enLowSeen[0]);
  CHECK(historyHas("################"));
  CHECK(anyFrame(Adafruit_NeoPixel::Color(60, 0, 0)));
  CHECK(anyFrame(Adafruit_NeoPixel::Color(0, 60, 0)));
  CHECK(anyFrame(Adafruit_NeoPixel::Color(0, 0, 60)));
  runMs(2500);
  CHECK(lcd.row[0] == "Ready. Pick game");
  CHECK(starts(lcd.row[1], "> 1P Easy"));
  CHECK(distinctColors(strip.frames.back()) >= 20);   // was: all green (menu is a rainbow now)
  if (T1_EN >= 0) CHECK(g_pin[T1_EN] == HIGH);
}
static void home_dir_wrong() {
  World w; w.trueHomeDir[0] = HIGH; boot(w);
  CHECK(runUntil([] { return state == ST_FAULT; }, 60000));
  CHECK(faultCode == F_HOME_DIR);
  CHECK(lcd.row[0] == "FAULT: HOME DIR ");
  CHECK(lcd.row[1] == "flip T1_HOME_DIR");
  CHECK(has(Serial.out, "flip T1_HOME_DIR"));
  if (T1_EN >= 0) CHECK(g_pin[T1_EN] == HIGH);
  CHECK(g_world.carriage[0] <= 3001);
  long s = g_world.steps[0];
  runMs(1000);
  CHECK(g_world.steps[0] == s);
}
static void mode1_win_and_brush() {
  boot(World()); CHECK(toMenu());
  pressButton(BTN_FORWARD);
  CHECK(state == ST_GAME);
  CHECK(starts(lcd.row[0], "1P Easy"));
  platePress(0, 800, 100);
  runMs(1000);
  CHECK(g_world.carriage[0] == 100);
  for (int i = 0; i < 5; i++) {
    platePress(0, 800, 400);
    CHECK(runUntil([] { return !tracks[0].running; }, 10000));
    if (i == 0) CHECK(tracks[0].pos == 560);
  }
  CHECK(runUntil([] { return state == ST_WIN; }, 5000));
  CHECK(lcd.row[0] == "PLAYER 1 WINS!  ");
  CHECK(runUntil([] { return state == ST_MENU; }, 20000));
  CHECK(g_world.carriage[0] == 100);
  CHECK(tracks[0].pos == 0);
}
static void mode3_drift() {
  boot(World()); CHECK(toMenu());
  pressButton(BTN_FASTER);
  CHECK(starts(lcd.row[1], "> 1P Hard"));
  pressButton(BTN_FORWARD);
  platePress(0, 800, 400);
  CHECK(runUntil([] { return !tracks[0].running && gs[0] == GS_IDLE; }, 10000));
  g_world.minPos[0] = g_world.carriage[0];
  runMs(800);
  CHECK(tracks[0].pos == 560);
  runMs(700);
  CHECK(tracks[0].pos < 560);
  CHECK(runUntil([] { return tracks[0].pos == 0 && !tracks[0].running; }, 20000));
  CHECK(g_world.minPos[0] >= 100);
  CHECK(historyStarts("Drifting back!"));
  platePress(0, 800, 400);
  CHECK(runUntil([] { return tracks[0].pos == 560 && !tracks[0].running; }, 10000));
}
static void stop_during_move() {
  boot(World()); CHECK(toMenu());
  pressButton(BTN_FORWARD);
  platePress(0, 800, 400);
  runMs(200);
  CHECK(tracks[0].running);
  g_pin[BTN_PINS[BTN_STOP]] = LOW; g_driven[BTN_PINS[BTN_STOP]] = true;
  runMs(21);
  long s = g_world.steps[0];
  runMs(500);
  CHECK(g_world.steps[0] == s);
  CHECK(!tracks[0].running);
  CHECK(state == ST_MENU);
}
static void button_held_at_boot() {
  g_pin[39] = LOW; g_driven[39] = true;
  boot(World());
  CHECK(has(Serial.out, "pin 39"));
  CHECK(has(Serial.out, "held"));
  CHECK(historyStarts("Button held?"));
  g_pin[39] = HIGH; g_driven[39] = false;
  CHECK(toMenu());
}
static void one_track_menu() {
  boot(World()); CHECK(toMenu());
  std::set<std::string> seen;
  for (int i = 0; i < 8; i++) { pressButton(BTN_FASTER); seen.insert(lcd.row[1]); }
  const char *want[] = {"> 1P Easy", "> 1P Hard", "> Manual drive", "> Buttons", "> Re-home"};
  for (const char *w : want) {
    bool found = false;
    for (auto &s : seen) if (starts(s, w)) found = true;
    CHECK(found);
  }
  for (auto &s : seen) CHECK(!has(s, "Race"));
}
static void parked_on_end_ok() {
  World w; w.carriage[0] = 3000; boot(w);
  CHECK(toMenu());
  CHECK(tracks[0].maxPos == 2800);
}
static void parked_on_end_wrong_dir() {
  World w; w.carriage[0] = 3000; w.trueHomeDir[0] = HIGH; boot(w);
  CHECK(runUntil([] { return state == ST_FAULT; }, 60000));
  CHECK(faultCode == F_END_STAYS);
  CHECK(g_world.steps[0] <= UNPARK_STEPS + 5);
}
static void race() {
  boot(World()); CHECK(toMenu());
  CHECK(tracks[0].maxPos == 2800);
  CHECK(tracks[1].maxPos == 2800);
  pressButton(BTN_FASTER); pressButton(BTN_FASTER);
  CHECK(starts(lcd.row[1], "> 2P Race"));
  pressButton(BTN_FORWARD);
  for (int i = 0; i < 5; i++) {
    platePress(1, 800, 400);
    CHECK(runUntil([] { return !tracks[1].running; }, 10000));
  }
  CHECK(runUntil([] { return state == ST_WIN; }, 5000));
  CHECK(lcd.row[0] == "PLAYER 2 WINS!  ");
  CHECK(runUntil([] { return state == ST_MENU; }, 30000));
  CHECK(tracks[0].pos == 0);
  CHECK(tracks[1].pos == 0);
}

// --- review round 1 ---
static void retry_after_home_dir_fault() {
  World w; w.trueHomeDir[0] = HIGH; boot(w);
  CHECK(runUntil([] { return state == ST_FAULT; }, 60000));
  CHECK(faultCode == F_HOME_DIR);
  long s = g_world.steps[0];
  for (int i = 0; i < 3; i++) { pressButton(BTN_FORWARD); runMs(2000); }
  sendSerial("r"); runMs(2000);
  CHECK(g_world.steps[0] == s);
  CHECK(state == ST_FAULT);
  CHECK(has(Serial.out, "Not moving."));
}
static void parked_on_home_wrong_dir() {
  World w; w.carriage[0] = 0; w.trueHomeDir[0] = HIGH; boot(w);
  CHECK(runUntil([] { return state == ST_FAULT; }, 60000));
  CHECK(faultCode == F_HOME_HELD);
  CHECK(g_world.steps[0] <= BACKOFF_STEPS + 5);
  CHECK(starts(lcd.row[1], "flip HOME_DIR?"));
  long s = g_world.steps[0];
  sendSerial("r"); pressButton(BTN_FORWARD); runMs(2000);
  CHECK(g_world.steps[0] == s);
}
static void stop_held_at_boot() {
  int sp = BTN_PINS[BTN_STOP];
  g_pin[sp] = LOW; g_driven[sp] = true;
  boot(World());
  runMs(3000);
  CHECK(state == ST_FAULT);
  CHECK(faultCode == F_STOP_HELD);
  CHECK(g_world.steps[0] == 0);
  sendSerial("r"); runMs(500);
  CHECK(g_world.steps[0] == 0);
  CHECK(has(Serial.out, "STOP still reads held"));
  g_pin[sp] = HIGH; g_driven[sp] = false; runMs(100);
  sendSerial("r");
  CHECK(toMenu());
}
static void stop_held_blocks_motion() {
  boot(World()); CHECK(toMenu());
  int sp = BTN_PINS[BTN_STOP];
  g_pin[sp] = LOW; g_driven[sp] = true; runMs(60);
  long s = g_world.steps[0];
  sendSerial("f");
  CHECK(state == ST_GAME);
  platePress(0, 800, 400);
  runMs(1000);
  CHECK(g_world.steps[0] == s);
}
static void en_held_in_game() {
  if (T1_EN < 0) return;
  boot(World()); CHECK(toMenu());
  runMs(2500);
  CHECK(g_pin[T1_EN] == HIGH);
  pressButton(BTN_FORWARD);
  CHECK(state == ST_GAME);
  runMs(EN_IDLE_OFF_MS + 1000);
  CHECK(g_pin[T1_EN] == LOW);
}
// Reviewer's extra scenarios (rv/extra.cpp, rv/retry2.cpp), probes turned into checks.
static void manual_limits() {
  boot(World()); CHECK(toMenu());
  selectMenu("> Manual drive");
  CHECK(state == ST_MANUAL);
  for (int i = 0; i < 6; i++) pressButton(BTN_FASTER);
  pressButton(BTN_FORWARD);
  track(10000);
  CHECK(maxCarriage < 3000);
  CHECK(tracks[0].pos == 2800);
  pressButton(BTN_REVERSE);
  track(10000);
  CHECK(minCarriage > 0);
  CHECK(tracks[0].pos == 0);
  pressButton(BTN_STOP); CHECK(state == ST_MENU);
}
static void manual_stop() {
  boot(World()); CHECK(toMenu());
  selectMenu("> Manual drive");
  pressButton(BTN_FORWARD);
  runMs(300);
  CHECK(tracks[0].running);
  pressButton(BTN_STOP);
  long s = g_world.steps[0]; runMs(300); CHECK(g_world.steps[0] == s);
  CHECK(state == ST_MANUAL);
  pressButton(BTN_STOP); CHECK(state == ST_MENU);
}
static void manual_stop_held_forward() {
  boot(World()); CHECK(toMenu());
  selectMenu("> Manual drive");
  int sp = BTN_PINS[BTN_STOP];
  g_pin[sp] = LOW; g_driven[sp] = true; runMs(60);
  CHECK(state == ST_MENU);
}
static void stop_during_homing() {
  boot(World());
  CHECK(runUntil([] { return state == ST_MEASURE_SEEK && tracks[0].pos > 300; }, 60000));
  sendSerial("x");
  CHECK(state == ST_FAULT && faultCode == F_STOPPED);
  long s = g_world.steps[0]; runMs(500); CHECK(g_world.steps[0] == s);
  pressButton(BTN_FORWARD);
  CHECK(toMenu());
  CHECK(g_world.carriage[0] == 100);
}
static void serial_wrong_state() {
  boot(World()); CHECK(toMenu());
  pressButton(BTN_FORWARD); CHECK(state == ST_GAME);
  sendSerial("r"); CHECK(state == ST_GAME);
  sendSerial("c"); CHECK(has(Serial.out, "c works in the menu only"));
  sendSerial("x"); CHECK(state == ST_MENU);
  sendSerial("1"); runMs(600); CHECK(!tracks[0].running);
  CHECK(state == ST_MENU);
  sendSerial("r"); CHECK(state == ST_HOME_SEEK);
  CHECK(toMenu());
  sendSerial("d"); sendSerial("i"); sendSerial("p"); runMs(500);
  CHECK(has(Serial.out, "state MENU"));
}
static void parked_on_home_ok() {
  World w; w.carriage[0] = 0; boot(w);
  CHECK(toMenu()); CHECK(tracks[0].maxPos == 2800);
}
static void hard_idle_at_zero() {
  boot(World()); CHECK(toMenu());
  selectMenu("> 1P Hard");
  long s = g_world.steps[0]; runMs(5000);
  CHECK(g_world.steps[0] == s);
}
static void checkNoJump();
static void press_during_forward() {
  boot(World()); CHECK(toMenu());
  pressButton(BTN_FORWARD);
  g_tickUs = 5; g_world.recordSteps = true;
  platePress(0, 800, 400);
  runMs(100);
  platePress(0, 800, 400);
  CHECK(runUntil([] { return !tracks[0].running; }, 10000));
  CHECK(tracks[0].pos == 1120);
  checkNoJump();   // the second press did not restart the ramp
}
static void lost_steps_game() {
  boot(World()); CHECK(toMenu());
  pressButton(BTN_FORWARD);
  g_world.carriage[0] += 2000;   // the belt slipped: carriage is far ahead of pos
  for (int i = 0; i < 5 && state == ST_GAME; i++) {
    platePress(0, 800, 400);
    runUntil([] { return !tracks[0].running; }, 10000);
  }
  CHECK(g_world.carriage[0] <= 3001);
  // was: state == ST_WIN. END clicked at speed before the count got there: stop and re-home.
  CHECK(has(Serial.out, "at speed"));
  CHECK(toMenu());
  CHECK(g_world.carriage[0] == 100);
}

// --- bench 2026-10-02: NC limits, plate drift, ramp, LEDs ---
static void nc_wire_loose() {
  World w; w.limitsLoose = true; boot(w);
  runMs(3000);
  CHECK(state == ST_FAULT);
  CHECK(faultCode == F_LIMITS);
  CHECK(g_world.steps[0] == 0);
}
static void startEasy() {
  CHECK(toMenu());
  pressButton(BTN_FORWARD);
  CHECK(state == ST_GAME);
  runMs(500);
}
static void plate_drift() {
  g_analog[A0] = 3000;   // bench idle; the old 60%-of-boot threshold (1800) misses a 2100 press
  boot(World()); startEasy();
  long s = g_world.steps[0];
  for (int i = 0; i <= 2000; i++) { g_analog[A0] = 3000 - 500 * i / 2000; runMs(10); }
  CHECK(presses[0] == 0);
  CHECK(g_world.steps[0] == s);
  g_analog[A0] = 2100; runMs(400);
  CHECK(runUntil([] { return presses[0] == 1; }, 200));
}
static void plate_spike_ignored() {
  boot(World()); startEasy();
  int thr = plates[0].threshold;
  g_analog[A0] = 4095; runMs(200);
  g_analog[A0] = 3000; runMs(500);
  CHECK(presses[0] == 0);
  CHECK(plates[0].threshold == thr);
  g_analog[A0] = 800; runMs(400);    // held press with a spike in the middle: still one press
  g_analog[A0] = 4095; runMs(100);
  g_analog[A0] = 800; runMs(400);
  g_analog[A0] = 3000; runMs(500);
  CHECK(presses[0] == 1);
}
// No step interval jumps vs the one before (all recorded steps, gaps > 20 ms split moves).
static void checkNoJump() {
  auto &t = g_world.stepTimes;
  CHECK(t.size() > 10);
  for (size_t i = 2; i < t.size(); i++) {
    long d1 = (long)(t[i - 1] - t[i - 2]), d2 = (long)(t[i] - t[i - 1]);
    if (d1 >= 20000 || d2 >= 20000) continue;
    long slow = (long)START_US * 9 / 10;   // a pause at the start/stop speed (and resuming) is safe
    if ((d2 > d1 && d1 >= slow) || (d1 > d2 && d2 >= slow)) continue;
    if (labs(d2 - d1) > d1 / 10 + 20) { printf("jump %ld -> %ld at step %zu\n", d1, d2, i); CHECK(false); }
  }
}
// Every move starts and ends slow, and no step interval jumps.
static void checkRamp(int minMoves) {
  checkNoJump();
  auto &t = g_world.stepTimes;
  size_t a = 0;
  int moves = 0;
  while (a < t.size()) {
    size_t b = a + 1;
    while (b < t.size() && t[b] - t[b - 1] < 20000) b++;   // [a, b) = one move
    if (b - a >= 4) {
      moves++;
      CHECK(t[a + 1] - t[a] >= START_US * 9 / 10);
      CHECK(t[b - 1] - t[b - 2] >= START_US * 9 / 10);
    }
    a = b;
  }
  CHECK(moves >= minMoves);
}
// Neither switch was ever reached faster than START_US.
static void checkSwitchesSlow(long len) {
  auto &t = g_world.stepTimes;
  auto &p = g_world.stepPos;
  for (size_t i = 1; i < t.size(); i++)
    if ((p[i] <= 0 || p[i] >= len) && t[i] - t[i - 1] < START_US * 9 / 10) {
      printf("switch reached at %llu us/step, carriage %ld\n", t[i] - t[i - 1], p[i]);
      CHECK(false);
    }
}
// Hold the plate until the sketch counts press n, then release.
static void pressUntil(int n) {
  g_analog[A0] = 2000; CHECK(runUntil([n] { return presses[0] == n; }, 2000));
  g_analog[A0] = 3000; runMs(60);
}
static void ramp_no_jerk() {
  World w; w.len = 34000; w.carriage[0] = 17000; boot(w); startEasy();
  g_tickUs = 5;
  g_world.recordSteps = true;
  pressUntil(1);   // press 2 lands at cruise, press 3 during the decel of the extended move
  CHECK(runUntil([] { return tracks[0].legSteps > 3000; }, 20000));
  pressUntil(2);
  CHECK(runUntil([] { return labs(tracks[0].target - tracks[0].pos) < 900; }, 20000));
  pressUntil(3);
  CHECK(runUntil([] { return !tracks[0].running; }, 30000));
  runMs(200);
  pressUntil(4); CHECK(runUntil([] { return !tracks[0].running; }, 30000)); runMs(200);
  pressUntil(5);
  CHECK(runUntil([] { return state == ST_WIN; }, 30000));
  CHECK(runUntil([] { return state == ST_MENU; }, 60000));   // ramp home, creep, back off
  checkRamp(5);
  checkSwitchesSlow(34000);
  CHECK(g_world.carriage[0] == 100);
}
static void press_during_decel() {
  World w; w.len = 34000; w.carriage[0] = 17000; boot(w); startEasy();
  g_tickUs = 5;
  g_world.recordSteps = true;
  pressUntil(1);
  CHECK(runUntil([] { return tracks[0].running && labs(tracks[0].target - tracks[0].pos) < 600; }, 20000));
  pressUntil(2);
  CHECK(runUntil([] { return !tracks[0].running; }, 30000));
  CHECK(tracks[0].pos == 2 * ((33800 + 4) / 5));
  checkRamp(1);
}
static void lost_steps_rezero() {
  World w; w.len = 34000; w.carriage[0] = 17000; boot(w); startEasy();
  g_tickUs = 5;
  g_world.recordSteps = true;
  for (int i = 0; i < 5 && state == ST_GAME; i++) {
    pressUntil(i + 1);
    CHECK(runUntil([] { return !tracks[0].running; }, 30000));
    runMs(200);
    if (i == 1) g_world.carriage[0] -= 4000;   // a stall lost 4000 forward steps
  }
  CHECK(runUntil([] { return state == ST_WIN; }, 30000));   // END clicked at creep speed
  CHECK(runUntil([] { return state == ST_MENU; }, 60000));
  CHECK(g_world.carriage[0] == 100);   // re-zeroed on the home switch
  CHECK(tracks[0].pos == 0);
  checkSwitchesSlow(34000);
}
static void plate_stuck_rearms() {
  g_analog[A0] = 3080; boot(World()); startEasy();
  g_analog[A0] = 2400; runMs(400);
  CHECK(runUntil([] { return !tracks[0].running; }, 10000));
  g_analog[A0] = 2700; runMs(5000);   // released, but the idle settled at 2700 (bench range)
  for (int i = 0; i < 3; i++) { g_analog[A0] = 2300; runMs(400); g_analog[A0] = 2700; runMs(400); }
  CHECK(presses[0] == 4);
}
static void plate_high_flaky() {
  boot(World()); startEasy();
  g_analog[A0] = 3700; runMs(2000);   // flaky wire, above any real idle
  g_analog[A0] = 3000; runMs(3000);
  CHECK(presses[0] == 0);
  for (int i = 0; i < 3; i++) { g_analog[A0] = 2400; runMs(400); g_analog[A0] = 3000; runMs(400); }
  CHECK(presses[0] == 3);
}
static void plate_standing_kid() {
  g_analog[A0] = 3080; boot(World()); startEasy();
  g_analog[A0] = 2700; runMs(400);
  CHECK(presses[0] == 1);
  CHECK(runUntil([] { return !tracks[0].running; }, 10000));
  g_analog[A0] = 2760; runMs(3000);   // still standing, a little lighter
  g_analog[A0] = 2500; runMs(400);
  CHECK(presses[0] == 2);
}
static void manual_ramp() {
  World w; w.len = 34000; w.carriage[0] = 17000; boot(w); CHECK(toMenu());
  selectMenu("> Manual drive");
  for (int i = 0; i < 3; i++) pressButton(BTN_FASTER);   // level 8 = 1500 us
  g_tickUs = 5; g_world.recordSteps = true;
  pressButton(BTN_FORWARD); runMs(4000);
  pressButton(BTN_FASTER); runMs(10); pressButton(BTN_FASTER); runMs(3000);   // level 10 = 500 us
  pressButton(BTN_REVERSE); runMs(3000);
  CHECK(tracks[0].towardHome && tracks[0].running);
  checkNoJump();
  auto &t = g_world.stepTimes;   // the forward run ended slow before DIR flipped
  size_t i = 1;
  while (i < t.size() && t[i] - t[i - 1] < 20000) i++;
  CHECK(i < t.size());
  CHECK(t[i - 1] - t[i - 2] >= START_US * 9 / 10);
}
static void cruise_reached() {
  World w; w.len = 34000; w.carriage[0] = 17000; boot(w);
  CHECK(runUntil([] { return state == ST_RETURN; }, 120000));
  CHECK(tracks[0].maxPos == 33800);
  g_tickUs = 5;
  runMs(3000);   // past the 2000-step ramp
  long s = g_world.steps[0];
  runMs(1000);
  CHECK(g_world.steps[0] - s > 5000);
  CHECK(toMenu());
}
static bool gameFrame(const std::vector<uint32_t> &f, int at) {
  if ((int)f.size() != 29) return false;
  for (int i = 0; i < 29; i++)
    if (f[i] != (i == at ? Adafruit_NeoPixel::Color(255, 255, 255) : Adafruit_NeoPixel::Color(18, 18, 18)))
      return false;
  return true;
}
static void leds_ready_rainbow() {
  boot(World()); CHECK(toMenu());
  runMs(100);
  std::vector<uint32_t> a = strip.frames.back();
  CHECK(distinctColors(a) >= 20);
  runMs(300);
  CHECK(distinctColors(strip.frames.back()) >= 20);
  CHECK(strip.frames.back() != a);   // animated
}
static void leds_game_white() {
  boot(World()); startEasy();
  CHECK(gameFrame(strip.frames.back(), 0));   // carriage at the start switch = LED 0
  platePress(0, 800, 400);
  CHECK(runUntil([] { return !tracks[0].running; }, 10000));
  runMs(200);
  CHECK(tracks[0].pos == 560);
  CHECK(gameFrame(strip.frames.back(), (560 * 28 + 1400) / 2800));
}

struct Scenario { const char *name; int tracks; void (*fn)(); };
static const Scenario SCENARIOS[] = {
  {"boot_clean", 1, boot_clean},
  {"home_dir_wrong", 1, home_dir_wrong},
  {"mode1_win_and_brush", 1, mode1_win_and_brush},
  {"mode3_drift", 1, mode3_drift},
  {"stop_during_move", 1, stop_during_move},
  {"button_held_at_boot", 1, button_held_at_boot},
  {"one_track_menu", 1, one_track_menu},
  {"parked_on_end_ok", 1, parked_on_end_ok},
  {"parked_on_end_wrong_dir", 1, parked_on_end_wrong_dir},
  {"retry_after_home_dir_fault", 1, retry_after_home_dir_fault},
  {"parked_on_home_wrong_dir", 1, parked_on_home_wrong_dir},
  {"stop_held_at_boot", 1, stop_held_at_boot},
  {"stop_held_blocks_motion", 1, stop_held_blocks_motion},
  {"en_held_in_game", 1, en_held_in_game},
  {"manual_limits", 1, manual_limits},
  {"manual_stop", 1, manual_stop},
  {"manual_stop_held_forward", 1, manual_stop_held_forward},
  {"stop_during_homing", 1, stop_during_homing},
  {"serial_wrong_state", 1, serial_wrong_state},
  {"parked_on_home_ok", 1, parked_on_home_ok},
  {"hard_idle_at_zero", 1, hard_idle_at_zero},
  {"press_during_forward", 1, press_during_forward},
  {"lost_steps_game", 1, lost_steps_game},
  {"nc_wire_loose", 1, nc_wire_loose},
  {"plate_drift", 1, plate_drift},
  {"plate_spike_ignored", 1, plate_spike_ignored},
  {"ramp_no_jerk", 1, ramp_no_jerk},
  {"cruise_reached", 1, cruise_reached},
  {"leds_ready_rainbow", 1, leds_ready_rainbow},
  {"leds_game_white", 1, leds_game_white},
  {"press_during_decel", 1, press_during_decel},
  {"lost_steps_rezero", 1, lost_steps_rezero},
  {"plate_stuck_rearms", 1, plate_stuck_rearms},
  {"plate_high_flaky", 1, plate_high_flaky},
  {"plate_standing_kid", 1, plate_standing_kid},
  {"manual_ramp", 1, manual_ramp},
  {"race", 2, race},
};

int main() {
  int n = 0, passed = 0;
  for (const Scenario &s : SCENARIOS) {
    if (s.tracks != TRACK_COUNT) continue;
    n++;
    fflush(stdout);
    pid_t pid = fork();
    if (pid == 0) { s.fn(); finish(); _exit(0); }
    int st = 0;
    waitpid(pid, &st, 0);
    bool ok = WIFEXITED(st) && WEXITSTATUS(st) == 0;
    if (ok) passed++;
    printf("%s ... %s\n", s.name, ok ? "PASS" : "FAIL");
  }
  printf("%d scenarios, %d passed\n", n, passed);
  return passed == n ? 0 : 1;
}
