#pragma once
// The game: boot self-test, five-state homing, menu, Mode 1/2/3, manual drive, button test, faults.
#include <stdarg.h>

enum State { ST_HOME_SEEK, ST_HOME_BACKOFF, ST_MEASURE_SEEK, ST_MEASURE_BACKOFF, ST_RETURN, ST_MENU,
             ST_GAME, ST_WIN, ST_RESET, ST_MANUAL, ST_BUTTONS, ST_FAULT };
enum Fault { F_NONE, F_LIMITS, F_HOME_DIR, F_HOME_TIMEOUT, F_HOME_HELD, F_END_STAYS, F_MEASURE_HOME,
             F_MEASURE_TIMEOUT, F_END_HELD, F_SHORT_TRACK, F_STOPPED, F_SUPPLY, F_STOP_HELD };
enum Mode { MODE_EASY, MODE_HARD, MODE_RACE };
enum GameSub { GS_RETURN, GS_IDLE, GS_FORWARD, GS_DRIFT, GS_FINISH };
enum MenuItem { MI_EASY, MI_HARD, MI_RACE, MI_MANUAL, MI_BUTTONS, MI_REHOME };

const char *STATE_NAMES[] = {"HOME_SEEK", "HOME_BACKOFF", "MEASURE_SEEK", "MEASURE_BACKOFF",
                             "RETURN", "MENU", "GAME", "WIN", "RESET", "MANUAL", "BUTTONS", "FAULT"};
const char *MENU_LABELS[] = {"1P Easy", "1P Hard", "2P Race", "Manual drive", "Buttons", "Re-home"};

State state = ST_HOME_SEEK;
Fault faultCode = F_NONE;
int faultTrack = 0;
unsigned long stateEnteredMs = 0;
int homingTrack = 0;
bool endWasPressed = false;
MenuItem menuItems[6];
int menuCount = 0, menuIndex = 0;
Mode mode = MODE_EASY;
GameSub gs[2];
int presses[2];
long fwdTarget[2];
unsigned long graceStartMs[2];
int winner = 0;
int speedLevel = 5;
bool g_streamPlates = false;
unsigned long lastStreamMs = 0;
// Not in the plan's list, needed to carry state between loops:
int playingCount = 1;               // tracks in the current game (2 for the race)
long subStep[2] = {1, 1};           // steps per press, per track
bool manualWasRunning = false;      // to notice manual drive stopping by itself
int manualPending = -1;             // manual REVERSE/FORWARD while moving the other way: 1 = toward home
int rezero[2];                      // after a win: 0 ramp to 0, 1 creep into HOME, 2 back off
char gameRow0[24];                  // last row-0 text, so it is only rebuilt when it changes
float supplyV = -1;                 // last 12 V reading, for the F_SUPPLY message
int lastLimit[4] = {HIGH, HIGH, HIGH, HIGH};   // 'i' watch: raw limit levels

void sayf(const char *fmt, ...) {
  char line[200];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(line, sizeof line, fmt, ap);
  va_end(ap);
  Serial.println(line);
}

void printBanner() {
  Serial.println("=== test_game_basics (GIGA) - h = help ===");
  sayf("Tracks: %d", NUM_TRACKS);
  sayf("T1: STEP %d DIR %d EN %d HOME %d END %d HOME_DIR %s", T1_STEP, T1_DIR, T1_EN, T1_HOME_PIN,
       T1_END_PIN, T1_HOME_DIR == LOW ? "LOW" : "HIGH");
  if (NUM_TRACKS == 2)
    sayf("T2: STEP %d DIR %d EN %d HOME %d END %d HOME_DIR %s", T2_STEP, T2_DIR, T2_EN,
         T2_HOME_PIN, T2_END_PIN, T2_HOME_DIR == LOW ? "LOW" : "HIGH");
  sayf("Buttons: FORWARD %d STOP %d SLOWER %d FASTER %d REVERSE %d", BTN_PINS[0], BTN_PINS[1],
       BTN_PINS[2], BTN_PINS[3], BTN_PINS[4]);
  sayf("LCD: RS %d E %d D4-D7 %d %d %d %d", LCD_RS, LCD_E, LCD_D4, LCD_D5, LCD_D6, LCD_D7);
  sayf("LEDs: pin %d, %d pixels, brightness %d", LED_PIN, LED_COUNT, LED_BRIGHTNESS);
  sayf("Plates: P1 A0, P2 A1, press below %d%% of idle", PLATE_PRESS_PERCENT);
  sayf("Supply: %s", SUPPLY_PIN < 0 ? "monitor off (SUPPLY_PIN = -1)" : "A2 divider");
  sayf("Audio: %s", AUDIO_ENABLED ? "on (Serial1 9600)" : "off (AUDIO_ENABLED = false)");
}

void printHelp() {
  Serial.println("h help  s supply  p plate stream  i watch inputs  c recalibrate plates (menu)");
  Serial.println("r re-home  1/2 fake plate press  d dump");
  Serial.println("w SLOWER  e FASTER  f FORWARD  v REVERSE  x STOP");
}

