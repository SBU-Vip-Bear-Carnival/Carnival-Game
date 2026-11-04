#!/usr/bin/env python3
"""Draw the rev E.7 perfboard layouts: one SVG per design (stdlib only).

  python3 gen_perfboards.py ../../perfboard/layouts            every design
  python3 gen_perfboards.py ../../perfboard/layouts --only B6  one design
"""
import argparse
import os
import sys

import perf_common as pc


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render the perfboard layout SVGs.")
    ap.add_argument("outdir", help="folder to write <design>.svg into")
    ap.add_argument("--only", metavar="DESIGN", help="render one design, e.g. B6")
    args = ap.parse_args(argv)

    os.makedirs(args.outdir, exist_ok=True)
    mods = [m for m in pc.load_designs() if not args.only or m.DESIGN == args.only]
    if args.only and not mods:
        print(f"no design {args.only} (have: {', '.join(m.DESIGN for m in pc.load_designs()) or 'none'})")
        return 1
    if not mods:
        print("no perf_bN.py designs found; nothing written")
        return 1
    for m in mods:
        path = os.path.join(args.outdir, f"{m.DESIGN}.svg")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(pc.render_svg(m.BOARDS))
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
