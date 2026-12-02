#!/usr/bin/env python3
"""Carnival rev E10 wiring booklet, LEGO style: one picture per plug, drawn on the real Manta M5P render. Same pin table as gen_e10.py.
    python3 booklet_e10.py [tmpdir]     -> ../exports/Carnival rev E10 wiring booklet.pdf
Needs rsvg-convert (brew install librsvg); ghostscript (gs) shrinks the PDF if installed. Adapted from the Anet E10 booklet script (stdlib only)."""
import base64, os, subprocess, sys, textwrap

HERE = os.path.dirname(os.path.abspath(__file__)); IMG = os.path.join(HERE, "booklet_img")
OUT = os.path.join(HERE, "..", "exports", "Carnival rev E10 wiring booklet.pdf")
PW, PH, OX, OY = 2200, 1700, 460, 240            # page size, and where the 1200x840 board picture sits on the page
FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"
RED, BLK, ORG, YEL, BLU, GRN, PNK, GRY, CYN = "#e8302a", "#1b1b1b", "#ff8a1f", "#f2d100", "#2f7dff", "#19a84a", "#e0449a", "#9aa3ad", "#2ec7ff"
MOTOR = [BLU, RED, BLK, GRN]                      # M1 / M2 plug, top to bottom: 2B 2A 1A 1B (coil A = 1A black + 1B green, coil B = 2A red + 2B blue)

# M5P plugs on booklet_img/board.jpg: (highlight box x, y, w, h), wire landing points. Checked with a marker render, 2026-11-24
PORTS = {"DCIN": ((570, 768, 96, 62), [(594, 798), (642, 798)]),                       # + (3rd screw), - (4th)
         "TH0": ((744, 672, 48, 38), [(760, 690), (776, 690)]), "TH1": ((840, 672, 48, 38), [(856, 690), (872, 690)]),
         "EXP2": ((458, 126, 140, 60), [(528, 156)]), "EXP1": ((638, 126, 140, 60), [(708, 156)]),
         "RGB2": ((590, 222, 90, 50), [(612, 246), (634, 246), (656, 246)]), "RGB1": ((684, 222, 90, 50), [(706, 246), (728, 246), (750, 246)])}
for m, yc in (("M1", 132), ("M2", 246)): PORTS[m] = ((1150, yc - 42, 50, 84), [(1190, yc + d) for d in (-27, -9, 9, 27)])
for m, yc in (("MIN1", 90), ("MIN2", 238), ("MIN3", 386), ("MIN4", 530)): PORTS[m] = ((834, yc - 36, 48, 72), [(858, yc - 21), (858, yc), (858, yc + 21)])   # signal, GND, 5V

# Parts: step, title, subtitle, icon, box (x, y, w, h on the 2200x1700 page), side the wires leave from, wires = (port, colour per landing point or None, side the wire enters from)
PARTS = [dict(id="psu", step=4, title="12 V brick", sub="5 A, plug cut off", icon="psu", box=(30, 1112, 330, 140), side="t", wires=[("DCIN", [None, BLK], "b")]),
         dict(id="fuse", step=4, title="4 A fuse", sub="in the + wire", icon="fuse", box=(420, 1112, 300, 140), side="t", wires=[]),
         dict(id="dio", step=4, title="1N5822 diode", sub="band to the board", icon="diode", box=(810, 1112, 300, 140), side="t", wires=[("DCIN", [RED], "b")]),
         dict(id="lcd", step=7, title="16x2 LCD", sub="ribbon -> EXP1", icon="lcd", box=(1130, 112, 300, 100), side="b", wires=[("EXP1", [GRY], "t")]),
         dict(id="btn", step=8, title="5 buttons", sub="ribbon -> EXP2", icon="btn", box=(800, 112, 300, 100), side="b", wires=[("EXP2", [GRY], "t")]),
         dict(id="st1", step=9, title="LED strip 1", sub="-> RGB1", icon="strip", box=(1470, 112, 300, 100), side="b", wires=[("RGB1", [RED, CYN, BLK], "t")]),
         dict(id="st2", step=9, title="LED strip 2", sub="-> RGB2", icon="strip", box=(440, 112, 300, 100), side="b", wires=[("RGB2", [RED, CYN, BLK], "t")]),
         dict(id="pl1", step=10, title="Plate 1", sub="-> TH0", icon="plate", box=(1150, 1112, 300, 140), side="t", wires=[("TH0", [GRN, BLK], "b")]),
         dict(id="pl2", step=10, title="Plate 2", sub="-> TH1", icon="plate", box=(1500, 1112, 300, 140), side="t", wires=[("TH1", [GRN, BLK], "b")])]
