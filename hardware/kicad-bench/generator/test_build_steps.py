"""Tests for build_steps: which parts, wires and rails go in each LEGO-style build step.

Run from this folder:  python3 -m unittest -v test_build_steps
Real-board tests load every perf_bN.py, so they need the whole set of boards.
"""
import hashlib
import os
import random
import subprocess
import sys
import unittest
from collections import Counter

import perf_common as pc
import build_steps as bs
import trace_opt

HERE = os.path.dirname(os.path.abspath(__file__))

B3_TITLES = [
    "Sockets and headers (1 of 2)", "Sockets and headers (2 of 2)", "Wire links",
    "Resistors (1 of 2)", "Resistors (2 of 2)", "Capacitors", "LEDs",
    "Wires: GND (1 of 2)", "Wires: GND (2 of 2)", "Wires: +12V, VM1, VM2", "Wires: +3V3",
    "Wires: EN1, LED_EN1, DIR1, STEP1, M1_A1, M1_A2", "Wires: M1_B1, M1_B2, DIAG1, LED_DIAG1, LED_VM1, EN2",
    "Wires: LED_EN2, DIR2, STEP2, M2_A1, M2_A2, M2_B1", "Wires: M2_B2, DIAG2, LED_DIAG2, LED_VM2",
    "Plug in and check"]


def _b3():
    return [m for m in pc.load_designs() if m.DESIGN == "B3"][0].BOARDS[0]


def _by_ref(board, ref):
    return [i for i, it in enumerate(board.items) if it.get("ref") == ref]


def _check_exactly_once(tc, b, steps):
    tc.assertEqual(sorted(i for s in steps for i in s["items"]), list(range(len(b.items))))
    tc.assertEqual(sorted(r for s in steps for r in s["runs"]), list(range(len(b.runs))))
    tc.assertEqual(sorted(r for s in steps for r in s["rails"]), sorted(b.rails))
    tc.assertEqual(Counter(p for s in steps for p in bs.wire_list(b, s)), Counter(pc.wires(b)))
    tops = [s["n"] for s in steps if s["side"] == "top"]
    unders = [s["n"] for s in steps if s["side"] == "under"]
    tc.assertTrue(not tops or not unders or max(tops) < min(unders))
    for s in steps:
        if s["side"] == "under":
            for i in s["runs"]:
                tc.assertIn(b.runs[i]["net"], s["nets"])


