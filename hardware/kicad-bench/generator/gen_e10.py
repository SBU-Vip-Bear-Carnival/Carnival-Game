# Rev E10: the whole game on ONE BTT Manta M5P V1.0 (replaces the 3 Unos of rev U3). One flat A2 sheet, same look as gen5 / gen_uno:
# real-looking parts, every connection a routed wire (or the ground / +5V symbol), the repo's wire colours, labels at the end of a lead (never inline).
#   python3 gen_e10.py ../e10       (then: kicad-cli sch export pdf ... ; see README "e10/")   writes expected_e10.json next to itself
# The TMC2209 drivers sit in the board's Motor1 / Motor2 sockets, so only their motor plugs are drawn.
import sys, os, re, json, uuid
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)      # gen5 reads gen4.py by relative path
import gen5
import kicore as K
from kicore import Sheet, U, G, CUSTOM
from wiring import Diagram
from gen5 import phys, pin, rect, txt

DATE, REV, PROJ = "2026-11-24", "E10", "carnival_e10"
CUSTOM["carnival:WS2812B_Strip"] = CUSTOM["carnival:WS2812B_Strip"].replace("x 29", "x 35")     # the bench strips are 35 LEDs

# ---- the M5P: one row per pin, "PORT MCU-pin" as printed on the board; "" = blank row. Pin number = the MCU pin (PD3) or PORT-PIN (M1-2B, EXP1-9)
LEFT = ("DCIN +,DCIN -,,EXP1-4 PD6,EXP1-3 PB3,EXP1-5 PB5,EXP1-6 PB4,EXP1-7 PB7,EXP1-8 PB6,EXP1-9 GND,EXP1-10 5V,,"
        "EXP2-3 PB8,EXP2-4 PB9,EXP2-5 PC10,EXP2-6 PB15,EXP2-7 PC12,EXP2-8 RESET,EXP2-9 GND" + "," * 12 + "TH0 PA1,TH0 GND" + "," * 6 + "TH1 PA2,TH1 GND").split(",")
RIGHT = ("M1 1B,M1 1A,M1 2A,M1 2B" + "," * 6 + "M2 1B,M2 1A,M2 2A,M2 2B" + "," * 4 + "MIN1 PD3,MIN1 GND,MIN1 5V,,MIN2 PD2,MIN2 GND,MIN2 5V,,"
         "MIN3 PC3,MIN3 GND,MIN3 5V,,MIN4 PC2,MIN4 GND,MIN4 5V,,RGB1 5V,RGB1 PC11,RGB1 GND,,RGB2 5V,RGB2 PC14,RGB2 GND").split(",")
def num(name):
    port, p = name.split()
    return p if re.fullmatch(r"P[A-D]\d+", p) else port if "-" in port else port + ("" if p in "+-" else "-") + p
