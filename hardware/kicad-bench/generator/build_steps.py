"""LEGO-style build steps for one perfboard: which parts, wires and rails go in each step (stdlib only)."""
import math

import perf_common as pc

PART_CAP = 6   # most items in one top-side step
WIRE_CAP = 6   # most wire pieces in one underside step (a rail counts 1; one longer run stays whole)
GROUPS = ["Sockets and headers", "Resistors", "Diodes", "Capacitors", "LEDs"]   # soldering order
TIPS = {
    "Sockets and headers": "Push it in from the top side. Solder ONE pin, check it sits flat and straight, then solder the rest.",
    "Resistors": "Bend the legs, push them through, solder from below, then clip the legs.",
    "Diodes": "Check the band (stripe) end against the box before you solder. Then solder and clip.",
    "Capacitors": "Check any + leg against the box before you solder; small caps go either way. Solder and clip.",
    "LEDs": "Check the long leg against the box before you solder. Push them down to the board, solder, clip.",
    "Wires": "One net per step. Cut each piece to length, strip the ends, solder hole to hole on the underside. "
             "Any wire colour works: the colours only tell the nets apart. Use thick wire where the build note says.",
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
    """How many wire pieces a run gives: the same pieces pc.wires emits."""
    return sum(1 for a, b in zip(run["path"], run["path"][1:]) if a != b)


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

    def add(side, title, group, items=(), runs=(), rails=(), net=None):
        steps.append({"n": len(steps) + 1, "side": side, "title": title, "group": group, "items": list(items),
                      "runs": list(runs), "rails": list(rails), "net": net,
                      "tip": TIPS[group if side == "top" else "Wires"]})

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

    for net in sorted(nets, key=lambda n: (net_rank(n), net_minx(n), n)):
        units = []
        if net in board.rails:
            units.append(("rail", net, 1))
        runs = [i for i, r in enumerate(board.runs) if r["net"] == net]
        for i in sorted(runs, key=lambda i: (*_run_min(board.runs[i]), i)):
            units.append(("run", i, run_count(board.runs[i])))

        chunks, cur, total = [], [], 0
        for unit in units:
            if cur and total + unit[2] > WIRE_CAP:
                chunks.append(cur)
                cur, total = [], 0
            cur.append(unit)
            total += unit[2]
        if cur:
            chunks.append(cur)

        k = len(chunks)
        for j, chunk in enumerate(chunks):
            title = f"Wires: {net}" if k == 1 else f"Wires: {net} ({j + 1} of {k})"
            add("under", title, "Wires",
                runs=[i for kind, i, _ in chunk if kind == "run"],
                rails=[net] if any(kind == "rail" for kind, _, _ in chunk) else [],
                net=net)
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


def strips(it):
    """How many holes long each strip of a socket is, along its own line; a header is one strip."""
    if it["type"] == "header":
        return [it["n"]]
    holes = item_holes(it)
    xs = {x for x, _ in holes}
    ys = {y for _, y in holes}
    if len(xs) == 1 or len(ys) == 1:
        if len(xs) == 1:
            return [max(ys) - min(ys) + 1]
        return [max(xs) - min(xs) + 1]
    if len(xs) <= len(ys):
        groups = {}
        for x, y in holes:
            groups.setdefault(x, []).append(y)
        return [max(v) - min(v) + 1 for _, v in sorted(groups.items())]
    groups = {}
    for x, y in holes:
        groups.setdefault(y, []).append(x)
    return [max(v) - min(v) + 1 for _, v in sorted(groups.items())]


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


def box_rows(board, step):
    """The parts-box rows for one step: parts grouped by kind, value and range, one row per socket or header."""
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
            else:
                text = f"{value} trimmer pot"
            refs = ", ".join(board.items[m]["ref"] for m in members)
            polar = " ".join(polarity(board, m) for m in members)
            rows.append(_row(kind, len(members), text, refs, polar, members, value, None, None, None))
            continue

        i = members[0]
        it = board.items[i]
        polar = polarity(board, i)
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
                text = f"{n}-pin screw terminal (0.2 in / 5.08 mm)"
            rows.append(_row("header", 1, text, pc._header_name(it), polar, [i], "", hk, n, None))

    for net in step.get("rails", []):
        row, a, c = board.rails[net]
        where = f"column {row}, rows {a}–{c}" if board.rail_axis == "col" else f"row {row}, columns {a}–{c}"
        rows.append(_row("rail", 1, f"bare wire for the {net} rail", where,
                         "Skip this if the rails team already soldered it.", [], "", None, None, net))
    if step.get("runs"):
        wl = wire_list(board, step)
        if wl:
            rows.append(_row("wire", len(wl), f"wire pieces, {step['net']}", "", "", [], "", None, None, step["net"]))
    return rows


def parts_list(board, steps):
    """The whole board's parts box: every top-side row, then the wire count."""
    top = [i for s in steps if s["side"] == "top" for i in s["items"]]
    rows = box_rows(board, {"side": "top", "items": top})
    total = len(pc.wires(board)) + len(board.rails)
    rows.append(_row("wire", total, "pieces of hookup wire (each rail counts as one)", "", "", [], "", None, None, None))
    return rows
