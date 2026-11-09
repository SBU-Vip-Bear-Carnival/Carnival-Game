"""LEGO-style build pages for one perfboard: one SVG per page of the booklet (stdlib only).

Top-side pages highlight this step's parts in full colour and grey the earlier ones. Underside pages
mirror the board, so the picture matches the board in your hands. Parts and sockets are drawn with
perf_common's own drawing functions, so they look like the layout drawing, only bigger.
"""
import html
import textwrap

import perf_common as pc
import build_steps as bs

PAGE_W, PAGE_H = 1600, 1131
LEFT_X, LEFT_W = 40, 440                                  # step number, title, tip, parts box, wire list
BOARD_X0, BOARD_Y0, BOARD_W, BOARD_H = 520, 70, 1040, 980  # where the board group may go
MARGIN = 40                                               # inner px round the board for the rulers
RIGHT_X = 860                                             # the cover's parts list and tools column
HL_FILL, HL_STROKE = "#fff59d", "#ff6d00"
RING, RING_PAD = "#ff6d00", 0.6 * pc.PITCH                # find-it ring round each new wire
OUTLINE, GREY_REF = "#9e9e9e", "#757575"                  # underside: part outlines and their refs
STRIP, MODULE = "#222222", "#263238"                      # socket header strips; the TMC2209 body
OLD_WIRE, SOLDER, SOLDER_EDGE = "#c4c4c4", "#b0b0b0", "#757575"
TAN, TAN_EDGE = "#f3e3c3", "#b8a27a"
DEFS = '<defs><filter id="grey"><feColorMatrix type="saturate" values="0"/></filter></defs>'
TOOLS = ["Soldering iron with a fine tip, and solder", "Flush cutters, to clip the legs", "Wire strippers",
         "Solid-core hookup wire (22 AWG), plus thick wire where the build note says",
         "Tweezers or small pliers", "Tape or Blu-Tack, to hold parts in while the board is upside down"]
PART_KINDS = ("R", "C", "CP", "D", "LED", "POT")
ROUND = ' stroke-linecap="round"'
FLIP_LINES = ["FLIP THE", "BOARD OVER"]
FLIP_TEXT = ("Turn the board over left-to-right, like turning a page. Every picture from here on shows the "
             "UNDERSIDE (the solder side): column 0 is now on the RIGHT and the column numbers run right to left. "
             "The grey dots are the legs you just soldered.")


def _t(x, y, s, size, anchor="start", cls=None, bold=False, fill=None):
    attrs = f' class="{cls}"' if cls else ""
    attrs += f' font-size="{size}"'
    if anchor != "start":
        attrs += f' text-anchor="{anchor}"'
    if bold:
        attrs += ' font-weight="bold"'
    if fill:
        attrs += f' fill="{fill}"'
    return f'<text x="{x:.1f}" y="{y:.1f}"{attrs}>{html.escape(str(s))}</text>'


def _line(a, b, stroke, width, cls=None, extra=""):
    c = f' class="{cls}"' if cls else ""
    return (f'<line{c} x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
            f'stroke="{stroke}" stroke-width="{width}"{extra}/>')


def board_size(board):
    st = pc.stock_for(board.w, board.h, board.stock)
    return (st[1], st[2]) if st else (board.w, board.h)


def inner_size(board):
    bw, bh = board_size(board)
    return bw * pc.PITCH + 2 * MARGIN, bh * pc.PITCH + 2 * MARGIN


def page_scale(board):
    inner_w, inner_h = inner_size(board)
    return min(BOARD_W / inner_w, BOARD_H / inner_h)


def mapper(board, mirror):
    """(X, Y) from hole coordinates to inner page px. mirror: the underside, column 0 on the right."""
    bw, _ = board_size(board)
    P = pc.PITCH

    def X(x):
        return MARGIN + ((bw - 1 - x) if mirror else x) * P + P / 2

    def Y(y):
        return MARGIN + y * P + P / 2

    return X, Y


