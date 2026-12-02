"""Tests for gen_build_steps: the booklet writer (SVG pages to PDF and PNG via rsvg-convert).

Run from this folder:  python3 -m unittest -v test_gen_build_steps
The export tests use two tiny SVGs, so they do not need build_pages.py.
"""
import glob
import io
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout

from pypdf import PdfReader

import gen_build_steps as gbs

HERE = os.path.dirname(os.path.abspath(__file__))
TINY_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100">'
            '<rect width="200" height="100" fill="#f3e3c3"/></svg>')
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_export_two_pages(self):
        out = gbs.export_booklet([TINY_SVG, TINY_SVG], self.tmp, "X")
        names = [os.path.basename(p) for p in out]
        self.assertEqual(names, ["X build steps.pdf", "X page 01.png", "X page 02.png"])
        for p in out:
            self.assertTrue(os.path.isfile(p), p)
        self.assertEqual(len(PdfReader(out[0]).pages), 2)
        for png in out[1:]:
            with open(png, "rb") as fh:
                self.assertEqual(fh.read(4), b"\x89PNG")

    def test_stale_pages_removed(self):
        stale = os.path.join(self.tmp, "X page 07.png")
        keep = os.path.join(self.tmp, "keep.txt")
        for p in (stale, keep):
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("x")
        gbs.export_booklet([TINY_SVG], self.tmp, "X")
        self.assertFalse(os.path.exists(stale))
        self.assertTrue(os.path.exists(keep))
        self.assertEqual(glob.glob(os.path.join(self.tmp, "X page *.png")),
                         [os.path.join(self.tmp, "X page 01.png")])

    def test_unknown_design(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(gbs.main([self.tmp, "--only", "B99"]), 1)
        self.assertEqual(os.listdir(self.tmp), [])


class ReadmeTests(unittest.TestCase):
    def test_readme_section(self):
        with open(os.path.join(REPO, "hardware", "perfboard", "README.md"), encoding="utf-8") as fh:
            self.assertIn("## Build-step booklets", fh.read())


if __name__ == "__main__":
    unittest.main()
