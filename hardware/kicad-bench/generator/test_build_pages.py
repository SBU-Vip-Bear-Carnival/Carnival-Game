"""Tests for build_pages: one SVG per page of the LEGO-style build booklet for B3.

Run from this folder:  python3 -m unittest -v test_build_pages
Needs every perf_bN.py, like test_build_steps.
"""
import math
import re
import unittest
import xml.etree.ElementTree as ET

import perf_common as pc
import build_steps as bs
import build_pages as bp

NS = "{http://www.w3.org/2000/svg}"


def _cls(root, name):
    return [el for el in root.iter() if el.get("class") == name]


def _texts(root):
    return " ".join(el.text or "" for el in root.iter(NS + "text"))


def _col_x(root, label):
    return next(float(el.get("x")) for el in root.iter(NS + "text")
                if el.get("class") == "col" and el.text == label)


def bp_name(board, it):
    """The name a part or socket or header carries on its page: its ref, or its header name."""
    return it["ref"] if it["type"] == "part" else bs.pc._header_name(it)


class B3Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b3 = [m for m in pc.load_designs() if m.DESIGN == "B3"][0].BOARDS[0]
        cls.steps = bs.make_steps(cls.b3)
        cls.pages = bp.booklet_svgs(cls.b3, cls.steps)
        cls.roots = [ET.fromstring(p) for p in cls.pages]
        cls.top = [k for k, s in enumerate(cls.steps) if s["side"] == "top"]
        cls.under = [k for k, s in enumerate(cls.steps) if s["side"] == "under"]

    def page_index(self, k):
        # cover is page 0, top steps follow (step k is page k+1), then the FLIP page, then the underside steps
        # and the plug-in page: every step after the top side is one page further on
        return k + 1 + (0 if self.steps[k]["side"] == "top" else 1)

    def test_page_count_order(self):
        self.assertEqual(len(self.pages), 28)
        for svg, root in zip(self.pages, self.roots):
            self.assertEqual(root.get("width"), "1600")
            self.assertEqual(root.get("height"), "1131")
            self.assertTrue(svg.endswith("</svg>\n"))
        self.assertIn("Parts list", _texts(self.roots[0]))
        self.assertIn("FLIP THE BOARD OVER", _texts(self.roots[8]))

    def test_board_bigger(self):
        self.assertGreaterEqual(bp.page_scale(self.b3), 1.5)

    def test_top_highlight_fade(self):
        for k in self.top:
            root = self.roots[self.page_index(k)]
            self.assertEqual(len(_cls(root, "hl")), len(self.steps[k]["items"]), k)
            faded = [g for g in _cls(root, "faded") if len(list(g))]
            self.assertEqual(bool(faded), k > 0, k)

    def test_under_mirrored(self):
        p9, p1 = self.roots[9], self.roots[1]
        self.assertGreater(_col_x(p9, "0"), _col_x(p9, "23"))
        self.assertLess(_col_x(p1, "0"), _col_x(p1, "23"))

    def test_under_wires(self):
        for j, k in enumerate(self.under):
            step = self.steps[k]
            root = self.roots[self.page_index(k)]
            wl = bs.wire_list(self.b3, step)
            old = sum(len(bs.wire_list(self.b3, self.steps[u])) for u in self.under[:j])
            self.assertEqual(len(_cls(root, "wire-now")), len(wl), k)
            self.assertEqual(len(_cls(root, "wire-old")), old, k)
            self.assertEqual(len(_cls(root, "rail-now")), len(step["rails"]), k)
            self.assertEqual(len(_cls(root, "wline")), len(wl) + len(step["rails"]), k)

    def test_dots(self):
        n = len(pc._entries(self.b3))
        self.assertEqual(len(_cls(self.roots[8], "dot")), n)
        for k in self.under:
            self.assertEqual(len(_cls(self.roots[self.page_index(k)], "dot")), n, k)

    def test_checkboxes(self):
        for k, step in enumerate(self.steps):
            root = self.roots[self.page_index(k)]
            self.assertEqual(len(_cls(root, "check")), len(bs.box_rows(self.b3, step)), k)
        self.assertEqual(len(_cls(self.roots[0], "check")),
                         len(bs.parts_list(self.b3, self.steps)) + len(bp.TOOLS))

    def test_polarity_on_page(self):
        titles = [s["title"] for s in self.steps]
        diodes = self.roots[1 + titles.index("Diodes")]
        self.assertIn("band (stripe)", _texts(diodes))
        self.assertIn("(9,5)", _texts(diodes))
        leds = self.roots[1 + titles.index("LEDs")]
        self.assertIn("long leg", _texts(leds))
        self.assertIn("(1,8)", _texts(leds))

    def test_step_number(self):
        for k, step in enumerate(self.steps):
            nos = _cls(self.roots[self.page_index(k)], "stepno")
            self.assertEqual(len(nos), 1, k)
            self.assertEqual(nos[0].text, str(step["n"]))
            self.assertEqual(nos[0].get("font-size"), "110")

    def test_find_it_ring(self):
        for k in self.under:
            step = self.steps[k]
            root = self.roots[self.page_index(k)]
            n = len(bs.wire_list(self.b3, step)) + len(step["rails"])
            self.assertEqual(len(_cls(root, "ring")), n, k)

    def test_underside_outlines(self):
        names = [bp_name(self.b3, it) for it in self.b3.items]
        for k in self.under:
            root = self.roots[self.page_index(k)]
            self.assertGreaterEqual(len(_cls(root, "outline")), len(self.b3.items), k)
            text = _texts(root)
            for name in names:
                self.assertIn(name, text, (k, name))

    def test_sockets_are_strips(self):
        socket_strips = sum(len(bs.strips(it)) for it in self.b3.items if it["type"] == "socket")
        self.assertEqual(len(_cls(self.roots[0], "strip")), socket_strips)
        for root in self.roots[:-1]:
            self.assertEqual(_cls(root, "module"), [])

    def test_plug_page(self):
        root = self.roots[-1]
        self.assertEqual(len(_cls(root, "hl")), 4)
        self.assertEqual(len(_cls(root, "module")), 2)
        self.assertEqual(len(_cls(root, "check")), 3)
        text = _texts(root)
        self.assertIn("Plug in and check", text)
        self.assertIn("TMC2209", text)
        self.assertIn("A2 · A1 · B1 · B2", text)
        self.assertIn("RESET", text)
        self.assertIn("tell Lionel", text)

    def test_cover_board(self):
        root = self.roots[0]
        self.assertEqual(_cls(root, "hl"), [])
        self.assertEqual(len(_cls(root, "wire-dash")), len(pc.wires(self.b3)))
        self.assertEqual(len(pc.wires(self.b3)), 82)