def _rulers(board, mirror):
    """Every column and row number in the margins: (text, x, y, anchor, class, bold)."""
    bw, bh = board_size(board)
    P = pc.PITCH
    X, Y = mapper(board, mirror)
    a1 = board.labels == "a1"
    out = []
    for x in range(bw):
        s = chr(ord("A") + x) if a1 else str(x)
        for yy in (MARGIN - 8, MARGIN + bh * P + 16):
            out.append((s, X(x), yy, "middle", "col", x % 5 == 0))
    for y in range(bh):
        s = str(y + 1) if a1 else str(y)
        out.append((s, MARGIN - 6, Y(y) + 4, "end", "row", y % 5 == 0))
        out.append((s, MARGIN + bw * P + 6, Y(y) + 4, "start", "row", y % 5 == 0))
    return out


def board_base(add, board, mirror):
    bw, bh = board_size(board)
    P = pc.PITCH
    X, Y = mapper(board, mirror)
    add(f'<rect x="{MARGIN}" y="{MARGIN}" width="{bw * P}" height="{bh * P}" fill="{TAN}" '
        f'stroke="{TAN_EDGE}" stroke-width="2"/>')
    for y in range(bh):
        for x in range(bw):
            add(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="3" fill="#9e9e9e"/>')
    for s, x, y, anchor, cls, bold in _rulers(board, mirror):
        add(_t(x, y, s, 10, anchor, cls, bold=bold))
    cap = ("UNDERSIDE (the solder side): column 0 is on the RIGHT" if mirror
           else "TOP SIDE (the parts side)")
    add(_t(MARGIN, MARGIN + bh * P + 34, cap, 12, "start", "side", bold=True))


def board_group(parts, board, s):
    """The board's inner drawing, scaled and centred in the board area of the page."""
    inner_w, _ = inner_size(board)
    x0 = BOARD_X0 + (BOARD_W - inner_w * s) / 2
    return f'<g transform="translate({x0:.1f},{BOARD_Y0:.1f}) scale({s:.4f})">' + "".join(parts) + "</g>"


def _entry_dots(board, X, Y, add):
    for e in pc._entries(board):
        add(f'<circle class="dot" cx="{X(e["x"]):.1f}" cy="{Y(e["y"]):.1f}" r="4.5" '
            f'fill="{SOLDER}" stroke="{SOLDER_EDGE}"/>')


def draw_socket(add, rec, it, X, Y, idx):
    """A socket as one black header strip per column of its holes, a grey pad in each hole, yellow on pin 1."""
    first = pc._pin_list(it)[0][:2]
    for group in bs.strip_cells(it):
        pts = [(X(x), Y(y)) for x, y in group]
        x0, y0 = min(p[0] for p in pts) - 8, min(p[1] for p in pts) - 8
        x1, y1 = max(p[0] for p in pts) + 8, max(p[1] for p in pts) + 8
        add(f'<rect class="strip" x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" '
            f'fill="{STRIP}" rx="3"/>')
        rec("body", idx, x0, y0, x1, y1)
        for (x, y), (px, py) in zip(group, pts):
            pf = "#ffd54f" if (x, y) == first else "#dddddd"
            add(f'<rect x="{px - 4:.1f}" y="{py - 4:.1f}" width="8" height="8" fill="{pf}"/>')


def draw_module(it, X, Y):
    """The TMC2209 module's body over its two socket strips, with its name. Drawn on the last page only."""
    holes = bs.item_holes(it)
    xs = [X(x) for x, _ in holes]
    ys = [Y(y) for _, y in holes]
    pad = 14
    x0, y0, x1, y1 = min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad
    svg = [f'<rect class="module" x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" rx="6" '
           f'fill="{MODULE}" stroke="#000000" stroke-width="2"/>',
           _t((x0 + x1) / 2, (y0 + y1) / 2 + 4, "TMC2209", 11, "middle", bold=True, fill="#ffffff")]
    return svg, (x0, y0, x1, y1)


def draw_item(add, rec, board, idx, X, Y):
    it = board.items[idx]
    if it["type"] == "part":
        pc._draw_part(add, rec, it, X, Y, idx)
    elif it["type"] == "socket":
        draw_socket(add, rec, it, X, Y, idx)
    else:
        pc._draw_pins(add, rec, [(X(x), Y(y)) for x, y, *_ in pc._pin_list(it)], it["kind"], idx)


def _collect(board, idx, X, Y):
    """The SVG strings draw_item makes for one item, and the body boxes it reports."""
    out, boxes = [], []

    def rec(kind, owner, *box):
        if kind == "body":
            boxes.append(box)

    draw_item(out.append, rec, board, idx, X, Y)
    return out, boxes


def draw_icon(add, row, cx, cy, colour):
    """A small picture of one parts-box row, drawn from its kind (part kind, or hkind for a socket/header)."""
    noop = lambda *a: None
    kind = row["kind"]
    if kind in PART_KINDS:
        if kind == "POT":
            pins, X = [("1", 0, 0), ("2", 1, 0), ("3", 2, 0)], (lambda x: cx - 30 + 30 * x)
        elif kind == "LED":
            pins, X = [("1", 0, 0), ("2", 1, 0)], (lambda x: cx - 12 + 24 * x)
        else:
            pins, X = [("1", 0, 0), ("2", 1, 0)], (lambda x: cx - 40 + 80 * x)
        fake = {"kind": kind, "value": row["value"], "pins": pins}
        pc._draw_part(add, noop, fake, X, lambda y: cy, -1)
    elif kind in ("socket", "header"):
        m = min(row["pins"], 8)
        pts = [(cx - (m - 1) * 5 + 10 * i, cy) for i in range(m)]
        pc._draw_pins(add, noop, pts, row["hkind"], -1)
    elif kind == "wire":
        add(_line((cx - 40, cy), (cx + 40, cy), colour, 5, extra=ROUND))
    elif kind == "rail":
        add(_line((cx - 40, cy), (cx + 40, cy), "#9e9e9e", 4, extra=ROUND))


def draw_box(add, board, rows, x, y, w, heading):
    """The parts box: a checkbox, icon and text per row. Returns the box's bottom y."""
    colours = pc._net_colours(board)
    parts = [_t(x + 14, y + 28, heading, 18, bold=True)]
    cur = y + 44
    for row in rows:
        top = cur
        colour = colours.get(row["net"], "#444444") if row["net"] else "#444444"
        parts.append(f'<rect class="check" x="{x + 14}" y="{top + 8}" width="18" height="18" fill="#ffffff" '
                     f'stroke="#333333" stroke-width="2"/>')
        draw_icon(parts.append, row, x + 95, top + 17, colour)
        base = top + 22
        for ln in textwrap.wrap(f"{row['count']}×  {row['text']}", 30) or [""]:
            parts.append(_t(x + 160, base, ln, 16, bold=True))
            base += 19
        for ln in (textwrap.wrap(row["refs"], 34) if row["refs"] else []):
            parts.append(_t(x + 160, base, ln, 14))
            base += 19
        for ln in (textwrap.wrap(row["polarity"], 38) if row["polarity"] else []):
            parts.append(_t(x + 160, base, ln, 14, fill="#b71c1c"))
            base += 19
        end = base - 19 + 14
        parts.append(f'<line x1="{x + 14}" y1="{end}" x2="{x + w - 14}" y2="{end}" stroke="#dddddd"/>')
        cur = end
    bottom = cur + 8
    add(f'<rect class="box" x="{x}" y="{y}" width="{w}" height="{bottom - y:.1f}" rx="8" fill="#fffde7" '
        f'stroke="#333333" stroke-width="2"/>')
    for p in parts:
        add(p)
    return bottom


def left_column(add, step, board):
    h = lambda p: pc.hole_name(board, *p)
    add(_t(LEFT_X, 120, step["n"], 110, cls="stepno", bold=True))
    title = textwrap.wrap(step["title"], 28) or [""]
    for i, ln in enumerate(title):
        add(_t(LEFT_X, 165 + 30 * i, ln, 26, bold=True))
    tip0 = 195 + 30 * (len(title) - 1)
    tip = textwrap.wrap(step["tip"], 44)
    for i, ln in enumerate(tip):
        add(_t(LEFT_X, tip0 + 20 * i, ln, 15))
    box_y = tip0 + 20 * len(tip) + 12
    heading = {"top": "Parts for this step", "under": "You need", "plug": "Check each one"}[step["side"]]
    y_end = draw_box(add, board, bs.box_rows(board, step), LEFT_X, box_y, LEFT_W, heading)
    if step["side"] != "under":
        return
    y = y_end + 34
    for ln in textwrap.wrap("Wires this step (both ends, by hole)", 36):
        add(_t(LEFT_X, y, ln, 16, bold=True))
        y += 21
    y += 4
    for net in step["rails"]:
        a, c = bs.rail_line(board, net)
        add(_t(LEFT_X, y, f"{net} rail: {h(a)} → {h(c)}", 15, cls="wline"))
        y += 21
    for ln in bs.wire_lines(board, step):
        add(_t(LEFT_X, y, ln, 15, cls="wline"))
        y += 21


def _page(body, board, page_no, total):
    foot = [_t(LEFT_X, PAGE_H - 24, f"{board.design} {board.title} · page {page_no} of {total}", 13),
            _t(PAGE_W - MARGIN, PAGE_H - 24, " · ".join(pc.CREDIT), 13, "end")]
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{PAGE_W}" height="{PAGE_H}" '
            f'viewBox="0 0 {PAGE_W} {PAGE_H}" font-family="Helvetica, Arial, sans-serif">')
    out = [head, DEFS, f'<rect x="0" y="0" width="{PAGE_W}" height="{PAGE_H}" fill="#ffffff"/>']
    out += body + foot + ["</svg>"]
    return "\n".join(out) + "\n"


