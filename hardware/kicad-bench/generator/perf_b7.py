"""B7: panel buttons, 15x8 holes (rev E.7 perfboard, unit 3).

Five button groups along row 4. Each group: a 100nF cap standing up from the
GND rail (row 2) to the signal hole (row 4), and a button header one column to
the right, pin 1 on the signal row, pin 2 up on row 3 (GND). The BTN loom
plugs in along row 7 from the left.
"""
from perf_common import Board

DESIGN = "B7"
TITLE = "B7 panel buttons"

# (cap ref, switch ref, signal) for the five buttons, left to right.
GROUPS = [
    ("C23", "SW1", "BTN_FORWARD"),
    ("C24", "SW2", "BTN_STOP"),
    ("C25", "SW3", "BTN_SLOWER"),
    ("C26", "SW4", "BTN_FASTER"),
    ("C27", "SW5", "BTN_REVERSE"),
]

board = Board("B7", DESIGN, TITLE, 15, 8, {"GND": (2, 0, 14)})

for i, (cap, sw, signal) in enumerate(GROUPS):
    x = 1 + 3 * i
    board.part(cap, "C", x, 4, d="u", value="100nF 50V")
    board.header(x + 1, 4, part=sw, part_pins=["1", "2"], d="u",
                 title=f"{sw} {signal[4:].lower()}")

board.header(1, 7, loom="BTN", d="r", title="BTN loom (to B5)")

BOARDS = [board]
