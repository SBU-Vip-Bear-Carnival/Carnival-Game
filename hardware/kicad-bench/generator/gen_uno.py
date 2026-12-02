# Rev U1/U2/U3: the 3-Arduino-Uno game (the GIGA R1 boards died). Same look as rev E's gen5.py: real-looking parts, every pin,
# every connection a real routed wire; one page per subsystem, nets cross pages by global label / power symbol.
#   python3 gen_uno.py ../uno            (then: kicad-cli sch export pdf ... ; see README "uno/")
# Pages: 1 master (sheet boxes + links + Rules), 2 Track Uno A1 + drivers U1/U2 + switches + motors, 3 Brain Uno A2 + LCD +
# plates + buttons, 4 Lights Uno A3 + strips, 5 Power (rev U2: two LM2596 bucks, +5V_LED for the strips, +5V_LOGIC for driver VIO). Checked by test_uno.py (netlist) and kicad-cli ERC.
# Rev U3 matches the bench firmware (firmware/uno): direct Brain D1 links (no 1k), T2 END on D13, strip 2 on A0, LCD contrast pot + 330R backlight.
import sys, os, re, uuid, math
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)      # gen5 reads gen4.py by relative path
import gen5
import kicore as K
from kicore import Sheet, U, G, CUSTOM
from wiring import Diagram

DATE, REV, PROJ = "2026-11-24", "U3", "carnival_uno"
UNO, LED5, LOGIC5, UNO5 = "carnival:Arduino_UNO_R3_M", "+5V_LED", "+5V_LOGIC", "+5V_A2"

# ---- symbols: the stock Uno, mirrored (digital pins on the right, analog on the left) so wires run toward the parts ----
def mirror(x):
    if not isinstance(x, list): return x
    if x and x[0] == "pin":
        return [["at", str(-float(i[1])), i[2], {"0": "180", "180": "0"}.get(i[3], i[3])] if isinstance(i, list) and i[0] == "at" else i for i in x]
    if x and x[0] == "rectangle":
        return [[i[0], str(-float(i[1])), i[2]] if isinstance(i, list) and i[0] in ("start", "end") else i for i in x]
    return [mirror(i) for i in x]
uno_txt = K.dump(mirror(K.libsym("MCU_Module", "Arduino_UNO_R3")))
CUSTOM[UNO] = uno_txt.replace('(symbol "Arduino_UNO_R3"', f'(symbol "{UNO}"', 1).replace('"Arduino_UNO_R3_', '"Arduino_UNO_R3_M_')
for rail in (LED5, LOGIC5, UNO5):      # a 5 V rail symbol per source, so a buck rail can never merge with an Uno's 5V pin or the other buck
    CUSTOM["power:" + rail] = K.dump(K.libsym("power", "+5V")).replace('(symbol "+5V"', f'(symbol "power:{rail}"', 1).replace('"+5V_', f'"{rail}_').replace('"+5V"', f'"{rail}"')

CUSTOM["carnival:WS2812B_Strip"] = CUSTOM["carnival:WS2812B_Strip"].replace("x 29", "x 35")     # the bench strips (lights.ino LED_COUNT)
PIN = {p[1]: p[0] for p in reversed(K.pins(K.libsym("MCU_Module", "Arduino_UNO_R3")))}      # pin name -> number
UGND = ("6", "7", "29")
def uno(name): return PIN[name]

class Diag(Diagram):
    hard = ()       # pins whose lead carries a global label: no wire may cross it
    def finish_pins(s, stub=2):
        super().finish_pins(stub)
        for p in s.hard:
            for c in s.stubend[p][1]: s.occ[c] = [s.pinnet[p], 'N']