def _label_cands(board, items, X, Y, bottom):
    """Label candidates for the given items: a ref for each part, a header or socket name for each socket or header."""
    cands = []
    for i in items:
        it = board.items[i]
        if it["type"] == "part":
            cands.append(pc._ref_cand(it["ref"], i, pc._part_geo(it, X, Y), bottom))
        else:
            pp = [(X(x), Y(y), name, entry, x, y) for x, y, name, entry in pc._pin_list(it)]
            cands.append(pc._ref_cand(pc._header_name(it), i, pc._geo_of(pp), bottom))
    return cands


def _draw_labels(add, cands, decisions, legend, bh, cls, fill, bold):
    """Each label where place_labels put it: as text, or as a numbered tag with a leader. Then the legend line."""
    for cand, dec in zip(cands, decisions):
        if "at" in dec:
            x, y, a = dec["at"]
            add(_t(x, y, cand["text"], cand["size"], a, cls=cls, bold=bold, fill=fill))
        elif "tag" in dec:
            cx, cy = dec["tag"]
            if dec.get("leader"):
                lx, ly = dec["leader"]
                add(_line((lx, ly), (cx, cy), "#444444", 1))
            add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{pc.TAG_R}" fill="#ffffff" stroke="#444444"/>')
            add(_t(cx, cy + 4, dec["n"], 11, "middle", bold=True))
    if legend:
        add(_t(MARGIN, MARGIN + bh * pc.PITCH + 52, "  ".join(f"({n}) {text}" for n, text in legend), 12))


