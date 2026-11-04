"""B12: LCD (socketed), rev E.7. Breadboard-view layout for perf_common."""
from perf_common import Board

DESIGN = "B12"
TITLE = "LCD (socketed)"

BOARDS = [
    Board(
        "B12", DESIGN, TITLE, 22, 10,
        rails={"+5V": (0, 0, 21), "GND": (2, 0, 21)},
        build_note="Check pin 1 = VSS printed on your LCD. Some 1602s put A/K first.",
    ),
]

_b = BOARDS[0]

# Power in: screw terminal on the +5V row (row 0) and GND row (row 2).
_b.header(0, 0, loom="PWR5_B12", d="d", kind="SCREW", title="+5V / GND in (screw)")

# C18 100 nF decoupling across the LCD supply: pin 1 (+5V) at row 1, pin 2 (GND) at row 3.
# One hole below the +5V rail keeps its label clear of the column numbers.
_b.part("C18", "C", 2, 1, d="d", value="100nF 50V")

# Contrast pot RV1 on row 5, clear of the screw-terminal note: pin 1 +5V, pin 2 wiper to LCD V0,
# pin 3 GND. Gap at x 7-8.
_b.pot("RV1", 4, 5, d="r", value="10k contrast")

# LCD loom header, 7 pins: RS, E, D4-D7, GND.
_b.header(9, 4, loom="LCD", d="r", title="LCD signals from B5")

# Backlight resistor R2: pin 1 (+5V) at row 1, pin 2 (LED A, DS1.15) at row 5.
_b.part("R2", "R", 18, 1, d="d", value="330R")

# LCD socket, 1x16 female, pin 1 at x=3 on row 8. Pin 1 = VSS (GND).
_b.socket("DS1", 3, 8, [str(k) for k in range(1, 17)], d="r", title="LCD 1x16 socket, pin 1 = VSS")

_b.outline(-0.2, 7.4, 31.5, 14.2, "LCD 16x2: hangs over the bottom edge, display up")