# ---- sheets ------------------------------------------------------------------------------------------------------------
BOXES = []        # (name, title, file, page) of the sub-sheets, for the master page
class Page:
    def __init__(s, fn, title, n, root, W=420, H=297, paper="A3", par=3):
        s.fn, s.title, s.n = fn, title, n
        s.su = str(uuid.uuid4()); s.sh = Sheet(f"/{root}/{s.su}"); s.sh.uuid = str(uuid.uuid4()); s.sh.tail = ""; s.sh.paper = paper; s.sh.date = DATE
        s.D = Diag(s.sh, W, H); s.D.par = par; s.glabels = []; s.D.block(W - 112, H - 40, W, H)       # title block corner
        power = s.sh.power      # rails say their name at every pin; only ground stays bare
        s.sh.power = lambda name, x, y, out=None, hidev=False, vt=False: power(name, x, y, out, hidev and name == "GND", vt)
    def part(s, lid, ref, val, x, y, **k):
        assert all(abs(v / G - round(v / G)) < 1e-6 for v in (x, y)), f"{ref} is off the 2.54 mm grid"
        s.D.part(lid, ref, val, x, y, **k)
    def net(s, name, *pins): s.D.net(name, *pins)
    def ext(s, name, ref, num):
        """pin goes to another page: a global label sits on the pin, its lead reserves room for the text"""
        s.D.net(name, (ref, num)); s.glabels.append((name, ref, num)); s.pending.append((ref, num, math.ceil((len(name) * 1.3 + 4) / G)))
    pending = None
    def run(s, symnets, order=None):
        for ref, num, L in s.pending: s.D.stublen[(ref, num)] = L
        s.D.hard = [(r, n) for r, n, _ in s.pending]
        s.D.symnets = set(symnets)
        sig = [n for n in s.D.nets if n not in symnets and n not in {g[0] for g in s.glabels}]
        s.order = order or sig
        return s.D.run(s.order), sig
    def finish(s, sig, pinrefs, notes):
        D, sh = s.D, s.sh
        D.emit(); D.labels(sig)
        D.pinlabels(pinrefs, skip={g[0] for g in s.glabels})
        for name, ref, num in s.glabels:
            gx, gy, dx, dy = D.pinpos[(ref, num)]
            ang, just = {(1, 0): (0, "left"), (-1, 0): (180, "right"), (0, -1): (90, "left"), (0, 1): (270, "right")}[(dx, dy)]
            sh.items.append(f'(global_label "{name}" (shape passive) (at {gx*G:.2f} {gy*G:.2f} {ang}) (fields_autoplaced yes) (effects (font (size 1.0 1.0)) (justify {just})) (uuid {U()})'
                            f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {gx*G:.2f} {gy*G:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes))))')
        for (x, y, title, body) in notes:
            sh.text(title, x, y, 2.2, True); sh.text(body, x, y + 6.0, 1.5)
        sh.items = [re.sub(r'(\(property "Value" "PWR_FLAG" \(at [^)]*\))', r'\1 (hide yes)', re.sub(r'(\(property "Reference" "#[^"]*" \(at [^)]*\))', r'\1 (hide yes)', i)) if i.startswith("(symbol") else i for i in sh.items]
        sh.write(s.fn, s.title, s.n, rev=REV, c1=f"Rev U3: three Arduino Unos (TRACK A1, BRAIN A2, LIGHTS A3), page {s.n} of 5",
                 c2="Replaces the GIGA R1 version (rev E). U3: matches the bench firmware")

def note_block(page, x, y, w, h): page.D.block(x, y, x + w, y + h)

UPLOAD = ("Uploading to the Track or Lights Uno: pull ITS D0 wire first. Both D0s share the Brain's TX wire, and the other Uno's\n"
          "USB chip holds that wire HIGH through its 1k, so the upload's LOWs only reach ~2.5 V. The Brain lets go of it between commands.")

