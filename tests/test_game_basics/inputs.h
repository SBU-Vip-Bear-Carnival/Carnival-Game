#pragma once
// Buttons, pressure plates and the 12 V monitor.

enum { BTN_FORWARD, BTN_STOP, BTN_SLOWER, BTN_FASTER, BTN_REVERSE };
const char *BTN_NAMES[5] = {"FORWARD", "STOP", "SLOWER", "FASTER", "REVERSE"};
struct Btn { int lastRaw, stable; unsigned long lastChangeMs; bool event; } btns[5];
bool g_watchInputs = false;   // serial 'i': print every button and limit change

void buttonsBegin() {
  for (int i = 0; i < 5; i++) {
    pinMode(BTN_PINS[i], INPUT_PULLUP);
    // A button held at boot reads LOW here, so it gives no event until released and pressed again.
    btns[i].lastRaw = btns[i].stable = digitalRead(BTN_PINS[i]);
    btns[i].lastChangeMs = 0;
    btns[i].event = false;
  }
}

void readButtons(unsigned long now) {
  for (int i = 0; i < 5; i++) {
    Btn &b = btns[i];
    int raw = digitalRead(BTN_PINS[i]);
    if (raw != b.lastRaw) { b.lastRaw = raw; b.lastChangeMs = now; }
    if (raw != b.stable && now - b.lastChangeMs >= BUTTON_DEBOUNCE_MS) {
      b.stable = raw;
      if (raw == LOW) b.event = true;
      if (g_watchInputs) {
        char line[64];
        snprintf(line, sizeof line, "BTN pin %d (job: %s) %s", BTN_PINS[i], BTN_NAMES[i],
                 raw == LOW ? "pressed" : "released");
        Serial.println(line);
      }
    }
  }
}

bool takeButton(int i) {
  bool e = btns[i].event;
  btns[i].event = false;
  return e;
}

void injectButton(int i) { btns[i].event = true; }

// Pressure plates: V1's MyPressureplate (feat/port-v1-classes) debounce, with a rolling idle baseline
// (test_plate_game's platePressed, bench 2026-10-02): the boot reading is only the starting idle.
struct Plate {
  int pin, idle, threshold;
  bool present;
  unsigned long debounceStart, pressStart, simUntilMs;
  bool rawPressed, debounced, stepReady, stepConsumed;
} plates[2];
unsigned long lastPlateMs = 0;

int plateRaw(int i) {
  long sum = 0;
  for (int n = 0; n < 4; n++) sum += analogRead(plates[i].pin);
  return (int)(sum / 4);
}

// Returns true if any plate looked wrong (the caller shows the warning longer).
bool platesBegin() {
  analogReadResolution(12);
  bool warned = false;
  for (int i = 0; i < 2; i++) {
    Plate &p = plates[i];
    p.pin = PLATE_PINS[i];
    long sum = 0;
    for (int n = 0; n < 16; n++) sum += analogRead(p.pin);
    p.idle = (int)(sum / 16);
    p.present = true;
    if (p.idle > PLATE_IDLE_MAX && p.idle <= PLATE_UNPLUGGED) p.idle = PLATE_IDLE_MAX;
    char line[80];
    if (p.idle > PLATE_UNPLUGGED) {
      p.present = false;
      p.threshold = PLATE_FALLBACK_THRESHOLD;
      snprintf(line, sizeof line, "WARNING: P%d unplugged? idle %d - using fallback %d", i + 1,
               p.idle, p.threshold);
      warned = true;
    } else if (p.idle < PLATE_FALLBACK_THRESHOLD) {
      p.threshold = PLATE_FALLBACK_THRESHOLD;
      snprintf(line, sizeof line, "WARNING: P%d pressed? idle %d - stand off plates at boot", i + 1,
               p.idle);
      warned = true;
    } else {
      p.threshold = (int)((long)p.idle * PLATE_PRESS_PERCENT / 100);
      snprintf(line, sizeof line, "Plate %d: idle %d -> threshold %d", i + 1, p.idle, p.threshold);
    }
    Serial.println(line);
    p.debounceStart = p.pressStart = p.simUntilMs = 0;
    p.rawPressed = p.debounced = p.stepReady = p.stepConsumed = false;
  }
  return warned;
}

void readPlates(unsigned long now) {
  if (now - lastPlateMs < PLATE_READ_MS) return;
  lastPlateMs = now;
  for (int i = 0; i < NUM_TRACKS; i++) {   // an unplugged plate reads > PLATE_SPIKE: skipped below
    Plate &p = plates[i];
    int r = plateRaw(i);
    if (r > PLATE_SPIKE && now >= p.simUntilMs) continue;   // loose-wire spike (or unplugged): ignore
    bool down = r < p.threshold;
    if (!down && !p.rawPressed && !p.debounced) {   // nobody on it: follow the drift slowly
      // Up fast, down 8x slower, so someone standing lightly does not become the new idle.
      p.idle += r > p.idle ? (r - p.idle) / 32 : (r - p.idle) / 256;
      if (p.idle > PLATE_IDLE_MAX) p.idle = PLATE_IDLE_MAX;
      p.threshold = (int)((long)p.idle * PLATE_PRESS_PERCENT / 100);
    } else if (p.debounced && p.stepConsumed && now - p.pressStart >= PLATE_REARM_MS &&
               now >= p.simUntilMs) {
      p.idle = r;   // held this long after it counted: this reading is the new idle (re-arm)
      p.threshold = (int)((long)r * PLATE_PRESS_PERCENT / 100);
      down = false;
    }
    bool raw = down || (now < p.simUntilMs);
    if (raw != p.rawPressed) { p.rawPressed = raw; p.debounceStart = now; }
    if (now - p.debounceStart >= PLATE_DEBOUNCE_MS) {
      bool prev = p.debounced;
      p.debounced = p.rawPressed;
      if (p.debounced && !prev) { p.pressStart = now; p.stepConsumed = p.stepReady = false; }
      if (!p.debounced && prev) { p.pressStart = 0; p.stepReady = p.stepConsumed = false; }
    }
    if (p.debounced && !p.stepConsumed && p.pressStart != 0) {
      if (now - p.pressStart >= PLATE_MIN_PRESS_MS) p.stepReady = true;
    }
  }
}

bool plateEvent(int i) {
  Plate &p = plates[i];
  if (p.stepReady && !p.stepConsumed) { p.stepConsumed = true; p.stepReady = false; return true; }
  return false;
}

bool platePressed(int i) { return plates[i].debounced; }

void simulatePress(int i, unsigned long now) {
  plates[i].simUntilMs = now + PLATE_MIN_PRESS_MS + PLATE_DEBOUNCE_MS + 100;
}

// 12 V monitor. -1 when SUPPLY_PIN is not built.
float readSupply() {
  if (SUPPLY_PIN < 0) return -1;
  long sum = 0;
  for (int i = 0; i < 16; i++) sum += analogRead(SUPPLY_PIN);
  return sum / 16.0 * 3.3 / 4095.0 * SUPPLY_DIVIDER;
}

// NULL when the supply is in range, else the safety sketch's diagnosis.
const char *supplyFaultText(float v) {
  if (v < 1.0) return "no 12 V seen. Brick off, fuse tripped, or the A2 divider is missing.";
  if (v < SUPPLY_LOW) return "too low. Brick too weak, or a bad connection.";
  if (v > SUPPLY_HIGH) return "too high. Wrong brick? Unplug it.";
  return NULL;
}
