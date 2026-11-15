"""LEGO-style build steps for one perfboard: which parts, wires and rails go in each step (stdlib only)."""
import math
import re

import perf_common as pc
import trace_opt

PART_CAP = 6   # most items in one top-side step
WIRE_CAP = 6   # most wire pieces in one underside step (a rail counts 1; one longer run stays whole)
GROUPS = ["Sockets and headers", "Wire links", "Resistors", "Diodes", "Capacitors", "LEDs"]   # soldering order
TIPS = {
    "Sockets and headers": "Push it in from the top side. Solder ONE pin, check it sits flat and straight, then solder the rest.",
    "Wire links": "A bare wire on the TOP side, hole to hole: bend a piece of solid wire into a U as long as the box, push both ends through, solder from below, clip.",
    "Resistors": "Bend the legs, push them through, solder from below, then clip the legs.",
    "Diodes": "Check the band (stripe) end against the box before you solder. Then solder and clip.",
    "Capacitors": "Check any + leg against the box before you solder; small caps go either way. Solder and clip.",
    "LEDs": "Check the long leg against the box before you solder. Push them down to the board, solder, clip.",
    "Wires": "Each piece is one wire. Cut it to length, bend it along the drawn path, lay it flat on the underside "
             "and solder it at every dot listed. The orange ring shows where. Never put a third wire in a hole. Any "
             "wire colour works; the colours just tell the connections apart. Use thick wire where the build note says.",
    "Plug in and check": "Nothing gets soldered on this page. Push the parts in, then do the checks.",
}


def item_holes(it):
    """The holes one board item occupies, in pin order."""
    if it["type"] == "part":
        return [(x, y) for _, x, y in it["pins"]]
    if it["type"] == "socket":
        return [(x, y) for x, y, _ in it["cells"]]
    return list(it["pos"])


def group_of(it):
    """The soldering group of one item: sockets and headers, resistors, diodes, capacitors or LEDs."""
    if it["type"] in ("socket", "header"):
        return "Sockets and headers"
    kind = it.get("kind")
    if it["type"] == "part":
        if kind == "JP":
            return "Wire links"
        if kind in ("R", "POT"):
            return "Resistors"
        if kind == "D":
            return "Diodes"
        if kind in ("C", "CP"):
            return "Capacitors"
        if kind == "LED":
            return "LEDs"
    raise ValueError(f"no build group for {it.get('type')} {kind}")


def run_count(run):
    """Each run is one piece since Unit 11: one bent wire, laid flat and soldered at every dot it crosses."""
    return 1


def show_items(board):
    """The items the last page highlights: each module socket (two or more holes) and each motor header."""
    out = []
    for i, it in enumerate(board.items):
        if it["type"] == "socket" and len(item_holes(it)) >= 2:
            out.append(i)
        elif it["type"] == "header" and re.fullmatch(r"M\d", it.get("part") or ""):
            out.append(i)
    return out


def net_rank(net):
    """Order of the nets in the underside steps: ground first, then the supplies, then the rest."""
    if net == "GND":
        return 0
    if net == "+12V":
        return 1
    if net.startswith("VM"):
        return 2
    if net == "+5V":
        return 3
    if net == "+3V3":
        return 4
    return 5


def rail_line(board, net):
    """The two end holes of a net's bare rail wire."""
    row, a, c = board.rails[net]
    return pc._rail_hole(board, row, a), pc._rail_hole(board, row, c)


def _units(board, net):
    """A net's wire units in build order: its bare rail first (1 wire), then its runs by position."""
    units = []
    if net in board.rails:
        units.append(("rail", net, 1))
    runs = [i for i, r in enumerate(board.runs) if r["net"] == net]
    for i in sorted(runs, key=lambda i: (*_run_min(board.runs[i]), i)):
        units.append(("run", i, run_count(board.runs[i])))
    return units


def _run_min(run):
    holes = pc._run_holes(run["path"])
    return min(x for x, _ in holes), min(y for _, y in holes)