for pid, title, port in (("m1", "Track 1 motor", "M1"), ("m2", "Track 2 motor", "M2")):
    PARTS.append(dict(id=pid, step=5, title=title, sub=f"4-pin plug -> {port}", icon="motor", box=(1720, PORTS[port][1][0][1] + 27 + OY - 48, 440, 96), side="l", wires=[(port, MOTOR, "r")]))
for i, (title, port) in enumerate((("Track 1 HOME switch", "MIN1"), ("Track 1 END switch", "MIN2"), ("Track 2 HOME switch", "MIN3"), ("Track 2 END switch", "MIN4"))):
    PARTS.append(dict(id=f"s{i}", step=6, title=title, sub=f"-> {port}", icon="switch", box=(1720, 592 + 120 * i, 440, 96), side="l", wires=[(port, [PNK, BLK], "r")]))
RUNS = [("psu", "r", "fuse", "l", [RED]), ("fuse", "r", "dio", "l", [RED])]      # box to box, drawn with step 4

# ---------------------------------------------------------------- drawing helpers
def b64(name): return "data:image/jpeg;base64," + base64.b64encode(open(os.path.join(IMG, name), "rb").read()).decode()
def esc(t): return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
def txt(x, y, t, size=28, w="normal", fill="#1b1b1b", anchor="start", rot=0):
    r = f' transform="rotate({rot} {x} {y})"' if rot else ""
    return f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{w}" fill="{fill}" text-anchor="{anchor}"{r}>{esc(t)}</text>'
def badge(x, y, t, col, r=24): return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}" stroke="#fff" stroke-width="4"/>' + txt(x, y + 9, t, 26 if len(t) < 3 else 20, "bold", "#fff", "middle")
def line(a, b, col, w=8): return f'<path d="M{a[0]} {a[1]} L{b[0]} {b[1]}" stroke="#fff" stroke-width="{w + 6}" stroke-linecap="round"/><path d="M{a[0]} {a[1]} L{b[0]} {b[1]}" stroke="{col}" stroke-width="{w}" stroke-linecap="round"/>'

def icon(kind, x, y):
    s = 70; c = x + s / 2; m = y + s / 2
    if kind == "motor": return f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="6" fill="#3a3f45"/><circle cx="{c}" cy="{m}" r="22" fill="#9aa3ad"/><circle cx="{c}" cy="{m}" r="6" fill="#222"/>'
    if kind == "psu":
        sc = "".join(f'<circle cx="{x + 10 + i * 12.5}" cy="{y + 58}" r="4.5" fill="#555"/>' for i in range(5))
        return f'<rect x="{x}" y="{y + 8}" width="{s}" height="{s - 8}" rx="4" fill="#b8bec4" stroke="#777"/>{sc}' + txt(c, y + 40, "12V", 18, "bold", "#333", "middle")
    if kind == "fuse": return f'<rect x="{x}" y="{m - 16}" width="{s}" height="32" rx="14" fill="#d9ecf5" stroke="#789" stroke-width="3"/><path d="M{x + 8} {m} h{s - 16}" stroke="#555" stroke-width="3"/><rect x="{x}" y="{m - 16}" width="12" height="32" fill="#c9a227"/><rect x="{x + s - 12}" y="{m - 16}" width="12" height="32" fill="#c9a227"/>'
    if kind == "diode": return f'<path d="M{x - 6} {m} h{s + 12}" stroke="#777" stroke-width="4"/><rect x="{x + 8}" y="{m - 16}" width="{s - 16}" height="32" rx="6" fill="#222"/><rect x="{x + s - 24}" y="{m - 16}" width="10" height="32" fill="#d9dde2"/>'
    if kind == "switch": return f'<rect x="{x + 6}" y="{y + 26}" width="58" height="30" rx="3" fill="#1c64d4"/><path d="M{x + 14} {y + 26} L{x + 62} {y + 12}" stroke="#ddd" stroke-width="4"/><circle cx="{x + 62}" cy="{y + 12}" r="5" fill="#ddd"/>'
    if kind == "lcd": return f'<rect x="{x}" y="{y + 8}" width="{s}" height="{s - 16}" rx="4" fill="#2b5fd6"/><rect x="{x + 8}" y="{y + 20}" width="{s - 16}" height="{s - 40}" fill="#b6e3a6"/>'
    if kind == "btn": return f'<rect x="{x + 6}" y="{y + 6}" width="{s - 12}" height="{s - 12}" rx="8" fill="#3a3f45"/><circle cx="{c}" cy="{m}" r="20" fill="{RED}" stroke="#222" stroke-width="3"/>'
    if kind == "strip": return f'<rect x="{x}" y="{m - 14}" width="{s}" height="28" rx="3" fill="#fff6c9" stroke="#333" stroke-width="2"/>' + "".join(f'<circle cx="{x + 10 + i * 17}" cy="{m}" r="6" fill="{ORG}"/>' for i in range(4))
    if kind == "plate": return f'<rect x="{x + 4}" y="{y + 4}" width="{s - 8}" height="{s - 8}" rx="4" fill="#bdbdbd" stroke="#666" stroke-width="3"/><rect x="{x + 16}" y="{y + 16}" width="{s - 32}" height="{s - 32}" fill="#8f9399"/>'
    return ""

