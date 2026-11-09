"""Tests for the rev E.7 perfboard layouts (perf_common, check_perfboards, gen_perfboards).

Run from this folder:  python3 -m unittest -v test_perfboards
Real-board tests skip until every perf_bN.py exists; at integration there must be 0 skips.
"""
import copy
import math
import os
import random
import re
import unittest
import xml.etree.ElementTree as ET

import perf_common as pc

HERE = os.path.dirname(os.path.abspath(__file__))
README = os.path.join(HERE, "..", "..", "perfboard", "README.md")


def b8_fixture(part_pins=("1", "2")):
    """A B8-P1-shaped board on the real refs R4, C6, PP1 and the PLATE1 loom (clean)."""
    b = pc.Board("B8-P1", "B8", "fixture", 8, 5,
                 {"+3V3": (0, 0, 2), "GND": (2, 0, 4)})
    b.header(0, 0, loom="PLATE1", d="d")
    b.part("R4", "R", 2, 0, d="d", value="10k")
    b.part("C6", "C", 4, 4, d="u", value="100nF")
    b.header(6, 4, part="PP1", part_pins=list(part_pins), d="u")
    b.run("PLATE1", [(0, 1), (7, 1), (7, 4), (2, 4)])  # round the GND rail's end
    b.run("GND", [(6, 3), (6, 2), (4, 2)])
    return b


def mini_world():
    """Two boards and injected tables: a VSENSE loom (2 signals) joins B5 (Q1) to B8-P1 (PP1)."""
    nets = {"VSENSE": ["PP1.1", "Q1.1"], "GND": ["PP1.2", "Q1.2"]}
    t = pc.tables(nets=nets, looms={"VSENSE": ["VSENSE", "GND"]},
                  loom_ends={"VSENSE": ("B5", "B8-P1")}, assign={"B5": ["Q1"], "B8-P1": []},
                  external={}, off_board_at={"PP1": "B8-P1"},
                  part_order={"PP1": ["1", "2"]}, a1_direct={})

    def b5(q1_row=4, with_loom=True):
        b = pc.Board("B5", "B5", "mini", 10, 6, {"GND": (5, 0, 9)})
        if with_loom:
            b.header(0, 4, loom="VSENSE", d="d")
            b.run("VSENSE", [(0, 4), (2, 4)])
        b.part("Q1", "R", 2, q1_row, d="r", value="1k")
        b.run("GND", [(6, q1_row), (6, 5)])
        return b

    def b8():
        b = pc.Board("B8-P1", "B8", "mini", 10, 6, {"GND": (5, 0, 9)})
        b.header(0, 4, loom="VSENSE", d="d")
        b.header(6, 4, part="PP1", part_pins=["1", "2"], d="r")
        b.run("VSENSE", [(0, 4), (6, 4)])
        b.run("GND", [(7, 4), (7, 5)])
        return b

    return t, b5, b8


def real_boards():
    """All BOARDS, or None while any design file is still missing."""
    mods = pc.load_designs()
    if {m.DESIGN for m in mods} != set(pc.DESIGNS):
        return None
    return [b for m in mods for b in m.BOARDS]


def mutate(boards, rng, t):
    """Return (mutated copy, kind) for one plausible coder mistake."""
    boards = copy.deepcopy(boards)
    kinds = ["move", "delete", "swap", "loom"]
    rng.shuffle(kinds)
    for kind in kinds:
        if MUTATIONS[kind](boards, rng, t):
            return boards, kind
    raise AssertionError("no mutation was applicable")


def _shift(item, dx, dy):
    item["x"] += dx
    item["y"] += dy
    item["pins"] = [(p, x + dx, y + dy) for p, x, y in item["pins"]]


def _move(boards, rng, t):
    cands = []
    for b in boards:
        occupied = {(e["x"], e["y"]) for e in pc._entries(b, t)}
        for item in b.items:
            if item["type"] != "part":
                continue
            for pin, x, y in item["pins"]:
                net = t["net_of"].get(f"{item['ref']}.{pin}")
                if not net:
                    continue
                for other, (row, x0, x1) in b.rails.items():
                    if other == net:
                        continue
                    for col in range(x0, x1 + 1):
                        if (col, row) not in occupied:
                            cands.append((item, x, y, col, row))
    if not cands:
        return False
    item, x, y, col, row = rng.choice(cands)
    _shift(item, col - x, row - y)
    return True


def _delete(boards, rng, t):
    cands = []
    for b in boards:
        for item in b.items:
            if item["type"] == "part" and any(t["net_of"].get(f"{item['ref']}.{p}") for p, _, _ in item["pins"]):
                cands.append((b, item))
    if not cands:
        return False
    b, item = rng.choice(cands)
    b.items.remove(item)
    return True


