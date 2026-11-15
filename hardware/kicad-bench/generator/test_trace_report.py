"""Tests for trace_report: the before/after table of the underside wiring (Unit 11.3)."""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))

HEADER = "| board | segments | pieces | length (holes) | max per hole | holes over 2 | crossings |"
RULE = "|---|---|---|---|---|---|---|"


def run_report():
    return subprocess.run([sys.executable, "trace_report.py"], cwd=HERE,
                          capture_output=True, text=True)


class TraceReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proc = run_report()
        cls.lines = cls.proc.stdout.splitlines()
        cls.rows = [ln for ln in cls.lines if ln.startswith("| ") and not ln.startswith("| board")]

    def test_exit_code_zero(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr)

    def test_header_and_rule(self):
        self.assertIn(HEADER, self.lines)
        self.assertIn(RULE, self.lines)
        self.assertEqual(self.lines.index(RULE), self.lines.index(HEADER) + 1)

    def test_one_row_per_board(self):
        self.assertEqual(len(self.rows), 11, "\n".join(self.lines))

    def test_every_row_has_no_holes_over_two_after(self):
        for row in self.rows:
            cells = [c.strip() for c in row.strip("|").split("|")]
            self.assertEqual(len(cells), 7, row)
            self.assertTrue(cells[5].endswith("→ 0"), row)

    def test_every_row_max_per_hole_is_one_or_two_after(self):
        for row in self.rows:
            cells = [c.strip() for c in row.strip("|").split("|")]
            self.assertTrue(cells[4].endswith("→ 2") or cells[4].endswith("→ 1"), row)

    def test_b3_row_before_and_after(self):
        b3 = [r for r in self.rows if r.startswith("| B3 | ")]
        self.assertEqual(len(b3), 1, "\n".join(self.lines))
        row = b3[0]
        self.assertTrue(row.startswith("| B3 | 83 → "), row)
        cells = [c.strip() for c in row.strip("|").split("|")]
        before = [c.split("→")[0].strip() for c in cells[1:]]
        self.assertEqual(before, ["83", "83", "181", "3", "6", "0"], row)

    def test_totals_line(self):
        totals = [ln for ln in self.lines if ln.startswith("total pieces: ")]
        self.assertEqual(len(totals), 1, "\n".join(self.lines))
        self.assertIn("| total length: ", totals[0])


if __name__ == "__main__":
    unittest.main()
