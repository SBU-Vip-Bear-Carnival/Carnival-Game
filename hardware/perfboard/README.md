# Perfboard build — rev E.6, one board per component

Lionel's ask (2026-10-07), verbatim: *"i want to create everything in to perfboards,
i want each compoment to get its own perfboard, and use as as many female headers
as posible, esp for parts like motordrivers that blow up and break easly."*

So this guide splits the machine into **twelve small boards instead of four big
ones**: one per component, every module socketed in female headers so a dead part
pulls straight out, and every signal wire lands in a female header socket.
*(The lazier four-board layout from 2026-10-06 is still in git history if you want
it back — `git log -- hardware/perfboard/README.md`.)*

Every connection below comes from the rev E.6 net list
(`../kicad-bench/generator/expected_full.json`), so the boards and the schematic
match. Tick each line as you solder it.

**Why the boards are built in this order:** three TMC2209s died on the bench rig.
Each board gets a DMM check **before** anything expensive plugs into it, and **no
driver goes into a socket until its VM supply has measured right with the caps
fitted.**

---

## Hole-level layouts (rev E.9)

Hole-by-hole pictures for every board, one per design:
[B3](layouts/B3.svg) · [B5](layouts/B5.svg) · [B6](layouts/B6.svg) · [B7](layouts/B7.svg) · [B8](layouts/B8.svg) ·
[B9](layouts/B9.svg) · [B10](layouts/B10.svg) · [B11](layouts/B11.svg) · [B12](layouts/B12.svg)

- **Header rule:** boards are female, plugs are male. Everything that plugs in has male pins.
- **Rails:** row 0 is the supply rail, row 2 is GND, both bare bus wire on the underside (the rails team solders them). Parts whose leg goes to a rail put that leg in the rail row.
- **Board size:** a design uses 4×6 cm (14×20 holes) when it fits in either orientation. Otherwise 5×7 cm (18×24). B5 is 7×9 cm (25×20). The drawing prints the size and why, when it isn't 4×6 cm.
- **Regenerate:** `python3 gen_perfboards.py ../../perfboard/layouts` from `hardware/kicad-bench/generator`.
- **Check:** `python3 check_perfboards.py` (every board), or `python3 check_perfboards.py --board B6-T1` (one board).

Corrections to the prose below this section:

- B1 and B2 belong to the rails team. They have no layout here.
- B5 is a shield that plugs **onto** the GIGA. The GIGA's headers are female and it has no pins underneath, so B5's pins point down into them.
- E.8: R21/R22 and all three lights per driver (VM yellow R17/D10, R18/D11; EN green R23/D14, R24/D15; DIAG red R25/D16, R26/D17) are on B3, the one motor-driver board. B10 keeps 3V3, STATUS and FAULT.
- Strip data comes straight from the GIGA's own D13/D12 sockets.
- B6, B8 and B9 are each built twice.

---

## The rules that make it swappable

1. **Everything that can die sits in female headers.** TMC2209s, the XL4015 buck,
   the MP3 module, the LCD, and the GIGA itself. Swap a blown driver in ten
   seconds, no soldering.
2. **Every signal wire lands in a female header.** Board edges carry 0.1″ female
   header sockets; the loom between boards is **male-to-male Dupont jumpers**.
3. **Power is the one exception: screw terminals, not headers.** +12 V, +5 V and
   GND carrying motor/strip current (up to ~2 A) go on screw terminals with
   20–22 AWG — a loose Dupont in the VM path is exactly how a driver dies.
4. **Motor outputs: 1×4 female header** (under 1 A per coil — safe, and the motor
   unplugs).
5. Join boards only with terminals/headers, never soldered flying leads, so any
   board can be lifted out and tested alone.

## The twelve boards