# ---- page 2: TRACK Uno A1 + two TMC2209 drivers + limit switches + motors ----------------------------------------------------
def track(root, order=None):
    pg = Page("track.kicad_sch", "2  Track Uno A1 + drivers U1/U2 + limit switches + motors", 2, root, par=0); pg.pending = []; P = pg.part
    P(UNO, "A1", "TRACK Uno (Arduino Uno R3)", 50.8, 127.0, stub=3, lab=(-38.1, -33.02))
    for t, (u, y, m, c, sa, sb) in {1: ("U1", 78.74, "M1", "C1", "SW6", "SW7"), 2: ("U2", 195.58, "M2", "C2", "SW8", "SW9")}.items():
        P("carnival:TMC2209_StepStick", u, f"TMC2209 driver {t}", 165.1, y, stub=3)
        P("carnival:Stepper_NEMA17", m, f"Track {t} motor (4-pin connector)", 264.16, y + 2.54, stub=3)
        P("carnival:CP_V", c, "100uF 25V", 205.74, y - 17.78)
        P("carnival:Microswitch", sa, f"Track {t} HOME limit", 320.04, y - 5.08, stub=3)
        P("carnival:Microswitch", sb, f"Track {t} END limit", 360.68, y - 5.08, stub=3)
    N = pg.net
    for t, u in ((1, "U1"), (2, "U2")):      # motor coils first: they get the straight runs
        for c, dp, mp in (("A2", "11", "2"), ("A1", "12", "1"), ("B1", "13", "3"), ("B2", "14", "4")): N(f"M{t}_{c}", (u, dp), (f"M{t}", mp))
    for t, (u, d0, d1, d2, d3, sa, sb, ha, hb) in {1: ("U1", "D2", "D3", "D4", "D7", "SW6", "SW7", "D5", "D6"), 2: ("U2", "D8", "D9", "D10", "A0", "SW8", "SW9", "D11", "D13")}.items():
        N(f"STEP{t}", ("A1", uno(d0)), (u, "2")); N(f"DIR{t}", ("A1", uno(d1)), (u, "1")); N(f"EN{t}", ("A1", uno(d2)), (u, "8"))
        N(f"PDN_UART{t}", ("A1", uno(d3)), (u, "5"))                      # TMC2209 RX = PDN_UART
        N(f"LIM_HOME{t}", ("A1", uno(ha)), (sa, "2")); N(f"LIM_END{t}", ("A1", uno(hb)), (sb, "2"))     # switches wired NC, C to GND
    pg.ext("BRAIN_TX", "A1", uno("D0/RX")); pg.ext("TRACK_TX", "A1", uno("D1/TX"))
    N("+12V", ("A1", uno("VIN")), ("U1", "9"), ("U2", "9"), ("C1", "1"), ("C2", "1"))
    N(LOGIC5, ("U1", "15"), ("U2", "15"))
    N("GND", *[("A1", g) for g in UGND], *[(u, p) for u in ("U1", "U2") for p in ("10", "16")], ("C1", "2"), ("C2", "2"),
      *[(sw, "1") for sw in ("SW6", "SW7", "SW8", "SW9")])
    note_block(pg, 12.7, 215, 150, 66); note_block(pg, 175, 255, 120, 28)
    fails, sig = pg.run({"GND", "+12V", LOGIC5}, order)
    return fails, pg, sig
TRACK_NOTES = [(12.7, 215.9, "TRACK UNO (A1)",
    "Drives both tracks through two TMC2209 drivers (UART mode: Uno D7 / A0 -> driver RX = PDN_UART, one wire each, write-only).\n"
    "A1 is the firmware's dummy RX for that UART: leave it unconnected. D12 is not used (its wire run is broken).\n"
    "STEP / DIR / EN: Track 1 on D2 / D3 / D4, Track 2 on D8 / D9 / D10.  MS1, MS2, CLK, TX are not used (no-connect).\n"
    "LIMIT SWITCHES wired NC: C -> GND, NC -> Uno pin, NO unused. Closed at rest (pin LOW), open when pressed\n"
    "(INPUT_PULLUP, pin HIGH): a cut wire reads as pressed. T1 HOME D5, T1 END D6, T2 HOME D11, T2 END D13.\n"
    "D13 also blinks the on-board LED at boot, so the closed NC switch there sees a brief drive; A2 is the better pin if it is rewired.\n"
    "MOTOR WIRES: black + green = one coil (A1 + A2), red + blue = the other coil (B1 + B2).\n"
    "VM from +12V with a 100 uF electrolytic (VM-GND) at each driver. Driver VIO from +5V_LOGIC (Buck B), never from an Uno.\n"
    "LINKS: D0 (RX) <- Brain D1 (TX), a direct wire. D1 (TX) -> Brain D7: REQUIRED, the Brain shows E3 without it.\n" + UPLOAD + "\n"
    "12 V OFF before touching any wire or driver."),
    (175.0, 255.5, "WIRE COLOURS", "motor coil A: A1 black, A2 green | coil B: B1 red, B2 blue\n+12V orange  +5V red  GND black  limit switches pink  STEP/DIR/EN gold")]

