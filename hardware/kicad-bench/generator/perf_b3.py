"""B3: both TMC2209 motor drivers on one 24 x 18 board (rev E.9, unit 9.2).

Driver 1 is the left 12 columns, driver 2 the right 12 (same layout, 12 holes apart). Each module
sits in two female sockets: the logic row at x=3 (driver 2: x=15) and the power row at x=8 (x=20),
rows 6-13. Above them the VM bus (row 4) carries the JP3/JP4 wire links, 100 uF and 100 nF between the
+12V rail (row 0) and the GND rail (row 2). The three lights per driver are here too: VM yellow,
EN green, DIAG red. DIAG has no fixed position in the repo's data, so it lands on a 1-hole socket
fed by a jumper from the module.
"""
from perf_common import Board

DESIGN = "B3"
TITLE = "Motor drivers 1 + 2"

BUILD_NOTE = (
    "Driver 1 is the left half (U1, motor M1), driver 2 the right half (U4, motor M2): same layout, "
    "12 holes apart. Thick wire (20 AWG solid, or two 22 AWG side by side) for: the +12V and GND rails, "
    "every VM run, the four coil runs to each motor header, and the GND run from the module's GND pin "
    "along row 7 and up column 4 (16) to the GND rail. No diodes: JP3/JP4 are plain wire links in the old D3/D4 holes, so check + and − on the 12V screw terminal before first power (backwards 12V kills both TMC2209s); never connect or disconnect a motor with power on. Optional TVS: P6KE18A, band toward VM, add later, in the empty holes (11,7)–(11,2) and (23,7)–(22,2) ((23,2) now holds the GND link). C1/C5 + leg in row 4. Press each TMC2209 into its sockets with EN "
    "and VM (printed on the module) over the top holes, row 6. If they don't line up, stop. Motor plug "
    "order is A2 · A1 · B1 · B2 from the top: a plug made for the old driver board (A1 · A2 · B1 · B2) "
    "runs the motor backwards, so swap its first two pins. DIAG is optional: a female-to-male jumper "
    "from the module's DIAG pin into the 1-hole socket marked U1 DIAG (U4 DIAG). With no jumper, the "
    "red LED stays dark. Check before trusting EN: with the GIGA's RESET held, the green LED must stay "
    "dark. A glow means the module pulls EN down against the 10k (R21/R22), so tell Lionel."
)

b = Board("B3", DESIGN, TITLE, 24, 18, {"+12V": (0, 0, 23), "GND": (2, 0, 23)}, build_note=BUILD_NOTE)

# 12V in: screw terminal on the right edge: + (23,0) on row 0, GND (23,1) linked to row 2
b.header(23, 0, loom="PWR12_B3", d="d", kind="SCREW", step=1, title="12V in")
b.run("GND", [(23, 1), (23, 2)])  # terminal GND pin to the end of the GND rail

# ---- driver 1 (left) ----
b.socket2("U1", {(3, 6): "8", (8, 6): "9", (3, 7): "7", (8, 7): "10", (3, 8): "6", (8, 8): "11", (3, 9): "5", (8, 9): "12", (3, 10): "4", (8, 10): "13", (3, 11): "3", (8, 11): "14", (3, 12): "2", (8, 12): "15", (3, 13): "1", (8, 13): "16"}, title="U1")
b.header(9, 8, part="M1", part_pins=['2', '1', '3', '4'], d="d", title="Motor M1")
b.part("C1", "CP", 5, 4, d="u", value="100uF 25V")
b.part("C12", "C", 7, 4, d="u", value="100nF 50V")
b.part("JP3", "JP", 9, 5, d="u", value="wire link")
b.header(2, 15, loom="DRV1", d="r", title="DRV1 loom")
b.part("C14", "C", 7, 15, d="d", value="100nF 50V")
b.part("D14", "LED", 1, 7, d="d", value="green", note="EN")
b.part("R23", "R", 1, 13, d="u", value="1k", rng="470R–2.2k", note="EN LED")
b.part("R21", "R", 0, 9, d="d", value="10k", note="EN pull-up")
b.part("R17", "R", 11, 8, d="d", value="4.7k", rng="3.3k–10k", note="VM LED")
b.part("D10", "LED", 11, 14, d="u", value="yellow", note="VM")
b.socket2("U1", {(9, 14): "17"}, title="U1 DIAG")
b.part("R25", "R", 10, 12, d="d", value="1k", rng="470R–2.2k", note="DIAG LED")
b.part("D16", "LED", 9, 17, d="u", value="red", note="DIAG")