// ---------------------------------------------------------------- faults
void showFault() {
  int n = faultTrack + 1;
  const Track &k = tracks[faultTrack];
  char l1[24], l2[24], fix[320];
  switch (faultCode) {
    case F_LIMITS:
      snprintf(l1, sizeof l1, "FAULT: LIMITS"); snprintf(l2, sizeof l2, "both pressed");
      snprintf(fix, sizeof fix, "Both T%d limit switches read PRESSED. They are wired NC (pin LOW at "
               "rest), so a loose switch wire or a missing GND reads as pressed: check both switch "
               "wires and the shared ground ('i' to watch them).", n);
      break;
    case F_HOME_DIR:
      snprintf(l1, sizeof l1, "FAULT: HOME DIR"); snprintf(l2, sizeof l2, "flip T%d_HOME_DIR", n);
      snprintf(fix, sizeof fix, "Homing ran into the END switch (pin %d): the carriage moves the "
               "wrong way. In config.h flip T%d_HOME_DIR (LOW<->HIGH) and reflash. If END is wired "
               "where HOME should be, swap T%d_HOME_PIN/T%d_END_PIN instead.", k.endPin, n, n, n);
      break;
    case F_HOME_TIMEOUT:
      snprintf(l1, sizeof l1, "FAULT: NO HOME"); snprintf(l2, sizeof l2, "switch not hit");
      snprintf(fix, sizeof fix, "Home switch (pin %d) never pressed in %lu s. Motor not turning: "
               "check 12 V, EN, driver. Turning: is the carriage heading for the home switch? Does "
               "the switch click and reach pin %d ('i' to watch it)?", k.homePin,
               HOMING_TIMEOUT_MS / 1000, k.homePin);
      break;
    case F_HOME_HELD:
      snprintf(l1, sizeof l1, "FAULT: HOME HELD"); snprintf(l2, sizeof l2, "flip HOME_DIR?");
      snprintf(fix, sizeof fix, "Home switch still pressed after backing off %d steps: flip "
               "T%d_HOME_DIR (the carriage probably backed off INTO the home stop), or if the "
               "direction is right, raise BACKOFF_STEPS.", BACKOFF_STEPS, n);
      break;
    case F_END_STAYS:
      snprintf(l1, sizeof l1, "FAULT: END STAYS"); snprintf(l2, sizeof l2, "flip T%d_HOME_DIR", n);
      snprintf(fix, sizeof fix, "Started parked on END, moved %d steps \"toward home\" and END is "
               "still pressed: flip T%d_HOME_DIR, or END is stuck.", UNPARK_STEPS, n);
      break;
    case F_MEASURE_HOME:
      snprintf(l1, sizeof l1, "FAULT: MEASURE"); snprintf(l2, sizeof l2, "hit HOME again");
      snprintf(fix, sizeof fix, "Hit the HOME switch while driving to END: HOME and END pins are "
               "probably swapped - swap T%d_HOME_PIN and T%d_END_PIN.", n, n);
      break;
    case F_MEASURE_TIMEOUT:
      snprintf(l1, sizeof l1, "FAULT: NO END"); snprintf(l2, sizeof l2, "switch not hit");
      snprintf(fix, sizeof fix, "End switch (pin %d) never pressed in %lu s: check its wiring and "
               "that the carriage reaches it.", k.endPin, MEASURE_TIMEOUT_MS / 1000);
      break;
    case F_END_HELD:
      snprintf(l1, sizeof l1, "FAULT: END HELD"); snprintf(l2, sizeof l2, "raise BACKOFF");
      snprintf(fix, sizeof fix, "End switch still pressed after backing off %d steps: raise "
               "BACKOFF_STEPS.", BACKOFF_STEPS);
      break;
    case F_SHORT_TRACK:
      snprintf(l1, sizeof l1, "FAULT: SHORT TRK"); snprintf(l2, sizeof l2, "only %ld steps", k.pos);
      snprintf(fix, sizeof fix, "Track measured under %ld steps: a switch triggered early, or the "
               "switches are wired to the wrong pins.", MIN_TRACK_STEPS);
      break;
    case F_STOPPED:
      snprintf(l1, sizeof l1, "STOPPED by user"); snprintf(l2, sizeof l2, "FWD = re-home");
      snprintf(fix, sizeof fix, "STOP pressed during homing.");
      break;
    case F_SUPPLY: {
      int v10 = (int)(supplyV * 10 + 0.5);
      if (v10 < 0) v10 = 0;
      snprintf(l1, sizeof l1, "FAULT: 12V %d.%dV", v10 / 10, v10 % 10);
      const char *why = supplyFaultText(supplyV);
      if (!why) why = "out of range.";
      snprintf(l2, sizeof l2, "%s", supplyV < 1.0 ? "no 12V seen"
                                    : supplyV < SUPPLY_LOW ? "brick too weak?" : "wrong brick!");
      snprintf(fix, sizeof fix, "Supply %d.%d V: %s", v10 / 10, v10 % 10, why);
      break;
    }
    case F_STOP_HELD:
      snprintf(l1, sizeof l1, "FAULT: STOP HELD"); snprintf(l2, sizeof l2, "check STOP pin");
      snprintf(fix, sizeof fix, "STOP (pin %d) reads pressed at boot, so homing did not start. "
               "The button is stuck, wired to GND, or STOP is on a different pin: find it with "
               "'i' or menu > Buttons and reorder BTN_PINS. Type r once STOP reads released.",
               BTN_PINS[BTN_STOP]);
      break;
    default:
      snprintf(l1, sizeof l1, "FAULT"); snprintf(l2, sizeof l2, " "); fix[0] = 0;
  }
  lcdShow(l1, l2);
  sayf("FAULT T%d: %s / %s", n, l1, l2);
  Serial.println(fix);
  if (faultCode == F_STOPPED || faultCode == F_LIMITS)
    Serial.println("Press FORWARD or type r to home again.");
  else if (faultCode == F_STOP_HELD)
    Serial.println("Type r to home again once STOP is released.");
  else
    Serial.println("Fix config.h and reflash (or press RESET after fixing wiring). Not moving.");
}

