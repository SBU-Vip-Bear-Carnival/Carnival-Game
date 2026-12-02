# Carnival Game schematics (GIGA R1 WiFi, two tracks)

Two versions of the same wiring:

| Folder | What it is |
|---|---|
| `full/` | **One A1 wiring diagram.** Every part drawn like the real hardware (the GIGA board with **every header pin** from Arduino's ABX00063 full pinout, TMC2209 StepSticks, NEMA17s, lever microswitches, 16x2 LCD module, MP3-TF-16P, WS2812B strip, buck, PSU, two pressure plates) and **every connection drawn as a real wire**; ground is the ground symbol at each pin. A dot is a joint; lines that cross without a dot do not touch. Every used GIGA pin has its signal name on its lead, and signal groups are colour-coded. |
| `clean/` | **Multi-page conventional schematic** (rev E.6): page 1 is an overview (bench notes + one sheet box per block), pages 2-11 are one block each on A4 (power, driver 1, driver 2, motors + limits, buttons, LCD, LED strips, plates, audio, GIGA pins). Pages connect by global labels with the wiring diagram's net names, rails by power symbols. Same refs and connections as `full/`. |
| `simplified/` | One page, only the pins in use. Same connections as `full/`. |
| `shield/` | **The PCB**: a GIGA shield that plugs straight onto the headers (like a Pi HAT), with every off-board part on a labelled connector. Same nets as `full/`, checked pin for pin. See `shield/README.md`. |
| `uno/` | **Rev U3 (2026-11-24), the 3-Arduino-Uno game, matching the bench firmware in `firmware/uno`** (the GIGA R1 boards died): 5 pages. 1 master overview + Rules, 2 Track Uno A1 + TMC2209 drivers U1/U2 + limit switches + motors, 3 Brain Uno A2 + LCD + pressure plates + buttons, 4 Lights Uno A3 + LED strips, 5 Power (12 V -> two LM2596 bucks: Buck A +5V_LED feeds the strips only, Buck B +5V_LOGIC feeds the drivers' VIO only; neither touches a Uno 5V pin; page 5 explains why no 3.3 V). Same look as `full/` (real part drawings, every pin, every connection a routed wire); pages join by global label and power symbol. The GIGA folders above are unchanged. |
| `e10/` | **Rev E10 (2026-11-24), the whole game on one BIGTREETECH Manta M5P V1.0** (replaces the three Unos of `uno/`): one A2 sheet. The M5P is drawn with only the connectors the game uses, each pin named port + MCU pin as printed on the board (`MIN1 PD3`, `EXP1-4 PD6`, `RGB1 PC11`, `TH0 PA1`, `M1 2B`). See the Rev E10 paragraph below. |

Open `full/carnival_full.kicad_pro` or `simplified/carnival_simple.kicad_pro` in KiCad 10. PDFs sit next to them.

**Wire colours:** motor coil A = black (A1) + green (A2), coil B = red (B1) + blue (B2), from the team's wiring table. +12V orange, +5V red, +3V3 purple. Buttons teal, LCD brown, limit switches pink, STEP/DIR gold, MP3 serial navy, LED data cyan.

**Pressure plates:** each plate is the bottom half of a voltage divider: +3V3 → 10k → A0 (plate 1) / A1 (plate 2) → plate → GND, with 100nF from the pin to GND. Stepping on the Velostat lowers its resistance, so the reading drops, which is what the firmware expects (press = below `PRESSURE_THRESHOLD`). The divider runs from **3.3 V, not 5 V**: GIGA analog pins are 3.3 V max. 10k is a starting value; if a light press barely moves the reading, try a value close to the plate's pressed resistance. `simplified/` does not show the plates yet.

**Safety (rev E.3, `full/` only):** one plug feeds everything. PSU → rocker power switch → resettable PTC fuse (~4 A, resets itself after power-off) → 1N5822 diode (a wrong-polarity brick is blocked) → +12V, with a P6KE15A TVS clamping spikes. A 100k/10k divider puts +12V ÷ 11 on **A2**, so the firmware can see a weak brick (`tests/test_safety_bringup`). Driver **EN is on D31/D33** instead of GND, so the motors can be powered down when idle. **1k in series** on the four limit-switch lines and the MP3 TX → GIGA RX line. **+3V3 now comes from the GIGA's own 3V3 pin** (driver logic and plates, under 10 mA); the AMS1117 and its J4 breakout are gone. Plug and unplug motor leads only with the power off.

**Rev E.4 (`full/` only), 2026-10-02:** a **second WS2812B strip** (J2): data from **D12** → 330 Ω (R13) → DIN, +5V from the buck (never the GIGA 5V pin), 1000 µF (C8) across its input; strip 1's C4 was already 1000 µF. Two strips share the 5 V buck: at brightness 120 / 29 LEDs each it is fine; full white on long strips can exceed the buck's 3 A. **Motor back-feed protection per driver:** +12V → 1N5822 (D3 / D4) → VM1 / VM2, P6KE18A TVS (D5 / D6) from each VM to GND, the 100 µF VM cap on the driver side. Pushing the carriage by hand makes the motor a generator; the series Schottky stops that voltage reaching the 12 V rail (GIGA VIN, buck, other driver) and the TVS clamps it below the TMC2209's 29 V VM limit. **Readable buses:** every wire in the LCD, button, limit and STEP/DIR/EN groups has its own colour (key at the top of the sheet), is named at both ends of every straight run, and the router spreads parallel wires apart where there is room; the LCD header pins carry their signal names on longer leads.

**Rev E.5 (`full/` and `clean/`), 2026-10-05: troubleshooting LEDs.** Seven indicator LEDs, each lit when its part of the circuit is alive: **12V** (after the fuse and polarity diode, 4.7k, green), **5V** (buck output, 1k, green), **3V3** (GIGA, 470 Ω, green), **VM1 / VM2** (each driver's motor supply after its 1N5822, 4.7k, yellow; they also glow when a carriage is pushed by hand), and two for the firmware, **STATUS on D34** and **FAULT on D36** (470 Ω, red, pin HIGH = on). D34/D36 are free in both the GIGA bench sketches and `firmware/carnival`. `clean/` has them on page 12. 12V lit but a VM dark means that driver's 1N5822 is open; 12V lit but 5V dark means the buck.

**Rev E.6 (`full/` and `clean/`), 2026-10-06: protection caps.** Two TMC2209 drivers died on the bench, so every rail, driver and long input line gets a capacitor to GND (same refs and nets in both schematics; each sheet has a **WHY THE CAPS** note, page 2 in `clean/`). **C9** 470 µF 25 V on +12V after D1: rail reservoir, damps the ringing when the brick is plugged in and feeds the buck and both drivers; **C10** 100 nF on +12V for the fast spikes the electrolytic is too slow for; **C11** 100 nF on +5V next to C2 (buck output). **C12 / C13** 100 nF on VM1 / VM2 at each driver (C1 / C5 stay the bulk caps); **C14 / C15** 100 nF on +3V3 at U1 / U4 VIO. **C16** 100 µF 10 V + **C17** 100 nF on +5V at the MP3 module: its amp pulls current spikes (pops, brownout resets). **C18** 100 nF on +5V at the LCD (garbage characters from motor noise). **C19-C22** 100 nF on LIM_HOME1 / LIM_END1 / LIM_HOME2 / LIM_END2, on the GIGA side of R9-R12: with the 1k an RC filter (~0.1 ms) against noise on switch cables that run beside the motor wires, and debounce; with INPUT_PULLUP (~40k) the pin rises in ~4 ms when a switch opens, fine for the firmware. **C23-C27** 100 nF on the five button lines: debounce + ESD. `generator/check_caps.py` checks all 19 in an exported netlist (value, nets, and that C9 / C16 are drawn polarised). **The shield PCB (`shield/`) is still rev E.5 and does NOT have these caps yet.**

**Rev E.7 (`full/` and `clean/`), 2026-11-03: driver status LEDs.** Two indicator LEDs, one DIAG per TMC2209 (U1 = driver 1, U4 = driver 2), plus two 10k pull-ups. **DIAG1 / DIAG2 red** (D16 / D17, 1k: R25 / R26) run from the TMC2209's DIAG pin (17) to GND: **lit = driver error** (overtemp or a shorted coil), latched until EN goes high. **R21 / R22** (10k) pull EN up to +3V3, so the drivers stay off while the GIGA boots. On `full/` each driver's lights sit beside that driver (VM LED, DIAG LED, EN pull-up); on `clean/` the DIAG LEDs and pull-ups are the box under the troubleshooting LEDs on page 12. The EN-enabled LEDs (EN1 / EN2 green) were dropped as too fiddly to wire on the bench; the firmware can show "driver enabled" instead. **The shield PCB is still rev E.5** and has none of these caps, LEDs or pull-ups. **EN1 moved D31 -> D50** (rev E.7): D31 (PJ_3) is dead on the bench GIGA and D50 tested healthy, so Track 1 EN is on D50; Track 2 EN stays on D33. The shield PCB still routes EN1 to D31 until it is revised.

**Rev E.9 (`full/` and `clean/`), 2026-11-08: no diodes on hand.** D3 / D4 are now **wire links JP3 / JP4** (a bare wire on the top side, same holes as the old diodes, drawn as a wire link), so 12 V goes straight to each driver's VM. **D5 / D6 (P6KE18A TVS) are removed**; their holes stay empty, and a TVS can be added later. Nothing blocks a back-feed or a spike now: check the 12 V polarity before first power, and never unplug a motor with power on.

**Rev E.8 (`full/` and `clean/`), 2026-11-04: EN green LEDs back.** **EN1 / EN2 green** (D14 / D15, 1k: R23 / R24) run from +3V3 to each driver's EN pin, so **lit = that driver is enabled**, dark = disabled. All three lights per driver (VM yellow, EN green, DIAG red) are drawn beside that driver on `full/`, and on `clean/` they are the box under the troubleshooting LEDs on page 12. The E.7 note below says the EN LEDs were dropped; E.8 restores them.

**Rev E.10, 2026-11-17:** EN1 D50->D44, EN2 D33->D46 (D33/D50 read LOW from a grounded EN wire, re-test showed them fine; dead GIGA pins: D10, D31, D52). The shield PCB (frozen rev E.5) still routes EN1/EN2 to D31/D33.

**Rev E.11, 2026-11-23: motor current over UART.** GIGA D18 (TX1) -> driver 1 **RX (PDN_UART)** (net `PDN_UART1`), D16 (TX2) -> driver 2 **RX (PDN_UART)** (net `PDN_UART2`): one wire each, write-only (the GIGA only sends), no resistor. Firmware sets motor current and spreadCycle in software, so the Vref pot is ignored; TX (PDN_UART2) stays unused. MS1/MS2 stay on GND (UART address 0 on each line). On the perfboards these two are flying Dupont wires GIGA -> the driver's RX pin: B3's RX holes have no free path to a loom pin, so they are not drawn there. The shield PCB (rev E.5) doesn't carry them.

**BOM added in rev E.6:** 1× 470 µF 25 V electrolytic, 1× 100 µF 10 V electrolytic, 17× 100 nF 50 V X7R ceramic (19 caps). 50 V, not 16 V: C10, C12 and C13 sit on the 12 V rail and see clamped spikes up to ~25 V.

**BOM added in rev E.4:** 2× 1N5822 Schottky, 2× P6KE18A TVS, 1× 330 Ω resistor, 1× 1000 µF 10 V electrolytic, 1× 3-pin WS2812B strip connector (strip 2).

`simplified/` is still rev D: strip 2 and the back-feed diodes are only on `full/`.

**Limit microswitches (confirmed 2026-10-02):** pins in order C, NC, NO, wired **NC**: C to ground, NC through 1k to the GIGA, NO unused. Closed at rest (pin LOW), open when pressed (pin HIGH via INPUT_PULLUP), so a cut wire reads as pressed (fail-safe). Track 1: pin 25 = start/home, pin 23 = finish/end; DIR HIGH drives toward 23. LED strips 1 and 2 drive 29 LEDs each (count set per build). Resistors are drawn as US zigzags in both schematics.

**Pins not yet confirmed on hardware:** Track 2 STEP 49 / DIR 47 / limits 29/27, LCD 22-32 (even), MP3 on Serial1 D0/D1. Confirmed on the bench 2026-09-30: buttons 35-43, Track 1 STEP 53 / DIR 51; 2026-10-02: Track 1 limits 25/23.

## clean/

`clean/carnival_clean.kicad_sch` (root) and its ten sub-sheets are generated by `generator/gen_clean.py`; a hand edit is overwritten on the next run, same rule as `full/`. It uses stock KiCad symbols where they exist (R_US, C, 1N5822, Zener-style TVS, SW_Push, Stepper_Motor_bipolar, RC1602A, ...) and embeds every symbol, so the file opens on its own. It is checked **net-for-net against `full/`** with the same expected file:

```bash
cd generator && python3 gen_clean.py ../clean
kicad-cli sch export netlist --format kicadxml -o clean.xml ../clean/carnival_clean.kicad_sch
python3 checkflat.py clean.xml expected_full.json     # 74/74 exact, no shorts
python3 check_caps.py clean.xml                       # the 19 rev E.6 caps (same for full.xml)
kicad-cli sch export pdf -o ../clean/carnival_clean.pdf ../clean/carnival_clean.kicad_sch
```

## exports/

`python3 generator/export_pdfs.py` (needs ghostscript) splits the multi-page clean PDF into one file per block page and builds the combined file:

- `Carnival Game schematics rev E.11 - everything.pdf` (13 pages: full wiring diagram, clean overview, then the eleven block pages)
- `01 Power input.pdf`, `02 Motor driver 1.pdf`, `03 Motor driver 2.pdf`, `04 Motors and limit switches.pdf`, `05 Buttons.pdf`, `06 LCD.pdf`, `07 LED strips.pdf`, `08 Pressure plates.pdf`, `09 Audio.pdf`, `10 GIGA pins.pdf`, `11 Troubleshooting LEDs.pdf`

## generator/

`python3 gen5.py <outdir>/full` rebuilds the wiring diagram: it places the parts, then routes every net pin to pin on a 2.54 mm grid (`wiring.py`), so wires of different nets never share a segment and only cross at right angles. `expected_full.json` is the intended connection list; check a build with

```bash
kicad-cli sch export netlist --format kicadxml -o full.xml full/carnival_full.kicad_sch
python3 generator/checkflat.py full.xml generator/expected_full.json   # every net exact, no shorts
```

(The previous 11-page hierarchical version is in git history, commit 2c3b86f.)

The schematics are generated. `python3 gen4.py <outdir>` rebuilds both versions. `checknets.py` compares an exported netlist against the intended connection list:

```bash
kicad-cli sch export netlist --format kicadxml -o full.xml full/carnival_full.kicad_sch
python3 generator/checknets.py full.xml full    # needs num.json, which gen4.py's GIGA section produces
```

If you edit a schematic by hand in KiCad, the generator will overwrite that edit. Pick one or the other.

## uno/ (rev U3: direct Brain D1 links, T2 END on D13, strip 2 on A0, LCD contrast pot; the U1 and U2 PDFs stay in exports/)

`generator/gen_uno.py` writes it (a hand edit is overwritten, same rule as `full/`); `generator/test_uno.py` exports the KiCad netlist and checks every listed connection, that `+5V_LED` / `+5V_LOGIC` feed only their loads and never meet a Uno 5V pin or each other, and the no-connect pins:

```bash
cd generator && python3 gen_uno.py ../uno
python3 -m unittest -v test_uno
kicad-cli sch erc --severity-all -o /tmp/erc.txt ../uno/carnival_uno.kicad_sch     # only lib_symbol_issues (library table), no errors
kicad-cli sch export pdf -o "../exports/Carnival Game schematics rev U3 (3 Unos) - everything.pdf" ../uno/carnival_uno.kicad_sch
```

## e10/ (rev E10: the whole game on one Manta M5P)

**Rev E10, 2026-11-24:** one BIGTREETECH Manta M5P V1.0 replaces the three Unos, both LM2596 bucks, the 1k limit-switch resistors, the plate dividers and the troubleshooting LEDs (the board has its own power, fan and heater LEDs). 12 V brick -> 4 A fuse -> 1N5822 (anode on the fuse side) -> **DCIN +**, brick - -> **DCIN -**: the M5P has no reverse protection, so the diode and fuse are not optional. The TMC2209s sit in the board's Motor1 / Motor2 sockets (UART jumper, driver power on **VBB**, never HV; VUSB jumper off), so only the motor plugs are wired: **M1 / M2**. Limit switches wired NC (C to the middle GND pin, NC to the signal, 5 V pin empty, no resistor) on **MIN1-MIN4** = PD3 / PD2 / PC3 / PC2. LCD on **EXP1** (RS PD6, E PB3, D4-D7 PB5 PB4 PB7 PB6; VDD = EXP1-10, VSS + RW + K = EXP1-9; 10k pot on V0, 330R on the backlight). Five buttons on **EXP2** pins 3-7 (PB8 PB9 PC10 PB15 PC12) to EXP2-9; **never EXP2-8, it is the MCU reset**. WS2812B strips on **RGB1 / RGB2** (PC11 / PC14) through 330R, 5 V from the board's own rail (TPS5450, 5 A), 1000 uF at each strip input. Pressure plates on **TH0 / TH1** (PA1 / PA2), plate between the pin and GND only: the board's 4.7k pull-up to 3.3 V is the divider, so recalibrate the threshold. U3 had no buzzer or MP3 module, so E10 has none (the plan note's FAN1 / EXP1-1 rows are dropped). Same wire colours as above. Plan of record: the note *Carnival Game - Rev E10 Manta M5P* in the Citadel vault.

`generator/gen_e10.py` writes the sheet and `generator/expected_e10.json` (a hand edit is overwritten, same rule as `full/`); `generator/test_e10.py` checks every pin-table row as a net in that json, the exported netlist against it, that no Uno / LM2596 / 1k / plate-divider part is left, that EXP2-8 is alone, that net labels sit on stubs and that the title says rev E10:

```bash
cd generator && python3 gen_e10.py ../e10
python3 -m unittest -v test_e10
kicad-cli sch erc --severity-all -o /tmp/erc.txt ../e10/carnival_e10.kicad_sch     # only lib_symbol_issues (library table), no errors
kicad-cli sch export pdf -o "../exports/Carnival Game schematics rev E10 (one Manta M5P) - everything.pdf" ../e10/carnival_e10.kicad_sch
python3 booklet_e10.py      # the LEGO-style wiring booklet: ../exports/Carnival rev E10 wiring booklet.pdf (11 pages; needs rsvg-convert, gs optional)
```

The booklet draws every plug on the real M5P render (`generator/booklet_img/`, BTT's picture). The port positions were checked with a marker render; the RGB1 / RGB2 pin order (5V, DIN, GND, left to right) comes from the plan note, not from the board's silkscreen: meter it before the first strip (booklet page 11).

**Firmware for the M5P:** `firmware/m5p/carnival` is the one sketch (the three Uno sketches merged; `firmware/uno/` stays as the fallback until it has run the game on the bench), and `firmware/m5p/port_check` jogs each driver socket M1-M5 and shows the switches, plates and buttons on the LCD (and over USB, when there is a host). Build with `arduino-cli compile --fqbn STMicroelectronics:stm32:GenG0:pnum=GENERIC_G0B1RETX,usb=CDCgen --build-property build.flash_offset=0x2000 firmware/m5p/carnival` (core `STMicroelectronics:stm32`, Adafruit NeoPixel, LiquidCrystal); `make -C firmware/m5p/sim` runs it on the host. Flash from the **MCU-Card** SD slot (not SOC-Card): copy the build's `.bin` to the root of a FAT32 micro-SD as `firmware.bin`, insert it, power up or tap RESET; BTT's bootloader flashes it and renames it `FIRMWARE.CUR`. The 0x2000 offset is that bootloader's 8 KiB. **No DFU or USB console from a computer:** the board's USB-C reaches only the CH340 (wired to the CB1/CM4 console pins, slide switch SW2) or the CM4's own USB; the MCU's USB (PA11/PA12) goes only to the on-board FE1.1S hub, whose host is the CB1/CM4 socket (BTT schematic p.3). Without a CB1 the LCD is the console. Run `port_check` first, on day 1, before wiring the game.

**Control the M5P from a laptop over USB:** open the board's USB serial port at 115200 (the Arduino serial monitor, `screen`, any terminal; send a newline after a line). It answers only a key, never on its own, so an unplugged or unread port cannot slow the game. `h` lists the keys: `d` prints the screen, the game and the track length, then per track the HOME and END switches (`hit` or `-`), the position out of its maximum in game steps, whether it has homed, and its motion (`F` `R` moving, `H` homing, `-` stopped, `X` stopped on a switch, `E` homing failed); `r` re-homes; `m1 20000` moves track 1 to that step position at the current game speed (clamped to 0 to its maximum, `m2` on a two-track build; only on the menu, attract, sleep or admin screens, never in a game, a win or the return home); `x` is the STOP button; `f` FORWARD; `w` and `e` SLOWER and FASTER; `1` and `2` a plate press; `a` the admin panel; `t` the light test. The next game returns the carriage to 0 first, so after an `m` move nothing needs re-homing.
