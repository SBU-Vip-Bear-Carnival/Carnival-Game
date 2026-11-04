"""Shared code for the rev E.7 perfboard layouts (Python stdlib only).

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
import os
import re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(HERE, "expected_full.json"), encoding="utf-8") as _fh:
    NETS = json.load(_fh)


def _reverse(nets):
    out = {}
    for net, members in nets.items():
        for m in members:
            out[m] = net
    return out


NET_OF = _reverse(NETS)

CREDIT = ("Designed by Lionel Weng", "VIP Bear Carnival", "Director: Dr. Chan")

DESIGNS = ["B5", "B6", "B7", "B8", "B9", "B10", "B11", "B12"]
EXPECTED_BOARDS = ["B5", "B6-T1", "B6-T2", "B7", "B8-P1", "B8-P2", "B9-S1", "B9-S2",
                   "B10", "B11", "B12"]

# Loom name -> signals, pin 1 first.
LOOMS = {
    "DRV1": ["+3V3", "STEP1", "DIR1", "EN1", "GND", "DIAG1"],
    "DRV2": ["+3V3", "STEP2", "DIR2", "EN2", "GND", "DIAG2"],
    "LIM1": ["LIM_HOME1", "LIM_END1", "GND"],
    "LIM2": ["LIM_HOME2", "LIM_END2", "GND"],
    "BTN": ["BTN_FORWARD", "BTN_STOP", "BTN_SLOWER", "BTN_FASTER", "BTN_REVERSE", "GND"],
    "LCD": ["LCD_RS", "LCD_E", "LCD_D4", "LCD_D5", "LCD_D6", "LCD_D7", "GND"],
    "LEDS": ["STATUS", "FAULT", "DIAG1", "DIAG2", "+3V3", "GND"],
    "PLATE1": ["+3V3", "PLATE1", "GND"],
    "PLATE2": ["+3V3", "PLATE2", "GND"],
    "MP3": ["UART1_TX", "UART1_RX", "GND"],
    "VSENSE": ["VSENSE", "GND"],
    "STRIP1": ["STRIP_DIN"],
    "STRIP2": ["STRIP2_DIN"],
    "PWR12_B5": ["+12V", "GND"],
    "PWR5_B9-S1": ["+5V", "GND"],
    "PWR5_B9-S2": ["+5V", "GND"],
    "PWR5_B11": ["+5V", "GND"],
    "PWR5_B12": ["+5V", "GND"],
}

# Loom name -> (end A, end B). Board ids, B1/B3/B4 (external), GIGA, RAILS.
LOOM_ENDS = {
    "DRV1": ("B5", "B3"), "DRV2": ("B5", "B4"),
    "LIM1": ("B5", "B6-T1"), "LIM2": ("B5", "B6-T2"),
    "BTN": ("B5", "B7"), "LCD": ("B5", "B12"), "LEDS": ("B5", "B10"),
    "PLATE1": ("B5", "B8-P1"), "PLATE2": ("B5", "B8-P2"),
    "MP3": ("B5", "B11"), "VSENSE": ("B1", "B5"),
    "STRIP1": ("GIGA", "B9-S1"), "STRIP2": ("GIGA", "B9-S2"),
    "PWR12_B5": ("RAILS", "B5"),
    "PWR5_B9-S1": ("RAILS", "B9-S1"), "PWR5_B9-S2": ("RAILS", "B9-S2"),
    "PWR5_B11": ("RAILS", "B11"), "PWR5_B12": ("RAILS", "B12"),
}

# Board id -> refs it places.
ASSIGN = {
    "B5": ["A1", "R21", "R22"],
    "B6-T1": ["R9", "C19", "R10", "C20"], "B6-T2": ["R11", "C21", "R12", "C22"],
    "B7": ["C23", "C24", "C25", "C26", "C27"],
    "B8-P1": ["R4", "C6"], "B8-P2": ["R5", "C7"],
    "B9-S1": ["R1", "C4", "J1"], "B9-S2": ["R13", "C8", "J2"],
    "B10": ["R16", "D9", "R19", "D12", "R20", "D13", "R25", "D16", "R26", "D17"],
    "B11": ["U5", "R3", "R8", "C16", "C17"],
    "B12": ["DS1", "RV1", "R2", "C18"],
}

# Off-board ref -> the board whose part= header it plugs into.
OFF_BOARD_AT = {
    "SW6": "B6-T1", "SW7": "B6-T1", "SW8": "B6-T2", "SW9": "B6-T2",
    "SW1": "B7", "SW2": "B7", "SW3": "B7", "SW4": "B7", "SW5": "B7",
    "PP1": "B8-P1", "PP2": "B8-P2", "LS1": "B11",
}

# Board-level refs that sit off the layouts (rails team or drivers).
EXTERNAL = {
    "B1": ["PS1", "SW10", "F1", "D1", "D2", "C9", "C10", "R6", "R7", "R14", "D7"],
    "B2": ["U2", "C2", "C11", "R15", "D8", "J3"],
    "B3": ["U1", "D3", "D5", "C1", "C12", "C14", "R17", "D10", "M1"],
    "B4": ["U4", "D4", "D6", "C5", "C13", "C15", "R18", "D11", "M2"],
}

# GIGA socket pins that go straight to a loom (never placed on B5).
A1_DIRECT = {"R5": "STRIP1", "R6": "STRIP2"}

# Physical lead order of each off-board part, as the header must list it.
# A swap in a board file is caught against this (copied from the unit tables).
PART_ORDER = {
    "SW1": ["1", "2"], "SW2": ["1", "2"], "SW3": ["1", "2"], "SW4": ["1", "2"], "SW5": ["1", "2"],
    "SW6": ["2", "1"], "SW7": ["2", "1"], "SW8": ["2", "1"], "SW9": ["2", "1"],
    "PP1": ["1", "2"], "PP2": ["1", "2"], "LS1": ["1", "2"],
}

RAIL_COLORS = {"+12V": "#eb7800", "+5V": "#d20000", "+3V3": "#8c00c8", "GND": "#000000"}
PALETTE = ["#1f77b4", "#2ca02c", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f",
           "#bcbd22", "#17becf", "#ff7f0e", "#0b5394", "#38761d", "#741b47"]

# Stock boards: (name, long side, short side) in holes. 4x6 cm is 14x20 holes.
STOCK = [("4×6 cm", 20, 14), ("5×7 cm", 24, 18), ("7×9 cm", 25, 20)]

DIRS = {"r": (1, 0), "l": (-1, 0), "d": (0, 1), "u": (0, -1)}
SPAN = {"R": 4, "C": 2, "CP": 2, "LED": 1}
PITCH = 20  # px per hole in the SVG


def tables(nets=None, looms=None, loom_ends=None, assign=None, external=None,
           off_board_at=None, part_order=None, a1_direct=None):
    """Every table the checks read. Defaults are the real schematic; tests inject their own."""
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
    }


DEFAULT = tables()


def stock_for(w, h):
    """(name, board_w, board_h) for a design of w x h holes, or None if nothing holds it.

    A design uses 4x6 cm (14x20 holes) if it fits in either orientation, else 5x7 cm
    (18x24), else B5's 7x9 cm (25x20).
    """
    for name, long_side, short_side in STOCK:
        if w <= long_side and h <= short_side:
            return name, long_side, short_side
        if w <= short_side and h <= long_side:
            return name, short_side, long_side
    return None


def size_note(w, h):
    """The one line the drawing prints when the board isn't 4x6 cm, else None."""
    st = stock_for(w, h)
    if st is None:
        return f"No stock board holds {w}×{h} holes."
    name, bw, bh = st
    if name == "4×6 cm":
        return None
    return (f"Board: {name} ({bw}×{bh} holes), because the design is {w}×{h} holes "
            f"and 4×6 cm (14×20 holes, either way round) cannot hold it.")


