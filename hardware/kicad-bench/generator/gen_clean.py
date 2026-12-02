# CLEAN schematic: one A2 sheet in labelled subsystem boxes, conventional symbols, nets joined by NAME
# (local labels with the same names as the wiring diagram's nets) and power symbols. Same refs and pin numbers
# as full/, so full/'s expected_full.json checks it net-for-net:
#   python3 gen_clean.py ../clean
#   kicad-cli sch export netlist --format kicadxml -o clean.xml ../clean/carnival_clean.kicad_sch
#   python3 checkflat.py clean.xml expected_full.json
import sys, os, json, uuid, math
import kicore as K
from kicore import Sheet, custom, U, F, FH, G
from sexp import parse, dump

PROJ="carnival_clean"

# ---- custom symbols (only where the stock library has nothing better) ---------------------------------
def giga_sym():
    # only the pins in use, grouped by function; a heading row inside the body names each group.
    # Pin numbers are the full/ GIGA symbol's (L = left edge, R = right edge, H = D22-D53 header) so the nets compare 1:1.
    L=["POWER",("L11","VIN"),("L7","3V3"),("L9","GND"),None,
       "ANALOG (3.3 V max)",("L12","A0"),("L13","A1"),("L14","A2"),None,
       "SERIAL1 -> MP3",("R18","D0/RX0"),("R17","D1/TX0"),None,
       "LED DATA",("R5","D13"),("R6","D12"),None,
       "DEBUG LEDS",("H15","D34"),("H17","D36")]
    R=["TRACK 1 DRIVER",("H34","D53"),("H32","D51"),("H25","D44"),("R23","D18/TX1"),None,
       "TRACK 2 DRIVER",("H30","D49"),("H28","D47"),("H27","D46"),("R21","D16/TX2"),None,
       "LIMIT SWITCHES",("H6","D25"),("H4","D23"),("H10","D29"),("H8","D27"),None,
       "BUTTONS",("H24","D43"),("H22","D41"),("H20","D39"),("H18","D37"),("H16","D35"),None,
       "LCD (4-bit)",("H3","D22"),("H5","D24"),("H7","D26"),("H9","D28"),("H11","D30"),("H13","D32")]
    hw=20.32; n=max(len(L),len(R)); top=math.ceil((n+1)/2)*G
    g=[f'(rectangle (start {-hw} {top}) (end {hw} {-top}) (stroke (width 0.254) (type default)) (fill (type background)))']; ps=[]
    for side,lst in (("L",L),("R",R)):
        y=top-G
        for p in lst:
            if isinstance(p,str):
                x=-hw+1.27 if side=="L" else hw-1.27
                g.append(f'(text "{p}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27) (bold yes)) (justify {"left" if side=="L" else "right"})))')
            elif p:
                num,nm=p; x=-(hw+G) if side=="L" else hw+G
                ps.append(f'(pin passive line (at {x:.2f} {y:.2f} {0 if side=="L" else 180}) (length 2.54) (name "{nm}" {F}) (number "{num}" {F}))')
            y-=G
    return (f'(symbol "carnival:GIGA_R1_Used" (pin_numbers (hide yes)) (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)'
            f'(property "Reference" "A" (at 0 {top+1.27:.2f} 0) {F})(property "Value" "Arduino GIGA R1 WiFi" (at 0 {-top-1.27:.2f} 0) {F})'
            f'(property "Footprint" "" (at 0 0 0) {FH})(property "Datasheet" "" (at 0 0 0) {FH})'
            f'(property "Description" "Arduino GIGA R1 WiFi, only the pins this build uses. Pin numbers match the full wiring diagram." (at 0 0 0) {FH})'
            f'(symbol "GIGA_R1_Used_0_1" {" ".join(g)}) (symbol "GIGA_R1_Used_1_1" {" ".join(ps)}))')

def limit_sym():
    # lever microswitch drawn as a changeover switch, lever resting on NC; pin numbers as the real part (1 C, 2 NC, 3 NO)
    t=lambda s,x,y: f'(text "{s}" (at {x} {y} 0) (effects (font (size 1.27 1.27))))'
    st='(stroke (width 0) (type default)) (fill (type none))'
    g=[f'(rectangle (start -3.81 5.08) (end 3.81 -5.08) (stroke (width 0) (type default)) (fill (type background)))',
       f'(circle (center 2.032 0) (radius 0.4572) {st})', f'(circle (center -2.032 2.54) (radius 0.4572) {st})', f'(circle (center -2.032 -2.54) (radius 0.4572) {st})',
       f'(polyline (pts (xy 1.651 0.254) (xy -1.651 2.286)) {st})', t("NC",-5.72,3.81), t("NO",-5.72,-1.27), t("C",5.72,1.27)]
    ps=['(pin passive line (at 7.62 0 180) (length 3.81) (name "C" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))',
        '(pin passive line (at -7.62 2.54 0) (length 3.81) (name "NC" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))',
        '(pin passive line (at -7.62 -2.54 0) (length 3.81) (name "NO" (effects (font (size 1.27 1.27)))) (number "3" (effects (font (size 1.27 1.27)))))']
    return ('(symbol "carnival:Limit_Microswitch" (pin_numbers (hide yes)) (pin_names (hide yes)) (exclude_from_sim no) (in_bom yes) (on_board yes)'
            f'(property "Reference" "SW" (at 0 7.62 0) {F})(property "Value" "Limit_Microswitch" (at 0 -7.62 0) {F})'
            f'(property "Footprint" "" (at 0 0 0) {FH})(property "Datasheet" "" (at 0 0 0) {FH})'
            f'(property "Description" "Lever microswitch, C / NC / NO. Drawn at rest: lever on NC." (at 0 0 0) {FH})'
            f'(symbol "Limit_Microswitch_0_1" {" ".join(g)}) (symbol "Limit_Microswitch_1_1" {" ".join(ps)}))')

