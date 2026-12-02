// Plate game, track 1 (Arduino GIGA R1) - bench version, 2026-10-02.
//   Start = switch 25 (LED 0 end). Each press on the plate moves the carriage 1/5 of the track toward
//   switch 23. Clicking switch 23 = win: rainbow, then drive back to the start for the next player.
// Serial Monitor (any baud): 1 = fake plate press, p = plate reading, x = stop, g = home again,
//   f / s = faster / slower.
// Built from tests/test_track_pingpong (homing, ramp, LED comet), all proven on this bench.
#include <Adafruit_NeoPixel.h>

const int STEP_PIN = 53, DIR_PIN = 51;
const int FINISH_SWITCH = 23, START_SWITCH = 25;  // NC wiring: open (HIGH) = pressed
const int LIMIT_PRESSED = HIGH;
const int TO_FINISH = HIGH;                       // DIR HIGH drives toward switch 23
const int PLATE_PIN = A0;                         // 3V3 -> 10k -> A0 -> plate -> GND; press = reading drops
const int PLATE_PRESS_PERCENT = 88;               // pressed below 88% of the rolling idle baseline.
                                                  // Bench 2026-10-02: idle drifts 2500-3080, presses 2240-2900
const int PLATE_FALLBACK = 2000;                  // used if the boot reading looks wrong
const unsigned long PLATE_MIN_PRESS_MS = 250, PLATE_RELEASE_MS = 50;
const int PLATE_SPIKE = 3500;                     // ignore readings above this (bench idle never above 3080)
const int PLATE_IDLE_MAX = 3400;                  // the rolling idle never follows above this
const unsigned long PLATE_REARM_MS = 2000;        // a counted press held this long re-takes the idle
const int PRESSES_TO_WIN = 5;

// Positions in steps, 0 = 200 steps off switch 23 (same frame as the ping-pong sketch).
const long BACKOFF_STEPS = 200;
const long START_SWITCH_POS = 33549;              // where switch 25 clicked every lap on 2026-10-02
const long START_POS = START_SWITCH_POS - BACKOFF_STEPS;
const unsigned long CREEP_US = 1500, START_US = 1500, FASTEST_US = 100, SLOWEST_US = 3000;
unsigned long runUs = 125;                        // cruise; ran clean on the bench at ~7470 steps/s
const long RAMP_STEPS = 2000;
const long MAX_CREEP = 3000;                      // past the expected switch by this much = stop

const int LED_PIN = 13, LED_LAST = 28, LED_BRIGHTNESS = 120;
Adafruit_NeoPixel strip(LED_LAST + 1, LED_PIN, NEO_GRB + NEO_KHZ800);

enum Phase { HOMING, READY, MOVING, RETURNING, STOPPED };
Phase phase = STOPPED;
long pos = 0, legStart = 0, target = 0, legSteps = 0, homingSteps = 0;
int dirLevel = TO_FINISH;
int presses = 0;
int plateIdle = 0, plateThreshold = PLATE_FALLBACK;
bool plateDown = false, plateUsed = false;
unsigned long plateDownMs = 0, plateUpMs = 0, lastPlateMs = 0, lastStatusMs = 0;
int shownLed = -1, shownMode = -1;

bool limitHit(int pin) { return digitalRead(pin) == LIMIT_PRESSED; }

void setDir(int level) {
  if (level == dirLevel) return;
  delay(300);
  dirLevel = level;
  digitalWrite(DIR_PIN, dirLevel);
  delay(50);
}

void stepOnce(unsigned long us) {
  digitalWrite(STEP_PIN, HIGH);
  delayMicroseconds(5);
  digitalWrite(STEP_PIN, LOW);
  delayMicroseconds(us);
  pos += (dirLevel == TO_FINISH) ? -1 : 1;
  legSteps++;
}

// ---- LEDs: LED 0 at switch 25 (start), LED 28 at switch 23 (finish) ----
int carriageLed() {
  long span = START_SWITCH_POS + BACKOFF_STEPS, at = pos + BACKOFF_STEPS;
  if (at < 0) at = 0;
  if (at > span) at = span;
  return LED_LAST - (int)((at * LED_LAST + span / 2) / span);
}
uint32_t rainbow(int i, uint8_t val) { return strip.gamma32(strip.ColorHSV((uint16_t)((long)i * 65535 / (LED_LAST + 1)), 255, val)); }

// mode 0 = playing (dim white strip, bright white LED on the carriage), 1 = homing (blue dot),
// 2 = stopped (red dot), 3 = ready at the start (animated rainbow, drawn by readyRainbow)
void showLeds(int mode) {
  int led = carriageLed();
  if (led == shownLed && mode == shownMode) return;
  strip.clear();
  if (mode == 0) {
    strip.fill(strip.Color(18, 18, 18));
    strip.setPixelColor(led, strip.Color(255, 255, 255));
  } else {
    strip.setPixelColor(led, mode == 1 ? strip.Color(0, 0, 255) : strip.Color(255, 0, 0));
  }
  strip.show();
  shownLed = led;
  shownMode = mode;
}

