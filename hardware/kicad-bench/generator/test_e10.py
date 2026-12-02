"""Rev E10 (the whole game on one BIGTREETECH Manta M5P V1.0): the pin table in the plan note, checked three ways.
1. every pin-table row is a net in expected_e10.json (the generator's intended connection list);
2. the KiCad netlist of e10/carnival_e10.kicad_sch equals that json exactly (nothing missing, no stray joins);
3. the Unos, bucks, 1k limit resistors and plate dividers are gone, EXP2 pin 8 (MCU reset) is alone, the title says rev E10.

Run from this folder:  python3 -m unittest -v test_e10     (the netlist tests need kicad-cli; skipped without it)
Pins are REF.NUMBER. M5P (A1) numbers are the MCU pin (PD3) or PORT-PIN (M1-2B, EXP1-9, DCIN+); the sheet prints "MIN1 PD3", "M1 2B".
"""
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
E10 = os.path.abspath(os.path.join(HERE, "..", "e10"))
SCH = os.path.join(E10, "carnival_e10.kicad_sch")
EXPORTS = os.path.join(HERE, "..", "exports")
PDFS = ("Carnival Game schematics rev E10 (one Manta M5P) - everything.pdf", "Carnival rev E10 wiring booklet.pdf")
CLI = shutil.which("kicad-cli") or "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"

# every pair must sit on one net. GND anchor = EXP1-9 (the board's ground); all grounds are one net
V5, GND = "A1.EXP1-10", "A1.EXP1-9"
CONN = [
    # Track 1 / 2 motor on M1 / M2 (the TMC2209 sits in the board's Motor1 / Motor2 socket): coil A = 1A + 1B (black, green), coil B = 2A + 2B (red, blue)
    ("A1.M1-1A", "MT1.1"), ("A1.M1-1B", "MT1.2"), ("A1.M1-2A", "MT1.3"), ("A1.M1-2B", "MT1.4"),
    ("A1.M2-1A", "MT2.1"), ("A1.M2-1B", "MT2.2"), ("A1.M2-2A", "MT2.3"), ("A1.M2-2B", "MT2.4"),
    # limit switches on MIN1..MIN4: C to the middle GND pin, NC to the signal, no 1k
    ("A1.PD3", "SW6.2"), ("A1.PD2", "SW7.2"), ("A1.PC3", "SW8.2"), ("A1.PC2", "SW9.2"),
    ("SW6.1", "A1.MIN1-GND"), ("SW7.1", "A1.MIN2-GND"), ("SW8.1", "A1.MIN3-GND"), ("SW9.1", "A1.MIN4-GND"),
    # LCD 16x2 on EXP1: RS PD6 (4), E PB3 (3), D4 PB5 (5), D5 PB4 (6), D6 PB7 (7), D7 PB6 (8); VDD EXP1-10 (5 V); VSS, RW, K EXP1-9 (GND)
    ("A1.PD6", "DS1.4"), ("A1.PB3", "DS1.6"), ("A1.PB5", "DS1.11"), ("A1.PB4", "DS1.12"), ("A1.PB7", "DS1.13"), ("A1.PB6", "DS1.14"),
    ("DS1.2", V5), ("DS1.1", GND), ("DS1.5", GND), ("DS1.16", GND),
    ("RV1.1", V5), ("RV1.3", GND), ("RV1.2", "DS1.3"), ("R7.2", V5), ("R7.1", "DS1.15"),     # 10k contrast pot on V0, 330R on the backlight
    # buttons on EXP2: FORWARD 3 PB8, SLOWER 4 PB9, STOP 5 PC10, FASTER 6 PB15, REVERSE 7 PC12; each to EXP2-9 (GND). Never EXP2-8
    ("A1.PB8", "SW1.2"), ("A1.PB9", "SW2.2"), ("A1.PC10", "SW3.2"), ("A1.PB15", "SW4.2"), ("A1.PC12", "SW5.2"),
    *[(f"SW{i}.1", "A1.EXP2-9") for i in range(1, 6)],
    # LED strips on RGB1 / RGB2: DIN through 330R, 5 V and GND from the board, 1000 uF across each strip input
    ("A1.PC11", "R3.1"), ("R3.2", "J2.2"), ("A1.PC14", "R4.1"), ("R4.2", "J3.2"),
    ("A1.RGB1-5V", "J2.1"), ("A1.RGB1-GND", "J2.3"), ("A1.RGB2-5V", "J3.1"), ("A1.RGB2-GND", "J3.3"),
    ("C4.1", "J2.1"), ("C4.2", "J2.3"), ("C8.1", "J3.1"), ("C8.2", "J3.3"),
    ("J2.1", V5), ("J3.3", GND),
    # pressure plates on TH0 / TH1: plate between the pin and GND, no external resistor
    ("A1.PA1", "PP1.1"), ("PP1.2", "A1.TH0-GND"), ("A1.PA2", "PP2.1"), ("PP2.2", "A1.TH1-GND"),
    # 12 V brick + -> 4 A fuse -> 1N5822 (anode on the fuse side) -> DCIN+; brick - -> DCIN-
    ("J1.1", "F1.1"), ("F1.2", "D1.2"), ("D1.1", "A1.DCIN+"), ("J1.2", "A1.DCIN-"),
]
APART = [("J1.1", "J1.2"), ("F1.1", "F1.2"), ("F1.2", "D1.1"), ("A1.DCIN+", "A1.DCIN-"), ("A1.DCIN+", V5), (V5, GND), ("DS1.3", GND), ("DS1.3", V5), ("DS1.15", V5)]
ALONE = ["A1.EXP2-8", *[f"A1.MIN{i}-5V" for i in range(1, 5)], *[f"SW{i}.3" for i in range(6, 10)], *[f"DS1.{i}" for i in range(7, 11)]]   # EXP2-8 = MCU reset
VALUES = {"A1": "MantaM5P", "F1": "4A", "D1": "1N5822", "RV1": "10k", "R7": "330R", "R3": "330R", "R4": "330R", "C4": "1000uF", "C8": "1000uF"}   # value starts with this


