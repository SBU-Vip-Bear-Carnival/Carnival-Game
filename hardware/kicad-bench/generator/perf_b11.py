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
          {"+5V": (0, 0, 13), "GND": (2, 0, 13)},
          build_note=(
              f"Count the holes between the MP3 module's pin rows before soldering (drawn: {MP3_ROW_GAP}). "
              "VCC must sit over the marked hole, or stop."))

# Power in from the rail board: screw terminal, then 100nF and 100uF across +5V and GND.
b.header(0, 0, loom="PWR5_B11", d="d", kind="SCREW", title="+5V/GND (B2)")
b.part("C17", "C", 6, 0, d="d", value="100nF 50V")
b.part("C16", "CP", 11, 0, d="d", value="100uF 10V")

# The MP3 module: pin k (1..8) down the left row, pin p (9..16) up the right row.
cells = {}
for k in range(1, 9):
    cells[(MP3_X, 3 + k)] = str(k)
for p in range(9, 17):
    cells[(MP3_X2, 20 - p)] = str(p)
b.socket2("U5", cells, kind="F", title="U5 MP3 module")

# Serial resistors: RX side and TX side of the module.
b.part("R3", "R", 0, 5, d="r", value="1k")  # pin 2 next to U5.2 (MP3_RX)
b.part("R8", "R", 0, 7, d="r", value="1k")

# Loom to B5 and the speaker header.
b.header(1, 9, loom="MP3", d="d", title="MP3 loom")
b.header(3, 12, part="LS1", part_pins=["1", "2"], d="r", title="Speaker LS1")

BOARDS = [b]