def make_steps(board):
    """Every step in build order: top-side groups first, then the underside wires one net at a time.

    Each item, underside run and rail of the board lands in exactly one step.
    """
    groups = {g: [] for g in GROUPS}
    for i, it in enumerate(board.items):
        groups[group_of(it)].append(i)

    steps = []

    def add(side, title, group, items=(), runs=(), rails=(), nets=(), show=()):
        nets = list(nets)
        steps.append({"n": len(steps) + 1, "side": side, "title": title, "group": group, "items": list(items),
                      "runs": list(runs), "rails": list(rails), "nets": nets,
                      "net": nets[0] if len(nets) == 1 else None, "show": list(show),
                      "tip": TIPS["Wires" if side == "under" else group]})

    for group in GROUPS:
        idx = sorted(groups[group], key=lambda i: (min(x for x, _ in item_holes(board.items[i])),
                                                   min(y for _, y in item_holes(board.items[i])), i))
        if not idx:
            continue
        k = math.ceil(len(idx) / PART_CAP)
        base, extra = divmod(len(idx), k)
        pos = 0
        for j in range(k):
            size = base + (1 if j < extra else 0)
            title = group if k == 1 else f"{group} ({j + 1} of {k})"
            add("top", title, group, items=idx[pos:pos + size])
            pos += size

    nets = {r["net"] for r in board.runs} | set(board.rails)

    def net_minx(net):
        xs = [min(x for x, _ in pc._run_holes(r["path"])) for r in board.runs if r["net"] == net]
        if net in board.rails:
            xs.append(rail_line(board, net)[0][0])
        return min(xs)

    def emit(parts):
        """One underside step for whole nets: [(net, units)], every unit of every net in it."""
        units = [u for _, us in parts for u in us]
        nets_here = [n for n, _ in parts]
        add("under", f"Wires: {', '.join(nets_here)}", "Wires",
            runs=[i for kind, i, _ in units if kind == "run"],
            rails=[u[1] for u in units if u[0] == "rail"], nets=nets_here)

    pending = []   # small nets (2 wires or fewer) waiting to be packed into one step
    for net in sorted(nets, key=lambda n: (net_rank(n), net_minx(n), n)):
        units = _units(board, net)
        total = sum(count for _, _, count in units)
        if total <= 2:
            waiting = sum(count for _, us in pending for _, _, count in us)
            if pending and waiting + total > WIRE_CAP:
                emit(pending)
                pending = []
            pending.append((net, units))
            continue
        if pending:
            emit(pending)
            pending = []

        chunks, cur, used = [], [], 0
        for unit in units:
            if cur and used + unit[2] > WIRE_CAP:
                chunks.append(cur)
                cur, used = [], 0
            cur.append(unit)
            used += unit[2]
        if cur:
            chunks.append(cur)

        k = len(chunks)
        for j, chunk in enumerate(chunks):
            title = f"Wires: {net}" if k == 1 else f"Wires: {net} ({j + 1} of {k})"
            add("under", title, "Wires",
                runs=[i for kind, i, _ in chunk if kind == "run"],
                rails=[net] if any(kind == "rail" for kind, _, _ in chunk) else [],
                nets=[net])
    if pending:
        emit(pending)

    show = show_items(board)
    if show:
        add("plug", "Plug in and check", "Plug in and check", show=show)
    return steps


def wire_list(board, step):
    """The wire pieces of an underside step as [((x1, y1), (x2, y2), net)]."""
    out = []
    for i in step["runs"]:
        run = board.runs[i]
        for a, b in zip(run["path"], run["path"][1:]):
            if a != b:
                out.append((a, b, run["net"]))
    return out


def strip_cells(it):
    """A socket's holes grouped into its strips: one list of (x, y) per strip, each in board order.
    A header is one strip."""
    holes = item_holes(it)
    if it["type"] == "header":
        return [holes]
    xs = {x for x, _ in holes}
    ys = {y for _, y in holes}
    if len(xs) == 1 or len(ys) == 1:
        return [sorted(holes, key=lambda p: (p[1], p[0]))]
    key = (lambda p: p[0]) if len(xs) <= len(ys) else (lambda p: p[1])
    groups = {}
    for p in holes:
        groups.setdefault(key(p), []).append(p)
    return [sorted(groups[k], key=lambda p: (p[1], p[0])) for k in sorted(groups)]


def strips(it):
    """How many holes long each strip of a socket is, along its own line; a header is one strip."""
    if it["type"] == "header":
        return [it["n"]]
    out = []
    for g in strip_cells(it):
        xr = max(x for x, _ in g) - min(x for x, _ in g)
        yr = max(y for _, y in g) - min(y for _, y in g)
        out.append(max(xr, yr) + 1)
    return out


