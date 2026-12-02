"""Shared code for the rev E.9 perfboard layouts (Python stdlib only).

Boards are female, plugs are male. Each perf_bN.py file builds Board objects
and exports DESIGN, TITLE and BOARDS. This module places the parts, computes
the underside wires, checks every board and the whole set against
expected_full.json, and draws the SVG.

Grid: x is the column from 0 at the left, y is the row from 0 at the top.
"""
import glob
import html
import importlib.util
import json
import math
import os
import re
import textwrap
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(HERE, "expected_full.json"), encoding="utf-8") as _fh:
    NETS = json.load(_fh)
# rev E.11: PDN_UART1/2 are flying Dupont wires GIGA TX1/TX2 -> each driver's RX pin. B3 has no free path
# for a loom pin there (the U1/U4 RX holes are walled in by the EN/STEP/DIR/GND runs), so the boards don't carry them.
for _n in ("PDN_UART1", "PDN_UART2"):
    NETS.pop(_n)


def _reverse(nets):
    out = {}
    for net, members in nets.items():
        for m in members:
            out[m] = net
    return out


NET_OF = _reverse(NETS)

CREDIT = ("Designed by Lionel Weng", "VIP Bear Carnival", "Director: Dr. Chan")

DESIGNS = ["B3", "B6", "B7", "B8", "B9", "B10", "B11", "B12"]
EXPECTED_BOARDS = ["B3", "B6-T1", "B6-T2", "B7", "B8-P1", "B8-P2", "B9-S1", "B9-S2",
                   "B10", "B11", "B12"]

# Loom name -> signals, pin 1 first.
LOOMS = {
    "DRV1": ["EN1", "DIR1", "STEP1", "+3V3", "GND"],  # DIAG1 is local to B3 now
    "DRV2": ["EN2", "DIR2", "STEP2", "+3V3", "GND"],
    "LIM1": ["LIM_HOME1", "LIM_END1", "GND"],
    "LIM2": ["LIM_HOME2", "LIM_END2", "GND"],
    "BTN": ["BTN_FORWARD", "BTN_STOP", "BTN_SLOWER", "BTN_FASTER", "BTN_REVERSE", "GND"],
    "LCD": ["LCD_RS", "LCD_E", "LCD_D4", "LCD_D5", "LCD_D6", "LCD_D7", "GND"],
    "LEDS": ["STATUS", "FAULT", "+3V3", "GND"],  # DIAG1/DIAG2 left B10
    "PLATE1": ["+3V3", "PLATE1", "GND"],
    "PLATE2": ["+3V3", "PLATE2", "GND"],
    "MP3": ["UART1_TX", "UART1_RX", "GND"],
    "VSENSE": ["VSENSE", "GND"],
    "STRIP1": ["STRIP_DIN"],
    "STRIP2": ["STRIP2_DIN"],
    "PWR12_B5": ["+12V", "GND"],
    "PWR12_B3": ["+12V", "GND"],  # rails -> B3 screw terminal
    "PWR5_B9-S1": ["+5V", "GND"],
    "PWR5_B9-S2": ["+5V", "GND"],
    "PWR5_B11": ["+5V", "GND"],
    "PWR5_B12": ["+5V", "GND"],
}

# Loom name -> (end A, end B). Board ids, B1 (external), GIGA, RAILS.
# The GIGA shield (old B5) is dropped: every loom plugs straight into the GIGA's own headers.
LOOM_ENDS = {
    "DRV1": ("GIGA", "B3"), "DRV2": ("GIGA", "B3"),
    "LIM1": ("GIGA", "B6-T1"), "LIM2": ("GIGA", "B6-T2"),
    "BTN": ("GIGA", "B7"), "LCD": ("GIGA", "B12"), "LEDS": ("GIGA", "B10"),
    "PLATE1": ("GIGA", "B8-P1"), "PLATE2": ("GIGA", "B8-P2"),
    "MP3": ("GIGA", "B11"), "VSENSE": ("B1", "GIGA"),
    "STRIP1": ("GIGA", "B9-S1"), "STRIP2": ("GIGA", "B9-S2"),
    "PWR12_B5": ("RAILS", "GIGA"),
    "PWR12_B3": ("RAILS", "B3"),
    "PWR5_B9-S1": ("RAILS", "B9-S1"), "PWR5_B9-S2": ("RAILS", "B9-S2"),
    "PWR5_B11": ("RAILS", "B11"), "PWR5_B12": ("RAILS", "B12"),
}

# Board id -> refs it places.
ASSIGN = {
    "B3": ["U1", "JP3", "C1", "C12", "C14", "R17", "D10", "R21", "R23", "D14", "R25", "D16",
           "U4", "JP4", "C5", "C13", "C15", "R18", "D11", "R22", "R24", "D15", "R26", "D17"],
    "B6-T1": ["R9", "C19", "R10", "C20"], "B6-T2": ["R11", "C21", "R12", "C22"],
    "B7": ["C23", "C24", "C25", "C26", "C27"],
    "B8-P1": ["R4", "C6"], "B8-P2": ["R5", "C7"],
    "B9-S1": ["R1", "C4", "J1"], "B9-S2": ["R13", "C8", "J2"],
    "B10": ["R16", "D9", "R19", "D12", "R20", "D13"],
    "B11": ["U5", "R3", "R8", "C16", "C17"],
    "B12": ["DS1", "RV1", "R2", "C18"],
}

# Off-board ref -> the board whose part= header it plugs into.
OFF_BOARD_AT = {
    "SW6": "B6-T1", "SW7": "B6-T1", "SW8": "B6-T2", "SW9": "B6-T2",
    "SW1": "B7", "SW2": "B7", "SW3": "B7", "SW4": "B7", "SW5": "B7",
    "PP1": "B8-P1", "PP2": "B8-P2", "LS1": "B11",
    "M1": "B3", "M2": "B3",
}

# Board-level refs that sit off the layouts (rails team, the GIGA's own pins).
EXTERNAL = {
    "GIGA": ["A1"],
    "B1": ["PS1", "SW10", "F1", "D1", "D2", "C9", "C10", "R6", "R7", "R14", "D7"],
    "B2": ["U2", "C2", "C11", "R15", "D8", "J3"],
}

# Refs that are not placed yet. Each one would be a note, not an error. None since B3 (rev E.8).
DEFERRED = []

# GIGA socket pins that go straight to a loom.
A1_DIRECT = {"R5": "STRIP1", "R6": "STRIP2"}

# Physical lead order of each off-board part, as the header must list it.
# A swap in a board file is caught against this (copied from the unit tables).
PART_ORDER = {
    "SW1": ["1", "2"], "SW2": ["1", "2"], "SW3": ["1", "2"], "SW4": ["1", "2"], "SW5": ["1", "2"],
    "SW6": ["2", "1"], "SW7": ["2", "1"], "SW8": ["2", "1"], "SW9": ["2", "1"],
    "PP1": ["1", "2"], "PP2": ["1", "2"], "LS1": ["1", "2"],
    "M1": ["2", "1", "3", "4"], "M2": ["2", "1", "3", "4"],  # header reads A2 A1 B1 B2
}

RAIL_COLORS = {"+12V": "#eb7800", "+5V": "#d20000", "+3V3": "#8c00c8", "GND": "#000000"}
PALETTE = ["#1f77b4", "#2ca02c", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f",
           "#bcbd22", "#17becf", "#ff7f0e", "#0b5394", "#38761d", "#741b47"]

# Stock boards: (name, long side, short side) in holes. 4x6 cm is 14x20 holes.
STOCK = [("4×6 cm", 20, 14), ("5×7 cm", 24, 18), ("7×9 cm", 25, 20)]
# Lionel's own labelled board (2026-11-04). Used only when a Board names it (Board(..., stock=...));
# stock_for() never picks it on its own, so no other board's stock changes. Either orientation.
NAMED_STOCK = {"24 × A–J perfboard": (24, 10)}