DIRS = {"t": (0, -1), "b": (0, 1), "l": (-1, 0), "r": (1, 0)}
def curve(a, b, da, db, col, live, w=7):
    k = min(140, 0.45 * ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)
    d = f"M{a[0]:.0f} {a[1]:.0f} C{a[0] + da[0] * k:.0f} {a[1] + da[1] * k:.0f} {b[0] + db[0] * k:.0f} {b[1] + db[1] * k:.0f} {b[0]:.0f} {b[1]:.0f}"
    if not live: return f'<path d="{d}" stroke="#8a8f98" stroke-width="4" fill="none" opacity="0.5"/>'
    return (f'<path d="{d}" stroke="#fff" stroke-width="{w + 6}" fill="none" stroke-linecap="round"/><path d="{d}" stroke="{col}" stroke-width="{w}" fill="none" stroke-linecap="round"/>'
            f'<circle cx="{b[0]:.0f}" cy="{b[1]:.0f}" r="7" fill="{col}" stroke="#fff" stroke-width="3"/>')

def part_wires(p, live):
    x, y, w, h = p["box"]; n = sum(c is not None for _, cols, _ in p["wires"] for c in cols); out = []; i = 0
    for port, cols, ent in p["wires"]:
        for j, col in enumerate(cols):
            if col is None: continue
            o = (i - (n - 1) / 2) * 16; i += 1
            a = {"t": (x + w / 2 + o, y), "b": (x + w / 2 + o, y + h), "l": (x, y + h / 2 + o), "r": (x + w, y + h / 2 + o)}[p["side"]]
            lx, ly = PORTS[port][1][j]
            out.append(curve(a, (lx + OX, ly + OY), DIRS[p["side"]], DIRS[ent], col, live, 9 if col == GRY else 7))
    return out

def part_box(p):
    x, y, w, h = p["box"]
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#fff" stroke="#222" stroke-width="3"/>' + icon(p["icon"], x + 14, y + (h - 70) / 2)
            + txt(x + 100, y + h / 2 - 4, p["title"], 26, "bold") + txt(x + 100, y + h / 2 + 28, p["sub"], 20, "normal", "#555"))

def spot(box, label, where="above", ox=OX, oy=OY):
    x, y, w, h = box; x += ox; y += oy; tw = 22 + 17 * len(label)
    tx, ty = {"above": (x + w / 2 - tw / 2, y - 46), "left": (x - tw - 10, y + h / 2 - 18), "below": (x + w / 2 - tw / 2, y + h + 10)}[where]
    return (f'<rect x="{x - 4}" y="{y - 4}" width="{w + 8}" height="{h + 8}" rx="9" fill="#ffd400" fill-opacity="0.22" stroke="#ffd400" stroke-width="6"/>'
            f'<rect x="{tx}" y="{ty}" width="{tw}" height="36" rx="8" fill="#ffd400" stroke="#1b1b1b" stroke-width="2"/>' + txt(tx + tw / 2, ty + 27, label, 24, "bold", "#1b1b1b", "middle"))

def board_scene(step, spots=(), all_live=False):
    o = [f'<image href="{b64("board.jpg")}" x="{OX}" y="{OY}" width="1200" height="840"/>']
    ps = {p["id"]: p for p in PARTS}
    if step >= 4:
        for a, sa, b, sb, cols in RUNS:        # the + wire box to box
            (ax, ay, aw, ah), (bx, by, bw, bh) = ps[a]["box"], ps[b]["box"]
            o.append(curve((ax + aw, ay + ah / 2), (bx, by + bh / 2), (1, 0), (-1, 0), cols[0], all_live or step == 4))
    for p in PARTS:
        if p["step"] <= step: o += part_wires(p, all_live or p["step"] == step)
    for p in PARTS:
        if p["step"] <= step: o.append(part_box(p) if all_live or p["step"] == step else f'<g opacity="0.4" filter="url(#grey)">{part_box(p)}</g>')
    for box, label, where in spots: o.append(spot(box, label, where))
    return "".join(o)

def S(name, where="above", label=None): return (PORTS[name][0], label or name, where)