class Board:
    """One physical perfboard: its placed parts, sockets, headers and rails.

    rails: {net: (row, x0, x1)} for the bus rows (inclusive span).
    Item positions are holes. Parts: R/C/CP span 4/2/2 holes, LED span 1; pin 1 at (x,y),
    pin 2 that many holes away in direction d (r/l/d/u; u is toward row 0).
    """

    def __init__(self, id, design, title, w, h, rails, build_note=""):
        self.id = id
        self.design = design
        self.title = title
        self.w = w
        self.h = h
        self.rails = dict(rails)
        self.build_note = build_note
        self.items = []
        self.outlines = []
        self.keepouts = []

    def part(self, ref, kind, x, y, d="r", value=""):
        if kind not in SPAN:
            raise ValueError(f"unknown part kind {kind}")
        span = SPAN[kind]
        dx, dy = DIRS[d]
        pins = [("1", x, y), ("2", x + span * dx, y + span * dy)]
        self.items.append({"type": "part", "ref": ref, "kind": kind, "value": value,
                           "x": x, "y": y, "d": d, "span": span, "pins": pins})

    def pot(self, ref, x, y, d="r", value=""):
        dx, dy = DIRS[d]
        pins = [(str(k + 1), x + k * dx, y + k * dy) for k in range(3)]
        self.items.append({"type": "part", "ref": ref, "kind": "POT", "value": value,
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

    def header(self, x, y, loom=None, part=None, part_pins=None, d="r", kind="F", title=""):
        """A header. Give exactly one of loom= (signals from LOOMS) or part= + part_pins=."""
        if (loom is None) == (part is None):
            raise ValueError("header needs exactly one of loom= or part=")
        if loom is not None:
            n = len(LOOMS[loom])
        else:
            if not part_pins:
                raise ValueError("part= header needs part_pins=")
            n = len(part_pins)
        step = 2 if kind == "SCREW" else 1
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


def _dist2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def wires(board, t=None):
    """Underside wires as [((x1, y1), (x2, y2), net)]. Per net: a minimum spanning tree.

    A railed net is seeded by its free or same-net holes in the rail span, so each
    pin wires to the nearest point of the bus. Ties break on the pin's (y, x), then
    the target's (y, x).
    """
    t = t or DEFAULT
    ents = _entries(board, t)
    occ = {}
    for e in ents:
        occ.setdefault((e["x"], e["y"]), e)
    out = []
    for net in sorted({e["net"] for e in ents if e["net"]}):
        pins = [(e["x"], e["y"]) for e in ents if e["net"] == net]
        conn = set()
        rail = board.rails.get(net)
        if rail:
            row, x0, x1 = rail
            for col in range(x0, x1 + 1):
                o = occ.get((col, row))
                if o is None or o["net"] == net:
                    conn.add((col, row))
        todo = [p for p in pins if p not in conn]
        if not conn:
            start = min(pins, key=lambda p: (p[1], p[0]))
            conn.add(start)
            todo.remove(start)
        while todo:
            best = None
            for p in todo:
                for c in conn:
                    key = (_dist2(p, c), p[1], p[0], c[1], c[0])
                    if best is None or key < best[0]:
                        best = (key, p, c)
            _, p, c = best
            out.append((p, c, net))
            conn.add(p)
            todo.remove(p)
    return out


def check_board(board, t=None):
    """Rules (a)-(j) for one board. Returns a list of error strings (empty = clean)."""
    t = t or DEFAULT
    errs = []
    bid = board.id
    ents = _entries(board, t)

    # (a) bounds and stock size
    if stock_for(board.w, board.h) is None:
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
            if e["y"] == row and x0 <= e["x"] <= x1 and e["net"] != net:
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
    return errs


def _analyse(boards, t):
    """Union-find over pins, headers, external ends and rails. Returns (errors, ok_nets)."""
    t = t or DEFAULT
    errs = []
    parent = {}

    def add(a):
        parent.setdefault(a, a)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        add(a)
        add(b)
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    ids = [b.id for b in boards]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        errs.append(f"duplicate board id {dup}")
    board_ids = set(ids)

    for b in boards:
        ents = _entries(b, t)
        for e in ents:
            add(e["owner"])
        by_net = {}
        for e in ents:
            if e["net"]:
                by_net.setdefault(e["net"], []).append(e["owner"])
        for owners in by_net.values():
            for o in owners[1:]:
                union(owners[0], o)
        for net, (row, x0, x1) in b.rails.items():
            on = [e["owner"] for e in ents if e["y"] == row and x0 <= e["x"] <= x1]
            for o in on[1:]:
                union(on[0], o)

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

    ok = {}
    comp_nets = {}
    for net, ms in t["nets"].items():
        missing = [m for m in ms if m not in parent]
        if missing:
            errs.append(f"unplaced: {net}: {', '.join(missing)}")
        present = [m for m in ms if m in parent]
        roots = {find(m) for m in present}
        if not missing and len(roots) == 1:
            ok[net] = True
        else:
            ok[net] = False
        if len(roots) > 1:
            errs.append(f"split: {net} is in {len(roots)} pieces that are not wired together")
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
    netlist_refs = set(t["members"])
    for ref in sorted(netlist_refs):
        if table_refs[ref] != 1:
            errs.append(f"ref {ref} is listed {table_refs[ref]} times across ASSIGN, EXTERNAL and OFF_BOARD_AT (want 1)")
    for ref in sorted(set(table_refs) - netlist_refs):
        errs.append(f"ref {ref} is in the layout tables but has no netlist pins")
    return errs, ok


def check_all(boards, t=None):
    """The global rules: every net is one piece, joins no other net, and each ref sits in one place."""
    return _analyse(boards, t)[0]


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


def render_svg(boards):
    """One picture for one design, drawn from boards[0]. A second board adds a build table."""
    b = boards[0]
    t = DEFAULT
    st = stock_for(b.w, b.h)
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
    gy1 = max([bh - 0.5] + [o[1] + o[3] for o in b.outlines])

    ML, MT, MR, MB = 230, 150, 420, 170

    def X(x):
        return ML + (x - gx0) * PITCH

    def Y(y):
        return MT + (y - gy0) * PITCH

    out = []
    add = out.append

    def text(x, y, s, size=12, anchor="start", extra=""):
        add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}"{extra}>{html.escape(str(s))}</text>')

    wlines = len(wl) + 4
    if len(boards) == 2:
        wlines += len(boards[0].items) + 2
    width = X(gx1) + MR
    height = max(Y(gy1) + MB, MT + 18 * wlines + 80)
    right = X(gx1) + 40

    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
        f'viewBox="0 0 {width:.0f} {height:.0f}" font-family="Helvetica, Arial, sans-serif">')
    add(f'<rect x="0" y="0" width="{width:.0f}" height="{height:.0f}" fill="#ffffff"/>')

    # title block
    text(ML, 24, f"{b.design}: {b.title} (rev E.7) · top view · 0.1 in grid · {b.w}×{b.h} holes", 16)
    text(ML, 44, f"Stock: {stock_name}, drawn as {bw}×{bh} holes")
    line = 64
    size_line = size_note(b.w, b.h)
    if size_line:
        text(ML, line, size_line)
        line += 18
    if b.build_note:
        text(ML, line, f"Note: {b.build_note}")

    # board and holes
    add(f'<rect x="{X(-0.5):.1f}" y="{Y(-0.5):.1f}" width="{bw * PITCH}" height="{bh * PITCH}" '
        f'fill="#f3e3c3" stroke="#b8a27a" stroke-width="2"/>')
    for y in range(bh):
        for x in range(bw):
            add(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="3" fill="#9e9e9e"/>')

    # rail bands and labels
    for net, (row, x0, x1) in b.rails.items():
        col = RAIL_COLORS.get(net, "#888888")
        add(f'<rect x="{X(x0) - 8:.1f}" y="{Y(row) - 6:.1f}" width="{(x1 - x0) * PITCH + 16}" '
            f'height="12" fill="{col}" fill-opacity="0.35"/>')
        text(X(-0.5) - 40, Y(row) + 4, f"{net} rail (rails team)", 12, "end")

    # column numbers along the top, row numbers along the left
    for x in range(bw):
        text(X(x), Y(-0.5) - 8, x, 12, "middle")
    for y in range(bh):
        text(X(-0.5) - 8, Y(y) + 4, y, 12, "end")

    # outlines (decoration only)
    for ox, oy, ow, oh, label in b.outlines:
        add(f'<rect x="{X(ox):.1f}" y="{Y(oy):.1f}" width="{ow * PITCH:.1f}" height="{oh * PITCH:.1f}" '
            f'fill="none" stroke="#777777" stroke-dasharray="4 3" stroke-width="1.5"/>')
        text(X(ox) + 4, Y(oy) + 14, label, 12, extra=' fill="#555555"')

    # underside wires, drawn under the parts
    for p, c, net in wl:
        add(f'<line x1="{X(p[0]):.1f}" y1="{Y(p[1]):.1f}" x2="{X(c[0]):.1f}" y2="{Y(c[1]):.1f}" '
            f'stroke="{colours.get(net, "#444444")}" stroke-width="3" stroke-dasharray="3 3"/>')
    text(X(-0.5), Y(bh - 0.5) + 36,
         "coloured lines are wires on the underside; flip the board and left/right swap.", 12)

    # parts and headers
    for it in b.items:
        if it["type"] == "part":
            _draw_part(add, text, it, X, Y)
        elif it["type"] == "socket":
            cells = [(x, y) for x, y, _ in it["cells"]]
            _draw_pins(add, text, cells, it["kind"], it["title"] or it["ref"], X, Y, "r", at)
        elif it["type"] == "header":
            cells = list(it["pos"])
            title = it["title"] or (it["loom"] or it["part"])
            _draw_pins(add, text, cells, it["kind"], title, X, Y, it["d"], at)

    # right column: wire list, and the second build's swaps
    text(right, MT - 20, "Wires on the underside", 14)
    for i, (p, c, net) in enumerate(wl, 1):
        text(right, MT + 18 * i, f"{i}. ({p[0]},{p[1]}) → ({c[0]},{c[1]})  {net}")
    row = MT + 18 * (len(wl) + 2)
    if len(boards) == 2:
        text(right, row, "Build 2: ref and loom swaps (build 1 → build 2)", 14)
        row += 18
        for i, (x1, x2) in enumerate(zip(_names(boards[0]), _names(boards[1]))):
            text(right, row + 18 * i, f"{x1} → {x2}")

    # credits, bottom-right, one text element per line
    for i, line in enumerate(CREDIT):
        text(width - 16, height - 58 + 20 * i, line, 14, "end")

    add("</svg>")
    return "\n".join(out) + "\n"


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


def _draw_part(add, text, it, X, Y):
    (_, x1, y1), (_, x2, y2) = it["pins"][0], it["pins"][-1]
    px1, py1, px2, py2 = X(x1), Y(y1), X(x2), Y(y2)
    horiz = py1 == py2
    kind = it["kind"]
    add(f'<line x1="{px1:.1f}" y1="{py1:.1f}" x2="{px2:.1f}" y2="{py2:.1f}" stroke="#666666" stroke-width="2"/>')
    if kind == "LED":
        add(f'<circle cx="{px1:.1f}" cy="{py1:.1f}" r="8" fill="#e53935" stroke="#555555"/>')
        text(px1 + 10, py1 - 6, f"{it['ref']} K (flat) {it['value']}".strip())
        text(px2 + 10, py2 + 14, "A (long leg)")
        return
    if kind == "POT":
        add(f'<rect x="{px2 - 11:.1f}" y="{py2 - 11:.1f}" width="22" height="22" fill="#c9a227" stroke="#7a6010"/>')
    else:
        if horiz:
            bx, by, bw_, bh_ = min(px1, px2) + 6, py1 - 6, abs(px2 - px1) - 12, 12
        else:
            bx, by, bw_, bh_ = px1 - 6, min(py1, py2) + 6, 12, abs(py2 - py1) - 12
        fill = {"R": "#e8c99b", "C": "#5b8fd6", "CP": "#2f4f8f"}[kind]
        add(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw_:.1f}" height="{bh_:.1f}" fill="{fill}" stroke="#444444"/>')
        if kind == "CP":
            # white stripe on the pin-2 side marks the negative end
            if horiz:
                add(f'<rect x="{px2 - 12:.1f}" y="{py2 - 6:.1f}" width="4" height="12" fill="#ffffff"/>')
                text(px1 - 4, py1 + 4, "+", 14, extra=' font-weight="bold"')
            else:
                add(f'<rect x="{px2 - 6:.1f}" y="{py2 - 12:.1f}" width="12" height="4" fill="#ffffff"/>')
                text(px1 + 10, py1 + 4, "+", 14, extra=' font-weight="bold"')
    text((px1 + px2) / 2 - 20, min(py1, py2) - 14, f"{it['ref']} {it['value']}".strip(), 12)


def _draw_pins(add, text, cells, kind, title, X, Y, d, at):
    """Draw one socket or header: a body over the holes, each pad labelled with its net."""
    if not cells:
        return
    xs = [X(x) for x, _ in cells]
    ys = [Y(y) for _, y in cells]
    fill = {"F": "#222222", "SCREW": "#2e7d32", "M": "#1e5fbf"}.get(kind, "#222222")
    pad = 8
    add(f'<rect x="{min(xs) - pad:.1f}" y="{min(ys) - pad:.1f}" width="{max(xs) - min(xs) + 2 * pad:.1f}" '
        f'height="{max(ys) - min(ys) + 2 * pad:.1f}" fill="{fill}" rx="3"/>')
    for (x, y), px, py in zip(cells, xs, ys):
        add(f'<rect x="{px - 4:.1f}" y="{py - 4:.1f}" width="8" height="8" fill="#dddddd"/>')
        net = at[(x, y)]["net"] if (x, y) in at else None
        if not net:
            continue
        if d in ("r", "l"):
            add(f'<text x="{px + 4:.1f}" y="{py - 8:.1f}" font-size="12" '
                f'transform="rotate(-45 {px + 4:.1f} {py - 8:.1f})">{html.escape(net)}</text>')
        else:
            text(px + 10, py + 4, net)
    text(min(xs), max(ys) + 26, title, 12)
    if kind == "M":
        text(min(xs), min(ys) - 22, "pins go DOWN into the GIGA", 12)


def load_designs():
    """Import every perf_bN.py in this folder, sorted by number. No shared list to edit."""
    mods = []
    paths = glob.glob(os.path.join(HERE, "perf_b*.py"))
    paths.sort(key=lambda p: int(re.search(r"perf_b(\d+)", os.path.basename(p)).group(1)))
    for path in paths:
        name = os.path.splitext(os.path.basename(path))[0]
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mods.append(mod)
    return mods
