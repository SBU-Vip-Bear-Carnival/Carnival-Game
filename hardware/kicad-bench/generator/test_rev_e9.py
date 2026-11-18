"""Tests for rev E.9 (no diodes on hand): D3/D4 become wire links JP3/JP4,
D5/D6 are removed. Reads files only.

Run from this folder:  python3 -m unittest -v test_rev_e9
"""
import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.abspath(os.path.join(HERE, ".."))


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


class TestRevE9Nets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(HERE, "expected_full.json"), encoding="utf-8") as f:
            cls.nets = json.load(f)

    def test_72_nets(self):
        self.assertEqual(len(self.nets), 72)

    def test_no_removed_diode_pins(self):
        for net, members in self.nets.items():
            for m in members:
                for ref in ("D3.", "D4.", "D5.", "D6."):
                    self.assertFalse(m.startswith(ref), f"{net} still has {m}")

    def test_wire_link_pins(self):
        self.assertIn("JP3.1", self.nets["VM1"])
        self.assertIn("JP4.1", self.nets["VM2"])
        self.assertIn("JP3.2", self.nets["+12V"])
        self.assertIn("JP4.2", self.nets["+12V"])

    def test_net_sizes(self):
        self.assertEqual(len(self.nets["VM1"]), 5)
        self.assertEqual(len(self.nets["VM2"]), 5)
        self.assertEqual(len(self.nets["+12V"]), 10)
        self.assertEqual(len(self.nets["GND"]), 69)


class TestRevE9Schematics(unittest.TestCase):
    def test_rev_stamp(self):
        for path in (
            os.path.join(KB, "full", "carnival_full.kicad_sch"),
            os.path.join(KB, "clean", "carnival_clean.kicad_sch"),
        ):
            self.assertIn('(rev "E.10")', read(path), path)

    def test_no_diode_symbols(self):
        for path in (
            os.path.join(KB, "full", "carnival_full.kicad_sch"),
            os.path.join(KB, "clean", "carnival_clean.kicad_sch"),
        ):
            text = read(path)
            for ref in ("D3", "D4", "D5", "D6"):
                self.assertNotIn(f'(property "Reference" "{ref}"', text, f"{path} {ref}")

    def test_everything_pdf_exists(self):
        self.assertTrue(os.path.isfile(os.path.join(
            KB, "exports", "Carnival Game schematics rev E.10 - everything.pdf")))


if __name__ == "__main__":
    unittest.main()