ROWS = len(LEFT)
rows = lambda names, x, a: [pin(num(n), n, x, (ROWS // 2 - i) * G, a) for i, n in enumerate(names) if n]
CUSTOM["carnival:Manta_M5P"] = phys("Manta_M5P", "BIGTREETECH Manta M5P V1.0 (STM32G0B1), only the connectors the game uses; pin number = MCU pin", [(
    [rect(-15.24, (ROWS // 2 + 3) * G, 15.24, -(ROWS // 2 + 1) * G, "board", 0.3), txt("BTT Manta M5P V1.0", 0, (ROWS // 2 + 2) * G, 1.5), txt("STM32G0B1, 12 V in", 0, (ROWS // 2 + 1) * G, 1.0)],
    rows(LEFT, -17.78, 0) + rows(RIGHT, 17.78, 180))], "A", hidenum=True)

def build(OUT, order=None):
    os.makedirs(OUT, exist_ok=True); K.OUT = OUT; K.PROJ = PROJ; K.ROOT = str(uuid.uuid4())
    sh = Sheet("/" + K.ROOT); sh.uuid = K.ROOT; sh.tail = '(sheet_instances (path "/" (page "1")))'; sh.paper = "A2"; sh.date = DATE
    power = sh.power; sh.power = lambda name, x, y, out=None, hidev=False, vt=False: power(name, x, y, out, hidev and name == "GND", vt)   # rails say their name, ground stays bare
    D = Diagram(sh, 594, 420); D.block(482, 380, 594, 420); D.par = 0; N = D.net      # par 0: no spreading, so the LCD / button buses stay straight
    def P(lid, ref, val, x, y, **k):
        assert all(abs(v / G - round(v / G)) < 1e-6 for v in (x, y)), f"{ref} is off the 2.54 mm grid"
        D.part(lid, ref, val, x, y, **k)
    Y = lambda r: 129.54 + G * r        # sheet y of M5P row r (M5P at 297.18, 177.8)
    P("carnival:Manta_M5P", "A1", "Manta M5P V1.0 (BTT)", 297.18, 177.8, lab=(-14.0, -61.0))
    for (ref, num_), L in list(D.stublen.items()):      # signal leads are long enough to carry the net name at their end; rails get a short lead + symbol
        if ref == "A1": D.stublen[(ref, num_)] = 6 if re.fullmatch(r"P[A-D]\d+|M\d-\w+", num_) else 2
    D.stublen[("A1", "RGB1-5V")] = D.stublen[("A1", "RGB2-5V")] = 8        # the +5V name sits right of the DIN names, not on top of them
    # power: brick -> 4 A fuse -> 1N5822 (anode on the fuse side) -> DCIN+ (top left, in line with the DCIN+ row)
    P("carnival:PSU_12V", "J1", "12 V brick", 30.48, 132.08); P("carnival:F_H", "F1", "4A fuse", 68.58, Y(0), lab=(-5.08, 5.08)); P("carnival:D_H", "D1", "1N5822", 96.52, Y(0), lab=(-5.08, 5.08))
    P("power:PWR_FLAG", "#FLG01", "PWR_FLAG", 60.96, 165.1, textpad=False); P("power:PWR_FLAG", "#FLG02", "PWR_FLAG", 86.36, 165.1, textpad=False)
    for f in ("#FLG01", "#FLG02"):            # a flag's lead leaves downward, under the flag
        gx, gy, _, _ = D.pinpos[(f, "1")]; D.pinpos[(f, "1")] = (gx, gy, 0, 1)
    # left: LCD on EXP1 (pins up; each lead is as long as its row is high, so the wires run straight to the board), contrast pot, backlight resistor
    P("carnival:LCD1602_Module", "DS1", "16x2 LCD (HD44780)", 149.86, 185.42)
    for p, n in {"4": 11, "6": 10, "11": 9, "12": 8, "13": 7, "14": 6, "15": 4, "16": 1, "3": 5, "1": 1, "2": 2, "5": 2}.items(): D.stublen[("DS1", p)] = n
    P("carnival:POT_V", "RV1", "10k contrast", 78.74, 152.4, lab=(6.35, 5.08)); P("carnival:R_H", "R7", "330R backlight", 167.64, 154.94, lab=(-5.08, 3.81))
    # left: five buttons on EXP2 (signal on the right pin, ground on the left), two plates on TH0 / TH1
    for i, (r, v) in enumerate((("SW1", "FORWARD"), ("SW2", "SLOWER"), ("SW3", "STOP"), ("SW4", "FASTER"), ("SW5", "REVERSE"))):
        P("Switch:SW_Push", r, v, 233.68, Y(12) + 7.62 * i, lab=(-36.0, -1.27))
    P("carnival:Pressure_Plate", "PP1", "Pressure plate 1", 215.9, Y(30) + G, lab=(-30.0, -3.0)); P("carnival:Pressure_Plate", "PP2", "Pressure plate 2", 170.18, Y(37) + G, lab=(-30.0, -3.0))
    # right: two motor plugs (the TMC2209s are on the board), four limit switches in a staircase, two strips with 330R on DIN
    for t, m in ((1, "MT1"), (2, "MT2")): P("carnival:Stepper_NEMA17", m, f"Track {t} motor", 355.6, (Y(0) if t == 1 else Y(9)) + 5.08, lab=(12.7, -5.08))
    for i, (sw, v) in enumerate((("SW6", "T1 HOME"), ("SW7", "T1 END"), ("SW8", "T2 HOME"), ("SW9", "T2 END"))): P("carnival:Microswitch", sw, f"{v} limit", 401.32 + 40.64 * i, Y(16 + 4 * i) - 20.32); D.stublen[(sw, "2")] = 5
    for i, (r, j, c) in enumerate((("R3", "J2", "C4"), ("R4", "J3", "C8"))):
        P("carnival:R_H", r, "330R", 345.44, Y(33 + 4 * i), lab=(-5.08, -8.0)); P("carnival:WS2812B_Strip", j, f"WS2812B strip {i + 1}", 375.92, Y(33 + 4 * i), stub=3, lab=(49.0, -2.54))
        P("carnival:CP_V", c, "1000uF 10V", 469.9 + 30.48 * i, 218.44, lab=(5.0, -1.27))
    for i, (n, mcu, sw) in enumerate((("FORWARD", "PB8", "SW1"), ("SLOWER", "PB9", "SW2"), ("STOP", "PC10", "SW3"), ("FASTER", "PB15", "SW4"), ("REVERSE", "PC12", "SW5"))): N("BTN_" + n, ("A1", mcu), (sw, "2"))
    for t, m in ((1, "MT1"), (2, "MT2")):
        for c, a, mp in (("A2", "1B", "2"), ("A1", "1A", "1"), ("B1", "2A", "3"), ("B2", "2B", "4")): N(f"M{t}_{c}", ("A1", f"M{t}-{a}"), (m, mp))
    for n, mcu, sw in (("LIM_HOME1", "PD3", "SW6"), ("LIM_END1", "PD2", "SW7"), ("LIM_HOME2", "PC3", "SW8"), ("LIM_END2", "PC2", "SW9")): N(n, ("A1", mcu), (sw, "2"))
    for n, mcu, p in (("LCD_RS", "PD6", "4"), ("LCD_E", "PB3", "6"), ("LCD_D4", "PB5", "11"), ("LCD_D5", "PB4", "12"), ("LCD_D6", "PB7", "13"), ("LCD_D7", "PB6", "14")): N(n, ("A1", mcu), ("DS1", p))
    N("LCD_V0", ("RV1", "2"), ("DS1", "3")); N("LCD_LED_A", ("R7", "1"), ("DS1", "15"))
    for i, (r, j, mcu) in enumerate((("R3", "J2", "PC11"), ("R4", "J3", "PC14")), 1): N(f"STRIP{i}_DIN", ("A1", mcu), (r, "1")); N(f"STRIP{i}_R", (r, "2"), (j, "2"))
    N("PLATE1", ("A1", "PA1"), ("PP1", "1")); N("PLATE2", ("A1", "PA2"), ("PP2", "1"))
    N("+12V_BRICK", ("J1", "1"), ("F1", "1")); N("+12V_FUSED", ("F1", "2"), ("D1", "2")); N("+12V_DCIN", ("D1", "1"), ("A1", "DCIN+"))
    N("+5V", ("A1", "EXP1-10"), ("A1", "RGB1-5V"), ("A1", "RGB2-5V"), ("DS1", "2"), ("RV1", "1"), ("R7", "2"), ("J2", "1"), ("J3", "1"), ("C4", "1"), ("C8", "1"), ("#FLG02", "1"))
    N("GND", ("J1", "2"), ("A1", "DCIN-"), *[("A1", g) for g in ("EXP1-9", "EXP2-9", "TH0-GND", "TH1-GND", "RGB1-GND", "RGB2-GND", *[f"MIN{i}-GND" for i in range(1, 5)])],
      *[(f"SW{i}", "1") for i in range(1, 10)], *[("DS1", p) for p in ("1", "5", "16")], ("RV1", "3"), ("PP1", "2"), ("PP2", "2"), ("J2", "3"), ("J3", "3"), ("C4", "2"), ("C8", "2"), ("#FLG01", "1"))
    sig = [n for n in D.nets if n not in ("GND", "+5V")]
    D.symnets = {"GND", "+5V"}; order = order or sig; fails = D.run(order); build.order = order
    D.emit()
    for n in sig:        # name a net at the end of its board lead: the lead's end is where the wire starts, so the label never sits inside a wire run
        for p in D.nets[n]:
            if p[0] == "A1" and p in D.stubend and D.stublen[p] == 6:
                (x, y), _ = D.stubend[p]; dx = D.pinpos[p][2]
                sh.items.append(f'(label "{n}" (at {x*G:.2f} {y*G:.2f} {0 if dx < 0 else 180}) (effects (font (size 1.27 1.27) (bold yes)) (justify {"left" if dx < 0 else "right"} bottom)) (uuid {U()}))')
    for n, x, y in (("+12V_BRICK", 53.34, Y(0)), ("+12V_FUSED", 81.28, Y(0)), ("+12V_DCIN", 124.46, Y(0))):      # the rail names, on a side stub off the wire (a label inline would read as a part in series)
        sh.wire((x, y), (x, y - 7.62), n); sh.wire((x, y - 7.62), (x + 7.62, y - 7.62), n); sh.label("l", n, x + 7.62, y - 7.62, 1, 0)
        sh.items.append(f'(junction (at {x:.2f} {y:.2f}) (diameter 0) (color 0 0 0 0) (uuid {U()}))')
    sh.text("PWR_FLAG: tells the checker GND and 5 V are driven", 45.0, 183.0, 1.0)
    sh.text("CARNIVAL GAME - REV E10: THE WHOLE GAME ON ONE BTT MANTA M5P V1.0", 12.7, 12.7, 3.0, True)
    sh.text("Replaces the three Arduino Unos of rev U3, both LM2596 bucks, the 1k limit-switch resistors, the plate dividers and the troubleshooting LEDs. The M5P's own 5 V rail (5 A) feeds the LCD and both strips.\n"
            "Every connection is a routed wire, or the ground / +5V symbol at the pin (all grounds are one net). Pin names read PORT + MCU pin, as printed on the board: MIN1 PD3, EXP1-4 PD6, RGB1 PC11, TH0 PA1, M1 2B.\n"
            "Net names sit at the end of each board lead. PWR_FLAGs (left) only tell the checker that the brick and the board drive their rails.", 12.7, 20.32, 1.6)
    sh.text("12 V IN: the brick's + goes through the 4 A fuse F1 and the 1N5822 D1 (anode toward the fuse) to DCIN + (3rd screw); brick - goes to DCIN - (4th screw). The M5P has no reverse protection:\n"
            "the diode blocks a reversed brick, the fuse limits a short. 18 AWG solid. C4 / C8 (1000 uF) sit across each strip's input.",
            12.7, 95.0, 1.4)
    sh.text("BOARD SETTINGS (before power)", 12.7, 250.0, 2.0, True)
    sh.text("TMC2209 in Motor1 and Motor2 (EN to EN); Motor3-5 empty. UART jumper under Motor1 and Motor2. No DIAG jumpers (real limit switches).\n"
            "Driver power jumper on VBB, never HV (HV-IN stays empty). VUSB jumper OFF: no USB back-feed.\n"
            "Firmware upload: DFU (hold BOOT0, tap RESET) or the MCU card; stm32duino 'Generic G0B1RETx'.\n"
            "Test every driver port on day 1, before wiring the game (some M5P ports arrive dead).", 12.7, 256.0, 1.4)
    sh.text("MOTORS (M1 / M2)", 12.7, 282.0, 2.0, True)
    sh.text("TMC2209 on the board: M1 STEP PC8, DIR PC9, EN PA15, UART PD9; M2 STEP PA10, DIR PA14, EN PA13, UART PD8 (no wires). 0.61 A, 1/8 step.\n"
            "Coil A = 1A + 1B (black, green), coil B = 2A + 2B (red, blue). The plug on the board reads 2B 2A 1A 1B top to bottom;\n"
            "this symbol lists it the other way round so the wires don't cross. Buzzes but does not turn: swap the middle two wires.", 12.7, 288.0, 1.4)
    sh.text("LIMIT SWITCHES (MIN1-MIN4)", 12.7, 308.0, 2.0, True)
    sh.text("Wired NC: C to the middle (GND) pin, NC to the signal pin, 5 V pin empty, no resistor (the board filters). Closed at rest, so a cut wire reads as pressed.\n"
            "T1 HOME MIN1 PD3, T1 END MIN2 PD2, T2 HOME MIN3 PC3, T2 END MIN4 PC2. Stall detection, if wanted later, reads SG_RESULT over UART: no pin.", 12.7, 314.0, 1.4)
    sh.text("LCD, BUTTONS, STRIPS, PLATES", 12.7, 330.0, 2.0, True)
    sh.text("LCD on EXP1 (a RepRap 2004 LCD's pins): RS PD6 (4), E PB3 (3), D4-D7 PB5 PB4 PB7 PB6 (5-8); VDD = EXP1-10 (5 V), VSS + RW + K = EXP1-9 (GND). RV1 10k sets contrast, R7 330R limits the backlight.\n"
            "A 3.3 V MCU driving a 5 V LCD works on BTT boards: check the contrast on day 1.\n"
            "BUTTONS on EXP2: FORWARD 3, SLOWER 4, STOP 5, FASTER 6, REVERSE 7, each to EXP2-9 (GND), INPUT_PULLUP. NEVER EXP2-8: it is the MCU reset (left open here).\n"
            "STRIPS (WS2812B, 35 LEDs): RGB1 PC11, RGB2 PC14 through 330R to DIN; 5 V and GND from the board; 1000 uF across each strip's input.\n"
            "PLATES: TH0 PA1, TH1 PA2, a plate between the pin and GND only. The board's 4.7k pull-up to 3.3 V is the divider: no external resistor, recalibrate PRESSURE_THRESHOLD.", 12.7, 336.0, 1.4)
    sh.text("WIRE COLOURS  motor coil A: 1A black, 1B green | coil B: 2A red, 2B blue | +12V orange  +5V red  GND black | buttons teal  LCD brown  limit switches pink  LED data cyan  plates green", 12.7, 375.0, 1.4)
    sh.items = [re.sub(r'(\(property "Value" "PWR_FLAG" \(at [^)]*\))', r'\1 (hide yes)', re.sub(r'(\(property "Reference" "#[^"]*" \(at [^)]*\))', r'\1 (hide yes)', i)) if i.startswith("(symbol") else i for i in sh.items]
    sh.write("carnival_e10.kicad_sch", "Rev E10 - one Manta M5P", 1, rev=REV, c1="Rev E10: the whole game on one BTT Manta M5P V1.0",
             c2="Replaces the three Unos of rev U3")
    gen5.finish(OUT, PROJ)
    json.dump({n: sorted(f"{r}.{p}" for r, p in v if not r.startswith("#")) for n, v in D.nets.items()}, open(os.path.join(HERE, "expected_e10.json"), "w"), indent=1)
    return fails

if __name__ == "__main__":
    order = None      # rip-up and reroute: nets that failed go first on the next pass
    for attempt in range(8):
        f = build(os.path.abspath(sys.argv[1]), order)
        if not f: break
        failed = list(dict.fromkeys(n for n, _ in f)); order = failed + [n for n in build.order if n not in failed]
        print(f"pass {attempt+1}: {len(failed)} nets failed, rerouting them first:", failed)
    print("route failures:", f or "none")