# ---- page 3: BRAIN Uno A2 + LCD + pressure plates + buttons ------------------------------------------------------------------
def brain(root, order=None):
    pg = Page("brain.kicad_sch", "3  Brain Uno A2 + LCD + pressure plates + buttons", 3, root); pg.pending = []; P = pg.part
    P(UNO, "A2", "BRAIN Uno (Arduino Uno R3)", 190.5, 101.6, stub=3, lab=(-38.1, -33.02))
    for i, (r, v) in enumerate([("SW1", "FORWARD"), ("SW2", "STOP"), ("SW3", "SLOWER"), ("SW4", "FASTER"), ("SW5", "REVERSE")]):
        P("Switch:SW_Push", r, v, 330.2, 83.82 + i * 25.4)
    P("carnival:LCD1602_Module", "DS1", "16x2 LCD (HD44780)", 256.54, 215.9, stub=6)
    P("carnival:POT_V", "RV1", "10k contrast", 203.2, 167.64); P("carnival:R_V", "R7", "330R", 292.1, 167.64)
    for i, (pp, r) in enumerate((("PP1", "R5"), ("PP2", "R6"))):
        y = 93.98 + i * 50.8
        P("carnival:Pressure_Plate", pp, f"Pressure plate {i+1} connector", 63.5, y)
        P("carnival:R_V", r, "10k", 119.38, y - 17.78)
    N = pg.net
    pg.ext("BRAIN_TX", "A2", uno("D1/TX")); pg.ext("TRACK_TX", "A2", uno("D7"))
    N("LCD_V0", ("RV1", "2"), ("DS1", "3")); N("LCD_LED_A", ("R7", "2"), ("DS1", "15"))
    for r, d, n in (("SW1", "D2", "FORWARD"), ("SW2", "D3", "STOP"), ("SW3", "D4", "SLOWER"), ("SW4", "D5", "FASTER"), ("SW5", "D6", "REVERSE")): N("BTN_" + n, ("A2", uno(d)), (r, "1"))
    for d, p, n in (("D9", "4", "LCD_RS"), ("D10", "6", "LCD_E"), ("D11", "11", "LCD_D4"), ("D12", "12", "LCD_D5"), ("D13", "13", "LCD_D6"), ("A2", "14", "LCD_D7")): N(n, ("A2", uno(d)), ("DS1", p))
    for i, (pp, r, a) in enumerate((("PP1", "R5", "A0"), ("PP2", "R6", "A1")), 1): N(f"PLATE{i}", ("A2", uno(a)), (r, "2"), (pp, "1"))
    N(UNO5, ("A2", uno("+5V")), ("DS1", "2"), ("RV1", "1"), ("R7", "1"), ("R5", "1"), ("R6", "1"))
    N("+12V", ("A2", uno("VIN")))
    N("GND", *[("A2", g) for g in UGND], *[("DS1", p) for p in ("1", "5", "16")], ("RV1", "3"), *[(f"SW{i}", "2") for i in range(1, 6)], ("PP1", "2"), ("PP2", "2"))
    note_block(pg, 12.7, 215, 130, 60); note_block(pg, 345, 130, 60, 50)
    fails, sig = pg.run({"GND", "+12V", UNO5}, order)
    return fails, pg, sig
BRAIN_NOTES = [(12.7, 215.9, "BRAIN UNO (A2)",
    "LCD 16x2 (HD44780, 4-bit): D9 RS, D10 E, D11 D4, D12 D5, D13 D6, A2 -> D7. VDD from A2's own 5V pin. VSS, RW, K to GND.\n"
    "CONTRAST: 10k pot RV1, ends to 5V and GND, wiper to V0; turn it until the text shows. BACKLIGHT: 5V -> 330R (R7) -> A.\n"
    "PRESSURE PLATES: A2's 5V -> 10k -> A0 -> plate 1 -> GND; same for plate 2 on A1. Stepping on a plate lowers its\n"
    "resistance, so the reading drops.\n"
    "BUTTONS: D2 FORWARD, D3 STOP, D4 SLOWER, D5 FASTER, D6 REVERSE, each to GND (INPUT_PULLUP).\n"
    "LINKS: D1 (TX) -> Track Uno D0 (RX) and Lights Uno D0 (RX), direct wires. No 1k: each Uno already has a 1k between its USB chip\n"
    "and D0, so with a second 1k the Brain's LOW only reached ~2.5 V. Direct, the Brain wins cleanly and a fight with a USB chip is\n"
    "capped at 5 mA. The Brain turns TX on only while sending. D7 <- Track Uno D1 (TX): REQUIRED, the Brain shows E3 without it.\n"
    + UPLOAD + "\nD8 (the firmware's spare serial TX, driven) and A3 stay unconnected.\n"
    "A2's 5V pin powers only the LCD and the plate dividers. VIN from +12V.")]