class PinTable(unittest.TestCase):
    def test_rows_in_expected_json(self):
        nets = [set(v) for v in json.load(open(os.path.join(HERE, "expected_e10.json"))).values()]
        for a, b in CONN:
            with self.subTest(a=a, b=b):
                self.assertTrue(any(a in n and b in n for n in nets), f"{a} and {b} are not one net in expected_e10.json")
        for a, b in APART:
            with self.subTest(a=a, b=b):
                self.assertFalse(any(a in n and b in n for n in nets), f"{a} and {b} must NOT be one net")
        self.assertFalse(any("A1.EXP2-8" in n for n in nets), "nothing may sit on EXP2-8 (MCU reset)")


@unittest.skipUnless(os.path.exists(CLI), "kicad-cli not installed")
class Netlist(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = os.path.join(tempfile.mkdtemp(), "e10.xml")
        subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, SCH], check=True, capture_output=True)
        root = ET.parse(out).getroot()
        cls.comp = {c.get("ref"): (c.findtext("value") or "").replace(" ", "") + " " + (c.find("libsource").get("part") if c.find("libsource") is not None else "") for c in root.find("components")}
        cls.got = [sorted(f"{n.get('ref')}.{n.get('pin')}" for n in net if not n.get("ref").startswith("#")) for net in root.find("nets")]

    def test_netlist_equals_expected_json(self):
        want = {tuple(v) for v in json.load(open(os.path.join(HERE, "expected_e10.json"))).values()}
        got = {tuple(g) for g in self.got if len(g) > 1}
        self.assertEqual(sorted(want - got), [], "intended nets missing or wrong in the schematic")
        self.assertEqual(sorted(got - want), [], "unexpected joins in the schematic")

    def test_unused_pins_alone(self):
        for a in ALONE:
            with self.subTest(pin=a):
                self.assertEqual([g for g in self.got if a in g], [[a]], f"{a} should be no-connect")

    def test_values(self):
        for ref, v in VALUES.items():
            self.assertTrue(self.comp[ref].startswith(v), f"{ref} is {self.comp[ref]}, want {v}")

    def test_old_parts_are_gone(self):
        for ref, v in self.comp.items():
            self.assertNotRegex(v, r"(?i)uno|lm2596|buck|xl4015", f"{ref} {v}: rev U3 / E.9 part left over")
        self.assertEqual({r for r in self.comp if re.fullmatch(r"R\d+", r)}, {"R3", "R4", "R7"}, "only the 330R strip and backlight resistors remain (no 1k limit, no 10k plate divider)")
        self.assertFalse([r for r, v in self.comp.items() if v.startswith("100nF")], "no plate-divider 100nF")