void fault(Fault code, int t) {
  for (int i = 0; i < NUM_TRACKS; i++) trackDisable(i);
  g_holdEn = false;
  state = ST_FAULT;
  faultCode = code;
  faultTrack = t;
  ledSet(LED_SOLID, RED(), 0);
  showFault();
}

// ---------------------------------------------------------------- menu
void showMenu() {
  char l2[24];
  snprintf(l2, sizeof l2, "> %s", MENU_LABELS[menuItems[menuIndex]]);
  lcdShow("Ready. Pick game", l2);
}

void enterMenu() {
  for (int t = 0; t < NUM_TRACKS; t++) trackStop(t);
  g_holdEn = false;
  state = ST_MENU;
  stateEnteredMs = millis();
  showMenu();
  ledSet(LED_RAINBOW, 0, 0);
}

// ---------------------------------------------------------------- homing
void enterHomeSeek(int t);

void reHome() {
  for (int t = 0; t < NUM_TRACKS; t++) tracks[t].maxPos = 0;
  g_holdEn = false;
  homingTrack = 0;
  enterHomeSeek(0);
}

void enterHomeSeek(int t) {
  Track &k = tracks[t];
  if (limitHit(k.homePin) && limitHit(k.endPin)) { fault(F_LIMITS, t); return; }
  k.pos = 0;
  endWasPressed = limitHit(k.endPin);
  trackMove(t, true, HOMING_STEP_US, 0, false);
  char l1[24];
  snprintf(l1, sizeof l1, "Homing T%d", t + 1);
  lcdShow(l1, "seek home");
  state = ST_HOME_SEEK;
  stateEnteredMs = millis();
  sayf("T%d: seeking HOME (pin %d)", t + 1, k.homePin);
}

void enterHomeBackoff(int t) {
  tracks[t].pos = -BACKOFF_STEPS;
  trackMoveTo(t, 0, START_US);   // short: no ramp
  lcdSet(1, "back off");
  state = ST_HOME_BACKOFF;
  stateEnteredMs = millis();
}

void runHomeSeek(unsigned long now) {
  int t = homingTrack;
  Track &k = tracks[t];
  if (k.hitLimit) { enterHomeBackoff(t); return; }
  bool endNow = limitHit(k.endPin);
  if (endNow && !endWasPressed) { fault(F_HOME_DIR, t); return; }
  if (endWasPressed && endNow && -k.pos >= UNPARK_STEPS) { fault(F_END_STAYS, t); return; }
  endWasPressed = endNow;
  if (now - stateEnteredMs >= HOMING_TIMEOUT_MS) fault(F_HOME_TIMEOUT, t);
}

void enterMeasureSeek(int t) {
  trackMove(t, false, MEASURE_STEP_US, 0, false);
  state = ST_MEASURE_SEEK;
  stateEnteredMs = millis();
}

void runHomeBackoff(unsigned long now) {
  int t = homingTrack;
  Track &k = tracks[t];
  if (k.hitLimit) { fault(F_SHORT_TRACK, t); return; }
  if (!k.running) {
    if (limitHit(k.homePin)) fault(F_HOME_HELD, t);
    else enterMeasureSeek(t);
  }
}

void enterMeasureBackoff(int t) {
  trackMoveTo(t, tracks[t].pos - BACKOFF_STEPS, START_US);   // short: no ramp
  lcdSet(1, "back off");
  state = ST_MEASURE_BACKOFF;
  stateEnteredMs = millis();
}

