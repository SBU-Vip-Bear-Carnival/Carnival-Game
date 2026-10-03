#pragma once
// BENCH CONFIG - the only file to edit at the bench. Every number marked GUESSED/proposed is unverified.
#ifndef TRACK_COUNT
#define TRACK_COUNT 1            // 1 = only track 1 installed (2P Race hidden). 2 = both tracks.
#endif
const int NUM_TRACKS = TRACK_COUNT;
// Track 1 (STEP/DIR CONFIRMED 2026-09-30; limits + direction CONFIRMED 2026-10-02; EN proposed)
const int T1_STEP = 53, T1_DIR = 51;
#ifndef T1_EN_PIN
#define T1_EN_PIN -1   // -1 = EN still tied to GND on the bench (do not drive D31 then - it would short the pin). Set 31 once EN is moved to D31.
#endif
#ifndef T2_EN_PIN
#define T2_EN_PIN -1   // proposed 33
#endif
const int T1_EN = T1_EN_PIN, T2_EN = T2_EN_PIN;
// Limit switches are wired NC (bench 2026-10-02): the pin reads LOW (closed to GND) at rest and HIGH
// when pressed. Kept on purpose: a loose wire or ground reads as pressed and stops the motor.
// Buttons are NOT like this: INPUT_PULLUP, pressed = LOW. If the switches are rewired NO, set LOW.
const int LIMIT_PRESSED = HIGH;
// Home = the game's start switch (pin 25), end = the finish switch (pin 23). DIR HIGH drives toward 23,
// so LOW drives toward 25 (all CONFIRMED 2026-10-02).
const int T1_HOME_PIN = 25, T1_END_PIN = 23;
const int T1_HOME_DIR = LOW;     // DIR level that moves TOWARD the home switch. "FAULT: HOME DIR" = flip this.
const long TRACK_STEPS_BENCH = 33549;   // switch to switch, repeatable to the step (2026-10-02). The
                                        // real length is measured at every boot; this only places the
                                        // homing LED before the first measurement.
// Track 2 (all proposed)
const int T2_STEP = 49, T2_DIR = 47, T2_HOME_PIN = 29, T2_END_PIN = 27, T2_HOME_DIR = LOW;
// Buttons: pins in JOB order. To fix the layout: menu > Buttons (or serial 'i'), press the button you
// want for each job, read its pin, and reorder these five numbers.
const int BTN_PINS[5] = {43, 41, 39, 37, 35};      // FORWARD, STOP, SLOWER, FASTER, REVERSE
// LCD (proposed) RS, E, D4, D5, D6, D7; RW to GND
const int LCD_RS = 22, LCD_E = 24, LCD_D4 = 26, LCD_D5 = 28, LCD_D6 = 30, LCD_D7 = 32;
// LED strip: 29 LEDs span the track, LED 0 at the start switch (25), LED 28 at the finish (23) (2026-10-02)
const int LED_PIN = 13, LED_COUNT = 29, LED_BRIGHTNESS = 120;
// Pressure plates: 3V3 -> 10k -> pin -> plate -> GND, 12-bit. Pressed = reading drops.
const int PLATE_PINS[2] = {A0, A1};
// Velostat drifts (bench 2026-10-02): idle 2,500-3,080 between boots and after presses, presses
// 2,240-2,900, a boot-time 60% threshold missed every press. So the idle is a rolling baseline,
// followed slowly while nobody is on the plate; pressed = below 88% of it.
const int PLATE_PRESS_PERCENT = 88;
const unsigned long PLATE_READ_MS = 5;     // read every 5 ms (average of 4), not every loop
const int PLATE_SPIKE = 3500;              // readings above this are ignored: loose-wire spikes (seen 4,073)
                                           // or a flaky wire; the bench idle never went above 3,080
const int PLATE_IDLE_MAX = 3400;           // the rolling idle never follows above this
const unsigned long PLATE_REARM_MS = 2000; // a counted press held this long re-takes the idle (Velostat
                                           // can settle >12% lower after a press and look held forever)
const int PLATE_FALLBACK_THRESHOLD = 2000; // used when the boot reading is unusable
const int PLATE_UNPLUGGED = 4000;          // idle above this = nothing connected
const unsigned long PLATE_DEBOUNCE_MS = 50, PLATE_MIN_PRESS_MS = 250;   // tuning.h values
// 12 V monitor: +12V -> 100k -> A2 -> 10k -> GND. -1 = not built yet, skip the check.
const int SUPPLY_PIN = -1;
const float SUPPLY_DIVIDER = 11.0, SUPPLY_LOW = 10.5, SUPPLY_HIGH = 14.0;
// Audio: MP3-TF-16P on Serial1 (D0/D1) 9600. Track numbers = file numbers on the SD card.
const bool AUDIO_ENABLED = false;
const int AUDIO_VOLUME = 20, AUDIO_TRACK_READY = 1, AUDIO_TRACK_WIN = 2;
// Motion: microseconds per step (smaller = faster). Manual drive maps level 1-10 onto 5000-500.
// Bench 2026-10-02: 125 us cruise (~7,470 steps/s) ran clean ONLY with a linear ramp: every move
// starts and ends at START_US and ramps over RAMP_STEPS. 800 us without it vibrated badly.
// Moves without a target (homing/measure seek, drift, manual) only ramp up. Speeds slower than
// START_US (drift) do not ramp. Homing at 400 us was clean on the bench.
const unsigned long START_US = 1500;
const long RAMP_STEPS = 2000;
const unsigned long HOMING_STEP_US = 400, MEASURE_STEP_US = 400, GAME_STEP_US = 125,
                    RETURN_STEP_US = 125, DRIFT_STEP_US = 5000;
const int BACKOFF_STEPS = 100;             // step off a switch after touching it
const int UNPARK_STEPS = BACKOFF_STEPS;    // if parked on END at boot, END must release within this
const long MIN_TRACK_STEPS = 500;          // a shorter measurement is a wiring fault
const unsigned long HOMING_TIMEOUT_MS = 90000, MEASURE_TIMEOUT_MS = 120000;   // a 33,549-step seek is ~14 s
const unsigned long DIR_SETTLE_MS = 50;    // pause between a DIR change and the next step (no hard reversals)
const unsigned long EN_IDLE_OFF_MS = 2000; // motor power off this long after the last step when not in a game
// Game
const int TRACK_SUBDIVISIONS = 5;          // presses to win
const unsigned long DRIFT_GRACE_PERIOD_MS = 1000;   // hard mode: time after a move stops before drifting
const unsigned long WIN_SHOW_MS = 2300;   // the win animation: 1.8 s chase + 3 flashes
// UI
const unsigned long BUTTON_DEBOUNCE_MS = 20, LCD_MIN_INTERVAL_MS = 100, LED_MIN_INTERVAL_MS = 100;
const unsigned long SERIAL_BAUD = 115200;
