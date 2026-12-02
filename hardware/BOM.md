# Bill of materials

What the cabinet is built from. Fill in as parts are confirmed — an approximate
list that exists beats a perfect one that does not.

| Part | Qty | Notes |
|---|---|---|
| Arduino Mega 2560 | 1 | Uno will not fit — pin count and Serial1 |
| TMC2209 stepper driver | 2 | UART, 0.11 Ω sense resistor |
| Stepper motor | 2 | one per track |
| Limit switch | 4 | start + end, per track |
| Pressure plate | 2 | TPU for V2 — PLA failed, see docs/decisions/ |
| WS2812B LED strip | 1 | 40 LEDs |
| DFPlayer Mini | 1 | on Serial1, needs a microSD card |
| Speaker | 1 | |
| Start button + LED | 1 | being replaced by the 5-button panel in V2 |
| LCD | 1 | V2, model not chosen |
| Push button | 5 | V2 UI panel |

Add supplier and cost as they are ordered — VIP purchases need a record.

## GIGA shield PCB (rev A), see `kicad-bench/shield/`

What the shield adds on top of the parts above. The board itself: 2 layers, 101.8 × 100.1 mm, Gerbers in `kicad-bench/shield/carnival_shield_gerbers.zip`.

| Part | Qty | Notes |
|---|---|---|
| Stacking header, long-leg female, 1×8 | 5 | GIGA power, A0-A7, A8-A15, D0-D7, D14-D21 |
| Stacking header, long-leg female, 1×10 | 1 | GIGA D8-D13 row |
| Stacking header, long-leg female, 2×18 | 1 | GIGA D22-D53 |
| Female header 1×8, 2.54 mm | 6 | 4 for the two StepSticks, 2 for the MP3 module |
| Female header 1×16, 2.54 mm | 1 | LCD (J12) |
| Screw terminal 5.08 mm, 2-pin | 2 | 12 V in (J4), power switch (J5) |
| Screw terminal 5.08 mm, 4-pin | 1 | buck module (J6) |
| JST-XH vertical header 2/3/4/6-pin | 2 / 2 / 5 / 1 | plus matching housings + crimps for the cables |
| PTC fuse Bourns MF-RG400 | 1 | 4 A hold (F1) |
| 1N5822 Schottky | 1 | D1 reverse polarity |
| P6KE15A TVS | 1 | D2 on 12 V |
| Solid wire link (offcut) | 2 | JP3/JP4 on the motor-driver board, in place of the old D3/D4 (rev E.9) |
| Electrolytic 100 µF 25 V (6.3 mm) / 1000 µF 10 V (10 mm) | 2 / 2 | C1/C5, C4/C8 |
| 1206 resistors 330 Ω / 1 kΩ / 10 kΩ / 100 kΩ | 3 / 6 / 3 / 1 | |
| 1206 capacitors 10 µF 25 V / 100 nF | 1 / 2 | C2, C6/C7 |
| Trimmer 10 k, Bourns 3266W | 1 | LCD contrast (RV1) |
| LED 1206 green / yellow / red | 3 / 2 / 2 | debug LEDs D7-D9 (12V, 5V, 3V3), D10-D11 (VM1, VM2), D12-D13 (STATUS, FAULT) |
| 1206 resistors for the debug LEDs: 4.7 kΩ / 1 kΩ / 470 Ω | 3 / 1 / 3 | R14, R17, R18 / R15 / R16, R19, R20 |
| 1206 resistors 10 kΩ, rev E.7 driver EN pull-ups | 2 | R21, R22 |
| 1206 resistors 1 kΩ, rev E.8 driver LED current limit | 4 | R23-R26 |
| LED 1206 green, rev E.8 driver enabled | 2 | D14 (EN1), D15 (EN2) |
| LED 1206 red, rev E.7 driver error | 2 | D16 (DIAG1), D17 (DIAG2) |

## Rev E10: one Manta M5P (see `kicad-bench/e10/`, plan: Carnival Game - Rev E10 Manta M5P)

| Part | Qty | Notes |
|---|---|---|
| BIGTREETECH Manta M5P V1.0 | 1 | replaces the 3 Unos; drivers, 5 V rail and LEDs are on the board |
| TMC2209 (BTT V1.3) + heatsink | 2 | in the M5P's Motor1 / Motor2 sockets, UART jumper, 0.61 A, 1/8 step |
| 12 V brick, 5 A | 1 | into DCIN, 18 AWG solid |
| Fuse, 4 A (inline holder or resettable PTC) | 1 | F1, in the brick + wire |
| 1N5822 Schottky diode | 1 | D1, anode on the fuse side: blocks a reversed brick |
| JST-XH pre-crimped pigtails | 4-pin x2, 3-pin x6, 2-pin x2 | M1 / M2, MIN1-4 + RGB1/2, TH0/TH1; spliced to 22 AWG solid wire |
| 2x5 IDC ribbon + 2x5 breakout board (10 screw terminals) | 2 + 2 | EXP1 (LCD) and EXP2 (buttons) |
| 330 Ω resistor | 3 | LCD backlight (R7), strip DIN (R3, R4) |
| Trimmer 10 kΩ | 1 | LCD contrast (RV1) |
| Electrolytic 1000 µF 10 V | 2 | across each strip input (C4, C8) |
| Solid wire 18 AWG (12 V) and 22 AWG (everything else), heat-shrink | | |

No longer used from rev U3 and earlier: Arduino Uno R3 (3), LM2596 buck modules (2), the 1 kΩ limit-switch resistors, the plate dividers (10 kΩ + 100 nF), the seven troubleshooting LEDs and their resistors, the loose TMC2209 boards' own supplies, and the DFPlayer / speaker (U3 had no audio).