class TestB3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b3 = _b3()
        cls.steps = bs.make_steps(cls.b3)

    def test_b3_titles(self):
        self.assertEqual([s["title"] for s in self.steps], B3_TITLES)
        self.assertEqual([s["n"] for s in self.steps], list(range(1, len(B3_TITLES) + 1)))

    def test_b3_first_step(self):
        b3, step = self.b3, self.steps[0]
        names = [it.get("ref") or it.get("loom") or it.get("part") for it in (b3.items[i] for i in step["items"])]
        self.assertEqual(names, ["DRV1", "U1", "M1", "U1", "DRV2"])
        gnd = self.steps[7]
        self.assertEqual(gnd["rails"], ["GND"])
        self.assertLessEqual(len(gnd["runs"]) + len(gnd["rails"]), bs.WIRE_CAP)

    def test_polarity_b3(self):
        b3 = self.b3
        self.assertIsNone(bs.polarity(b3, _by_ref(b3, "JP3")[0]))
        self.assertEqual(bs.polarity(b3, _by_ref(b3, "D14")[0]),
                         "D14: long leg (+) in (1,8), short leg / flat side in (1,7).")
        self.assertEqual(bs.polarity(b3, _by_ref(b3, "C1")[0]),
                         "C1: + leg (long leg) in (5,4), stripe (−) side in (5,2).")
        self.assertEqual(bs.polarity(b3, _by_ref(b3, "R21")[0]),
                         "R21: legs in (0,9) and (0,13), either way round.")

    def test_box_rows_resistors_1(self):
        rows = bs.box_rows(self.b3, self.steps[3])
        self.assertEqual([(r["count"], r["text"], r["refs"]) for r in rows],
                         [(1, "10k resistor", "R21"),
                          (2, "1k resistor (any 470R–2.2k)", "R23, R25"),
                          (1, "4.7k resistor (any 3.3k–10k)", "R17")])

    def test_socket_strips(self):
        b3 = self.b3
        big = [i for i in _by_ref(b3, "U1") if len(bs.item_holes(b3.items[i])) == 16][0]
        diag = [i for i in _by_ref(b3, "U1") if len(bs.item_holes(b3.items[i])) == 1][0]
        self.assertEqual(bs.strips(b3.items[big]), [8, 8])
        self.assertEqual(bs.strips(b3.items[diag]), [1])
        row = [r for r in bs.box_rows(b3, self.steps[0]) if r["items"] == [big]][0]
        self.assertEqual((row["count"], row["text"]), (2, "female header 1×8"))

    def test_b3_packing(self):
        b3 = self.b3
        total = Counter(r["net"] for r in b3.runs)   # one piece per run since Unit 11
        for net in b3.rails:
            total[net] += 1

        def count(s):
            return len(s["runs"]) + len(s["rails"])

        under = [s for s in self.steps if s["side"] == "under"]
        self.assertEqual(len(under), 8)
        for s in under:
            self.assertLessEqual(count(s), bs.WIRE_CAP, s["title"])
            if len(s["nets"]) > 1:
                for net in s["nets"]:
                    self.assertLessEqual(total[net], 2, s["title"])
        for a, b in zip(under, under[1:]):
            small = all(total[n] <= 2 for s in (a, b) for n in s["nets"])
            if small:
                self.assertGreater(count(a) + count(b), bs.WIRE_CAP, (a["title"], b["title"]))

    def test_wire_lines_one_per_piece(self):
        b3 = self.b3
        occ = pc.holes(b3)
        lines = []
        for s in self.steps:
            if s["side"] != "under":
                continue
            wls = bs.wire_lines(b3, s)
            self.assertEqual(len(wls), len(s["runs"]))
            for i, line in zip(s["runs"], wls):
                net = b3.runs[i]["net"]
                self.assertTrue(line.startswith(net + ": 1 "), line)
                self.assertIn("solder at ", line)
                for p in bs.solder_holes(b3, i):
                    if occ.get(p, (None, None))[1] == net:
                        self.assertIn(pc.hole_name(b3, *p), line)
            lines += wls
        self.assertTrue(any(line.startswith("VM2: ") and "(19,4) C13 pin 1" in line for line in lines))

    def test_plug_step_last(self):
        b3, last = self.b3, self.steps[-1]
        self.assertEqual((last["side"], last["title"], last["items"]), ("plug", "Plug in and check", []))
        names = [it.get("ref") or it.get("part") for it in (b3.items[i] for i in last["show"])]
        self.assertEqual(sorted(names), ["M1", "M2", "U1", "U4"])
        rows = bs.box_rows(b3, last)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["text"], "Press each TMC2209 into its sockets with EN and VM (printed on the module) "
                                          "over the top holes, row 6.")
        self.assertEqual(rows[0]["polarity"], "If they don't line up, stop.")
        self.assertEqual(rows[2]["text"], "Check before trusting EN: with the GIGA's RESET held, the green LED must "
                                          "stay dark.")

    def test_strip_cells(self):
        b3 = self.b3
        big = [i for i in _by_ref(b3, "U1") if len(bs.item_holes(b3.items[i])) == 16][0]
        diag = [i for i in _by_ref(b3, "U1") if len(bs.item_holes(b3.items[i])) == 1][0]
        cells = bs.strip_cells(b3.items[big])
        self.assertEqual([sorted(c[0] for c in g) for g in cells], [[3] * 8, [8] * 8])
        self.assertEqual(bs.strip_cells(b3.items[diag]), [[(9, 14)]])

    def test_screw_terminal_pitch_follows_step(self):
        texts = [r["text"] for r in bs.parts_list(self.b3, self.steps)]
        self.assertIn("2-pin screw terminal (0.1 in / 2.54 mm)", texts)

    def test_parts_list_b3(self):
        rows = bs.parts_list(self.b3, self.steps)
        self.assertEqual(len(rows), 19)
        self.assertEqual(rows[-1]["count"], len(self.b3.runs) + len(self.b3.rails))
        self.assertLessEqual(rows[-1]["count"], 56)

    def test_b3_wires_routed(self):
        spec = [m for m in pc.load_designs(routed=False) if m.DESIGN == "B3"][0].BOARDS[0]
        self.assertEqual(trace_opt.trace_errors(self.b3, spec=spec), [])

    def test_b3_holes_pinned(self):
        # rev E.9 holes; re-pinned 2026-11-14 (12V terminal on the right edge)
        digest = hashlib.sha256(repr(sorted(pc.holes(self.b3).items(), key=lambda kv: kv[0])).encode()).hexdigest()
        self.assertEqual(digest, "2413fdfe106a2a74727ad7382cd8d0b29e514680e99ad146c4f6886726c4cba2")

    def test_checker_unchanged(self):
        out = subprocess.run([sys.executable, "check_perfboards.py"], cwd=HERE, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)
        self.assertEqual(out.stdout, "boards: 11 of 11 | nets connected: 72/72 | errors: none\n")


