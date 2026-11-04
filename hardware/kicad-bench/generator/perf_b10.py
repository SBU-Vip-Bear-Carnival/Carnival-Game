"""B10: indicator LEDs, its own small board inside the game (rev E.7, unit 6).

Each LED is its own short column: the K (flat) leg sits in the GND rail on row 0, the A
(long leg) two holes down, then the resistor, then the signal from the LEDS loom.
DIAG1/DIAG2 are optional spots: they need a DIAG wire from the driver boards.
"""
from perf_common import Board

DESIGN = "B10"
TITLE = "Indicator LEDs"

# GND rail on row 0, where the LED K legs sit. No +3V3 bus: the loom's +3V3 pin
# runs straight to the 3V3 resistor.
RAILS = {"GND": (0, 0, 19)}

# (LED ref, LED value, R ref, R value, printed range, name label, column x)
# The columns run right to left in the same order as the loom's signal pins, so the
# underside runs fan out without crossing.
COLUMNS = [
    ("D12", "STATUS red", "R19", "470R", "220R-1k", "STATUS", 18),
    ("D13", "FAULT red", "R20", "470R", "220R-1k", "FAULT", 15),
    ("D16", "DIAG1 red", "R25", "1k", "470R-2.2k", "DIAG1", 11),
    ("D17", "DIAG2 red", "R26", "1k", "470R-2.2k", "DIAG2", 7),
]

_board = Board(
    "B10", DESIGN, TITLE, 20, 14, RAILS,
    build_note="LED refs D12/D13 are part names, not GIGA pins D12/D13. "
               "Resistors: any value in the range printed beside each one.",
)

# The 3V3 indicator, in its own column at x=4, fed straight from the loom's +3V3 pin.
_board.part("D9", "LED", 4, 0, "d", "3V3 green")
_board.part("R16", "R", 4, 7, "u", "470R")
_board.outline(0.2, 4.6, 0, 0, "3V3")
_board.outline(0.2, 5.6, 0, 0, "220R-1k")
_board.run("+3V3", [(4, 9), (4, 7)])
_board.run("LED_3V3", [(4, 1), (4, 3)])

for led, led_value, r, r_value, rng, name, x in COLUMNS:
    _board.part(led, "LED", x, 0, "d", led_value)
    _board.part(r, "R", x, 7, "u", r_value)
    _board.outline(x + 0.4, 4.6, 0, 0, name)
    _board.outline(x + 0.4, 5.6, 0, 0, rng)
    _board.run("LED_" + name.split(" ")[0], [(x, 1), (x, 3)])

# The LEDS loom: STATUS, FAULT, DIAG1, DIAG2, +3V3, GND, left to right on row 9.
_board.header(0, 9, loom="LEDS", d="r", title="LEDS loom from B5")

_board.run("GND", [(5, 9), (5, 0)])  # loom GND up to the GND rail
_board.run("STATUS", [(0, 9), (0, 13), (18, 13), (18, 7)])
_board.run("FAULT", [(1, 9), (1, 12), (15, 12), (15, 7)])
_board.run("DIAG1", [(2, 9), (2, 11), (11, 11), (11, 7)])
_board.run("DIAG2", [(3, 9), (3, 10), (7, 10), (7, 7)])

_board.outline(-0.4, -3.2, 0, 0, "DIAG1 (D16) and DIAG2 (D17) are optional: they need a DIAG wire.")

BOARDS = [_board]