def page(title, n, body, left, right, warn=None):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="11in" height="8.5in" viewBox="0 0 {PW} {PH}">', f'<defs><filter id="grey"><feColorMatrix type="saturate" values="0"/></filter></defs><rect width="{PW}" height="{PH}" fill="#fbfaf7"/>', f'<rect width="{PW}" height="96" fill="#1b1b1b"/>',
         txt(40, 64, title, 46, "bold", "#ffd400"), txt(PW - 40, 62, f"Carnival rev E10 x Manta M5P   ·   page {n}", 28, "normal", "#ddd", "end"), body,
         f'<rect x="20" y="1286" width="{PW - 40}" height="{PH - 1306}" rx="18" fill="#fff" stroke="#ccc" stroke-width="2"/>']
    cols = []
    for lines, x0, wrap in ((left, 50, 74), (right, 1170, 60)):
        y = 1338
        for ln in lines:
            bold = ln.startswith("#")
            for k, seg in enumerate(textwrap.wrap(ln.lstrip("# "), wrap) or [""]):
                o.append(txt(x0 if bold or k == 0 else x0 + 34, y, seg, 30 if bold else 27, "bold" if bold else "normal")); y += 38 if bold else 35
        cols.append(y)
    if warn:
        segs = textwrap.wrap(warn, 70); wy = PH - 34 - 36 * len(segs)
        o.append(f'<rect x="1150" y="{wy - 40}" width="{PW - 1190}" height="{36 * len(segs) + 30}" rx="12" fill="#fff1f0" stroke="{RED}" stroke-width="3"/>')
        o += [txt(1170, wy + i * 36, ("! " if i == 0 else "  ") + s, 26, "bold", "#a8150f") for i, s in enumerate(segs)]
    if max(cols) - 35 > PH - 24 or (warn and cols[1] - 35 > PH - 34 - 36 * len(segs) - 40): print("panel overflow:", title, cols)
    o.append("</svg>")
    return "\n".join(o)

# ---------------------------------------------------------------- the two ribbon pages: mini board, ribbon, 2x5 breakout (10 screw terminals), then the parts
TX = lambda n: 130 + 104 * (n - 1)        # x of breakout terminal n
def ribbon_top(port, x0=1380, s=0.55):
    bx, by, bw, bh = PORTS[port][0]; ex, ey = x0 + PORTS[port][1][0][0] * s, 130 + PORTS[port][1][0][1] * s; b = (60 + 1120 + 150, 350)
    d = f"M{ex:.0f} {ey + 20:.0f} C{ex:.0f} {ey + 260:.0f} {b[0] + 240} {b[1]} {b[0]} {b[1]}"
    o = [f'<g transform="translate({x0} 130) scale({s})"><image href="{b64("board.jpg")}" width="1200" height="840"/>'
         f'<rect x="{bx - 6}" y="{by - 6}" width="{bw + 12}" height="{bh + 12}" rx="14" fill="#ffd400" fill-opacity="0.25" stroke="#ffd400" stroke-width="12"/></g>',
         f'<path d="{d}" stroke="#7d848c" stroke-width="34" fill="none"/><path d="{d}" stroke="#d4d8dc" stroke-width="26" fill="none"/><path d="{d}" stroke="{RED}" stroke-width="5" fill="none" stroke-dasharray="2 0" transform="translate(0 -9)"/>',
         txt(x0 + 20, 118, f"Board plug {port} (2x5 header)", 30, "bold"), txt(x0 + 330, 640, "ribbon: red stripe = pin 1", 26, "normal", "#555", "middle")]
    return "".join(o)

def breakout(used, x=60, y=280):
    o = [f'<rect x="{x}" y="{y}" width="1120" height="140" rx="14" fill="#1f6fd0" stroke="#124a91" stroke-width="4"/><rect x="{x + 1090}" y="{y + 25}" width="150" height="90" rx="8" fill="#222"/>',
         txt(x + 1165, y + 78, "IDC", 26, "bold", "#ddd", "middle")]
    for n in range(1, 11):
        t = TX(n); on = n in used
        o += [f'<rect x="{t - 34}" y="{y + 62}" width="68" height="62" rx="6" fill="{"#2fa84f" if on else "#7a8a7e"}"/><circle cx="{t}" cy="{y + 93}" r="20" fill="#d9dde2" stroke="#777" stroke-width="3"/><path d="M{t - 12} {y + 93} h24" stroke="#555" stroke-width="5"/>',
              txt(t, y + 46, str(n), 38, "bold", "#fff", "middle")]
    return "".join(o) + txt(x, y - 16, "2x5 breakout board: 10 screw terminals, numbered like the ribbon pins", 28, "bold")

