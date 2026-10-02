// Track 1 ping-pong (Arduino GIGA R1), homed version, with the LED strip following the carriage.
#include <Adafruit_NeoPixel.h>
#include <LiquidCrystal.h>
//   1. Home: creep toward switch 23 until it clicks, back off -> position 0.
//   2. Full-length ping-pong, switch to switch: the far end is wherever switch 25 clicks (learned on lap 1);
//      home end drives into switch 23 every lap and re-zeroes.
//   Speed ramps at both ends.
// Serial Monitor (any baud): x = stop (or set the far end while learning), g = home and start
// over, f = faster, s = slower. The switches stay live as a backup in every phase.

const int STEP_PIN = 53, DIR_PIN = 51;          // confirmed 2026-09-30
const int HOME_SWITCH = 23, FAR_SWITCH = 25;    // 23 trips reliably; 25 does not yet (2026-10-02)
// Wired NC (confirmed 2026-10-02): closed to GND at rest, OPEN (HIGH) when pressed. Fail-safe:
// a broken wire reads as pressed and the motor stops. If you rewire to NO, set this to LOW.
const int LIMIT_PRESSED = HIGH;
const int HOME_DIR = HIGH;                      // DIR HIGH drove into switch 23 on 2026-10-02
const int STOP_BUTTON = 41;                     // guessed; serial 'x' always works

const unsigned long CREEP_US = 1500;            // homing and learning speed
const unsigned long START_US = 1500;            // every pong leg starts here and ramps to runUs
unsigned long runUs = 125;                      // ~200 mm/s if the drive is ~40 steps/mm (GT2 20T, 1/8 step) - unmeasured; f / s change it
const unsigned long FASTEST_US = 100, SLOWEST_US = 3000;
const long RAMP_STEPS = 2000;                   // steps to ramp between START_US and runUs (long, for high speed)
const int BACKOFF_STEPS = 200;                  // step off switch 23 after touching it
const long END_MARGIN = 100;                    // turn this many steps short of each end
const unsigned long PAUSE_MS = 300;             // stop -> pause -> flip DIR (no hard reversals)
// LED strip: LEDs 0-28 span switch to switch; a rainbow comet follows the carriage.
const int LED_PIN = 13, LED_FIRST = 0, LED_LAST = 28, LED_BRIGHTNESS = 120;
const long FAR_SWITCH_GUESS = 33523;            // where switch 25 clicked on 2026-10-02; relearned every lap
const long MAX_STEPS = 200000;                  // any leg longer than this = a switch never clicked, stop

enum Phase { HOMING, LEARNING, PONG, STOPPED };
Phase phase = STOPPED;
long pos = 0;                                   // steps from home (0 = just off switch 23)
long length = 0;                                // where switch 25 clicked last lap, minus BACKOFF_STEPS
bool farKnown = false;                          // first lap creeps until switch 25 clicks
long farSwitchPos = FAR_SWITCH_GUESS;           // position where switch 25 clicks
// 16x2 LCD, 4-bit (wiring diagram rev E.3): RS 22, E 24, D4-D7 26/28/30/32, RW to GND.
// Writes are slow, so it only updates while the motor is paused (switch hits) or creeping.
LiquidCrystal lcd(22, 24, 26, 28, 30, 32);
void lcdLines(const char *a, const char *b) {
  char buf[17];
  snprintf(buf, sizeof buf, "%-16s", a); lcd.setCursor(0, 0); lcd.print(buf);
  snprintf(buf, sizeof buf, "%-16s", b); lcd.setCursor(0, 1); lcd.print(buf);
}
Adafruit_NeoPixel strip(LED_LAST + 1, LED_PIN, NEO_GRB + NEO_KHZ800);
int shownLed = -1;
int dirLevel = HOME_DIR;
long legStart = 0, legTarget = 0, legSteps = 0;
int laps = 0;

bool pressed(int pin) { return digitalRead(pin) == LOW; }                 // buttons: pressed = LOW
bool limitHit(int pin) { return digitalRead(pin) == LIMIT_PRESSED; }

// LED under the carriage. The strip runs the other way from the step count: LED 0 is at the
// start end (switch 25), LED 28 at switch 23 (bench, 2026-10-02). Flip LED_REVERSED if that changes.
const bool LED_REVERSED = true;
const int TRAIL = 3;                            // fading LEDs behind the carriage

int carriageLed() {
  long span = farSwitchPos + BACKOFF_STEPS;
  long at = pos + BACKOFF_STEPS;
  if (at < 0) at = 0;
  if (at > span) at = span;
  int led = (int)((at * (LED_LAST - LED_FIRST) + span / 2) / span);
  return LED_REVERSED ? LED_LAST - led : LED_FIRST + led;
}

