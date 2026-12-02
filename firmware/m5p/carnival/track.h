#pragma once
// track.h: the Track Uno's code. Two TMC2209 drivers (M1, M2), two motors, four limit switches (NC: open = pressed). The game
// calls moveTo / homeAll / stopAll (the old TM, TH, TS lines) and reads state (status, pos, homeHit): no link, no sequence digits.
// The steps come from a timer ISR (isr(), every TICK_US), so the LCD and the plates cannot stall the carriage; only a strip's
// show() holds it off (~1 ms, lights.h writes at most one strip a loop pass while a track moves). The ISR is the Uno's loop():
// it reads the switches and runs runTrack. Calls from the game change state with interrupts off. Flash cannot be erased from
// the ISR, so it flags (eeDirty) and the main loop saves (saveTrack).
// moveTo(t, <steps>, <us>): move track t to <steps> from HOME at <us> per step (400 at the fastest), ramped from START_US at
// both ends; a new target while moving the same way keeps the ramp going. Stops on any switch.
// Homing seeks HOME at SEEK_US, then backs off at START_US: the zero is where HOME releases on that slow back-off (isr()
// zeroes pos while it is pressed), as repeatable as Marlin's slow second touch. Hitting END first means the direction guess was wrong: it flips,
// saves the learned direction and keeps seeking. END again after the turn = fault (never drive
// into END). No HOME within the length + 200 steps (LEN_MAX before a length is known) = fault. Then it backs off HOME
// by 100 steps. A move past the length + 200 by count = fault too: END never clicked (a switch knocked off its mount).
// A limit hit during a move blocks that direction until the switch releases.
// Position counts steps from HOME (zeroed whenever HOME is pressed). The track length is learned once an upload: with none saved,
// homing drives T1 HOME -> END -> HOME and keeps END's position (no END by LEN_MAX = a fault). A track without
// a working END (HAS_END) gets a soft END at length - SOFT_MARGIN, won't move forward until it has seen HOME and a
// length exists, and gives up (E) on a move 200 past HOME without its click: with a dead DIR line it drives into its
// far end, and that caps the grinding.
namespace trk {

const int STEP_PIN[2] = {PC8, PA10}, DIR_PIN[2] = {PC9, PA14}, EN_PIN[2] = {PA15, PA13};   // M1, M2
const int HOME_PIN[2] = {PD3, PC3}, END_PIN[2] = {PD2, PC2};   // MIN1 / MIN2, MIN3 / MIN4
const unsigned int MIN_US = 400, RAMP_STEPS = 2000, SEEK_US = 700;   // = the fast game cruise; goes up with spreadCycle/accel (Uno bench: steps lost at 400 stealthChop, none at 1000)
const unsigned long BACKOFF_STEPS = 100;
const long LEN_MIN = 20000, LEN_MAX = 35000;   // the bench track is ~33,650 steps; LEN_MAX caps every seek
const bool HAS_END[2] = {true, true};   // both ENDs work on the M5P (checked 2026-12-02); false: a soft END for that track, the field fallback
const unsigned long TICK_US = 50;   // a step goes out at the tick nearest its time (+-25 us). Est. 6-9 us an ISR: 12-18% of the CPU

// The TMC2209 UART, one write-only pin each (the MCU's CS pin for that socket), as Marlin on this board: 19200 baud.
SoftwareSerial tmc[2] = {SoftwareSerial(PD9, PD9), SoftwareSerial(PD8, PD8)};

enum Mode : byte { IDLE, MOVE, SEEK, BACKOFF, MEASURE };
Mode mode[2];
int dir[2], blocked[2];              // +1 away from HOME, -1 toward HOME
bool failed[2], flipped[2], fastHit[2];
byte homeLevel[2];                   // DIR pin level that moves toward HOME (learned, saved)
long pos[2], target[2], trackLen;    // pos: steps from HOME, valid once homed. trackLen 0 = not measured
bool homed[2];
unsigned long lastStep[2], steps[2], grace[2];   // grace: steps at the start of homing that END may stay pressed
unsigned int cruise[2];
unsigned long highSince[4];          // when each switch started reading open; 0 = closed
volatile bool eeDirty;               // homeLevel or trackLen changed: saveTrack() writes them

// TMC2209 UART write datagram: sync, address 0, register | 0x80, 32-bit value MSB first, CRC8.
void tmcWrite(SoftwareSerial &s, byte reg, unsigned long v) {
  byte d[8] = {0x05, 0, (byte)(reg | 0x80), (byte)(v >> 24), (byte)(v >> 16), (byte)(v >> 8), (byte)v, 0};
  for (byte i = 0; i < 7; i++)
    for (byte b = d[i], j = 0; j < 8; j++, b >>= 1)
      d[7] = ((d[7] >> 7) ^ (b & 1)) ? (d[7] << 1) ^ 0x07 : d[7] << 1;
  s.write(d, 8);
  delay(2);
}

// Sent before a move from rest, so a 12 V power cycle (drivers reset, the MCU stays up on USB) is undone. Needs interrupts
// on (the core sends from a timer interrupt). The drivers in use only: T2's stays silent with T2_ON 0.
void configureDrivers() {
  for (byte t = 0; t < 1 + T2_ON; t++) {
    tmcWrite(tmc[t], 0x00, 0x1C0);        // GCONF: pot ignored, PDN off, microsteps from MRES, stealthChop
    tmcWrite(tmc[t], 0x10, 0x00011309);   // IHOLD_IRUN: run 19 = 0.61 A rms (vsense, 0.11 ohm), hold 9
    tmcWrite(tmc[t], 0x6C, 0x15020053);   // CHOPCONF: reset value + vsense + MRES 8 microsteps (as on the bench)
  }
  tmc[0].end();   // the UART timer's interrupt (3x the baud rate) stops: no idle load while the tracks run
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

void move(byte t, long to, unsigned int us) {
  int d = to > pos[t] ? 1 : -1;
  bool onSwitch = homeHit(t) || endHit(t);
  if (!onSwitch) blocked[t] = 0;
  if (to == pos[t] || (t && !T2_ON) || (onSwitch && blocked[t] != -d)   // on a switch: only back away from it
      || (d > 0 && !HAS_END[t] && !(homed[t] && trackLen))) {     // nothing would stop it at the far end
    stopTrack(t);
    return;
  }
  if (mode[t] != MOVE || dir[t] != d) go(t, MOVE, d);
  else if ((unsigned long)labs(target[t] - pos[t]) < steps[t]) steps[t] = labs(target[t] - pos[t]);   // slowing down: go on from this speed
  target[t] = to;
  cruise[t] = us < MIN_US ? MIN_US : us;
  failed[t] = false;
}

// From the game. The drivers are configured only while both tracks rest, and outside the lock: the UART writes need the
// interrupts, and nothing is moving to stall.
void moveTo(byte t, long to, unsigned int us) {
  if (mode[0] == IDLE && mode[1] == IDLE && t < 1 + T2_ON && to != pos[t]) configureDrivers();
  noInterrupts();
  move(t, to, us);
  interrupts();
}

void homeAll() {
  configureDrivers();
  noInterrupts();
  for (byte t = 0; t < 1 + T2_ON; t++) {
    failed[t] = flipped[t] = false; blocked[t] = 0;
    grace[t] = endHit(t) ? 6 * BACKOFF_STEPS : 0;   // parked on END: it must release within 600 steps
    if (homeHit(t)) go(t, BACKOFF, 1);
    else go(t, SEEK, -1);
  }
  interrupts();
}

void stopAll() {
  noInterrupts();
  stopTrack(0);
  stopTrack(1);
  interrupts();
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
        fastHit[t] = stepUs(t) < START_US && !(t && endHit(t));   // T2's length is not measured: its END at speed is the end, not a lost count
        blocked[t] = dir[t]; stopTrack(t);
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
        homeLevel[t] ^= 1; eeDirty = true;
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
        trackLen = pos[t]; eeDirty = true;
        flipped[t] = true; grace[t] = 6 * BACKOFF_STEPS;
        go(t, SEEK, -1);
        return;
      }
      if (pos[t] > LEN_MAX) { fail(t); return; }
      break;
  }
  if (now - lastStep[t] + TICK_US / 2 >= stepUs(t)) {
    lastStep[t] = now; steps[t]++; pos[t] += dir[t];
    digitalWrite(STEP_PIN[t], HIGH); delayMicroseconds(2); digitalWrite(STEP_PIN[t], LOW);
  }
}

