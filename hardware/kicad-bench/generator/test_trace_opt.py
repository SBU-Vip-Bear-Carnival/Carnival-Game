"""Tests for trace_opt: the underside wires are routed as the fewest, shortest bent wires (Unit 11.1)."""
import os
import random
import subprocess
import sys
import unittest

import perf_common as pc
import trace_opt
from trace_opt import conductors, edges_of, hole_seq, metrics, trace_errors, trace_rule_errors, _with

HERE = os.path.dirname(os.path.abspath(__file__))


def spec():
    return {b.id: b for m in pc.load_designs(routed=False) for b in m.BOARDS}


def routed():
    return {b.id: b for m in pc.load_designs(routed=True) for b in m.BOARDS}


def board10(runs, rails=None):
    b = pc.Board("T", "T", "t", 10, 10, rails or {})
    for net, pts in runs:
        b.run(net, pts)
    return b


class TestMerge(unittest.TestCase):
    def test_merge_vm2_shape(self):
        b = board10([
            ("N", [(5, 3), (5, 0), (0, 0)]),
            ("N", [(3, 1), (3, 0)]),
            ("N", [(2, 0), (2, 2)]),
            ("N", [(5, 3), (5, 4)]),
        ])
        m = trace_opt.merge(b)
        self.assertEqual(m, [
            {"net": "N", "path": [(0, 0), (5, 0), (5, 4)]},
            {"net": "N", "path": [(2, 0), (2, 2)]},
            {"net": "N", "path": [(3, 0), (3, 1)]},
        ])
        self.assertEqual(max(conductors(_with(b, m)).values()), 2)
        before = set()
        for r in b.runs:
            before |= set(edges_of(hole_seq(r["path"])))
        after = set()
        for r in m:
            after |= set(edges_of(hole_seq(r["path"])))
        self.assertEqual(before, after)

    def test_merge_overlap(self):
        b = board10([("N", [(0, 0), (3, 0)]), ("N", [(1, 0), (5, 0)])])
        self.assertEqual(trace_opt.merge(b), [{"net": "N", "path": [(0, 0), (5, 0)]}])

    def test_merge_drops_rail_duplicate(self):
        b = board10([("G", [(1, 2), (4, 2), (4, 5)])], rails={"G": (2, 0, 9)})
        self.assertEqual(trace_opt.merge(b), [{"net": "G", "path": [(4, 2), (4, 5)]}])

    def test_merge_loop(self):
        b = board10([("N", [(0, 0), (2, 0), (2, 2), (0, 2), (0, 0)])])
        m = trace_opt.merge(b)
        self.assertEqual(len(m), 1)
        self.assertEqual(metrics(_with(b, m))["length"], 7)
        self.assertEqual(trace_rule_errors(_with(b, m)), [])

    def test_merge_cross(self):
        b = board10([("N", [(0, 2), (4, 2)]), ("N", [(2, 0), (2, 4)])])
        m = trace_opt.merge(b)
        self.assertEqual(len(m), 2)
        self.assertEqual(conductors(_with(b, m))[(2, 2)], 2)


class TestSinglePath(unittest.TestCase):
    def test_single_path_straight(self):
        allowed = {(x, y) for x in range(8) for y in range(8)}
        self.assertEqual(trace_opt.single_path([(0, 2), (3, 2), (3, 3)], allowed, set(), 8, 8),
                         [(0, 2), (1, 2), (2, 2), (3, 2), (3, 3)])

    def test_single_path_detour(self):
        allowed = {(x, y) for x in range(8) for y in range(8)} - {(1, 2)}
        self.assertEqual(trace_opt.single_path([(0, 2), (3, 2), (3, 3)], allowed, set(), 8, 8),
                         [(0, 2), (0, 3), (1, 3), (2, 3), (3, 3), (3, 2)])

    def test_single_path_none(self):
        self.assertIsNone(trace_opt.single_path([(0, 0), (2, 0)], {(0, 0), (2, 0)}, set(), 8, 8))


class TestRuleErrors(unittest.TestCase):
    def test_rule_errors(self):
        b = board10([("A", [(0, 0), (4, 0)]), ("B", [(2, 0), (2, 3)])])
        self.assertTrue(any("wires of A and B share the hole (2, 0)" in e for e in trace_rule_errors(b)))
        b = board10([("N", [(0, 0), (3, 0)]), ("N", [(0, 0), (3, 0)])])
        self.assertTrue(any("two wires on the segment" in e for e in trace_rule_errors(b)))
        b = board10([("N", [(5, 5), (5, 8)]), ("N", [(5, 5), (8, 5)]), ("N", [(5, 5), (2, 5)])])
        self.assertTrue(any("3 conductors in hole (5, 5)" in e for e in trace_rule_errors(b)))