def _ends(board):
    """What sits in each hole a wire can reach: the part leg, or the socket or header pin on it."""
    out = {}
    for e in pc._entries(board):
        owner = e["owner"]
        if e["kind"] in ("part", "pin"):
            what = f"{e['ref']} pin {owner.split('.')[1]}"
        elif e["kind"] == "hdr":
            what = f"{e['ref'].split(':')[-1]} pin {int(owner.split(':')[-1]) + 1}"
        else:
            continue
        out[(e["x"], e["y"])] = what
    return out


def solder_holes(board, i):
    """The dots one piece is soldered at, in order along it: both ends, every bend, every hole holding a pad of
    its net, every hole of its net's rail it touches, and every hole where another piece of its net meets it."""
    run = board.runs[i]
    net = run["net"]
    seq = trace_opt.hole_seq(run["path"])
    occ = pc.holes(board)
    rh = trace_opt.rail_holes(board)
    bends = {tuple(q) for q in run["path"]}
    others = {h for j, r in enumerate(board.runs) if j != i and r["net"] == net for h in trace_opt.hole_seq(r["path"])}
    out = []
    for j, p in enumerate(seq):
        keep = j in (0, len(seq) - 1) or p in bends or occ.get(p, (None, None))[1] == net \
            or rh.get(p) == net or p in others
        if keep and p not in out:
            out.append(p)
    return out


def wire_lines(board, step):
    """One line per wire piece of an underside step: its net, its kind, then every dot to solder it at."""
    ends = _ends(board)

    def end(p):
        what = ends.get(p)
        return f"{pc.hole_name(board, *p)} {what}" if what else pc.hole_name(board, *p)

    out = []
    for i in step["runs"]:
        run = board.runs[i]
        word = "1 straight wire" if len(run["path"]) == 2 else "1 bent wire"
        out.append(f"{run['net']}: {word}, solder at {', '.join(end(p) for p in solder_holes(board, i))}")
    return out


def polarity(board, idx):
    """The one line that says which way round a part goes, in hole names."""
    it = board.items[idx]

    def h(p):
        return pc.hole_name(board, *p)

    if it["type"] == "part":
        ref = it["ref"]
        pins = [(x, y) for _, x, y in it["pins"]]
        p1, p2 = pins[0], pins[-1]
        kind = it["kind"]
        if kind == "JP":
            return None
        if kind == "D":
            return f"{ref}: band (stripe) end in {h(p1)}, other end in {h(p2)}."
        if kind == "LED":
            return f"{ref}: long leg (+) in {h(p2)}, short leg / flat side in {h(p1)}."
        if kind == "CP":
            return f"{ref}: + leg (long leg) in {h(p1)}, stripe (−) side in {h(p2)}."
        if kind == "POT":
            a, b, c = pins
            return f"{ref}: legs in {h(a)}, {h(b)}, {h(c)}; middle leg in {h(b)}."
        return f"{ref}: legs in {h(p1)} and {h(p2)}, either way round."
    first = pc._pin_list(it)[0][:2]
    return f"{pc._header_name(it)}: pin 1 (yellow pad) in {h(first)}."


def _row(kind, count, text, refs, polar, items, value, hkind, pins, net):
    return {"kind": kind, "count": count, "text": text, "refs": refs, "polarity": polar, "items": items,
            "value": value, "hkind": hkind, "pins": pins, "net": net}


def _note_sentences(note):
    return [s.strip() for s in re.split(r"(?<=\.)\s+", note or "") if s.strip()]


CHECK_WORDS = ("Press", "Push", "Plug", "Check", "Insert", "Seat", "Connect")   # a build-note line that tells you to do one


def _is_check(sent):
    """A build-note sentence that starts with one of CHECK_WORDS: a press, plug or check line."""
    return sent.split(" ", 1)[0].rstrip(",:;") in CHECK_WORDS


def _lower_first(s):
    """'Motor M1' -> 'motor M1'; an acronym such as 'LCD' stays as it is."""
    return s[:1].lower() + s[1:] if s[1:2].islower() else s


def module_label(board, it):
    """The name on a module's rectangle: the socket's own title, else the module name the build note gives
    ("Press each X into its sockets"), else the ref."""
    ref, title = it.get("ref") or "", it.get("title") or ""
    if title and title != ref:
        return title
    for sent in _note_sentences(board.build_note):
        m = re.match(r"Press each (.+?) into ", sent)
        if m and _is_check(sent):
            return m.group(1)
    return ref


