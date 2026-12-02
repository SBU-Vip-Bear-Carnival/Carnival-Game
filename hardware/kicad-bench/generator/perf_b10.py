"""B10: indicator LEDs, its own small board inside the game (rev E.7, unit 6).

Each LED is its own short column: the K (flat) leg sits in the GND rail on row 0, the A
(long leg) two holes down, then the resistor, then the signal from the LEDS loom.
The values, the resistor ranges and the job words are in the Parts table, not on the board.
"""
from perf_common import Board

DESIGN = "B10"
TITLE = "Indicator LEDs"

# GND rail on row 0, where the LED K legs sit. No +3V3 bus: the loom's +3V3 pin
# runs straight to the 3V3 resistor.
RAILS = {"GND": (0, 0, 19)}

# (LED ref, LED colour, R ref, R value, R range, job word, column x)
# The columns run right to left in the same order as the loom's signal pins, so the
# underside runs fan out without crossing.
COLUMNS = [
    ("D12", "red", "R19", "470R", "220R–1k", "STATUS", 18),
    ("D13", "red", "R20", "470R", "220R–1k", "FAULT", 15),
]

_board = Board(
    "B10", DESIGN, TITLE, 20, 14, RAILS,
    build_note="LED refs D12/D13 are part names, not GIGA pins D12/D13. "
               "Resistors: any value in the range given in the Parts table.",
)

# The 3V3 indicator, in its own column at x=4, fed straight from the loom's +3V3 pin.
_board.part("D9", "LED", 4, 0, "d", "green", note="3V3")
_board.part("R16", "R", 4, 7, "u", "470R", rng="220R–1k", note="3V3 LED")
_board.run("+3V3", [(4, 9), (4, 7)])
_board.run("LED_3V3", [(4, 1), (4, 3)])

for led, colour, r, r_value, rng, job, x in COLUMNS:
    _board.part(led, "LED", x, 0, "d", colour, note=job)
    _board.part(r, "R", x, 7, "u", r_value, rng=rng, note=f"{job} LED")
    _board.run("LED_" + job, [(x, 1), (x, 3)])

# The LEDS loom: STATUS, FAULT, +3V3, GND, left to right on row 9. The driver lights
# (DIAG included) are on the motor-driver board B3, so this loom has no DIAG pins.
_board.header(2, 9, loom="LEDS", d="r", title="LEDS loom from GIGA")   # STATUS (2,9) FAULT (3,9) +3V3 (4,9) GND (5,9)

_board.run("GND", [(5, 9), (5, 0)])                      # passes (5,1..8): empty; (5,0) GND rail
_board.run("STATUS", [(2, 9), (2, 13), (18, 13), (18, 7)])  # col 2 rows 10-13, row 13 x 3-18, col 18 rows 8-12: empty
_board.run("FAULT", [(3, 9), (3, 12), (15, 12), (15, 7)])   # col 3 rows 10-12, row 12 x 4-15, col 15 rows 8-11: empty

BOARDS = [_board]
