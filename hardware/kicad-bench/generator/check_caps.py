# Rev E.6 check: the 19 protection caps (C9-C27) must exist, with the right value,
# pin 1 (+ side) on the listed net and pin 2 on GND. Same refs and nets in full/ and clean/.
#   kicad-cli sch export netlist --format kicadxml -o full.xml full/carnival_full.kicad_sch
#   python3 check_caps.py full.xml
# Exit 1 and list every miss if anything is wrong.
import sys, xml.etree.ElementTree as E

# ref -> (value, net for pin 1). Pin 2 must be on GND.
CAPS = {
    "C9":  ("470uF 25V", "+12V"),      # rail reservoir after D1
    "C10": ("100nF", "+12V"),          # fast spikes the electrolytic is too slow for
    "C11": ("100nF", "+5V"),           # buck output decoupling
    "C12": ("100nF", "VM1"),           # fast spikes at driver 1; C1 stays as the bulk cap
    "C13": ("100nF", "VM2"),           # same, driver 2
    "C14": ("100nF", "+3V3"),          # logic decoupling at U1 VIO
    "C15": ("100nF", "+3V3"),          # same at U4 VIO
    "C16": ("100uF 10V", "+5V"),       # MP3 module amp current spikes
    "C17": ("100nF", "+5V"),           # ... and its fast decoupling
    "C18": ("100nF", "+5V"),           # LCD garbage characters from motor noise on 5 V
    "C19": ("100nF", "LIM_HOME1"),     # RC filter with the 1k series R, GIGA side of R9-R12
    "C20": ("100nF", "LIM_END1"),
    "C21": ("100nF", "LIM_HOME2"),
    "C22": ("100nF", "LIM_END2"),
    "C23": ("100nF", "BTN_FORWARD"),   # debounce + ESD
    "C24": ("100nF", "BTN_STOP"),
    "C25": ("100nF", "BTN_SLOWER"),
    "C26": ("100nF", "BTN_FASTER"),
    "C27": ("100nF", "BTN_REVERSE"),
}

def main(path):
    r = E.parse(path).getroot()
    vals = {c.get("ref"): (c.findtext("value") or "") for c in r.find("components")}
    nets = {}   # (ref, pin) -> net name, leading "/" stripped (full/ is the root sheet)
    for n in r.find("nets"):
        name = n.get("name").lstrip("/")
        for x in n:
            nets[(x.get("ref"), x.get("pin"))] = name
    bad = []
    for ref, (val, net) in CAPS.items():
        if ref not in vals:
            bad.append(f"{ref}: missing entirely (want {val}, pin 1 on {net}, pin 2 on GND)")
            continue
        if vals[ref] != val:
            bad.append(f"{ref}: value is {vals[ref]!r}, want {val!r}")
        p1 = nets.get((ref, "1"))
        if p1 != net:
            bad.append(f"{ref}: pin 1 on {p1 or 'nothing'}, want {net}")
        p2 = nets.get((ref, "2"))
        if p2 != "GND":
            bad.append(f"{ref}: pin 2 on {p2 or 'nothing'}, want GND")
    if bad:
        print(f"{path}: {len(bad)} problem(s):")
        for b in bad: print("  " + b)
        sys.exit(1)
    print(f"{path}: all {len(CAPS)} rev E.6 caps present, values and nets correct")

if __name__ == "__main__":
    main(sys.argv[1])
