"""Optimise a perfboard's underside wiring: fewest, shortest bent wires, never more than two in one hole (stdlib only)."""
import copy
import hashlib
import heapq
from collections import Counter

import perf_common as pc

LIMIT = 2
ORDER = ["r", "l", "d", "u"]
OPP = {"r": "l", "l": "r", "d": "u", "u": "d"}
_CACHE = {}


def _yx(p):
    return (p[1], p[0])


def _step(v, d):
    dx, dy = pc.DIRS[d]
    return (v[0] + dx, v[1] + dy)


def _dir(a, b):
    for d in ORDER:
        if _step(a, d) == b:
            return d
    raise ValueError(f"{a} and {b} are not neighbours")


def hole_seq(path):
    """Every hole a run passes over, in order, with repeats of the same hole in a row dropped."""
    out = []
    for p in pc._run_holes(path):
        p = tuple(p)
        if not out or out[-1] != p:
            out.append(p)
    return out


def corners(seq):
    """The ends and bends of a hole sequence: the points a bent wire is cut and laid at."""
    seq = [tuple(p) for p in seq]
    if len(seq) == 1:
        return [seq[0]]
    out = [seq[0]]
    for i in range(1, len(seq) - 1):
        a, b, c = seq[i - 1], seq[i], seq[i + 1]
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            out.append(b)
    out.append(seq[-1])
    return out


def edges_of(seq):
    """The grid segments of a hole sequence, each as frozenset((a, b))."""
    return [frozenset((a, b)) for a, b in zip(seq, seq[1:])]


def rail_holes(board):
    """{(x, y): net} for every hole on a bus rail."""
    out = {}
    for net in sorted(board.rails):
        row, a, c = board.rails[net]
        for k in range(a, c + 1):
            out[pc._rail_hole(board, row, k)] = net
    return out


def rail_edges(board):
    """{frozenset((a, b)): net} for every segment along a bus rail."""
    out = {}
    for net in sorted(board.rails):
        row, a, c = board.rails[net]
        for k in range(a, c):
            out[frozenset((pc._rail_hole(board, row, k), pc._rail_hole(board, row, k + 1)))] = net
    return out


def conductors(board, runs=None):
    """{hole: count} of conductors in each hole: wire ends, wires passing across, and each rail hole once.

    A part leg is not counted; a pad is not counted either, since the wire only touches it.
    """
    c = Counter()
    for r in (board.runs if runs is None else runs):
        s = hole_seq(r["path"])
        c[s[0]] += 1
        if len(s) > 1:
            c[s[-1]] += 1
        for p in s[1:-1]:
            c[p] += 1
    for p in rail_holes(board):
        c[p] += 1
    return c


def _length(runs):
    return sum(len(hole_seq(r["path"])) - 1 for r in runs)


def metrics(board, t=None, split=False):
    """Numbers for one board's underside wiring. split=True measures it as the booklet built it: one piece per segment."""
    if split:
        runs = [{"net": n, "path": [a, b]} for a, b, n in pc.wires(board, t)]
    else:
        runs = board.runs
    c = conductors(board, runs)
    cover = {}
    edges = []
    for r in runs:
        s = hole_seq(r["path"])
        for p in s:
            cover.setdefault(p, set()).add(r["net"])
        edges += edges_of(s)
    edges += list(rail_edges(board))
    return {
        "segments": len(pc.wires(board, t)),
        "pieces": len(runs),
        "length": _length(runs),
        "max_conductors": max(c.values(), default=0),
        "over_limit": sum(1 for v in c.values() if v > LIMIT),
        "crossings": sum(1 for nets in cover.values() if len(nets) >= 2),
        "shared_segments": sum(v - 1 for v in Counter(edges).values() if v > 1),
    }


def partition(board, t=None):
    """Which pins the copper joins: one frozenset of owners per piece of copper."""
    return frozenset(frozenset(e["owner"] for e in piece)
                     for pieces in pc._board_pieces(board, t or pc.DEFAULT).values() for piece in pieces)