K.CUSTOM["carnival:GIGA_R1_Used"]=giga_sym()
K.CUSTOM["carnival:Limit_Microswitch"]=limit_sym()
USED_CUSTOM=["carnival:GIGA_R1_Used","carnival:Limit_Microswitch","carnival:TMC2209_Module","carnival:MP3_TF_16P","carnival:Buck_Module"]

# ---- placement helpers ------------------------------------------------------------------------------
sh=None; PIN={}
def P(lid,ref,val,x,y,rot=0,conns={},lab="r",unit=1):
    """place a symbol; conns: pin -> label name | 'pwr:NAME' (+ '^'/'v' to bend up/down) | 'NC' | None (wired by hand).
    A leading '~' per extra 2.54 mm lengthens that pin's stub. lab = where ref/value go: r, l, t, b or (dx,dy,just)."""
    sym=sh.libdef(lid); pl=K.unit_pins(sym,unit); c_,s_=round(math.cos(math.radians(rot))),round(math.sin(math.radians(rot)))
    if isinstance(lab,tuple): (dx,dy,just)=lab; ra=(x+dx,y+dy); va=(x+dx,y+dy+G)
    else:
        just={"r":"left","l":"right","t":"","b":""}[lab]
        ra,va={"r":((x+3.81,y-1.27),(x+3.81,y+1.27)),"l":((x-3.81,y-1.27),(x-3.81,y+1.27)),
               "t":((x,y-6.35),(x,y-3.81)),"b":((x,y+3.81),(x,y+6.35))}[lab]
    fa=90 if rot in (90,270) else 0   # field angles are stored relative to the symbol: keep the text horizontal
    E=lambda: f'(effects (font (size 1.27 1.27)){" (justify %s)"%just if just else ""})'
    ps=" ".join(f'(pin "{p[0]}" (uuid {U()}))' for p in pl)
    sh.items.append(f'(symbol (lib_id "{lid}") (at {x:.2f} {y:.2f} {rot}) (unit {unit}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid {U()})'
        f'(property "Reference" "{ref}" (at {ra[0]:.2f} {ra[1]:.2f} {fa}) {E()})(property "Value" "{val}" (at {va[0]:.2f} {va[1]:.2f} {fa}) {E()})'
        f'(property "Footprint" "" (at {x:.2f} {y:.2f} 0) {FH})(property "Datasheet" "" (at {x:.2f} {y:.2f} 0) {FH}) {ps} {sh.inst(ref,unit)})')
    for num,_,px,py,a in pl:
        ex,ey=x+px*c_-py*s_, y-(px*s_+py*c_)
        aa=math.radians(a+rot); dx,dy=-round(math.cos(aa)),round(math.sin(aa))
        PIN[(ref,num)]=(round(ex,3),round(ey,3),dx,dy)
        c=conns.get(num)
        if c is None: continue
        if c=="NC": sh.items.append(f'(no_connect (at {ex:.2f} {ey:.2f}) (uuid {U()}))'); continue
        st=G
        while c.startswith("~"): c=c[1:]; st+=G
        sx,sy=ex+dx*st,ey+dy*st; sh.wire((ex,ey),(sx,sy))
        if c.startswith("pwr:"):
            n=c[4:]; bend=n[-1] if n[-1] in "^v" else None; n=n.rstrip("^v")
            if bend:
                o=(0,-1) if bend=="^" else (0,1); e=(sx,sy+o[1]*G*2); sh.wire((sx,sy),e); sh.power(n,*e,o)
            else: sh.power(n,sx,sy,(dx,dy))
        else: GL(c,sx,sy,dx,dy)

def pt(ref,num): return PIN[(ref,num)][:2]
def W(*pts):
    for a,b in zip(pts,pts[1:]): sh.wire(a,b)
def J(x,y): sh.items.append(f'(junction (at {x:.2f} {y:.2f}) (diameter 0) (color 0 0 0 0) (uuid {U()}))')
def GL(name,x,y,dx,dy):
    # global label: the same name on any page is the same net
    ang,just={(-1,0):(180,"right"),(1,0):(0,"left"),(0,-1):(90,"left"),(0,1):(270,"right")}[(dx,dy)]
    sh.items.append(f'(global_label "{name}" (shape passive) (at {x:.2f} {y:.2f} {ang}) (fields_autoplaced yes) (effects (font (size 1.27 1.27)) (justify {just})) (uuid {U()})'
                    f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes))))')
def LBL(name,x,y,dx=1,dy=0): GL(name,x,y,dx,dy)
def PWR(name,x,y,out=None): sh.power(name,x,y,out)
def T(s,x,y,size=1.27,bold=False): sh.text(s,x,y,size,bold)
def BOX(x0,y0,x1,y1,title):
    sh.items.append(f'(rectangle (start {x0:.2f} {y0:.2f}) (end {x1:.2f} {y1:.2f}) (stroke (width 0.35) (type dash) (color 72 72 72 1)) (fill (type none)) (uuid {U()}))')
    T(title,x0+2.54,y0+2.54,2.0,True)
    BOXES.append((title,x0,y0,x1,y1))
BOXES=[]

