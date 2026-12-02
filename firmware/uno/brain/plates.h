#pragma once
// Pressure plates (the GIGA's hardware/plates.h, 10-bit): calibrated at boot (admin.h runCalibrate), then while nobody
// is on a plate the idle follows the reading (up by 1/32 of the gap, down by 1/256), capped at PLATE_IDLE_MAX. Pressed =
// below cfg.pressPercent of it (admin panel) or open (above PLATE_UNPLUGGED), debounced, held PLATE_MIN_PRESS_MS,
// lifted after PLATE_RELEASE_MS off. A counted press still held (not open) after PLATE_REARM_MS re-takes the idle.

const int PLATE_PIN[2] = PLATE_PINS;
struct Plate {
  int idle, threshold;
  unsigned long debounceStart, pressStart;
  bool rawPressed, debounced, stepReady, stepConsumed;
} plates[2];
unsigned long lastPlateMs = 0;

int plateRaw(int i) {
  long sum = 0;
  for (int n = 0; n < 4; n++) sum += analogRead(PLATE_PIN[i]);
  return (int)(sum / 4);
}

void setIdle(Plate &p, int idle) {
  p.idle = idle;
  p.threshold = (int)((long)idle * cfg.pressPercent / 100);
}

// Quietly re-take the idle (on every return to attract) when nobody is on the plate.
void plateRetake(int i) {
  Plate &p = plates[i];
  int r = plateRaw(i);
  if (!p.rawPressed && !p.debounced && r >= PLATE_FALLBACK_THRESHOLD && r <= PLATE_UNPLUGGED)
    setIdle(p, r > PLATE_IDLE_MAX ? PLATE_IDLE_MAX : r);
}

void readPlates(unsigned long now) {
  if (now - lastPlateMs < PLATE_READ_MS) return;
  lastPlateMs = now;
  for (int i = 0; i < 2; i++) {   // both plates (Solo: either plate steps)
    Plate &p = plates[i];
    int r = plateRaw(i);
    if (r > PLATE_UNPLUGGED && p.threshold == PLATE_FALLBACK_THRESHOLD) continue;   // unplugged at boot (E8)
    bool down = r < p.threshold || r > PLATE_UNPLUGGED;   // open is a foot too: the plates' joints open under a stomp
    if (!down && !p.rawPressed && !p.debounced) {   // nobody on it: follow the drift slowly
      int idle = p.idle + (r > p.idle ? (r - p.idle) / 32 : (r - p.idle) / 256);
      setIdle(p, idle > PLATE_IDLE_MAX ? PLATE_IDLE_MAX : idle);
    } else if (p.debounced && p.stepConsumed && now - p.pressStart >= PLATE_REARM_MS &&
               r <= PLATE_UNPLUGGED) {   // not while open: someone is standing on it
      setIdle(p, r);   // held this long after it counted: this reading is the new idle (re-arm)
      down = false;
    }
    if (down != p.rawPressed) { p.rawPressed = down; p.debounceStart = now; }
    if (now - p.debounceStart >= (p.rawPressed ? PLATE_DEBOUNCE_MS : PLATE_RELEASE_MS) && p.debounced != p.rawPressed) {
      p.debounced = p.rawPressed;
      p.pressStart = p.debounced ? p.debounceStart : 0;   // from the first touch: counted 100 ms after it (GIGA: 150)
      p.stepConsumed = p.stepReady = false;
    }
    if (p.debounced && p.rawPressed && !p.stepConsumed && now - p.pressStart >= PLATE_MIN_PRESS_MS) p.stepReady = true;
  }
}

bool plateEvent(int i) {
  Plate &p = plates[i];
  if (!p.stepReady || p.stepConsumed) return false;
  p.stepConsumed = true;
  p.stepReady = false;
  return true;
}