def trace_rule_errors(board, t=None):
    """The rules a routed underside must keep, on its own: no diagonal, no duplicate copper, no stacking."""
    errs = []
    bid = board.id
    grid = {(e["x"], e["y"]): e for e in pc._entries(board, t)}
    cover = {}
    seg = []
    for r in board.runs:
        net = r["net"]
        path = r["path"]
        for a, b in zip(path, path[1:]):
            if a != b and a[0] != b[0] and a[1] != b[1]:
                errs.append(f"{bid}: {net} piece has a diagonal leg {a}–{b}")
        s = hole_seq(path)
        for p in sorted(set(s), key=_yx):
            if s.count(p) > 1:
                errs.append(f"{bid}: {net} piece visits {p} twice")
        for p in sorted(set(s), key=_yx):
            if not (0 <= p[0] < board.w and 0 <= p[1] < board.h):
                errs.append(f"{bid}: {net} piece leaves the board at {p}")
        for p in s:
            cover.setdefault(p, set()).add(net)
        seg += edges_of(s)
    seg += list(rail_edges(board))
    counts = Counter(seg)
    for e in sorted(counts, key=lambda e: tuple(sorted((_yx(p) for p in e)))):
        if counts[e] > 1:
            a, b = sorted(e, key=_yx)
            errs.append(f"{bid}: two wires on the segment {a}–{b}")
    cond = conductors(board)
    for p in sorted(cond, key=_yx):
        if cond[p] > LIMIT:
            errs.append(f"{bid}: {cond[p]} conductors in hole {p} (limit {LIMIT})")
    for p in sorted(cover, key=_yx):
        nets = sorted(cover[p])
        if len(nets) > 1:
            errs.append(f"{bid}: wires of {' and '.join(nets)} share the hole {p}")
        for net in nets:
            h = pc._holder(board, p, grid)
            if h is not None and h[0] != net:
                errs.append(f"{bid}: {net} wire on {p}, which holds {h[1]}")
    return errs


def trace_errors(board, spec=None, t=None):
    """check_board's rules plus the trace rules; with spec, also that the routing joins the same pins."""
    errs = pc.check_board(board, t) + trace_rule_errors(board, t)
    if spec is not None and partition(board, t) != partition(spec, t):
        errs.append(f"{board.id}: routing changed which pins are joined")
    return errs


def single_path(terminals, allowed, blocked, w, h):
    """The shortest path through `allowed` that touches every terminal, or None.

    Cost: 1000 per step, plus 1 per bend, so straight runs win. blocked holds frozenset edges never to walk.
    """
    terms = set(terminals)
    best = None
    for s in sorted(terminals, key=_yx):
        path = [s]
        todo = terms - {s}
        ok = True
        while todo:
            leg = _leg(path, todo, allowed, blocked, w, h)
            if leg is None:
                ok = False
                break
            path += leg
            todo.discard(leg[-1])
        if ok and (best is None or len(path) < len(best)):
            best = path
    return best


def _leg(path, todo, allowed, blocked, w, h):
    """Dijkstra from the end of path to the nearest terminal still in todo; the holes after the start, or None."""
    start = path[-1]
    taken = set(path)
    best = {(start[0], start[1], -1): 0}
    prev = {}
    heap = [(0, start[1], start[0], -1)]
    while heap:
        cost, y, x, di = heapq.heappop(heap)
        if best.get((x, y, di)) != cost:
            continue
        if (x, y) in todo:
            leg = []
            st = (x, y, di)
            while st in prev:
                leg.append((st[0], st[1]))
                st = prev[st]
            leg.reverse()
            return leg
        for k, d in enumerate(ORDER):
            dx, dy = pc.DIRS[d]
            nx, ny = x + dx, y + dy
            if not (0 <= nx < w and 0 <= ny < h):
                continue
            n = (nx, ny)
            if n not in allowed or n in taken:
                continue
            if frozenset(((x, y), n)) in blocked:
                continue
            ncost = cost + 1000 + (1 if di != -1 and k != di else 0)
            st = (nx, ny, k)
            if st not in best or ncost < best[st]:
                best[st] = ncost
                prev[st] = (x, y, di)
                heapq.heappush(heap, (ncost, ny, nx, k))
    return None


def _find(parent, a):
    parent.setdefault(a, a)
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a


def _run_key(r):
    return (r["net"], min(_yx(p) for p in hole_seq(r["path"])), [_yx(p) for p in r["path"]])


def _with(board, runs):
    b = copy.copy(board)
    b.runs = [{"net": r["net"], "path": list(r["path"])} for r in runs]
    return b


