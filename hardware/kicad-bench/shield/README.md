# GIGA shield PCB (rev A)

One board that plugs straight onto the GIGA's headers, the way a Pi HAT sits on a Raspberry Pi. Every GIGA pin passes through, and every off-board part plugs into a labelled connector. No jumper wires.

![3D view](renders/iso.jpg)

The shield is still rev E.5: it has none of the rev E.6 protection caps (C9-C27) or the rev E.8 driver status LEDs (D14-D17, R23-R26) or EN pull-ups R21 / R22.

| File | What it is |
|---|---|
| `carnival_shield.kicad_pcb` / `.kicad_pro` | The board. Open it in KiCad 10. |
| `carnival_shield_gerbers.zip` | Gerbers + drill file, ready to upload to JLCPCB/PCBWay (2 layers, 1.6 mm, 1 oz). |
| `renders/` | Top, bottom, 3D view, and the copper on each side. |
| `drc.rpt` | Last DRC: 0 errors, 0 unconnected. |

**Size:** 101.8 × 100.1 mm. The bottom 53 mm is the GIGA's own footprint, using the Mega header and hole positions from KiCad's `Arduino_Mega` template. The top 46.6 mm hangs past the GIGA's digital-header edge and holds the drivers and the power section. The GIGA's USB and audio ports are on the opposite short edge, so the overhang does not cover them. The Mega outline is drawn on `User.Drawings`, so you can see where the GIGA sits.

## What plugs in where

| Ref | Connector | Pins (as printed on the board) |
|---|---|---|
| J4 | 2-pin screw, 5.08 mm | 12 V PSU: +12V, GND |
| J5 | 2-pin screw | Rocker power switch: PSU+, SW OUT (a switch has no polarity) |
| J6 | 4-pin screw | XL4015 buck module: IN+, IN-, OUT+, OUT-. Set the module to **5.0 V before** connecting it. |
| J3 | JST-XH 2 | Spare 5 V out: +5V, GND |
| J1, J2 | JST-XH 3 | WS2812B strips 1 and 2: +5V, DIN, GND |
| J7, J8 | JST-XH 4 | Track 1 and 2 NEMA17: BLK (A1), GRN (A2), RED (B1), BLU (B2) |
| J9, J10 | JST-XH 4 | Track 1 and 2 limit switches: HOME, GND, END, GND. Wire each switch's **NC** pin to HOME/END and C to GND. |
| J11 | JST-XH 6 | Button panel: FWD, STOP, SLOWER, FASTER, REV, GND |
| J12 | 1×16 female, 2.54 mm | 16x2 LCD, pin 1 = VSS. Plug the LCD in, or run a 16-way ribbon. |
| J13 | JST-XH 4 | Pressure plates: PLATE1, GND, PLATE2, GND |
| J14 | JST-XH 2 | Speaker: SPK+, SPK- |
| U1, U4 | 2× 1×8 female, 12.7 mm apart | TMC2209 StepSticks. **EN/VM end toward the top edge** (as printed). |
| U5 | 2× 1×8 female, 18.0 mm apart | MP3-TF-16P, SD slot toward the LCD |

On-board parts: F1 PTC 4 A (MF-RG400), D1/D3/D4 1N5822, D2 P6KE15A, D5/D6 P6KE18A, C1/C5 100 µF 25 V, C4/C8 1000 µF 10 V, C2 10 µF 1206, R1/R2/R13 330 Ω, R3/R8–R12 1 kΩ, R4/R5/R7 10 kΩ, R6 100 kΩ, C6/C7 100 nF (all resistors and small caps 1206), RV1 10 k trimmer (Bourns 3266W).

**The GIGA headers are stacking headers** (long-leg female: 5× 1×8, 1× 1×10, 1× 2×18). Their legs go down into the GIGA and the sockets stay usable on top, so every GIGA pin is still reachable.

## Debug LEDs

A labelled column in the middle of the board (D7-D13). Each one lit means that part is alive:

| LED | Lit means | Dark means |
|---|---|---|
| 12V (green) | power reached the board past the switch, fuse and polarity diode | PSU off, switch off, fuse tripped (unplug 30 s), or the plug is reversed |
| 5V (green) | the buck is putting out 5 V | buck dead, not set, or not wired to J6 |
| 3V3 (green) | the GIGA is powered and its 3.3 V regulator is running | GIGA not powered |
| VM1 / VM2 (yellow) | that driver has motor power | with 12V lit: that driver's 1N5822 (D3/D4) is open. A faint glow with the power off means someone is pushing a carriage by hand |
| STATUS (red, D34) | firmware: set the pin HIGH | suggested use: blink once a second while `loop()` runs, so a frozen sketch shows |
| FAULT (red, D36) | firmware: set the pin HIGH | suggested use: homing timeout, or a low 12 V reading on A2 |

## The circuit is rev E.5

The nets are `generator/expected_shield.json`: the rev E.5 net list (E.4 plus the debug LEDs), frozen from `generator/expected_full.json` at commit 2ea80f0. The schematics moved on to rev E.6 (protection caps C9-C27, not on this board yet) and `gen5.py` rewrites `expected_full.json`, so the board reads its own frozen copy; bring the caps onto the shield by updating `expected_shield.json` on purpose. `generator/pcb_map.json` says which board pad stands in for each schematic pin. Off-board parts (motors, switches, LCD, plates, PSU, buck) become connector pins. `generator/check_pcb.py` checks two things:

1. Every GIGA signal lands on the header pad that **Arduino's own template** names for it. This is independent of the mapping script: mapping one button pin to the wrong pad makes it fail.
2. Every board pad carries exactly the net the schematic gives it.

The +12V, 5V and motor copper is sized for current: 2.0 mm on the 12 V path, 1.5 mm on +5V (3 A buck), 1.0 mm on the motor coils and VM, 0.3 mm on signals. GND is a pour on both sides, with thin routed GND traces under it so no ground pin depends on the pour alone.

## Rebuilding

```bash
generator/build_pcb.sh
```

This runs pin map → board → net check → Freerouting → GND pour → DRC. It keeps the first route that KiCad's DRC finds fully connected (Freerouting isn't deterministic, and its own "0 unrouted" was wrong once). The script header lists what it needs: KiCad 10, Java 21 and Freerouting 2.1.0. Positions live in `generator/pcb_layout.py`, so move a part there, not in KiCad, because a rebuild overwrites hand edits (same rule as the schematics).

## Check before ordering

- **MP3 row spacing** is 18.0 mm, taken from a measured community footprint ([asitwouldseem/kicad-dfplayermini](https://github.com/asitwouldseem/kicad-dfplayermini)). Clones vary, so measure yours with calipers.
- **Height over the GIGA:** through-hole legs poke ~2 mm out of the shield's underside. With standard 8.5 mm stacking headers that clears the GIGA's USB-A jack, but check with the real board before soldering J11/J13 (left edge).
- The pins still unconfirmed on hardware (Track 2 STEP 49 / DIR 47 / limits 29/27, LCD 22–32, MP3 on D0/D1) are copper here. If the bench moves one, change `expected_shield.json` (and the schematic generators) and rebuild, not the board by hand.