# ---- page 4: LIGHTS Uno A3 + two LED strips ------------------------------------------------------------------------------------
def lights(root, order=None):
    pg = Page("lights.kicad_sch", "4  Lights Uno A3 + LED strips", 4, root, 297, 210, "A4"); pg.pending = []; P = pg.part
    P(UNO, "A3", "LIGHTS Uno (Arduino Uno R3)", 50.8, 88.9, stub=3, lab=(-38.1, -33.02))
    for i, (r, j) in enumerate((("R3", "J2"), ("R4", "J3"))):
        y = 63.5 + i * 50.8
        P("carnival:R_H", r, "330R", 121.92, y); P("carnival:WS2812B_Strip", j, f"WS2812B strip {i+1} (35 LEDs)", 170.18, y, stub=3)
    N = pg.net
    pg.ext("BRAIN_TX", "A3", uno("D0/RX"))
    N("STRIP1_DIN", ("A3", uno("D8")), ("R3", "1")); N("STRIP1_R", ("R3", "2"), ("J2", "2"))
    N("STRIP2_DIN", ("A3", uno("A0")), ("R4", "1")); N("STRIP2_R", ("R4", "2"), ("J3", "2"))
    N(LED5, ("J2", "1"), ("J3", "1")); N("+12V", ("A3", uno("VIN")))
    N("GND", *[("A3", g) for g in UGND], ("J2", "3"), ("J3", "3"))
    note_block(pg, 12.7, 130, 200, 56)
    fails, sig = pg.run({"GND", "+12V", LED5}, order)
    return fails, pg, [n for n in sig if not n.endswith("_R")]      # the +5V_LED name sits where STRIP_R's label would go
LIGHTS_NOTES = [(12.7, 130.5, "LIGHTS UNO (A3)",
    "D8 -> 330R -> strip 1 DIN, A0 -> 330R -> strip 2 DIN (35 LEDs each). Each strip's 5V comes from +5V_LED (Buck A, never from the Uno's 5V pin), GND is common.\n"
    "D0 (RX) <- Brain Uno D1 (TX), a direct wire. D9 is not used.\n" + UPLOAD + "\n"
    "Uno VIN from +12V. The Uno's own 5V pin is not connected to anything.\n"
    "Full white on both strips can exceed the buck's rating: keep the brightness limit in the firmware (LM2596 = 3 A max).")]

# ---- page 5: power ---------------------------------------------------------------------------------------------------------------
def power(root, order=None):
    pg = Page("power.kicad_sch", "5  Power: 12 V brick, switch, fuse, two 5 V bucks", 5, root, 297, 210, "A4"); pg.pending = []; P = pg.part
    P("carnival:PSU_12V", "J1", "12 V brick connector", 50.8, 101.6)
    P("carnival:SW_H", "SW10", "Rocker switch", 86.36, 99.06); P("carnival:F_H", "F1", "4A fuse", 106.68, 99.06)
    P("carnival:Buck_Module_Phys", "BK1", "LM2596 buck A, set 5.0 V (LED strips)", 165.1, 71.12)
    P("carnival:Buck_Module_Phys", "BK2", "LM2596 buck B, set 5.0 V (driver VIO)", 165.1, 127.0)
    P("power:+12V", "#PWR901", "+12V", 119.38, 88.9, textpad=False); P("power:PWR_FLAG", "#FLG01", "PWR_FLAG", 127.0, 88.9, textpad=False)
    P(f"power:{LED5}", "#PWR902", LED5, 205.74, 53.34, textpad=False); P("power:PWR_FLAG", "#FLG02", "PWR_FLAG", 215.9, 53.34, textpad=False)
    P(f"power:{LOGIC5}", "#PWR903", LOGIC5, 205.74, 109.22, textpad=False); P("power:PWR_FLAG", "#FLG04", "PWR_FLAG", 218.44, 109.22, textpad=False)
    P("power:PWR_FLAG", "#FLG03", "PWR_FLAG", 81.28, 114.3, textpad=False)
    for f in ("#FLG01", "#FLG02", "#FLG03", "#FLG04", "#PWR901", "#PWR902", "#PWR903"):        # leads leave downward, under the symbol
        gx, gy, _, _ = pg.D.pinpos[(f, "1")]; pg.D.pinpos[(f, "1")] = (gx, gy, 0, 1)
    N = pg.net
    N("BRICK_12V", ("J1", "1"), ("SW10", "1")); N("SWITCHED_12V", ("SW10", "2"), ("F1", "1"))
    N("+12V", ("F1", "2"), ("#PWR901", "1"), ("#FLG01", "1"), ("BK1", "1"), ("BK2", "1"))
    N(LED5, ("BK1", "3"), ("#PWR902", "1"), ("#FLG02", "1")); N(LOGIC5, ("BK2", "3"), ("#PWR903", "1"), ("#FLG04", "1"))
    N("GND", ("J1", "2"), ("BK1", "2"), ("BK1", "4"), ("BK2", "2"), ("BK2", "4"), ("#FLG03", "1"))
    note_block(pg, 12.7, 143, 240, 58); note_block(pg, 12.7, 20, 260, 24)
    pg.sh.items.append(f'(rectangle (start 12.7 174.0) (end 172.0 199.0) (stroke (width 0.5) (type solid) (color 200 0 0 1)) (fill (type color) (color 255 245 215 1)) (uuid {U()}))')
    fails, sig = pg.run({"GND"}, order)
    return fails, pg, sig
