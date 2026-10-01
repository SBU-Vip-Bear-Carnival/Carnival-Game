// Safety bring-up test (Arduino GIGA R1). Open the Serial Monitor at 9600 and type a letter:
//   s = check the 12 V supply      p = watch the pressure plates
//   i = watch buttons + limits     1 / 2 = jog track 1 / track 2 (only if the supply is safe)
//   h = this menu
// Nothing moves unless you ask, and any key stops a watch.

// ------------------------------------------------
// 12 V monitor: +12V -> 100k -> A2 -> 10k -> GND
// Divides by 11, so even a wrong 24 V brick only puts 2.2 V on the pin (GIGA max 3.3 V).
// ------------------------------------------------
const int SUPPLY_PIN = A2;
const float SUPPLY_DIVIDER = 11.0;    // (100k + 10k) / 10k
const float SUPPLY_LOW  = 10.5;       // below this: brick too small or browning out
const float SUPPLY_HIGH = 14.0;       // above this: wrong brick

// ------------------------------------------------
// Pressure plates: +3V3 -> 10k -> pin -> plate -> GND. Pressed = reading drops.
// ------------------------------------------------
const int PLATE_PINS[2] = {A0, A1};
const int PLATE_THRESHOLD = 2000;     // 12-bit (0-4095). Placeholder: calibrate with 'p' on real plates.

// ------------------------------------------------
// Buttons and limit switches: pin -> switch -> GND, pressed = LOW
// ⚠ Limit pins 25/23 (track 1) are guessed and 29/27 (track 2) proposed, as on the wiring diagram.
// ------------------------------------------------
const int BUTTONS[5] = {43, 41, 39, 37, 35};
const char *BUTTON_NAMES[5] = {"FORWARD", "STOP", "SLOWER", "FASTER", "REVERSE"};
const int STOP_BUTTON = 41;
const int LIMITS[4] = {25, 23, 29, 27};
const char *LIMIT_NAMES[4] = {"T1 HOME", "T1 END", "T2 HOME", "T2 END"};

// ------------------------------------------------
// TMC2209 drivers. EN is LOW = motor powered.
// ⚠ EN pins 31/33 are proposed: today EN is tied to GND, so these do nothing until it is rewired.
// ------------------------------------------------
const int STEP_PINS[2] = {53, 49};
const int DIR_PINS[2]  = {51, 47};
const int EN_PINS[2]   = {31, 33};
const int JOG_STEPS = 400;
const unsigned long JOG_STEP_DELAY = 2000;   // us, slow on purpose

float readSupply() {
  long sum = 0;
  for (int i = 0; i < 16; i++) sum += analogRead(SUPPLY_PIN);
  return sum / 16.0 * 3.3 / 4095.0 * SUPPLY_DIVIDER;
}

bool supplySafe(bool say) {
  float v = readSupply();
  bool ok = v >= SUPPLY_LOW && v <= SUPPLY_HIGH;
  if (say) {
    Serial.print("Supply: "); Serial.print(v, 2); Serial.print(" V  ");
    if (v < 1.0)              Serial.println("FAIL - no 12 V seen. Brick off, fuse tripped, or the A2 divider is missing.");
    else if (v < SUPPLY_LOW)  Serial.println("FAIL - too low. Brick too weak, or a bad connection.");
    else if (v > SUPPLY_HIGH) Serial.println("FAIL - too high. Wrong brick? Unplug it.");
    else                      Serial.println("OK");
  }
  return ok;
}

bool keyPressed() {
  if (!Serial.available()) return false;
  while (Serial.available()) Serial.read();
  return true;
}

