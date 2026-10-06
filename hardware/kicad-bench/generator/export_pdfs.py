# One PDF per clean/ block page + one combined PDF of everything (ghostscript).
#   python3 export_pdfs.py      (after the two .pdf exports in full/ and clean/ are current)
import os, subprocess
HERE=os.path.dirname(os.path.abspath(__file__)); BASE=os.path.dirname(HERE)
FULL=os.path.join(BASE,"full","carnival_full.pdf"); CLEAN=os.path.join(BASE,"clean","carnival_clean.pdf"); OUT=os.path.join(BASE,"exports")
# clean/ is multi-page: page 1 = overview, pages 2-12 = one block each (order of PAGES in gen_clean.py)
NAMES=["01 Power input","02 Motor driver 1","03 Motor driver 2","04 Motors and limit switches","05 Buttons",
       "06 LCD","07 LED strips","08 Pressure plates","09 Audio","10 GIGA pins","11 Troubleshooting LEDs"]
def gs(*a): subprocess.run(["gs","-q","-dBATCH","-dNOPAUSE","-dSAFER","-sDEVICE=pdfwrite",*a],check=True)

os.makedirs(OUT,exist_ok=True)
for i,name in enumerate(NAMES,2):
    gs(f"-sOutputFile={os.path.join(OUT,name+'.pdf')}",f"-dFirstPage={i}",f"-dLastPage={i}",CLEAN)
gs(f"-sOutputFile={os.path.join(OUT,'Carnival Game schematics rev E.6 - everything.pdf')}",FULL,CLEAN)
print("\n".join(sorted(os.listdir(OUT))))
