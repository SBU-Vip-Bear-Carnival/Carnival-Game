"""B10: indicator LEDs, its own small board inside the game (rev E.7, unit 6).

Five LED columns. Each column: signal -> resistor -> LED long leg; short leg -> GND rail.
DIAG1/DIAG2 are optional spots: they need a DIAG wire from the driver boards.
"""
from perf_common import Board

DESIGN = "B10"
TITLE = "Indicator LEDs"

RAILS = {"+3V3": (0, 0, 15), "GND": (2, 0, 15)}

# (LED ref, LED value, R ref, R value), one column each, x = 2 + 3i
COLUMNS = [
    ("D9", "3V3 green", "R16", "470R"),
    ("D12", "STATUS red", "R19", "470R"),
    ("D13", "FAULT red", "R20", "470R"),
    ("D16", "DIAG1 red", "R25", "1k"),
    ("D17", "DIAG2 red", "R26", "1k"),
]

_board = Board(
    "B10", DESIGN, TITLE, 16, 11, RAILS,
    build_note="LED refs D12/D13 are part names, not GIGA pins D12/D13. "
               "D16/D17 (DIAG1/DIAG2) are optional: they need a DIAG wire. "
               "Resistors: any value in the range printed beside each one.",
)

for i, (led, led_value, r, r_value) in enumerate(COLUMNS):
    x = 2 + 3 * i
    _board.part(led, "LED", x, 2, "d", led_value)
    _board.part(r, "R", x, 8, "u", r_value)

_board.header(2, 10, loom="LEDS", d="r", title="LEDS loom from B5")

BOARDS = [_board]
