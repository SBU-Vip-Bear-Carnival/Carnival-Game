"""B7: panel buttons, 20x8 holes (rev E.7 perfboard, unit 3).

Five button groups along row 4. Each group: a 100nF cap standing up from the
GND rail (row 2) to the signal hole (row 4), and a button header two columns
to the right (one empty hole between them), pin 1 on the signal row, pin 2 up
on row 3 (GND). Groups are 4 columns apart. The BTN loom plugs in along row 6
on the right, one empty row below the buttons, with its pins in the same
left-to-right order as the buttons so no underside wire crosses another.
"""
from perf_common import Board

DESIGN = "B7"
TITLE = "B7 panel buttons"

# (cap ref, switch ref) for the five buttons, left to right.
GROUPS = [
    ("C23", "SW1"),
    ("C24", "SW2"),
    ("C25", "SW3"),
    ("C26", "SW4"),
    ("C27", "SW5"),
]

board = Board("B7", DESIGN, TITLE, 20, 8, {"GND": (2, 0, 19)},
              build_note="Caps C23-C27 are 100nF 50V. Pin 2 of every cap and switch goes to the GND rail.")

for i, (cap, sw) in enumerate(GROUPS):
    x = 1 + 4 * i
    board.part(cap, "C", x, 4, d="u", value="100nF")
    board.header(x + 2, 4, part=sw, part_pins=["1", "2"], d="u", title=sw)

board.header(14, 6, loom="BTN", d="r", title="BTN loom (to B5)")

BOARDS = [board]
