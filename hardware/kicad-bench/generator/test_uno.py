"""Rev U3 (3 Arduino Unos, two LM2596 bucks, direct Uno links, LCD contrast pot): the exported KiCad netlist of uno/carnival_uno.kicad_sch must contain every
connection the owner listed. Buck A makes +5V_LED (strips only), Buck B makes +5V_LOGIC (driver VIO only); neither may touch
a Uno 5V pin or the other.

Run from this folder:  python3 -m unittest -v test_uno     (needs kicad-cli; skipped without it)
Pins are written REF.PIN, PIN = the pin's name or number as it prints on the sheet. A pin name that repeats (GND)
means every pin of that name.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
UNO = os.path.abspath(os.path.join(HERE, "..", "uno"))
SCH = os.path.join(UNO, "carnival_uno.kicad_sch")
PDF = os.path.join(HERE, "..", "exports", "Carnival Game schematics rev U3 (3 Unos) - everything.pdf")
CLI = shutil.which("kicad-cli") or "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"

GND, V12, V5L, V5G = "J1.-V", "F1.2", "BK1.OUT+", "BK2.OUT+"     # one anchor pin per rail (V5L = +5V_LED, V5G = +5V_LOGIC)
UNOS = ("A1", "A2", "A3")

# every pair must sit on one net
CONN = [
    # Track Uno A1 -> driver 1 / 2 (RX = PDN_UART), limit switches wired NC, C to GND
    ("A1.D2", "U1.STEP"), ("A1.D3", "U1.DIR"), ("A1.D4", "U1.EN"), ("A1.D7", "U1.RX"),
    ("A1.D5", "SW6.NC"), ("A1.D6", "SW7.NC"), ("SW6.C", GND), ("SW7.C", GND),
    ("A1.D8", "U2.STEP"), ("A1.D9", "U2.DIR"), ("A1.D10", "U2.EN"), ("A1.A0", "U2.RX"),
    ("A1.D11", "SW8.NC"), ("A1.D13", "SW9.NC"), ("SW8.C", GND), ("SW9.C", GND),
    # serial links, direct wires (U3: no 1k): Brain TX -> Track RX and Lights RX; Track TX -> Brain D7
    ("A2.D1/TX", "A1.D0/RX"), ("A2.D1/TX", "A3.D0/RX"), ("A1.D1/TX", "A2.D7"),
    # drivers: VM from +12V with a 100 uF cap, VIO from the buck, GND, motor coils
    ("U1.VM", V12), ("C1.1", V12), ("C1.2", GND), ("U2.VM", V12), ("C2.1", V12), ("C2.2", GND),
    ("U1.GND", GND), ("U2.GND", GND), ("U1.VIO", V5G), ("U2.VIO", V5G),
    ("U1.A1", "M1.A1/black"), ("U1.A2", "M1.A2/green"), ("U1.B1", "M1.B1/red"), ("U1.B2", "M1.B2/blue"),
    ("U2.A1", "M2.A1/black"), ("U2.A2", "M2.A2/green"), ("U2.B1", "M2.B1/red"), ("U2.B2", "M2.B2/blue"),
    # Brain Uno A2: LCD 16x2, 4-bit
    ("A2.D9", "DS1.RS"), ("A2.D10", "DS1.E"), ("A2.D11", "DS1.D4"), ("A2.D12", "DS1.D5"), ("A2.D13", "DS1.D6"), ("A2.A2", "DS1.D7"),
    ("DS1.VSS", GND), ("DS1.RW", GND), ("DS1.K", GND), ("DS1.VDD", "A2.+5V"),
    ("RV1.1", "A2.+5V"), ("RV1.3", GND), ("RV1.2", "DS1.V0"), ("R7.1", "A2.+5V"), ("R7.2", "DS1.A"),     # 10k contrast pot, 330R backlight
    # pressure plates: A2 5V -> 10k -> A0 / A1 -> plate -> GND
    ("A2.+5V", "R5.1"), ("R5.2", "A2.A0"), ("A2.A0", "PP1.FOIL_TOP"), ("PP1.FOIL_BOT", GND),
    ("A2.+5V", "R6.1"), ("R6.2", "A2.A1"), ("A2.A1", "PP2.FOIL_TOP"), ("PP2.FOIL_BOT", GND),
    # buttons to GND (INPUT_PULLUP)
    ("A2.D2", "SW1.1"), ("A2.D3", "SW2.1"), ("A2.D4", "SW3.1"), ("A2.D5", "SW4.1"), ("A2.D6", "SW5.1"),
    *[(f"SW{i}.2", GND) for i in range(1, 6)],
    # Lights Uno A3: 330 R on strip data, strips powered from the buck
    ("A3.D8", "R3.1"), ("R3.2", "J2.DIN"), ("A3.A0", "R4.1"), ("R4.2", "J3.DIN"),
    ("J2.+5V", V5L), ("J2.GND", GND), ("J3.+5V", V5L), ("J3.GND", GND),
    # power: brick -> rocker -> fuse -> +12V -> both buck IN+ and every Uno VIN; one common GND
    ("J1.+V", "SW10.1"), ("SW10.2", "F1.1"), ("BK1.IN+", V12), ("BK1.IN-", GND), ("BK1.OUT-", GND), ("BK2.IN+", V12), ("BK2.IN-", GND), ("BK2.OUT-", GND),
    *[(f"{a}.VIN", V12) for a in UNOS], *[(f"{a}.GND", GND) for a in UNOS],
]
# these must NOT share a net
APART = [("DS1.V0", GND), ("DS1.V0", "A2.+5V"), ("DS1.A", "A2.+5V"), (V12, V5L), (V12, V5G), (V12, GND), (V5L, V5G), (V5L, GND), (V5G, GND)] + [(f"{a}.+5V", v) for a in UNOS for v in (V5L, V5G)]
# unused pins that must stay alone on their net (no connect)
ALONE = ["U1.MS1", "U1.MS2", "U1.CLK", "U1.TX", "U2.MS1", "U2.MS2", "U2.CLK", "U2.TX",
         "SW6.NO", "SW7.NO", "SW8.NO", "SW9.NO", "A1.+5V", "A3.+5V",
         "A1.A1", "A1.D12", "A2.D8", "A3.D9"]     # A1: firmware-only dummy RX; D12: dead run; A2.D8: SoftwareSerial spare TX
VALUES = {"RV1": "10k", "R7": "330R", "R3": "330R", "R4": "330R", "R5": "10k", "R6": "10k", "C1": "100uF", "C2": "100uF", "F1": "4A", "BK1": "LM2596", "BK2": "LM2596"}   # value starts with this


@unittest.skipUnless(os.path.exists(CLI), "kicad-cli not installed")
class UnoNetlist(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = os.path.join(tempfile.mkdtemp(), "uno.xml")
        subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, SCH], check=True, capture_output=True)
        root = ET.parse(out).getroot()
        cls.node, cls.value, cls.count, cls.members = {}, {}, {}, {}    # (ref, name or number) -> [net ids]; ref -> value; net id -> pin count / (ref, pin number) set
        for c in root.find("components"):
            cls.value[c.get("ref")] = (c.findtext("value") or "").replace(" ", "")
        for i, net in enumerate(root.find("nets")):
            cls.count[i] = len(net); cls.members[i] = {(n.get("ref"), n.get("pin")) for n in net}
            for n in net:
                fn = n.get("pinfunction") or ""      # KiCad 10 writes NAME_NUMBER
                for key in (n.get("pin"), fn, fn[:-len(n.get("pin")) - 1] if fn.endswith("_" + n.get("pin")) else fn):
                    cls.node.setdefault((n.get("ref"), key), []).append(i)

    def nets(self, spec):
        ref, pin = spec.split(".", 1)
        self.assertIn((ref, pin), self.node, f"{spec} not in the netlist")
        return self.node[(ref, pin)]

    def test_connections(self):
        for a, b in CONN:
            with self.subTest(a=a, b=b):
                self.assertEqual(len(set(self.nets(a) + self.nets(b))), 1, f"{a} and {b} are not on one net")
                print(f"ok  {a} -- {b}")
        print(f"{len(CONN)} connections present")

    def test_not_joined(self):
        for a, b in APART:
            with self.subTest(a=a, b=b):
                self.assertFalse(set(self.nets(a)) & set(self.nets(b)), f"{a} and {b} must NOT be joined")

    def test_5v_rails_feed_only_their_loads(self):
        self.assertEqual([self.members[i] for i in self.nets(V5L)], [{("BK1", "3"), ("J2", "1"), ("J3", "1")}])           # +5V_LED: strips only
        self.assertEqual([self.members[i] for i in self.nets(V5G)], [{("BK2", "3"), ("U1", "15"), ("U2", "15")}])         # +5V_LOGIC: driver VIO only

    def test_unused_pins_alone(self):
        for a in ALONE:
            with self.subTest(pin=a):
                self.assertEqual([self.count[i] for i in self.nets(a)], [1] * len(self.nets(a)), f"{a} should be no-connect")

    def test_values(self):
        for ref, v in VALUES.items():
            self.assertTrue(self.value[ref].startswith(v), f"{ref} is {self.value[ref]}, want {v}")


class UnoFiles(unittest.TestCase):
    def test_five_pages_with_credits(self):
        files = ["carnival_uno", "track", "brain", "lights", "power"]
        for f in files:
            text = open(os.path.join(UNO, f + ".kicad_sch"), encoding="utf-8").read()
            for want in ('(rev "U3")', '(date "2026-11-24")', "Designed by Lionel Weng", "Director: Dr. Chan", "SBU VIP Bear Carnival"):
                self.assertIn(want, text, f"{f}: {want}")

    def test_why_no_3v3_note(self):
        text = open(os.path.join(UNO, "power.kicad_sch"), encoding="utf-8").read()
        for want in ("Why no 3.3 V", "each driver's VIO must be 5 V too", "set Buck B to 3.3 V"):
            self.assertIn(want, text)

    def test_pdf_exists(self):
        self.assertTrue(os.path.isfile(PDF))


if __name__ == "__main__":
    unittest.main()
