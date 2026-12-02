// track.ino: Track Uno (A1). Two TMC2209 drivers, two motors, four limit switches (NC: open = pressed).
// Commands on D0 at 9600 (from the Brain, or from USB on the bench), one per line. q: an optional sequence digit,
// echoed in the status, so the Brain knows a status line answers its last command.
//   TH[q]  home both tracks (no track length stored yet: T1 then measures it, HOME -> END -> HOME)
//   TM<t>[q] <steps> <us>  move track t (1|2) to <steps> from HOME at <us> per step (400 at the fastest), ramped from
//          START_US at both ends; a new target while moving the same way keeps the ramp going. Stops on any switch.
//   TS[q]  stop both   TF  TR  forward / reverse both at the TV speed (bench)
//   TV<1-9>  speed level for TF/TR (1 = 1500 us/step ... 9 = 400 us/step)
//   TD<1|2>  flip that track's learned HOME direction (use when its first move toward HOME went away from it)
// Status on D1 (Brain D7 and USB) on change, every 80 ms while a track moves (the strips follow it), else every 250 ms:
//   S<h1><e1><h2><e2><m1><m2><level><q> <pos1> <pos2> <length>   h/e '1' = switch open (pressed or wire cut)
//   m: F R moving · H homing · - stopped · X stopped on a limit · ! the same, hit faster than START_US · E homing failed
//   length: T1's HOME-to-END steps, 0 = not measured yet
// Homing seeks HOME at 1000 us/step. Hitting END first means the direction guess was wrong: it flips,
// saves the learned direction in EEPROM and keeps seeking. END again after the turn = fault (never drive
// into END). No HOME within the length + 200 steps (LEN_MAX before a length is known) = fault. Then it backs off HOME
// by 100 steps. A move past the length + 200 by count = fault too: END never clicked (a switch knocked off its mount).
// A limit hit during a move blocks that direction until the switch releases, and prints P<track> <steps from HOME>.
// Position counts steps from HOME (zeroed whenever HOME is pressed). The track length is learned once: with none in
// EEPROM, homing drives T1 HOME -> END -> HOME and keeps END's position (no END by LEN_MAX = a fault). A track without
// a working END (HAS_END) gets a soft END at length - SOFT_MARGIN, won't move forward until it has seen HOME and a
// length exists, and gives up (E) on a move 200 past HOME without its click: with a dead DIR line it drives into its
// far end, and that caps the grinding.
#include <SoftwareSerial.h>
#include <EEPROM.h>

#ifndef T2_ON
#define T2_ON 0   // 0: track 2 is never stepped or enabled (its DIR and END wires are dead, 2026-11-24); 1: both. As brain.ino.
#endif

const byte STEP_PIN[2] = {2, 8}, DIR_PIN[2] = {3, 9}, EN_PIN[2] = {4, 10};
const byte HOME_PIN[2] = {5, 11}, END_PIN[2] = {6, 13};   // T2 END moved off D12 (dead line in the box, 2026-11-24)
const unsigned int LEVEL_US[10] = {0, 1500, 1200, 1000, 850, 700, 600, 500, 450, 400};
const unsigned int START_US = 1500, RAMP_STEPS = 2000, SEEK_US = 1000;   // bench 2026-10-02: ramp up from 1500 us
const unsigned long BACKOFF_STEPS = 100;
const long LEN_MIN = 20000, LEN_MAX = 35000, SOFT_MARGIN = 500;   // the bench track is ~33,650 steps; LEN_MAX caps every seek
const bool HAS_END[2] = {true, false};   // T2's END wire is open somewhere in the box (2026-11-24): soft END
const int EE_LEN = 2;                    // EEPROM: 0-1 the learned HOME levels, 2-5 the track length

SoftwareSerial tmc[2] = {SoftwareSerial(A1, 7), SoftwareSerial(A1, A0)};   // TX only; A1 is a spare RX