void runMeasureSeek(unsigned long now) {
  int t = homingTrack;
  Track &k = tracks[t];
  if (k.hitLimit) { enterMeasureBackoff(t); return; }
  if (limitHit(k.homePin)) { fault(F_MEASURE_HOME, t); return; }
  if (now - stateEnteredMs >= MEASURE_TIMEOUT_MS) { fault(F_MEASURE_TIMEOUT, t); return; }
  lcdSet(1, "measuring...");   // no live count: the LCD may not write while the motor is fast
}

void enterReturn(int t) {
  trackMoveTo(t, 0, RETURN_STEP_US);
  lcdSet(1, "return home");
  state = ST_RETURN;
  stateEnteredMs = millis();
}

void runMeasureBackoff(unsigned long now) {
  int t = homingTrack;
  Track &k = tracks[t];
  if (k.running) return;
  if (limitHit(k.endPin)) { fault(F_END_HELD, t); return; }
  k.maxPos = k.pos;
  if (k.maxPos < MIN_TRACK_STEPS) { fault(F_SHORT_TRACK, t); return; }
  sayf("T%d: track = %ld steps (%d x %ld)", t + 1, k.maxPos, TRACK_SUBDIVISIONS,
       (k.maxPos + TRACK_SUBDIVISIONS - 1) / TRACK_SUBDIVISIONS);
  char l1[24];
  snprintf(l1, sizeof l1, "track %ld", k.maxPos);
  enterReturn(t);
  lcdSet(0, l1);
}

void runReturn(unsigned long now) {
  int t = homingTrack;
  if (tracks[t].running) return;
  if (t + 1 < NUM_TRACKS) {
    homingTrack = t + 1;
    enterHomeSeek(homingTrack);
    return;
  }
  enterMenu();
  Serial.println("READY");
}

// ---------------------------------------------------------------- game
const char *modeLabel() {
  return mode == MODE_EASY ? "1P Easy" : mode == MODE_HARD ? "1P Hard" : "2P Race";
}

void enterGame(Mode m) {
  mode = m;
  g_holdEn = true;
  playingCount = (m == MODE_RACE) ? 2 : 1;
  gameRow0[0] = 0;
  for (int t = 0; t < playingCount; t++) {
    subStep[t] = (tracks[t].maxPos + TRACK_SUBDIVISIONS - 1) / TRACK_SUBDIVISIONS;
    if (subStep[t] < 1) subStep[t] = 1;
    presses[t] = 0;
    fwdTarget[t] = 0;
    gs[t] = GS_RETURN;
    trackMoveTo(t, 0, RETURN_STEP_US);
    // Power the motor for the whole game, even if it is already home and did not move.
    pinWrite(tracks[t].enPin, LOW);
    tracks[t].enOn = true;
  }
  state = ST_GAME;
  stateEnteredMs = millis();
  lcdShow(modeLabel(), "Returning...");
  sayf("Game: %s", modeLabel());
}

void startForward(int t) {
  Track &k = tracks[t];
  presses[t]++;
  // Only a move still running forward keeps its target ahead; after drift, count from here.
  long base = (gs[t] == GS_FORWARD && fwdTarget[t] > k.pos) ? fwdTarget[t] : k.pos;
  fwdTarget[t] = base + subStep[t];
  if (fwdTarget[t] > k.maxPos) fwdTarget[t] = k.maxPos;
  trackMoveTo(t, fwdTarget[t], GAME_STEP_US);
  gs[t] = GS_FORWARD;
  lcdSet(1, "Moving...");
  sayf("P%d press %d -> target %ld", t + 1, presses[t], fwdTarget[t]);
}

void enterDrift(int t, unsigned long now) {
  if (tracks[t].pos <= 0) { graceStartMs[t] = now; return; }
  trackMove(t, true, DRIFT_STEP_US, 0, false);
  gs[t] = GS_DRIFT;
  lcdSet(1, "Drifting back!");
}

void win(int t) {
  winner = t + 1;
  for (int i = 0; i < NUM_TRACKS; i++) trackStop(i);
  state = ST_WIN;
  stateEnteredMs = millis();
  char l1[24];
  snprintf(l1, sizeof l1, "PLAYER %d WINS!", winner);
  lcdShow(l1, "Returning...");
  ledSet(LED_WIN, 0, 0);
  dfPlay(AUDIO_TRACK_WIN);
  sayf("PLAYER %d WINS", winner);
}

// The carriage LED of the leader, each track against its own length.
int leaderLed() {
  int at = 0;
  for (int t = 0; t < playingCount; t++) {
    int l = ledAt(tracks[t].pos, tracks[t].maxPos);
    if (l > at) at = l;
  }
  return at;
}

// A switch where the count says it cannot be: the count is wrong, so measure again.
void lostCount(int t, const char *why) {
  sayf("T%d: %s - re-homing", t + 1, why);
  reHome();
}

long stepsOf(int t) { return (tracks[t].pos + subStep[t] / 2) / subStep[t]; }