def _swap(boards, rng, t):
    cands = []
    for b in boards:
        for item in b.items:
            if item["type"] == "header" and item.get("part"):
                a, c = item["part_pins"][:2]
                if t["net_of"].get(f"{item['part']}.{a}") != t["net_of"].get(f"{item['part']}.{c}"):
                    cands.append(item)
    if not cands:
        return False
    item = rng.choice(cands)
    item["part_pins"] = list(reversed(item["part_pins"]))
    return True


def _loom(boards, rng, t):
    cands = []
    for b in boards:
        in_use = {it.get("loom") for it in b.items if it["type"] == "header"}
        for item in b.items:
            if item["type"] != "header" or not item.get("loom"):
                continue
            size = len(t["looms"][item["loom"]])
            for other, sig in t["looms"].items():
                if other != item["loom"] and len(sig) == size and other not in in_use:
                    cands.append((item, other))
    if not cands:
        return False
    item, other = rng.choice(cands)
    item["loom"] = other
    return True


MUTATIONS = {"move": _move, "delete": _delete, "swap": _swap, "loom": _loom}


class FixtureChecks(unittest.TestCase):
    def test_clean_fixture_passes(self):
        self.assertEqual(pc.check_board(b8_fixture()), [])

    def test_rail_short_caught(self):
        b = pc.Board("B9-S1", "B9", "fixture", 10, 5,
                     {"+5V": (0, 0, 9), "GND": (2, 0, 9)})
        b.header(0, 0, loom="PWR5_B9-S1", d="r", kind="SCREW")
        errs = pc.check_board(b)
        self.assertTrue(any("rail" in e for e in errs), errs)

    def test_two_pins_one_hole_caught(self):
        b = b8_fixture()
        b.part("R5", "R", 4, 4, d="r")  # lands on C6.1 at (4,4)
        errs = pc.check_board(b)
        self.assertTrue(any("hole" in e for e in errs), errs)

    def test_dangling_header_caught(self):
        b = pc.Board("B8-P1", "B8", "fixture", 8, 5, {})
        b.header(0, 0, loom="PLATE1", d="r")
        errs = pc.check_board(b)
        self.assertTrue(any("dangling" in e for e in errs), errs)

    def test_12v_neighbour_caught(self):
        b = pc.Board("B5", "B5", "fixture", 25, 20, {})
        b.header(2, 13, loom="PWR12_B5", d="d", kind="SCREW")  # +12V at (2,13), GND at (2,15)
        b.part("C9", "C", 1, 13, d="r", value="fixture")      # C9.2 is GND, at (3,13)
        errs = pc.check_board(b)
        self.assertTrue(any("+12V" in e for e in errs), errs)

    def test_offboard_header_order_caught(self):
        errs = pc.check_board(b8_fixture(part_pins=("2", "1")))
        self.assertTrue(any("order" in e for e in errs), errs)

    def test_check_all_split_and_join(self):
        t, b5, b8 = mini_world()
        self.assertEqual(pc.check_all([b5(), b8()], t), [])
        split = pc.check_all([b5(with_loom=False), b8()], t)
        self.assertTrue(any("split" in e for e in split), split)
        joined = pc.check_all([b5(q1_row=5), b8()], t)
        self.assertTrue(any("joins" in e for e in joined), joined)

    def test_property_mutations_fixture_world(self):
        t, b5, b8 = mini_world()
        base = [b5(), b8()]
        self.assertEqual(pc.check_all(base, t), [])
        self._run_rounds(base, t)

    def test_svg_credit_and_wellformed(self):
        svg = pc.render_svg([b8_fixture()])
        root = ET.fromstring(svg)
        texts = {el.text for el in root.iter("{http://www.w3.org/2000/svg}text")}
        for line in pc.CREDIT:
            self.assertIn(line, texts)
        for net in ("+3V3", "PLATE1", "GND", "PP1"):
            self.assertIn(net, svg)

    def test_board_size_rule(self):
        self.assertEqual(pc.stock_for(16, 11)[0], "4×6 cm")
        self.assertEqual(pc.stock_for(14, 20)[0], "4×6 cm")
        self.assertEqual(pc.stock_for(20, 14)[0], "4×6 cm")
        self.assertEqual(pc.stock_for(21, 7)[0], "5×7 cm")
        self.assertEqual(pc.stock_for(22, 10)[0], "5×7 cm")
        self.assertEqual(pc.stock_for(25, 20)[0], "7×9 cm")
        self.assertIsNone(pc.stock_for(26, 20))
        self.assertIsNone(pc.size_note(16, 11))
        self.assertIn("5×7", pc.size_note(21, 7))

    def test_named_stock_both_orientations(self):
        named = "24 × A–J perfboard"
        self.assertEqual(pc.stock_for(24, 10, named), (named, 24, 10))
        self.assertEqual(pc.stock_for(10, 24, named), (named, 10, 24))
        self.assertIsNone(pc.stock_for(24, 11, named))
        self.assertIsNone(pc.stock_for(11, 24, named))
        self.assertIsNone(pc.size_note(10, 24, named))
        self.assertIn("cannot hold", pc.size_note(24, 11, named))
        self.assertEqual(pc.stock_for(22, 10)[0], "5×7 cm")

    def test_a1_labels_and_hole_names(self):
        named = "24 × A–J perfboard"
        a = pc.Board("T", "T", "t", 10, 24, rails={}, stock=named, labels="a1")
        self.assertEqual(pc.hole_name(a, 0, 0), "A1")
        self.assertEqual(pc.hole_name(a, 9, 23), "J24")
        self.assertEqual(pc.hole_name(a, 2, 0), "C1")
        plain = pc.Board("U", "U", "u", 5, 5, rails={})
        self.assertEqual(pc.hole_name(plain, 2, 1), "(2,1)")
        with self.assertRaises(ValueError):
            pc.Board("V", "V", "v", 5, 5, rails={}, labels="zz")
        with self.assertRaises(ValueError):
            pc.Board("W", "W", "w", 5, 5, rails={}, stock="nope")

    def test_b12_drawn_on_the_labelled_board(self):
        mods = {m.DESIGN: m for m in pc.load_designs()}
        b = mods["B12"].BOARDS[0]
        self.assertEqual((b.w, b.h), (10, 24))
        svg = pc.render_svg([b])
        root = ET.fromstring(svg)
        texts = {el.text for el in root.iter("{http://www.w3.org/2000/svg}text")}
        for label in ("A", "J", "1", "24"):
            self.assertIn(label, texts)
        self.assertIn("Stock: 24 × A–J perfboard, drawn as 10×24 holes", svg)
        self.assertIn("13. I5 → C5  GND", svg)
        self.assertNotIn("(8,4)", svg)

    def test_other_boards_keep_xy_labels(self):
        mods = {m.DESIGN: m for m in pc.load_designs()}
        svg = pc.render_svg([mods["B8"].BOARDS[0]])
        self.assertRegex(svg, r"\d+\. \(\d+,\d+\) → \(\d+,\d+\)")

    def test_credit_strings(self):
        self.assertEqual(pc.CREDIT, ("Designed by Lionel Weng", "VIP Bear Carnival", "Director: Dr. Chan"))

    def test_readme_section(self):
        with open(README, encoding="utf-8") as fh:
            self.assertIn("## Hole-level layouts (rev E.9)", fh.read())

    def _run_rounds(self, base, t, rounds=200):
        rng = random.Random(7)
        for _ in range(rounds):
            boards, kind = mutate(base, rng, t)
            errs = []
            for b in boards:
                errs += pc.check_board(b, t)
            errs += pc.check_all(boards, t)
            self.assertTrue(errs, f"mutation {kind} produced no error")