class Guards(unittest.TestCase):
    def test_build_steps_unchanged_by_pages(self):
        # the drawing module must not change the board data it reads
        b3 = [m for m in pc.load_designs() if m.DESIGN == "B3"][0].BOARDS[0]
        before = repr(pc.wires(b3))
        bp.booklet_svgs(b3, bs.make_steps(b3))
        self.assertEqual(repr(pc.wires(b3)), before)


TRANSFORM = re.compile(r"translate\(([-\d.]+),([-\d.]+)\) scale\(([-\d.]+)\)")
LEGEND = re.compile(r"^\(\d+\) ")


def _page_texts(root):
    """Every text on a page as (text, box in page px, class). A text inside a scaled group is mapped through it."""
    out = []
    for child in root:
        m = TRANSFORM.search(child.get("transform") or "") if child.tag == NS + "g" else None
        s, tx, ty = (float(m.group(3)), float(m.group(1)), float(m.group(2))) if m else (1.0, 0.0, 0.0)
        for el in child.iter(NS + "text"):
            box = pc._box_at(el.text or "", float(el.get("font-size")), el.get("text-anchor", "start"),
                             float(el.get("x")), float(el.get("y")))
            out.append((el.text or "", (tx + s * box[0], ty + s * box[1], tx + s * box[2], ty + s * box[3]),
                        el.get("class")))
    return out