class TestSolderHoles(unittest.TestCase):
    def test_solder_holes_vm2_style(self):
        b = pc.Board("T", "T", "t", 10, 10, {})
        for path in ([(5, 3), (5, 0), (0, 0)], [(3, 1), (3, 0)], [(2, 0), (2, 2)], [(5, 3), (5, 4)]):
            b.run("N", path)
        b.runs = trace_opt.merge(b)
        self.assertEqual(bs.solder_holes(b, 0), [(0, 0), (2, 0), (3, 0), (5, 0), (5, 4)])


class TestInvariants(unittest.TestCase):
    def test_exactly_once_real_boards(self):
        for mod in pc.load_designs():
            for b in mod.BOARDS:
                with self.subTest(board=b.id):
                    _check_exactly_once(self, b, bs.make_steps(b))

    def test_exactly_once_random_boards(self):
        rng = random.Random(7)
        for rnd in range(100):
            with self.subTest(round=rnd):
                rails = {k: v for k, v in {"GND": (2, 0, 23), "+3V3": (0, 0, 23)}.items() if rng.random() < 0.5}
                b = pc.Board("R", "R", "rand", 24, 18, rails)
                for i in range(rng.randint(0, 12)):
                    b.part(f"X{i}", rng.choice(["R", "C", "CP", "D", "LED"]), rng.randint(0, 23), rng.randint(0, 17),
                           d=rng.choice("rdlu"), value=rng.choice(["1k", "10k", "100nF", "green", ""]))
                for i in range(rng.randint(0, 2)):
                    b.pot(f"P{i}", rng.randint(0, 23), rng.randint(0, 17))
                for i in range(rng.randint(0, 3)):
                    b.socket(f"S{i}", rng.randint(0, 23), rng.randint(0, 17), ["1", "2", None], d=rng.choice("rdlu"))
                for i in range(rng.randint(0, 3)):
                    b.header(rng.randint(0, 23), rng.randint(0, 17), part=f"H{i}", part_pins=["1", "2"],
                             kind=rng.choice(["F", "M", "SCREW"]))
                for _ in range(rng.randint(0, 15)):
                    path = [(rng.randint(0, 23), rng.randint(0, 17)) for _ in range(rng.randint(1, 4))]
                    b.run(rng.choice(["GND", "+12V", "VM1", "+3V3", "SIG_A", "SIG_B"]), path)
                steps = bs.make_steps(b)
                _check_exactly_once(self, b, steps)
                for s in steps:
                    if s["side"] == "top":
                        self.assertLessEqual(len(s["items"]), bs.PART_CAP)
                    else:
                        count = len(s["runs"]) + len(s["rails"])
                        self.assertTrue(count <= bs.WIRE_CAP or len(s["runs"]) + len(s["rails"]) == 1)

    def test_unknown_kind_raises(self):
        b = pc.Board("U", "U", "unknown", 8, 5, {})
        b.items.append({"type": "part", "kind": "X", "ref": "Q9", "pins": [("1", 0, 0), ("2", 1, 0)],
                        "value": "", "rng": "", "note": ""})
        with self.assertRaises(ValueError):
            bs.make_steps(b)