def synth_tables(nets, assign):
    """Tables for a synthetic board: only these nets and these refs, no looms or off-board parts."""
    return pc.tables(nets=nets, looms={}, loom_ends={}, assign=assign, external={},
                     off_board_at={}, part_order={}, a1_direct={}, deferred=[])


def giga_world(connect=True):
    """One board with a DRV loom to the GIGA (STEP1 is a GIGA pin), and EN1's pull-up R21 deferred."""
    nets = {"STEP1": ["A1.H34", "Q1.1"], "EN1": ["A1.H31", "R21.1"]}
    t = pc.tables(nets=nets, looms={"STRIP1": ["STEP1"]}, loom_ends={"STRIP1": ("GIGA", "B8-P1")},
                  assign={"B8-P1": ["Q1"]}, external={"GIGA": ["A1"]}, off_board_at={},
                  part_order={}, a1_direct={}, deferred=["R21"])
    b = pc.Board("B8-P1", "B8", "fixture", 8, 5, {})
    b.header(0, 0, loom="STRIP1", d="d")
    b.part("Q1", "R", 1, 2, d="r", value="fixture")  # Q1.1 (STEP1) at (1,2)
    if connect:
        b.run("STEP1", [(0, 0), (0, 2), (1, 2)])
    return t, b


class RunAndLabelChecks(unittest.TestCase):
    def test_run_over_other_net_pad_caught(self):
        t = synth_tables({"GND": ["R1.1", "R1.2"], "+5V": ["D1.1"]}, {"B11": ["R1", "D1"]})
        b = pc.Board("B11", "B11", "fixture", 8, 6, {})
        b.part("R1", "R", 0, 0, d="d", value="10k")  # GND at (0,0) and (0,4)
        b.part("D1", "LED", 0, 2, d="r")             # +5V at (0,2), on the GND run's path
        b.run("GND", [(0, 0), (0, 4)])
        errs = pc.check_board(b, t)
        self.assertTrue(any("passes through" in e for e in errs), errs)

    def test_crossing_runs_caught(self):
        t = synth_tables({"GND": ["R1.1", "R1.2"], "+5V": ["R2.1", "R2.2"]}, {"B11": ["R1", "R2"]})
        b = pc.Board("B11", "B11", "fixture", 8, 6, {})
        b.part("R1", "R", 0, 1, d="r")               # GND at (0,1) and (4,1)
        b.part("R2", "R", 2, 0, d="d")               # +5V at (2,0) and (2,4)
        b.run("GND", [(0, 1), (4, 1)])
        b.run("+5V", [(2, 0), (2, 4)])               # the two runs cross at (2,1)
        errs = pc.check_board(b, t)
        self.assertTrue(any("share the hole" in e for e in errs), errs)

    def test_diagonal_run_caught(self):
        t = synth_tables({"GND": ["R1.1", "R1.2"]}, {"B11": ["R1"]})
        b = pc.Board("B11", "B11", "fixture", 8, 6, {})
        b.part("R1", "R", 0, 0, d="r")               # GND at (0,0) and (4,0)
        b.run("GND", [(0, 0), (4, 2), (4, 0)])       # first leg is diagonal
        errs = pc.check_board(b, t)
        self.assertTrue(any("diagonal" in e for e in errs), errs)

    def test_run_over_rail_of_other_net_caught(self):
        t = synth_tables({"+5V": ["R1.1", "R1.2"]}, {"B11": ["R1"]})
        b = pc.Board("B11", "B11", "fixture", 10, 8, {"GND": (2, 0, 7)})
        b.part("R1", "R", 5, 0, d="d")               # +5V at (5,0) and (5,4)
        b.run("+5V", [(5, 0), (5, 4)])               # crosses the GND rail at (5,2)
        errs = pc.check_board(b, t)
        self.assertTrue(any("passes through" in e and "GND" in e for e in errs), errs)

    def test_clean_board_passes(self):
        t = synth_tables({"GND": ["R1.1", "R1.2"], "+5V": ["R2.1", "R2.2", "D1.1"]},
                         {"B11": ["R1", "R2", "D1"]})
        b = pc.Board("B11", "B11", "fixture", 10, 8, {})
        b.part("R1", "R", 0, 0, d="r")               # GND at (0,0) and (4,0)
        b.part("R2", "R", 4, 4, d="r")               # +5V at (4,4) and (8,4)
        b.part("D1", "LED", 8, 6, d="r")             # +5V at (8,6)
        b.run("GND", [(0, 0), (4, 0)])
        b.run("+5V", [(4, 4), (8, 4), (8, 6)])       # one bend, at (8,4)
        self.assertEqual(pc.check_board(b, t), [])
        self.assertEqual(pc.check_all([b], t), [])

    def test_missing_run_not_connected(self):
        t = synth_tables({"GND": ["R1.1", "R1.2"]}, {"B11": ["R1"]})
        b = pc.Board("B11", "B11", "fixture", 8, 6, {})
        b.part("R1", "R", 0, 0, d="r")               # both GND pins, and no run joins them
        self.assertTrue(any("not connected" in e for e in pc.check_all([b], t)))
        self.assertTrue(any("not connected" in e for e in pc.check_board(b, t)))

    def test_loom_to_giga_pin_counts_as_connected(self):
        t, b = giga_world(connect=True)
        self.assertEqual(pc.check_board(b, t), [])
        self.assertEqual(pc.check_all([b], t), [])
        t, b = giga_world(connect=False)
        self.assertTrue(any("not connected" in e for e in pc.check_all([b], t)))

    def test_deferred_pullup_is_a_note_not_an_error(self):
        t, b = giga_world(connect=True)
        self.assertEqual(pc.check_all([b], t), [])
        self.assertEqual(pc.unplaced_notes([b], t),
                         ["unplaced: R21 → solder at each driver board's EN pin"])

    def test_run_over_unused_socket_pad_caught(self):
        t = synth_tables({"GND": ["R1.1", "R1.2"]}, {"B11": ["R1", "LCD"]})
        b = pc.Board("B11", "B11", "fixture", 8, 6, {})
        b.part("R1", "R", 0, 0, d="d")               # GND at (0,0) and (0,4)
        b.socket("LCD", 0, 2, [None, "=GND"], d="r")  # (0,2) is an unused pad: no net
        b.run("GND", [(0, 0), (0, 4)])               # passes over the unused pad at (0,2)
        errs = pc.check_board(b, t)
        self.assertTrue(any("passes through (0, 2)" in e for e in errs), errs)

    def test_run_ending_on_own_net_pad_is_fine(self):
        t = synth_tables({"GND": ["R1.1", "R1.2"]}, {"B11": ["R1", "LCD"]})
        b = pc.Board("B11", "B11", "fixture", 8, 6, {})
        b.part("R1", "R", 0, 0, d="d")
        b.socket("LCD", 0, 2, [None, "=GND"], d="r")
        b.run("GND", [(0, 0), (0, 1)])               # stops short of the unused pad
        self.assertEqual([e for e in pc.check_board(b, t) if "passes through" in e], [])

    def test_default_deferred_list_is_the_real_one(self):
        self.assertEqual(pc.tables()["deferred"], pc.DEFERRED)

    def test_injected_nets_get_no_deferred_unless_asked(self):
        nets = {"GND": ["R1.1", "R1.2"]}
        self.assertEqual(pc.tables(nets=nets)["deferred"], [])
        self.assertEqual(pc.tables(nets=nets, deferred=["R21"])["deferred"], ["R21"])

    def test_real_full_check_has_no_deferred_listing_error(self):
        boards = [b for m in pc.load_designs() for b in m.BOARDS]
        errs = pc.check_all(boards)
        self.assertFalse([e for e in errs if "is listed" in e], errs)

    def test_colliding_labels_go_to_legend(self):
        cands = [
            {"text": "D12 K (flat) STATUS red", "size": 12, "anchor": "start",
             "at": [(100, 50)], "tag_at": [(120, 30), (140, 30)]},
            {"text": "D13 K (flat) FAULT red", "size": 12, "anchor": "start",
             "at": [(100, 50)], "tag_at": [(120, 30), (140, 30)]},
        ]
        decisions, legend = pc.place_labels(cands)
        self.assertIn("at", decisions[0])
        self.assertIn("tag", decisions[1])
        self.assertEqual(legend, [(1, "D13 K (flat) FAULT red")])