# ---- the sheet --------------------------------------------------------------------------------------
def giga():
    BOX(147.32,149.86,342.9,269.24,"ARDUINO GIGA R1 WiFi (pins in use)")
    x,y=241.3,209.55
    P("carnival:GIGA_R1_Used","A1","Arduino GIGA R1 WiFi",x,y,conns={
        "L11":"pwr:+12V^","L7":"~~~pwr:+3V3^","L9":"pwr:GND",
        "L12":"PLATE1","L13":"PLATE2","L14":"VSENSE","R18":"UART1_RX","R17":"UART1_TX","R5":"STRIP_DIN","R6":"STRIP2_DIN",
        "H34":"STEP1","H32":"DIR1","H25":"EN1","R23":"PDN_UART1","R21":"PDN_UART2","H30":"STEP2","H28":"DIR2","H27":"EN2",
        "H6":"LIM_HOME1","H4":"LIM_END1","H10":"LIM_HOME2","H8":"LIM_END2",
        "H24":"BTN_FORWARD","H22":"BTN_STOP","H20":"BTN_SLOWER","H18":"BTN_FASTER","H16":"BTN_REVERSE",
        "H15":"STATUS","H17":"FAULT","H3":"LCD_RS","H5":"LCD_E","H7":"LCD_D4","H9":"LCD_D5","H11":"LCD_D6","H13":"LCD_D7"},lab=(0,-46.99,""))
    T("ERC flag: +3V3 is driven by the GIGA",157.48,251.46); flagged("+3V3",165.1,259.08)

def flagged(name,x,y):
    # PWR_FLAG = "this rail is driven" for ERC: rail symbol, short wire, flag
    if name=="GND": W((x,y),(x,y+G)); PWR("GND",x,y+G,(0,1)); PWR("PWR_FLAG",x,y)
    else:
        W((x,y),(x,y+G)); PWR(name,x,y,(0,-1)); fl=len(sh.items); PWR("PWR_FLAG",x,y+G)
        sh.items[fl]=sh.items[fl].replace(f'(at {x:.2f} {y+G:.2f} 0)',f'(at {x:.2f} {y+G:.2f} 180)',1)

def power():
    BOX(10.16,43.18,256.54,167.64,"POWER INPUT & PROTECTION")
    y=73.66
    P("Connector:Barrel_Jack","PS1","12 V 5 A brick",22.86,y+G,conns={"2":"pwr:GNDv"},lab=(0,-8.89,""))
    P("Switch:SW_SPST","SW10","Power switch",43.18,y,lab="t")
    P("Device:Polyfuse","F1","PTC ~4 A hold",58.42,y,rot=90,lab="t")
    P("Diode:1N5822","D1","1N5822",71.12,y,rot=180,lab="t")
    P("Device:D_Zener","D2","P6KE15A TVS",81.28,y+3.81,rot=270,conns={"2":"pwr:GND"},lab="r")
    W(pt("PS1","1"),pt("SW10","1")); W(pt("SW10","2"),pt("F1","1")); W(pt("F1","2"),pt("D1","2"))
    W(pt("D1","1"),(91.44,y)); J(81.28,y); PWR("+12V",91.44,y,(0,-1))
    # rail caps AFTER D1 (a reversed brick never reaches the 470uF), beside D2 on the +12V rail
    P("Device:C_Polarized","C9","470uF 25V",101.6,y+3.81,conns={"2":"pwr:GND"},lab="r")   # rail reservoir
    P("Device:C","C10","100nF 50V",121.92,y+3.81,conns={"2":"pwr:GND"},lab="r")           # fast spikes
    W((91.44,y),pt("C10","1")); J(91.44,y); J(101.6,y)
    T("PS1 -> SW10 rocker -> F1 resettable fuse ->\nD1 blocks a reversed brick -> +12V.\nD2 clamps spikes on the 12 V rail;\nC9 + C10 sit after D1.",15.24,99.06)
    # 12 V monitor on A2: +12V / 11
    DX=38.1
    P("Device:R_US","R6","100k",106.68+DX,80.01,conns={"1":"pwr:+12V"},lab="l")
    P("Device:R_US","R7","10k",106.68+DX,90.17,conns={"2":"pwr:GND"},lab="l")
    W(pt("R6","2"),pt("R7","1")); J(106.68+DX,86.36); W((106.68+DX,86.36),(114.3+DX,86.36)); LBL("VSENSE",114.3+DX,86.36)
    T("12 V monitor: A2 reads +12V / 11\n(a wrong 24 V brick still only gives 2.2 V)",96.52+DX,109.22)
    # buck 12 -> 5 V
    P("carnival:Buck_Module","U2","Buck 12 V -> 5 V (XL4015, 3 A)",144.78+DX,76.2,conns={"1":"pwr:+12V^","2":"pwr:GNDv","3":"pwr:+5V^","4":"pwr:GNDv"},lab=(0,10.16,""))
    P("Device:C","C2","10uF",167.64+DX,77.47,conns={"1":"pwr:+5V","2":"pwr:GND"},lab="r")
    P("Device:C","C11","100nF 50V",180.34+DX,77.47,conns={"1":"pwr:+5V","2":"pwr:GND"},lab="r")
    P("Connector_Generic:Conn_01x02","J3","5 V rail out",198.12+DX,73.66,conns={"1":"pwr:+5V^","2":"pwr:GNDv"},lab=(2.54,1.27,"left"))
    T("ERC power flags (mark each rail as driven):",15.24,119.38)
    for i,n in enumerate(("+12V","+5V","GND")): flagged(n,25.4+i*15.24,129.54)
    T(CAPS_TITLE,15.24,142.24,1.5,True)
    T(CAPS_WHY,15.24,146.05)