# ---- driver 2 (right): driver 1 + 12 in x ----
b.socket2("U4", {(15, 6): "8", (20, 6): "9", (15, 7): "7", (20, 7): "10", (15, 8): "6", (20, 8): "11", (15, 9): "5", (20, 9): "12", (15, 10): "4", (20, 10): "13", (15, 11): "3", (20, 11): "14", (15, 12): "2", (20, 12): "15", (15, 13): "1", (20, 13): "16"}, title="U4")
b.header(21, 8, part="M2", part_pins=['2', '1', '3', '4'], d="d", title="Motor M2")
b.part("C5", "CP", 17, 4, d="u", value="100uF 25V")
b.part("C13", "C", 19, 4, d="u", value="100nF 50V")
b.part("JP4", "JP", 21, 5, d="u", value="wire link")
b.header(14, 15, loom="DRV2", d="r", title="DRV2 loom")
b.part("C15", "C", 19, 15, d="d", value="100nF 50V")
b.part("D15", "LED", 13, 7, d="d", value="green", note="EN")
b.part("R24", "R", 13, 13, d="u", value="1k", rng="470R–2.2k", note="EN LED")
b.part("R22", "R", 12, 9, d="d", value="10k", note="EN pull-up")
b.part("R18", "R", 23, 8, d="d", value="4.7k", rng="3.3k–10k", note="VM LED")
b.part("D11", "LED", 23, 14, d="u", value="yellow", note="VM")
b.socket2("U4", {(21, 14): "17"}, title="U4 DIAG")
b.part("R26", "R", 22, 12, d="d", value="1k", rng="470R–2.2k", note="DIAG LED")
b.part("D17", "LED", 21, 17, d="u", value="red", note="DIAG")

