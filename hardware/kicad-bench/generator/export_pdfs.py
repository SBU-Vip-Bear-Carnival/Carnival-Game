# Per-block PDFs of the clean schematic + one combined PDF of everything, all vector, cut with ghostscript.
#   python3 export_pdfs.py      (after the two .pdf exports in full/ and clean/ are current)
import os, subprocess
HERE=os.path.dirname(os.path.abspath(__file__)); BASE=os.path.dirname(HERE)
FULL=os.path.join(BASE,"full","carnival_full.pdf"); CLEAN=os.path.join(BASE,"clean","carnival_clean.pdf"); OUT=os.path.join(BASE,"exports")
SHEET_H=420.0   # A2 height, mm
# (file name, x0, y0, x1, y1) in sheet mm, matching the boxes in gen_clean.py (drivers split at x = 447 mm)
BLOCKS=[("01 Power input",10.16,43.18,205.74,142.24),
        ("02 Motor driver 1",215.9,43.18,447.04,142.24),
        ("03 Motor driver 2",447.04,43.18,584.2,142.24),
        ("04 Motors and limit switches",347.98,149.86,584.2,269.24),
        ("05 Buttons",421.64,276.86,584.2,368.3),
        ("06 LCD",10.16,276.86,147.32,401.32),
        ("07 LED strips",292.1,276.86,414.02,401.32),
        ("08 Pressure plates",10.16,149.86,137.16,269.24),
        ("09 Audio",154.94,276.86,284.48,401.32),
        ("10 GIGA pins",147.32,149.86,337.82,269.24)]
pt=lambda mm: mm*72/25.4
def gs(*a): subprocess.run(["gs","-q","-dBATCH","-dNOPAUSE","-dSAFER","-sDEVICE=pdfwrite",*a],check=True)

os.makedirs(OUT,exist_ok=True); pages=[]
for name,x0,y0,x1,y1 in BLOCKS:
    m=3.0; x0,y0,x1,y1=x0-m,y0-m,x1+m,y1+m
    if x1-x0<(y1-y0)*1.02: pad=((y1-y0)*1.02-(x1-x0))/2; x0,x1=x0-pad,x1+pad   # keep every page landscape
    f=os.path.join(OUT,name+".pdf"); pages.append(f)
    gs(f"-sOutputFile={f}","-dFIXEDMEDIA",f"-dDEVICEWIDTHPOINTS={pt(x1-x0):.1f}",f"-dDEVICEHEIGHTPOINTS={pt(y1-y0):.1f}",
       "-c",f"<</PageOffset [{-pt(x0):.2f} {-pt(SHEET_H-y1):.2f}]>> setpagedevice","-f",CLEAN)
gs(f"-sOutputFile={os.path.join(OUT,'Carnival Game schematics rev E.4 - everything.pdf')}",FULL,CLEAN,*pages)
print("\n".join(sorted(os.listdir(OUT))))
