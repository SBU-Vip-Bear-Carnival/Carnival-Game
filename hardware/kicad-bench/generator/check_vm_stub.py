# VM label check: on the driver pages the VM1 / VM2 global label must sit at the end of a short side
# stub, not inline on the motor-supply run (where it reads as a part in series with the caps).
#   python3 check_vm_stub.py
# Per driver sheet (clean/driver1, clean/driver2): the label is horizontal (angle 0 or 180), its point is
# an endpoint of a wire, it is not strictly inside any other wire segment, and the note
# "→ VM LED (page 12)" sits next to it. Exit 1 and list every miss otherwise.
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
WIRE = re.compile(r'\(wire \(pts \(xy ([-\d.]+) ([-\d.]+)\) \(xy ([-\d.]+) ([-\d.]+)\)\)')
LABEL = re.compile(r'\(global_label "(VM[12])" \(shape passive\) \(at ([-\d.]+) ([-\d.]+) (\d+)\)')
NOTE = "→ VM LED (page 12)"

def inside(px, py, a, b):
    (x1, y1), (x2, y2) = a, b
    if abs(x1 - x2) < 1e-6 and abs(px - x1) < 1e-6:          # vertical segment
        return min(y1, y2) < py < max(y1, y2)
    if abs(y1 - y2) < 1e-6 and abs(py - y1) < 1e-6:          # horizontal segment
        return min(x1, x2) < px < max(x1, x2)
    return False

def main():
    bad = []
    for sheet in ("driver1", "driver2"):
        path = os.path.join(BENCH, "clean", sheet + ".kicad_sch")
        text = open(path, encoding="utf-8").read()
        wires = [((float(a), float(b)), (float(c), float(d))) for a, b, c, d in WIRE.findall(text)]
        labels = LABEL.findall(text)
        if not labels:
            bad.append(f"{sheet}: no VM global label found"); continue
        for name, x, y, ang in labels:
            p = (float(x), float(y))
            if int(ang) not in (0, 180): bad.append(f"{sheet}: {name} rotated {ang} deg, want horizontal")
            ends = [w for w in wires if p in w]
            if not ends: bad.append(f"{sheet}: {name} at {x} {y} is not at the end of any wire (no stub)")
            if any(inside(p[0], p[1], *w) for w in wires):
                bad.append(f"{sheet}: {name} at {x} {y} sits inside a wire run (inline on the VM rail)")
        if NOTE not in text: bad.append(f"{sheet}: note {NOTE!r} missing")
    if bad:
        print(f"{len(bad)} problem(s):")
        for b in bad: print("  " + b)
        sys.exit(1)
    print("VM labels sit on side stubs, horizontal, with the VM LED note")

if __name__ == "__main__":
    main()