DIRS = {"r": (1, 0), "l": (-1, 0), "d": (0, 1), "u": (0, -1)}
SPAN = {"R": 4, "C": 2, "CP": 2, "LED": 1, "D": 5, "JP": 5}
PITCH = 20  # px per hole in the SVG


def tables(nets=None, looms=None, loom_ends=None, assign=None, external=None,
           off_board_at=None, part_order=None, a1_direct=None, deferred=None):
    """Every table the checks read. Defaults are the real schematic; tests inject their own."""
    deferred_default = DEFERRED if nets is None else []  # read before nets is replaced below
    nets = NETS if nets is None else nets
    net_of = _reverse(nets)
    members = {}
    for m in net_of:
        members.setdefault(m.split(".")[0], []).append(m)
    return {
        "nets": nets,
        "net_of": net_of,
        "members": members,
        "looms": LOOMS if looms is None else looms,
        "loom_ends": LOOM_ENDS if loom_ends is None else loom_ends,
        "assign": ASSIGN if assign is None else assign,
        "external": EXTERNAL if external is None else external,
        "off_board_at": OFF_BOARD_AT if off_board_at is None else off_board_at,
        "part_order": PART_ORDER if part_order is None else part_order,
        "a1_direct": A1_DIRECT if a1_direct is None else a1_direct,
        "deferred": deferred_default if deferred is None else deferred,
    }


DEFAULT = tables()


def stock_for(w, h, stock=None):
    """(name, board_w, board_h) for a design of w x h holes, or None if nothing holds it.

    A design uses 4x6 cm (14x20 holes) if it fits in either orientation, else 5x7 cm
    (18x24), else B5's 7x9 cm (25x20). stock: a NAMED_STOCK key, used only when named,
    in either orientation (returned turned to suit the design).
    """
    if stock is not None:
        long_side, short_side = NAMED_STOCK[stock]
        if w <= long_side and h <= short_side:
            return stock, long_side, short_side
        if w <= short_side and h <= long_side:
            return stock, short_side, long_side
        return None
    for name, long_side, short_side in STOCK:
        if w <= long_side and h <= short_side:
            return name, long_side, short_side
        if w <= short_side and h <= long_side:
            return name, short_side, long_side
    return None


def size_note(w, h, stock=None):
    """The one line the drawing prints when the board isn't 4x6 cm, else None."""
    st = stock_for(w, h, stock)
    if st is None:
        if stock is not None:
            return f"{stock} cannot hold {w}×{h} holes."
        return f"No stock board holds {w}×{h} holes."
    name, bw, bh = st
    if name == "4×6 cm" or stock is not None:
        return None
    return (f"Board: {name} ({bw}×{bh} holes), because the design is {w}×{h} holes "
            f"and 4×6 cm (14×20 holes, either way round) cannot hold it.")


class Board:
    """One physical perfboard: its placed parts, sockets, headers and rails.

    rails: {net: (row, x0, x1)} for the bus rows (inclusive span). rail_axis="col": {net: (col, y0, y1)}
    for bus columns instead.
    stock: a NAMED_STOCK key, else the smallest STOCK board that fits. labels: "xy" (0-based numbers) or
    "a1" (columns lettered A.. from the left, rows numbered from 1, as printed on a labelled board).
    Item positions are holes. Parts: R/C/CP span 4/2/2 holes, LED span 1, D (diode) span 5 (pin 1 = K = band); JP (wire link) span 5; pin 1 at (x,y),
    pin 2 that many holes away in direction d (r/l/d/u; u is toward row 0).
    """

    def __init__(self, id, design, title, w, h, rails, build_note="", stock=None, labels="xy", rail_axis="row"):
        if stock is not None and stock not in NAMED_STOCK:
            raise ValueError(f"unknown stock {stock!r}")
        if labels not in ("xy", "a1"):
            raise ValueError(f"unknown labels {labels!r}")
        if labels == "a1" and w > 26:
            raise ValueError("a1 labels letter the columns A-Z: at most 26 columns")
        if rail_axis not in ("row", "col"):
            raise ValueError(f"unknown rail_axis {rail_axis!r}")
        self.id = id
        self.design = design
        self.title = title
        self.w = w
        self.h = h
        self.rails = dict(rails)
        self.rail_axis = rail_axis
        self.build_note = build_note
        self.stock = stock
        self.labels = labels
        self.items = []
        self.outlines = []
        self.keepouts = []
        self.runs = []

    def part(self, ref, kind, x, y, d="r", value="", rng="", note=""):
        """rng: the range the value may be in, printed in the Parts table. note: the job word, also in the table."""
        if kind not in SPAN:
            raise ValueError(f"unknown part kind {kind}")
        span = SPAN[kind]
        dx, dy = DIRS[d]
        pins = [("1", x, y), ("2", x + span * dx, y + span * dy)]
        self.items.append({"type": "part", "ref": ref, "kind": kind, "value": value, "rng": rng, "note": note,
                           "x": x, "y": y, "d": d, "span": span, "pins": pins})

    def pot(self, ref, x, y, d="r", value="", rng="", note=""):
        dx, dy = DIRS[d]
        pins = [(str(k + 1), x + k * dx, y + k * dy) for k in range(3)]
        self.items.append({"type": "part", "ref": ref, "kind": "POT", "value": value, "rng": rng, "note": note,
                           "x": x, "y": y, "d": d, "span": 2, "pins": pins})

    def socket(self, ref, x, y, pins, d="r", kind="F", title=""):
        """A female socket. pins: one entry per hole: a pin name, None, or "=GND"."""
        dx, dy = DIRS[d]
        cells = [(x + k * dx, y + k * dy, entry) for k, entry in enumerate(pins)]
        self.items.append({"type": "socket", "ref": ref, "kind": kind, "title": title,
                           "cells": cells})

    def socket2(self, ref, cells, kind="F", title=""):
        """A socket with explicit cells: {(x, y): entry}."""
        flat = [(x, y, entry) for (x, y), entry in sorted(cells.items(), key=lambda kv: (kv[0][1], kv[0][0]))]
        self.items.append({"type": "socket", "ref": ref, "kind": kind, "title": title,
                           "cells": flat})

    def header(self, x, y, loom=None, part=None, part_pins=None, d="r", kind="F", title="", step=None):
        """A header. Give exactly one of loom= (signals from LOOMS) or part= + part_pins=."""
        if (loom is None) == (part is None):
            raise ValueError("header needs exactly one of loom= or part=")
        if loom is not None:
            n = len(LOOMS[loom])
        else:
            if not part_pins:
                raise ValueError("part= header needs part_pins=")
            n = len(part_pins)
        step = step or (2 if kind == "SCREW" else 1)
        dx, dy = DIRS[d]
        pos = [(x + k * step * dx, y + k * step * dy) for k in range(n)]
        self.items.append({"type": "header", "loom": loom, "part": part,
                           "part_pins": list(part_pins) if part_pins else None,
                           "x": x, "y": y, "d": d, "kind": kind, "title": title,
                           "n": n, "pos": pos})

    def outline(self, x0, y0, w, h, label):
        self.outlines.append((x0, y0, w, h, label))

    def keepout_rows(self, rows, allow_ref):
        self.keepouts.append((tuple(rows), allow_ref))

    def run(self, net, points):
        """One underside run of `net` through these holes, in order.

        Each leg between two points must be horizontal or vertical; a bend is a point in the list.
        The run joins every pad and rail hole it passes over, so it must not pass over another net.
        """
        self.runs.append({"net": net, "path": [tuple(p) for p in points]})