def lcd_scene():
    X = lambda i: 300 + 56 * i                                  # LCD header pin i (0-based) -> x
    names = "VSS VDD V0 RS RW E D0 D1 D2 D3 D4 D5 D6 D7 A K".split()
    cols = {4: "#783c00", 3: "#e67800", 5: "#aa003c", 6: "#6e6e00", 7: "#00785a", 8: "#6e28aa", 9: BLK, 10: RED}
    lcdpin = {3: 6, 4: 4, 5: 11, 6: 12, 7: 13, 8: 14}           # breakout terminal -> LCD pin
    o = [ribbon_top("EXP1"), breakout(set(cols) | {9, 10})]
    for t, p in lcdpin.items(): o.append(line((TX(t), 424), (TX(t), 520), cols[t])); o.append(badge(TX(t), 556, str(p), cols[t]))
    o += [line((TX(9), 424), (TX(9), 520), BLK), badge(TX(9), 556, "1 5 16", BLK, 38), line((TX(10), 424), (TX(10), 520), RED), badge(TX(10), 556, "2 15", RED, 38)]
    o += [txt(60, 640, "The number in the circle is the LCD pin that wire ends on. Same colour on the LCD below.", 28, "normal", "#555")]
    o.append(f'<rect x="250" y="800" width="{56 * 15 + 100}" height="330" rx="16" fill="#2b5fd6" stroke="#173d96" stroke-width="5"/><rect x="262" y="812" width="{56 * 15 + 76}" height="44" fill="#222"/>')
    o.append(f'<rect x="330" y="960" width="{56 * 13}" height="130" fill="#b6e3a6" stroke="#333" stroke-width="3"/>' + txt(330 + 56 * 6.5, 1040, "16 x 2 LCD", 40, "normal", "#335", "middle"))
    for i, nm in enumerate(names):
        o += [f'<circle cx="{X(i)}" cy="834" r="12" fill="#d9b44a" stroke="#555" stroke-width="2"/>', txt(X(i), 893, str(i + 1), 26, "bold", "#fff", "middle"), txt(X(i) + 8, 930, nm, 22, "normal", "#dde", "start", 90)]
    tied = {3: ("pot", "#8a8a8a"), 1: (9, BLK), 2: (10, RED), 4: (4, "#783c00"), 5: (9, BLK), 6: (3, "#e67800"), 11: (5, "#aa003c"), 12: (6, "#6e6e00"), 13: (7, "#00785a"), 14: (8, "#6e28aa"), 16: (9, BLK)}
    for p, (t, c) in tied.items(): o += [line((X(p - 1), 822), (X(p - 1), 770), c), badge(X(p - 1), 746, str(t), c)]
    o += [line((X(14), 822), (X(14), 790), BLK, 6), f'<rect x="{X(14) - 26}" y="715" width="52" height="70" rx="6" fill="#d9c9a8" stroke="#555" stroke-width="3"/>', txt(X(14), 745, "330", 20, "bold", "#333", "middle"), txt(X(14), 770, "ohm", 18, "normal", "#333", "middle"),
          line((X(14), 715), (X(14), 690), RED, 6), badge(X(14), 666, "10", RED)]
    o.append(f'<circle cx="130" cy="880" r="56" fill="#2b6fd6" stroke="#123" stroke-width="4"/><path d="M130 880 l28 -28" stroke="#ddd" stroke-width="8"/>' + txt(130, 800, "10k contrast pot", 24, "bold", "#1b1b1b", "middle"))
    for dx, p, c in ((-46, "1", BLK), (0, "3", "#8a8a8a"), (46, "2", RED)): o += [line((130 + dx, 930), (130 + dx, 985), c), badge(130 + dx, 1020, p, c)]
    o.append(txt(130, 1085, "legs: LCD pin 1, 3, 2", 22, "normal", "#555", "middle"))
    return "".join(o)

def buttons_scene():
    names = [("FORWARD", "#009696"), ("SLOWER", "#00a03c"), ("STOP", "#0050be"), ("FASTER", "#3c3c78"), ("REVERSE", "#00bee6")]
    o = [ribbon_top("EXP2"), breakout({3, 4, 5, 6, 7, 9})]
    for k, (nm, c) in enumerate(names):
        t = TX(3 + k)
        o += [line((t, 424), (t, 640), c), f'<rect x="{t - 48}" y="640" width="96" height="124" rx="12" fill="#e9e9e9" stroke="#333" stroke-width="4"/><circle cx="{t}" cy="702" r="28" fill="{RED}" stroke="#222" stroke-width="4"/>',
              txt(t, 744, nm, 18, "bold", "#1b1b1b", "middle"), line((t, 764), (t, 860), BLK)]
    o += [line((TX(3), 860), (TX(9), 860), BLK, 10), line((TX(9), 424), (TX(9), 860), BLK), txt(TX(3), 920, "all the other legs share one black wire to terminal 9 (GND)", 28, "normal", "#555"),
          f'<path d="M{TX(8) - 40} 440 L{TX(8) + 40} 540 M{TX(8) + 40} 440 L{TX(8) - 40} 540" stroke="{RED}" stroke-width="14" stroke-linecap="round"/>',
          txt(TX(8), 590, "8 = RESET", 32, "bold", RED, "middle"), txt(TX(8), 628, "NOTHING here", 28, "bold", RED, "middle")]
    return "".join(o)