class TestRealBoards(unittest.TestCase):
    def test_real_boards_invariant(self):
        s_all = spec()
        r_all = routed()
        self.assertEqual(sorted(s_all), sorted(r_all))
        for bid in sorted(s_all):
            with self.subTest(board=bid):
                s = s_all[bid]
                r = r_all[bid]
                self.assertEqual(trace_opt.trace_errors(r, spec=s), [])
                m = metrics(r)
                self.assertLessEqual(m["max_conductors"], 2)
                self.assertEqual(m["over_limit"], 0)
                self.assertEqual(m["shared_segments"], 0)
                self.assertEqual(m["crossings"], 0)
                self.assertLessEqual(m["pieces"], len(s.runs))
                self.assertLessEqual(m["length"], metrics(s)["length"])
                self.assertEqual(pc.holes(r), pc.holes(s))

    def test_nets_72(self):
        boards = [b for m in pc.load_designs() for b in m.BOARDS]
        self.assertEqual(pc.nets_connected(boards), (72, 72))
        self.assertEqual(pc.check_all(boards), [])
        for b in boards:
            with self.subTest(board=b.id):
                self.assertEqual(pc.check_board(b), [])

    def test_b3_vm2(self):
        b3 = [b for b in routed().values() if b.id == "B3"][0]
        vm2 = [r for r in b3.runs if r["net"] == "VM2"]
        self.assertLessEqual(len(vm2), 3)
        c = conductors(b3)
        for p in [(23, 7), (23, 4), (21, 4), (20, 4)]:
            with self.subTest(hole=p):
                self.assertLessEqual(c[p], 2)

    def test_b3_terminal_right_edge(self):
        b3 = [b for b in routed().values() if b.id == "B3"][0]
        term = [h for h in b3.items if h["type"] == "header" and h["loom"] == "PWR12_B3"][0]
        self.assertEqual(term["pos"], [(23, 0), (23, 1)])
        self.assertEqual(b3.rails["+12V"], (0, 0, 23))


class TestInvariance(unittest.TestCase):
    def test_property_split_shuffle(self):
        for bid, s in sorted(spec().items()):
            for seed in (1, 2, 3):
                with self.subTest(board=bid, seed=seed):
                    rnd = random.Random(seed)
                    mutated_runs = []
                    for r in s.runs:
                        seq = hole_seq(r["path"])
                        if len(seq) < 2:
                            mutated_runs.append({"net": r["net"], "path": list(r["path"])})
                            continue
                        cuts = sorted(rnd.sample(range(1, len(seq) - 1), k=min(len(seq) - 2, rnd.randint(0, 3))))
                        chunks = []
                        prev = 0
                        for i in cuts + [len(seq) - 1]:
                            chunks.append(seq[prev:i + 1])
                            prev = i
                        for c in chunks:
                            if rnd.random() < 0.5:
                                c.reverse()
                        for c in chunks:
                            mutated_runs.append({"net": r["net"], "path": trace_opt.corners(c)})
                    if mutated_runs:
                        mutated_runs.append(dict(rnd.choice(mutated_runs)))
                    rnd.shuffle(mutated_runs)
                    mutated = _with(s, mutated_runs)
                    out = trace_opt.route(mutated)
                    self.assertEqual(out, trace_opt.route(s))
                    self.assertEqual(trace_errors(_with(s, out), spec=s), [])


class TestDeterminismAndCache(unittest.TestCase):
    def test_deterministic_across_processes(self):
        code = ("import perf_common as pc, trace_opt as t; "
                "print(repr([(b.id, t.route(b)) for m in pc.load_designs(routed=False) for b in m.BOARDS]))")
        outs = []
        for seed in ("0", "1"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            res = subprocess.run([sys.executable, "-c", code], cwd=HERE, env=env,
                                 capture_output=True, text=True, check=True)
            outs.append(res.stdout)
        self.assertTrue(outs[0].strip())
        self.assertEqual(outs[0], outs[1])

    def test_cached_equals_route(self):
        s = [b for b in spec().values() if b.id == "B3"][0]
        got = trace_opt.route_cached(s)
        self.assertEqual(got, trace_opt.route(s))
        got.append({"net": "X", "path": [(0, 0)]})
        got[0]["path"].append((99, 99))
        self.assertNotIn({"net": "X", "path": [(0, 0)]}, trace_opt.route_cached(s))
        self.assertNotIn((99, 99), trace_opt.route_cached(s)[0]["path"])


if __name__ == "__main__":
    unittest.main()