def plug_rows(board):
    """The plug-in page's checks, from the board alone: the build note's press lines for its modules, one line
    for the other pluggable items (motors, and modules the note does not press in), then the note's other
    press, plug and check lines. Each line takes the note sentence after it as its stop or glow line."""
    sents = _note_sentences(board.build_note)
    show = [board.items[i] for i in show_items(board)]
    mods = [it for it in show if it["type"] == "socket"]
    heads = [it for it in show if it["type"] == "header"]

    def after(sent):
        i = sents.index(sent)
        nxt = sents[i + 1] if i + 1 < len(sents) else ""
        return "" if not nxt or _is_check(nxt) else nxt

    presses = [s for s in sents if _is_check(s) and s.startswith("Press")] if mods else []
    rows = [_row("check", 1, s, "", after(s), [], "", None, None, None) for s in presses]
    per = ([] if presses else mods) + heads
    if per:
        segs = []
        for it in per:
            ref = it["part"] if it["type"] == "header" else it["ref"]
            segs.append(f"{_lower_first(it['title'] or ref)} into {ref}")
        plug = next((s for s in sents if re.search(r"\bplug\b", s, re.I) and not _is_check(s)), "")
        rows.append(_row("check", 1, "Plug " + " and ".join(segs) + ".", plug, "", [], "", None, None, None))
    rows += [_row("check", 1, s, "", after(s), [], "", None, None, None)
             for s in sents if _is_check(s) and s not in presses]
    return rows


def box_rows(board, step):
    """The parts-box rows for one step: parts grouped by kind, value and range, one row per socket or header."""
    if step["side"] == "plug":
        return plug_rows(board)
    slots = {}
    for i in step.get("items", []):
        it = board.items[i]
        key = ("part", it["kind"], it["value"], it["rng"]) if it["type"] == "part" else ("item", i)
        slots.setdefault(key, []).append(i)

    rows = []
    for key, members in slots.items():
        if key[0] == "part":
            first = board.items[members[0]]
            kind, value, rng = first["kind"], first["value"], first["rng"]
            if kind == "R":
                text = f"{value} resistor" + (f" (any {rng})" if rng else "")
            elif kind == "C":
                text = f"{value} capacitor"
            elif kind == "CP":
                text = f"{value} electrolytic capacitor"
            elif kind == "D":
                text = f"{value} diode"
            elif kind == "LED":
                text = f"{value} LED"
            elif kind == "JP":
                text = "bare wire link (top side)"
            else:
                text = f"{value} trimmer pot"
            refs = ", ".join(board.items[m]["ref"] for m in members)
            polar = " ".join(p for p in (polarity(board, m) for m in members) if p)
            rows.append(_row(kind, len(members), text, refs, polar, members, value, None, None, None))
            continue

        i = members[0]
        it = board.items[i]
        polar = polarity(board, i) or ""
        if it["type"] == "socket":
            s = strips(it)
            if len(set(s)) == 1:
                count, text = len(s), f"female header 1×{s[0]}"
            else:
                count, text = 1, "female headers " + " + ".join(f"1×{n}" for n in s)
            rows.append(_row("socket", count, text, pc._header_name(it), polar, [i], "", "F", max(s), None))
        else:
            n, hk = it["n"], it["kind"]
            if hk == "F":
                text = f"female header 1×{n}"
            elif hk == "M":
                text = f"male header 1×{n}"
            else:
                (x0, y0), (x1, y1) = it["pos"][:2]
                text = f"{n}-pin screw terminal ({'0.2 in / 5.08' if abs(x1 - x0) + abs(y1 - y0) == 2 else '0.1 in / 2.54'} mm)"
            rows.append(_row("header", 1, text, pc._header_name(it), polar, [i], "", hk, n, None))

    for net in step.get("rails", []):
        row, a, c = board.rails[net]
        where = f"column {row}, rows {a}–{c}" if board.rail_axis == "col" else f"row {row}, columns {a}–{c}"
        rows.append(_row("rail", 1, f"bare wire for the {net} rail", where,
                         "Skip this if the rails team already soldered it.", [], "", None, None, net))
    if step.get("runs"):
        rows.append(_row("wire", len(step["runs"]), f"wire pieces, {', '.join(step['nets'])}", "", "", [], "", None,
                         None, step["net"]))
    return rows


def parts_list(board, steps):
    """The whole board's parts box: every top-side row, then the wire count."""
    top = [i for s in steps if s["side"] == "top" for i in s["items"]]
    rows = box_rows(board, {"side": "top", "items": top})
    total = len(board.runs) + len(board.rails)
    rows.append(_row("wire", total, "pieces of hookup wire (each rail counts as one)", "", "", [], "", None, None, None))
    return rows
