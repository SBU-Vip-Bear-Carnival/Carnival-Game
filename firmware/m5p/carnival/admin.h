#pragma once
// What staff use: the menu, the admin panel (settings and tests), the boot checks (self-test, plate calibration),
// and the setup()/loop() glue. The GIGA's game/admin.h, with its Serial console. Nothing here calls delay() either.

const char *const SPEED_NAMES[] = {"slow", "normal", "fast"};
const char *const LIGHT_NAMES[] = {"Party", "Calm"};
struct SetItem { const char *name; uint8_t *v; uint8_t lo, hi, step; const char *const *names; };
const SetItem SET_ITEMS[] = {
  {"Plate press %", &cfg.pressPercent, 50, 90, 1, nullptr},   // lower = a harder press
  {"Plate test", nullptr, 0, 0, 0, nullptr},
  {"Calibrate plates", nullptr, 0, 0, 0, nullptr},
  {"Presses to win", &cfg.winPresses, WIN_MIN, WIN_MAX, 1, nullptr},
  {"Game speed", &cfg.speed, 0, 2, 1, SPEED_NAMES},
  {"Lights", &cfg.calm, 0, 1, 1, LIGHT_NAMES},
  {"Brightness", &cfg.brightness, 30, 120, 10, nullptr},
  {"Self-test", nullptr, 0, 0, 0, nullptr},
  {"Light test", nullptr, 0, 0, 0, nullptr},
  {"Re-home track", nullptr, 0, 0, 0, nullptr},
};
enum { SI_PLATES = 1, SI_CALIBRATE, SI_SELFTEST = 7, SI_LIGHTS, SI_REHOME, SI_COUNT };
int setIndex = 0, testStep = 0, testWarnings = 0;
bool editing = false, bootChecks = true;   // bootChecks: self-test + calibration lead on to homing
unsigned long testWaitMs = 0, plateShownMs = 0, calSampleMs = 0, calStartMs = 0;
struct Cal { long sum; int n, lo, hi; } cal[2];
bool calStepOff = false;

void enterSettings() {
  stopTracks();
  editing = false;
  setState(ST_SETTINGS);
}

void enterSelfTest() {
  testStep = testWarnings = 0;
  testWaitMs = 0;
  setState(ST_SELFTEST);
}

void calClear() {
  for (Cal &c : cal) c = {0, 0, 32767, 0};
}

void enterCalibrate() {
  calClear();
  calStepOff = false;
  calStartMs = millis();
  lcdShow(F("Calibrating..."), F("don't step on me"));
  setState(ST_CALIBRATE);
}

// One check per line, CHECK_MS each (a warning stays WARN_MS). Loose limits and a stuck STOP are faults; another stuck
// button is a warning and the boot goes on.
void runSelfTest(unsigned long now) {
  if (now - stateEnteredMs < testWaitMs) return;
  stateEnteredMs = now;
  testWaitMs = CHECK_MS;
  int k = testStep++;
  char l2[24];
  if (k < NUM_TRACKS) {
    if (tracks[k].home && tracks[k].end) { fault(1); return; }
    snprintf_P(l2, sizeof l2, PSTR("T%d switches OK"), k + 1);
  } else if (k == NUM_TRACKS) {
    if (stopHeld()) { fault(6); return; }
    strcpy_P(l2, PSTR("Buttons OK"));
    for (int i = 0; i < 5; i++)
      if (digitalRead(BTN_PIN[i]) == LOW) {
        snprintf_P(l2, sizeof l2, PSTR("Stuck %s %d"), BTN_NAMES[i], BTN_PIN[i]);
        testWaitMs = WARN_MS;
        testWarnings++;
      }
  } else if (k == NUM_TRACKS + 1) {
    snprintf_P(l2, sizeof l2, testWarnings ? PSTR("%d warning(s)") : PSTR("All good!"), testWarnings);
  } else {
    if (bootChecks) enterCalibrate();
    else enterSettings();
    return;
  }
  lcdShow(F("Self-test"), l2);
}

