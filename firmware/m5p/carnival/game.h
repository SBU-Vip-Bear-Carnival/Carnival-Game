#pragma once
// What the players see: homing, attract, sleep, the games, the win, the return home, faults. The GIGA's game/game.h;
// track.h does the moving and the homing (carnival.ino). Nothing here calls delay(), and enterGame() resets every
// per-game variable.

enum State { ST_BOOT, ST_SELFTEST, ST_CALIBRATE, ST_HOME, ST_MENU, ST_ATTRACT, ST_SLEEP, ST_GAME, ST_WIN, ST_RESET,
             ST_SETTINGS, ST_LIGHTTEST, ST_FAULT };   // lights.h draws a show for each
enum Mode { MODE_SOLO, MODE_VS };
enum GameSub { GS_RETURN, GS_IDLE, GS_FORWARD, GS_SLIDE, GS_FINISH };
const char *const MODE_NAMES[] = {"Solo", "VS (2 players)", "Settings"};   // the menu
const char *const MODE_SHORT[] = {"Solo", "VS"};

State state = ST_BOOT;
unsigned long stateEnteredMs = 0, lastPressMs = 0, goMs = 0, lastCountMs = 0;
int faultCode = 0, menuIndex = 0, playingCount = 1, winner = 0, finale = 0;
int lastPlate = -1;
bool pickLevel = false;
// Per track, reset by enterGame():
GameSub gs[2];
int presses[2], rezero[2];   // rezero, the return: 0 ramp to 0, 1 creep into HOME, 2 back off
long fwdTarget[2], subStep[2] = {1, 1};
unsigned long graceMs[2], pressMs[2];

void setState(State s) {
  state = s;
  stateEnteredMs = millis();
}

// E0 STOP while getting ready, E1 limit switches loose, E2 HOME still pressed after backing off, E3 the Track
// gave up homing or a move, E6 STOP held (E7 lost steps and E8 plate are not stops). Nothing moves.
// E0, E1 and E6 retry with FORWARD; the rest: fix it, then RESET. The strip holds E amber LEDs.
bool faultRetry() { return faultCode == 0 || faultCode == 1 || faultCode == 6; }

void fault(int code) {
  stopTracks();
  setState(ST_FAULT);
  faultCode = code;
  char l2[17];   // staff have no Serial: row 2 says what to do
  snprintf_P(l2, sizeof l2, code == 1 ? PSTR("E%d check switch") : code == 6 ? PSTR("E%d STOP stuck") : PSTR("E%d press RESET"), code);
  if (code) lcdShow(F("Ask a grown-up!"), l2);
  else lcdShow(F("Stopped."), F("FORWARD = go on"));
}

// The menu: Solo / VS (2 tracks only) / Settings, then a difficulty for Solo or VS.
int menuItem() { return NUM_TRACKS == 1 && menuIndex == 1 ? 2 : menuIndex; }

void showMenu() {
  char l1[24], l2[24];
  snprintf_P(l1, sizeof l1, pickLevel ? PSTR("%s: how hard?") : PSTR("Pick a game:"), MODE_SHORT[cfg.mode]);
  snprintf_P(l2, sizeof l2, PSTR("> %s"), pickLevel ? LEVEL_NAMES[menuIndex] : MODE_NAMES[menuItem()]);
  lcdShow(l1, l2);
}

void enterMenu() {
  stopTracks();
  pickLevel = false;
  menuIndex = cfg.mode;   // the cursor starts on the saved game
  setState(ST_MENU);
  showMenu();
}

void enterAttract() {
  stopTracks();
  for (int i = 0; i < 2; i++) plateRetake(i);
  setState(ST_ATTRACT);
}

// ---------------------------------------------------------------- homing: the Track homes both tracks
void reHome() {
  if (stopHeld()) { fault(6); return; }
  for (int t = 0; t < NUM_TRACKS; t++)
    if (tracks[t].home && tracks[t].end) { fault(1); return; }
  trackHome();
  lcdShow(F("Getting ready..."), trackLen ? F("finding start") : F("measuring track"));
  setState(ST_HOME);
}

void runHome(unsigned long now) {   // with no length stored, T1 also measures it (HOME -> END -> HOME)
  for (int t = 0; t < NUM_TRACKS; t++)
    if (tracks[t].mode == 'E') { fault(3); return; }
  if (tracks[0].running || tracks[1].running || !trackLen) return;
  enterAttract();   // the last game picked (kept in EEPROM), so nobody needs the buttons after a power cut
}