// mode: 0 = running (rainbow comet), 1 = homing (blue), 2 = stopped (red)
int shownMode = -1;
void showCarriage(int mode) {
  int led = carriageLed();
  if (led == shownLed && mode == shownMode) return;     // only redraw on a change
  int back = (shownLed < 0 || led == shownLed) ? 0 : (led > shownLed ? -1 : 1);   // tail points back
  strip.clear();
  for (int k = TRAIL; k >= 0; k--) {
    int i = led + back * k;
    if (i < LED_FIRST || i > LED_LAST || (k > 0 && back == 0)) continue;
    uint8_t val = 255 >> (2 * k);               // 255, 63, 15, 3
    uint16_t hue = mode == 0 ? (uint16_t)((long)i * 65535 / (LED_LAST + 1)) : (mode == 1 ? 43690 : 0);
    strip.setPixelColor(i, strip.gamma32(strip.ColorHSV(hue, 255, val)));
  }
  strip.show();
  shownLed = led;
  shownMode = mode;
}

// Whole strip flashes white when a switch clicks (the motor is pausing anyway).
void flashStrip() {
  strip.fill(strip.Color(255, 255, 255), LED_FIRST, LED_LAST - LED_FIRST + 1);
  strip.show();
  delay(60);
  strip.clear();
  strip.show();
  shownLed = -1;                                // force a redraw
}

void setDir(int level) {
  if (level == dirLevel) return;
  delay(PAUSE_MS);
  dirLevel = level;
  digitalWrite(DIR_PIN, dirLevel);
  delay(50);
}

void stepOnce(unsigned long us) {
  digitalWrite(STEP_PIN, HIGH);
  delayMicroseconds(5);
  digitalWrite(STEP_PIN, LOW);
  delayMicroseconds(us);
  pos += (dirLevel == HOME_DIR) ? -1 : 1;
  legSteps++;
}

void stopWith(const char *why) {
  phase = STOPPED;
  showCarriage(2);                              // red = stopped
  lcdLines("STOPPED", why);
  Serial.print("STOPPED: ");
  Serial.println(why);
  Serial.print("Position "); Serial.print(pos); Serial.print(", length "); Serial.println(length);
  Serial.println("Type g to home and start over.");
}

void startHoming() {
  Serial.println("Homing toward switch 23...");
  lcdLines("TRACK 1 PONG", "homing...");
  if (limitHit(HOME_SWITCH) && limitHit(FAR_SWITCH)) { stopWith("both switches read pressed - check wiring"); return; }
  setDir(HOME_DIR);
  legSteps = 0;
  phase = HOMING;
}

void startPongLeg(long target) {
  legStart = pos;
  legTarget = target;
  legSteps = 0;
  setDir(target < pos ? HOME_DIR : !HOME_DIR);
}

// Ramp: slow near both ends of a leg, runUs in the middle.
unsigned long pongDelay() {
  long left = legTarget > pos ? legTarget - pos : pos - legTarget;
  long edge = legSteps < left ? legSteps : left;
  if (edge >= RAMP_STEPS || runUs >= START_US) return runUs;
  return START_US - (START_US - runUs) * edge / RAMP_STEPS;
}

void beginPong() {
  if (length < 3 * END_MARGIN) { stopWith("track too short - did a switch trip early?"); return; }
  Serial.print("Track length "); Serial.print(length); Serial.println(" steps. Ping-pong! (f = faster, s = slower, x = stop)");
  phase = PONG;
  laps = 0;
  startPongLeg(length);
}

void setFarEndHere(const char *by) {
  length = pos - END_MARGIN;
  Serial.print("Far end set by "); Serial.print(by); Serial.print(" at "); Serial.println(pos);
  beginPong();
}

void handleSerial() {
  if (!Serial.available()) return;
  char c = Serial.read();
  if (c == 'x') {
    if (phase == LEARNING) setFarEndHere("x");
    else stopWith("x typed");
  }
  if (c == 'g' && phase == STOPPED) startHoming();
  if (c == 'f') { runUs = runUs * 3 / 4; if (runUs < FASTEST_US) runUs = FASTEST_US; Serial.print("Speed: "); Serial.print(runUs); Serial.println(" us/step"); }
  if (c == 's') { runUs = runUs * 4 / 3; if (runUs > SLOWEST_US) runUs = SLOWEST_US; Serial.print("Speed: "); Serial.print(runUs); Serial.println(" us/step"); }
}

void setup() {
  Serial.begin(115200);
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);
  digitalWrite(DIR_PIN, dirLevel);
  pinMode(HOME_SWITCH, INPUT_PULLUP);
  pinMode(FAR_SWITCH, INPUT_PULLUP);
  pinMode(STOP_BUTTON, INPUT_PULLUP);
  lcd.begin(16, 2);
  lcdLines("TRACK 1 PONG", "starting...");
  strip.begin();
  strip.setBrightness(LED_BRIGHTNESS);
  for (int i = LED_FIRST; i <= LED_LAST; i++) {  // self-test: sweep 0 -> 28 in blue
    strip.clear(); strip.setPixelColor(i, strip.Color(0, 0, 80)); strip.show(); delay(30);
  }
  strip.clear(); strip.show();
  delay(2000);                                  // time to open the Serial Monitor
  Serial.println("TRACK 1 PING-PONG (homed)  x = stop/set far end, g = start over, f/s = speed");
  if (pressed(STOP_BUTTON)) { stopWith("STOP button reads held at boot"); return; }
  startHoming();
}