POWER_NETS = {"VM1", "VM2", "+12V", "M1_A1", "M1_A2", "M1_B1", "M1_B2", "M2_A1", "M2_A2", "M2_B1", "M2_B2"}


def power_logic_touches(board, t=None):
    """Pairs of 4-adjacent pads: a VM, +12V or motor-coil pad next to a logic pad (not GND, not a power net).
    Both pins in one socket are the module's own pinout, so that pair is exempt."""
    ents = [e for e in pc._entries(board, t) if e["net"]]
    by_xy = {(e["x"], e["y"]): e for e in ents}
    pairs = set()
    for e in ents:
        if e["net"] not in POWER_NETS:
            continue
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            o = by_xy.get((e["x"] + dx, e["y"] + dy))
            if o is None or o["net"] in POWER_NETS or o["net"] == "GND":
                continue
            if e["sock"] and o["sock"] and e["ref"] == o["ref"]:
                continue
            pairs.add(tuple(sorted((e["owner"], o["owner"]))))
    return sorted(pairs)


class MotorBoardChecks(unittest.TestCase):
    """B3 (both TMC2209 drivers on one 24x18 board), the diode part kind, and the no-deferred rule."""

    def test_b3_one_board_both_drivers(self):
        mods = {m.DESIGN: m for m in pc.load_designs()}
        self.assertIn("B3", mods)
        self.assertEqual(len(mods["B3"].BOARDS), 1)
        b = mods["B3"].BOARDS[0]
        self.assertEqual((b.w, b.h), (24, 18))
        self.assertEqual(pc.check_board(b), [])
        placed = {it["ref"] for it in b.items if it["type"] in ("part", "socket")}
        self.assertEqual(placed, set(pc.ASSIGN["B3"]))

    def test_diode_kind(self):
        b = pc.Board("B3", "B3", "fixture", 12, 8, {})
        b.part("D3", "D", 9, 5, d="u", value="1N5822")
        self.assertEqual(b.items[0]["pins"], [("1", 9, 5), ("2", 9, 0)])
        self.assertIn('fill="#e0e0e0"', pc.render_svg([b]))

    def test_led_fill_follows_colour_word(self):
        mods = {m.DESIGN: m for m in pc.load_designs()}
        b = mods["B3"].BOARDS[0]
        root = ET.fromstring(pc.render_svg([b]))
        circles = list(root.iter(SVG_NS + "circle"))
        holes = [c for c in circles if c.get("r") == "3"]  # drawn row by row, so hole (x, y) is holes[y * w + x]
        self.assertEqual(len(holes), b.w * b.h)
        want = {"D14": "green", "D10": "yellow", "D16": "red"}
        fills = {}
        for it in b.items:
            if it["type"] == "part" and it["ref"] in want:
                _, x, y = it["pins"][0]
                h = holes[y * b.w + x]
                lit = [c for c in circles if c.get("r") == "8" and c.get("fill") != "#ffffff"
                       and c.get("cx") == h.get("cx") and c.get("cy") == h.get("cy")]
                self.assertEqual(len(lit), 1, it["ref"])
                fills[it["ref"]] = lit[0].get("fill")
        self.assertEqual(fills, {r: pc.LED_FILLS[c] for r, c in want.items()})
        self.assertEqual(len(set(fills.values())), 3)

    def test_nothing_deferred(self):
        self.assertEqual(pc.DEFERRED, [])
        boards = [b for m in pc.load_designs() for b in m.BOARDS]
        self.assertEqual(pc.unplaced_notes(boards), [])

    def test_power_pads_never_touch_logic(self):
        for m in pc.load_designs():
            for b in m.BOARDS:
                self.assertEqual(power_logic_touches(b), [], b.id)

    def test_power_pad_next_to_logic_pad_caught(self):
        nets = {"VM1": ["D3.1"], "EN1": ["R21.1"], "GND": ["D3.2", "R21.2"]}
        t = pc.tables(nets=nets, looms={}, loom_ends={}, assign={"X": ["D3", "R21"]}, external={},
                      off_board_at={}, part_order={}, a1_direct={})
        b = pc.Board("X", "X", "fixture", 12, 8, {"GND": (7, 0, 11)})
        b.part("D3", "D", 5, 5, d="u", value="1N5822")  # pin 1 VM1 at (5,5)
        b.part("R21", "R", 6, 5, d="r", value="10k")    # pin 1 EN1 at (6,5): next to VM1
        self.assertEqual(len(power_logic_touches(b, t)), 1)

    def test_power_pad_same_socket_exempt(self):
        nets = {"VM1": ["U9.1"], "EN1": ["U9.2"]}
        t = pc.tables(nets=nets, looms={}, loom_ends={}, assign={"X": ["U9"]}, external={},
                      off_board_at={}, part_order={}, a1_direct={})
        b = pc.Board("X", "X", "fixture", 12, 8, {})
        b.socket2("U9", {(4, 4): "1", (4, 5): "2"}, title="U9")
        self.assertEqual(power_logic_touches(b, t), [])