// Plates: CAL_MS of readings with nobody on them; idle = the mean, noise = max - min. Someone on a
// plate (or a short): ask them to step off and wait up to CAL_STEP_OFF_MS. Unplugged, still low or
// noisy = an E8 warning, and the boot goes on.
void runCalibrate(unsigned long now) {
  if (now - calSampleMs >= PLATE_READ_MS) {
    calSampleMs = now;
    for (int i = 0; i < 2; i++) {
      int r = plateRaw(i);
      cal[i].sum += r;
      cal[i].n++;
      if (r < cal[i].lo) cal[i].lo = r;
      if (r > cal[i].hi) cal[i].hi = r;
    }
  }
  if (now - stateEnteredMs < (calStepOff ? 500 : CAL_MS)) return;
  int idle[2];
  for (int i = 0; i < 2; i++) idle[i] = cal[i].n ? cal[i].sum / cal[i].n : 0;
  for (int i = 0; i < 2; i++)
    if (idle[i] < PLATE_FALLBACK_THRESHOLD && now - calStartMs < CAL_STEP_OFF_MS) {
      char l1[24];
      snprintf_P(l1, sizeof l1, PSTR("Step off plate %d"), i + 1);
      lcdShow(l1, F("please!"));
      calStepOff = true;
      calClear();
      stateEnteredMs = now;
      return;
    }
  if (calStepOff) { calClear(); calStepOff = false; stateEnteredMs = now; lcdShow(F("Calibrating..."), F("don't step on me")); return; }
  int warned = 0;
  for (int i = 0; i < 2; i++) {
    int noise = cal[i].hi - cal[i].lo;
    bool w = idle[i] > PLATE_UNPLUGGED || idle[i] < PLATE_FALLBACK_THRESHOLD || noise * 100L > (long)idle[i] * PLATE_NOISE_PERCENT;
    plates[i] = Plate();
    setIdle(plates[i], idle[i] > PLATE_IDLE_MAX ? PLATE_IDLE_MAX : idle[i]);
    if (idle[i] > PLATE_UNPLUGGED || idle[i] < PLATE_FALLBACK_THRESHOLD) plates[i].threshold = PLATE_FALLBACK_THRESHOLD;
    if (w && !warned) warned = i + 1;
  }
  if (warned) {
    char l2[24];
    snprintf_P(l2, sizeof l2, PSTR("E8 check plate %d"), warned);
    lcdNotice(F("Ask a grown-up!"), l2, now);
  }
  if (bootChecks) reHome();
  else enterSettings();
}

void runLightTest(unsigned long now) {   // lights.h draws it; each step >= 1 s. At boot only the colours, then the self-test
  const char *const names[] = {"red", "green", "blue", "white"};
  unsigned long t = now - stateEnteredMs;
  char l2[24];
  if (t < 4000) snprintf_P(l2, sizeof l2, PSTR("all %s"), names[t / 1000]);
  else if (bootChecks) { enterSelfTest(); return; }
  else if (t < 4000 + TRACK_LEDS * 250UL) snprintf_P(l2, sizeof l2, PSTR("LED %lu of %d"), (t - 4000) / 250 + 1, TRACK_LEDS);
  else { enterSettings(); return; }
  lcdShow(F("Light test"), l2);
}

void runSettings(unsigned long now) {
  const SetItem &it = SET_ITEMS[setIndex];
  int dir = takeButton(BTN_FASTER) - takeButton(BTN_SLOWER);
  if (editing) {   // the value changes live; FORWARD saves it to EEPROM, STOP puts it back
    int v = *it.v + dir * it.step;
    if (v >= it.lo && v <= it.hi) *it.v = v;
    if (takeButton(BTN_FORWARD)) { saveSettings(); editing = false; }
    if (takeButton(BTN_STOP)) { stopTracks(); cfg = savedCfg; editing = false; }
  } else {
    if (takeButton(BTN_STOP)) { cfg = savedCfg; enterAttract(); return; }   // back to the saved game
    if (takeButton(BTN_FORWARD)) {
      bootChecks = false;
      switch (setIndex) {
        case SI_CALIBRATE: enterCalibrate(); return;
        case SI_SELFTEST: enterSelfTest(); return;
        case SI_LIGHTS: setState(ST_LIGHTTEST); return;
        case SI_REHOME: reHome(); return;
        default: editing = it.v != nullptr;
      }
    }
    if (dir) setIndex = (setIndex + SI_COUNT + dir) % SI_COUNT;
  }
  const SetItem &cur = SET_ITEMS[setIndex];
  char l1[24], l2[24], num[8];
  snprintf_P(l1, sizeof l1, PSTR("%s"), cur.name);
  if (cur.v) {
    snprintf_P(num, sizeof num, PSTR("%d"), *cur.v);
    snprintf_P(l2, sizeof l2, PSTR("%s%s%s"), editing ? "> " : "  ", cur.names ? cur.names[*cur.v] : num, editing ? " <" : "");
  } else if (setIndex == SI_PLATES) {   // live: raw reading / pressed-below threshold
    if (now - plateShownMs < 200) return;
    plateShownMs = now;
    snprintf_P(l1, sizeof l1, PSTR("P1 %d/%d"), plateRaw(0), plates[0].threshold);
    snprintf_P(l2, sizeof l2, PSTR("P2 %d/%d"), plateRaw(1), plates[1].threshold);
  } else strcpy_P(l2, PSTR("FORWARD = start"));
  lcdShow(l1, l2);
}