def driver(t):
    xd,u,c,dd={1:(248.92,"U1","C1","JP3"),2:(477.52,"U4","C5","JP4")}[t]
    yd=99.06
    if t==1: BOX(215.9,43.18,447.04,142.24,"MOTOR DRIVER 1 (TMC2209, Track 1) (no diodes: JP3 wire link)")
    else: BOX(449.58,43.18,584.2,142.24,"MOTOR DRIVER 2 (TMC2209, Track 2)")
    P("carnival:TMC2209_Module",u,f"TMC2209 driver {t}",xd,yd,conns={
        "8":f"EN{t}","7":"pwr:GND","6":"pwr:GND","5":f"PDN_UART{t}","4":"NC","3":"NC","2":f"STEP{t}","1":f"DIR{t}","17":f"DIAG{t}","18":"NC","19":"NC",
        "10":"~~~~~pwr:GND","11":f"M{t}_A2","12":f"M{t}_A1","13":f"M{t}_B1","14":f"M{t}_B2","15":"pwr:+3V3","16":"pwr:GNDv"},lab=(0,-25.4,""))
    vm=pt(u,"9"); yr=yd-30.48
    W(vm,(xd+17.78,vm[1]),(xd+17.78,yr),(xd+77.47,yr))
    P("Device:C_Polarized",c,"100uF 25V",xd+22.86,yr+3.81,conns={"2":"pwr:GND"},lab="r"); J(xd+22.86,yr)
    cv,cl={1:("C12","C14"),2:("C13","C15")}[t]
    P("Device:C",cv,"100nF 50V",xd+40.64,yr+3.81,conns={"2":"pwr:GND"},lab="r"); J(xd+40.64,yr)       # fast spikes; the 100uF stays the bulk cap
    P("Jumper:Jumper_2_Bridged",dd,"wire link",xd+82.55,yr,conns={"2":"pwr:+12V^"},lab="t")
    # VM label at the end of a short side stub off the C1 junction, horizontal: not inline on the rail (where it reads as a series part)
    sx=xd+22.86; sh.wire((sx,yr),(sx,yr-7.62)); sh.wire((sx,yr-7.62),(sx+7.62,yr-7.62))
    GL(f"VM{t}",sx+7.62,yr-7.62,1,0); T("→ VM LED (page 12)",sx+15.24,yr-8.89)   # global: the VM LED on the troubleshooting page taps it
    P("Device:C",cl,"100nF 50V",xd+30.48,yd+12.7,conns={"1":"pwr:+3V3","2":"pwr:GND"},lab="r")     # logic decoupling at VIO
    T(f"TRACK {t} DRIVER",xd-10.16,yd+22.86,1.5,True)
    if t==2:
        T("JP4 / C5: same as driver 1 (a wire link, no diode),\nsee page 3.",xd+25.4,yd-5.08,1.27,True)
        T("C13 100nF on VM2: fast spikes.\nC15 100nF on +3V3 at VIO: logic\ndecoupling. See page 2 (WHY THE CAPS).",xd+45.72,yd+12.7)
        T("EN low = driver on (firmware drives EN2). MS1, MS2 -> GND: 1/8 microstep.\nRX (PDN_UART) <- GIGA TX1 D18 / TX2 D16: firmware sets current + spreadCycle over UART; the Vref pot is ignored.\nTX / CLK / INDEX not used. DIAG (pin 17) = red LED on page 12.",xd-22.86,yd+30.48)
    else:
        T("WHY THESE 3 PARTS (per driver)",342.9,50.8,1.5,True)
        T(WHY,342.9,55.88)
        T("EN low = driver on (firmware drives EN1 / EN2). MS1, MS2 -> GND: 1/8 microstep.\nRX (PDN_UART) <- GIGA TX1 D18 / TX2 D16: firmware sets current +\nspreadCycle over UART; the Vref pot is ignored.\nTX / CLK / INDEX not used. DIAG (pin 17) = red LED on page 12.",342.9,83.82)
        T("C12 100nF on VM1: fast spikes the 100uF is too slow for (C1 stays the bulk cap).\nC14 100nF on +3V3 at VIO: logic decoupling. See page 2 (WHY THE CAPS).",342.9,99.06)

WHY=("Pushing the carriage by hand turns the motor into a generator; its voltage flows back\n"
     "through the driver onto the 12 V rail and can half-power the GIGA, LEDs and the other driver.\n"
     "JP3/JP4 wire links (rev E.9, no diodes on hand): 12 V goes straight to each driver's VM.\n"
     "    No back-feed or spike protection: check the 12 V polarity before power, never unplug a motor with power on.\n"
     "C1/C5 100 uF 25 V (VM-GND): local reservoir. Smooths coil current pulses and soaks\n"
     "    small spikes; stepsticks without one die from supply spikes.\n"
     "Still never plug/unplug a motor with power on.")