enum Mode : byte { IDLE, MOVE, SEEK, BACKOFF, MEASURE };
Mode mode[2];
int dir[2], blocked[2];              // +1 away from HOME, -1 toward HOME
bool failed[2], flipped[2], fastHit[2];
byte homeLevel[2];                   // DIR pin level that moves toward HOME (learned, in EEPROM)
long pos[2], target[2], trackLen;    // pos: steps from HOME, valid once homed. trackLen 0 = not measured
bool homed[2];
unsigned long lastStep[2], steps[2], grace[2];   // grace: steps at the start of homing that END may stay pressed
unsigned int cruise[2];
byte level = 3;
unsigned long highSince[4];          // when each switch started reading open; 0 = closed
char line[20], lastSent[10], ack = '0';
byte len;
unsigned long lastStatus;

// TMC2209 UART write datagram: sync, address 0, register | 0x80, 32-bit value MSB first, CRC8.
void tmcWrite(SoftwareSerial &s, byte reg, unsigned long v) {
  byte d[8] = {0x05, 0, (byte)(reg | 0x80), (byte)(v >> 24), (byte)(v >> 16), (byte)(v >> 8), (byte)v, 0};
  for (byte i = 0; i < 7; i++)
    for (byte b = d[i], j = 0; j < 8; j++, b >>= 1)
      d[7] = ((d[7] >> 7) ^ (b & 1)) ? (d[7] << 1) ^ 0x07 : d[7] << 1;
  s.write(d, 8);
  delay(2);
}

// Sent before a move from rest, so a 12 V power cycle (drivers reset, Unos stay up on USB) is undone.
void configureDrivers() {
  for (byte t = 0; t < 2; t++) {
    tmcWrite(tmc[t], 0x00, 0x1C0);        // GCONF: pot ignored, PDN off, microsteps from MRES, stealthChop
    tmcWrite(tmc[t], 0x10, 0x00011309);   // IHOLD_IRUN: run 19 = 0.61 A rms (vsense, 0.11 ohm), hold 9
    tmcWrite(tmc[t], 0x6C, 0x15020053);   // CHOPCONF: reset value + vsense + MRES 8 microsteps (as on the bench)
  }
}

// Open for 5 ms counts as pressed: motor noise and contact chatter are shorter than that. Signed: highSince
// (millis() | 1) can be 1 ms ahead, and unsigned that read as pressed at once.
bool pressed(byte i) { return highSince[i] && (long)(millis() - highSince[i]) >= 5; }
bool homeHit(byte t) { return pressed(t * 2); }
bool endHit(byte t) { return HAS_END[t] ? pressed(t * 2 + 1) : homed[t] && trackLen && pos[t] >= trackLen - SOFT_MARGIN; }

void go(byte t, Mode m, int d) {
  mode[t] = m; dir[t] = d; steps[t] = 0; lastStep[t] = micros(); fastHit[t] = false;
  digitalWrite(DIR_PIN[t], d < 0 ? homeLevel[t] : !homeLevel[t]);
  digitalWrite(EN_PIN[t], LOW);
}

void stopTrack(byte t) {
  mode[t] = IDLE; dir[t] = 0;
  digitalWrite(EN_PIN[t], HIGH);   // off when stopped: cool motors, carriage moves by hand
}

// TM, TF, TR. The drivers are configured only while both tracks rest: the UART writes stall stepping.
void moveTo(byte t, long to, unsigned int us) {
  int d = to > pos[t] ? 1 : -1;
  bool onSwitch = homeHit(t) || endHit(t);
  if (!onSwitch) blocked[t] = 0;
  if (to == pos[t] || (t && !T2_ON) || (onSwitch && blocked[t] != -d)   // on a switch: only back away from it
      || (d > 0 && !HAS_END[t] && !(homed[t] && trackLen))) {     // nothing would stop it at the far end
    stopTrack(t);
    return;
  }
  if (mode[t] != MOVE || dir[t] != d) {
    if (mode[0] == IDLE && mode[1] == IDLE) configureDrivers();
    go(t, MOVE, d);
  } else if ((unsigned long)labs(target[t] - pos[t]) < steps[t]) steps[t] = labs(target[t] - pos[t]);   // slowing down: go on from this speed
  target[t] = to;
  cruise[t] = us < LEVEL_US[9] ? LEVEL_US[9] : us;
  failed[t] = false;
}

