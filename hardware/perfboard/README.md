# Perfboard build — rev E.6

Build everything on perfboard first, prove it on the bench, and only then move to the PCB (`../kicad-bench/shield/`).
Every connection below comes from the rev E.6 net list (`../kicad-bench/generator/expected_full.json`), so the boards and the schematic match. Tick each line as you solder it.

**Why the boards are built in this order:** three TMC2209s died on the bench rig. Each board gets a DMM check **before** anything expensive plugs into it, and **no driver goes into a socket until its VM supply has measured right with the caps fitted.**

## The four boards

| Board | What's on it | Size (approx.) |
|---|---|---|
| **1. Power** | 12 V jack, switch, fuse, polarity diode, TVS, bulk caps, 12 V monitor divider, buck to 5 V, rail LEDs | 7 × 9 cm |
| **2. Drivers** | two TMC2209 sockets, each with its own back-feed diode, TVS, caps and VM LED; two motor headers | 7 × 9 cm |
| **3. GIGA I/O** | everything that sits between the GIGA's pins and the outside world: limit-switch RC filters, button caps, LED-strip data resistors, MP3 serial resistors, plate dividers, STATUS/FAULT LEDs | 5 × 7 cm |
| **4. Panel** | LCD contrast pot and backlight resistor, MP3 module with its caps, speaker | on the panel itself |

Join the boards with screw terminals or JST/Dupont headers, never soldered flying leads, so any board can be lifted out and tested alone.
**Power wiring:** 12 V, VM and GND carry up to ~2 A with both motors running. Use 20–22 AWG wire or a solder-filled trace for those, never a single thin jumper.

## Shopping list (rev E.6)

| Qty | Part | Refs |
|---|---|---|
| 1 | 470 µF 25 V electrolytic | C9 |
| 2 | 100 µF 25 V electrolytic | C1, C5 |
| 1 | 100 µF 10 V (or higher) electrolytic | C16 |
| 2 | 1000 µF 10 V (or higher) electrolytic | C4, C8 |
| 1 | 10 µF electrolytic or ceramic, 10 V+ | C2 |
| 17 | **100 nF 50 V X7R ceramic** | C10–C15, C17–C27 |
| 2 | 100 nF ceramic (any voltage ≥10 V) | C6, C7 |
| 3 | 1N5822 Schottky | D1, D3, D4 |
| 1 | P6KE15A TVS | D2 |
| 2 | P6KE18A TVS | D5, D6 |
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
| 2 | 1×8 female headers per driver (4 total) | U1, U4 sockets |
| — | screw terminals / JST headers, perfboard ×3, 20–22 AWG wire | |

## Polarity: check every one before soldering

- **Electrolytic caps:** the stripe is **minus** and goes to **GND**. Every electrolytic on these boards has its minus on GND.
- **1N5822 / P6KE TVS:** the band is the **cathode (K)**. D1/D3/D4: the band faces the load (+12 V / VM side). D2/D5/D6: the band goes to the rail, the other end to GND.
- **LEDs:** the long leg is the anode (+), toward the resistor. The flat side / short leg goes to GND.
- **TMC2209 sockets:** mark the **EN** end and the **VM** end on the board with a marker before the driver ever goes in. A driver plugged in backwards dies instantly.

---

## Board 1 — Power

```
 12V jack ─ SW10 ─ F1 ─ D1 ─┬──────────┬──────┬──────┬────── +12V out (to drivers, GIGA VIN)
                    (band→) │          │      │      │
                           D2         C9    C10    R6 100k ─┬─ VSENSE (to GIGA A2)
                          P6KE15A   470µF  100nF            R7 10k
                            │          │      │             │
 GND ───────────────────────┴──────────┴──────┴─────────────┴── GND out
 +12V → U2 buck IN+ / IN−;  OUT+ = +5V ─┬─ C2 10µF ─┬─ C11 100nF ─── +5V out (J3)
 rail LEDs: +12V─R14 4.7k─D7 green─GND   +5V─R15 1k─D8 green─GND
```

**Solder checklist**
- [ ] jack + → SW10 pin 1; SW10 pin 2 → F1; F1 → D1 anode
- [ ] **+12V node:** D1 cathode, D2 cathode, C9 +, C10, R6, R14, U2 IN+, the +12V output terminal
- [ ] **GND:** jack −, D2 anode, C9 −, C10, R7, D7 cathode, D8 cathode, U2 IN− and OUT−, C2 −, C11, GND output terminal
- [ ] R6 → R7 junction → VSENSE wire (to GIGA A2)
- [ ] **+5V node:** U2 OUT+, C2 +, C11, R15, J3 pin 1 (+5V out)
- [ ] R14 → D7 anode; R15 → D8 anode

**DMM bring-up (nothing else connected)**
1. Power off. Ω between +12V and GND: it should **climb** (the caps charging from the meter), not sit at 0 Ω. A steady 0 Ω is a short; find it before powering up.
2. Power on. The **12V LED is lit.** +12V to GND reads **about 11.5 V** (12 V minus the 0.4 V Schottky drop).
3. **Set the buck to 5.0 V now**, with its pot, before anything is plugged into +5V. **5V LED lit**, +5V reads 4.9–5.1 V.
4. VSENSE reads about +12V ÷ 11 ≈ **1.05 V**.
5. Power off.

---

## Board 2 — Drivers (do one track, prove it, then copy for the other)