def _items_page(board, step, faded, shown, page_no, total, modules=False):
    """A top-side page: the shown items in full colour with a highlight, the faded items greyed.
    modules: draw the TMC2209 body over each module socket shown (the last page only)."""
    X, Y = mapper(board, False)
    bw, bh = board_size(board)
    inner = []
    board_base(inner.append, board, False)

    bodies = {}  # item index -> its body boxes, for every item drawn on this page
    fade = []
    for i in faded:
        els, boxes = _collect(board, i, X, Y)
        fade += els
        bodies[i] = boxes
    if fade:
        inner.append('<g class="faded" opacity="0.3" filter="url(#grey)">' + "".join(fade) + "</g>")

    current = {}
    for i in shown:
        it = board.items[i]
        els, boxes = _collect(board, i, X, Y)
        if modules and it["type"] == "socket" and len(bs.item_holes(it)) >= 2:
            mod_svg, mod_box = draw_module(it, X, Y)
            els = mod_svg + els
            boxes = boxes + [mod_box]
        current[i] = boxes
        bodies[i] = boxes
        x0 = min(b[0] for b in boxes) - 5
        y0 = min(b[1] for b in boxes) - 5
        x1 = max(b[2] for b in boxes) + 5
        y1 = max(b[3] for b in boxes) + 5
        inner.append(f'<rect class="hl" x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" '
                     f'rx="4" fill="{HL_FILL}" stroke="{HL_STROKE}" stroke-width="2.5"/>')
        inner += els

    bottom = Y(bh - 1) + pc.PITCH / 2 + 30
    cands = _label_cands(board, shown, X, Y, bottom)
    fixed = [(box, i, "body") for i, boxes in bodies.items() for box in boxes]
    for text, x, y, anchor, _, _ in _rulers(board, False):
        fixed.append((pc._box_at(text, 10, anchor, x, y), None, "text"))
    dots = []
    for y in range(bh):
        for x in range(bw):
            px, py = X(x), Y(y)
            owner = next((i for i, boxes in current.items()
                          if any(pc._pt_in(px, py, b) for b in boxes)), None)
            dots.append(((px - 3, py - 3, px + 3, py + 3), owner))
    decisions, legend = pc.place_labels(cands, fixed=fixed, dots=dots, bodies=current)
    _draw_labels(inner.append, cands, decisions, legend, bh, "ref", "#bf360c", True)

    body = []
    left = []
    left_column(left.append, step, board)
    body += left
    body.append(board_group(inner, board, page_scale(board)))
    return _page(body, board, page_no, total)