void runGame(unsigned long now) {
  const char *idleMsg = playingCount == 2 ? "Step on plates!" : "Step on plate!";
  bool soon = false, drifting = false;
  for (int t = 0; t < playingCount; t++) {
    Track &k = tracks[t];
    switch (gs[t]) {
      case GS_RETURN:
        if (!k.running) { gs[t] = GS_IDLE; graceStartMs[t] = now; lcdSet(1, idleMsg); }
        break;
      case GS_IDLE:
        if (plateEvent(t)) startForward(t);
        else if (mode == MODE_HARD) {
          if (now - graceStartMs[t] >= DRIFT_GRACE_PERIOD_MS) enterDrift(t, now);
          else if (now - graceStartMs[t] >= DRIFT_GRACE_PERIOD_MS / 2 && k.pos > 0) {
            lcdSet(1, "Drifting soon!");
            soon = true;
          }
        } else if (platePressed(t)) lcdSet(1, "Hold it...");
        break;
      case GS_FORWARD:
        if (plateEvent(t)) startForward(t);
        else if (!k.running) {
          // At the end by count: creep on until END clicks (the count alone is not a win).
          if (k.pos >= k.maxPos) { trackCreep(t, false); gs[t] = GS_FINISH; break; }
          gs[t] = GS_IDLE; graceStartMs[t] = now; lcdSet(1, idleMsg);
        }
        break;
      case GS_FINISH:
        if (k.hitLimit) { win(t); return; }
        if (k.legSteps > k.maxPos) { lostCount(t, "END never clicked"); return; }
        if (!k.running) trackCreep(t, false);   // STOP held paused it
        break;
      case GS_DRIFT:
        if (plateEvent(t)) startForward(t);
        else if (!k.running) { gs[t] = GS_IDLE; graceStartMs[t] = now; lcdSet(1, idleMsg); }
        else drifting = true;
        break;
    }
  }
  static long shown0 = -1, shown1 = -1;
  long s0 = stepsOf(0), s1 = playingCount == 2 ? stepsOf(1) : 0;
  if (gameRow0[0] == 0 || s0 != shown0 || s1 != shown1) {
    shown0 = s0; shown1 = s1;
    if (playingCount == 2)
      snprintf(gameRow0, sizeof gameRow0, "2P Race  %ld/%d %ld/%d", s0, TRACK_SUBDIVISIONS, s1,
               TRACK_SUBDIVISIONS);
    else
      snprintf(gameRow0, sizeof gameRow0, "%-8s %ld/%d", modeLabel(), s0, TRACK_SUBDIVISIONS);
    lcdSet(0, gameRow0);
  }
  ledSet(LED_DOT_WHITE, drifting ? ORANGE() : soon ? AMBER() : WHITE(), leaderLed());
}

void runWin(unsigned long now) {
  if (now - stateEnteredMs < WIN_SHOW_MS) return;
  for (int t = 0; t < playingCount; t++) { trackMoveTo(t, 0, RETURN_STEP_US); rezero[t] = 0; }
  state = ST_RESET;
  stateEnteredMs = now;
}

// Back to the start like the bench: ramp to 0 by count, creep into HOME at START_US, back off,
// pos = 0. Every game re-zeroes, so lost steps never carry into the next one.
void runReset(unsigned long now) {
  ledSet(LED_DOT_WHITE, WHITE(), leaderLed());
  bool done = true;
  for (int t = 0; t < playingCount; t++) {
    Track &k = tracks[t];
    if (rezero[t] == 1 && k.running && k.legSteps > k.maxPos) { lostCount(t, "HOME never clicked"); return; }
    if (k.running) { done = false; continue; }
    if (rezero[t] == 0) { trackCreep(t, true); rezero[t] = 1; done = false; }
    else if (rezero[t] == 1) {
      if (k.hitLimit) { k.pos = -BACKOFF_STEPS; trackMoveTo(t, 0, START_US); rezero[t] = 2; }
      else trackCreep(t, true);   // STOP held paused it
      done = false;
    } else if (limitHit(k.homePin)) { fault(F_HOME_HELD, t); return; }
  }
  if (done) enterMenu();
}

// ---------------------------------------------------------------- manual drive
unsigned long levelUs() { return (unsigned long)map(speedLevel, 1, 10, 5000, 500); }

void showSpeed() {
  char l2[17] = "Spd ";
  for (int i = 0; i < 10; i++) l2[4 + i] = i < speedLevel ? BLOCK : '-';
  l2[14] = 0;
  lcdSet(1, l2);
}

void printManualPos() {
  const Track &k = tracks[0];
  long pct = k.maxPos > 0 ? k.pos * 100 / k.maxPos : 0;
  sayf("T1 pos %ld/%ld (%ld%%)", k.pos, k.maxPos, pct);
}

void enterManual() {
  g_holdEn = true;
  speedLevel = 5;
  manualWasRunning = false;
  manualPending = -1;
  state = ST_MANUAL;
  stateEnteredMs = millis();
  lcdSet(0, "Manual: STOP");
  showSpeed();
  ledSet(LED_SOLID, PURPLE(), 0);
  Serial.println("Manual drive: FORWARD/REVERSE move, SLOWER/FASTER speed, STOP stops/exits");
}

