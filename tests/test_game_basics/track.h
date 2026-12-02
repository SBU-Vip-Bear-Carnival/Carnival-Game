#pragma once
// One stepper track: hand-rolled micros() stepping, never blocks.
// Linear ramp from START_US to the cruise speed over RAMP_STEPS, both ends of a targeted move.
// ponytail: linear ramp in steps, not true constant acceleration; ceiling = AccelStepper 1.64
// (installed) if the carriage skips steps or rings at higher speeds.

struct Track {
  int stepPin, dirPin, enPin, homePin, endPin, homeDir;
  long pos, maxPos, target, legSteps;   // legSteps: steps done in this move, for the ramp
  bool hasTarget, running, towardHome, hitLimit, enOn;
  bool creep;     // creeping into a switch at START_US: the soft limits at 0 / maxPos are off
  bool fastHit;   // the last limit hit came faster than START_US (the count was wrong)
  int dirLevel;
  unsigned long stepUs, lastStepUs, lastStepMs, dirSetMs;
} tracks[2];
bool g_holdEn = false;   // true while a game or manual drive is active: keep the motor powered

// HIGH/LOW through a ternary so the mbed core gets a PinStatus, not an int. Negative pin = unwired.
void pinWrite(int pin, int level) {
  if (pin < 0) return;
  digitalWrite(pin, level ? HIGH : LOW);
}

bool pressed(int pin) { return digitalRead(pin) == LOW; }                 // buttons only
bool limitHit(int pin) { return digitalRead(pin) == LIMIT_PRESSED; }      // limit switches (NC)

void trackInit(int t, int step, int dir, int en, int home, int end, int homeDir) {
  Track &k = tracks[t];
  k.stepPin = step; k.dirPin = dir; k.enPin = en; k.homePin = home; k.endPin = end;
  k.homeDir = homeDir;
  k.pos = 0; k.maxPos = 0; k.target = 0; k.legSteps = 0;
  k.hasTarget = k.running = k.towardHome = k.hitLimit = k.enOn = k.creep = k.fastHit = false;
  k.stepUs = HOMING_STEP_US; k.lastStepUs = 0; k.lastStepMs = 0; k.dirSetMs = 0;
  if (en >= 0) { pinMode(en, OUTPUT); pinWrite(en, HIGH); }   // motor off at power-up
  pinMode(step, OUTPUT); pinWrite(step, LOW);
  pinMode(dir, OUTPUT);
  pinMode(home, INPUT_PULLUP);
  pinMode(end, INPUT_PULLUP);
  k.dirLevel = !homeDir;
  pinWrite(dir, k.dirLevel);
}

void trackMove(int t, bool towardHome, unsigned long stepUs, long target, bool hasTarget) {
  Track &k = tracks[t];
  int lvl = towardHome ? k.homeDir : !k.homeDir;
  // A new target in the direction already running (a press while moving) keeps the ramp going:
  // from the current speed, so a press during the slow-down does not jump back to cruise.
  if (!k.running || k.towardHome != towardHome) k.legSteps = 0;
  else if (k.hasTarget) {
    long left = k.target > k.pos ? k.target - k.pos : k.pos - k.target;
    if (left < k.legSteps) k.legSteps = left;
  }
  if (lvl != k.dirLevel) {
    pinWrite(k.dirPin, lvl);
    k.dirLevel = lvl;
    k.dirSetMs = millis();
  }
  pinWrite(k.enPin, LOW);
  k.enOn = true;
  k.towardHome = towardHome; k.stepUs = stepUs; k.target = target; k.hasTarget = hasTarget;
  k.hitLimit = k.creep = k.fastHit = false;
  k.running = true;
}

// Drive into a switch at START_US, past the soft limit (re-zero at home, the finish click at END).
void trackCreep(int t, bool towardHome) {
  trackMove(t, towardHome, START_US, 0, false);
  tracks[t].creep = true;
}

void trackMoveTo(int t, long target, unsigned long stepUs) {
  Track &k = tracks[t];
  if (k.maxPos > 0) {
    if (target < 0) target = 0;
    if (target > k.maxPos) target = k.maxPos;
  }
  if (target == k.pos) { k.running = false; return; }
  trackMove(t, target < k.pos, stepUs, target, true);
}

void trackStop(int t) { tracks[t].running = false; }

void trackDisable(int t) {
  tracks[t].running = false;
  pinWrite(tracks[t].enPin, HIGH);
  tracks[t].enOn = false;
}

// Wait before the next step: START_US at both ends of the move, stepUs (cruise) in the middle.
unsigned long rampUs(const Track &k) {
  if (k.stepUs >= START_US) return k.stepUs;
  long edge = k.legSteps;
  if (k.hasTarget) {
    long left = k.target > k.pos ? k.target - k.pos : k.pos - k.target;
    if (left < edge) edge = left;
  }
  if (edge >= RAMP_STEPS) return k.stepUs;
  return START_US - (START_US - k.stepUs) * edge / RAMP_STEPS;
}

// Change the cruise mid-move. Speeding up continues the ramp from the current interval.
void trackSetSpeed(int t, unsigned long stepUs) {
  Track &k = tracks[t];
  unsigned long cur = rampUs(k);
  if (k.running && stepUs < cur && stepUs < START_US)
    k.legSteps = (long)(START_US - cur) * RAMP_STEPS / (long)(START_US - stepUs);
  k.stepUs = stepUs;
}

void trackTick(int t) {
  Track &k = tracks[t];
  if (!k.running) {
    if (k.enOn && !g_holdEn && millis() - k.lastStepMs >= EN_IDLE_OFF_MS) {
      pinWrite(k.enPin, HIGH);
      k.enOn = false;
    }
    return;
  }
  // "<=" not "<": millis() is whole ms, so only a full 51 ms count guarantees 50 real ms.
  if (millis() - k.dirSetMs <= DIR_SETTLE_MS) return;
  if (limitHit(k.towardHome ? k.homePin : k.endPin)) {
    k.fastHit = rampUs(k) < START_US;
    k.running = false;
    k.hitLimit = true;
    if (k.maxPos > 0) k.pos = k.towardHome ? 0 : k.maxPos;
    return;
  }
  if (k.maxPos > 0 && !k.creep && ((k.towardHome && k.pos <= 0) || (!k.towardHome && k.pos >= k.maxPos))) {
    k.running = false;
    return;
  }
  if (k.hasTarget && k.pos == k.target) { k.running = false; return; }
  if (micros() - k.lastStepUs < rampUs(k)) return;
  pinWrite(k.stepPin, HIGH);
  delayMicroseconds(5);
  pinWrite(k.stepPin, LOW);
  k.pos += k.towardHome ? -1 : 1;
  k.legSteps++;
  k.lastStepUs = micros();
  k.lastStepMs = millis();
}