class TestPlugPageFromBoard(unittest.TestCase):
    """The plug-in page reads the board alone: no board's page may carry another board's words."""

    @classmethod
    def setUpClass(cls):
        cls.boards = [(m.DESIGN, m.BOARDS[0]) for m in pc.load_designs()]

    def test_b3_plug_rows_exact(self):
        b3 = _b3()
        rows = bs.box_rows(b3, bs.make_steps(b3)[-1])
        self.assertEqual([(r["text"], r["refs"], r["polarity"]) for r in rows], [
            ("Press each TMC2209 into its sockets with EN and VM (printed on the module) over the top holes, row 6.",
             "", "If they don't line up, stop."),
            ("Plug motor M1 into M1 and motor M2 into M2.",
             "Motor plug order is A2 · A1 · B1 · B2 from the top: a plug made for the old driver board "
             "(A1 · A2 · B1 · B2) runs the motor backwards, so swap its first two pins.", ""),
            ("Check before trusting EN: with the GIGA's RESET held, the green LED must stay dark.",
             "", "A glow means the module pulls EN down against the 10k (R21/R22), so tell Lionel."),
        ])

    def test_plug_page_only_where_something_plugs_in(self):
        for design, b in self.boards:
            has = any(s["side"] == "plug" for s in bs.make_steps(b))
            self.assertEqual(has, bool(bs.show_items(b)), design)

    def test_no_foreign_words_on_plug_page(self):
        for design, b in self.boards:
            steps = bs.make_steps(b)
            if not any(s["side"] == "plug" for s in steps):
                continue
            rows = bs.box_rows(b, steps[-1])
            text = " ".join(f"{r['text']} {r['refs']} {r['polarity']}" for r in rows)
            known = " ".join([b.build_note] + [str(it.get("title") or "") for it in b.items])
            for word in ("TMC2209", "motor", "Motor"):
                if word in text:
                    self.assertIn(word, known, (design, word))

    def test_every_pluggable_item_has_its_line(self):
        for design, b in self.boards:
            steps = bs.make_steps(b)
            if not any(s["side"] == "plug" for s in steps):
                continue
            rows = bs.box_rows(b, steps[-1])
            text = " ".join(f"{r['text']} {r['refs']}" for r in rows)
            press = any(x.startswith("Press each") for x in bs._note_sentences(b.build_note))
            for i in bs.show_items(b):
                it = b.items[i]
                ref = it.get("part") if it["type"] == "header" else it["ref"]
                if it["type"] == "socket" and press:
                    continue
                self.assertIn(f"into {ref}", text, (design, ref))

    def test_strip_socket_labelled_by_its_title(self):
        b9 = [b for d, b in self.boards if d == "B9"][0]
        j1 = [it for it in b9.items if it.get("ref") == "J1"][0]
        self.assertEqual(bs.module_label(b9, j1), "strip 1 socket")
        b3 = _b3()
        u1 = [it for it in b3.items if it.get("ref") == "U1" and len(bs.item_holes(it)) == 16][0]
        self.assertEqual(bs.module_label(b3, u1), "TMC2209")


if __name__ == "__main__":
    unittest.main()