void runManual(unsigned long now) {
  Track &k = tracks[0];
  int want = takeButton(BTN_FORWARD) ? 0 : -1;
  if (takeButton(BTN_REVERSE)) want = 1;
  if (want >= 0 && k.running && k.towardHome != (want == 1) && !k.hasTarget) {
    // Moving the other way: ramp down to START_US first (a target that many steps on), then flip.
    long stop = k.legSteps < RAMP_STEPS ? k.legSteps : RAMP_STEPS;
    k.target = k.pos + (k.towardHome ? -stop : stop);
    k.hasTarget = true;
    manualPending = want;
    want = -1;
  }
  if (want < 0 && manualPending >= 0 && !k.running) { want = manualPending; manualPending = -1; }
  if (want >= 0 && !(k.running && k.hasTarget)) {
    trackMove(0, want == 1, levelUs(), 0, false);
    lcdSet(0, want == 1 ? "Manual: REVERSE" : "Manual: FORWARD");
  }
  bool slower = takeButton(BTN_SLOWER), faster = takeButton(BTN_FASTER);
  if (slower && speedLevel > 1) speedLevel--;
  if (faster && speedLevel < 10) speedLevel++;
  if (slower || faster) {
    trackSetSpeed(0, levelUs());
    showSpeed();
    sayf("Speed %d (%lu us/step)", speedLevel, levelUs());
  }
  if (manualWasRunning && !k.running) {
    lcdSet(0, "Manual: STOP");
    if (k.hitLimit && k.towardHome) Serial.println("Hit HOME switch (count re-synced)");
    else if (k.towardHome) Serial.println("At HOME end");
    else Serial.println("At END");
    printManualPos();
  }
  manualWasRunning = k.running;
}

// ---------------------------------------------------------------- button test
void enterButtons() {
  state = ST_BUTTONS;
  stateEnteredMs = millis();
  lcdShow("Button test", "press one...");
  ledSet(LED_SOLID, CYAN(), 0);
  Serial.println("Button test: press each button; STOP exits");
}

void runButtons(unsigned long now) {
  for (int i = 0; i < 5; i++) {
    if (i == BTN_STOP || !takeButton(i)) continue;
    char l2[24];
    snprintf(l2, sizeof l2, "pin %d = %s", BTN_PINS[i], BTN_NAMES[i]);
    lcdSet(1, l2);
    Serial.println(l2);
  }
}

// ---------------------------------------------------------------- menu input
void runMenu(unsigned long now) {
  if (takeButton(BTN_SLOWER)) { menuIndex = (menuIndex + menuCount - 1) % menuCount; showMenu(); }
  if (takeButton(BTN_FASTER)) { menuIndex = (menuIndex + 1) % menuCount; showMenu(); }
  if (!takeButton(BTN_FORWARD)) return;
  switch (menuItems[menuIndex]) {
    case MI_EASY: enterGame(MODE_EASY); break;
    case MI_HARD: enterGame(MODE_HARD); break;
    case MI_RACE: enterGame(MODE_RACE); break;
    case MI_MANUAL: enterManual(); break;
    case MI_BUTTONS: enterButtons(); break;
    case MI_REHOME: reHome(); break;
  }
}

// Only a STOP or a both-limits fault may retry: every other fault would drive into a stop again.
void retryFromFault(bool fromSerial) {
  if (faultCode == F_STOPPED || faultCode == F_LIMITS) { reHome(); return; }
  if (faultCode == F_STOP_HELD && fromSerial) {
    if (pressed(BTN_PINS[BTN_STOP])) Serial.println("STOP still reads held. Not moving.");
    else reHome();
    return;
  }
  Serial.println("Fix config.h and reflash (or press RESET after fixing wiring). Not moving.");
}

void runFault(unsigned long now) {
  if (takeButton(BTN_FORWARD)) retryFromFault(false);
}

void onStop() {
  bool anyRunning = false;
  for (int t = 0; t < NUM_TRACKS; t++) {
    if (tracks[t].running) anyRunning = true;
    trackStop(t);
  }
  switch (state) {
    case ST_HOME_SEEK: case ST_HOME_BACKOFF: case ST_MEASURE_SEEK: case ST_MEASURE_BACKOFF:
    case ST_RETURN:
      fault(F_STOPPED, homingTrack);
      break;
    case ST_GAME: case ST_WIN: case ST_RESET: case ST_BUTTONS:
      Serial.println("Aborted");
      enterMenu();
      break;
    case ST_MANUAL:
      if (anyRunning) {
        lcdSet(0, "Manual: STOP");
        manualWasRunning = false;
        printManualPos();
      } else {
        enterMenu();
      }
      break;
    default:
      break;
  }
}