// ---------------------------------------------------------------- attract and sleep
void enterGame();
void runAttract(unsigned long now) {   // a plate press (either plate) or FORWARD starts the countdown
  if (plateEvent(0) + plateEvent(1) + takeButton(BTN_FORWARD)) { enterGame(); return; }
  if (takeButton(BTN_SLOWER) + takeButton(BTN_FASTER) + takeButton(BTN_REVERSE)) stateEnteredMs = now;
  char l2[24];
  snprintf_P(l2, sizeof l2, PSTR("  %s - %s"), MODE_SHORT[cfg.mode], LEVEL_NAMES[cfg.level]);
  lcdShow(now / 2000 % 2 ? F("  Let's play!") : F("  Step on me!"), l2);
  if (now - stateEnteredMs < SLEEP_MS) return;
  lcdSet(0, F("  Step on me!"));
  setState(ST_SLEEP);
}

void runSleep() {   // any plate or button wakes it; that press does not start a game
  int any = plateEvent(0) + plateEvent(1);
  for (int i = 0; i < 5; i++) any += takeButton(i);
  if (any) enterAttract();
}

// ---------------------------------------------------------------- game
void enterGame() {
  randomSeed(micros());   // a press time: the M5P has no floating pin to read
  playingCount = cfg.mode == MODE_VS ? 2 : 1;
  for (int t = 0; t < playingCount; t++) {
    subStep[t] = (tracks[t].maxPos + cfg.winPresses - 1) / cfg.winPresses;
    if (subStep[t] < 1) subStep[t] = 1;
    presses[t] = 0;
    fwdTarget[t] = 0;
    pressMs[t] = 0;
    gs[t] = GS_RETURN;
    trackMoveTo(t, 0, CRUISE_US[cfg.speed]);
  }
  lastPlate = -1;
  setState(ST_GAME);
  goMs = lastPressMs = stateEnteredMs + 2 * COUNT_STEP_MS;   // READY, SET, then GO
}

void startForward(int t, unsigned long now) {
  Track &k = tracks[t];
  presses[t]++;
  if (now - pressMs[t] >= 333) pressMs[t] = now;   // at most 3 pops a second (flash-safe), whatever the stepping rate
  lastPressMs = now;
  // Only a move still running forward keeps its target ahead; after a slide, count from here.
  long base = (gs[t] == GS_FORWARD && fwdTarget[t] > k.pos) ? fwdTarget[t] : k.pos;
  fwdTarget[t] = base + subStep[t];
  if (fwdTarget[t] > k.maxPos) fwdTarget[t] = k.maxPos;
  trackMoveTo(t, fwdTarget[t], CRUISE_US[cfg.speed]);
  gs[t] = GS_FORWARD;
}

// A plate press counts only if it began at or after GO (held through the countdown = no). Solo:
// either plate moves track 1, and the other plate within SOLO_PAIR_MS is the same press (both feet).
bool stepEvent(int t, unsigned long now) {
  for (int i = 0; i < 2; i++) {
    if ((playingCount == 2 && i != t) || !plateEvent(i) || plates[i].pressStart < goMs) continue;
    if (playingCount == 1 && lastPlate >= 0 && i != lastPlate && now - lastCountMs < SOLO_PAIR_MS) continue;
    lastPlate = i;
    lastCountMs = now;
    return true;
  }
  return false;
}

void win(int t) {
  winner = t + 1;
  finale = (finale + 1 + random(2)) % 3;   // never the same finale twice in a row
  stopTracks();
  setState(ST_WIN);
  char l1[24];
  snprintf_P(l1, sizeof l1, PSTR("PLAYER %d WINS!"), winner);
  if (playingCount == 2) lcdShow(l1, F("Great job both!"));
  else lcdShow(F("  YOU WIN!!!"), F("  Great job!"));
}

// Back to the start (after a win, or 30 s without a press), calmly, then attract again.
void startReturn() {
  for (int t = 0; t < playingCount; t++) { trackMoveTo(t, 0, CRUISE_US[cfg.speed]); rezero[t] = 0; }
  setState(ST_RESET);
  lcdShow(F("Getting ready..."), "");
}

