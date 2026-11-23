# One PDF per clean/ block page + one combined PDF of everything (ghostscript), plus the
# perfboard drawings (hardware/perfboard/layouts/B<N>.svg, rsvg-convert) at the schematic page size.
#   python3 export_pdfs.py      (after the two .pdf exports in full/ and clean/ are current)
# Overrides: export_pdfs.export(out_dir=..., layouts_dir=...) or env CG_EXPORT_DIR / CG_PERFBOARD_DIR.
import os, re, shutil, subprocess, tempfile
from pypdf import PdfReader, PdfWriter, PageObject, Transformation
from pypdf.generic import RectangleObject
HERE=os.path.dirname(os.path.abspath(__file__)); BASE=os.path.dirname(HERE)
FULL=os.path.join(BASE,"full","carnival_full.pdf"); CLEAN=os.path.join(BASE,"clean","carnival_clean.pdf")
EVERYTHING="Carnival Game schematics rev E.11 - everything.pdf"; BOARDS="Carnival Game perfboards rev E.11.pdf"
# clean/ is multi-page: page 1 = overview, pages 2-12 = one block each (order of PAGES in gen_clean.py)
NAMES=["01 Power input","02 Motor driver 1","03 Motor driver 2","04 Motors and limit switches","05 Buttons",
       "06 LCD","07 LED strips","08 Pressure plates","09 Audio","10 GIGA pins","11 Troubleshooting LEDs"]
def gs(*a): subprocess.run(["gs","-q","-dBATCH","-dNOPAUSE","-dSAFER","-sDEVICE=pdfwrite",*a],check=True)

def board_svgs(layouts):
    found=[]
    for n in os.listdir(layouts):
        m=re.fullmatch(r"B(\d+)\.svg",n)
        if m: found.append((int(m.group(1)),os.path.join(layouts,n)))
    if not found: raise SystemExit(f"no B<N>.svg perfboard drawings in {layouts}")
    return [p for _,p in sorted(found)]  # numeric order: B6, B8, ... B10, B11, B12

def perfboard_pdf(svgs,box,dest):
    # Each drawing is scaled to fit the page (aspect kept), centred, nothing cropped.
    left,bottom,right,top=[float(v) for v in box]; W,H=right-left,top-bottom
    writer=PdfWriter()
    with tempfile.TemporaryDirectory() as tmp:
        for i,svg in enumerate(svgs):
            pdf=os.path.join(tmp,f"{i}.pdf")
            subprocess.run(["rsvg-convert","-f","pdf","-o",pdf,svg],check=True)
            src=PdfReader(pdf).pages[0]
            sl,sb,sr,st=[float(v) for v in src.mediabox]; sw,sh=sr-sl,st-sb
            s=min(W/sw,H/sh)
            tx=left+(W-sw*s)/2-sl*s; ty=bottom+(H-sh*s)/2-sb*s
            page=PageObject.create_blank_page(width=right,height=top)
            page.mediabox=RectangleObject([left,bottom,right,top])
            page.merge_transformed_page(src,Transformation().scale(s).translate(tx,ty))
            writer.add_page(page)
        writer.write(dest)

def export(out_dir=None,layouts_dir=None):
    out_dir=out_dir or os.environ.get("CG_EXPORT_DIR") or os.path.join(BASE,"exports")
    layouts_dir=layouts_dir or os.environ.get("CG_PERFBOARD_DIR") or os.path.join(os.path.dirname(BASE),"perfboard","layouts")
    if shutil.which("rsvg-convert") is None:
        raise SystemExit("rsvg-convert not found (brew install librsvg): refusing to skip the perfboard pages")
    svgs=board_svgs(layouts_dir)
    os.makedirs(out_dir,exist_ok=True)
    for i,name in enumerate(NAMES,2):
        gs(f"-sOutputFile={os.path.join(out_dir,name+'.pdf')}",f"-dFirstPage={i}",f"-dLastPage={i}",CLEAN)
    board_pdf=os.path.join(out_dir,BOARDS)
    perfboard_pdf(svgs,PdfReader(FULL).pages[0].mediabox,board_pdf)
    gs(f"-sOutputFile={os.path.join(out_dir,EVERYTHING)}",FULL,CLEAN,board_pdf)
    print("\n".join(sorted(os.listdir(out_dir))))

if __name__=="__main__": export()