CAPS_TITLE="WHY THE CAPS (rev E.6): two TMC2209 drivers died on the bench. Each cap runs from its net to GND."
CAPS_WHY=("C9 470uF 25V on +12V, after D1: rail reservoir. Damps the ringing when the brick is plugged in; feeds the buck and both drivers.\n"
          "C10 100nF on +12V: the fast spikes the electrolytic is too slow for.   C11 100nF on +5V, next to C2: buck output decoupling.\n"
          "C12 / C13 100nF on VM1 / VM2 (pages 3, 4): fast spikes at the driver. C1 / C5 stay the bulk caps.\n"
          "C14 / C15 100nF on +3V3 at U1 / U4 VIO (pages 3, 4): logic decoupling at the driver.\n"
          "C16 100uF 10V + C17 100nF on +5V at the MP3 module (page 10): its amp pulls current spikes. Stops pops and brownout resets.\n"
          "C18 100nF on +5V at the LCD (page 7): no garbage characters from motor noise on 5 V.\n"
          "C19-C22 100nF on the limit lines, GIGA side of the 1k (page 5): RC filter (~0.1 ms) with the 1k, since the switch cables\n"
          "    run beside the motor wires; also debounces. INPUT_PULLUP (~40k) + 100nF: the pin rises in ~4 ms. Fine for the firmware.\n"
          "C23-C27 100nF on the five button lines (page 6): debounce + ESD (people touch these buttons).\n"
          "Every 100nF is a 50 V X7R ceramic: C10, C12 and C13 sit on 12 V and see clamped spikes up to ~25 V, so 16 V parts are too small.")

def motors():
    BOX(347.98,149.86,584.2,269.24,"MOTORS + LIMIT SWITCHES")
    for t,xa,m,rows in ((1,350.52,"M1",(("SW6","R9","LIM_HOME1","START / HOME (pin 25)"),("SW7","R10","LIM_END1","FINISH / END (pin 23)"))),
                        (2,467.36,"M2",(("SW8","R11","LIM_HOME2","HOME (pin 29)"),("SW9","R12","LIM_END2","END (pin 27)")))):
        T(f"TRACK {t}",xa+2.54,157.48,1.5,True)
        P("Motor:Stepper_Motor_bipolar",m,f"Track {t} NEMA17",xa+30.48,180.34,conns={"1":f"M{t}_A1","2":f"M{t}_A2","3":f"M{t}_B1","4":f"M{t}_B2"},lab=(8.89,-1.27,"left"))
        for i,(sw,r,net,what) in enumerate(rows):
            yl=203.2+i*20.32; xr=xa+27.94
            P("Device:R_US",r,"1k",xr,yl,rot=90,conns={"1":net},lab="t")
            xc=pt(r,"1")[0]-G; cr="C"+str(19+int(r[1:])-9)     # GIGA side of the 1k: RC filter + debounce
            P("Device:C",cr,"100nF 50V",xc,yl+6.35,conns={"2":"pwr:GND"},lab="l"); W((xc,yl),pt(cr,"1")); J(xc,yl)
            xs=xr+13.97
            P("carnival:Limit_Microswitch",sw,what,xs,yl+G,conns={"3":"NC","1":"pwr:GNDv"},lab=(11.43,-G,"left"))
            W(pt(r,"2"),pt(sw,"2"))
    T("Limit switches CONFIRMED 2026-10-02, wired NC: C -> GND, NC -> 1k -> GIGA pin, NO unused.\n"
      "Closed at rest (pin LOW), open when pressed (pin HIGH, INPUT_PULLUP): fail-safe, a cut wire reads as pressed.\n"
      "Track 1: pin 25 = start/home, pin 23 = finish/end; DIR HIGH drives toward 23. Coils: A = black + green, B = red + blue.\n"
      "C19-C22 100nF on the GIGA side of each 1k: an RC filter (~0.1 ms) against motor noise on the long switch cables, and debounce.\n"
      "With INPUT_PULLUP (~40k) the pin rises in ~4 ms when a switch opens: fine for the firmware.",350.52,251.46)

def plates():
    BOX(10.16,149.86,137.16,269.24,"PRESSURE PLATES (A0 / A1)")
    for i,(xp,r,pp,c,net) in enumerate(((40.64,"R4","PP1","C6","PLATE1"),(91.44,"R5","PP2","C7","PLATE2")),1):
        y0=176.53
        P("Device:R_US",r,"10k",xp,y0,conns={"1":"pwr:+3V3"},lab="l")
        P("Device:R_Variable",pp,f"Plate {i} (Velostat)",xp,y0+15.24,conns={"2":"pwr:GND"},lab="l")
        P("Device:C",c,"100nF",xp+10.16,y0+7.62+3.81,conns={"2":"pwr:GND"},lab="r")
        n=(xp,y0+7.62); W(pt(r,"2"),pt(pp,"1")); J(*n); W(n,(xp+17.78,n[1])); J(xp+10.16,n[1]); LBL(net,xp+17.78,n[1])
    T("+3V3 -> 10k -> A0 / A1 -> plate -> GND. Stepping on the plate lowers\nits resistance, so the reading DROPS (press = below PRESSURE_THRESHOLD).\n"
      "3.3 V, never 5 V: GIGA analog pins are 3.3 V max.\nThe 100nF steadies the jumpy Velostat reading.",15.24,233.68)