// Every TICK_US: the Uno's loop().
void isr() {
  static unsigned long lastMs;
  unsigned long ms = millis();
  if (ms != lastMs) {   // the switches, once a millisecond
    lastMs = ms;
    const int limPins[4] = {HOME_PIN[0], END_PIN[0], HOME_PIN[1], END_PIN[1]};
    for (byte i = 0; i < 4; i++)
      if (!digitalRead(limPins[i])) highSince[i] = 0;
      else if (!highSince[i]) highSince[i] = ms | 1;
  }
  unsigned long now = micros();
  for (byte t = 0; t < 2; t++) {
    if (homeHit(t)) { pos[t] = 0; homed[t] = true; }
    runTrack(t, now);
  }
}

char status(byte t) {   // F R moving · H homing · - stopped · X stopped on a limit · ! the same, hit faster than START_US · E homing failed
  return mode[t] == MOVE ? (dir[t] > 0 ? 'F' : 'R') : mode[t] != IDLE ? 'H' : failed[t] ? 'E' : blocked[t] ? (fastHit[t] ? '!' : 'X') : '-';
}

void saveTrack() {   // main loop: one page erase for whatever the ISR changed
  if (!eeDirty) return;
  eeDirty = false;
  int32_t len = trackLen;
  eePut(EE_HOME, homeLevel, sizeof homeLevel);
  eePut(EE_LEN, &len, sizeof len);
  eeprom_buffer_flush();
}

