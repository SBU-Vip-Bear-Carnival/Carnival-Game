"""B11: MP3 player (14x13 holes). Rev E.7 perfboard, plans on the Carnival Game plan, Unit 7.

The MP3-TF-16P module is socketed into two 1x8 female rows. Pin 1..8 run down one
row, pin 9..16 run back up the other. Their spacing is one constant, MP3_ROW_GAP.
"""
from perf_common import Board

DESIGN = "B11"
TITLE = "MP3 player"

# Holes between the module's two pin rows (centre to centre). Unconfirmed: count the
# holes on the real module before soldering, and change this one number if it is not 7.
MP3_ROW_GAP = 7

MP3_X = 5                 # left pin row
MP3_X2 = MP3_X + MP3_ROW_GAP  # right pin row

b = Board("B11", DESIGN, TITLE, 14, 13,
          {"+5V": (0, 0, 13), "GND": (2, 6, 11)},
          build_note=(
              f"Count the holes between the MP3 module's pin rows before soldering (drawn: {MP3_ROW_GAP}). "
              "VCC over the marked hole, or stop."))

# Power in from the rail board: screw terminal, then 100nF and 100uF across +5V and GND.
b.header(0, 0, loom="PWR5_B11", d="d", kind="SCREW", title="B2 in")
b.part("C17", "C", 6, 0, d="d", value="100nF 50V")
b.part("C16", "CP", 11, 0, d="d", value="100uF 10V")

# The MP3 module: pin k (1..8) down the left row, pin p (9..16) up the right row.
cells = {}
for k in range(1, 9):
    cells[(MP3_X, 3 + k)] = str(k)
for p in range(9, 17):
    cells[(MP3_X2, 20 - p)] = str(p)
b.socket2("U5", cells, kind="F", title="U5")

# Serial resistors: RX side (row 5) and TX side (row 6, so R8.2 meets U5.3 square).
b.part("R3", "R", 0, 5, d="r", value="1k")
b.part("R8", "R", 0, 6, d="r", value="1k")

# Loom from the GIGA and the speaker header (vertical, inside the GND loop).
b.header(1, 9, loom="MP3", d="d", title="MP3 loom")
b.header(3, 9, part="LS1", part_pins=["1", "2"], d="d", title="Speaker LS1")

# Underside runs. Each leg is horizontal or vertical; bends are points.
b.run("+5V", [(5, 4), (5, 0)])
b.run("GND", [(0, 2), (0, 3), (2, 3), (2, 12), (13, 12), (13, 2), (11, 2)])
b.run("GND", [(5, 10), (13, 10)])
b.run("GND", [(1, 11), (2, 11)])
b.run("MP3_RX", [(4, 5), (5, 5)])
b.run("MP3_TX", [(4, 6), (5, 6)])
b.run("SPK_P", [(5, 9), (3, 9)])
b.run("SPK_N", [(5, 11), (4, 11), (4, 10), (3, 10)])
b.run("UART1_TX", [(1, 9), (1, 5), (0, 5)])
b.run("UART1_RX", [(1, 10), (0, 10), (0, 6)])

BOARDS = [b]