// ---------------------------------------------------------------- serial
void dump() {
  sayf("state %s  menu %s  fault %d (T%d)", STATE_NAMES[state], MENU_LABELS[menuItems[menuIndex]],
       (int)faultCode, faultTrack + 1);
  for (int t = 0; t < NUM_TRACKS; t++) {
    const Track &k = tracks[t];
    sayf("T%d pos %ld/%ld running %d EN %s", t + 1, k.pos, k.maxPos, (int)k.running,
         k.enPin < 0 ? "unwired" : (k.enOn ? "ON" : "off"));
    sayf("T%d HOME pin %d %s  END pin %d %s", t + 1, k.homePin, limitHit(k.homePin) ? "PRESSED" : "free",
         k.endPin, limitHit(k.endPin) ? "PRESSED" : "free");
  }
  for (int i = 0; i < 2; i++)
    sayf("P%d raw %d thr %d%s", i + 1, plateRaw(i), plates[i].threshold,
         plates[i].present ? "" : " (unplugged?)");
  if (SUPPLY_PIN < 0) Serial.println("supply: monitor off: SUPPLY_PIN = -1");
  else {
    int v10 = (int)(readSupply() * 10 + 0.5);
    sayf("supply %d.%d V", v10 / 10, v10 % 10);
  }
}

void handleSerial(unsigned long now) {
  if (!Serial.available()) return;
  int c = Serial.read();
  if (c == '\r' || c == '\n' || c < 0) return;
  switch (c) {
    case 'h': printHelp(); printBanner(); break;
    case 's':
      if (SUPPLY_PIN < 0) Serial.println("monitor off: SUPPLY_PIN = -1");
      else {
        float v = readSupply();
        int v10 = (int)(v * 10 + 0.5);
        const char *why = supplyFaultText(v);
        sayf("Supply %d.%d V %s", v10 / 10, v10 % 10, why ? why : "OK");
      }
      break;
    case 'p':
      g_streamPlates = !g_streamPlates;
      sayf("plate stream %s", g_streamPlates ? "on" : "off");
      break;
    case 'i':
      g_watchInputs = !g_watchInputs;
      for (int t = 0; t < NUM_TRACKS; t++) {
        lastLimit[t * 2] = digitalRead(t == 0 ? T1_HOME_PIN : T2_HOME_PIN);
        lastLimit[t * 2 + 1] = digitalRead(t == 0 ? T1_END_PIN : T2_END_PIN);
      }
      sayf("input watch %s", g_watchInputs ? "on" : "off");
      break;
    case 'c':
      if (state == ST_MENU) platesBegin();
      else Serial.println("c works in the menu only");
      break;
    case 'r':
      if (state == ST_MENU) reHome();
      else if (state == ST_FAULT) retryFromFault(true);
      else Serial.println("r works in the menu or a fault only");
      break;
    case '1': simulatePress(0, now); Serial.println("fake P1 press"); break;
    case '2': simulatePress(1, now); Serial.println("fake P2 press"); break;
    case 'd': dump(); break;
    case 'w': injectButton(BTN_SLOWER); break;
    case 'e': injectButton(BTN_FASTER); break;
    case 'f': injectButton(BTN_FORWARD); break;
    case 'v': injectButton(BTN_REVERSE); break;
    case 'x': injectButton(BTN_STOP); break;
    default: sayf("unknown '%c' - h for help", (char)c); break;
  }
}

void streamTick(unsigned long now) {
  if (g_streamPlates && now - lastStreamMs >= 200) {
    lastStreamMs = now;
    for (int i = 0; i < 2; i++) {
      int raw = plateRaw(i);
      const char *tag = raw > PLATE_UNPLUGGED ? " unplugged?" : raw < 100 ? " SHORTED?" : "";
      sayf("P%d %d thr %d%s%s", i + 1, raw, plates[i].threshold,
           raw < plates[i].threshold ? " PRESSED" : "", tag);
    }
  }
  if (g_watchInputs) {
    const int pins[4] = {T1_HOME_PIN, T1_END_PIN, T2_HOME_PIN, T2_END_PIN};
    for (int i = 0; i < NUM_TRACKS * 2; i++) {
      int v = digitalRead(pins[i]);
      if (v == lastLimit[i]) continue;
      lastLimit[i] = v;
      sayf("LIMIT T%d %s pin %d %s", i / 2 + 1, i % 2 ? "END" : "HOME", pins[i],
           v == LIMIT_PRESSED ? "pressed" : "released");
    }
  }
}