void watchPlates() {
  Serial.println("Plates (0-4095, lower = harder press). Any key to stop.");
  while (!keyPressed()) {
    for (int i = 0; i < 2; i++) {
      int r = analogRead(PLATE_PINS[i]);
      Serial.print("Plate "); Serial.print(i + 1); Serial.print(": "); Serial.print(r);
      if (r < 40)                   Serial.print(" SHORTED? ");
      else if (r > 4080)            Serial.print(" unplugged? ");
      else if (r < PLATE_THRESHOLD) Serial.print(" PRESSED   ");
      else                          Serial.print("           ");
    }
    Serial.println();
    delay(200);
  }
}

void watchInputs() {
  Serial.println("Press buttons and limit switches. Any key to stop.");
  int last[9];
  for (int i = 0; i < 9; i++) last[i] = HIGH;
  while (!keyPressed()) {
    for (int i = 0; i < 9; i++) {
      int pin = i < 5 ? BUTTONS[i] : LIMITS[i - 5];
      int now = digitalRead(pin);
      if (now != last[i]) {
        Serial.print(i < 5 ? BUTTON_NAMES[i] : LIMIT_NAMES[i - 5]);
        Serial.print(" (pin "); Serial.print(pin); Serial.println(now == LOW ? ") pressed" : ") released");
        last[i] = now;
      }
    }
    delay(20);
  }
}

void jog(int t) {
  Serial.print("Track "); Serial.print(t + 1); Serial.println(" jog:");
  if (!supplySafe(true)) { Serial.println("Refusing to move: fix the supply first."); return; }
  for (int i = 0; i < 4; i++) {
    if (digitalRead(LIMITS[i]) == LOW) {
      Serial.print("Refusing to move: "); Serial.print(LIMIT_NAMES[i]); Serial.println(" is already pressed.");
      return;
    }
  }
  digitalWrite(EN_PINS[t], LOW);
  digitalWrite(DIR_PINS[t], HIGH);
  delay(5);
  int done = 0;
  const char *why = "done";
  for (; done < JOG_STEPS; done++) {
    if (digitalRead(STOP_BUTTON) == LOW) { why = "STOP button"; break; }
    if (digitalRead(LIMITS[t * 2]) == LOW || digitalRead(LIMITS[t * 2 + 1]) == LOW) { why = "limit switch hit"; break; }
    if (done % 50 == 0 && !supplySafe(false)) { why = "supply sagged under load (brownout)"; break; }
    digitalWrite(STEP_PINS[t], HIGH); delayMicroseconds(5);
    digitalWrite(STEP_PINS[t], LOW);  delayMicroseconds(JOG_STEP_DELAY);
  }
  digitalWrite(EN_PINS[t], HIGH);   // power the motor down again so the driver stays cool
  Serial.print("Stopped after "); Serial.print(done); Serial.print(" steps: "); Serial.println(why);
  supplySafe(true);
}

void menu() {
  Serial.println();
  Serial.println("SAFETY BRING-UP  s=supply  p=plates  i=buttons+limits  1/2=jog track  h=menu");
}

void setup() {
  Serial.begin(9600);
  analogReadResolution(12);
  for (int i = 0; i < 5; i++) pinMode(BUTTONS[i], INPUT_PULLUP);
  for (int i = 0; i < 4; i++) pinMode(LIMITS[i], INPUT_PULLUP);
  for (int t = 0; t < 2; t++) {
    pinMode(EN_PINS[t], OUTPUT); digitalWrite(EN_PINS[t], HIGH);   // motors off at power-up
    pinMode(STEP_PINS[t], OUTPUT); digitalWrite(STEP_PINS[t], LOW);
    pinMode(DIR_PINS[t], OUTPUT);
  }
  delay(1500);
  menu();
  supplySafe(true);
}

void loop() {
  if (!Serial.available()) return;
  char c = Serial.read();
  delay(50);
  while (Serial.available()) Serial.read();   // drop the Serial Monitor's newline, or it ends a watch at once
  if (c == 's') supplySafe(true);
  else if (c == 'p') watchPlates();
  else if (c == 'i') watchInputs();
  else if (c == '1') jog(0);
  else if (c == '2') jog(1);
  else if (c == 'h') menu();
}
