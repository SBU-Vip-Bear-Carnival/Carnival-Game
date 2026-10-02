#pragma once
// BENCH CONFIG - the only file to edit at the bench. Every number marked GUESSED/proposed is unverified.
#ifndef TRACK_COUNT
#define TRACK_COUNT 1            // 1 = only track 1 installed (2P Race hidden). 2 = both tracks.
#endif
const int NUM_TRACKS = TRACK_COUNT;
// Track 1 (STEP/DIR CONFIRMED 2026-09-30; EN proposed; limits GUESSED)
const int T1_STEP = 53, T1_DIR = 51;
#ifndef T1_EN_PIN
#define T1_EN_PIN -1   // -1 = EN still tied to GND on the bench (do not drive D31 then - it would short the pin). Set 31 once EN is moved to D31.
#endif
#ifndef T2_EN_PIN
#define T2_EN_PIN -1   // proposed 33
#endif
const int T1_EN = T1_EN_PIN, T2_EN = T2_EN_PIN;
const int T1_HOME_PIN = 25, T1_END_PIN = 23;
const int T1_HOME_DIR = LOW;     // DIR level that moves TOWARD the home switch. "FAULT: HOME DIR" = flip this.
// Track 2 (all proposed)
const int T2_STEP = 49, T2_DIR = 47, T2_HOME_PIN = 29, T2_END_PIN = 27, T2_HOME_DIR = LOW;
// Buttons: pins in JOB order. To fix the layout: menu > Buttons (or serial 'i'), press the button you
// want for each job, read its pin, and reorder these five numbers.
const int BTN_PINS[5] = {43, 41, 39, 37, 35};      // FORWARD, STOP, SLOWER, FASTER, REVERSE
// LCD (proposed) RS, E, D4, D5, D6, D7; RW to GND
const int LCD_RS = 22, LCD_E = 24, LCD_D4 = 26, LCD_D5 = 28, LCD_D6 = 30, LCD_D7 = 32;
// LED strip
const int LED_PIN = 13, LED_COUNT = 74, LED_BRIGHTNESS = 80;
// Pressure plates: 3V3 -> 10k -> pin -> plate -> GND, 12-bit. Pressed = reading drops.
const int PLATE_PINS[2] = {A0, A1};
const int PLATE_PRESS_PERCENT = 60;        // pressed when below 60% of the idle reading taken at boot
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
const unsigned long HOMING_STEP_US = 2000, MEASURE_STEP_US = 1500, GAME_STEP_US = 1500,
                    RETURN_STEP_US = 1500, DRIFT_STEP_US = 5000;
const int BACKOFF_STEPS = 100;             // step off a switch after touching it
const int UNPARK_STEPS = BACKOFF_STEPS;    // if parked on END at boot, END must release within this
const long MIN_TRACK_STEPS = 500;          // a shorter measurement is a wiring fault
const unsigned long HOMING_TIMEOUT_MS = 90000, MEASURE_TIMEOUT_MS = 120000;
const unsigned long DIR_SETTLE_MS = 50;    // pause between a DIR change and the next step (no hard reversals)
const unsigned long EN_IDLE_OFF_MS = 2000; // motor power off this long after the last step when not in a game
// Game
const int TRACK_SUBDIVISIONS = 5;          // presses to win
const unsigned long DRIFT_GRACE_PERIOD_MS = 1000;   // hard mode: time after a move stops before drifting
const unsigned long WIN_SHOW_MS = 3000;
// UI
const unsigned long BUTTON_DEBOUNCE_MS = 20, LCD_MIN_INTERVAL_MS = 100, LED_MIN_INTERVAL_MS = 100;
const unsigned long SERIAL_BAUD = 115200;
