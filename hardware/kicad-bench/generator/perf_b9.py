"""B9: LED strip driver, one strip per board (10x5 holes, built twice: S1 and S2).

Each strip: +5V and GND come in on one screw terminal from the rail board (never the
GIGA's 5V pin). The data pin comes from a GIGA header through R1 (or R13) to the strip
socket J1 (or J2). C4 (or C8) is the 1000 uF bulk cap across +5V and GND.
"""
import perf_common as pc

DESIGN = "B9"
TITLE = "LED strip driver"

RAILS = {"+5V": (0, 0, 9), "GND": (2, 0, 9)}

# Per build: the GIGA pin the data header takes, and the refs on this board.
STRIPS = {
    1: {"giga": "D13", "r": "R1", "c": "C4", "j": "J1"},
    2: {"giga": "D12", "r": "R13", "c": "C8", "j": "J2"},
}


def strip_board(k):
    s = STRIPS[k]
    b = pc.Board(f"B9-S{k}", DESIGN, TITLE, 10, 5, RAILS,
                 build_note="Count the holes before soldering. C4 +1000uF: the + leg goes "
                            "in the +5V row (pin 1, marked +). The - leg goes in the GND row.")
    # Power in from the rail board: +5V at (0,0), GND at (0,2).
    b.header(0, 0, loom=f"PWR5_B9-S{k}", d="d", kind="SCREW",
             title="+5V and GND from rail board (not GIGA 5V)")
    # Data in from the GIGA header, one hole left of R1 so there is a gap between them.
    b.header(1, 4, loom=f"STRIP{k}", d="r", title=f"from GIGA pin {s['giga']}")
    # Bulk cap across the rails: pin 1 (+) on the +5V row, pin 2 (-) on the GND row.
    b.part(s["c"], "CP", 4, 0, d="d", value="1000uF 10V")
    b.outline(2, -1, 4, 4, f"{s['c']} body")
    # Resistor on the data row, with one empty hole after the header.
    b.part(s["r"], "R", 3, 4, d="r", value="330R")
    # Strip socket: 1 = +5V, 2 = DIN out, 3 = GND.
    b.socket(s["j"], 8, 0, ["1", "2", "3"], d="d", title=f"strip {k} socket")
    return b


BOARDS = [strip_board(1), strip_board(2)]