unsigned long lastStatusMs = 0;
long lastStatusPos = 0;
void loop() {
  handleSerial();
  if (phase == STOPPED) return;
  if (millis() - lastStatusMs >= 2000) {        // status every 2 s: position and speed
    Serial.print("pos "); Serial.print(pos); Serial.print("  "); Serial.print((pos - lastStatusPos) / 2);
    Serial.println(" steps/s");
    if (phase == HOMING || !farKnown) {         // motor is creeping: safe to spend time on the LCD
      char b[17];
      snprintf(b, sizeof b, "pos %ld", pos);
      lcdLines(phase == HOMING ? "homing..." : "finding sw25...", b);
    }
    lastStatusMs = millis();
    lastStatusPos = pos;
  }
  showCarriage(phase == PONG ? 0 : 1);          // rainbow comet running, blue homing
  if (pressed(STOP_BUTTON)) {
    if (phase == LEARNING) setFarEndHere("STOP button");
    else stopWith("STOP button");
    return;
  }

  if (phase == HOMING) {
    if (limitHit(HOME_SWITCH)) {
      Serial.print("Switch 23 hit after "); Serial.print(legSteps); Serial.println(" steps, backing off");
      setDir(!HOME_DIR);
      for (int i = 0; i < BACKOFF_STEPS; i++) stepOnce(CREEP_US);
      if (limitHit(HOME_SWITCH)) { stopWith("switch 23 still pressed after backing off"); return; }
      pos = 0;
      legSteps = 0;
      farKnown = false;
      length = MAX_STEPS;
      Serial.println("Home = 0. Creeping out to find switch 25...");
      phase = PONG;
      laps = 0;
      startPongLeg(length);
      return;
    }
    if (limitHit(FAR_SWITCH)) { stopWith("hit switch 25 while homing - flip HOME_DIR"); return; }
    if (legSteps > MAX_STEPS) { stopWith("switch 23 never clicked"); return; }
    stepOnce(CREEP_US);
    return;
  }

  if (phase == LEARNING) {
    if (limitHit(FAR_SWITCH)) { Serial.print("Switch 25 hit at "); Serial.println(pos); setFarEndHere("switch 25"); return; }
    if (limitHit(HOME_SWITCH)) { stopWith("hit switch 23 while learning - motor went the wrong way"); return; }
    if (legSteps > MAX_STEPS) { stopWith("far end never reached - type x next time to set it"); return; }
    stepOnce(CREEP_US);
    return;
  }

  // PONG: full length. Far end by count (switch 25 backup); home end = drive into switch 23 every
  // lap, back off and re-zero, so the count can never drift.
  bool towardHome = legTarget < legStart;
  if (towardHome && limitHit(HOME_SWITCH)) {
    long drift = pos + BACKOFF_STEPS;           // 0 = the count was exact
    flashStrip();
    setDir(!HOME_DIR);
    for (int i = 0; i < BACKOFF_STEPS; i++) stepOnce(CREEP_US);
    if (limitHit(HOME_SWITCH)) { stopWith("switch 23 still pressed after backing off"); return; }
    pos = 0;
    laps++;
    Serial.print("Lap "); Serial.print(laps); Serial.print("  speed "); Serial.print(runUs);
    Serial.print(" us/step  drift "); Serial.print(drift); Serial.println(" steps");
    { char a[17], b[17];
      snprintf(a, sizeof a, "Lap %d drift %ld", laps, drift);
      snprintf(b, sizeof b, "sw25 %ld %luus", farSwitchPos, runUs);
      lcdLines(a, b); }
    startPongLeg(length);
    return;
  }
  if (towardHome && pos <= legTarget) {         // past 0: creep on until switch 23 clicks
    if (pos < -(BACKOFF_STEPS + 600)) { stopWith("switch 23 not reached at the home end"); return; }
    stepOnce(START_US);
    return;
  }
  if (!towardHome && limitHit(FAR_SWITCH)) {    // the far end of every lap: switch 25 clicked, turn
    flashStrip();
    Serial.print("Switch 25 at "); Serial.print(pos);
    if (farKnown) { Serial.print("  (expected "); Serial.print(length + BACKOFF_STEPS); Serial.print(")"); }
    Serial.println();
    { char a[17], b[17];
      snprintf(a, sizeof a, "Lap %d  at sw25", laps + 1);
      snprintf(b, sizeof b, "sw25 %ld %luus", pos, runUs);
      lcdLines(a, b); }
    length = pos - BACKOFF_STEPS;               // next lap ramps down before it, then creeps in
    farSwitchPos = pos;
    farKnown = true;
    startPongLeg(0);
    return;
  }
  if (!towardHome && (!farKnown || pos >= legTarget)) {   // creep until switch 25 clicks
    if (legSteps > MAX_STEPS) { stopWith("switch 25 never clicked"); return; }
    stepOnce(START_US);
    return;
  }
  stepOnce(pongDelay());
}