POWER_NOTES = [(12.7, 20.5, "WHO USES WHAT",
    "+12V:       buck A IN+, buck B IN+, Track Uno A1 VIN, Brain Uno A2 VIN, Lights Uno A3 VIN, driver U1 VM (+100 uF), driver U2 VM (+100 uF)\n"
    "+5V_LED:    Buck A (BK1) -> LED strip 1 5V (J2) and LED strip 2 5V (J3) ONLY\n"
    "+5V_LOGIC:  Buck B (BK2) -> driver U1 VIO and driver U2 VIO ONLY\n"
    "NOT CONNECTED: every Uno's 5V pin. +5V_LED, +5V_LOGIC and each other stay apart. (A2's own 5V pin feeds only the LCD and the plate dividers.)\n"
    "GND:        brick -, both bucks IN- and OUT-, 3 Unos, 2 drivers, 2 strips, LCD, buttons, limit switches, plates."),
    (12.7, 144.0, "POWER",
    "12 V brick connector -> rocker switch -> 4 A fuse -> +12V. +12V goes to both buck IN+, to every Uno's VIN (A1, A2, A3) and to each driver's VM (with 100 uF to GND).\n"
    "Buck A OUT+ -> +5V_LED (strips). Buck B OUT+ -> +5V_LOGIC (driver VIO). SET BOTH BUCKS TO 5.0 V BEFORE CONNECTING ANYTHING.\n"
    "+5V_LED and +5V_LOGIC MUST NOT connect to any Uno 5V pin or to each other. The Unos run from VIN (and USB).\n"
    "One common GND: brick -, both bucks, both drivers, all three Unos, both strips, LCD, buttons, switches, plates.\n"
    "Power-up: USB first, then 12 V. Power-down: 12 V first. 12 V off before touching any wire or driver."),
    (15.0, 176.5, "Why no 3.3 V",
    "The Unos drive STEP/DIR/EN/RX at 5 V, so each driver's VIO must be 5 V too.\n"
    "VIO at 3.3 V would push current through the driver's input clamps onto the 3.3 V rail.\n"
    "If a GIGA (3.3 V logic) is ever used instead, set Buck B to 3.3 V.")]

