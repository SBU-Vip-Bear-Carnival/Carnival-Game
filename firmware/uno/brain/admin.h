#pragma once
// What staff use: the menu, the admin panel (settings and tests), the boot checks (self-test, plate calibration),
// and the setup()/loop() glue. The GIGA's game/admin.h, without its Serial console. Nothing here calls delay() either.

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

// One check per line, CHECK_MS each (a warning stays WARN_MS). No word from the Track Uno (first: the switch check reads
// its status), loose limits and a stuck STOP are faults; another stuck button is a warning and the boot goes on.
void runSelfTest(unsigned long now) {
  if (now - stateEnteredMs < testWaitMs) return;
  stateEnteredMs = now;
  testWaitMs = CHECK_MS;
  int k = testStep++;
  char l2[24];
  if (k == 0) {
    if (now - lastStatusMs >= LINK_MS) { fault(3); return; }
    strcpy_P(l2, PSTR("Track link OK"));
  } else if (k <= NUM_TRACKS) {
    if (tracks[k - 1].home && tracks[k - 1].end) { fault(1); return; }
    snprintf_P(l2, sizeof l2, PSTR("T%d switches OK"), k);
  } else if (k == NUM_TRACKS + 1) {
    if (stopHeld()) { fault(6); return; }
    strcpy_P(l2, PSTR("Buttons OK"));
    for (int i = 0; i < 5; i++)
      if (digitalRead(BTN_PIN[i]) == LOW) {
        snprintf_P(l2, sizeof l2, PSTR("Stuck %s %d"), BTN_NAMES[i], BTN_PIN[i]);
        testWaitMs = WARN_MS;
        testWarnings++;
      }
  } else if (k == NUM_TRACKS + 2) {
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

void runLightTest(unsigned long now) {   // lights.ino draws it; each step >= 1 s. At boot only the colours, then the self-test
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
    if (takeButton(BTN_STOP)) { cfg = savedCfg; editing = false; }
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

// ---------------------------------------------------------------- setup / loop
void gameSetup() {
  Serial.begin(9600);
  UCSR0B &= ~_BV(TXEN0);   // TX only while sending (send())
  trackLink.begin(9600);
  loadSettings();
  if (NUM_TRACKS == 1) cfg.mode = savedCfg.mode = MODE_SOLO;   // savedCfg too: a STOP that reverts an edit can't bring VS back
  buttonsBegin();
  lcdBegin();
  lcdShow(F("VIP BEAR"), F("Carnival v2 ..."));
  randomSeed(analogRead(A3) + micros());   // A3: not connected
  setState(ST_BOOT);
}

void gameLoop() {
  unsigned long now = millis();
  readButtons(now);
  readPlates(now);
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
  mirror();         // the Lights get what the screens made of the last status: a stop turned into the next move never shows
  readTrack(now);   // where the GIGA ticked its tracks: a fast hit is seen below before any screen reacts to the stop
  // A switch hit at speed in play means the count was wrong (homing hits at speed on purpose).
  for (int t = 0; t < NUM_TRACKS; t++)
    if (tracks[t].fastHit && state >= ST_GAME && state <= ST_RESET) {
      tracks[t].fastHit = false;
      lostCount();
    }
  lcdTick(now);
}