def lcd():
    BOX(10.16,276.86,147.32,401.32,"LCD 16x2 (4-bit)")
    xl,yl=50.8,335.28
    P("Display_Character:RC1602A","DS1","16x2 LCD",xl,yl,conns={"1":"pwr:GND","2":"pwr:+5V","3":"LCD_V0","4":"LCD_RS","5":"~~~pwr:GND","6":"LCD_E",
        "7":"NC","8":"NC","9":"NC","10":"NC","11":"LCD_D4","12":"LCD_D5","13":"LCD_D6","14":"LCD_D7","15":"LCD_LED_A","16":"~~~~pwr:GND"},lab=(3.81,-21.59,"left"))
    P("Device:R_Potentiometer_US","RV1","10k contrast",xl+40.64,yl-6.35,conns={"1":"pwr:+5V","2":"LCD_V0","3":"pwr:GND"},lab="l")
    P("Device:R_US","R2","330R",xl+71.12,yl-6.35,conns={"1":"pwr:+5V","2":"LCD_LED_A"},lab="r")
    P("Device:C","C18","100nF 50V",xl+30.48,yl+22.86,conns={"1":"pwr:+5V","2":"pwr:GND"},lab="r")   # 5 V decoupling at the LCD: motor noise = garbage characters
    for i,n in enumerate(("LCD_V0","LCD_LED_A")):   # VO and A are power-input pins on the stock symbol: flag the nets that feed them
        x,y=106.68,365.76+i*0; x+=i*20.32; W((x,y),(x+G,y)); LBL(n,x+G,y); PWR("PWR_FLAG",x,y)
    T("RW -> GND (write only). D0-D3 unused in 4-bit mode.\nV0 contrast from RV1 (bench: fixed 12k). R2 limits the backlight.\nC18 100nF on +5V at the LCD: no garbage characters from motor noise.",15.24,375.92)

def audio():
    BOX(154.94,276.86,284.48,401.32,"AUDIO (MP3-TF-16P on Serial1)")
    xu,yu=246.38,330.2
    P("carnival:MP3_TF_16P","U5","MP3-TF-16P",xu,yu,conns={"1":"pwr:+5V^","2":"MP3_RX","3":"MP3_TX","4":"NC","5":"NC","6":"SPK_P","7":"~~~~pwr:GND","8":"SPK_N",
        "16":"NC","15":"NC","14":"NC","13":"NC","12":"NC","11":"NC","10":"pwr:GNDv","9":"NC"},lab=(0,-17.78,""))
    P("Device:R_US","R3","1k",182.88,304.8,rot=90,conns={"1":"UART1_TX","2":"MP3_RX"},lab="t")
    P("Device:R_US","R8","1k",182.88,317.5,rot=90,conns={"1":"UART1_RX","2":"MP3_TX"},lab="t")
    P("Device:C_Polarized","C16","100uF 10V",xu-7.62,yu+27.94,conns={"1":"pwr:+5V","2":"pwr:GND"},lab="l")   # the amp's current spikes
    P("Device:C","C17","100nF 50V",xu+2.54,yu+27.94,conns={"1":"pwr:+5V","2":"pwr:GND"},lab="r")
    P("Device:Speaker","LS1","Speaker 8R 3W",187.96,349.25,conns={"1":"SPK_P","2":"SPK_N"},lab=(5.08,-6.35,"left"))
    T("D1/TX0 -> 1k -> MP3 RX, MP3 TX -> 1k -> D0/RX0\n(1k protects the 3.3 V GIGA pins).\nC16 100uF + C17 100nF on +5V at U5: the amp pulls\ncurrent spikes; stops pops and brownout resets.",160.02,375.92)

def leds():
    BOX(292.1,276.86,414.02,401.32,"LED STRIPS (WS2812B)")
    for t,(ys,r,j,c,din) in enumerate(((304.8,"R1","J1","C4","STRIP_DIN"),(342.9,"R13","J2","C8","STRIP2_DIN")),1):
        xr,xj=314.96,345.44
        P("Device:R_US",r,"330R",xr,ys,rot=90,conns={"1":din},lab="t")
        P("Connector_Generic:Conn_01x03",j,f"Strip {t}: 29 LEDs",xj,ys,conns={"1":"pwr:+5V^","3":"pwr:GNDv"},lab=(2.54,-1.27,"left"))
        W(pt(r,"2"),pt(j,"2"))
        P("Device:C_Polarized",c,"1000uF 10V",xj+45.72,ys,conns={"1":"pwr:+5V","2":"pwr:GND"},lab="r")
    T("Strip 1 data D13, strip 2 data D12, each through 330R.\n+5V from the buck (never the GIGA 5V pin), 1000uF\nacross each strip input. 29 LEDs each (count is per build):\nfine at brightness 120; full white can pass the buck's 3 A.",297.18,372.11)