def merge(board, t=None):
    """Stage A: the same copper as fewest pieces. A spanning forest per net, then one piece per walk."""
    rail_e = rail_edges(board)
    out = []
    for net in sorted({r["net"] for r in board.runs}):
        E = []
        seen = set()
        for r in board.runs:
            if r["net"] != net:
                continue
            for e in edges_of(hole_seq(r["path"])):
                if e not in rail_e and e not in seen:
                    seen.add(e)
                    E.append(e)
        parent = {}
        if net in board.rails:
            row, a0, c0 = board.rails[net]
            for k in range(a0, c0):
                ra = _find(parent, pc._rail_hole(board, row, k))
                rb = _find(parent, pc._rail_hole(board, row, k + 1))
                if ra != rb:
                    parent[ra] = rb
        keep = []
        for e in sorted(E, key=lambda e: tuple(sorted((_yx(p) for p in e)))):
            a, b = sorted(e, key=_yx)
            ra, rb = _find(parent, a), _find(parent, b)
            if ra != rb:
                parent[ra] = rb
                keep.append((a, b))
        D = {}
        for a, b in keep:
            d = _dir(a, b)
            D.setdefault(a, set()).add(d)
            D.setdefault(b, set()).add(OPP[d])
        pair = {}
        for v in sorted(D, key=_yx):
            dset = D[v]
            p = {}
            for x, y in (("r", "l"), ("d", "u")):
                if x in dset and y in dset:
                    p[x] = y
                    p[y] = x
            rest = [d for d in ORDER if d in dset and d not in p]
            if len(rest) == 2:
                p[rest[0]] = rest[1]
                p[rest[1]] = rest[0]
            pair[v] = p
        ends = [(v, d) for v in sorted(D, key=_yx) for d in ORDER if d in D[v] and d not in pair[v]]
        used = set()
        for v, d in ends:
            if frozenset((v, _step(v, d))) in used:
                continue
            seq = [v]
            cur, dd = v, d
            while True:
                nxt = _step(cur, dd)
                used.add(frozenset((cur, nxt)))
                seq.append(nxt)
                nd = pair[nxt].get(OPP[dd])
                if nd is None:
                    break
                cur, dd = nxt, nd
            out.append({"net": net, "path": corners(seq)})
        if any(frozenset(e) not in used for e in keep):
            raise ValueError(f"{board.id}: {net} has a loop after the spanning forest")
    return sorted(out, key=_run_key)


def _rank(net):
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


def _groups(runs):
    """Index lists of runs joined by a shared hole and the same net (union-find over run indices)."""
    parent = {}
    sets = [set(hole_seq(r["path"])) for r in runs]
    for i in range(len(runs)):
        for j in range(i + 1, len(runs)):
            if runs[i]["net"] == runs[j]["net"] and sets[i] & sets[j]:
                ra, rb = _find(parent, i), _find(parent, j)
                if ra != rb:
                    parent[ra] = rb
    byroot = {}
    for i in range(len(runs)):
        byroot.setdefault(_find(parent, i), []).append(i)
    return list(byroot.values())


def _gkey(runs, g):
    return tuple(sorted(repr(_run_key(runs[i])) for i in g))


def improve(board, runs, budget, t=None):
    """Stage B: reroute each multi-run group of one net as a single path through its own pads and free holes."""
    base = partition(board, t)
    occ = pc.holes(board, t)
    rh = rail_holes(board)
    blocked = set(rail_edges(board))
    runs = list(runs)

    def gsort(g):
        net = runs[g[0]]["net"]
        return (_rank(net), net, min(_yx(p) for i in g for p in hole_seq(runs[i]["path"])))

    order = [_gkey(runs, g) for g in sorted((g for g in _groups(runs) if len(g) >= 2), key=gsort)]
    for key in order:
        match = [g for g in _groups(runs) if len(g) >= 2 and _gkey(runs, g) == key]
        if not match:
            continue
        g = match[0]
        inside = set(g)
        N = runs[g[0]]["net"]
        out_holes = set()
        for i, r in enumerate(runs):
            if i not in inside:
                out_holes |= set(hole_seq(r["path"]))
        held = set()
        for i in g:
            held |= set(hole_seq(runs[i]["path"]))
        T = sorted((h for h in held if (h in occ and occ[h][1] == N) or rh.get(h) == N), key=_yx)
        if len(T) < 2:
            continue
        allowed = set(T)
        for y in range(board.h):
            for x in range(board.w):
                h = (x, y)
                if h not in occ and h not in rh and h not in out_holes:
                    allowed.add(h)
        p = single_path(T, allowed, blocked, board.w, board.h)
        if p is None:
            continue
        cand = [r for i, r in enumerate(runs) if i not in inside] + [{"net": N, "path": corners(p)}]
        cand.sort(key=_run_key)
        if _length(cand) > budget:
            continue
        cb = _with(board, cand)
        if trace_rule_errors(cb, t) or partition(cb, t) != base:
            continue
        runs = cand
    return runs


def route(board, t=None):
    """The routed underside for one board: Stage A, then Stage B within Stage A's length. Raises if a rule breaks."""
    m = merge(board, t)
    out = improve(board, m, metrics(_with(board, m), t)["length"], t)
    errs = trace_errors(_with(board, out), spec=board, t=t)
    if errs:
        raise ValueError(f"{board.id}: routing broke a rule: {errs[0]}")
    return out


def route_cached(board, t=None):
    """route(), memoised per process on the board's content; returns a fresh copy each call."""
    key = hashlib.sha256(repr((
        board.id, board.w, board.h, board.rail_axis, sorted(board.rails.items()),
        [(r["net"], r["path"]) for r in board.runs], sorted(pc.holes(board, t).items()), t is None,
    )).encode()).hexdigest()
    if key not in _CACHE:
        _CACHE[key] = route(board, t)
    return [{"net": r["net"], "path": list(r["path"])} for r in _CACHE[key]]
