"""B12: LCD (socketed), rev E.7. Breadboard-view layout for perf_common.

Every underside connection is a run() of horizontal and vertical legs. A run never
passes over another net's pad or rail. Rails are row 0 (+5V) and row 2 (GND), x 0..21;
x 22 and 23 and rows 3..11 below are the way round them.
"""
from perf_common import Board

DESIGN = "B12"
TITLE = "LCD (socketed)"

BOARDS = [
    Board(
        "B12", DESIGN, TITLE, 24, 12,
        rails={"+5V": (0, 0, 21), "GND": (2, 0, 21)},
        build_note="Check pin 1 = VSS printed on your LCD. Some 1602s put A/K first.",
    ),
]

_b = BOARDS[0]

# Power in: screw terminal on the +5V row (row 0) and GND row (row 2).
_b.header(0, 0, loom="PWR5_B12", d="d", kind="SCREW", title="+5V / GND in (screw)")

# C18 100 nF decoupling: pin 1 (+5V) at row 1, pin 2 (GND) at row 3.
_b.part("C18", "C", 2, 1, d="d", value="100nF 50V")
_b.run("+5V", [(2, 1), (2, 0)])
_b.run("GND", [(2, 3), (2, 2)])

# Backlight resistor R2: pin 1 (+5V) at row 1, pin 2 (LED A, DS1.15) at row 5.
_b.part("R2", "R", 18, 1, d="d", value="330R")
_b.run("+5V", [(18, 1), (18, 0)])
_b.run("LCD_LED_A", [(18, 5), (18, 6), (17, 6), (17, 8)])

# Contrast pot RV1 on row 5: pin 1 +5V, pin 2 wiper to LCD V0, pin 3 GND straight up to the rail.
_b.pot("RV1", 4, 5, d="r", value="10k contrast")
_b.run("+5V", [(4, 5), (4, 8)])
_b.run("LCD_V0", [(5, 5), (5, 8)])
_b.run("GND", [(6, 5), (6, 2)])

# +5V to the rail: down the bottom row, up the right-hand gap (x 22), into row 0.
_b.run("+5V", [(21, 0), (22, 0), (22, 10), (4, 10), (4, 8)])

# GND: straight up from DS1.1 to the GND rail, DS1.5 (RW) under the socket and up the right side,
# DS1.16 round the R2 side.
_b.run("GND", [(3, 8), (3, 2)])
_b.run("GND", [(7, 8), (7, 9), (19, 9), (19, 7)])
_b.run("GND", [(18, 8), (18, 7), (19, 7), (19, 2)])
_b.run("GND", [(17, 4), (17, 2)])

# LCD loom header, 7 pins at row 4: RS, E, D4-D7, GND. Pins 11-17.
# D4-D7 drop straight onto socket pins 11-14 (x 13-16). RS and E go round the unused pads
# (x 9-12 on row 8), so no run passes over an unused socket pin.
_b.header(11, 4, loom="LCD", d="r", title="LCD signals from GIGA")
_b.run("LCD_RS", [(11, 4), (11, 6), (6, 6), (6, 8)])
_b.run("LCD_E", [(12, 4), (12, 7), (8, 7), (8, 8)])
_b.run("LCD_D4", [(13, 4), (13, 8)])
_b.run("LCD_D5", [(14, 4), (14, 8)])
_b.run("LCD_D6", [(15, 4), (15, 8)])
_b.run("LCD_D7", [(16, 4), (16, 8)])

# LCD socket, 1x16 female, pin 1 at x=3 on row 8. Pin 1 = VSS (GND).
_b.socket("DS1", 3, 8, [str(k) for k in range(1, 17)], d="r", title="LCD 1x16 socket, pin 1 = VSS")

_b.outline(-0.2, 7.4, 31.5, 14.2, "LCD 16x2: hangs over the bottom edge, display up")