void homeAll() {
  configureDrivers();
  for (byte t = 0; t < 1 + T2_ON; t++) {
    failed[t] = flipped[t] = false; blocked[t] = 0;
    grace[t] = endHit(t) ? 6 * BACKOFF_STEPS : 0;   // parked on END: it must release within 600 steps
    if (homeHit(t)) go(t, BACKOFF, 1);
    else go(t, SEEK, -1);
  }
}

void fail(byte t) { stopTrack(t); failed[t] = true; }

// START_US at both ends of a move, the cruise in the middle (the GIGA's rampUs); homing ramps up only.
unsigned int stepUs(byte t) {
  unsigned int us = mode[t] == MOVE ? cruise[t] : mode[t] == BACKOFF ? START_US : SEEK_US;
  unsigned long edge = steps[t];
  if (mode[t] == MOVE && (unsigned long)labs(target[t] - pos[t]) < edge) edge = labs(target[t] - pos[t]);
  if (us >= START_US || edge >= RAMP_STEPS) return us;
  return START_US - (unsigned long)(START_US - us) * edge / RAMP_STEPS;
}

void runTrack(byte t, unsigned long now) {
  switch (mode[t]) {
    case IDLE: return;
    case MOVE:
      if (blocked[t] && !homeHit(t) && !endHit(t)) blocked[t] = 0;   // moved off the switch
      if ((homeHit(t) || endHit(t)) && blocked[t] != -dir[t]) {
        fastHit[t] = stepUs(t) < START_US;
        blocked[t] = dir[t]; stopTrack(t);
        Serial.print('P'); Serial.print(t + 1); Serial.print(' '); Serial.println(pos[t]);
        return;
      }
      if (pos[t] == target[t]) { stopTrack(t); return; }
      if (pos[t] > (trackLen ? trackLen + (HAS_END[t] ? 1500L : 2 * (long)BACKOFF_STEPS) : LEN_MAX)) { fail(t); return; }   // END never clicked (1500: slack for steps lost at speed)
      if ((homed[t] || !HAS_END[t]) && pos[t] < -2 * (long)BACKOFF_STEPS) { fail(t); return; }   // HOME never clicked: switch off or dead DIR
      break;
    case SEEK:
      if (homeHit(t)) { go(t, BACKOFF, 1); return; }
      if (endHit(t) && steps[t] >= grace[t]) {
        if (flipped[t]) { fail(t); return; }   // END from both directions: stop, never grind
        flipped[t] = true; grace[t] = 3 * BACKOFF_STEPS;
        homeLevel[t] ^= 1; EEPROM.update(t, homeLevel[t]);
        go(t, SEEK, -1);
        return;
      }
      if (steps[t] > (trackLen ? trackLen + 2 * BACKOFF_STEPS : (unsigned long)LEN_MAX)) { fail(t); return; }
      break;
    case BACKOFF:
      if (steps[t] >= BACKOFF_STEPS) {
        if (t == 0 && !trackLen) go(t, MEASURE, 1);
        else stopTrack(t);
        return;
      }
      break;
    case MEASURE:   // HOME -> END once, the only place the length is learned, then back to HOME
      if (endHit(t)) {
        if (pos[t] < LEN_MIN || pos[t] > LEN_MAX) { fail(t); return; }
        trackLen = pos[t];
        EEPROM.put(EE_LEN, trackLen);
        flipped[t] = true; grace[t] = 6 * BACKOFF_STEPS;
        go(t, SEEK, -1);
        return;
      }
      if (pos[t] > LEN_MAX) { fail(t); return; }
      break;
  }
  if (now - lastStep[t] >= stepUs(t)) {
    lastStep[t] = now; steps[t]++; pos[t] += dir[t];
    digitalWrite(STEP_PIN[t], HIGH); delayMicroseconds(2); digitalWrite(STEP_PIN[t], LOW);
  }
}