```
 +12V in ── D3 1N5822 (band→) ──┬────────┬────────┬────────┬──── VM pin of U1 socket
                                C1      C12       D5      R17 4.7k
                              100µF   100nF   P6KE18A      │
                                │        │   (band up)    D10 yellow
 GND ───────────────────────────┴────────┴────────┴────────┴──── GND pins of U1 (both)
 +3V3 (from GIGA 3V3) ── VIO pin of U1 ── C14 100nF ── GND
 Motor header: A1, A2, B1, B2 → U1 A1, A2, B1, B2
```

**Solder checklist, track 1 (track 2 identical: D4, C5, C13, D6, R18, D11, C15, U4)**
- [ ] +12V → D3 anode; D3 cathode = **VM1**
- [ ] **VM1 node:** D3 cathode, C1 +, C12, D5 cathode, R17, U1 **VM** pin
- [ ] **GND:** C1 −, C12, D5 anode, D10 cathode, C14, U1 GND (motor side), U1 GND (logic side), U1 **MS1** and **MS2** (1/8 microstep)
- [ ] R17 → D10 anode
- [ ] **+3V3:** U1 **VIO** pin, C14
- [ ] U1 STEP ← GIGA **D53**, DIR ← **D51**, EN ← **D31** (track 2: D49, D47, D33)
- [ ] motor header → U1 **A1, A2, B1, B2** (coil A = black + green, coil B = red + blue)
- [ ] fit C1 and C12 **right next to** the VM pin, with short leads; that's where they do their job

**DMM bring-up: NO driver in the socket yet**
1. Power off, motor plugged into its header. Ω at the socket pins: **A1↔A2 ≈ 20 Ω, B1↔B2 ≈ 20 Ω, A1↔B1 = OL.**
2. Ω from the motor's metal case to GND: **OL.**
3. Power on (board 1 connected). **VM1 LED lit.** At the empty socket: **VM → GND ≈ 11 V**, VIO → GND = **3.3 V** (GIGA plugged in by USB).
4. Power **off**. Wait for the VM LED to go dark (the caps have drained).
5. **Only now** insert the driver: EN end to EN, VM end to VM, matching your marker.
6. Flash `tests/test_track_bounce` (it drives EN1 on D31 and EN2 on D33 LOW at startup), then power on the 12 V. The **shaft should lock immediately.** If it doesn't, measure EN at the socket: it must read 0 V. Vref on the pot: 0.5–1.2 V.
7. Click both limit switches to arm it, and it should run.

**Never** plug or unplug a motor or a driver with the 12 V on. Power-up: USB first, then 12 V. Power-down: 12 V first.

---

## Board 3 — GIGA I/O

Each line is: GIGA pin → part(s) on this board → where it goes.

**Limit switches (RC filter: the 100 nF sits on the GIGA side of the 1k)**
- [ ] D25 → C19 → GND; D25 → R9 1k → switch Track 1 HOME (NC); switch C → GND
- [ ] D23 → C20 → GND; D23 → R10 1k → switch Track 1 END (NC); switch C → GND
- [ ] D29 → C21 → GND; D29 → R11 1k → switch Track 2 HOME (NC); switch C → GND
- [ ] D27 → C22 → GND; D27 → R12 1k → switch Track 2 END (NC); switch C → GND

**Buttons (each button: one side to the pin, other side to GND; cap pin → GND)**
- [ ] D43 FORWARD + C23 · D41 STOP + C24 · D39 SLOWER + C25 · D37 FASTER + C26 · D35 REVERSE + C27

**LED strips** (+5V and GND come from board 1, never from the GIGA's 5V pin)
- [ ] D13 → R1 330 Ω → strip 1 DIN; C4 1000 µF across strip 1's +5V/GND **at the strip connector**
- [ ] D12 → R13 330 Ω → strip 2 DIN; C8 1000 µF across strip 2's +5V/GND

**MP3 serial**
- [ ] D1/TX0 → R3 1k → MP3 RX; MP3 TX → R8 1k → D0/RX0

**Pressure plates** (3.3 V, never 5 V: the GIGA's analog pins are 3.3 V max)
- [ ] 3V3 → R4 10k → A0 → plate 1 → GND; C6 100 nF from A0 to GND
- [ ] 3V3 → R5 10k → A1 → plate 2 → GND; C7 100 nF from A1 to GND

**Status LEDs**
- [ ] D34 → R19 470 Ω → red LED (STATUS) → GND
- [ ] D36 → R20 470 Ω → red LED (FAULT) → GND
- [ ] 3V3 → R16 470 Ω → green LED (3V3) → GND

**From board 1:** VSENSE → A2, +12V → GIGA **VIN**, GND → GIGA GND.

**DMM bring-up:** power off, Ω from each limit pin to GND with the switch at rest = **about 1 kΩ** (NC closed through the 1k); press the switch and it goes **OL**. Then flash `tests/test_track_bounce` and click each switch.

---

## Board 4 — Panel

- [ ] LCD: VSS → GND, VDD → +5V, **C18 100 nF between VDD and VSS right at the LCD**; RW → GND; RV1 10k: ends to +5V/GND, wiper → V0; +5V → R2 330 Ω → A (backlight), K → GND
- [ ] LCD RS ← D22, E ← D24, D4 ← D26, D5 ← D28, D6 ← D30, D7 ← D32 (D0–D3 unused)
- [ ] MP3-TF-16P: VCC → +5V, GND → GND, **C16 100 µF + C17 100 nF across VCC/GND right at the module**; SPK1/SPK2 → speaker

---

When all four boards pass their checks and the full game runs on them, the design is proven: then update the shield PCB (`../kicad-bench/shield/`) to rev E.6.
