"""B6: limit-switch filters, one track (20x9 holes, 4x6 cm stock). Built twice: B6-T1 (LIM1) and B6-T2 (LIM2).

Each track is one filter: a 100nF cap and a 1k resistor on the LIM signal, with the
limit switch plugged into a part= header. The switch's NC lead goes to the resistor,
its C lead goes to GND. The LIM loom from the GIGA plugs into the header down the left edge.
Rails: GND on row 2 (x 0..19). Row 0 is unused. Every connection is a straight run
underneath (the run() calls); a bend is a point in the run.
"""
from perf_common import Board

DESIGN = "B6"
TITLE = "limit-switch filters"

# Refs per track: home cap, home resistor, home switch, end cap, end resistor, end switch.
REFS = {
    1: ("C19", "R9", "SW6", "C20", "R10", "SW7"),
    2: ("C21", "R11", "SW8", "C22", "R12", "SW9"),
}


def make(t):
    """Build track t (1 or 2). Parts sit on row 4; the GND rail is row 2; the loom runs down column 0."""
    c_home, r_home, sw_home, c_end, r_end, sw_end = REFS[t]
    home, end = f"LIM_HOME{t}", f"LIM_END{t}"
    b = Board(f"B6-T{t}", DESIGN, f"{TITLE}, track {t} (LIM{t})", 20, 9, {"GND": (2, 0, 19)})
    # HOME: cap at x=1, resistor at x=3..7, switch header at x=9. One empty hole sits between each.
    b.part(c_home, "C", 1, 4, d="u", value="100nF 50V")
    b.part(r_home, "R", 3, 4, d="r", value="1k")
    b.header(9, 4, part=sw_home, part_pins=["2", "1"], d="u", title=f"{sw_home} HOME switch")
    # END: same pattern, cap at x=11, resistor at x=13..17, switch header at x=19.
    b.part(c_end, "C", 11, 4, d="u", value="100nF 50V")
    b.part(r_end, "R", 13, 4, d="r", value="1k")
    b.header(19, 4, part=sw_end, part_pins=["2", "1"], d="u", title=f"{sw_end} END switch")
    # The loom from the GIGA: LIM_HOME, LIM_END, GND, pin 1 at the top, down column 0.
    b.header(0, 6, loom=f"LIM{t}", d="d", title=f"LIM{t} loom from GIGA")

    # HOME filter: cap to resistor, loom up to the cap, resistor to switch NC.
    b.run(home, [(1, 4), (3, 4)])
    b.run(home, [(0, 6), (1, 6), (1, 4)])
    b.run(home + "_SW", [(7, 4), (9, 4)])
    # END filter: cap to resistor, loom along row 7 up to the cap, resistor to switch NC.
    b.run(end, [(11, 4), (13, 4)])
    b.run(end, [(0, 7), (11, 7), (11, 4)])
    b.run(end + "_SW", [(17, 4), (19, 4)])
    # GND: each switch C lead up to the rail, and the loom's GND pin along row 8 up to the rail.
    b.run("GND", [(9, 3), (9, 2)])
    b.run("GND", [(19, 3), (19, 2)])
    b.run("GND", [(0, 8), (15, 8), (15, 2)])
    return b


BOARDS = [make(1), make(2)]