void handleLine() {
  if (line[0] != 'T') return;   // Lights commands, Brain debug lines and noise
  char c = line[1], *p = line + 2;
  bool tm = c == 'M' && (*p == '1' || *p == '2');
  if (tm) p++;
  if ((c == 'H' || c == 'S' || tm) && *p >= '0' && *p <= '9') ack = *p++;
  if (c == 'H') homeAll();
  else if (tm) { long to = strtol(p, &p, 10); moveTo(line[2] - '1', to, strtol(p, 0, 10)); }
  else if (c == 'F' || c == 'R') for (byte t = 0; t < 2; t++) moveTo(t, c == 'F' ? 100000L : -100000L, LEVEL_US[level]);
  else if (c == 'S') { stopTrack(0); stopTrack(1); }
  else if (c == 'V' && line[2] >= '1' && line[2] <= '9') level = line[2] - '0';
  else if (c == 'D' && (line[2] == '1' || line[2] == '2')) {
    byte t = line[2] - '1'; homeLevel[t] ^= 1; EEPROM.update(t, homeLevel[t]);
  }
}

void sendStatus() {
  char s[10] = "S";
  for (byte t = 0; t < 2; t++) { s[1 + 2 * t] = homeHit(t) ? '1' : '0'; s[2 + 2 * t] = endHit(t) ? '1' : '0'; }
  for (byte t = 0; t < 2; t++)
    s[5 + t] = mode[t] == MOVE ? (dir[t] > 0 ? 'F' : 'R') : mode[t] != IDLE ? 'H'
             : failed[t] ? 'E' : blocked[t] ? (fastHit[t] ? '!' : 'X') : '-';
  s[7] = '0' + level;
  s[8] = ack;
  if (strcmp(s, lastSent) || millis() - lastStatus >= (mode[0] || mode[1] ? 80UL : 250UL)) {
    char b[40], *p = b + 9;
    long v[3] = {pos[0], pos[1], trackLen};
    memcpy(b, s, 9);
    for (byte i = 0; i < 3; i++) { *p++ = ' '; ltoa(v[i], p, 10); p += strlen(p); }   // ltoa: faster than Serial.print(long)
    Serial.println(b);
    strcpy(lastSent, s); lastStatus = millis();
  }
}

void setup() {
  for (byte t = 0; t < 2; t++) {
    pinMode(EN_PIN[t], OUTPUT); digitalWrite(EN_PIN[t], HIGH);   // drivers off first
    pinMode(STEP_PIN[t], OUTPUT); pinMode(DIR_PIN[t], OUTPUT);
    pinMode(HOME_PIN[t], INPUT_PULLUP); pinMode(END_PIN[t], INPUT_PULLUP);
    homeLevel[t] = EEPROM.read(t) == HIGH ? HIGH : LOW;   // blank EEPROM (0xFF) = LOW
    tmc[t].begin(115200);
  }
  EEPROM.get(EE_LEN, trackLen);
  if (trackLen < LEN_MIN || trackLen > LEN_MAX) trackLen = 0;   // blank EEPROM reads -1
  Serial.begin(9600);
  pinMode(0, INPUT_PULLUP);   // keep RX idle-high if nothing drives it
  configureDrivers();
}

void loop() {
  const byte limPins[4] = {HOME_PIN[0], END_PIN[0], HOME_PIN[1], END_PIN[1]};
  for (byte i = 0; i < 4; i++)
    if (!digitalRead(limPins[i])) highSince[i] = 0;
    else if (!highSince[i]) highSince[i] = millis() | 1;

  unsigned long now = micros();
  for (byte t = 0; t < 2; t++) {
    if (homeHit(t)) { pos[t] = 0; homed[t] = true; }
    runTrack(t, now);
  }

  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') { line[len] = 0; if (len) handleLine(); len = 0; }
    else if (len < sizeof line - 1) line[len++] = c;
  }
  sendStatus();
}