def top_page(board, steps, k, page_no, total):
    earlier = [i for s in steps[:k] if s["side"] == "top" for i in s["items"]]
    return _items_page(board, steps[k], earlier, steps[k]["items"], page_no, total)


def plug_page(board, step, page_no, total):
    """The last page, from the top side: the two module sockets and the two motor headers highlighted, the rest faded."""
    shown = step["show"]
    faded = [i for i in range(len(board.items)) if i not in shown]
    return _items_page(board, step, faded, shown, page_no, total, modules=True)


def under_page(board, steps, k, page_no, total):
    step = steps[k]
    X, Y = mapper(board, True)
    bw, bh = board_size(board)
    colours = pc._net_colours(board)
    inner = []
    board_base(inner.append, board, True)

    # every part placed in a top-side step: a faint mirrored outline of its body, with its ref
    placed = [i for s in steps if s["side"] == "top" for i in s["items"]]
    outlines = {}
    for i in placed:
        _, boxes = _collect(board, i, X, Y)
        outlines[i] = [b for b in boxes if min(b[2] - b[0], b[3] - b[1]) >= 6]
    for i in placed:
        for b in outlines[i]:
            inner.append(f'<rect class="outline" x="{b[0]:.1f}" y="{b[1]:.1f}" width="{b[2] - b[0]:.1f}" '
                         f'height="{b[3] - b[1]:.1f}" rx="2" fill="none" stroke="{OUTLINE}" stroke-width="1.5" '
                         f'opacity="0.6"/>')

    old = []
    for s in steps[:k]:
        if s["side"] != "under":
            continue
        for net in s["rails"]:
            a, c = bs.rail_line(board, net)
            old.append(_line((X(a[0]), Y(a[1])), (X(c[0]), Y(c[1])), OLD_WIRE, 4, cls="rail-old"))
        for p, q, _ in bs.wire_list(board, s):
            old.append(_line((X(p[0]), Y(p[1])), (X(q[0]), Y(q[1])), OLD_WIRE, 3, cls="wire-old"))
    if old:
        inner.append('<g class="faded" opacity="0.3" filter="url(#grey)">' + "".join(old) + "</g>")

    rails = []
    for net in step["rails"]:
        a, c = bs.rail_line(board, net)
        rails.append(((X(a[0]), Y(a[1])), (X(c[0]), Y(c[1])), colours.get(net, "#888888")))
    wl = [((X(p[0]), Y(p[1])), (X(q[0]), Y(q[1])), net) for p, q, net in bs.wire_list(board, step)]
    segs = [(a, c) for a, c, _ in rails] + [(a, c) for a, c, _ in wl]

    rings = []  # the find-it ring: each new wire's box, padded by 0.6 hole pitch
    for a, c in segs:
        rings.append((min(a[0], c[0]) - RING_PAD, min(a[1], c[1]) - RING_PAD,
                      max(a[0], c[0]) + RING_PAD, max(a[1], c[1]) + RING_PAD))
    for x0, y0, x1, y1 in rings:
        inner.append(f'<rect class="ring" x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" '
                     f'rx="8" fill="none" stroke="{RING}" stroke-width="3"/>')

    for a, c, _ in rails:
        inner.append(_line(a, c, HL_FILL, 12, extra=ROUND))
    for a, c, _ in wl:
        inner.append(_line(a, c, HL_FILL, 11, extra=ROUND))
    for a, c, colour in rails:
        inner.append(_line(a, c, colour, 6, cls="rail-now", extra=ROUND))
    for a, c, net in wl:
        inner.append(_line(a, c, colours.get(net, "#444444"), 5, cls="wire-now", extra=ROUND))
    _entry_dots(board, X, Y, inner.append)

    bottom = Y(bh - 1) + pc.PITCH / 2 + 30
    cands = _label_cands(board, placed, X, Y, bottom)
    fixed = [(box, i, "body") for i, boxes in outlines.items() for box in boxes]
    fixed += [(pc._seg_box(a, c), None, "wire") for a, c in segs]
    fixed += [(box, None, "wire") for box in rings]
    for text, x, y, anchor, _, _ in _rulers(board, True):
        fixed.append((pc._box_at(text, 10, anchor, x, y), None, "text"))
    dots = []
    for y in range(bh):
        for x in range(bw):
            px, py = X(x), Y(y)
            owner = next((i for i, boxes in outlines.items() if any(pc._pt_in(px, py, b) for b in boxes)), None)
            dots.append(((px - 3, py - 3, px + 3, py + 3), owner))
    decisions, legend = pc.place_labels(cands, fixed=fixed, dots=dots, bodies=outlines)
    _draw_labels(inner.append, cands, decisions, legend, bh, "uref", GREY_REF, False)

    body = []
    left = []
    left_column(left.append, step, board)
    body += left
    body.append(board_group(inner, board, page_scale(board)))
    return _page(body, board, page_no, total)