class TestNoDiodes(unittest.TestCase):
    """Rev E.9 (2026-11-08): no diodes on hand. JP3/JP4 are bare wire links in the old D3/D4
    holes; D5/D6 (the P6KE18A clamps) are removed and their holes stay empty."""

    def setUp(self):
        self.mods = {m.DESIGN: m for m in pc.load_designs()}
        self.b3 = self.mods["B3"].BOARDS[0]

    def test_no_diode_parts_on_b3(self):
        for it in self.b3.items:
            self.assertNotEqual(it.get("kind"), "D", it.get("ref"))
            self.assertNotIn(it.get("ref"), ("D3", "D4", "D5", "D6"))

    def test_jp_parts_pins(self):
        jp = {it["ref"]: it for it in self.b3.items if it.get("ref") in ("JP3", "JP4")}
        self.assertEqual(set(jp), {"JP3", "JP4"})
        self.assertEqual(jp["JP3"]["kind"], "JP")
        self.assertEqual(jp["JP3"]["pins"], [("1", 9, 5), ("2", 9, 0)])
        self.assertEqual(jp["JP4"]["kind"], "JP")
        self.assertEqual(jp["JP4"]["pins"], [("1", 21, 5), ("2", 21, 0)])

    def test_removed_tvs_holes_empty(self):
        holes = pc.holes(self.b3)
        for h in ((11, 7), (11, 2), (23, 7), (23, 2)):
            self.assertNotIn(h, holes)
        self.assertEqual(len(holes), 98)

    def test_jp_holes_named_nets(self):
        holes = pc.holes(self.b3)
        self.assertEqual(holes[(9, 5)], ("JP3.1", "VM1"))
        self.assertEqual(holes[(9, 0)], ("JP3.2", "+12V"))
        self.assertEqual(holes[(21, 5)], ("JP4.1", "VM2"))
        self.assertEqual(holes[(21, 0)], ("JP4.2", "+12V"))

    def test_build_note_says_no_diodes(self):
        note = self.b3.build_note
        self.assertIn("No diodes: JP3/JP4 are plain wire links in the old D3/D4 holes", note)
        self.assertIn("Optional TVS: P6KE18A, band toward VM, add later", note)
        self.assertNotIn("band down", note)

    def test_b3_checks_clean(self):
        self.assertEqual(pc.check_board(self.b3), [])

    def test_no_diode_kind_on_any_board(self):
        for mod in self.mods.values():
            for b in mod.BOARDS:
                for it in b.items:
                    self.assertNotEqual(it.get("kind"), "D", f"{b.id} {it.get('ref')}")

    def test_wire_link_drawn_as_wire(self):
        self.assertEqual(pc.render_svg([self.b3]).count('class="wirelink"'), 2)

    def test_wire_link_build_group_and_polarity(self):
        import build_steps
        idx = next(i for i, it in enumerate(self.b3.items) if it.get("ref") == "JP3")
        self.assertEqual(build_steps.group_of(self.b3.items[idx]), "Wire links")
        self.assertIsNone(build_steps.polarity(self.b3, idx))


