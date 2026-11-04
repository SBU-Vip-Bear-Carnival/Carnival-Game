// Status LED bench test (Arduino GIGA R1), schematic rev E.7 page 12.
// STATUS: GIGA D34 -> 470R -> red LED -> GND. Blinks slow (1 s on / 1 s off).
// FAULT:  GIGA D36 -> 470R -> red LED -> GND. Blinks fast (150 ms on / 150 ms off).
// HIGH = LED on. Both timers use millis(), so neither blocks the other.
// Both stepper drivers are held OFF (EN high = TMC2209 disabled). Nothing moves.

const int STATUS_PIN = 34;
const unsigned long STATUS_ON_MS  = 1000;
const unsigned long STATUS_OFF_MS = 1000;

const int FAULT_PIN = 36;
const unsigned long FAULT_ON_MS  = 150;
const unsigned long FAULT_OFF_MS = 150;

// Driver EN pins, all driven HIGH = off.
// 50 = EN1 in rev E.7. 33 = EN2. 32 = EN1 on the bench until it is moved to D50.
// Do NOT use D31 (dead on the bench GIGA: reads HIGH in every mode).
// Do NOT use D52 (reads stuck LOW, possibly wired to GND).
const int EN_PINS[3] = {50, 33, 32};

bool statusOn = false;
bool faultOn = false;
unsigned long statusChangedAt = 0;
unsigned long faultChangedAt = 0;
unsigned long lastReportAt = 0;

void setup() {
  Serial.begin(9600);

  pinMode(STATUS_PIN, OUTPUT);
  pinMode(FAULT_PIN, OUTPUT);
  digitalWrite(STATUS_PIN, LOW);
  digitalWrite(FAULT_PIN, LOW);

  for (int i = 0; i < 3; i++) {
    pinMode(EN_PINS[i], OUTPUT);
    digitalWrite(EN_PINS[i], HIGH);
  }

  statusChangedAt = millis();
  faultChangedAt = millis();
}

void loop() {
  unsigned long now = millis();

  // STATUS: slow blink
  unsigned long statusWait = statusOn ? STATUS_ON_MS : STATUS_OFF_MS;
  if (now - statusChangedAt >= statusWait) {
    statusOn = !statusOn;
    digitalWrite(STATUS_PIN, statusOn ? HIGH : LOW);
    statusChangedAt = now;
  }

  // FAULT: fast blink
  unsigned long faultWait = faultOn ? FAULT_ON_MS : FAULT_OFF_MS;
  if (now - faultChangedAt >= faultWait) {
    faultOn = !faultOn;
    digitalWrite(FAULT_PIN, faultOn ? HIGH : LOW);
    faultChangedAt = now;
  }

  // Report once a second
  if (now - lastReportAt >= 1000) {
    lastReportAt = now;
    Serial.println("status_leds: STATUS D34 slow, FAULT D36 fast, drivers off");
  }
}
