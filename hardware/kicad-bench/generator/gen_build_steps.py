#!/usr/bin/env python3
"""Write the LEGO-style build-step booklet for each perfboard: one PDF and one PNG per page (stdlib only).

  python3 gen_build_steps.py "$HOME/Downloads/Carnival build steps B3" --only B3   one design
  python3 gen_build_steps.py "$HOME/Downloads/Carnival build steps"                every design

The pages come from build_pages.booklet_svgs, which is imported only inside main(), so this
module imports cleanly before build_pages exists.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile

import perf_common as pc


def export_booklet(svgs, out_dir, stem):
    """Write '<stem> build steps.pdf' and '<stem> page NN.png' (NN from 01) into out_dir; return the paths, PDF first."""
    if shutil.which("rsvg-convert") is None:
        raise SystemExit("rsvg-convert not found (brew install librsvg)")
    os.makedirs(out_dir, exist_ok=True)
    for old in glob.glob(os.path.join(out_dir, glob.escape(stem) + " page *.png")):
        os.remove(old)
    pdf = os.path.join(out_dir, f"{stem} build steps.pdf")
    pngs = [os.path.join(out_dir, f"{stem} page {n:02d}.png") for n in range(1, len(svgs) + 1)]
    with tempfile.TemporaryDirectory() as tmp:
        svg_paths = []
        for n, svg in enumerate(svgs, 1):
            path = os.path.join(tmp, f"page {n:02d}.svg")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(svg)
            svg_paths.append(path)
        for svg, png in zip(svg_paths, pngs):
            subprocess.run(["rsvg-convert", "-f", "png", "-z", "1.5", "-b", "white", "-o", png, svg], check=True)
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", pdf] + svg_paths, check=True)
    return [pdf] + pngs


def main(argv=None):
    ap = argparse.ArgumentParser(description="Write the LEGO-style build-step booklets.")
    ap.add_argument("outdir", help="folder to write the booklets into")
    ap.add_argument("--only", metavar="DESIGN", help="write one design, e.g. B3")
    args = ap.parse_args(argv)

    mods = [m for m in pc.load_designs() if not args.only or m.DESIGN == args.only]
    if args.only and not mods:
        print(f"no design {args.only} (have: {', '.join(m.DESIGN for m in pc.load_designs()) or 'none'})")
        return 1
    if not mods:
        print("no perf_bN.py designs found; nothing written")
        return 1

    from build_pages import booklet_svgs
    from build_steps import make_steps

    for m in mods:
        board = m.BOARDS[0]
        steps = make_steps(board)
        dest = args.outdir if args.only else os.path.join(args.outdir, m.DESIGN)
        for path in export_booklet(booklet_svgs(board, steps), dest, m.DESIGN):
            print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