// ---------------------------------------------------------------- menu, STOP
void runMenu() {
  int n = pickLevel ? 4 : NUM_TRACKS + 1;
  int dir = takeButton(BTN_FASTER) - takeButton(BTN_SLOWER);
  if (dir) { menuIndex = (menuIndex + n + dir) % n; showMenu(); }
  if (!takeButton(BTN_FORWARD)) return;
  if (pickLevel) { cfg.level = menuIndex; saveSettings(); enterAttract(); }
  else if (menuItem() == 2) enterSettings();
  else { cfg.mode = menuItem(); pickLevel = true; menuIndex = cfg.level; showMenu(); }
}

void onStop() {   // STOP: back to the menu (the admin panel and its tests go back to the panel)
  stopTracks();
  if ((state <= ST_CALIBRATE || state == ST_LIGHTTEST) && !bootChecks) {
    cfg = savedCfg;
    enterSettings();
  } else if (state <= ST_HOME || state == ST_LIGHTTEST) fault(0);   // STOP pressed while getting ready
  else if (state == ST_MENU && pickLevel) { cfg = savedCfg; enterMenu(); }
  else if (state != ST_MENU && state != ST_FAULT) enterMenu();
}

// ---------------------------------------------------------------- the USB console (Serial, 115200)
// The GIGA's keys, and m<track> <steps> + Enter. It only ever answers a key: with no host a reply returns at once, on an
// open port nobody reads it waits at most 3 ms.
const char *const STATE_NAMES[] = {"boot", "self-test", "calibrate", "home", "menu", "attract", "sleep", "game", "win",
                                   "return", "settings", "light test", "fault"};

void sayf(const char *fmt, ...) {
  char l[128];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(l, sizeof l, fmt, ap);
  va_end(ap);
  Serial.println(l);   // core 3.1.0: returns at once with no host, gives up after 3 ms on an open port nobody reads
}

void dump() {
  sayf("%s  %s - %s  track %ld steps", STATE_NAMES[state], MODE_SHORT[cfg.mode], LEVEL_NAMES[cfg.level], trk::trackLen[0]);
  for (int t = 0; t < NUM_TRACKS; t++) {
    const Track &k = tracks[t];
    sayf("T%d HOME %s END %s pos %ld/%ld homed %d mode %c", t + 1, k.home ? "hit" : "-", k.end ? "hit" : "-", k.pos, k.maxPos,
         trk::homed[t], k.mode);
  }
}

