#!/usr/bin/env python3
"""Check the rev E.7 perfboard layouts against expected_full.json (stdlib only).

  python3 check_perfboards.py              every board, plus the whole-set check
  python3 check_perfboards.py --board B6-T1  one board only (the per-unit check)

Exit 0 only when there are no errors and no boards are missing.
"""
import argparse
import sys

import perf_common as pc


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check the perfboard layouts.")
    ap.add_argument("--board", help="check one board id, e.g. B6-T1")
    args = ap.parse_args(argv)

    mods = pc.load_designs()
    boards = [b for m in mods for b in m.BOARDS]

    if args.board:
        match = [b for b in boards if b.id == args.board]
        if not match:
            have = ", ".join(b.id for b in boards) or "none yet"
            print(f"no board {args.board} (have: {have})")
            return 1
        errs = pc.check_board(match[0])
        for e in errs:
            print(e)
        print(f"board {args.board} | errors: {'none' if not errs else len(errs)}")
        return 1 if errs else 0

    have_designs = {m.DESIGN for m in mods}
    missing_designs = [d for d in pc.DESIGNS if d not in have_designs]
    have_ids = {b.id for b in boards}
    missing_boards = [i for i in pc.EXPECTED_BOARDS if i not in have_ids]

    if not boards:
        print(f"boards: 0 of {len(pc.EXPECTED_BOARDS)} | nets connected: 0/{len(pc.NETS)} | "
              f"errors: not run (no board files yet)")
        print(f"INCOMPLETE: no designs yet. Missing: {' '.join(pc.DESIGNS)}. Expected, until units 1-8 merge.")
        return 1

    errs = []
    for b in boards:
        errs += pc.check_board(b)
    errs += pc.check_all(boards)
    connected, total = pc.nets_connected(boards)

    summary = (f"boards: {len(boards)} of {len(pc.EXPECTED_BOARDS)} | "
               f"nets connected: {connected}/{total} | "
               f"errors: {'none' if not errs else len(errs)}")
    print(summary)
    for e in errs:
        print(e)
    for note in pc.unplaced_notes(boards):
        print(note)
    if missing_designs or missing_boards:
        print(f"INCOMPLETE: designs missing: {' '.join(missing_designs) or 'none'}; "
              f"boards missing: {' '.join(missing_boards) or 'none'}. "
              f"The integration total is not final until every design is in.")
    return 1 if (errs or missing_designs or missing_boards) else 0


if __name__ == "__main__":
    sys.exit(main())