class Files(unittest.TestCase):
    def test_title_says_rev_e10_with_credits(self):
        text = open(SCH, encoding="utf-8").read()
        for want in ('(rev "E10")', "Rev E10", "Manta M5P", "Designed by Lionel Weng", "Director: Dr. Chan", "SBU VIP Bear Carnival"):
            self.assertIn(want, text)

    def test_labels_sit_on_stubs_not_inline(self):
        # a net label may end a wire or a lead, never sit strictly inside a wire run (it would read as a part in series)
        text = open(SCH, encoding="utf-8").read()
        wires = [tuple(map(float, w)) for w in re.findall(r'\(wire \(pts \(xy ([-\d.]+) ([-\d.]+)\) \(xy ([-\d.]+) ([-\d.]+)\)\)', text)]
        for name, x, y in re.findall(r'\(label "([^"]+)" \(at ([-\d.]+) ([-\d.]+)', text):
            x, y = float(x), float(y)
            inside = [w for w in wires if (abs(w[0] - w[2]) < 1e-6 and abs(x - w[0]) < 1e-6 and min(w[1], w[3]) < y < max(w[1], w[3]))
                      or (abs(w[1] - w[3]) < 1e-6 and abs(y - w[1]) < 1e-6 and min(w[0], w[2]) < x < max(w[0], w[2]))]
            self.assertEqual(inside, [], f"label {name} at {x} {y} sits inside a wire run")

    def test_pdfs_exist(self):
        for f in PDFS:
            self.assertGreater(os.path.getsize(os.path.join(EXPORTS, f)), 10000, f)


class BookletPlugs(unittest.TestCase):
    """Close-up pages: the plug from its wire end, ribs up, left to right. Flipped, MIN shorts 5 V to GND and RGB kills the strip."""

    def test_crimp_order(self):
        import booklet_e10 as b
        self.assertEqual(b.crimp_order("motor"), ["1B", "1A", "2A", "2B"])     # board: 2B..1B top to bottom, ribs toward the drivers (left)
        self.assertEqual(b.crimp_order("switch"), ["signal", "GND", "5V"])     # board: signal top, ribs toward the drivers (right)
        self.assertEqual(b.crimp_order("strip"), ["GND", "DIN", "5V"])         # board: 5V left, ribs toward the CPU (down)
        self.assertEqual(b.crimp_order("plate"), ["GND", "signal"])            # board: GND left, ribs toward TH0/TH1 (up)


class BookletDupont(unittest.TestCase):
    """No ribbon cable and no breakout board on the bench: the LCD and button pages wire Dupont jumpers straight onto the EXP header pins."""

    def test_no_ribbon_and_lcd_map(self):
        import booklet_e10 as b
        pages = [html.unescape(" ".join(re.findall(r"<text[^>]*>(.*?)</text>", svg))) for svg in b.build_pages()]
        left = re.sub(r"(?i)\bno (ribbon|breakout)", "", " ".join(pages))
        self.assertIsNone(re.search(r"(?i)ribbon|breakout|\bIDC\b", left))
        lcd = next(p for p in pages if "LCD on EXP1" in p)
        for pin, sig, lcdpin in ((3, "E", 6), (4, "RS", 4), (5, "D4", 11), (6, "D5", 12), (7, "D6", 13), (8, "D7", 14)):
            self.assertIn(f"{pin} {sig} -> {lcdpin}", lcd)


if __name__ == "__main__":
    unittest.main()