def _on_rail(board, x, y, row, x0, x1):
    """True when hole (x, y) lies on the rail at `row` spanning x0..x1 along the board's rail axis."""
    if board.rail_axis == "col":
        return x == row and x0 <= y <= x1
    return y == row and x0 <= x <= x1


def _rail_hole(board, row, k):
    """Hole at position k along the rail at `row`."""
    return (row, k) if board.rail_axis == "col" else (k, row)


def _entry(x, y, owner, net, ref, kind, sock):
    return {"x": x, "y": y, "owner": owner, "net": net, "ref": ref, "kind": kind, "sock": sock}


def _entries(board, t=None):
    """Every pin on the board as a dict. kind: part (a part leg), pin (a socket pin),
    mech (an unused or GND-tied socket hole), hdr (a header pin)."""
    t = t or DEFAULT
    out = []
    for it in board.items:
        if it["type"] == "part":
            for pin, x, y in it["pins"]:
                owner = f"{it['ref']}.{pin}"
                out.append(_entry(x, y, owner, t["net_of"].get(owner), it["ref"], "part", False))
        elif it["type"] == "socket":
            ref = it["ref"]
            for x, y, entry in it["cells"]:
                if entry is None:
                    out.append(_entry(x, y, f"{ref}.~{x},{y}", None, ref, "mech", True))
                elif entry == "=GND":
                    out.append(_entry(x, y, f"{ref}.~{x},{y}", "GND", ref, "mech", True))
                else:
                    owner = f"{ref}.{entry}"
                    out.append(_entry(x, y, owner, t["net_of"].get(owner), ref, "pin", True))
        elif it["type"] == "header":
            name = it["loom"] or it["part"]
            hid = f"HDR:{board.id}:{name}"
            for i, (x, y) in enumerate(it["pos"]):
                if it["loom"]:
                    net = t["looms"][it["loom"]][i]
                else:
                    net = t["net_of"].get(f"{it['part']}.{it['part_pins'][i]}")
                out.append(_entry(x, y, f"{hid}:{i}", net, hid, "hdr", True))
    return out


def holes(board, t=None):
    """{(x, y): (owner, net)}. Raises ValueError if two pins share a hole."""
    out = {}
    for e in _entries(board, t):
        key = (e["x"], e["y"])
        if key in out:
            raise ValueError(f"{board.id}: two pins share hole {key}: {out[key][0]} and {e['owner']}")
        out[key] = (e["owner"], e["net"])
    return out


def _covered(a, b):
    """The holes a straight run from a to b passes over, both ends included.

    A diagonal gives just its two ends; check_board reports it as an error.
    """
    (x1, y1), (x2, y2) = a, b
    if x1 == x2:
        step = 1 if y2 >= y1 else -1
        return [(x1, y) for y in range(y1, y2 + step, step)]
    if y1 == y2:
        step = 1 if x2 >= x1 else -1
        return [(x, y1) for x in range(x1, x2 + step, step)]
    return [a, b]


def _run_holes(path):
    """Every hole a run's path passes over, in order. A one-point path is that hole."""
    if len(path) == 1:
        return [path[0]]
    out = []
    for a, b in zip(path, path[1:]):
        out += _covered(a, b)
    return out


def wires(board, t=None):
    """The underside wires as [((x1, y1), (x2, y2), net)]: one per segment of each run the board declares.

    Nothing is routed for the author. A wire exists only where board.run() was called.
    """
    out = []
    for run in board.runs:
        for a, b in zip(run["path"], run["path"][1:]):
            if a != b:
                out.append((a, b, run["net"]))
    return out