def debug_leds():
    BOX(12.7,15.24,190.5,104.14,"TROUBLESHOOTING LEDS (lit = that part is alive)")
    for i,(r,rv,d,dv,src) in enumerate((("R14","4.7k","D7","12V green","pwr:+12V"),("R15","1k","D8","5V green","pwr:+5V"),
            ("R16","470R","D9","3V3 green","pwr:+3V3"),("R17","4.7k","D10","VM1 yellow","VM1"),("R18","4.7k","D11","VM2 yellow","VM2"),
            ("R19","470R","D12","STATUS red","STATUS"),("R20","470R","D13","FAULT red","FAULT"))):
        x=30.48+i*22.86
        P("Device:R_US",r,rv,x,40.64,conns={"1":src},lab="r")
        P("Device:LED",d,dv,x,58.42,rot=90,conns={"1":"pwr:GND"},lab=(5.08,-1.27,"right"))   # a rotated symbol flips its fields: "right" reads left-aligned
        W(pt(r,"2"),pt(d,"2"))
    T("12V: after the fuse and the polarity diode. Dark = PSU off, switch off, fuse tripped (unplug 30 s) or a reversed plug.\n"
      "5V: the buck's output. Dark with 12V lit = buck dead, unset or unplugged (J6).   3V3: from the GIGA. Dark = GIGA not powered.\n"
      "VM1 / VM2: each driver's motor supply, after its JP3 / JP4 wire link. 12V lit but VM dark = that link is broken. Both also glow\n"
      "    when a carriage is pushed by hand (the motor generating): rev E.9 has no diode to block that back-feed.\n"
      "STATUS (D34) and FAULT (D36) belong to the firmware: pin HIGH = LED on. Suggested: STATUS blinks once a second\n"
      "    while the loop runs (a frozen sketch stops blinking), FAULT on for a homing timeout or a low A2 supply reading.",17.78,80.01)
    # plain-words note right under the VM1 / VM2 LEDs (text only, no net touched)
    T("VM1 / VM2 = each driver's motor power: the 12 V rail AFTER that driver's\n"
      "wire link JP3 / JP4 (pages 3 and 4). Tap it at the driver's VM pin.\n"
      "Tapping the 12 V rail directly also lights it, but then it can't show a dead diode.",97.5,73.0,1.27,True)

    # --- driver status LEDs (rev E.8). EN1/EN2 green: +3V3 -> 1k -> LED -> EN (EN is active-LOW, so lit = enabled).
    # DIAG1/DIAG2 red: DIAG -> 1k -> LED -> GND (lit = driver error). R21/R22 10k: EN -> +3V3 keeps the drivers off during boot.
    BOX(12.7,106.5,190.5,159.0,"DRIVER STATUS LEDS (rev E.8)")   # ends above the title block
    for i,(r,rv,d,dv,rsrc,lsrc) in enumerate((("R23","1k","D14","EN1 green","pwr:+3V3","EN1"),("R24","1k","D15","EN2 green","pwr:+3V3","EN2"),
            ("R25","1k","D16","DIAG1 red","DIAG1","pwr:GND"),("R26","1k","D17","DIAG2 red","DIAG2","pwr:GND"))):
        x=30.48+i*22.86
        P("Device:R_US",r,rv,x,121.92,conns={"1":rsrc},lab="r")
        P("Device:LED",d,dv,x,134.62,rot=90,conns={"1":lsrc},lab=(5.08,-1.27,"right"))
        W(pt(r,"2"),pt(d,"2"))
    for i,(r,net) in enumerate((("R21","EN1"),("R22","EN2")),4):     # pull-ups, same row, no LED
        P("Device:R_US",r,"10k",30.48+i*22.86,121.92,conns={"1":net,"2":"pwr:+3V3"},lab="r")
    T("EN1 / EN2 green: lit = that driver is enabled (EN is active-LOW). R21 / R22 (10k) hold EN at +3V3,\n"
      "so the drivers stay OFF while the GIGA boots.\n"
      "DIAG1 / DIAG2 red: the TMC2209 DIAG pin (17) = driver error (overtemp or shorted coil), latched until EN goes high.\n"
      "All three driver lights (VM yellow, EN green, DIAG red) are built on the motor-driver board B3, beside each driver.",17.78,151.0)

def controls():
    BOX(421.64,276.86,584.2,421.64,"CONTROLS (buttons to GND, INPUT_PULLUP)")
    for i,(sw,v) in enumerate((("SW1","FORWARD"),("SW2","STOP"),("SW3","SLOWER"),("SW4","FASTER"),("SW5","REVERSE"))):
        y=294.64+i*22.86
        P("Switch:SW_Push",sw,v,477.52,y,conns={"1":"~~~BTN_"+v,"2":"pwr:GNDv"},lab=(12.7,-1.27,"left"))
        c=f"C{23+i}"; xc=pt(sw,"1")[0]-2*G       # debounce + ESD on the line people touch
        P("Device:C",c,"100nF 50V",xc,y+6.35,conns={"2":"pwr:GND"},lab="r"); W((xc,y),pt(c,"1")); J(xc,y)
    T("Pressed = LOW. Pins 43 / 41 / 39 / 37 / 35 confirmed 2026-09-30.\nC23-C27 100nF on each button line: debounce + ESD (people touch these buttons).",426.72,411.48)

def header():
    T("CARNIVAL GAME - CLEAN SCHEMATIC (rev E.11)",15.24,13.97,3.0,True)
    T("Same parts, refs and connections as the full wiring diagram (full/), drawn the conventional way: each subsystem on its own page, "
      "the GIGA in the middle with only the pins in use.\n"
      "Wires join only inside a page. Between pages, a GLOBAL LABEL is the connection: every label with the same name is the same wire. "
      "+12V / +5V / +3V3 / GND symbols are the rails.\n"
      "Generated by generator/gen_clean.py and checked net-for-net against full/ (expected_full.json). Edit the generator, not this file.",15.24,20.32)
    T("BENCH NOTES 2026-10-02: limit switches confirmed, wired NC (signal on NC, C to GND; closed at rest, open when pressed = fail-safe). "
      "Pin 25 = start/home, pin 23 = finish/end; DIR HIGH drives toward 23.\n"
      "LED strips 1 and 2: 29 LEDs each. Not yet confirmed on hardware: EN 50/33, the A2 monitor, Track 2, LCD and MP3 pins. "
      "Confirmed 2026-09-30: buttons 35-43, Track 1 STEP 53 / DIR 51.\n"
      "Rev E.5 (2026-10-05): troubleshooting LEDs on page 12 (12V, 5V, 3V3, VM1, VM2, and STATUS D34 / FAULT D36 for the firmware).\n"
      "Rev E.6 (2026-10-06): 19 protection caps C9-C27 on the rails, drivers, MP3, LCD, limit and button lines. Why each one: page 2 (WHY THE CAPS).\n"
      "Rev E.7 (2026-11-03): driver DIAG LEDs on page 12: DIAG1 / DIAG2 red, and the EN pull-ups R21 / R22. EN1 moved D31 -> D50: D31 (PJ_3) is dead on the bench GIGA.\n"
      "Rev E.8 (2026-11-04): EN1 / EN2 green LEDs back (D14 / D15, 1k R23 / R24); all driver lights on the motor-driver board.\n"
      "Rev E.9 (2026-11-08): no diodes on hand. D3/D4 are wire links JP3/JP4; the P6KE18A clamps D5/D6 are gone (optional, add later).\n"
      "Rev E.10 (2026-11-17): EN1 D50 -> D44, EN2 D33 -> D46 (D33/D50 read LOW from a grounded EN wire, re-test showed them fine; dead GIGA pins: D10, D31, D52).\n"
      "Rev E.11 (2026-11-23): GIGA D18 (TX1) / D16 (TX2) -> driver 1 / 2 RX (PDN_UART), no resistor: firmware sets motor current + spreadCycle over UART, the Vref pot is ignored.",15.24,31.75)

