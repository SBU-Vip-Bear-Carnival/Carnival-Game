"""B8: pressure plate divider, one plate (9x5 holes). Built twice: P1 and P2.

P1 uses R4, C6, PP1 and the PLATE1 loom. P2 uses R5, C7, PP2 and the PLATE2 loom.
Only the refs and the loom differ, so one build function makes both boards.
Plates run at 3.3 V, never 5 V (the GIGA's analog pins are 3.3 V max).
"""
from perf_common import Board

DESIGN = "B8"
TITLE = "Pressure plate"

RAILS = {"+3V3": (0, 0, 7), "GND": (2, 0, 7)}


def build(board_id, loom, r_ref, c_ref, plate_ref, plate_net):
    b = Board(board_id, DESIGN, TITLE, 9, 5, RAILS,
              build_note="3.3 V only, never 5 V. Count the holes before soldering.")
    # Loom from the GIGA: pin 1 +3V3 on rail row 0, pin 2 plate signal (row 1), pin 3 GND on rail row 2.
    b.header(0, 0, loom=loom, d="d", title="from GIGA")
    # Pull-up: +3V3 (rail row 0) down to the plate node on row 4. Column 3 is clear of the loom.
    b.part(r_ref, "R", 3, 0, d="d", value="10k")
    # Filter: plate node (row 4) up to GND (rail row 2). Holes (4,4) and (6,4) stay empty.
    b.part(c_ref, "C", 5, 4, d="u", value="100nF")
    # Plate header: pin 1 plate node (7,4), pin 2 GND (7,3).
    b.header(7, 4, part=plate_ref, part_pins=["1", "2"], d="u",
             title=f"{plate_ref} plate (off board)")
    # Plate signal: out along row 1 past the GND rail's end, down column 8, back along row 4.
    b.run(plate_net, [(0, 1), (8, 1), (8, 4), (3, 4)])
    # Plate pin 2 GND: one hole up to the GND rail.
    b.run("GND", [(7, 3), (7, 2)])
    return b


BOARDS = [
    build("B8-P1", "PLATE1", "R4", "C6", "PP1", "PLATE1"),
    build("B8-P2", "PLATE2", "R5", "C7", "PP2", "PLATE2"),
]
