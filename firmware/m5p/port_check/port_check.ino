// port_check.ino: the day-1 check of every Manta M5P port the game uses, before the game goes on the board (there are reports
// of dead M5P driver ports). The board's USB-C never reaches the MCU (it goes to the CH340 / CB1; the MCU's USB is only on the
// on-board hub, whose host is the CB1 socket), so with no CB1 it is flashed from the MCU-Card SD slot (see README) and the
// readings show on the LCD:  line 1 "MIN0101 BTN00000", line 2 "TH 4095 4095 M1". USB serial still prints the same, for a
// board that has a host. Then:
//   - sockets M1..M5 jog in turn, one at a time: EN low, 200 steps out and 200 back at 2 ms a step, then a rest. Put a motor
//     on a socket (driver in, UART jumper as the game will have it) and see whether it turns. No UART here: the driver runs
//     on its own settings, so it may buzz or run weak; that is fine, it only has to turn.
//   - every 200 ms one line: the socket jogging, MIN1-4 (0 = closed, 1 = open: pressed or a cut wire, as the game reads them),
//     TH0 / TH1 raw (12-bit: open reads ~4095, a plate to GND lower), and the 5 buttons (1 = pressed).
// Pins: Marlin's pins_BTT_MANTA_M5P_V1_0.h. EXP2-8 is the MCU reset: never use it.
const int STEP[5] = {PC8, PA10, PC6, PB12, PB0}, DIR[5] = {PC9, PA14, PC7, PB11, PB1}, EN[5] = {PA15, PA13, PA9, PA8, PC4};
const int MIN_PIN[4] = {PD3, PD2, PC3, PC2}, TH[2] = {PA1, PA2}, BTN[5] = {PB8, PC10, PB9, PB15, PC12};   // BTN: FORWARD STOP SLOWER FASTER REVERSE
#include <LiquidCrystal.h>
#include <SoftwareSerial.h>
SoftwareSerial uno(PD4, PD5);   // TX on EXP1-1 (unused by the game): into an Uno held in RESET, its D1, 38400, no LCD needed
LiquidCrystal lcd(PD6, PB3, PB5, PB4, PB7, PB6);   // RS, E, D4-D7 on EXP1, as carnival.ino

void setup() {
  Serial.begin(115200);
  uno.begin(38400);
  lcd.begin(16, 2);
  analogReadResolution(12);
  for (int i = 0; i < 5; i++) {
    pinMode(EN[i], OUTPUT); digitalWrite(EN[i], HIGH);   // drivers off
    pinMode(STEP[i], OUTPUT); pinMode(DIR[i], OUTPUT);
    pinMode(BTN[i], INPUT_PULLUP);
  }
  for (int p : MIN_PIN) pinMode(p, INPUT_PULLUP);
}

void loop() {
  static unsigned long n, lastTick, lastPrint;
  unsigned long now = millis();
  if (now - lastTick >= 2) {   // socket (n / 600) % 5: 200 steps out, 200 back, 200 ticks of rest
    lastTick = now;
    int s = n / 600 % 5, k = n++ % 600;
    for (int i = 0; i < 5; i++) digitalWrite(EN[i], !(i == s && k < 400));
    if (k < 400) {
      digitalWrite(DIR[s], k < 200);
      digitalWrite(STEP[s], HIGH); delayMicroseconds(2); digitalWrite(STEP[s], LOW);
    }
  }
  if (now - lastPrint >= 200) {
    lastPrint = now;
    char b[80];
    snprintf(b, sizeof b, "M%d  MIN %d%d%d%d  TH0 %4d TH1 %4d  BTN %d%d%d%d%d", (int)(n / 600 % 5) + 1, digitalRead(MIN_PIN[0]),
             digitalRead(MIN_PIN[1]), digitalRead(MIN_PIN[2]), digitalRead(MIN_PIN[3]), analogRead(TH[0]), analogRead(TH[1]),
             !digitalRead(BTN[0]), !digitalRead(BTN[1]), !digitalRead(BTN[2]), !digitalRead(BTN[3]), !digitalRead(BTN[4]));
    Serial.println(b);
    uno.println(b);
    snprintf(b, sizeof b, "MIN%d%d%d%d BTN%d%d%d%d%d", digitalRead(MIN_PIN[0]), digitalRead(MIN_PIN[1]), digitalRead(MIN_PIN[2]),
             digitalRead(MIN_PIN[3]), !digitalRead(BTN[0]), !digitalRead(BTN[1]), !digitalRead(BTN[2]), !digitalRead(BTN[3]),
             !digitalRead(BTN[4]));
    lcd.setCursor(0, 0); lcd.print(b);
    snprintf(b, sizeof b, "TH %4d %4d M%d", analogRead(TH[0]), analogRead(TH[1]), (int)(n / 600 % 5) + 1);
    lcd.setCursor(0, 1); lcd.print(b);
  }
}