unsigned long lastRainbowMs = 0;
void readyRainbow(unsigned long now) {            // motor is idle, so animating is free
  if (now - lastRainbowMs < 30) return;
  lastRainbowMs = now;
  uint16_t shift = (uint16_t)(now * 40);
  for (int i = 0; i <= LED_LAST; i++)
    strip.setPixelColor(i, strip.gamma32(strip.ColorHSV((uint16_t)(i * 65535L / (LED_LAST + 1)) + shift, 255, 255)));
  strip.show();
  shownMode = 3;
}

void celebrate() {                                // motor is stopped, so blocking is fine here
  for (int frame = 0; frame < 120; frame++) {
    for (int i = 0; i <= LED_LAST; i++)
      strip.setPixelColor(i, strip.gamma32(strip.ColorHSV((uint16_t)(i * 65535L / (LED_LAST + 1) + frame * 1200), 255, 255)));
    strip.show();
    delay(15);
  }
  for (int k = 0; k < 3; k++) {
    strip.fill(strip.Color(255, 255, 255)); strip.show(); delay(80);
    strip.clear(); strip.show(); delay(80);
  }
  shownLed = -1;
}

// ---- plate ----
int readPlate() {
  long sum = 0;
  for (int i = 0; i < 4; i++) sum += analogRead(PLATE_PIN);
  return sum / 4;
}

void calibratePlate() {
  long sum = 0;
  for (int i = 0; i < 16; i++) { sum += analogRead(PLATE_PIN); delay(5); }
  plateIdle = sum / 16;
  Serial.print("Plate idle reading "); Serial.print(plateIdle);
  if (plateIdle > 4000) { plateThreshold = PLATE_FALLBACK; Serial.println(" - unplugged? using fallback threshold"); }
  else if (plateIdle < PLATE_FALLBACK) { plateThreshold = PLATE_FALLBACK; Serial.println(" - someone on the plate at boot? using fallback threshold"); }
  else {
    if (plateIdle > PLATE_IDLE_MAX) plateIdle = PLATE_IDLE_MAX;
    plateThreshold = (long)plateIdle * PLATE_PRESS_PERCENT / 100; Serial.println();
  }
  Serial.print("Press counts below "); Serial.println(plateThreshold);
}

// True once per press: reading held below threshold for PLATE_MIN_PRESS_MS, then must release.
bool platePressed(unsigned long now) {
  if (now - lastPlateMs < 5) return false;        // read the plate every 5 ms, not every step
  lastPlateMs = now;
  int r = readPlate();
  if (r > PLATE_SPIKE) return false;              // spike = loose/flaky wire, ignore it
  bool down = r < plateThreshold;
  if (!down && !plateDown) {                      // Velostat idle drifts: follow it slowly while nobody is on it
    // up fast, down 8x slower, so someone standing lightly does not become the new idle
    plateIdle += r > plateIdle ? (r - plateIdle) / 32 : (r - plateIdle) / 256;
    if (plateIdle > PLATE_IDLE_MAX) plateIdle = PLATE_IDLE_MAX;
    plateThreshold = (long)plateIdle * PLATE_PRESS_PERCENT / 100;
  }
  if (down) {
    if (!plateDown) { plateDown = true; plateDownMs = now; }
    plateUpMs = now;
    if (!plateUsed && now - plateDownMs >= PLATE_MIN_PRESS_MS) { plateUsed = true; return true; }
    if (plateUsed && now - plateDownMs >= PLATE_REARM_MS) {   // idle settled lower after a press: re-arm
      plateIdle = r;
      plateThreshold = (long)r * PLATE_PRESS_PERCENT / 100;
    }
  } else if (plateDown && now - plateUpMs >= PLATE_RELEASE_MS) {
    plateDown = false;
    plateUsed = false;
  }
  return false;
}

// ---- motion ----
unsigned long rampDelay() {
  long left = target > pos ? target - pos : pos - target;
  long edge = legSteps < left ? legSteps : left;
  if (edge >= RAMP_STEPS || runUs >= START_US) return runUs;
  return START_US - (START_US - runUs) * edge / RAMP_STEPS;
}

void moveTo(long t) {
  legStart = pos;
  target = t;
  legSteps = 0;
  setDir(t < pos ? TO_FINISH : !TO_FINISH);
}

void stopWith(const char *why) {
  phase = STOPPED;
  showLeds(2);
  Serial.print("STOPPED: "); Serial.println(why);
  Serial.println("Type g to home again.");
}

void startHoming() {
  Serial.println("Homing to the start (switch 25)...");
  if (limitHit(START_SWITCH) && limitHit(FINISH_SWITCH)) { stopWith("both switches read pressed - check wiring/ground"); return; }
  setDir(!TO_FINISH);
  homingSteps = 0;
  phase = HOMING;
}

void ready() {
  presses = 0;
  phase = READY;
  Serial.println("READY - step on the plate!");
}

void onPress();