class RealBoards(unittest.TestCase):
    def setUp(self):
        self.boards = real_boards()
        if self.boards is None:
            self.skipTest("not every perf_bN.py exists yet")

    def test_real_boards_match_schematic(self):
        for b in self.boards:
            self.assertEqual(pc.check_board(b), [], b.id)
        self.assertEqual(pc.check_all(self.boards), [])

    def test_property_mutations_real_boards(self):
        self.assertEqual(pc.check_all(self.boards), [])
        FixtureChecks._run_rounds(self, self.boards, pc.tables())

    def test_svg_credit_and_wellformed(self):
        for m in pc.load_designs():
            root = ET.fromstring(pc.render_svg(m.BOARDS))
            texts = {el.text for el in root.iter("{http://www.w3.org/2000/svg}text")}
            for line in pc.CREDIT:
                self.assertIn(line, texts, m.DESIGN)


class CanvasChecks(unittest.TestCase):
    """Every drawn element of every rendered board lies inside the SVG canvas."""

    def test_every_board_svg_is_at_most_1600_wide(self):
        for m in pc.load_designs():
            root = ET.fromstring(pc.render_svg(m.BOARDS))
            self.assertLessEqual(int(root.get("width")), 1600, m.DESIGN)

    def test_every_element_inside_canvas(self):
        mods = pc.load_designs()
        self.assertTrue(mods)
        for m in mods:
            problems = svg_overflows(pc.render_svg(m.BOARDS))
            self.assertEqual(problems, [], m.DESIGN)


