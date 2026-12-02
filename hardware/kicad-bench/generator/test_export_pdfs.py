"""Tests for export_pdfs.py: the master PDF carries every perfboard page.

Run from this folder:  python3 -m unittest -v test_export_pdfs
The export runs in a throwaway sandbox (a copy of export_pdfs.py with the
schematic PDFs and the perfboard layouts linked in), so the real exports/ folder
is never written by the test.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from pypdf import PdfReader

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.dirname(HERE)                                  # hardware/kicad-bench
LAYOUTS = os.path.abspath(os.path.join(KB, "..", "perfboard", "layouts"))
FULL = os.path.join(KB, "full", "carnival_full.pdf")
CLEAN = os.path.join(KB, "clean", "carnival_clean.pdf")
EVERYTHING = "Carnival Game schematics rev E.11 - everything.pdf"
BOARDS = "Carnival Game perfboards rev E.11.pdf"


def board_svgs():
    names = [n for n in os.listdir(LAYOUTS) if re.fullmatch(r"B\d+\.svg", n)]
    return sorted(names, key=lambda n: int(n[1:-4]))


def box(page):
    return tuple(float(v) for v in page.mediabox)


class MasterPdfTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cg-pdf-test-")
        kb = os.path.join(cls.tmp, "hardware", "kicad-bench")
        gen = os.path.join(kb, "generator")
        cls.exports = os.path.join(kb, "exports")
        os.makedirs(gen)
        os.makedirs(cls.exports)
        shutil.copy(os.path.join(HERE, "export_pdfs.py"), gen)
        os.symlink(os.path.join(KB, "full"), os.path.join(kb, "full"))
        os.symlink(os.path.join(KB, "clean"), os.path.join(kb, "clean"))
        env = dict(os.environ, CG_EXPORT_DIR=cls.exports, CG_PERFBOARD_DIR=LAYOUTS,
                   PYTHONDONTWRITEBYTECODE="1")
        run = subprocess.run([sys.executable, "-I", os.path.join(gen, "export_pdfs.py")],
                             env=env, capture_output=True, text=True, timeout=900)
        cls.returncode, cls.stderr = run.returncode, run.stderr
        cls.svgs = board_svgs()
        cls.n_schem = len(PdfReader(FULL).pages) + len(PdfReader(CLEAN).pages)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.assertEqual(self.returncode, 0, self.stderr)

    def test_everything_pdf_has_schematic_pages_plus_one_per_svg(self):
        pages = PdfReader(os.path.join(self.exports, EVERYTHING)).pages
        self.assertEqual(len(pages), self.n_schem + len(self.svgs))

    def test_every_perfboard_page_has_schematic_page_size(self):
        size = box(PdfReader(FULL).pages[0])
        pages = PdfReader(os.path.join(self.exports, EVERYTHING)).pages
        self.assertEqual(len(pages), self.n_schem + len(self.svgs))
        for i, page in enumerate(pages[self.n_schem:], self.n_schem):
            got = box(page)
            self.assertTrue(all(abs(a - b) < 0.01 for a, b in zip(got, size)),
                            f"page {i + 1}: mediabox {got} != {size}")

    def test_boards_pdf_has_one_page_per_svg_in_numeric_order(self):
        pages = PdfReader(os.path.join(self.exports, BOARDS)).pages
        self.assertEqual(len(pages), len(self.svgs))
        size = box(PdfReader(FULL).pages[0])
        for page in pages:
            self.assertTrue(all(abs(a - b) < 0.01 for a, b in zip(box(page), size)))
        expected = [int(n[1:-4]) for n in self.svgs]
        found = []
        for page in pages:
            m = re.search(r"\bB(\d+):", page.extract_text() or "")
            found.append(int(m.group(1)) if m else None)
        self.assertEqual(found, expected)


if __name__ == "__main__":
    unittest.main()
