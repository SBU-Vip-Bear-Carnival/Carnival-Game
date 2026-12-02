# Credit check: every generated .kicad_sch must carry the designer and director in its title block
# (the title_block comment fields that kicore.py writes). Covers clean/, full/ and simplified/ (the sheets
# gen_clean.py, gen5.py and gen4.py emit). Exit 1 and list every miss if any sheet lacks a line.
#   python3 check_credits.py
import glob, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
WANT = ["Designed by Lionel Weng", "Director: Dr. Chan"]

def main():
    sheets = sorted(glob.glob(os.path.join(BENCH, "clean", "*.kicad_sch")) +
                    glob.glob(os.path.join(BENCH, "full", "*.kicad_sch")) +
                    glob.glob(os.path.join(BENCH, "simplified", "*.kicad_sch")))
    if not sheets:
        print("no generated .kicad_sch found"); sys.exit(1)
    bad = []
    for path in sheets:
        text = open(path, encoding="utf-8").read()
        for line in WANT:
            if line not in text:
                bad.append(f"{os.path.relpath(path, BENCH)}: missing {line!r}")
    if bad:
        print(f"{len(bad)} credit line(s) missing:")
        for b in bad: print("  " + b)
        sys.exit(1)
    print(f"{len(sheets)} sheets, all carry the credit lines")

if __name__ == "__main__":
    main()
