"""B6: limit-switch filters, one track (24x9 holes). Built twice: B6-T1 (LIM1) and B6-T2 (LIM2).

Each track is one filter: a 100nF cap and a 1k resistor on the LIM signal, with the
limit switch plugged into a part= header. The switch's NC lead goes to the resistor,
its C lead goes to GND. The LIM loom from B5 plugs into the header at the bottom left.
Rails: GND on row 2 (x 0..23). Row 0 is unused.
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
    """Build track t (1 or 2). Parts sit on row 4; the GND rail is row 2."""
    c_home, r_home, sw_home, c_end, r_end, sw_end = REFS[t]
    b = Board(f"B6-T{t}", DESIGN, f"{TITLE}, track {t} (LIM{t})", 24, 9, {"GND": (2, 0, 23)})
    # HOME: the cap sits at x=1, so one empty hole (x=2) separates it from R.
    b.part(c_home, "C", 1, 4, d="u", value="100nF 50V")
    b.part(r_home, "R", 3, 4, d="r", value="1k")
    # The switch sits lower (rows 5-6) so its long pad label, which runs right, clears row 4.
    b.header(9, 6, part=sw_home, part_pins=["2", "1"], d="u", title=f"{sw_home} HOME switch")
    # END: same pattern, one hole right of the HOME label area.
    b.part(c_end, "C", 10, 4, d="u", value="100nF 50V")
    b.part(r_end, "R", 12, 4, d="r", value="1k")
    b.header(18, 4, part=sw_end, part_pins=["2", "1"], d="u", title=f"{sw_end} END switch")
    # The loom from B5 plugs in here: LIM_HOME, LIM_END, GND.
    b.header(2, 8, loom=f"LIM{t}", d="r", title=f"LIM{t} loom from B5")
    return b


BOARDS = [make(1), make(2)]
