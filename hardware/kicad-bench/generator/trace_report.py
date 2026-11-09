#!/usr/bin/env python3
"""Before/after table of the underside wiring for every board (stdlib only).

  python3 trace_report.py

"before" is the hand-written runs as the booklet built them (one piece per segment);
"after" is what trace_opt routes them to. Exit 1 if the routed board breaks a rule.
"""
import sys

import perf_common as pc
import trace_opt

HEADER = "| board | segments | pieces | length (holes) | max per hole | holes over 2 | crossings |"
RULE = "|---|---|---|---|---|---|---|"
COLUMNS = ("segments", "pieces", "length", "max_conductors", "over_limit", "crossings")


def _boards(mods):
    return [b for m in mods for b in m.BOARDS]


def main(argv=None):
    hand = _boards(pc.load_designs(routed=False))
    routed = _boards(pc.load_designs())
    lines = [HEADER, RULE]
    total_before = {"pieces": 0, "length": 0}
    total_after = {"pieces": 0, "length": 0}
    bad = False
    for spec, board in zip(hand, routed):
        assert spec.id == board.id, (spec.id, board.id)
        a = trace_opt.metrics(spec, split=True)
        b = trace_opt.metrics(board)
        cells = [f"{a[k]} → {b[k]}" for k in COLUMNS]
        lines.append(f"| {board.id} | " + " | ".join(cells) + " |")
        total_before["pieces"] += a["pieces"]
        total_before["length"] += a["length"]
        total_after["pieces"] += b["pieces"]
        total_after["length"] += b["length"]
        if b["max_conductors"] > trace_opt.LIMIT or b["over_limit"] or b["shared_segments"] or b["crossings"]:
            bad = True
    lines.append(
        f"total pieces: {total_before['pieces']} → {total_after['pieces']} | "
        f"total length: {total_before['length']} → {total_after['length']}")
    print("\n".join(lines))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