void begin() {   // after eeprom_buffer_fill()
  for (byte t = 0; t < 2; t++) {
    pinMode(EN_PIN[t], OUTPUT); digitalWrite(EN_PIN[t], HIGH);   // drivers off first
    pinMode(STEP_PIN[t], OUTPUT); pinMode(DIR_PIN[t], OUTPUT);
    pinMode(HOME_PIN[t], INPUT_PULLUP); pinMode(END_PIN[t], INPUT_PULLUP);
    homeLevel[t] = eeprom_buffered_read_byte(EE_HOME + t) == HIGH ? HIGH : LOW;   // blank flash (0xFF) = LOW
    tmc[t].begin(19200);
  }
  char built[sizeof BUILD];
  eeGet(EE_BUILD, built, sizeof built);
  int32_t len = -1;
  if (memcmp(built, BUILD, sizeof built)) {   // flashed since the length was learned: drop it (the direction fixes itself)
    eePut(EE_LEN, &len, sizeof len);
    eePut(EE_BUILD, BUILD, sizeof BUILD);   // saved by the next flash write, the measure's
  }
  eeGet(EE_LEN, &len, sizeof len);
  trackLen = len;
  if (trackLen < LEN_MIN || trackLen > LEN_MAX) trackLen = 0;   // blank flash reads -1
  tmc[0].setInterruptPriority(2, 0);   // the UART's bit timer (TIM7) preempts the step timer (priority 3): clean bits
  configureDrivers();
  static HardwareTimer timer(TIM6);   // not TIMER_SERIAL (TIM7, the TMC UART); TIM6 has no pin outputs, so no PWM is lost
  timer.setOverflow(TICK_US, MICROSEC_FORMAT);
  timer.attachInterrupt(isr);
  timer.resume();
}

}  // namespace trk