class _Joins:
    """Union-find over holes and pin owners: what the copper and the pins join up."""

    def __init__(self):
        self.parent = {}

    def add(self, a):
        self.parent.setdefault(a, a)

    def find(self, a):
        self.add(a)
        while self.parent[a] != a:
            self.parent[a] = self.parent[self.parent[a]]
            a = self.parent[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb


def _hole_key(bid, x, y):
    return f"HOLE:{bid}:{x},{y}"


def _join_board(board, t, j):
    """Join one board's pins and headers to their holes, the holes along each run, and each whole rail span.

    Nothing is joined by name: two pins of one net are one piece only if a run or a rail reaches both.
    """
    for e in _entries(board, t):
        j.union(e["owner"], _hole_key(board.id, e["x"], e["y"]))
    for run in board.runs:
        keys = [_hole_key(board.id, x, y) for x, y in _run_holes(run["path"])]
        for k in keys[1:]:
            j.union(keys[0], k)
    for net, (row, x0, x1) in board.rails.items():
        keys = [_hole_key(board.id, *_rail_hole(board, row, k)) for k in range(x0, x1 + 1)]
        for k in keys[1:]:
            j.union(keys[0], k)


def _board_pieces(board, t):
    """{net: [piece, ...]} for the pins and header pins here. A piece is a list of entries this board joins."""
    j = _Joins()
    _join_board(board, t, j)
    by_net = {}
    for e in _entries(board, t):
        if e["net"] and e["kind"] in ("part", "pin", "hdr"):
            by_net.setdefault(e["net"], []).append(e)
    out = {}
    for net, es in by_net.items():
        pieces = {}
        for e in es:
            pieces.setdefault(j.find(e["owner"]), []).append(e)
        out[net] = list(pieces.values())
    return out


def _holder(board, p, grid):
    """(net, what) for what sits in hole p: a pin's net, else a rail's net. Any occupied hole with no net gives ("?", owner)."""
    e = grid.get(p)
    if e is not None and e["net"]:
        return e["net"], e["owner"]
    for net, (row, x0, x1) in board.rails.items():
        if _on_rail(board, p[0], p[1], row, x0, x1):
            return net, f"the {net} rail"
    if e is not None:  # any occupied hole with no net (part leg, socket pin, header pin, unused socket pad)
        return "?", e["owner"]
    return None


def check_board(board, t=None):
    """Rules (a)-(j) for one board. Returns a list of error strings (empty = clean)."""
    t = t or DEFAULT
    errs = []
    bid = board.id
    ents = _entries(board, t)

    # (a) bounds and stock size
    if stock_for(board.w, board.h, board.stock) is None:
        errs.append(f"{bid}: {board.w}x{board.h} holes fit no stock board")
    for e in ents:
        if not (0 <= e["x"] < board.w and 0 <= e["y"] < board.h):
            errs.append(f"{bid}: {e['owner']} at ({e['x']},{e['y']}) is outside the {board.w}x{board.h} board")

    # (b) one pin per hole
    seen = {}
    for e in ents:
        key = (e["x"], e["y"])
        if key in seen:
            errs.append(f"{bid}: two pins in one hole {key}: {seen[key]['owner']} and {e['owner']}")
        else:
            seen[key] = e

    # (c) every assigned ref pin is placed, and nothing unassigned is placed
    placed = {e["owner"] for e in ents if e["kind"] in ("part", "pin")}
    placed_refs = {e["ref"] for e in ents if e["kind"] != "hdr"}
    assigned = set(t["assign"].get(bid, []))
    for ref in sorted(placed_refs - assigned):
        errs.append(f"{bid}: {ref} is placed here but not assigned to {bid}")
    for ref in sorted(assigned):
        for m in t["members"].get(ref, []):
            pin = m.split(".", 1)[1]
            if ref == "A1" and pin in t["a1_direct"]:
                continue
            if m not in placed:
                errs.append(f"{bid}: {m} ({t['net_of'][m]}) is not placed")

    # (d) rail rule: a bus row carries only its own net
    for net, (row, x0, x1) in board.rails.items():
        for e in ents:
            if _on_rail(board, e["x"], e["y"], row, x0, x1) and e["net"] != net:
                errs.append(f"{bid}: rail {net} (row {row}) holds {e['owner']} on {e['net']} at ({e['x']},{e['y']})")

    # (e) dangling: a header pin needs a part pin or a second header pin of its net
    hdr = [e for e in ents if e["kind"] == "hdr" and e["net"]]
    for e in hdr:
        has_part = any(o["net"] == e["net"] and o["kind"] in ("part", "pin") for o in ents)
        same_hdr = sum(1 for o in hdr if o["net"] == e["net"])
        if not has_part and same_hdr < 2:
            errs.append(f"{bid}: header pin {e['owner']} ({e['net']}) is dangling: nothing else here carries {e['net']}")

    # (f) a net with members off this board needs a header pin here
    hdr_nets = {e["net"] for e in hdr}
    nets_here = {e["net"] for e in ents if e["net"]}
    for net in sorted(nets_here):
        outside = [m for m in t["nets"].get(net, []) if m not in placed]
        if outside and net not in hdr_nets:
            errs.append(f"{bid}: net {net} has members elsewhere ({', '.join(outside[:3])}) but no header pin here carries it")

    # (g) +12V never touches a different net, unless both pins are on the same socket
    grid = {(e["x"], e["y"]): e for e in ents}
    for e in ents:
        if e["net"] != "+12V":
            continue
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = grid.get((e["x"] + dx, e["y"] + dy))
            if n is None or not n["net"] or n["net"] == "+12V":
                continue
            if e["sock"] and n["sock"] and e["ref"] == n["ref"]:
                continue
            errs.append(f"{bid}: +12V at ({e['x']},{e['y']}) touches {n['net']} at ({n['x']},{n['y']})")

    # (h) keep-out rows hold only the allowed ref
    for rows, allow in board.keepouts:
        for e in ents:
            if e["y"] in rows and e["ref"] != allow:
                errs.append(f"{bid}: {e['owner']} sits in keep-out row {e['y']} (only {allow} may)")

    # (i) the loom headers are exactly the looms LOOM_ENDS lists for this board, each once
    got = Counter(it["loom"] for it in board.items if it["type"] == "header" and it["loom"])
    want = Counter(loom for loom, ends in t["loom_ends"].items() if bid in ends)
    if got != want:
        errs.append(f"{bid}: loom headers are {sorted(got.elements())}, LOOM_ENDS expects {sorted(want.elements())}")

    # (j) each off-board ref has one part= header covering all its pins, in lead order
    part_headers = [it for it in board.items if it["type"] == "header" and it["part"]]
    for it in part_headers:
        if t["off_board_at"].get(it["part"]) != bid:
            errs.append(f"{bid}: header for {it['part']} but {it['part']} is not off-board at {bid}")
    for ref, target in t["off_board_at"].items():
        if target != bid:
            continue
        found = [it for it in part_headers if it["part"] == ref]
        pins = sorted(m.split(".", 1)[1] for m in t["members"].get(ref, []))
        if len(found) != 1:
            errs.append(f"{bid}: off-board {ref} needs one part= header, found {len(found)}")
            continue
        order = found[0]["part_pins"]
        if sorted(order) != pins:
            errs.append(f"{bid}: {ref} header covers pins {order}, the netlist has {pins}")
        want_order = t["part_order"].get(ref)
        if want_order is not None and order != want_order:
            errs.append(f"{bid}: {ref} header pins {order} but the part's order is {want_order}")
    # (k) runs: straight, on the board, never through another net; and each net's pieces here reach a header
    cover = {}
    for a, b, net in wires(board, t):
        if a[0] != b[0] and a[1] != b[1]:
            errs.append(f"{bid}: {net} run from {a} to {b} is diagonal; a run goes horizontal or vertical (add a bend point)")
            continue
        for p in _covered(a, b):
            if not (0 <= p[0] < board.w and 0 <= p[1] < board.h):
                errs.append(f"{bid}: {net} run passes {p}, outside the {board.w}x{board.h} board")
            else:
                cover.setdefault(p, set()).add(net)
    for p, nets in sorted(cover.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        if len(nets) > 1:
            errs.append(f"{bid}: runs of {' and '.join(sorted(nets))} share the hole {p}")
        for net in sorted(nets):
            holder = _holder(board, p, grid)
            if holder and holder[0] != net:
                errs.append(f"{bid}: {net} run passes through {p}, which holds {holder[1]}")
    for net, pieces in sorted(_board_pieces(board, t).items()):
        if len(pieces) > 1:
            for piece in pieces:
                if not any(e["kind"] == "hdr" for e in piece):
                    owners = ", ".join(e["owner"] for e in piece)
                    errs.append(f"{bid}: not connected: {net} at {owners} has no run or rail to the rest of {net} here")
    return errs


def _analyse(boards, t):
    """Union-find over holes, pins, headers, external ends and rails. Returns (errors, ok_nets).

    A net is whole when its pins form one piece: runs and rails join them on each board, and looms
    join the boards. A loom pin that reaches the GIGA joins the GIGA's pin for that net (an A1 member).
    """
    t = t or DEFAULT
    errs = []
    j = _Joins()
    add, find, union, parent = j.add, j.find, j.union, j.parent

    ids = [b.id for b in boards]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        errs.append(f"duplicate board id {dup}")
    board_ids = set(ids)

    for b in boards:
        _join_board(b, t, j)

    def end_node(end, loom, i, sig):
        if end in board_ids:
            return f"HDR:{end}:{loom}:{i}"
        if end == "GIGA":
            for r, lo in t["a1_direct"].items():
                if lo == loom:
                    return f"A1.{r}"
            return f"EXT:GIGA:{sig}"
        if end == "RAILS":
            return f"RAILS:{sig}"
        return f"EXT:{end}:{sig}"

    for loom, (a, c) in t["loom_ends"].items():
        for i, sig in enumerate(t["looms"][loom]):
            union(end_node(a, loom, i, sig), end_node(c, loom, i, sig))

    for ext, refs in t["external"].items():
        for ref in refs:
            for m in t["members"].get(ref, []):
                union(m, f"EXT:{ext}:{t['net_of'][m]}")

    for ref, target in t["off_board_at"].items():
        for m in t["members"].get(ref, []):
            pin = m.split(".", 1)[1]
            for b in boards:
                if b.id != target:
                    continue
                for it in b.items:
                    if it["type"] == "header" and it["part"] == ref and pin in it["part_pins"]:
                        i = it["part_pins"].index(pin)
                        union(m, f"HDR:{target}:{ref}:{i}")

    for ext in t["external"]:
        for net in ("+12V", "+5V", "GND"):
            node = f"EXT:{ext}:{net}"
            if node in parent:
                union(node, f"RAILS:{net}")

    deferred = set(t["deferred"])
    ok = {}
    comp_nets = {}
    for net, ms in t["nets"].items():
        missing = [m for m in ms if m not in parent and m.split(".")[0] not in deferred]
        if missing:
            errs.append(f"unplaced: {net}: {', '.join(missing)}")
        present = [m for m in ms if m in parent]
        roots = {find(m) for m in present}
        ok[net] = not missing and len(roots) == 1
        if len(roots) > 1:
            errs.append(f"split: {net} is not connected: {len(roots)} pieces that no run, rail or loom joins")
        for m in present:
            comp_nets.setdefault(find(m), set()).add(net)
    for root, nets in sorted(comp_nets.items(), key=lambda kv: sorted(kv[1])):
        if len(nets) > 1:
            names = sorted(nets)
            errs.append("joins " + " and ".join(names))
            for n in names:
                ok[n] = False

    table_refs = Counter()
    for refs in t["assign"].values():
        table_refs.update(refs)
    for refs in t["external"].values():
        table_refs.update(refs)
    table_refs.update(t["off_board_at"].keys())
    table_refs.update(deferred)
    netlist_refs = set(t["members"])
    for ref in sorted(netlist_refs):
        if table_refs[ref] != 1:
            errs.append(f"ref {ref} is listed {table_refs[ref]} times across ASSIGN, EXTERNAL, OFF_BOARD_AT and DEFERRED (want 1)")
    for ref in sorted(set(table_refs) - netlist_refs):
        errs.append(f"ref {ref} is in the layout tables but has no netlist pins")
    return errs, ok


def check_all(boards, t=None):
    """The global rules: every net is one piece, joins no other net, and each ref sits in one place."""
    return _analyse(boards, t)[0]


def unplaced_notes(boards, t=None):
    """Notes, not errors: the deferred refs that have netlist pins and so stay unplaced for now."""
    t = t or DEFAULT
    refs = [r for r in t["deferred"] if r in t["members"]]
    if not refs:
        return []
    return [f"unplaced: {', '.join(refs)} → solder at each driver board's EN pin"]


def nets_connected(boards, t=None):
    """(nets that are whole and alone, total nets)."""
    t = t or DEFAULT
    ok = _analyse(boards, t)[1]
    return sum(1 for v in ok.values() if v), len(t["nets"])


def _net_colours(board):
    colours = dict(RAIL_COLORS)
    names = sorted({e["net"] for e in _entries(board) if e["net"] and e["net"] not in RAIL_COLORS})
    for i, net in enumerate(names):
        colours[net] = PALETTE[i % len(PALETTE)]
    return colours


LABEL = 11   # size of the refs drawn on the board
PIN_NO = 8   # size of the pin numbers in a socket or header
TAG_R = 8    # radius of a numbered tag
DIR_WORDS = {"r": "left to right", "l": "right to left", "d": "top to bottom", "u": "bottom to top"}


def render_svg(boards):
    """One picture for one design, drawn from boards[0]. A second board adds a build table.

    The canvas is sized to its content. On the board: holes, rails, part and socket bodies, the wires
    underneath, and each part's ref. A ref goes inside its body when it fits, else in the nearest free
    spot beside it, else in a numbered tag (its number is in the table). Values, job words, header pin
    names and titles are not on the board: they are in the tables to the right (Parts, Headers and
    sockets, Wires on the underside). No label touches another label, a hole, a wire, a tag or a part.
    """
    return _draw(boards)[0]


def render_boxes(boards):
    """Every box render_svg draws, as (kind, owner, x0, y0, x1, y1).

    Kinds: text (owner: the part, socket or header it labels, or None), hole, wire (a thin box
    round each run segment or leader), body (a part, socket or header body; owner is its key),
    tag (owner "tag:<key>" of the label it stands for), table (owner "table:right") and board.
    """
    return _draw(boards)[1]


def _draw(boards):
    """(svg text, boxes) for render_svg and render_boxes."""
    b = boards[0]
    t = DEFAULT
    st = stock_for(b.w, b.h, b.stock)
    if st is None:
        stock_name, bw, bh = "no stock board", b.w, b.h
    else:
        stock_name, bw, bh = st
    ents = _entries(b, t)
    at = {(e["x"], e["y"]): e for e in ents}
    colours = _net_colours(b)
    wl = wires(b, t)

    gx0 = min([-0.5] + [o[0] for o in b.outlines])
    gy0 = min([-0.5] + [o[1] for o in b.outlines])
    gx1 = max([bw - 0.5] + [o[0] + o[2] for o in b.outlines])

    ML = 230
    notes = []  # the title block, one drawn line per entry (a long note is wrapped to several)
    size_line = size_note(b.w, b.h, b.stock)
    if size_line:
        notes += _note_lines(size_line)
    if b.build_note:
        notes += _note_lines(f"Note: {b.build_note}")
    for _, _, _, _, label in b.outlines:
        if label:
            notes += _note_lines(label)
    # the board starts below the title block: 150 px as before, lower only when the notes need the room
    MT = max(150, 64 + 18 * (len(notes) + 1) + 24)

    def X(x):
        return ML + (x - gx0) * PITCH

    def Y(y):
        return MT + (y - gy0) * PITCH

    body = []
    add = body.append
    boxes = []

    def rec(kind, owner, x0, y0, x1, y1):
        boxes.append((kind, owner, x0, y0, x1, y1))

    ext = [math.inf, math.inf, -math.inf, -math.inf]  # x0, y0, x1, y1 of everything drawn as text

    def grow(x0, y0, x1, y1):
        ext[0] = min(ext[0], x0)
        ext[1] = min(ext[1], y0)
        ext[2] = max(ext[2], x1)
        ext[3] = max(ext[3], y1)

    def text(x, y, s, size=12, anchor="start", extra="", owner=None):
        s = str(s)
        box = _box_at(s, size, anchor, x, y)
        grow(*box)
        rec("text", owner, *box)
        add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}"{extra}>{html.escape(s)}</text>')

    # title block and notes (outline labels are notes too: they are not drawn on the board)
    text(ML, 24, f"{b.design}: {b.title} (rev E.11) · top view · 0.1 in grid · {b.w}×{b.h} holes", 16)
    text(ML, 44, f"Stock: {stock_name}, drawn as {bw}×{bh} holes")
    line = 64
    for ln in notes:
        text(ML, line, ln)
        line += 18
    text(ML, line, "Coloured lines are wires on the underside; flip the board and left/right swap.")

    # board and holes
    add(f'<rect x="{X(-0.5):.1f}" y="{Y(-0.5):.1f}" width="{bw * PITCH}" height="{bh * PITCH}" '
        f'fill="#f3e3c3" stroke="#b8a27a" stroke-width="2"/>')
    rec("board", None, X(-0.5), Y(-0.5), X(-0.5) + bw * PITCH, Y(-0.5) + bh * PITCH)
    hole_pts = [(X(x), Y(y)) for y in range(bh) for x in range(bw)]
    for px, py in hole_pts:
        add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="#9e9e9e"/>')

    # rail bands and labels
    glob = []  # solid areas no label may touch: (box, owner, kind)
    rail_no = 0
    for net, (row, x0, x1) in b.rails.items():
        col = RAIL_COLORS.get(net, "#888888")
        if b.rail_axis == "col":
            # a bus column: its band runs down the column, its label sits under the board
            rx = X(row)
            add(f'<rect x="{rx - 6:.1f}" y="{Y(x0) - 8:.1f}" width="12" height="{(x1 - x0) * PITCH + 16}" '
                f'fill="{col}" fill-opacity="0.35"/>')
            glob.append(((rx - 6, Y(x0) - 8, rx + 6, Y(x1) + 8), None, "global"))
            rail_no += 1
            text(rx - 6, Y(bh - 0.5) + 18 * rail_no, f"{net} rail (rails team)", 12, "start")
            continue
        add(f'<rect x="{X(x0) - 8:.1f}" y="{Y(row) - 6:.1f}" width="{(x1 - x0) * PITCH + 16}" '
            f'height="12" fill="{col}" fill-opacity="0.35"/>')
        glob.append(((X(x0) - 8, Y(row) - 6, X(x1) + 8, Y(row) + 6), None, "global"))
        text(X(-0.5) - 40, Y(row) + 4, f"{net} rail (rails team)", 12, "end")

    # column numbers along the top, row numbers along the left
    ruler_base = Y(-0.5)
    a1 = b.labels == "a1"
    for x in range(bw):
        text(X(x), ruler_base - 8, chr(ord("A") + x) if a1 else x, 12, "middle")
    for y in range(bh):
        text(X(-0.5) - 8, Y(y) + 4, y + 1 if a1 else y, 12, "end")
    glob.append(((X(-0.5) - 12, ruler_base - 19, X(bw - 0.5) + 12, ruler_base - 4), None, "global"))

    # outlines (decoration only)
    for ox, oy, ow, oh, _ in b.outlines:
        add(f'<rect x="{X(ox):.1f}" y="{Y(oy):.1f}" width="{ow * PITCH:.1f}" height="{oh * PITCH:.1f}" '
            f'fill="none" stroke="#777777" stroke-dasharray="4 3" stroke-width="1.5"/>')

    # underside wires, drawn under the parts: only the runs the board declares
    for p, c, net in wl:
        add(f'<line x1="{X(p[0]):.1f}" y1="{Y(p[1]):.1f}" x2="{X(c[0]):.1f}" y2="{Y(c[1]):.1f}" '
            f'stroke="{colours.get(net, "#444444")}" stroke-width="3" stroke-dasharray="3 3"/>')
        rec("wire", None, *_seg_box((X(p[0]), Y(p[1])), (X(c[0]), Y(c[1]))))

    # parts, sockets and headers: bodies only; their labels are placed below
    pins_px = {}  # item index -> [(px, py, name, entry, x, y)] for each socket or header, in pin order
    for idx, it in enumerate(b.items):
        if it["type"] == "part":
            _draw_part(add, rec, it, X, Y, idx)
        else:
            pp = [(X(x), Y(y), name, entry, x, y) for x, y, name, entry in _pin_list(it)]
            pins_px[idx] = pp
            _draw_pins(add, rec, [(px, py) for px, py, *_ in pp], it["kind"], idx)

    # holes: a hole under a body belongs to that body (a label may touch it only inside that body)
    bodies = {}
    for bx in boxes:
        if bx[0] == "body":
            bodies.setdefault(bx[1], []).append(bx[2:])
    dots = []
    for px, py in hole_pts:
        owner = next((k for k, bl in bodies.items() if any(_pt_in(px, py, bb) for bb in bl)), None)
        box = (px - 3, py - 3, px + 3, py + 3)
        rec("hole", owner, *box)
        dots.append((box, owner))

    # labels: the part refs, the socket and off-board refs, and the pin numbers
    bottom = Y(bh - 0.5) + 40
    cands = []
    for idx, it in enumerate(b.items):
        if it["type"] == "part":
            cands.append(_ref_cand(it["ref"], idx, _part_geo(it, X, Y), bottom))
            continue
        pp = pins_px[idx]
        if it["type"] == "socket":
            cands.append(_ref_cand(it["ref"], idx, _geo_of(pp), bottom))
        elif it["part"]:
            cands.append(_ref_cand(it["part"], idx, _geo_of(pp), bottom))
        cands += _pin_cands(pp, idx)

    right = X(gx1) + 40  # the table column: no label may reach into it
    glob.append(((right - 6, -math.inf, math.inf, math.inf), None, "global"))
    pool = list(glob)
    pool += [(bx[2:], None, "text") for bx in boxes if bx[0] == "text"]
    pool += [(bx[2:], None, "wire") for bx in boxes if bx[0] == "wire"]
    pool += [(bx[2:], bx[1], "body") for bx in boxes if bx[0] == "body"]
    decisions, _ = place_labels(cands, pool, dots, bodies)
    tagged = {}  # item index -> its tag number
    for cand, dec in zip(cands, decisions):
        if "at" in dec:
            x, y, a = dec["at"]
            text(x, y, cand["text"], cand["size"], a, cand.get("extra", ""), owner=cand["body"])
        elif "tag" in dec:
            cx, cy = dec["tag"]
            if dec.get("leader"):
                lx, ly = dec["leader"]
                add(f'<line x1="{lx:.1f}" y1="{ly:.1f}" x2="{cx:.1f}" y2="{cy:.1f}" stroke="#444444"/>')
                rec("wire", None, *_seg_box((lx, ly), (cx, cy)))
            add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{TAG_R}" fill="#ffffff" stroke="#444444"/>')
            rec("tag", f"tag:{cand['body']}", *_tag_box((cx, cy)))
            text(cx, cy + 4, dec["n"], 11, "middle", extra=' font-weight="bold"', owner=f"tag:{cand['body']}")
            tagged[cand["body"]] = dec["n"]

    # right column: the Parts and Headers tables, the wire list, and the second build's swaps
    cur = MT - 20
    first = len(boxes)
    text(right, cur, "Parts (any value in the range shown)", 14, owner="table:right")
    cur += 18
    for idx, it in enumerate(b.items):
        row = _part_row(it)
        if row is None:
            continue
        n = tagged.get(idx)
        text(right, cur, (f"({n}) " if n else "") + row, owner="table:right")
        cur += 18
    cur += 18
    text(right, cur, "Headers and sockets (pin 1 is the yellow pad)", 14, owner="table:right")
    cur += 18
    for idx, it in enumerate(b.items):
        if it["type"] == "part":
            continue
        pp = pins_px[idx]
        n = tagged.get(idx)
        head = f"({n}) " if n else ""
        head += f"{_header_name(it)}, {_dir_word(it, pp)}: "
        items = [f"{name} {_net_label(at, x, y)}" for _, _, name, _, x, y in pp if name is not None]
        for ln in _wrap_items(head, items):
            text(right, cur, ln, owner="table:right")
            cur += 18
    cur += 18
    text(right, cur, "Wires on the underside", 14, owner="table:right")
    cur += 18
    for i, (p, c, net) in enumerate(wl, 1):
        text(right, cur, f"{i}. {hole_name(b, *p)} → {hole_name(b, *c)}  {net}", owner="table:right")
        cur += 18
    if len(boards) == 2:
        cur += 18
        text(right, cur, "Build 2: ref and loom swaps (build 1 → build 2)", 14, owner="table:right")
        cur += 18
        for i, (x1, x2) in enumerate(zip(_names(boards[0]), _names(boards[1]))):
            text(right, cur + 18 * i, f"{x1} → {x2}", owner="table:right")
    tb = [bx for bx in boxes[first:] if bx[0] == "text"]
    if tb:
        rec("table", "table:right", min(bx[2] for bx in tb), min(bx[3] for bx in tb),
            max(bx[4] for bx in tb), max(bx[5] for bx in tb))

    # canvas: sized to the content; the credits sit bottom-right inside it
    credit_w = max(_text_w(line, 14) for line in CREDIT)
    width = max(math.ceil(ext[2]) + 24, math.ceil(credit_w) + 40)
    height = math.ceil(max(ext[3], Y(bh - 0.5))) + 100
    for i, line in enumerate(CREDIT):
        text(width - 16, height - 58 + 20 * i, line, 14, "end")

    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="Helvetica, Arial, sans-serif">')
    out = [head, f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>']
    out += body
    out.append("</svg>")
    return "\n".join(out) + "\n", boxes


def _pt_in(px, py, box):
    return box[0] <= px <= box[2] and box[1] <= py <= box[3]


def _seg_box(a, b):
    """A thin box round the straight segment a-b (a wire or a leader), 1.5 px either side."""
    return (min(a[0], b[0]) - 1.5, min(a[1], b[1]) - 1.5, max(a[0], b[0]) + 1.5, max(a[1], b[1]) + 1.5)


def _pin_list(it):
    """A socket's or header's holes in pin order, as (x, y, name, entry). name is the number printed
    on the board (None for an unused or GND-tied hole, which is listed last); entry is the socket's pin."""
    if it["type"] == "header":
        return [(x, y, str(i + 1), None) for i, (x, y) in enumerate(it["pos"])]
    named = [(x, y, e) for x, y, e in it["cells"] if e not in (None, "=GND")]
    named.sort(key=lambda c: (int(c[2]), 0) if c[2].isdigit() else (10 ** 6, 0))
    rest = [(x, y, e) for x, y, e in it["cells"] if e in (None, "=GND")]
    return [(x, y, e, e) for x, y, e in named] + [(x, y, None, e) for x, y, e in rest]


def _net_label(at, x, y):
    e = at.get((x, y))
    return e["net"] if e and e["net"] else "-"


def hole_name(board, x, y):
    """How the drawing names hole (x, y): "(x,y)" from 0, or "A1" style on a labels="a1" board (column letter, row from 1)."""
    if board.labels == "a1":
        return f"{chr(ord('A') + x)}{y + 1}"
    return f"({x},{y})"


def _text_w(s, size):
    """Rough width in px of a label at this size: about 0.6 em per character."""
    return len(str(s)) * size * 0.6


def _names(board):
    names = []
    for it in board.items:
        if it["type"] == "header":
            names.append(it["loom"] or f"part {it['part']}")
        elif it["type"] == "part":
            names.append(it["ref"])
        else:
            names.append(it["ref"])
    return names


def _box_at(s, size, anchor, x, y):
    """The box a label covers: its text at baseline (x, y). It is 1.2 em tall: 0.9 em above the baseline, 0.3 below."""
    w = _text_w(s, size)
    x0 = {"start": x, "middle": x - w / 2, "end": x - w}[anchor]
    return (x0, y - size * 0.9, x0 + w, y + size * 0.3)


def _tag_box(centre):
    cx, cy = centre
    return (cx - TAG_R, cy - TAG_R, cx + TAG_R, cy + TAG_R)


def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _inside(a, b, tol=0.0):
    """Box a lies inside box b, to within tol."""
    return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[2] <= b[2] + tol and a[3] <= b[3] + tol


def place_labels(cands, fixed=(), dots=(), bodies=None):
    """Place each label at its first free spot, else as a numbered tag, else not at all (a label with tag=False).

    cands: dicts with text, size, anchor, body (the key of the part, socket or header it labels, or None),
    at (spots, best first: (x, y), or (x, y, anchor)), tag_at (tag spots, best first: (cx, cy), or
    (cx, cy, (lx, ly)) for a last-resort tag with a leader line to (lx, ly)), tag (False: no tag),
    extra (SVG attributes for the text) and legend (the text for the legend; default text).
    fixed: (box, owner, kind) solids no label may touch. kind is body (owner: its body key), tag, text,
    wire or global. dots: (box, owner) for each hole: no label may touch a hole, except one under its own body.
    bodies: {owner: [box, ...]}. A label may touch its own body only when it lies wholly inside that body.
    A tag may cover holes (its white disc hides them) but nothing else.
    Returns (decisions, legend). decisions[i] is {"at": (x, y, anchor)}, {"tag": (cx, cy), "n": n,
    "leader": (lx, ly) or None}, or {} when the label is dropped. legend is [(n, text)] in tag order.
    """
    bodies = bodies or {}
    solid = list(fixed)

    def inside_own(box, owner):
        return owner is not None and any(_inside(box, bb, 2.0) for bb in bodies.get(owner, ()))

    def clear(box, owner, items):
        for b, bk, kind in items:
            if not _overlap(box, b):
                continue
            if kind == "body" and bk is not None and bk == owner and inside_own(box, owner):
                continue
            return False
        return True

    def dots_clear(box, owner):
        for b, bk in dots:
            if _overlap(box, b) and not (bk is not None and bk == owner and inside_own(box, owner)):
                return False
        return True

    decisions, legend = [], []
    for c in cands:
        size, anchor, owner = c.get("size", 12), c.get("anchor", "start"), c.get("body")
        dec = None
        for spot in c["at"]:
            x, y = spot[0], spot[1]
            a = spot[2] if len(spot) > 2 else anchor
            box = _box_at(c["text"], size, a, x, y)
            if clear(box, owner, solid) and dots_clear(box, owner):
                solid.append((box, owner, "text"))
                dec = {"at": (x, y, a)}
                break
        if dec is None and c.get("tag", True):
            n = len(legend) + 1
            for spot in c["tag_at"]:
                cx, cy = spot[0], spot[1]
                leader = spot[2] if len(spot) > 2 else None
                tb = _tag_box((cx, cy))
                lb = _seg_box(leader, (cx, cy)) if leader else None
                if clear(tb, None, solid) and (lb is None or clear(lb, None, solid)):
                    solid.append((tb, f"tag:{owner}", "tag"))
                    if lb is not None:
                        solid.append((lb, None, "wire"))
                    dec = {"tag": (cx, cy), "n": n, "leader": leader}
                    legend.append((n, c.get("legend", c["text"])))
                    break
        decisions.append(dec if dec is not None else {})
    return decisions, legend


def _part_geo(it, X, Y):
    """Pixel geometry of one part: its pin points and the pad it sits on."""
    (_, x1, y1), (_, x2, y2) = it["pins"][0], it["pins"][-1]
    pad = 11 if it["kind"] == "POT" else 8
    return _geo([X(x1), X(x2)], [Y(y1), Y(y2)], pad,
                inside=(it["kind"] in ("R", "C", "CP") and y1 == y2 and
                        _text_w(it["ref"], LABEL) + 4 <= abs(x2 - x1) - 12))


def _geo_of(pp):
    return _geo([p[0] for p in pp], [p[1] for p in pp], 8)


def _geo(xs, ys, pad, inside=False):
    """Footprint of a body: its box with pad px round its pins, the row bands near it, and where a ref goes inside."""
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    row_ys = sorted({y + k * PITCH for y in ys for k in range(-2, 3)})
    centre_y = (y0 + y1) / 2
    inner = centre_y + 0.3 * LABEL if inside else None
    return {"L": x0 - pad, "R": x1 + pad, "T": y0 - pad, "B": y1 + pad, "mx": (x0 + x1) / 2,
            "my": centre_y, "rows": row_ys, "inside": inner}


def _ref_cand(ref, idx, g, bottom):
    """A ref: inside its body if it fits, else beside it (right, left, then the bands above and below), else a tag."""
    L, R, T, B, mx, my = g["L"], g["R"], g["T"], g["B"], g["mx"], g["my"]
    spots = []
    if g["inside"] is not None:
        spots.append((mx, g["inside"], "middle"))
    bands = sorted({v for ry in g["rows"] for v in (ry + 13.3, ry - 6.7)}, key=lambda v: (abs(v - my), v))
    ranked = []
    for v in bands:
        d = abs(v - my)
        ranked += [(0, d, 0, (R + 6, v, "start")), (0, d, 1, (L - 6, v, "end")), (1, d, 2, (mx, v, "middle"))]
    ranked.sort(key=lambda r: r[:3])
    spots += [r[3] for r in ranked]
    tags = [(R + 14, my), (L - 14, my), (mx, T - 14), (mx, B + 14), (R + 14, T - 14), (L - 14, T - 14),
            (R + 14, B + 14), (L - 14, B + 14), (mx, bottom + 30, (mx, B))]
    return {"text": ref, "size": LABEL, "anchor": "start", "body": idx, "at": spots, "tag_at": tags, "legend": ref}


def _pin_cands(pp, idx):
    """The number of each named pin, in the gap to its nearest neighbour pin (inside the block)."""
    named = [(px, py) for px, py, name, *_ in pp if name is not None]
    cands = []
    for px, py, name, *_ in pp:
        if name is None:
            continue
        best = {}
        for qx, qy in named:
            if (qx, qy) == (px, py):
                continue
            if qy == py and abs(qx - px) <= 2 * PITCH:
                key = "h+" if qx > px else "h-"
            elif qx == px and abs(qy - py) <= 2 * PITCH:
                key = "v+" if qy > py else "v-"
            else:
                continue
            d = abs(qx - px) + abs(qy - py)
            if key not in best or d < best[key][0]:
                best[key] = (d, qx, qy)
        spots = []
        for key in ("h+", "h-", "v+", "v-"):
            if key not in best:
                continue
            _, qx, qy = best[key]
            if key[0] == "h":
                spots.append(((px + qx) / 2, py + 0.3 * PIN_NO, "middle"))
            else:
                spots.append((px, (py + qy) / 2 + 0.3 * PIN_NO, "middle"))
        cands.append({"text": name, "size": PIN_NO, "anchor": "middle", "body": idx, "at": spots,
                      "tag": False, "extra": ' fill="#ffffff"'})
    return cands


def _part_row(it):
    """One row of the Parts table: ref, value (and the range it may be in), then the job word."""
    if it["type"] != "part":
        return None
    if it["kind"] == "LED":
        desc = " ".join(s for s in (it["value"], "LED", "(K (flat), A (long leg))") if s)
    elif it["kind"] == "D":
        desc = f'{it["value"]} diode (band = K = pin 1)'
    elif it["kind"] == "JP":
        desc = "bare wire link on the top side (no part)"
    else:
        desc = it["value"]
        if it["rng"]:
            desc = f"{desc} (any {it['rng']})".strip()
    row = f"{it['ref']}   {desc}"
    return f"{row}   {it['note']}" if it["note"] else row


def _header_name(it):
    if it["type"] == "socket":
        ref, title = it["ref"], it["title"]
        return ref if not title or title == ref else f"{ref} ({title})"
    if it["loom"]:
        title = it["title"]
        if not title:
            return it["loom"]
        return title if it["loom"] in title else f"{it['loom']} ({title})"
    title = it["title"]
    if not title:
        return it["part"]
    return title if it["part"] in title else f"{it['part']} ({title})"


def _dir_word(it, pp):
    """Which way the pin numbers run along the block."""
    if it["type"] == "header":
        return DIR_WORDS[it["d"]]
    if len(pp) < 2:
        return ""
    (x1, y1), (x2, y2) = (pp[0][0], pp[0][1]), (pp[1][0], pp[1][1])
    if x1 == x2:
        return "top to bottom" if y2 > y1 else "bottom to top"
    return "left to right" if x2 > x1 else "right to left"


# LED body fill by colour word in the part's value; red is the fallback for any other or missing word
LED_FILLS = {"green": "#43a047", "yellow": "#fdd835", "red": "#e53935"}
NOTE_WRAP = 130  # characters per line of a note in the title block (the longest note on any other board is 121)


def _note_lines(s):
    """A note wrapped to NOTE_WRAP characters with textwrap (the title block is drawn one line per entry)."""
    return textwrap.wrap(str(s), NOTE_WRAP) or [""]


def _wrap_items(head, items, width=100):
    """head + the items joined by ' · ', wrapped onto indented lines of about width characters."""
    lines, cur, joint = [], head, ""
    for s in items:
        if len(cur) + len(joint) + len(s) > width and cur.strip():
            lines.append(cur)
            cur, joint = "    " + s, " · "
            continue
        cur = cur + joint + s
        joint = " · "
    lines.append(cur)
    return lines


def _draw_part(add, rec, it, X, Y, idx):
    """The part's body and leads. Its ref is placed by render_svg, not drawn here."""
    (_, x1, y1), (_, x2, y2) = it["pins"][0], it["pins"][-1]
    px1, py1, px2, py2 = X(x1), Y(y1), X(x2), Y(y2)
    horiz = py1 == py2
    kind = it["kind"]
    add(f'<line x1="{px1:.1f}" y1="{py1:.1f}" x2="{px2:.1f}" y2="{py2:.1f}" stroke="#666666" stroke-width="2"/>')
    body = _seg_box((px1, py1), (px2, py2))
    if kind == "JP":   # a bare wire is 3 px thin; pad its body box to 6 px so the underside outline keeps it
        body = (body[0] - 1.5, body[1] - 1.5, body[2] + 1.5, body[3] + 1.5)
    rec("body", idx, *body)
    if kind == "JP":
        add(f'<line class="wirelink" x1="{px1:.1f}" y1="{py1:.1f}" x2="{px2:.1f}" y2="{py2:.1f}" stroke="#9a9a9a" stroke-width="4" stroke-linecap="round"/>')
        return
    if kind == "LED":
        words = (it["value"] or "").lower().split()
        colour = next((c for c in ("green", "yellow", "red") if c in words), "red")
        add(f'<circle cx="{px1:.1f}" cy="{py1:.1f}" r="8" fill="{LED_FILLS[colour]}" stroke="#555555"/>')
        rec("body", idx, px1 - 8, py1 - 8, px1 + 8, py1 + 8)
        return
    if kind == "POT":
        add(f'<rect x="{px2 - 11:.1f}" y="{py2 - 11:.1f}" width="22" height="22" fill="#c9a227" stroke="#7a6010"/>')
        rec("body", idx, px2 - 11, py2 - 11, px2 + 11, py2 + 11)
        return
    if horiz:
        bx, by, bw_, bh_ = min(px1, px2) + 6, py1 - 6, abs(px2 - px1) - 12, 12
    else:
        bx, by, bw_, bh_ = px1 - 6, min(py1, py2) + 6, 12, abs(py2 - py1) - 12
    fill = {"R": "#e8c99b", "C": "#5b8fd6", "CP": "#2f4f8f", "D": "#3b3b3b"}[kind]
    add(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw_:.1f}" height="{bh_:.1f}" fill="{fill}" stroke="#444444"/>')
    rec("body", idx, bx, by, bx + bw_, by + bh_)
    if kind == "D":
        # the band sits across the body at the pin-1 (K) end
        cx, cy = px1 + 0.22 * (px2 - px1), py1 + 0.22 * (py2 - py1)
        bw, bh = (4, 12) if horiz else (12, 4)
        add(f'<rect x="{cx - bw / 2:.1f}" y="{cy - bh / 2:.1f}" width="{bw}" height="{bh}" fill="#e0e0e0"/>')
    if kind == "CP":
        # white stripe on the pin-2 side marks the negative end; a white + on the pin-1 side the positive
        if horiz:
            add(f'<rect x="{px2 - 12:.1f}" y="{py2 - 6:.1f}" width="4" height="12" fill="#ffffff"/>')
            cx, cy = px1 + 10, py1
        else:
            add(f'<rect x="{px2 - 6:.1f}" y="{py2 - 12:.1f}" width="12" height="4" fill="#ffffff"/>')
            cx, cy = px1, py1 + 10
        add(f'<rect x="{cx - 3:.1f}" y="{cy - 1:.1f}" width="6" height="2" fill="#ffffff"/>')
        add(f'<rect x="{cx - 1:.1f}" y="{cy - 3:.1f}" width="2" height="6" fill="#ffffff"/>')


def _draw_pins(add, rec, pts, kind, idx):
    """One socket or header's body over its holes, a grey pad in each hole and a yellow pad on pin 1."""
    if not pts:
        return
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    fill = {"F": "#222222", "SCREW": "#2e7d32", "M": "#1e5fbf"}.get(kind, "#222222")
    pad = 8
    x0, y0, x1, y1 = min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad
    add(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="{fill}" rx="3"/>')
    rec("body", idx, x0, y0, x1, y1)
    for i, (px, py) in enumerate(pts):
        pf = "#ffd54f" if i == 0 else "#dddddd"
        add(f'<rect x="{px - 4:.1f}" y="{py - 4:.1f}" width="8" height="8" fill="{pf}"/>')


def load_designs(routed=True):
    """Import every perf_bN.py in this folder, sorted by number. No shared list to edit.

    routed=False gives the hand-written runs (the spec trace_opt routes from)."""
    mods = []
    paths = glob.glob(os.path.join(HERE, "perf_b*.py"))
    paths.sort(key=lambda p: int(re.search(r"perf_b(\d+)", os.path.basename(p)).group(1)))
    for path in paths:
        name = os.path.splitext(os.path.basename(path))[0]
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if routed:
            import trace_opt  # local import: trace_opt imports this module
            for b in mod.BOARDS:
                b.runs = trace_opt.route_cached(b)
        mods.append(mod)
    return mods
