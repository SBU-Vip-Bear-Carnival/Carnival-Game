# Writes pcb_map.json: every schematic pin in expected_shield.json (the shield's frozen rev E.5 nets) -> the board pad that stands for it.
# The GIGA's pins land on its headers; off-board parts (motors, switches, LCD, plates, PSU, buck) on connector pins.
# Runs on normal python3 (gen4.py needs 3.12); gen_pcb.py runs on KiCad's 3.9 and only reads the json.
import json
src = open("gen4.py").read(); src = src[:src.index("def pinnum(")]
ns = {"__name__": "g4"}; exec(src.replace("BASE=sys.argv[1]", "BASE=''"), ns)
name = {}
for n, nums in ns["NUM"].items():
    for p in nums: name.setdefault(p, n.lstrip("~").split("/")[0])   # "A0/D76" -> A0, "~D13" -> D13

# GIGA name -> header pad in KiCad's Arduino_Mega template (J1xx = our refs for its headers)
GIGA = {"VIN": "J101.8", "3V3": "J101.4", "GND": "J101.6", "A0": "J102.1", "A1": "J102.2", "A2": "J102.3",
        "D13": "J104.5", "D12": "J104.6", "D1": "J105.7", "D0": "J105.8"}
for n in range(22, 54):   # 2x18 header: pads 33/34 = D22/D23 ... 3/4 = D52/D53
    GIGA[f"D{n}"] = f"J107.{33 - (n - 22) // 2 * 2 + n % 2}"

m = {}
for i, sw in enumerate(["SW1", "SW2", "SW3", "SW4", "SW5"], 1):   # J11: FORWARD STOP SLOWER FASTER REVERSE GND
    m[f"{sw}.1"] = f"J11.{i}"; m[f"{sw}.2"] = "J11.6"
for j, (h, e) in (("J9", ("SW6", "SW7")), ("J10", ("SW8", "SW9"))):   # HOME, GND, END, GND (switch NC pin, C pin)
    m[f"{h}.2"] = f"{j}.1"; m[f"{h}.1"] = f"{j}.2"; m[f"{e}.2"] = f"{j}.3"; m[f"{e}.1"] = f"{j}.4"
for t, j in ((1, "J7"), (2, "J8")):
    for p in "1234": m[f"M{t}.{p}"] = f"{j}.{p}"                       # A1 black, A2 green, B1 red, B2 blue
for p in range(1, 17): m[f"DS1.{p}"] = f"J12.{p}"
m.update({"LS1.1": "J14.1", "LS1.2": "J14.2", "PP1.1": "J13.1", "PP1.2": "J13.2", "PP2.1": "J13.3", "PP2.2": "J13.4",
          "PS1.1": "J4.1", "PS1.2": "J4.2", "SW10.1": "J5.2", "SW10.2": "J5.1"})   # a switch has no polarity: PSU+ on the pin beside J4
for p in "1234": m[f"U2.{p}"] = f"J6.{p}"                              # buck: IN+, IN-, OUT+, OUT-

for pins in json.load(open("expected_shield.json")).values():
    for sp in pins:
        ref, pin = sp.split(".", 1)
        if ref == "A1": m[sp] = GIGA[name[pin]]
json.dump(dict(sorted(m.items())), open("pcb_map.json", "w"), indent=1)
json.dump({sp: name[sp[3:]] for sp in m if sp.startswith("A1.")}, open("giga_names.json", "w"), indent=1, sort_keys=True)
print(len(m), "pins mapped")