# ---------------------------------------------------------------- pages
def jumpers_scene():
    uart = (txt(60, 160, "A · UART jumper under Motor1 and Motor2", 32, "bold") + f'<svg x="60" y="180" width="980" height="389" viewBox="0 52 700 278"><image href="{b64("uart.jpg")}" width="700" height="330"/>'
            f'<rect x="270" y="215" width="430" height="115" fill="#fbfaf7" opacity="0.85"/><text x="480" y="285" font-family="{FONT}" font-size="26" font-weight="bold" text-anchor="middle" fill="#777">Motor3-5: no driver, no jumper</text></svg>')
    vbb = (txt(60, 650, "B · Driver power jumper on VBB (Motor1 and Motor2)", 32, "bold") + f'<svg x="60" y="670" width="980" height="395" viewBox="0 318 700 282"><image href="{b64("vbb.jpg")}" width="700" height="600"/></svg>'
           + txt(60, 1110, "Red boxes = where BTT puts the cap. Never the HV position (HV-IN stays empty).", 26, "normal", "#555"))
    usb = (txt(1140, 160, "C · VUSB jumper stays OFF", 32, "bold") + f'<svg x="1140" y="180" width="900" height="450" viewBox="440 0 180 90"><image href="{b64("board.jpg")}" width="1200" height="840"/></svg>'
           + f'<rect x="1140" y="180" width="900" height="450" fill="none" stroke="#999" stroke-width="3"/><circle cx="{1140 + (495 - 440) * 5}" cy="{180 + 50 * 5}" r="58" fill="none" stroke="{RED}" stroke-width="8"/>'
           + txt(1140, 690, "The 2-pin header next to the USB-A / HDMI parts, marked VUSB.", 26, "normal", "#555") + txt(1140, 728, "No cap on it: USB must never feed the board's 5 V rail.", 26, "normal", "#555")
           + txt(1140, 790, "Also leave off: every DIAG jumper (real limit switches).", 26, "normal", "#555"))
    return uart + vbb + usb

def parts_scene():
    parts = ["Manta M5P V1.0 (have it) + 2x TMC2209 (BTT V1.3) with heatsinks", "12 V brick, 5 A (plug cut off) + 18 AWG solid wire, red and black", "Inline 4 A fuse (holder or resettable PTC)",
             "1N5822 Schottky diode (3 A)", "2x NEMA17 motor + 4x lever limit switch + 5x push button", "16x2 LCD (HD44780), 10k pot, 3x 330 ohm resistor",
             "2x WS2812B strip (35 LEDs) + 2x 1000 uF 10 V capacitor", "2x pressure plate", "2x 2x5 IDC ribbon + 2x 2x5 breakout board (10 screw terminals)",
             "JST-XH pre-crimped pigtails: 4-pin x2, 3-pin x6, 2-pin x2", "22 AWG solid wire for everything except the 12 V", "Heat-shrink tube, small tie wraps"]
    tools = ["Multimeter (volts, beep)", "Small flat screwdriver (DCIN screws)", "Wire stripper + side cutters", "Soldering iron (pigtail splices)", "Laptop for the firmware upload (DFU)"]
    rules = ["1. Brick unplugged while you wire.", "2. Nothing plugged or unplugged on the board", "    while the brick is plugged in.", "3. Solid core wire only (18 AWG for the 12 V,",
             "    22 AWG elsewhere); short XH pigtails spliced on.", "4. Nothing on EXP2 pin 8: it is the MCU reset.", "5. Check the diode band and DCIN polarity", "    with the meter before the first power-up."]
    return (txt(60, 170, "Parts", 40, "bold") + "".join(txt(60, 230 + i * 46, "[  ]  " + t, 27) for i, t in enumerate(parts)) + txt(60, 840, "Tools", 40, "bold")
            + "".join(txt(60, 900 + i * 46, "·  " + t, 28) for i, t in enumerate(tools)) + txt(1150, 170, "Rules", 40, "bold") + "".join(txt(1150, 230 + i * 46, t, 28) for i, t in enumerate(rules)))

