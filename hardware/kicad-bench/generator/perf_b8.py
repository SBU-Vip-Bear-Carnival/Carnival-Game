"""B8: pressure plate divider, one plate (8x5 holes). Built twice: P1 and P2.

P1 uses R4, C6, PP1 and the PLATE1 loom. P2 uses R5, C7, PP2 and the PLATE2 loom.
Only the refs and the loom differ, so one build function makes both boards.
Plates run at 3.3 V, never 5 V (the GIGA's analog pins are 3.3 V max).
"""
from perf_common import Board

DESIGN = "B8"
TITLE = "Pressure plate"

RAILS = {"+3V3": (0, 0, 7), "GND": (2, 0, 7)}


def build(board_id, loom, r_ref, c_ref, plate_ref):
    b = Board(board_id, DESIGN, TITLE, 8, 5, RAILS,
              build_note="3.3 V only, never 5 V. Count the holes before soldering.")
    # Loom from B5: pin 1 +3V3 on rail row 0, pin 2 plate signal, pin 3 GND on rail row 2.
    b.header(0, 0, loom=loom, d="d", title=f"{loom} from B5")
    # Pull-up: +3V3 (rail row 0) to the plate node. One empty hole before the next part.
    b.part(r_ref, "R", 2, 0, d="d", value="10k")
    # Filter: plate node to GND (rail row 2). One empty hole (3,4) separates it from R's lower leg.
    b.part(c_ref, "C", 4, 4, d="u", value="100nF")
    # Plate header: pin 1 plate node, pin 2 GND. Male pins from the off-board plate loom.
    b.header(6, 4, part=plate_ref, part_pins=["1", "2"], d="u",
             title=f"{plate_ref} plate (off board)")
    return b


BOARDS = [
    build("B8-P1", "PLATE1", "R4", "C6", "PP1"),
    build("B8-P2", "PLATE2", "R5", "C7", "PP2"),
]