// ---------------------------------------------------------------- setup / loop
void gameSetup() {
  Serial.begin(SERIAL_BAUD);   // never while(!Serial): the cabinet runs without a laptop
  printBanner();
  trackInit(0, T1_STEP, T1_DIR, T1_EN, T1_HOME_PIN, T1_END_PIN, T1_HOME_DIR);
  if (NUM_TRACKS == 2) trackInit(1, T2_STEP, T2_DIR, T2_EN, T2_HOME_PIN, T2_END_PIN, T2_HOME_DIR);
  buttonsBegin();
  lcd.begin(16, 2);
  lcdNow("################", "################");
  delay(500);
  lcdNow("VIP BEAR  game", "starting...");
  strip.begin();
  strip.setBrightness(LED_BRIGHTNESS);
  ledSelfTest();
  if (AUDIO_ENABLED) {
    Serial1.begin(9600);
    dfVolume(AUDIO_VOLUME);
    dfPlay(AUDIO_TRACK_READY);
  }
  if (SUPPLY_PIN >= 0) {
    supplyV = readSupply();
    int v10 = (int)(supplyV * 10 + 0.5);
    char l2[24];
    snprintf(l2, sizeof l2, "%d.%dV %s", v10 / 10, v10 % 10, supplyFaultText(supplyV) ? "BAD" : "OK");
    lcdNow("12V check", l2);
    sayf("Supply: %d.%d V", v10 / 10, v10 % 10);
    delay(500);
    if (supplyFaultText(supplyV)) fault(F_SUPPLY, 0);
  }
  bool shown = false;
  for (int i = 0; i < 5; i++) {
    if (digitalRead(BTN_PINS[i]) != LOW) continue;
    sayf("WARNING: button pin %d (%s) reads held at boot - stuck or wired to GND?", BTN_PINS[i],
         BTN_NAMES[i]);
    if (!shown) {
      char l2[24];
      snprintf(l2, sizeof l2, "pin %d (%s)", BTN_PINS[i], BTN_NAMES[i]);
      lcdNow("Button held?", l2);
      delay(1000);
      shown = true;
    }
  }
  for (int t = 0; t < NUM_TRACKS; t++) {
    bool h = limitHit(tracks[t].homePin), e = limitHit(tracks[t].endPin);
    if (h && e) { if (state != ST_FAULT) fault(F_LIMITS, t); }
    else if (h || e) sayf("T%d %s switch pressed at boot - parked on it, fine", t + 1, h ? "HOME" : "END");
  }
  bool warned = platesBegin();
  char l2[24];
  snprintf(l2, sizeof l2, "%d %d", plates[0].idle, plates[1].idle);
  lcdNow(warned ? "Plates: check!" : "Plates ok", l2);
  delay(warned ? 1000 : 500);
  menuCount = 0;
  menuItems[menuCount++] = MI_EASY;
  menuItems[menuCount++] = MI_HARD;
  if (NUM_TRACKS == 2) menuItems[menuCount++] = MI_RACE;
  menuItems[menuCount++] = MI_MANUAL;
  menuItems[menuCount++] = MI_BUTTONS;
  menuItems[menuCount++] = MI_REHOME;
  menuIndex = 0;
  if (state != ST_FAULT && pressed(BTN_PINS[BTN_STOP])) fault(F_STOP_HELD, 0);
  if (state == ST_FAULT) showFault();   // the self-test screens above overwrote it
  else reHome();
}

void gameLoop() {
  unsigned long now = millis();
  readButtons(now);
  readPlates(now);
  handleSerial(now);
  if (takeButton(BTN_STOP)) onStop();
  switch (state) {
    case ST_HOME_SEEK: runHomeSeek(now); break;
    case ST_HOME_BACKOFF: runHomeBackoff(now); break;
    case ST_MEASURE_SEEK: runMeasureSeek(now); break;
    case ST_MEASURE_BACKOFF: runMeasureBackoff(now); break;
    case ST_RETURN: runReturn(now); break;
    case ST_MENU: runMenu(now); break;
    case ST_GAME: runGame(now); break;
    case ST_WIN: runWin(now); break;
    case ST_RESET: runReset(now); break;
    case ST_MANUAL: runManual(now); break;
    case ST_BUTTONS: runButtons(now); break;
    case ST_FAULT: runFault(now); break;
  }
  // Events nobody took this loop are dropped, so a stray press never fires in the next screen.
  for (int i = 0; i < 5; i++) btns[i].event = false;
  if (state != ST_GAME)
    for (int i = 0; i < 2; i++) plateEvent(i);
  // Holding STOP down means nothing moves, whatever the screen asked for.
  if (btns[BTN_STOP].stable == LOW)
    for (int t = 0; t < NUM_TRACKS; t++) trackStop(t);
  bool running = false, fast = false;
  for (int t = 0; t < NUM_TRACKS; t++) {
    trackTick(t);
    running = running || tracks[t].running;
    fast = fast || (tracks[t].running && rampUs(tracks[t]) < START_US);
  }
  // A switch hit at speed in play means the count was wrong (homing hits at speed on purpose).
  for (int t = 0; t < NUM_TRACKS; t++)
    if (tracks[t].fastHit && state >= ST_GAME && state <= ST_MANUAL) {
      tracks[t].fastHit = false;
      lostCount(t, "limit switch hit at speed");
    }
  if (state <= ST_RETURN)   // homing: blue dot (the measured span, or the bench length until measured)
    ledSet(LED_DOT, BLUE(), ledAt(tracks[homingTrack].pos, tracks[homingTrack].maxPos));
  ledTick(now, running);
  lcdTick(now, fast);
  streamTick(now);
}