SVG_NS = "{http://www.w3.org/2000/svg}"


def text_box(el, x, y, size):
    """The box a text element covers: width len * size * 0.6, anchored as text-anchor says, rotated if rotate(-45)."""
    s = el.text or ""
    w = len(s) * size * 0.6
    anchor = el.get("text-anchor", "start")
    x0 = {"start": x, "middle": x - w / 2, "end": x - w}[anchor]
    corners = [(x0, y - 0.8 * size), (x0 + w, y - 0.8 * size), (x0, y + 0.25 * size), (x0 + w, y + 0.25 * size)]
    tr = el.get("transform", "")
    m = re.match(r"rotate\((-?[\d.]+) ([\d.-]+) ([\d.-]+)\)", tr)
    if m:
        a = math.radians(float(m.group(1)))
        cx, cy = float(m.group(2)), float(m.group(3))
        rotated = []
        for px, py in corners:
            dx, dy = px - cx, py - cy
            rotated.append((cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)))
        corners = rotated
    return corners


def svg_overflows(svg):
    """Every point of every drawn element that falls outside the width x height canvas, as strings."""
    root = ET.fromstring(svg)
    W, H = float(root.get("width")), float(root.get("height"))
    vx, vy, vw, vh = (float(v) for v in root.get("viewBox").split())
    assert (vx, vy, vw, vh) == (0, 0, W, H), root.get("viewBox")
    bad = []

    def check(tag, pts):
        for px, py in pts:
            if not (0 <= px <= W and 0 <= py <= H):
                bad.append(f"{tag} at ({px:.1f},{py:.1f}) outside {W:.0f}x{H:.0f}")
                return

    for el in root.iter():
        tag = el.tag.replace(SVG_NS, "")
        if tag == "rect":
            x, y = float(el.get("x")), float(el.get("y"))
            w, h = float(el.get("width")), float(el.get("height"))
            check(f"rect {el.get('fill')}", [(x, y), (x + w, y), (x, y + h), (x + w, y + h)])
        elif tag == "line":
            check("line", [(float(el.get("x1")), float(el.get("y1"))), (float(el.get("x2")), float(el.get("y2")))])
        elif tag == "circle":
            cx, cy, r = float(el.get("cx")), float(el.get("cy")), float(el.get("r"))
            check("circle", [(cx - r, cy - r), (cx + r, cy + r)])
        elif tag == "path":
            nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", el.get("d", ""))]
            check("path", list(zip(nums[0::2], nums[1::2])))
        elif tag == "text":
            x, y = float(el.get("x")), float(el.get("y"))
            size = float(el.get("font-size", "12"))
            check(f"text '{el.text}'", text_box(el, x, y, size))
    return bad