// A switch where the count says it cannot be: the count is wrong, so home again (E7, no stop).
void lostCount() {
  lcdNotice(F("Oops! Fixing it"), F("E7: re-homing"), millis());
  reHome();
}

long stepsOf(int t) { return (tracks[t].pos + subStep[t] / 2) / subStep[t]; }

// The carriage in 10 cells, then the presses so far (counted at once, before it moves): "P1 ######.... 12"
void bar(char *row, const char *prefix, int t) {
  const Track &k = tracks[t];
  long done = k.maxPos > 0 ? (k.pos * 10 + k.maxPos / 2) / k.maxPos : 0;
  int n = snprintf(row, 8, "%s", prefix);
  for (int i = 0; i < 10; i++) row[n++] = i < done ? '\xFF' : '\x01';
  snprintf(row + n, 6, " %d", presses[t]);
}

void runGame(unsigned long now) {
  bool go = now >= goMs;
  if (go && now - lastPressMs >= GAME_IDLE_MS) { startReturn(); return; }   // no press for 30 s
  for (int t = 0; t < playingCount; t++) {
    Track &k = tracks[t];
    if (k.mode == 'E') { fault(3); return; }   // the Track gave up a move (T2: HOME never clicked)
    switch (gs[t]) {
      case GS_RETURN:
        if (go) lastPressMs = now;   // the idle 30 s start when the return ends (a console m move can make it ~34 s)
        if (!k.running) { gs[t] = GS_IDLE; graceMs[t] = now; }
        break;
      case GS_IDLE:   // the difficulty: after its grace the track slides back (never past 0)
        if (go && stepEvent(t, now)) startForward(t, now);
        else if (cfg.level && k.pos > 0 && now - graceMs[t] >= LEVEL_GRACE_MS[cfg.level]) {
          trackMoveTo(t, 0, LEVEL_SLIDE_US[cfg.level]);
          gs[t] = GS_SLIDE;
        }
        break;
      case GS_FORWARD:
        if (stepEvent(t, now)) startForward(t, now);
        else if (!k.running) {
          // At the end by count, or END clicked early (T2's length is never measured): creep on until END clicks.
          if (k.pos >= k.maxPos || k.end) { trackCreep(t, false); gs[t] = GS_FINISH; break; }
          gs[t] = GS_IDLE;
          graceMs[t] = now;
        }
        break;
      case GS_FINISH:
        if (k.hitLimit) { win(t); return; }
        if (k.legSteps() > k.maxPos) { lostCount(); return; }   // END never clicked
        if (!k.running) trackCreep(t, false);   // STOP held paused it
        break;
      case GS_SLIDE:
        if (stepEvent(t, now)) startForward(t, now);
        else if (!k.running) { gs[t] = GS_IDLE; graceMs[t] = now; }
        break;
    }
  }
  char r0[24], r1[24];   // rebuilt every pass; lcdTick writes only a row that changed
  if (!go) { lcdShow(now < goMs - COUNT_STEP_MS ? F("   Ready...") : F("   Set..."), ""); return; }
  if (playingCount == 2) { bar(r0, "P1 ", 0); bar(r1, "P2 ", 1); lcdShow(r0, r1); return; }
  bar(r1, "   ", 0);
  lcdShow(!presses[0] ? F("      GO!") : stepsOf(0) >= cfg.winPresses - 1 ? F(" Almost there!") : F("   Go go go!"), r1);
}

void runWin(unsigned long now) {
  if (now - stateEnteredMs >= FINALE_MS + 2 * BREATH_MS) startReturn();
}

// Ramp to 0 by count, creep into HOME at START_US (the Track re-zeroes there), back off to 0: every game
// re-zeroes, so lost steps never carry into the next one.
void runReset() {
  bool done = true;
  for (int t = 0; t < playingCount; t++) {
    Track &k = tracks[t];
    if (k.mode == 'E') { fault(3); return; }
    if (rezero[t] == 1 && k.running && k.legSteps() > k.maxPos) { lostCount(); return; }   // HOME never clicked
    if (k.running) { done = false; continue; }
    if (rezero[t] == 0) { trackCreep(t, true); rezero[t] = 1; done = false; }
    else if (rezero[t] == 1) {
      if (k.hitLimit) { trackMoveTo(t, 0, START_US); rezero[t] = 2; }
      else trackCreep(t, true);   // STOP held paused it
      done = false;
    } else if (k.home) { fault(2); return; }
  }
  if (done) enterAttract();
}