void handleSerial() {
  if (!Serial.available()) return;
  char c = Serial.read();
  if (c == 'x') stopWith("x typed");
  if (c == 'g' && phase == STOPPED) startHoming();
  if (c == 'p') { Serial.print("Plate "); Serial.print(readPlate()); Serial.print(" (idle "); Serial.print(plateIdle); Serial.print(", press below "); Serial.print(plateThreshold); Serial.println(")"); }
  if (c == '1' && (phase == READY || phase == MOVING)) onPress();
  if (c == 'f') { runUs = runUs * 3 / 4; if (runUs < FASTEST_US) runUs = FASTEST_US; Serial.print("Speed "); Serial.println(runUs); }
  if (c == 's') { runUs = runUs * 4 / 3; if (runUs > SLOWEST_US) runUs = SLOWEST_US; Serial.print("Speed "); Serial.println(runUs); }
}

void onPress() {
  presses++;
  long stepSize = START_POS / PRESSES_TO_WIN;
  long base = (phase == MOVING) ? target : pos;   // a press while moving adds another fifth
  long t = base - stepSize;
  if (t < 0 || presses >= PRESSES_TO_WIN) t = 0;
  Serial.print("Press "); Serial.print(presses); Serial.print(" -> moving to "); Serial.println(t);
  if (phase == MOVING && dirLevel == TO_FINISH) {  // extend the current move from its current speed
    long left = pos - target;
    if (left < legSteps) legSteps = left;          // a press while slowing down must not jump to cruise
    target = t;
    return;
  }
  moveTo(t);
  phase = MOVING;
}

void setup() {
  Serial.begin(115200);
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);
  digitalWrite(DIR_PIN, dirLevel);
  pinMode(FINISH_SWITCH, INPUT_PULLUP);
  pinMode(START_SWITCH, INPUT_PULLUP);
  analogReadResolution(12);
  strip.begin();
  strip.setBrightness(LED_BRIGHTNESS);
  for (int i = 0; i <= LED_LAST; i++) { strip.clear(); strip.setPixelColor(i, rainbow(i, 255)); strip.show(); delay(25); }
  strip.clear(); strip.show();
  delay(1500);
  Serial.println("PLATE GAME  1 = fake press, p = plate, x = stop, g = home, f/s = speed");
  calibratePlate();
  startHoming();
}

void loop() {
  unsigned long now = millis();
  handleSerial();
  if (phase == STOPPED) return;
  if (now - lastStatusMs >= 2000 && phase != MOVING && phase != RETURNING) {
    lastStatusMs = now;
    Serial.print("pos "); Serial.print(pos); Serial.print("  plate "); Serial.println(readPlate());
  }

  if (phase == HOMING) {
    showLeds(1);
    if (limitHit(START_SWITCH)) {
      Serial.print("Start switch hit after "); Serial.print(homingSteps); Serial.println(" steps");
      setDir(TO_FINISH);
      for (int i = 0; i < BACKOFF_STEPS; i++) stepOnce(CREEP_US);
      if (limitHit(START_SWITCH)) { stopWith("start switch still pressed after backing off"); return; }
      pos = START_POS;
      ready();
      return;
    }
    if (limitHit(FINISH_SWITCH)) { stopWith("hit switch 23 while homing to 25 - direction is wrong"); return; }
    if (++homingSteps > 200000) { stopWith("start switch never clicked"); return; }
    stepOnce(homingSteps < RAMP_STEPS ? CREEP_US - (CREEP_US - 400) * homingSteps / RAMP_STEPS : 400);   // ramp up to 400 us
    return;
  }

  if (phase == READY) {
    if (presses == 0) readyRainbow(now);          // at the start: rainbow = ready
    else showLeds(0);                             // mid-track between presses: white
    if (platePressed(now)) onPress();
    return;
  }

  if (phase == MOVING) {
    showLeds(0);
    if (platePressed(now)) onPress();
    if (limitHit(FINISH_SWITCH)) {               // clicked the finish: win
      Serial.println("WINNER!");
      celebrate();
      setDir(!TO_FINISH);
      for (int i = 0; i < BACKOFF_STEPS; i++) stepOnce(CREEP_US);
      pos = 0;
      Serial.println("Driving back to the start...");
      moveTo(START_POS);
      phase = RETURNING;
      return;
    }
    if (pos <= target) {
      if (target > 0) { Serial.print("At "); Serial.println(pos); phase = READY; return; }
      if (pos < -(BACKOFF_STEPS + MAX_CREEP)) { stopWith("switch 23 never clicked at the finish"); return; }
      stepOnce(START_US);                          // reached 0: creep into the finish switch
      return;
    }
    stepOnce(rampDelay());
    return;
  }

  if (phase == RETURNING) {
    showLeds(0);
    if (limitHit(START_SWITCH)) {                  // re-zero on the start switch every game
      Serial.print("Back at start, drift "); Serial.println(pos - START_SWITCH_POS);
      setDir(TO_FINISH);
      for (int i = 0; i < BACKOFF_STEPS; i++) stepOnce(CREEP_US);
      pos = START_POS;
      ready();
      return;
    }
    if (pos >= target) {
      if (pos > START_SWITCH_POS + MAX_CREEP) { stopWith("start switch never clicked on the way back"); return; }
      stepOnce(START_US);                          // creep the last bit into the start switch
      return;
    }
    stepOnce(rampDelay());
  }
}
