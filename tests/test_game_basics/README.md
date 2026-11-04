# test_game_basics — full-system bench sketch (GIGA R1)

One sketch that boots, self-tests, homes track 1, shows a menu on the 16x2 LCD and plays
the game. Every setting lives in `config.h`. Work down this page in order at the bench.

## 1. Wiring (from config.h)

| What | Pin | Status |
|---|---|---|
| T1 STEP / DIR | 53 / 51 | CONFIRMED 2026-09-30 |
| T1 EN | not driven (`T1_EN_PIN -1`), EN tied to GND | proposed D50 |
| T1 HOME (= game start) / END (= finish) switch | 25 / 23, wired **NC**: LOW at rest, HIGH pressed (`LIMIT_PRESSED`) | CONFIRMED 2026-10-02 |
| T1 direction | `T1_HOME_DIR LOW` drives toward 25 (DIR HIGH toward 23) | CONFIRMED 2026-10-02 |
| T1 length | 33,549 steps switch to switch, repeatable | CONFIRMED 2026-10-02 |
| T2 STEP / DIR / HOME / END | 49 / 47 / 29 / 27 | proposed |
| T2 EN | not driven (`T2_EN_PIN -1`) | proposed D33 |
| Buttons FORWARD, STOP, SLOWER, FASTER, REVERSE | 43, 41, 39, 37, 35 | GUESSED order |
| LCD RS, E, D4, D5, D6, D7 (RW to GND) | 22, 24, 26, 28, 30, 32 | proposed; one row of blocks on the bench = not initialised, wiring suspect |
| LED strip data | 13 (29 px: LED 0 at switch 25, LED 28 at switch 23), brightness 120 | CONFIRMED 2026-10-02 |
| Plates P1 / P2 | A0 / A1 | P1 CONFIRMED 2026-10-02; P2 may be absent |
| 12 V monitor | off (`SUPPLY_PIN -1`), A2 when built | proposed |
| DFPlayer | Serial1 D0/D1, off (`AUDIO_ENABLED false`) | proposed |

Limit switches are NC on purpose (fail-safe): a loose wire or ground reads as pressed and stops
the motor. Buttons are the opposite: INPUT_PULLUP, pressed = LOW.

## 2. Build and flash

```
arduino-cli compile --fqbn arduino:mbed_giga:giga tests/test_game_basics
arduino-cli upload --fqbn arduino:mbed_giga:giga -p /dev/cu.usbmodem101 tests/test_game_basics
```
Open a serial monitor (115200; the sketch never waits for it) and type `h`.

> **First power-up.** The STOP pin is guessed. For the first boot, keep the serial monitor open
> (`x` = STOP) and keep your hand on the 12 V switch. Better still, map the buttons first with 12 V
> OFF: use `i` or menu > `Buttons` (section 5). With no 12 V the motor can't turn, so homing just
> stops with `NO HOME` after 90 s, or you can stop it sooner with `x`. If STOP reads pressed at
> boot, the sketch stops with `FAULT: STOP HELD` and does not home.

## 3. What startup looks like

1. LCD: 32 blocks (`#`) for half a second — both rows lit means the LCD works.
2. `VIP BEAR  game` / `starting...`.
3. Strip: red, green, blue, 300 ms each, then a rainbow sweep LED 0 -> 28, then off.
4. Any button held: `Button held?` / `pin NN (JOB)` for 1 s (see Serial for all of them).
5. `Plates ok` / the two idle readings (or `Plates: check!` for 1 s; Serial says why).
6. `Homing T1` / `seek home`, a blue dot on the strip.
7. `back off`, then `measuring...` (no live count: the LCD does not write while the motor is fast),
   `back off`, then `track N` / `return home`.
8. `Ready. Pick game` / `> 1P Easy`, strip an animated rainbow. Serial prints `T1: track = N steps`
   (about 33,349 on the bench) and `READY`.

## 4. Faults (strip red; nothing moves)

