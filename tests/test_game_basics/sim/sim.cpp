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
  setup();
}
static void runMs(unsigned long ms) {
  unsigned long long end = g_us + (unsigned long long)ms * 1000;
  while (g_us < end) { g_inLoop = true; loop(); g_inLoop = false; g_us += 100; }
}
static bool runUntil(std::function<bool()> pred, unsigned long maxMs) {
  unsigned long long end = g_us + (unsigned long long)maxMs * 1000;
  while (g_us < end) {
    if (pred()) return true;
    g_inLoop = true; loop(); g_inLoop = false; g_us += 100;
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
  g_analog[PLATE_PINS[i]] = 3600; runMs(20);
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
static void finish() {
  CHECK(g_world.violations == 0);
  CHECK(g_delayInLoop == 0);
}
static bool toMenu() { return runUntil([] { return state == ST_MENU; }, 60000); }

static void boot_clean() {
  boot(World());
  CHECK(toMenu());
  CHECK(state == ST_MENU);
  CHECK(tracks[0].maxPos == 2800);
  CHECK(tracks[0].pos == 0);
  CHECK(g_world.carriage[0] == 100);
  CHECK(Serial.out.find("READY") != std::string::npos);
  CHECK(has(Serial.out, "2800"));
  CHECK(g_world.enLowSeen[0]);
  CHECK(historyHas("################"));
  CHECK(anyFrame(Adafruit_NeoPixel::Color(60, 0, 0)));
  CHECK(anyFrame(Adafruit_NeoPixel::Color(0, 60, 0)));
  CHECK(anyFrame(Adafruit_NeoPixel::Color(0, 0, 60)));
  runMs(2500);
  CHECK(lcd.row[0] == "Ready. Pick game");
  CHECK(starts(lcd.row[1], "> 1P Easy"));
  CHECK(allColor(strip.frames.back(), Adafruit_NeoPixel::Color(0, 60, 0)));
  CHECK(g_pin[T1_EN] == HIGH);
}
static void home_dir_wrong() {
  World w; w.trueHomeDir[0] = HIGH; boot(w);
  CHECK(runUntil([] { return state == ST_FAULT; }, 60000));
  CHECK(faultCode == F_HOME_DIR);
  CHECK(lcd.row[0] == "FAULT: HOME DIR ");
  CHECK(lcd.row[1] == "flip T1_HOME_DIR");
  CHECK(has(Serial.out, "flip T1_HOME_DIR"));
  CHECK(g_pin[T1_EN] == HIGH);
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