# ---- underside runs (the comment on each is the self-check: every hole it passes) ----
b.run("M1_A2", [(8, 8), (9, 8)])  # 8,8 U1.11=M1_A2 | 9,8 HDR:B3:M1:0=M1_A2
b.run("M1_A1", [(8, 9), (9, 9)])  # 8,9 U1.12=M1_A1 | 9,9 HDR:B3:M1:1=M1_A1
b.run("M1_B1", [(8, 10), (9, 10)])  # 8,10 U1.13=M1_B1 | 9,10 HDR:B3:M1:2=M1_B1
b.run("M1_B2", [(8, 11), (9, 11)])  # 8,11 U1.14=M1_B2 | 9,11 HDR:B3:M1:3=M1_B2
b.run("VM1", [(11, 7), (11, 4), (5, 4)])  # 11,7 empty (was D5.1) | 11,6 empty | 11,5 empty | 11,4 empty | 10,4 empty | 9,4 empty | 8,4 empty | 7,4 C12.1=VM1 | 6,4 empty | 5,4 C1.1=VM1
b.run("VM1", [(9, 5), (9, 4)])  # 9,5 JP3.1=VM1 | 9,4 empty
b.run("VM1", [(8, 4), (8, 6)])  # 8,4 empty | 8,5 empty | 8,6 U1.9=VM1
b.run("GND", [(3, 7), (8, 7)])  # 3,7 U1.7=GND | 4,7 empty | 5,7 empty | 6,7 empty | 7,7 empty | 8,7 U1.10=GND
b.run("GND", [(3, 8), (4, 8), (4, 7)])  # 3,8 U1.6=GND | 4,8 empty | 4,7 empty
b.run("GND", [(4, 7), (4, 2)])  # 4,7 empty | 4,6 empty | 4,5 empty | 4,4 empty | 4,3 empty | 4,2 GND rail
b.run("EN1", [(3, 6), (0, 6), (0, 9)])  # 3,6 U1.8=EN1 | 2,6 empty | 1,6 empty | 0,6 empty | 0,7 empty | 0,8 empty | 0,9 R21.1=EN1
b.run("EN1", [(2, 6), (2, 15)])  # 2,6 empty | 2,7 empty | 2,8 empty | 2,9 empty | 2,10 empty | 2,11 empty | 2,12 empty | 2,13 empty | 2,14 empty | 2,15 HDR:B3:DRV1:0=EN1
b.run("DIR1", [(3, 13), (3, 15)])  # 3,13 U1.1=DIR1 | 3,14 empty | 3,15 HDR:B3:DRV1:1=DIR1
b.run("STEP1", [(3, 12), (4, 12), (4, 15)])  # 3,12 U1.2=STEP1 | 4,12 empty | 4,13 empty | 4,14 empty | 4,15 HDR:B3:DRV1:2=STEP1
b.run("+3V3", [(8, 12), (7, 12), (7, 14), (5, 14), (5, 15)])  # 8,12 U1.15=+3V3 | 7,12 empty | 7,13 empty | 7,14 empty | 6,14 empty | 5,14 empty | 5,15 HDR:B3:DRV1:3=+3V3
b.run("GND", [(8, 13), (8, 17), (9, 17)])  # 8,13 U1.16=GND | 8,14 empty | 8,15 empty | 8,16 empty | 8,17 empty | 9,17 D16.1=GND
b.run("GND", [(8, 16), (6, 16), (6, 15)])  # 8,16 empty | 7,16 empty | 6,16 empty | 6,15 HDR:B3:DRV1:4=GND
b.run("+3V3", [(7, 14), (7, 15)])  # 7,14 empty | 7,15 C14.1=+3V3
b.run("GND", [(7, 17), (8, 17)])  # 7,17 C14.2=GND | 8,17 empty
b.run("EN1", [(1, 6), (1, 7)])  # 1,6 empty | 1,7 D14.1=EN1
b.run("LED_EN1", [(1, 8), (1, 9)])  # 1,8 D14.2=LED_EN1 | 1,9 R23.2=LED_EN1
b.run("+3V3", [(5, 15), (5, 17), (0, 17), (0, 13), (1, 13)])  # 5,15 HDR:B3:DRV1:3=+3V3 | 5,16 empty | 5,17 empty | 4,17 empty | 3,17 empty | 2,17 empty | 1,17 empty | 0,17 empty | 0,16 empty | 0,15 empty | 0,14 empty | 0,13 R21.2=+3V3 | 1,13 R23.1=+3V3
b.run("VM1", [(11, 7), (11, 8)])  # 11,7 empty (was D5.1) | 11,8 R17.1=VM1
b.run("LED_VM1", [(11, 12), (11, 13)])  # 11,12 R17.2=LED_VM1 | 11,13 D10.2=LED_VM1
b.run("GND", [(11, 14), (11, 17), (9, 17)])  # 11,14 D10.1=GND | 11,15 empty | 11,16 empty | 11,17 empty | 10,17 empty | 9,17 D16.1=GND
b.run("DIAG1", [(9, 14), (9, 12), (10, 12)])  # 9,14 U1.17=DIAG1 | 9,13 empty | 9,12 empty | 10,12 R25.1=DIAG1
b.run("LED_DIAG1", [(10, 16), (9, 16)])  # 10,16 R25.2=LED_DIAG1 | 9,16 D16.2=LED_DIAG1
b.run("M2_A2", [(20, 8), (21, 8)])  # 20,8 U4.11=M2_A2 | 21,8 HDR:B3:M2:0=M2_A2
b.run("M2_A1", [(20, 9), (21, 9)])  # 20,9 U4.12=M2_A1 | 21,9 HDR:B3:M2:1=M2_A1
b.run("M2_B1", [(20, 10), (21, 10)])  # 20,10 U4.13=M2_B1 | 21,10 HDR:B3:M2:2=M2_B1
b.run("M2_B2", [(20, 11), (21, 11)])  # 20,11 U4.14=M2_B2 | 21,11 HDR:B3:M2:3=M2_B2
b.run("VM2", [(23, 7), (23, 4), (17, 4)])  # 23,7 empty (was D6.1) | 23,6 empty | 23,5 empty | 23,4 empty | 22,4 empty | 21,4 empty | 20,4 empty | 19,4 C13.1=VM2 | 18,4 empty | 17,4 C5.1=VM2
b.run("VM2", [(21, 5), (21, 4)])  # 21,5 JP4.1=VM2 | 21,4 empty
b.run("VM2", [(20, 4), (20, 6)])  # 20,4 empty | 20,5 empty | 20,6 U4.9=VM2
b.run("GND", [(15, 7), (20, 7)])  # 15,7 U4.7=GND | 16,7 empty | 17,7 empty | 18,7 empty | 19,7 empty | 20,7 U4.10=GND
b.run("GND", [(15, 8), (16, 8), (16, 7)])  # 15,8 U4.6=GND | 16,8 empty | 16,7 empty
b.run("GND", [(16, 7), (16, 2)])  # 16,7 empty | 16,6 empty | 16,5 empty | 16,4 empty | 16,3 empty | 16,2 GND rail
b.run("EN2", [(15, 6), (12, 6), (12, 9)])  # 15,6 U4.8=EN2 | 14,6 empty | 13,6 empty | 12,6 empty | 12,7 empty | 12,8 empty | 12,9 R22.1=EN2
b.run("EN2", [(14, 6), (14, 15)])  # 14,6 empty | 14,7 empty | 14,8 empty | 14,9 empty | 14,10 empty | 14,11 empty | 14,12 empty | 14,13 empty | 14,14 empty | 14,15 HDR:B3:DRV2:0=EN2
b.run("DIR2", [(15, 13), (15, 15)])  # 15,13 U4.1=DIR2 | 15,14 empty | 15,15 HDR:B3:DRV2:1=DIR2
b.run("STEP2", [(15, 12), (16, 12), (16, 15)])  # 15,12 U4.2=STEP2 | 16,12 empty | 16,13 empty | 16,14 empty | 16,15 HDR:B3:DRV2:2=STEP2
b.run("+3V3", [(20, 12), (19, 12), (19, 14), (17, 14), (17, 15)])  # 20,12 U4.15=+3V3 | 19,12 empty | 19,13 empty | 19,14 empty | 18,14 empty | 17,14 empty | 17,15 HDR:B3:DRV2:3=+3V3
b.run("GND", [(20, 13), (20, 17), (21, 17)])  # 20,13 U4.16=GND | 20,14 empty | 20,15 empty | 20,16 empty | 20,17 empty | 21,17 D17.1=GND
b.run("GND", [(20, 16), (18, 16), (18, 15)])  # 20,16 empty | 19,16 empty | 18,16 empty | 18,15 HDR:B3:DRV2:4=GND
b.run("+3V3", [(19, 14), (19, 15)])  # 19,14 empty | 19,15 C15.1=+3V3
b.run("GND", [(19, 17), (20, 17)])  # 19,17 C15.2=GND | 20,17 empty
b.run("EN2", [(13, 6), (13, 7)])  # 13,6 empty | 13,7 D15.1=EN2
b.run("LED_EN2", [(13, 8), (13, 9)])  # 13,8 D15.2=LED_EN2 | 13,9 R24.2=LED_EN2
b.run("+3V3", [(17, 15), (17, 17), (12, 17), (12, 13), (13, 13)])  # 17,15 HDR:B3:DRV2:3=+3V3 | 17,16 empty | 17,17 empty | 16,17 empty | 15,17 empty | 14,17 empty | 13,17 empty | 12,17 empty | 12,16 empty | 12,15 empty | 12,14 empty | 12,13 R22.2=+3V3 | 13,13 R24.1=+3V3
b.run("VM2", [(23, 7), (23, 8)])  # 23,7 empty (was D6.1) | 23,8 R18.1=VM2
b.run("LED_VM2", [(23, 12), (23, 13)])  # 23,12 R18.2=LED_VM2 | 23,13 D11.2=LED_VM2
b.run("GND", [(23, 14), (23, 17), (21, 17)])  # 23,14 D11.1=GND | 23,15 empty | 23,16 empty | 23,17 empty | 22,17 empty | 21,17 D17.1=GND
b.run("DIAG2", [(21, 14), (21, 12), (22, 12)])  # 21,14 U4.17=DIAG2 | 21,13 empty | 21,12 empty | 22,12 R26.1=DIAG2
b.run("LED_DIAG2", [(22, 16), (21, 16)])  # 22,16 R26.2=LED_DIAG2 | 21,16 D17.2=LED_DIAG2

BOARDS = [b]