| # | Board | What's on it | Build after |
|---|---|---|---|
| **B1** | Power in & protection | 12 V jack, switch, fuse, polarity diode, TVS, bulk cap, VSENSE divider, 12 V LED | first |
| **B2** | 5 V buck | XL4015 **socketed**, output caps, 5 V LED | after B1 |
| **B3** | Driver 1 | TMC2209 **socketed**, wire links JP3/JP4 (no diodes, rev E.9), caps, VM LED, motor 1 header | last |
| **B4** | Driver 2 | identical to B3 (track 2 parts) | last |
| **B5** | GIGA carrier | the GIGA **socketed** on shield-footprint headers, every signal broken out to female edge headers | after B1 |
| **B6** | Limit-switch filters | 4 × (1k + 100 nF) RC filters + switch headers | with B5 |
| **B7** | Panel buttons | 5 × debounce caps + button headers | with B6 |
| **B8** | Pressure plates | 2 × 10k dividers + 100 nF + plate headers | with B6 |
| **B9** | LED strips | 2 × 330 Ω data resistors, 2 × 1000 µF bulk caps, strip headers | with B5 |
| **B10** | Indicator LEDs | STATUS / FAULT / 3V3 LEDs + resistors | with B6 |
| **B11** | MP3 player | MP3-TF-16P **socketed**, its caps, serial resistors, speaker terminals | with B5 |
| **B12** | LCD | LCD **socketed** on 1×16 header, contrast pot, backlight resistor, C18 | with B5 |

## Shopping list (rev E.6, twelve-board cut)