def _to_page(frame, box):
    s, x0, y0 = frame["s"], frame["x0"], frame["y0"]
    return (x0 + s * box[0], y0 + s * box[1], x0 + s * box[2], y0 + s * box[3])


def _dist(a, b):
    dx = max(0.0, b[0] - a[2], a[0] - b[2])
    dy = max(0.0, b[1] - a[3], a[1] - b[3])
    return math.hypot(dx, dy)


class AllBoardPages(unittest.TestCase):
    """The label rules, on every page of every board's booklet (the first board of each design)."""

    @classmethod
    def setUpClass(cls):
        cls.boards = []
        for mod in pc.load_designs():
            b = mod.BOARDS[0]
            steps = bs.make_steps(b)
            rep = []
            pages = bp.booklet_svgs(b, steps, report=rep)
            cls.boards.append((mod.DESIGN, b, [ET.fromstring(p) for p in pages], rep))

    def test_every_text_inside_the_page(self):
        for design, b, roots, rep in self.boards:
            for n, root in enumerate(roots, 1):
                for text, box, _ in _page_texts(root):
                    ok = box[0] >= 0 and box[1] >= 0 and box[2] <= bp.PAGE_W and box[3] <= bp.PAGE_H
                    self.assertTrue(ok, (design, n, text))

    def test_no_label_dropped(self):
        for design, b, roots, rep in self.boards:
            for entry in rep:
                self.assertEqual(entry["dropped"], [], (design, entry["page"]))

    def test_labels_clear_of_rulers_caption_and_legend(self):
        for design, b, roots, rep in self.boards:
            for entry in rep:
                root = roots[entry["page"] - 1]
                furniture = [box for txt, box, cls in _page_texts(root)
                             if cls in ("col", "row", "side") or LEGEND.match(txt)]
                for lab in entry["labels"]:
                    box = _to_page(entry["frame"], lab["box"])
                    for f in furniture:
                        self.assertFalse(pc._overlap(box, f), (design, entry["page"], lab["text"]))

    def test_labels_inside_or_outside_the_board(self):
        for design, b, roots, rep in self.boards:
            for entry in rep:
                bd = entry["frame"]["board"]
                for lab in entry["labels"]:
                    box = lab["box"]
                    whole = pc._inside(box, bd) or not pc._overlap(box, bd)
                    self.assertTrue(whole, (design, entry["page"], lab["text"]))

    def test_labels_inside_the_page(self):
        for design, b, roots, rep in self.boards:
            for entry in rep:
                for lab in entry["labels"]:
                    box = _to_page(entry["frame"], lab["box"])
                    self.assertTrue(box[0] >= 0 and box[1] >= 0 and box[2] <= bp.PAGE_W and box[3] <= bp.PAGE_H,
                                    (design, entry["page"], lab["text"]))

    def test_ref_labels_near_their_body(self):
        for design, b, roots, rep in self.boards:
            for entry in rep:
                for lab in entry["labels"]:
                    if lab["kind"] != "ref":
                        continue
                    own = entry["own"].get(lab["owner"], [])
                    self.assertTrue(own, (design, entry["page"], lab["text"]))
                    self.assertLessEqual(min(_dist(lab["box"], bb) for bb in own), 1.5 * pc.PITCH,
                                         (design, entry["page"], lab["text"]))

    def test_labels_clear_of_other_parts_and_labels(self):
        for design, b, roots, rep in self.boards:
            for entry in rep:
                labs = entry["labels"]
                for i, lab in enumerate(labs):
                    for box, owner, kind in entry["solids"]:
                        if owner is not None and owner == lab["owner"]:
                            continue
                        self.assertFalse(pc._overlap(lab["box"], box),
                                         (design, entry["page"], lab["text"], kind))
                    for other in labs[i + 1:]:
                        self.assertFalse(pc._overlap(lab["box"], other["box"]),
                                         (design, entry["page"], lab["text"], other["text"]))


if __name__ == "__main__":
    unittest.main()