def _inside(a, b, tol=0.0):
    """Box a lies inside box b, to within tol."""
    return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[2] <= b[2] + tol and a[3] <= b[3] + tol


def _pt_in(cx, cy, box):
    return box[0] <= cx <= box[2] and box[1] <= cy <= box[3]


def _hits(a, b):
    return pc._overlap(a, b)


def label_problems(svg, boxes):
    """Every way a drawn label touches something it must not, as strings. Empty means readable.

    A label may not touch another label, a hole, a wire, a tag, a part body or a table (other than its
    own). The allowances: a ref or pin number lying wholly inside its own body (tol 2 px), and a hole
    under its own tag, or under its own body when the label lies inside that body. Also: no rotated
    text, and every box inside the canvas.
    """
    problems = []
    root = ET.fromstring(svg)
    W, H = float(root.get("width")), float(root.get("height"))
    for el in root.iter(SVG_NS + "text"):
        if "rotate" in el.get("transform", ""):
            problems.append(f"text '{el.text}' is rotated")
    for kind, owner, x0, y0, x1, y1 in boxes:
        if x0 < 0 or y0 < 0 or x1 > W or y1 > H:
            problems.append(f"{kind} {owner!r} at ({x0:.0f},{y0:.0f})-({x1:.0f},{y1:.0f}) is outside {W:.0f}x{H:.0f}")
    texts = [b for b in boxes if b[0] == "text"]
    obstacles = [b for b in boxes if b[0] in ("hole", "wire", "tag", "body")]
    owned = [b for b in boxes if b[0] in ("body", "tag") and b[1] is not None]
    for i, t in enumerate(texts):
        tb = t[2:]
        for u in texts[i + 1:]:
            if _hits(tb, u[2:]):
                problems.append(f"label {t[1]!r} touches label {u[1]!r} at ({tb[0]:.0f},{tb[1]:.0f})")
        for ob in obstacles:
            if not _hits(tb, ob[2:]):
                continue
            if ob[0] in ("body", "tag") and ob[1] is not None and ob[1] == t[1]:
                if ob[0] == "tag" or _inside(tb, ob[2:], 2.0):
                    continue
                problems.append(f"label {t[1]!r} sticks out of its own body")
                continue
            if ob[0] == "hole" and t[1] is not None:
                cx, cy = (ob[2] + ob[4]) / 2, (ob[3] + ob[5]) / 2
                own = [o for o in owned if o[1] == t[1]]
                under_tag = any(o[0] == "tag" and _pt_in(cx, cy, o[2:]) for o in own)
                under_body = any(o[0] == "body" and _pt_in(cx, cy, o[2:]) for o in own)
                in_body = any(o[0] == "body" and _inside(tb, o[2:], 2.0) for o in own)
                if under_tag or (under_body and in_body):
                    continue
            problems.append(f"label {t[1]!r} touches {ob[0]} {ob[1]!r} at ({ob[2]:.0f},{ob[3]:.0f})")
    for tab in [b for b in boxes if b[0] == "table"]:
        for other in boxes:
            if other is tab or other[1] == tab[1] and other[0] == "text":
                continue
            if other[0] in ("text", "hole", "wire", "body", "tag", "board") and _hits(tab[2:], other[2:]):
                problems.append(f"table {tab[1]!r} touches {other[0]} {other[1]!r}")
    return problems


class LabelBoxChecks(unittest.TestCase):
    """Every real board's drawing: no label touches another label, a hole, a wire, a tag or a part."""

    def test_no_label_touches_another_label_a_hole_a_wire_or_a_part(self):
        mods = pc.load_designs()
        designs = {m.DESIGN for m in mods}
        for need in ("B6", "B8", "B9", "B10", "B11", "B12"):
            self.assertIn(need, designs)  # never pass on an empty set of boards
        for m in mods:
            svg, boxes = pc.render_svg(m.BOARDS), pc.render_boxes(m.BOARDS)
            self.assertEqual(label_problems(svg, boxes), [], m.DESIGN)


if __name__ == "__main__":
    unittest.main()