STEPS = [
 ("Step 4 · Power in: fuse + diode", 4, [S("DCIN", "above", "DCIN + / -")],
  ["# Do this (brick unplugged from the wall)", "1. Brick + goes through the 4 A fuse and the 1N5822 to DCIN + (3rd screw from the left). 18 AWG solid, short runs. The silver band on the diode points at the board.",
   "2. Brick - goes straight to DCIN - (4th screw). Tighten both screws, then tug each wire.", "3. Still unplugged, meter on beep: brick + to DCIN + must beep through fuse and diode."],
  ["# Plug -> where", "Brick + (red) -> fuse -> diode -> DCIN +", "Brick - (black) -> DCIN -", "Screws 1-2 are HB: leave empty."],
  "The M5P has no reverse protection: the diode is it. Band toward the board, always."),
 ("Step 5 · Motors", 5, [S("M1", "left"), S("M2", "left")],
  ["# Do this", "1. The two TMC2209 are already in Motor1 and Motor2 (page 3). Motor3-5 stay empty.", "2. 22 AWG solid from each motor to a 4-pin XH pigtail, spliced and heat-shrunk.",
   "3. Plug order, top to bottom in this picture: 2B blue, 2A red, 1A black, 1B green.", "4. Only buzzes? Swap the middle two wires (red and black).", "5. Wrong direction? Fix it in the firmware, not the wiring."],
  ["# Plug -> where", "Track 1 motor -> M1", "Track 2 motor -> M2", "Top to bottom: blue, red, black, green"], "Never plug or unplug a motor with the brick plugged in."),
 ("Step 6 · Limit switches", 6, [S("MIN1", "left"), S("MIN2", "left"), S("MIN3", "left"), S("MIN4", "left")],
  ["# Do this", "1. Each switch has three tabs: C, NC (middle), NO. We use C and NC; NO stays empty.", "2. 22 AWG solid: NC to the signal pin (top pin in this picture), C to the middle pin (GND), via a 3-pin XH pigtail. Cut its 5V wire off short.",
   "3. No resistor: the board filters. Closed at rest, so a cut wire reads as pressed."],
  ["# Plug -> where", "T1 HOME -> MIN1 (PD3)", "T1 END -> MIN2 (PD2)", "T2 HOME -> MIN3 (PC3)", "T2 END -> MIN4 (PC2)"],
  "Top pin = signal (pink), MIDDLE = GND (black), bottom 5V stays empty. Signal + 5V together shorts the rail."),
 ("Step 9 · LED strips", 9, [S("RGB1"), S("RGB2")],
  ["# Do this", "1. Wire the INPUT end of each strip (arrows point away from it). 22 AWG solid + a 3-pin XH pigtail.", "2. Left to right in this picture: 5V red, DIN cyan, GND black. 330 ohm resistor in the DIN wire, close to the strip.",
   "3. 1000 uF capacitor across 5V and GND at the strip input (stripe = GND). The board's own 5 V rail (5 A) feeds both strips: no buck."],
  ["# Plug -> where", "Strip 1 -> RGB1 (PC11)", "Strip 2 -> RGB2 (PC14)"],
  "Before the first strip, meter 5.0 V on the red pin vs the black pin (step 11). A strip plugged in backwards dies."),
 ("Step 10 · Pressure plates", 10, [S("TH0"), S("TH1")],
  ["# Do this", "1. A plate is two foil wires, no polarity. 22 AWG solid + a 2-pin XH pigtail. Plate 1 -> TH0, plate 2 -> TH1.", "2. Nothing else. The board's 4.7k pull-up to 3.3 V is the divider: no resistor, no capacitor.", "3. Recalibrate the pressure threshold in the firmware."],
  ["# Plug -> where", "Plate 1 -> TH0 (PA1)", "Plate 2 -> TH1 (PA2)", "Either way round"], "Plate between the pin and GND only. TH pins are 3.3 V logic: never 5 V."),
]

