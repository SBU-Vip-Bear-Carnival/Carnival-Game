# Two checks on the shield, run with KiCad's python after gen_pcb.py (and after routing):
#  1. every GIGA pin in pcb_map.json lands on the template header pad Arduino named for it (independent of gen_pcb_map.py)
#  2. every board pad carries exactly the net expected_shield.json gives it (the frozen rev E.5 net list), and nothing else carries a net
import sys, json, re, pcbnew
KI = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/template/Arduino_Mega/Arduino_Mega.kicad_pcb"
HDR = {"J1": "J101", "J3": "J102", "J5": "J103", "J2": "J104", "J4": "J105", "J6": "J106", "J7": "J107"}
tmpl = {}
for f in pcbnew.LoadBoard(KI).GetFootprints():
    for p in f.Pads(): tmpl[f"{HDR.get(f.GetReference(), f.GetReference())}.{p.GetNumber()}"] = p.GetNetname()
def arduino(net):   # "/*13" -> D13, "/TX0{slash}1" -> D1, "/A2" -> A2, "+3V3" -> 3V3, "VCC" -> VIN
    n = net.lstrip("/*").replace("{slash}", "/")
    n = {"+3V3": "3V3", "VCC": "VIN", "+5V": "5V"}.get(n, n)
    if "/" in n: n = n.split("/")[1]          # TX0/1 -> 1
    return "D" + n if n.isdigit() else n

cmap = json.load(open("pcb_map.json")); expected = json.load(open("expected_shield.json"))
bad = 0
names = json.load(open("giga_names.json"))   # schematic A1 pin -> Arduino name, written by gen_pcb_map.py
for sp, bp in cmap.items():
    if not sp.startswith("A1."): continue
    want = names[sp]; got = arduino(tmpl[bp])
    if want != got: bad += 1; print("GIGA MISMATCH", sp, want, "->", bp, "template says", tmpl[bp])

b = pcbnew.LoadBoard(sys.argv[1])
have = {}
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname(): have.setdefault(p.GetNetname(), set()).add(f"{f.GetReference()}.{p.GetNumber()}")
GND_EXTRA = {"J101.7", "J104.4", "J107.1", "J107.2"}
for net, pins in expected.items():
    want = {cmap.get(sp, sp) for sp in pins} | (GND_EXTRA if net == "GND" else set())
    if have.get(net) != want: bad += 1; print("NET", net, "missing", want - have.get(net, set()), "extra", have.get(net, set()) - want)
for net in set(have) - set(expected): bad += 1; print("UNEXPECTED NET", net, have[net])
print(f"{len(expected)} nets, {sum(1 for s in cmap if s.startswith('A1.'))} GIGA pins checked,", "OK" if not bad else f"{bad} PROBLEMS")
sys.exit(1 if bad else 0)