def flip_page(board, steps, page_no, total):
    X, Y = mapper(board, True)
    body = [_t(LEFT_X, 120 + 56 * i, ln, 56, cls="flip", bold=True) for i, ln in enumerate(FLIP_LINES)]
    y0 = 120 + 56 * (len(FLIP_LINES) - 1) + 50
    body += [_t(LEFT_X, y0 + 26 * i, ln, 18) for i, ln in enumerate(textwrap.wrap(FLIP_TEXT, 40))]
    inner = []
    board_base(inner.append, board, True)
    _entry_dots(board, X, Y, inner.append)
    body.append(board_group(inner, board, page_scale(board)))
    return _page(body, board, page_no, total)


def cover_page(board, steps, page_no, total):
    X, Y = mapper(board, False)
    bw, bh = board_size(board)
    inner_w, inner_h = inner_size(board)
    s = min(780 / inner_w, 560 / inner_h)
    st = pc.stock_for(board.w, board.h, board.stock)
    stock = st[0] if st else "no stock board"
    where = ("holes are named like A1: column letter, row number" if board.labels == "a1"
             else "holes are named (column,row), counted from 0 at the top-left of the top side")
    body = [_t(40, 70, f"{board.design}: {board.title}: build booklet", 40, bold=True),
            _t(40, 100, f"{board.w}×{board.h} holes on {stock} · {len(steps)} steps · {where}", 16)]

    inner = []
    board_base(inner.append, board, False)
    colours = pc._net_colours(board)
    for net, (row, x0, x1) in board.rails.items():
        col = pc.RAIL_COLORS.get(net, "#888888")
        if board.rail_axis == "col":
            inner.append(f'<rect x="{X(row) - 6:.1f}" y="{Y(x0) - 8:.1f}" width="12" '
                         f'height="{(x1 - x0) * pc.PITCH + 16}" fill="{col}" fill-opacity="0.35"/>')
        else:
            inner.append(f'<rect x="{X(x0) - 8:.1f}" y="{Y(row) - 6:.1f}" width="{(x1 - x0) * pc.PITCH + 16}" '
                         f'height="12" fill="{col}" fill-opacity="0.35"/>')
    for p, q, net in pc.wires(board):
        inner.append(_line((X(p[0]), Y(p[1])), (X(q[0]), Y(q[1])), colours.get(net, "#444444"), 3,
                           cls="wire-dash", extra=' stroke-dasharray="3 3"'))
    for idx in range(len(board.items)):
        draw_item(inner.append, lambda *a: None, board, idx, X, Y)
    body.append(f'<g transform="translate(40,130) scale({s:.4f})">' + "".join(inner) + "</g>")
    board_bottom = 130 + inner_h * s
    body.append(_t(40, board_bottom + 22, "Finished board, top side. Dashed lines are the wires underneath.", 14))

    body.append(_t(RIGHT_X, 150, "Parts list (tick each one off)", 20, bold=True))
    y = 180
    for row in bs.parts_list(board, steps):
        body.append(f'<rect class="check" x="{RIGHT_X}" y="{y - 12}" width="14" height="14" fill="#ffffff" '
                    f'stroke="#333333" stroke-width="2"/>')
        body.append(_t(RIGHT_X + 24, y, f"{row['count']}×  {row['text']}   {row['refs']}", 14))
        last = y
        y += 22
    y = last + 30
    body.append(_t(RIGHT_X, y, "Tools", 20, bold=True))
    y += 30
    for tool in TOOLS:
        body.append(f'<rect class="check" x="{RIGHT_X}" y="{y - 12}" width="14" height="14" fill="#ffffff" '
                    f'stroke="#333333" stroke-width="2"/>')
        body.append(_t(RIGHT_X + 24, y, tool, 14))
        y += 22

    y = board_bottom + 48
    body.append(_t(40, y, "Build note", 18, bold=True))
    for ln in textwrap.wrap(board.build_note, 95):
        y += 19
        body.append(_t(40, y, ln, 14))
    return _page(body, board, page_no, total)


def step_svg(board, steps, k, page_no, page_total):
    """The page for steps[k]: a top-side step, an underside step, or the last plug-in page."""
    side = steps[k]["side"]
    if side == "top":
        return top_page(board, steps, k, page_no, page_total)
    if side == "plug":
        return plug_page(board, steps[k], page_no, page_total)
    return under_page(board, steps, k, page_no, page_total)


def booklet_svgs(board, steps):
    """Every page of the booklet as SVG text: cover, top-side steps, the FLIP page, underside steps, plug-in page."""
    specs = [("cover", None)]
    specs += [("step", k) for k, s in enumerate(steps) if s["side"] == "top"]
    if any(s["side"] == "under" for s in steps):
        specs.append(("flip", None))
    specs += [("step", k) for k, s in enumerate(steps) if s["side"] == "under"]
    specs += [("step", k) for k, s in enumerate(steps) if s["side"] == "plug"]
    total = len(specs)
    out = []
    for page_no, (kind, k) in enumerate(specs, 1):
        if kind == "cover":
            out.append(cover_page(board, steps, page_no, total))
        elif kind == "flip":
            out.append(flip_page(board, steps, page_no, total))
        else:
            out.append(step_svg(board, steps, k, page_no, total))
    return out