def build_pages():
    P = []
    P.append(page("Carnival rev E10 · wiring booklet", 1, board_scene(99, all_live=True),
                  ["# How to use this booklet", "One step per page. The yellow box is where this step's plug goes. Grey wires were done on an earlier page.", "Brick unplugged for every step. The game is one Manta M5P: no Unos, no bucks.",
                   "Same pin table as the KiCad sheet (exports/ ... rev E10 ... everything.pdf)."],
                  ["# What's on this page", "Everything connected, as it looks after step 11.", "Board picture: BTT Manta M5P V1.0 render.", "Not drawn: the two drivers in Motor1 and Motor2."]))
    P.append(page("Before you start", 2, parts_scene(), ["# Measure first", "Brick output with nothing connected: ___ V (expect 12).", "Motor coil resistance: ___ ohm (same pair on each motor)."],
                  ["# Where things go", "Every port, pin and MCU pin: the plan note's pin table.", "Schematic: hardware/kicad-bench/e10/carnival_e10.kicad_sch."]))
    P.append(page("Step 1 · Jumpers (board on the bench)", 3, jumpers_scene(),
                  ["# Do this before anything is plugged in", "A. One UART cap under Motor1 and Motor2, exactly where BTT marks it red. The drivers (TMC2209) go in Motor1 and Motor2 now, EN on EN.",
                   "B. Driver power cap on VBB, never HV. HV-IN stays empty.", "C. VUSB stays off."], ["# Leave these OFF", "DIAG jumpers", "VUSB", "Motor3-5: nothing plugged in"],
                  "Picture source: BTT Manta M5P V1.0 user manual, pages 12-14. A driver in backwards burns out at power-on."))
    for i, (title, st, spots, left, right, warn) in enumerate(STEPS[:3]): P.append(page(title, 4 + i, board_scene(st, spots), left, right, warn))
    P.append(page("Step 7 · LCD on EXP1 (ribbon + breakout)", 7, lcd_scene(),
                  ["# Do this", "1. Ribbon EXP1 -> breakout, red stripe on pin 1. BEFORE the LCD: meter breakout 10 = 5 V, 9 = GND (BTT keys the header the other way round from some breakouts).",
                   "2. Same colour, same number: breakout 3 -> LCD 6, 4 -> 4, 5 -> 11, 6 -> 12, 7 -> 13, 8 -> 14.",
                   "3. Breakout 9 (GND) -> LCD 1, 5, 16. Breakout 10 (5 V) -> LCD 2, and via the 330 ohm resistor -> LCD 15.", "4. 10k pot: outer legs to LCD 1 and 2, middle leg to LCD 3. Turn it until text shows."],
                  ["# Breakout -> LCD pin", "3 E -> 6   4 RS -> 4   5 D4 -> 11   6 D5 -> 12", "7 D6 -> 13   8 D7 -> 14   9 GND -> 1, 5, 16", "10 5V -> 2 and (330 ohm) 15.  LCD 7-10 unused"],
                  "Check the contrast on day 1: a 3.3 V controller driving a 5 V LCD works on BTT boards, but only just."))
    P.append(page("Step 8 · Buttons on EXP2 (ribbon + breakout)", 8, buttons_scene(),
                  ["# Do this", "1. Ribbon EXP2 -> second breakout. Breakout 3 FORWARD, 4 SLOWER, 5 STOP, 6 FASTER, 7 REVERSE: one wire each to one leg of its button.",
                   "2. The other leg of all five buttons: one black wire to breakout 9 (GND). No polarity.", "3. Breakout 8 stays EMPTY."],
                  ["# Breakout -> button", "3 FORWARD (PB8)   4 SLOWER (PB9)   5 STOP (PC10)", "6 FASTER (PB15)   7 REVERSE (PC12)", "9 GND -> all five buttons"],
                  "NEVER a button on EXP2 pin 8: it is the MCU reset."))
    for i, (title, st, spots, left, right, warn) in enumerate(STEPS[3:]): P.append(page(title, 9 + i, board_scene(st, spots), left, right, warn))
    P.append(page("Step 11 · First power-up checks", 11, board_scene(3, [S("DCIN", "above", "DCIN polarity"), S("EXP1", "above", "EXP1 5 V"), S("RGB1", "below", "RGB 5 V"), S("M1", "left", "M1 / M2")]),
                  ["# Before the wall plug", "1. Every plug fully seated, drivers EN-to-EN, no loose strands.", "2. Meter on beep, DCIN + to DCIN -: must NOT beep (no short). Diode band toward the board.",
                   "# Power on (LCD and strips still unplugged)", "3. Brick in. Board LED on, nothing warm, no smell. Anything odd: unplug.", "4. Meter: breakout 10 = 5 V, 9 = GND, RGB 5V pin = 5.0 V."],
                  ["# Then, one at a time", "5. Test each driver port: motor on M1, then M2 (dead ports are reported), before the rest.", "6. Plug the LCD, turn the pot. Then the strips. Press every switch and button (not RESET).",
                   "# If something is wrong", "LED off: diode backwards or fuse blown. LCD blank: pot, 5 V. Motor only buzzes: swap middle two wires."], None))
    return P

def main():
    tmp = sys.argv[1] if len(sys.argv) > 1 else "/tmp/e10-booklet-pages"; os.makedirs(tmp, exist_ok=True); files = []
    for i, svg in enumerate(build_pages(), 1):
        f = os.path.join(tmp, f"page{i:02d}.svg"); open(f, "w").write(svg); files.append(f)
    raw = os.path.join(tmp, "booklet-raw.pdf")
    subprocess.run(["rsvg-convert", "-f", "pdf", "-o", raw] + files, check=True)
    gs = ["gs", "-q", "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/printer", "-sColorConversionStrategy=RGB", "-dNOPAUSE", "-dBATCH"]      # rsvg stores the board photo uncompressed on every page
    try: subprocess.run(gs + [f"-sOutputFile={OUT}", raw], check=True)
    except FileNotFoundError: os.replace(raw, OUT)
    print("ok:", os.path.abspath(OUT), len(files), "pages; page SVGs in", tmp)

if __name__ == "__main__":
    main()
