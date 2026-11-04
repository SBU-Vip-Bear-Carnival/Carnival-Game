"""B7: panel buttons, 20x12 holes (rev E.7 perfboard, unit 3).

Five button groups along row 4. Each group: a 100nF cap standing up from the
GND rail (row 2) to the signal hole (row 4), and a button header two columns
to the right (one empty hole between them), pin 1 on the signal row, pin 2 up
on row 3 (GND). Groups are 4 columns apart. The BTN loom plugs in along row 10
at the bottom right, with its pins in the same left-to-right order as the
buttons. Each button runs down its own lane on rows 6-9, nested so no two
wires cross: the rightmost button uses the highest lane. GND loops along row 11
and up column 0 to the rail.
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

board = Board("B7", DESIGN, TITLE, 20, 12, {"GND": (2, 0, 19)},
              build_note="Caps C23-C27 are 100nF 50V. Pin 2 of every cap and switch goes to the GND rail.")

for i, (cap, sw) in enumerate(GROUPS):
    x = 1 + 4 * i
    board.part(cap, "C", x, 4, d="u", value="100nF")
    board.header(x + 2, 4, part=sw, part_pins=["1", "2"], d="u", title=sw)

board.header(14, 10, loom="BTN", d="r", title="BTN loom from GIGA")

# Switch pin 2 (GND) up to the rail.
for x in (3, 7, 11, 15, 19):
    board.run("GND", [(x, 3), (x, 2)])

# Cap to switch pin 1 on row 4, one empty hole between them.
board.run("BTN_FORWARD", [(1, 4), (3, 4)])
board.run("BTN_STOP", [(5, 4), (7, 4)])
board.run("BTN_SLOWER", [(9, 4), (11, 4)])
board.run("BTN_FASTER", [(13, 4), (15, 4)])
board.run("BTN_REVERSE", [(17, 4), (19, 4)])

# Nested lanes down to the loom: the rightmost button takes the highest lane.
board.run("BTN_FORWARD", [(2, 4), (2, 9), (14, 9), (14, 10)])
board.run("BTN_STOP", [(6, 4), (6, 8), (15, 8), (15, 10)])
board.run("BTN_SLOWER", [(10, 4), (10, 7), (16, 7), (16, 10)])
board.run("BTN_FASTER", [(14, 4), (14, 6), (17, 6), (17, 10)])
board.run("BTN_REVERSE", [(18, 4), (18, 10)])

# Loom GND: around the bottom, up the left edge to the rail.
board.run("GND", [(19, 10), (19, 11), (0, 11), (0, 2)])

BOARDS = [board]