# ---- page 1: master / overview -----------------------------------------------------------------------------------------------------
def master(root, pages):
    rs = Sheet("/" + root); rs.uuid = root; rs.tail = '(sheet_instances (path "/" (page "1")))'; rs.paper = "A3"; rs.date = DATE
    T = rs.text
    def line(pts, w=0.5, col="60 60 60"): rs.items.append(f'(polyline (pts {" ".join("(xy %.2f %.2f)" % p for p in pts)}) (stroke (width {w}) (type default) (color {col} 1)) (uuid {U()}))')
    def arrow(pts, col):
        line(pts, 0.6, col); (x0, y0), (x1, y1) = pts[-2], pts[-1]; n = math.hypot(x1 - x0, y1 - y0); ux, uy = (x1 - x0) / n, (y1 - y0) / n
        line([(x1 - 3 * ux - 1.6 * uy, y1 - 3 * uy + 1.6 * ux), (x1, y1), (x1 - 3 * ux + 1.6 * uy, y1 - 3 * uy - 1.6 * ux)], 0.6, col)
    T("CARNIVAL GAME - 3 ARDUINO UNO WIRING (rev U3)", 12.7, 14.0, 4.5, True)
    T("The GIGA R1 boards died. The game now runs on three Arduino Uno R3 boards: TRACK (A1), BRAIN (A2) and LIGHTS (A3).\n"
      "Each box below is a page (double-click it in KiCad). Signals cross pages by global label, rails by power symbol.", 12.7, 24.0, 2.0)
    W, H, Y = 100.0, 58.0, 48.0
    box = {"track": (15.24, Y), "brain": (160.02, Y), "lights": (304.8, Y)}
    inside = {"track": "A1  TRACK Uno (Arduino Uno R3)\n\nD2 D3 D4 D7   -> driver 1 STEP DIR EN RX\nD8 D9 D10 A0   -> driver 2 STEP DIR EN RX\nD5 D6 D11 D13  -> limit switches (NC)\nA1 D12        not connected\n"
                       "D0 (RX) <- Brain D1 (direct)\nD1 (TX) -> Brain D7 (required)\n2x TMC2209, 2x motor, 4x limit switch",
              "brain": "A2  BRAIN Uno (Arduino Uno R3)\n\nD9-D13 + A2 -> LCD 16x2 (4-bit)\nA0 A1       <- pressure plates 1 2\nD2-D6       <- 5 buttons\n"
                       "D1 (TX) -> Track D0 (direct)\nD1 (TX) -> Lights D0 (direct)\nD7 (RX) <- Track D1 (TX)\nRV1 10k LCD contrast, R7 330R backlight",
              "lights": "A3  LIGHTS Uno (Arduino Uno R3)\n\nD8 -> 330R -> LED strip 1 DIN\nA0 -> 330R -> LED strip 2 DIN\nstrip 5V from +5V_LED (Buck A)\n"
                        "D0 (RX) <- Brain D1 (direct)", "power": "12 V brick -> rocker -> 4 A fuse -> +12V\n+12V -> 2 buck IN+, every Uno VIN, driver VM\n"
                        "Buck A -> +5V_LED -> strip 5V only\nBuck B -> +5V_LOGIC -> driver VIO only\nneither touches a Uno 5V pin"}
    box["power"] = (160.02, 150.0)
    for name, title, fn, n, su in pages:
        x, y = box[name]; h = H if name != "power" else 40.0; title = title.split(":")[0]
        rs.items.append(f'(sheet (at {x:.2f} {y:.2f}) (size {W:.2f} {h:.2f}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (stroke (width 0.3) (type solid)) (fill (color 255 255 225 1)) (uuid "{su}")'
            f'(property "Sheetname" "{n}  {title}" (at {x:.2f} {y-0.7:.2f} 0) (effects (font (size 2.0 2.0) (bold yes)) (justify left bottom)))'
            f'(property "Sheetfile" "{fn}" (at {x:.2f} {y+h+0.6:.2f} 0) (effects (font (size 1.27 1.27)) (justify left top)))'
            f'(instances (project "{PROJ}" (path "/{root}" (page "{n}")))))')
        T(inside[name], x + 3.0, y + 3.0, 1.7)
    NAVY = "0 0 130"
    arrow([(160.02, 70.0), (115.24, 70.0)], NAVY); T("A2 D1 (TX)\n-> direct ->\nA1 D0 (RX)", 121.0, 60.0, 1.6)
    arrow([(115.24, 94.0), (160.02, 94.0)], NAVY); T("A1 D1 (TX) -> A2 D7\n(required)", 121.0, 86.0, 1.6)
    arrow([(260.02, 70.0), (304.8, 70.0)], NAVY); T("A2 D1 (TX)\n-> direct ->\nA3 D0 (RX)", 266.0, 60.0, 1.6)
    ORANGE, RED, PURPLE = "235 120 0", "210 0 0", "170 0 170"        # +12V feeds all three Unos; +5V_LOGIC the drivers (page 2), +5V_LED the strips (page 4)
    for pts in ([(190.0, 150.0), (190.0, 126.0), (50.0, 126.0), (50.0, 106.0)], [(190.0, 126.0), (190.0, 106.0)], [(190.0, 126.0), (340.0, 126.0), (340.0, 106.0)]):
        arrow(pts, ORANGE)
    arrow([(230.0, 150.0), (230.0, 136.0), (85.0, 136.0), (85.0, 106.0)], RED); arrow([(250.0, 150.0), (250.0, 144.0), (370.0, 144.0), (370.0, 106.0)], PURPLE)
    T("+12V -> VIN of every Uno", 100.0, 122.0, 1.6); T("+5V_LOGIC (Buck B) -> driver VIO (page 2)", 98.0, 138.0, 1.6); T("+5V_LED (Buck A) -> strip 5V (page 4)", 262.0, 146.0, 1.6)
    rs.items.append(f'(rectangle (start 15.24 150.0) (end 140.0 240.0) (stroke (width 0.6) (type solid) (color 200 0 0 1)) (fill (type color) (color 255 235 235 1)) (uuid {U()}))')
    T("RULES", 19.0, 154.0, 3.0, True)
    T("1. 12 V OFF before touching any wire or driver.\n    No probes or screwdrivers on a live driver.\n\n2. Driver VIO comes from the logic buck (+5V_LOGIC), never from an Uno.\n\n"
      "3. 330 ohm on the strip data lines. Uno-to-Uno links are direct wires.\n\n4. Uploading to the Track or Lights Uno: pull its D0 wire first.\n\n5. Power-up: USB first, then 12 V.", 19.0, 163.0, 2.0)
    T("KEY\nA1 Track Uno   A2 Brain Uno   A3 Lights Uno\nU1 U2 TMC2209 drivers (track 1, 2)   M1 M2 motors\nSW6-SW9 limit switches (NC)   SW1-SW5 buttons\n"
      "DS1 LCD   PP1 PP2 pressure plates   RV1 10k pot   R7 330R   R3 R4 330R\nJ1 12 V brick   J2 J3 LED strips   BK1 Buck A   BK2 Buck B   F1 fuse   SW10 rocker\n\n"
      "One common GND: brick, bucks, drivers, 3 Unos, strips, LCD.\nWires: +12V orange, +5V_LOGIC red, +5V_LED purple, serial links navy.", 160.02, 197.0, 1.6)
    T("CHANGES IN U3 (2026-11-24): matches the bench firmware", 270.0, 154.0, 2.0, True)
    T("Links: R1 and R2 (1k) are gone. Brain D1 -> Track D0 and Brain D1 -> Lights D0 are direct\n"
      "wires. Each Uno already has a 1k between its USB chip and D0, so with a second 1k the Brain's\n"
      "LOW only reached ~2.5 V; direct, the Brain wins cleanly and a fight with a USB chip is capped\n"
      "at 5 mA. Track D1 -> Brain D7 is required (the Brain shows E3 without it).\n"
      "Track: T2 END moved off D12 (broken run) to D13; A1, the UART's dummy RX, stays unconnected.\n"
      "Lights: strip 2 data on A0 (was D9), still through its 330R; the strips are 35 LEDs.\n"
      "LCD: 10k contrast pot RV1 on V0 (was V0 to GND); 330R R7 in series with the backlight A.\n"
      "Uploading to the Track or Lights Uno: pull its D0 wire first (page 3 says why).", 270.0, 160.0, 1.6)
    rs.write(f"{PROJ}.kicad_sch", "Rev U3 - master overview", 1, rev=REV, c1="Rev U3: three Arduino Unos (TRACK A1, BRAIN A2, LIGHTS A3), page 1 of 5: overview",
             c2="Replaces the GIGA R1 version (rev E). U3: matches the bench firmware")

def build(OUT):
    os.makedirs(OUT, exist_ok=True); K.OUT = OUT; K.PROJ = PROJ; root = K.ROOT = str(uuid.uuid4()); pages = []
    for builder, notes, pinrefs in ((track, TRACK_NOTES, {"A1"}), (brain, BRAIN_NOTES, {"A2"}), (lights, LIGHTS_NOTES, {"A3"}), (power, POWER_NOTES, set())):
        order = None
        for attempt in range(8):
            fails, pg, sig = builder(root, order)
            if not fails: break
            failed = list(dict.fromkeys(n for n, _ in fails)); order = failed + [n for n in pg.order if n not in failed]
            print(f"{pg.fn} pass {attempt+1}: {len(failed)} nets failed, rerouting them first:", failed)
        else: raise SystemExit(f"{pg.fn}: route failures {fails}")
        pg.finish(sig, pinrefs, notes); pages.append((pg.fn.split(".")[0], pg.title.split("  ", 1)[1], pg.fn, pg.n, pg.su))
    master(root, pages)
    gen5.finish(OUT, PROJ)
    print("pages:", [p[2] for p in pages])

if __name__ == "__main__":
    build(os.path.abspath(sys.argv[1]))
