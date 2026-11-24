// link_check.ino: bring-up helper, the same sketch on all three Unos.
// Only reads pins (pull-ups) and drives D1 (TX) while answering, so it is safe on every board
// and never fights another board's D0. One-char commands from USB at 9600:
//   '?'  report edges seen on D0 and D7, 'U' bytes received, limit-pin levels D5 D6 D11 D13
//   'P'  ping: send 'U' (0x55) on D1 for 300 ms
//   'Z'  zero the counters
// Pull-ups on D4/D10 hold the Track Uno's driver EN pins high (drivers off).

unsigned long d0Edges, d7Edges, rxU;
byte lastD;

void txOn() { UCSR0B |= _BV(TXEN0); }
void txOff() { Serial.flush(); UCSR0B &= ~_BV(TXEN0); }

void report() {
  txOn();
  Serial.print(F("D0=")); Serial.print(d0Edges);
  Serial.print(F(" D7=")); Serial.print(d7Edges);
  Serial.print(F(" U=")); Serial.print(rxU);
  Serial.print(F(" LIM="));
  const byte lim[] = {5, 6, 11, 13};
  for (byte p : lim) Serial.print(digitalRead(p));
  Serial.println();
  txOff();
}

void ping() {
  txOn();
  unsigned long t = millis();
  while (millis() - t < 300) Serial.write('U');
  txOff();
}

void setup() {
  Serial.begin(9600);
  txOff();
  const byte pullups[] = {4, 5, 6, 7, 10, 11, 12};
  for (byte p : pullups) pinMode(p, INPUT_PULLUP);
  lastD = PIND;
}

void loop() {
  byte d = PIND, changed = d ^ lastD;
  lastD = d;
  if (changed & _BV(0)) d0Edges++;
  if (changed & _BV(7)) d7Edges++;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 'U') rxU++;
    else if (c == '?') report();
    else if (c == 'P') ping();
    else if (c == 'Z') d0Edges = d7Edges = rxU = 0;
  }
}