Only `STOPPED by user` and `FAULT: LIMITS` can be retried, with FORWARD or `r`.
`FAULT: STOP HELD` retries with `r` once STOP reads released. Every other fault means the
config or the wiring is wrong. Fix `config.h` and reflash, or fix the wiring and press RESET.
FORWARD prints `Not moving.`, so a retry can't drive into a stop again.

| LCD | What to change |
|---|---|
| `FAULT: LIMITS` / `both pressed` | Switches are NC, so a loose switch wire or missing GND reads as pressed: check both wires and the ground (`i`) |
| `FAULT: HOME DIR` / `flip T1_HOME_DIR` | Flip `T1_HOME_DIR` (LOW<->HIGH); or HOME/END pins swapped |
| `FAULT: NO HOME` / `switch not hit` | 90 s without HOME: check 12 V, EN, driver, switch wiring (`i`) |
| `FAULT: HOME HELD` / `flip HOME_DIR?` | Usually parked on HOME with the wrong direction: flip `T1_HOME_DIR`. If the direction is right, raise `BACKOFF_STEPS` |
| `FAULT: END STAYS` / `flip T1_HOME_DIR` | Parked on END and END never released: flip `T1_HOME_DIR`, or END is stuck |
| `FAULT: MEASURE` / `hit HOME again` | Swap `T1_HOME_PIN` and `T1_END_PIN` |
| `FAULT: NO END` / `switch not hit` | 120 s without END: wiring, and does the carriage reach it |
| `FAULT: END HELD` / `raise BACKOFF` | Raise `BACKOFF_STEPS` |
| `FAULT: SHORT TRK` / `only N steps` | Switch triggered early or wired to the wrong pin |
| `STOPPED by user` / `FWD = re-home` | STOP pressed during homing |
| `FAULT: STOP HELD` / `check STOP pin` | STOP reads pressed at boot: stuck, wired to GND, or wrong pin (remap `BTN_PINS`), then `r` |
| `FAULT: 12V x.xV` | Supply missing, too weak or too high |

## 5. Remap the buttons

Menu > `Buttons` (FASTER to scroll, FORWARD to open). Press each button and read
`pin NN = JOB`. Put the pins in `BTN_PINS` in job order FORWARD, STOP, SLOWER, FASTER,
REVERSE and reflash. STOP leaves the screen, so find STOP with `i` on Serial instead.

## 6. Flip T1_HOME_DIR

If the carriage heads away from home, it touches END once and stops with `FAULT: HOME DIR`.
Change `T1_HOME_DIR` in config.h and reflash.

## 7. Calibrate the plates

The Velostat idle drifts (bench 2026-10-02: 2,500-3,080 between boots and after presses; presses
2,240-2,900), so a fixed boot threshold missed every press. The boot reading (16 reads) is only the
starting idle: every 5 ms the plate is read (average of 4) and, while nobody is on it, the idle
follows the reading upward by 1/32 of the gap and downward by 1/256 (so someone standing lightly
does not become the idle), capped at 3400. Pressed = below `PLATE_PRESS_PERCENT` (88%) of that
rolling idle, held 250 ms. Readings above 3500 (loose-wire spikes seen at 4,073, or a flaky wire)
are ignored. A press that has counted and is still "held" after 2 s re-takes the idle from the
current reading (the Velostat can settle >12% lower after a press and would otherwise look held
forever).

Type `p` to stream `P1 2900 thr 2552`. Press lightly: the press must drop below `thr`. Adjust
`PLATE_PRESS_PERCENT`. `PLATE_FALLBACK_THRESHOLD` is the starting threshold if the plate is
unplugged or pressed at boot. Type `c` in the menu to re-take the idle reading.

## 7b. Speed