| Qty | Part | Refs |
|---|---|---|
| 2 | **1×8 female headers — TMC2209 sockets** | U1, U4 (4 strips total) |
| 1 | **1×16 female header — LCD socket** | DS1 |
| 2 | **1×8 female headers — MP3 socket** | U5 |
| 1–2 | **1×4 female header — buck module socket** (match your XL4015's pin count) | U2 |
| 1 | **shield-footprint female header set — GIGA socket** (cut from 1×40 strips) | A1 |
| ~12 | **1×40 breakaway female header strips** — cut to length for every board edge, motor, strip, button, switch, plate and signal breakout | all boards |
| 6 | **2-pin screw terminals** | 12 V out, GND out (B1); 12 V in (B2); 12 V + GND in (B3, B4) |
| 3 | **3-pin screw terminal or 1×3 header** | 5 V out (B2), speaker (B11) — speaker can be header, it's audio level |
| 1 | 470 µF 25 V electrolytic | C9 |
| 2 | 100 µF 25 V electrolytic | C1, C5 |
| 1 | 100 µF 10 V (or higher) electrolytic | C16 |
| 2 | 1000 µF 10 V (or higher) electrolytic | C4, C8 |
| 1 | 10 µF electrolytic or ceramic, 10 V+ | C2 |
| 17 | **100 nF 50 V X7R ceramic** | C10–C15, C17–C27 |
| 2 | 100 nF ceramic (any voltage ≥10 V) | C6, C7 |
| 1 | 1N5822 Schottky | D1 |
| 1 | P6KE15A TVS | D2 |
| 0 | P6KE18A TVS | optional, add later (was D5, D6) |
| 2 | solid wire link | JP3, JP4 |
| 1 | resettable PTC fuse, ~4 A hold | F1 |
| 1 | rocker switch, 5 A+ | SW10 |
| 1 | XL4015 buck module | U2 |
| 7 | 1k | R3, R8, R9, R10, R11, R12, R15 |
| 3 | 330 Ω | R1, R2, R13 |
| 3 | 10k | R4, R5, R7 |
| 1 | 100k | R6 |
| 3 | 4.7k | R14, R17, R18 |
| 3 | 470 Ω | R16, R19, R20 |
| 1 | 10k pot | RV1 |
| 5 | green ×3, yellow ×2 LEDs | D7–D11 |
| 2 | red LEDs | D12, D13 |
| 1 | Arduino GIGA R1 (the controller itself) | A1 |
| 1 | MP3-TF-16P module | U5 |
| 1 | 1602/2004 LCD (whatever's on hand) | DS1 |
| 1 | speaker, 4–8 Ω | LS1 |
| 1 | 5.5×2.1 mm DC jack | PS1 |
| 4 | limit switches (NC) | SW6–SW9 |
| 5 | panel buttons | SW1–SW5 |
| 2 | NEMA 17 steppers (already owned) | M1, M2 |
| 2 | 1×3 headers — strip connectors (+5V · DIN · GND) | J1, J2 |
| 1 | 2-pin header or screw terminal — 5 V output | J3 |
| 2 | pressure plates (TPU, already built) | PP1, PP2 |
| — | perfboard scraps (12 boards, most tiny), 20–22 AWG, male-to-male Dupont jumpers ×~30 | |

## Polarity: check every one before soldering

- **Electrolytic caps:** the stripe is **minus** and goes to **GND**. Every electrolytic here has its minus on GND.
- **1N5822 / P6KE TVS:** the band is the **cathode (K)**. D1: the band faces the load (the +12 V side). D2: the band to the rail, the other end to GND. D3/D4/D5/D6 are gone since rev E.9: JP3/JP4 are wire links (a bare wire, no polarity).
- **LEDs:** the long leg is the anode (+), toward the resistor. The flat side / short leg goes to GND.
- **Sockets:** mark the **EN** end and the **VM** end of each driver socket, the **IN/OUT** ends of the buck, and pin 1 of the LCD/MP3 sockets with a marker before anything goes in. A module plugged in backwards dies instantly.

---

## B1 — Power in & protection (build first)

```
 12V jack (PS1) ─ SW10 ─ F1 ─ D1 ─┬──────────┬──────┬────── +12V out (screw terminal)
                    (band→) │          │      │
                           D2         C9    C10    R6 100k ─┬─ VSENSE (1×3 header → GIGA A2)
                          P6KE15A   470µF  100nF            R7 10k
                            │          │      │             │
 GND ───────────────────────┴──────────┴──────┴─────────────┴── GND out (screw terminal)
 +12V ─ R14 4.7k ─ D7 green ─ GND        (12 V rail LED)
```

**Solder checklist**
- [ ] jack + → SW10 pin 1; SW10 pin 2 → F1; F1 → D1 anode
- [ ] **+12V node:** D1 cathode, D2 cathode, C9 +, C10, R6, R14, +12V screw terminal
- [ ] **GND:** jack −, D2 anode, C9 −, C10, R7, D7 cathode, GND screw terminal
- [ ] R6 → R7 junction → VSENSE pin on the 1×3 header (with GND)
- [ ] R14 → D7 anode

**DMM bring-up (nothing else connected)**
1. Power off. Ω between +12V and GND: it should **climb** (the caps charging from
   the meter), not sit at 0 Ω. A steady 0 Ω is a short; find it before powering up.
2. Power on. **12 V LED lit.** +12V to GND reads **about 11.5 V** (12 V minus the
   0.4 V Schottky drop).
3. VSENSE reads about +12V ÷ 11 ≈ **1.05 V**.
4. Power off.

## B2 — 5 V buck (socketed XL4015)

```
 +12V in (screw) ─┬─ U2 socket: IN+ IN− OUT− OUT+   (match your module's pinout)
                  │   C2 10µF across OUT+/OUT−, C11 100nF across OUT+/OUT−
 GND in  (screw) ─┴─ +5V out (screw = J3 role)   GND out (screw)
 +5V ─ R15 1k ─ D8 green ─ GND          (5 V rail LED)
```

**DMM bring-up (nothing on +5V yet)**
1. Power off. Ω +5V↔GND: climbs, not 0 Ω.
2. Power on (B1 feeding it). **Set the buck to 5.0 V with its pot, now**, before
   anything is plugged into +5V. 5 V LED lit, +5V reads 4.9–5.1 V.
3. Power off.

Superseded by the B3 layout drawing (both drivers on one 24×18 board, rev E.8).

## B3 — Driver 1 (do one track, prove it, then copy for B4)

```
 +12V in (screw) ── JP3 wire link     ──┬────────┬─────────────────┬──── VM pin of U1 socket
                                       C1      C12               R17 4.7k
                                     100µF   100nF                │
                                       │        │                D10 yellow
 GND in (screw) ────────────────────────┴────────┴─────────────────┴──── GND pins of U1 (both)
 +3V3 (from B5 edge header) ── VIO pin of U1 ── C14 100nF ── GND
 Signal edge (1×6 female): 3V3 · STEP · DIR · EN · GND · spare
 Motor out (1×4 female): A1, A2, B1, B2 → U1 A1, A2, B1, B2 → motor M1
```

**Solder checklist, track 1 = B3 (track 2 = B4, identical parts: JP4, C5, C13,
R18, D11, C15, U4 socket, motor M2)**
- [ ] +12V → JP3 pin 2 (wire link, top side); JP3 pin 1 = **VM1**
- [ ] **VM1 node:** JP3 pin 1, C1 +, C12, R17, U1 **VM** pin
- [ ] **GND:** C1 −, C12, D10 cathode, C14, U1 GND (motor side), U1 GND (logic side), U1 **MS1** and **MS2** (1/8 microstep)
- [ ] R17 → D10 anode
- [ ] **+3V3:** U1 **VIO** pin, C14
- [ ] Signal edge: U1 STEP ← **D53**, DIR ← **D51**, EN ← **D44** (track 2: D49, D47, D46)
- [ ] Rev E.11 motor current over UART: one flying Dupont wire from GIGA **D18 (TX1)** to U1 **RX** (4th pin from EN, PDN_UART) (track 2: **D16 (TX2)** to U4 RX). Write-only, no resistor. B3 has no free path for it, so it is not on the layout drawing.
- [ ] motor header → U1 **A1, A2, B1, B2** (coil A = black + green, coil B = red + blue)
- [ ] fit C1 and C12 **right next to** the VM pin, with short leads; that's where they do their job

**DMM bring-up: NO driver in the socket yet**
1. Power off, motor plugged into its header. Ω at the socket pins: **A1↔A2 ≈ 20 Ω,
   B1↔B2 ≈ 20 Ω, A1↔B1 = OL.**
2. Ω from the motor's metal case to GND: **OL.**
3. Power on (B1 + B2 connected, GIGA on USB via B5). **VM1 LED lit.** At the empty
   socket: **VM → GND ≈ 11 V**, VIO → GND = **3.3 V**.
4. Power **off**. Wait for the VM LED to go dark (the caps have drained).
5. **Only now** insert the driver: EN end to EN, VM end to VM, matching your marker.
6. Flash `tests/test_track_bounce` (it drives EN1 on D44 and EN2 on D46 LOW at
   startup), then power on the 12 V. The **shaft should lock immediately.** If it
   doesn't, measure EN at the socket: it must read 0 V. Vref on the pot: 0.5–1.2 V.
7. Click both limit switches to arm it, and it should run.

**Never** plug or unplug a motor or a driver with the 12 V on. Power-up: USB first,
then 12 V. Power-down: 12 V first.

## B5 — GIGA carrier (the controller is a socket too)

- [ ] Seat the GIGA on **shield-footprint female headers** — the same footprint a
  Mega shield uses. Nothing on the GIGA is soldered; lift it out to reflash or swap.
- [ ] Break every used pin out to a female edge header, grouped the way the loom
  runs: `D51/D53/D44` (driver 1), `D47/D49/D46` (driver 2), `D23/D25` and
  `D27/D29` (limits), `D35/D37/D39/D41/D43` (buttons), `D13/D12` (strips),
  `D1/D0` (MP3), `A0/A1` (plates), `A2` (VSENSE), `D34/D36` (status LEDs),
  `D22/D24/D26/D28/D30/D32` (LCD), `3V3`, `GND`, `VIN`.
- [ ] VIN ← +12 V (from B1's screw terminal, via 20–22 AWG), GND common.
- [ ] ⚠ Nothing is on pin 13 in rev E.6 — leave it that way (the V1 defect).

**DMM bring-up:** power off, Ω from VIN to GND at the carrier: climbs. USB only,
no 12 V: every edge header reads what it should against GND (GND headers = 0 Ω).

## B6 — Limit-switch filters

Each line: GIGA pin → (100 nF to GND, sitting on the GIGA side) → 1k → switch → GND.

- [ ] D25 → C19 → GND; D25 → R9 1k → header: switch SW6 Track 1 HOME (NC)
- [ ] D23 → C20 → GND; D23 → R10 1k → header: switch SW7 Track 1 END (NC)
- [ ] D29 → C21 → GND; D29 → R11 1k → header: switch SW8 Track 2 HOME (NC)
- [ ] D27 → C22 → GND; D27 → R12 1k → header: switch SW9 Track 2 END (NC)

**DMM bring-up:** Ω from each limit pin to GND with the switch at rest = **about
1 kΩ** (NC closed through the 1k); press the switch and it goes **OL**.

## B7 — Panel buttons

Each button (SW1–SW5): one side to the GIGA pin, other side to GND; its 100 nF
cap pin → GND. Buttons mount on the panel — end each pair in a 1×2 female header
and run Dupont out.

- [ ] D43 FORWARD SW1 + C23 · D41 STOP SW2 + C24 · D39 SLOWER SW3 + C25 · D37 FASTER SW4 + C26 · D35 REVERSE SW5 + C27

## B8 — Pressure plates (3.3 V, never 5 V: the GIGA's analog pins are 3.3 V max)

- [ ] 3V3 → R4 10k → A0 → plate 1 header (PP1) → GND; C6 100 nF from A0 to GND
- [ ] 3V3 → R5 10k → A1 → plate 2 header (PP2) → GND; C7 100 nF from A1 to GND

**Re-measure `PRESSURE_THRESHOLD` whenever the plate material changes.** TPU and
PLA do not read the same, and the threshold is not transferable between them.

## B9 — LED strips (+5V and GND come from B2's screw terminals, never from the GIGA's 5V pin)

- [ ] D13 → R1 330 Ω → strip 1 header J1 DIN (1×3: +5V · DIN · GND); C4 1000 µF across J1's +5V/GND
- [ ] D12 → R13 330 Ω → strip 2 header J2 DIN; C8 1000 µF across J2's +5V/GND

## B10 — Indicator LEDs

- [ ] D34 → R19 470 Ω → red LED (STATUS) → GND
- [ ] D36 → R20 470 Ω → red LED (FAULT) → GND
- [ ] 3V3 → R16 470 Ω → green LED D9 (3V3) → GND
- [ ] If the LEDs mount on the panel, end the board in 1×2 female headers and run
  Dupont to the panel LEDs — they become swappable too.

## B11 — MP3 player (socketed)

- [ ] MP3-TF-16P (U5) into **2 × 1×8 female sockets**: VCC → +5V, GND → GND, **C16 100 µF
  + C17 100 nF across VCC/GND right at the socket**
- [ ] D1/TX0 → R3 1k → U5 RX; U5 TX → R8 1k → D0/RX0
- [ ] SPK1/SPK2 → speaker (LS1) header
- [ ] Track numbers are the filenames on the card: `0009.mp3` is track 9. The list
  lives in [`firmware/carnival/src/hardware/audio.h`](../../firmware/carnival/src/hardware/audio.h).

## B12 — LCD (socketed)

- [ ] LCD (DS1) into the **1×16 female socket**: VSS → GND, VDD → +5V, **C18 100 nF between
  VDD and VSS right at the socket**; RW → GND
- [ ] RV1 10k: ends to +5V/GND, wiper → V0
- [ ] +5V → R2 330 Ω → A (backlight), K → GND
- [ ] RS ← D22, E ← D24, D4 ← D26, D5 ← D28, D6 ← D30, D7 ← D32 (D0–D3 unused)

---

## The loom — what joins to what

| From | To | Carries | Wire |
|---|---|---|---|
| B1 +12V/GND (screw) | B2 12V in (screw) | 12 V feed | 20–22 AWG |
| B1 +12V/GND (screw) | B3, B4 12V in (screw) | motor power | 20–22 AWG |
| B1 +12V/GND (screw) | B5 VIN/GND (screw) | controller power | 20–22 AWG |
| B1 VSENSE header | B5 A2 header | 12 V monitor | Dupont |
| B2 +5V/GND (screw) | B9, B11, B12 (screw/header) | strip + module power | 20–22 AWG |
| B5 edge headers | B3, B4, B6, B7, B8, B9, B10, B11, B12 | every signal | male-to-male Dupont |
| B5 3V3/GND headers | B3, B4 VIO, B8, B10 | 3.3 V logic | Dupont |

**Bring-up order:** B1 → B2 → B5 (USB only) → B6–B12 with the DMM → B3, B4 last,
one at a time. Same lesson as always: nothing expensive gets powered before the
rails have measured right.

**Vibration note:** this goes in a cabinet that gets stood on. Female headers and
Dupont friction-fit are fine on the bench — in the cabinet, put a dab of hot glue
or a zip tie on every connector that carries power, or the walk home is a loose VM
wire and another dead driver.

When all twelve boards pass their checks and the full game runs on them, the
design is proven: then update the shield PCB (`../kicad-bench/shield/`) to rev E.6.

## Build-step booklets

One PDF per board, LEGO style: a cover with the finished board, the parts list and the tools, then one step per page in soldering order (sockets and headers, resistors, diodes, capacitors, LEDs, flip the board, then the wires one net at a time, drawn from the underside). B3 is the pilot.

    cd hardware/kicad-bench/generator
    python3 gen_build_steps.py "$HOME/Downloads/Carnival build steps B3" --only B3

The steps come from the same `perf_bN.py` board files as the layouts, so a booklet can't drift from its drawing.

## Underside wires are routed (Unit 11)

The `b.run(...)` calls in `perf_bN.py` are the connectivity spec: they say which pins join. `trace_opt.py` re-cuts those runs into the fewest bent wires, with at most 2 wires in any hole and never more total length than the hand layout. The drawings and booklets show the routed wires, not the hand-written ones.

Each wire in the booklet is one bent wire, cut to length, bent along the drawn path and soldered at every dot its line lists.

To see the numbers, run `python3 trace_report.py` from `hardware/kicad-bench/generator`.