PAGES=[("power","Power input & protection",power),("driver1","Motor driver 1",lambda: driver(1)),("driver2","Motor driver 2",lambda: driver(2)),
       ("motors","Motors + limit switches",motors),("buttons","Buttons",controls),("lcd","LCD 16x2",lcd),("leds","LED strips",leds),
       ("plates","Pressure plates",plates),("audio","Audio",audio),("giga","GIGA pins",giga),("debug","Troubleshooting LEDs",debug_leds)]
import re
_XY=re.compile(r'\((at|xy|start|end) (-?[\d.]+) (-?[\d.]+)')
def shift(items,dx,dy): return [_XY.sub(lambda m:f'({m[1]} {float(m[2])+dx:.2f} {float(m[3])+dy:.2f}',it) for it in items]

def build(OUT):
    # root = overview page (header notes + one sheet symbol per block); each block is its own A4 page
    global sh
    os.makedirs(OUT,exist_ok=True); K.OUT=OUT; K.PROJ=PROJ; root=str(uuid.uuid4())
    rs=Sheet("/"+root); rs.uuid=root; rs.tail='(sheet_instances (path "/" (page "1")))'; rs.paper="A3"; rs.date="2026-11-03"
    sh=rs; header()
    T("Each box is a page (double-click it in KiCad, or see the next PDF pages). Signals cross pages by GLOBAL LABEL name; rails by power symbol.",15.24,42.0,1.5,True)
    grid={"power":(20.32,60.96),"plates":(20.32,111.76),"buttons":(20.32,162.56),"lcd":(20.32,213.36),
          "giga":(160.02,111.76),"driver1":(299.72,60.96),"driver2":(299.72,96.52),"motors":(299.72,132.08),"leds":(299.72,172.72),"audio":(299.72,208.28),"debug":(160.02,208.28)}
    w,h=76.2,22.86
    for n,(name,title,fn) in enumerate(PAGES,2):
        su=str(uuid.uuid4()); x,y=grid[name]; hh=50.8 if name=="giga" else h
        sh=Sheet(f"/{root}/{su}"); sh.uuid=str(uuid.uuid4()); sh.tail=""; sh.paper="A4"; sh.date="2026-11-03"
        BOXES.clear(); fn(); bx=BOXES[0]
        sh.items=shift(sh.items,12.7-bx[1],15.24-bx[2])
        sh.write(f"{name}.kicad_sch",title,n,rev="E.11",c1=f"Clean schematic, page {n}: {title}")
        rs.items.append(f'(sheet (at {x:.2f} {y:.2f}) (size {w:.2f} {hh:.2f}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (stroke (width 0.25) (type solid)) (fill (color 255 255 225 1)) (uuid "{su}")'
            f'(property "Sheetname" "{n}  {title}" (at {x:.2f} {y-0.7:.2f} 0) (effects (font (size 1.8 1.8) (bold yes)) (justify left bottom)))'
            f'(property "Sheetfile" "{name}.kicad_sch" (at {x:.2f} {y+hh+0.6:.2f} 0) (effects (font (size 1.27 1.27)) (justify left top)))'
            f'(instances (project "{PROJ}" (path "/{root}" (page "{n}")))))')
    sh=rs
    arrows=[((96.52,72.39),(160.02,120.65)),((96.52,123.19),(160.02,128.27)),((96.52,173.99),(160.02,140.97)),((96.52,224.79),(160.02,151.13)),
            ((236.22,120.65),(299.72,72.39)),((236.22,125.73),(299.72,107.95)),((337.82,83.82),(337.82,96.52)),((337.82,119.38),(337.82,132.08)),
            ((236.22,151.13),(299.72,184.15)),((236.22,156.21),(299.72,219.71)),((236.22,140.97),(299.72,143.51))]
    for a,b in arrows:
        sh.items.append(f'(polyline (pts (xy {a[0]:.2f} {a[1]:.2f}) (xy {b[0]:.2f} {b[1]:.2f})) (stroke (width 0.4) (type default) (color 80 80 80 1)) (uuid {U()}))')
    T("+12V / +5V / +3V3 / GND come from page 2 (Power) and reach every page as power symbols.",20.32,262.89,1.5)
    rs.write(f"{PROJ}.kicad_sch","Clean schematic - overview",1,rev="E.11",c1="Clean schematic: same nets as the full wiring diagram, joined by name")
    open(os.path.join(OUT,f"{PROJ}.kicad_pro"),"w").write(json.dumps({"meta":{"filename":f"{PROJ}.kicad_pro","version":1}},indent=2))

if __name__=="__main__":
    build(sys.argv[1])