Bench 2026-10-02: 125 us/step cruise (~7,470 steps/s) ran clean, but only with a linear ramp.
Every targeted move (game, return) starts and ends at `START_US` (1500) and ramps over
`RAMP_STEPS` (2000). Moves without a target (homing and measure seek, manual drive) only ramp up;
homing and measuring cruise at 400 us; back-offs run at 1500 us; drift (5000 us) never ramps.
800 us without a ramp vibrated badly. A press while the carriage is moving forward extends the
move from its current speed (no restart of the ramp, and no jump back to cruise during the
slow-down). Manual FASTER mid-move ramps on from the current speed; manual REVERSE while moving
slows to 1500 us first, then flips.

**The finish and the return (bench behaviour).** Reaching the end by count is not a win: the
carriage creeps on at 1500 us until the END switch (23) clicks, and that click is the win. After
the win animation it ramps back to 0 by count, creeps at 1500 us into the HOME switch (25), backs
off `BACKOFF_STEPS` and sets the position to 0, so every game starts re-zeroed. A limit switch hit
faster than 1500 us during play, or a creep longer than the track, means the count was wrong:
Serial prints why and the sketch re-homes (and re-measures).

## 7c. LEDs

29 LEDs, LED 0 at the start switch (25), LED 28 at the finish (23).

| When | Strip |
|---|---|
| Boot | red, green, blue fills, rainbow sweep 0 -> 28 |
| Homing / measuring | blue dot: sits at LED 0 while seeking home, then follows the carriage while measuring |
| Menu (ready at the start) | animated rainbow, only while no motor runs |
| In a game | dim white strip, bright white LED at the carriage (redrawn only when the LED changes) |
| 1P Hard: drift soon / drifting | the carriage LED amber / orange over the dim white |
| Win | rainbow chase ~1.8 s, 3 white flashes (`WIN_SHOW_MS` 2300), then the white game strip while it drives back |
| Manual drive / Buttons / fault | purple / cyan / red |

## 8. EN pin

The default is `T1_EN_PIN -1` because EN is tied to GND today, and driving D50 would short the
pin. Once EN is rewired to D50 **and the GND tie is removed**, set `#define T1_EN_PIN 50`. Never
do both. With EN driven, the motor powers off 2 s after the last step outside a game.

## 9. Buttons in the menu and games

| Button | Menu / games | Manual drive |
|---|---|---|
| FORWARD | select / start / retry | drive toward END |
| STOP | back / abort, everywhere; held = nothing moves | stop; again = exit |
| SLOWER / FASTER | previous / next item | speed 1-10 |
| REVERSE | unused | drive toward HOME |

Menu: 1P Easy, 1P Hard (drifts back after 1 s idle), 2P Race (only with `TRACK_COUNT 2`),
Manual drive, Buttons, Re-home.

## 10. Serial commands

`h` help + banner · `s` supply · `p` plate stream · `i` watch buttons + limit switches ·
`c` recalibrate plates (menu) · `r` re-home (menu/fault) · `1`/`2` fake plate press ·
`d` dump state · `w` SLOWER · `e` FASTER · `f` FORWARD · `v` REVERSE · `x` STOP

## 11. Run the simulation

```
make -C tests/test_game_basics/sim test
```
It runs the real sketch against a fake track: boot, faults, games, STOP, manual drive and
menu scenarios. There are three builds: one track with EN on D50, two tracks, and one track
with the shipped EN default (-1).

## If this happens

- **Wrong HOME_DIR:** the carriage touches END once, then `FAULT: HOME DIR`. That is expected.
- **Wrong limit pin:** you get `NO HOME` after 90 s. Use `i` first and press each switch by hand.
- **Microstepping:** fine as set on the bench (33,549 steps switch to switch).
- **Plate idle unknown:** check the boot `Plate 1: idle ...` line before trusting presses.
- **LCD blank but backlit:** turn the contrast pot.
- **Motor rough while the LCD or LEDs change:** an LCD row write blocks ~3.7 ms and a strip update
  ~1 ms. The LCD writes nothing while a motor runs faster than 1500 us/step; the rainbow only
  animates with the motors stopped; while moving the strip redraws only when the carriage LED
  changes (29 times across the track).
- **EN unwired:** the driver's EN must be tied to GND, or the motor never energises.