void handleSerial(unsigned long now) {   // one char a pass, before the STOP button is read
  static char ln[16];   // "m1 20000", up to Enter
  static int n = 0;
  static unsigned long lastCharMs = 0;
  if (n && now - lastCharMs >= 1000) n = 0;   // a stray m with no Enter is forgotten
  if (!Serial.available()) return;
  int c = Serial.read();
  bool idle = state == ST_MENU || state == ST_ATTRACT || state == ST_SLEEP || state == ST_SETTINGS;   // these come after homing
  if (n || c == 'm') {
    lastCharMs = now;
    if (c != '\r' && c != '\n') { if (n < (int)sizeof ln - 1) ln[n++] = c; return; }
    ln[n] = 0, n = 0;
    int t;
    long to;
    if (sscanf(ln, "m%d %ld", &t, &to) != 2 || t < 1 || t > NUM_TRACKS) sayf("usage: m<track> <steps>, e.g. m1 20000");
    else if (!idle || tracks[t - 1].running) sayf("m: only when idle and the carriage is still");
    else {
      trackMoveTo(t - 1, to, CRUISE_US[cfg.speed]);   // clamps to 0..maxPos; the Track refuses an unsafe move
      sayf(trk::mode[t - 1] == trk::MOVE ? "T%d moving" : "T%d not moving", t);
    }
    return;
  }
  switch (c) {
    case '1': case '2': { Plate &p = plates[c - '1']; p.stepConsumed = false; p.stepReady = true; p.pressStart = now; break; }
    case 'f': btns[BTN_FORWARD].event = true; break;
    case 'x': btns[BTN_STOP].event = true; break;   // the button's own path: onStop() or the admin panel, below
    case 'w': btns[BTN_SLOWER].event = true; break;
    case 'e': btns[BTN_FASTER].event = true; break;
    case 'a': if (idle) enterSettings(); else sayf("a: only when idle"); break;
    case 't': if (idle) { bootChecks = false; setState(ST_LIGHTTEST); } else sayf("t: only when idle"); break;
    case 'r': if (idle) reHome(); else sayf("r: only when idle"); break;
    case 'd': dump(); break;
    case 'h': sayf("1/2 plate  f FORWARD  x STOP  w/e SLOWER/FASTER  a admin  t light test  r re-home  m<track> <steps> move  d state"); break;
    case '\r': case '\n': case ' ': break;
    default: sayf("unknown '%c' - h for help", c);
  }
}

// ---------------------------------------------------------------- setup / loop
void gameSetup() {
  Serial.begin(115200);   // never while(!Serial): the cabinet runs without a laptop
  analogReadResolution(12);   // the plate numbers are 12-bit; the core's default is 10
  eeprom_buffer_fill();
  trk::begin();   // first: the drivers off, then their settings
  loadSettings();
  if (NUM_TRACKS == 1) cfg.mode = savedCfg.mode = MODE_SOLO;   // savedCfg too: a STOP that reverts an edit can't bring VS back
  buttonsBegin();
  lcdBegin();
  for (auto &s : strips) s.begin();
  lcdShow(F("VIP BEAR"), F("Carnival v2 ..."));
  setState(ST_BOOT);
}

void gameLoop() {
  unsigned long now = millis();
  readButtons(now);
  readPlates(now);
  handleSerial(now);
  if (state != ST_SETTINGS && takeButton(BTN_STOP)) onStop();
  switch (state) {
    case ST_BOOT: if (now - stateEnteredMs >= SPLASH_MS) setState(ST_LIGHTTEST); break;   // then self-test, plates, homing
    case ST_SELFTEST: runSelfTest(now); break;
    case ST_CALIBRATE: runCalibrate(now); break;
    case ST_HOME: runHome(now); break;
    case ST_MENU: runMenu(); break;
    case ST_ATTRACT: runAttract(now); break;
    case ST_SLEEP: runSleep(); break;
    case ST_GAME: runGame(now); break;
    case ST_WIN: runWin(now); break;
    case ST_RESET: runReset(); break;
    case ST_SETTINGS: runSettings(now); break;
    case ST_LIGHTTEST: runLightTest(now); break;
    case ST_FAULT: if (takeButton(BTN_FORWARD) && faultRetry()) reHome(); break;
  }
  // Staff: STOP + REVERSE held together 3 s in attract or the menu opens the admin panel.
  if ((state == ST_MENU || state == ST_ATTRACT) && btns[BTN_STOP].stable == LOW &&
      btns[BTN_REVERSE].stable == LOW && now - btns[BTN_STOP].lastChangeMs >= 3000 &&
      now - btns[BTN_REVERSE].lastChangeMs >= 3000) enterSettings();
  // Events nobody took this loop are dropped, so a stray press never fires in the next screen.
  for (int i = 0; i < 5; i++) btns[i].event = false;
  if (state != ST_GAME)
    for (int i = 0; i < 2; i++) plateEvent(i);
  // Holding STOP down means nothing moves, whatever the screen asked for (the move commands check it too).
  if (btns[BTN_STOP].stable == LOW) stopTracks();
  readTrack();   // where the GIGA ticked its tracks: a fast hit is seen below before any screen reacts to the stop
  // A switch hit at speed in play means the count was wrong (homing hits at speed on purpose).
  for (int t = 0; t < NUM_TRACKS; t++)
    if (tracks[t].fastHit && state >= ST_GAME && state <= ST_RESET) {
      tracks[t].fastHit = false;
      lostCount();
    }
  lcdTick(now);
  lightsTick(now);
  trk::saveTrack();
}
