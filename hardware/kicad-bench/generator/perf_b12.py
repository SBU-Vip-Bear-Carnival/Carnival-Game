"""B12: LCD (socketed), rev E.7, on Lionel's 24 x A-J labelled perfboard, held portrait:
10 holes across (columns A-J, left to right), 24 holes down (rows 1-24, top to bottom). Breadboard-view layout for perf_common.

Every underside connection is a run() of horizontal and vertical legs, and no run passes over another net's pad or rail.
Rails: +5V on column A (rows 1-24), GND on column C (rows 2-24); C1 is left open so +5V can drop down row 1.
The socket is on column I, not J: DS1.5 (RW, GND) sits between RS and E, and its only way out is across to column J.
The screw terminal is at the bottom edge (A24/C24), so its GND never crosses the +5V drop on row 1.
"""
from perf_common import Board

DESIGN = "B12"
TITLE = "LCD (socketed)"

BOARDS = [
    Board(
        "B12", DESIGN, TITLE, 10, 24,
        rails={"+5V": (0, 0, 23), "GND": (2, 1, 23)},
        build_note="Hold the board with A1 at top left. Check pin 1 = VSS printed on your LCD; some 1602s put A/K first.",
        stock="24 × A–J perfboard",
        labels="a1",
        rail_axis="col",
    ),
]

_b = BOARDS[0]

# Power in: screw terminal at the bottom edge: +5V at A24 (column A rail), GND at C24 (column C rail).
_b.header(0, 23, loom="PWR5_B12", d="r", kind="SCREW", title="+5V / GND in (screw)")

# C18 100 nF decoupling: pin 1 (+5V) at B3, pin 2 (GND) at D3.
_b.part("C18", "C", 1, 2, d="r", value="100nF 50V")
_b.run("+5V", [(1, 2), (0, 2)])
_b.run("GND", [(3, 2), (2, 2)])

# Backlight resistor R2: pin 1 (+5V) at B21, pin 2 (LED A) at F21, then over to DS1.15 at I19.
_b.part("R2", "R", 1, 20, d="r", value="330R")
_b.run("+5V", [(1, 20), (0, 20)])
_b.run("LCD_LED_A", [(5, 20), (6, 20), (6, 18), (8, 18)])

# Contrast pot RV1 on column F (F6-F8), clear of the LCD: +5V and wiper straight across to DS1.2/DS1.3, GND back to the rail.
_b.pot("RV1", 5, 5, d="d", value="10k contrast")
_b.run("+5V", [(5, 5), (8, 5)])
_b.run("LCD_V0", [(5, 6), (8, 6)])
_b.run("GND", [(5, 7), (2, 7)])

# +5V to the LCD: from the rail at A1 across row 1, down column J, back across into DS1.2 (I6).
_b.run("+5V", [(0, 0), (9, 0), (9, 5), (8, 5)])

# GND: DS1.1 straight across to the GND rail; DS1.5 across to column J and down it (under the socket) to row 22 and back;
# DS1.16 drops onto that column-J run.
_b.run("GND", [(8, 4), (2, 4)])
_b.run("GND", [(8, 8), (9, 8), (9, 21), (2, 21)])
_b.run("GND", [(8, 19), (9, 19)])

# LCD loom header, 7 pins down column E (E13-E19): RS, E, D4-D7, GND.
# D4-D7 run straight across onto socket pins 11-14 (I15-I18). RS and E turn on columns G and H, left of the
# unused socket pads (I11-I14), so no run passes over an unused socket pin. Header GND goes across to the rail.
_b.header(4, 12, loom="LCD", d="d", title="LCD signals from GIGA")
_b.run("GND", [(4, 18), (2, 18)])
_b.run("LCD_RS", [(4, 12), (6, 12), (6, 7), (8, 7)])
_b.run("LCD_E", [(4, 13), (7, 13), (7, 9), (8, 9)])
_b.run("LCD_D4", [(4, 14), (8, 14)])
_b.run("LCD_D5", [(4, 15), (8, 15)])
_b.run("LCD_D6", [(4, 16), (8, 16)])
_b.run("LCD_D7", [(4, 17), (8, 17)])

# LCD socket, 1x16 female down column I, pin 1 at I5. Pin 1 = VSS (GND).
_b.socket("DS1", 8, 4, [str(k) for k in range(1, 17)], d="d", title="LCD 1x16 socket, pin 1 = VSS")

_b.outline(7.4, 0.8, 14.2, 31.5, "LCD 16x2: plugs into column I (pin 1 at I5), hangs over the J (right) edge, display up")
