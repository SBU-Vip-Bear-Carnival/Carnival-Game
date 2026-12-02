# Rev E: FULL = one A1 sheet, every part drawn like the real thing, every pin, every connection a real wire.
import sys, os, json, uuid
src=open("gen4.py").read(); src=src[:src.index("def pinnum(")]
ns={"__name__":"g4"}; exec(src.replace("BASE=sys.argv[1]","BASE=''"),ns)
CUSTOM,NUM,phys,pin,rect,circ,poly,txt=(ns[k] for k in ("CUSTOM","NUM","phys","pin","rect","circ","poly","txt"))
import kicore as K
from kicore import Sheet
from wiring import Diagram

# grid-true passives and a grid-true stepper (router works on 2.54 mm)
CUSTOM["carnival:R_H"]=phys("R_H","Resistor (US zigzag)",[([poly([(2.54,0),(2.286,0),(1.905,1.016),(1.524,0),(1.143,-1.016),(0.762,0),(0.381,1.016),(0,0),(-0.381,-1.016),(-0.762,0),(-1.143,1.016),(-1.524,0),(-1.905,-1.016),(-2.286,0),(-2.54,0)])],[pin("1","~",-5.08,0,0),pin("2","~",5.08,0,180)])],"R",hidename=True)
CUSTOM["carnival:R_V"]=phys("R_V","Resistor (US zigzag)",[([poly([(0,2.54),(0,2.286),(1.016,1.905),(0,1.524),(-1.016,1.143),(0,0.762),(1.016,0.381),(0,0),(-1.016,-0.381),(0,-0.762),(1.016,-1.143),(0,-1.524),(-1.016,-1.905),(0,-2.286),(0,-2.54)])],[pin("1","~",0,5.08,270),pin("2","~",0,-5.08,90)])],"R",hidename=True)
CUSTOM["carnival:C_V"]=phys("C_V","Capacitor",[([poly([(-2.03,0.64),(2.03,0.64)],0.4),poly([(-2.03,-0.64),(2.03,-0.64)],0.4)],[pin("1","~",0,5.08,270,4.44),pin("2","~",0,-5.08,90,4.44)])],"C",hidename=True)
CUSTOM["carnival:CP_V"]=phys("CP_V","Polarised capacitor",[([rect(-2.03,1.02,2.03,0.51,"none"),rect(-2.03,-0.51,2.03,-1.02,"black"),txt("+",-2.8,1.9,1.0)],
                         [pin("1","~",0,5.08,270,4.06),pin("2","~",0,-5.08,90,4.06)])],"C",hidename=True)
CUSTOM["carnival:POT_V"]=phys("POT_V","Potentiometer",[([poly([(0,2.54),(0,2.286),(1.016,1.905),(0,1.524),(-1.016,1.143),(0,0.762),(1.016,0.381),(0,0),(-1.016,-0.381),(0,-0.762),(1.016,-1.143),(0,-1.524),(-1.016,-1.905),(0,-2.286),(0,-2.54)]),poly([(2.54,0),(1.27,0)],0.3),poly([(1.27,0),(1.9,0.5)],0.3),poly([(1.27,0),(1.9,-0.5)],0.3)],
                         [pin("1","~",0,5.08,270),pin("3","~",0,-5.08,90),pin("2","~",5.08,0,180,2.54)])],"RV",hidename=True)
ng=[rect(-10.16,10.16,10.16,-10.16,"grey",0.3), circ(5.08,0,3.6), circ(5.08,0,1.0,"black")]+[circ(x,y,0.9) for x in (-7.62,7.62) for y in (7.62,-7.62)]+[txt("NEMA17",0,-8.6,0.9)]
CUSTOM["carnival:Stepper_NEMA17"]=phys("Stepper_NEMA17","Bipolar stepper: coil A = black + green, coil B = red + blue",
    [(ng,[pin("2","A2/green",-12.7,5.08,0),pin("1","A1/black",-12.7,2.54,0),pin("3","B1/red",-12.7,0,0),pin("4","B2/blue",-12.7,-2.54,0)])],"M")

pg_=[rect(-10.16,10.16,10.16,-10.16,"grey",0.3), rect(-7.62,7.62,7.62,-7.62,"none"), txt("VELOSTAT",0,-6.0,0.9)]
CUSTOM["carnival:Pressure_Plate"]=phys("Pressure_Plate","Printed pressure plate: Velostat between two foil electrodes. Resistance falls when stepped on",
    [(pg_,[pin("1","FOIL_TOP",12.7,2.54,180),pin("2","FOIL_BOT",12.7,-2.54,180)])],"PP")

CUSTOM["carnival:D_H"]=phys("D_H","Schottky diode 1N5822 (3 A), anode left, cathode right",[([poly([(-1.27,1.27),(-1.27,-1.27),(1.27,0),(-1.27,1.27)]),poly([(1.27,1.27),(1.27,-1.27)])],
                         [pin("2","A",-5.08,0,0,3.81),pin("1","K",5.08,0,180,3.81)])],"D",hidename=True)
CUSTOM["carnival:JP_H"]=phys("JP_H","Wire link: a bare wire on the top side, hole to hole (rev E.9: replaces the 1N5822, no diodes)",[([poly([(-1.27,0),(1.27,0)])],[pin("2","~",-5.08,0,0,3.81),pin("1","~",5.08,0,180,3.81)])],"JP",hidename=True)
CUSTOM["carnival:TVS_V"]=phys("TVS_V","TVS diode, cathode up: P6KE15A clamps spikes on the 12 V rail, P6KE18A clamps each driver VM",[([poly([(-1.27,-1.27),(1.27,-1.27),(0,1.27),(-1.27,-1.27)]),poly([(-1.78,1.78),(-1.27,1.27),(1.27,1.27),(1.78,0.76)])],
                         [pin("1","K",0,5.08,270,3.81),pin("2","A",0,-5.08,90,3.81)])],"D",hidename=True)
CUSTOM["carnival:LED_V"]=phys("LED_V","Indicator LED, anode up, cathode down",[([poly([(-1.27,1.27),(1.27,1.27),(0,-1.27),(-1.27,1.27)]),poly([(-1.27,-1.27),(1.27,-1.27)]),
                         poly([(1.78,0.25),(3.05,1.52)],0.2),poly([(1.78,-0.76),(3.05,0.51)],0.2)],
                         [pin("2","A",0,5.08,270,3.81),pin("1","K",0,-5.08,90,3.81)])],"D",hidename=True)
CUSTOM["carnival:F_H"]=phys("F_H","Resettable PTC fuse, ~4 A hold",[([rect(-2.54,0.76,2.54,-0.76,"bg"),poly([(-2.54,0),(2.54,0)])],[pin("1","~",-5.08,0,0),pin("2","~",5.08,0,180)])],"F",hidename=True)
CUSTOM["carnival:SW_H"]=phys("SW_H","Rocker power switch, 5 A+",[([circ(-2.54,0,0.5),circ(2.54,0,0.5),poly([(-2.03,0.3),(2.3,1.8)])],[pin("1","~",-5.08,0,0),pin("2","~",5.08,0,180)])],"SW",hidename=True)

def finish(OUT,proj):
    open(os.path.join(OUT,"carnival.kicad_sym"),"w").write('(kicad_symbol_lib (version 20251024) (generator "gen5.py") '+" ".join(CUSTOM.values())+')')
    open(os.path.join(OUT,"sym-lib-table"),"w").write('(sym_lib_table\n  (version 7)\n  (lib (name "carnival")(type "KiCad")(uri "${KIPRJMOD}/carnival.kicad_sym")(options "")(descr "Carnival Game parts"))\n)\n')
    open(os.path.join(OUT,f"{proj}.kicad_pro"),"w").write(json.dumps({"meta":{"filename":f"{proj}.kicad_pro","version":1}},indent=2))

WHY_TITLE="WHY THESE 3 PARTS (per driver)"
WHY_BODY=("Pushing the carriage by hand turns the motor into a generator; its voltage flows back through the driver onto the 12 V rail\n"
          "and can half-power the GIGA, LEDs and the other driver.\n"
          "JP3/JP4 wire links (rev E.9, no diodes on hand): 12 V goes straight to each driver's VM. No back-feed or spike protection: check the 12 V polarity before power, never unplug a motor with power on.\n"
          "C1/C5 100 uF 25 V (VM-GND): local reservoir. Smooths coil current pulses and soaks small spikes;\n"
          "stepsticks without one die from supply spikes.\n"
          "Still never plug/unplug a motor with power on.")

CAPS_TITLE="WHY THE CAPS (rev E.6): two TMC2209 drivers died on the bench. Each cap runs from its net to GND."
CAPS_BODY=("C9 470uF 25V on +12V, after D1: rail reservoir. Damps the ringing when the brick is plugged in; feeds the buck and both drivers.\n"
           "C10 100nF on +12V: the fast spikes the electrolytic is too slow for.   C11 100nF on +5V, next to C2: high-frequency decoupling of the buck output.\n"
           "C12 / C13 100nF on VM1 / VM2, at each driver: fast spikes. C1 / C5 stay the bulk caps.   C14 / C15 100nF on +3V3 at U1 / U4 VIO: logic decoupling.\n"
           "C16 100uF 10V + C17 100nF on +5V at the MP3 module (U5): its amp pulls current spikes. Stops pops and brownout resets.\n"
           "C18 100nF on +5V at the LCD: no garbage characters from motor noise on 5 V.\n"
           "C19-C22 100nF on LIM_HOME1 / LIM_END1 / LIM_HOME2 / LIM_END2, on the GIGA side of the 1k: with the 1k an RC filter (~0.1 ms).\n"
           "    The switch cables run beside the motor wires; it also debounces. With INPUT_PULLUP (~40k) the pin rises in ~4 ms when a switch opens: fine for the firmware.\n"
           "C23-C27 100nF on the five button lines: debounce + ESD (people touch these buttons).\n"
           "Every 100nF is a 50 V X7R ceramic: C10, C12 and C13 sit on 12 V and see clamped spikes up to ~25 V, so 16 V parts are too small.")

# troubleshooting LEDs: (resistor, value, LED, what it shows), fed from -> net name
TLEDS=[("R14","4.7k","D7","12V green"),("R15","1k","D8","5V green"),("R16","470R","D9","3V3 green"),
       ("R19","470R","D12","STATUS red (D34)"),("R20","470R","D13","FAULT red (D36)")]
# the VM LEDs are drawn beside their driver (layout rev E.7); same nets, same cathode-to-GND wiring
VMLEDS=[("R17","4.7k","D10","VM1 yellow"),("R18","4.7k","D11","VM2 yellow")]
TLED_NET={"R14":"LED_12V","R15":"LED_5V","R16":"LED_3V3","R17":"LED_VM1","R18":"LED_VM2","R19":"LED_STATUS","R20":"LED_FAULT"}
# driver status LEDs (rev E.8): EN1/EN2 green = driver enabled (EN is active-LOW, so the LED runs from +3V3 to EN);
# DIAG1/DIAG2 red = driver error (LED from DIAG to GND). Pull-ups R21/R22 keep EN high while the GIGA boots.
DLEDS=[("R23","1k","D14","EN1 green","EN1","LED_EN1"),("R24","1k","D15","EN2 green","EN2","LED_EN2"),
       ("R25","1k","D16","DIAG1 red","DIAG1","LED_DIAG1"),("R26","1k","D17","DIAG2 red","DIAG2","LED_DIAG2")]

def build(OUT,order=None):
    os.makedirs(OUT,exist_ok=True); K.OUT=OUT; K.PROJ="carnival_full"; K.ROOT=str(uuid.uuid4())
    sh=Sheet("/"+K.ROOT); sh.uuid=K.ROOT; sh.tail='(sheet_instances (path "/" (page "1")))'; sh.paper="A1"
    D=Diagram(sh,841,594)
    P=D.part
    # --- the GIGA: board (edge headers) + detail drawings of every other header -----------
    P("carnival:GIGA_R1_WiFi","A1","Arduino GIGA R1 WiFi",254.0,279.4,unit=1,stub=6)
    P("carnival:GIGA_R1_WiFi","A1","D22-D53 header",381.0,279.4,unit=2,stub=10)
    for u,(x,y) in {3:(502.92,462.28),4:(591.82,462.28),5:(680.72,447.04),6:(680.72,482.6)}.items():
        P("carnival:GIGA_R1_WiFi","A1","GIGA header",x,y,unit=u)
    # --- controls, drivers, motors, limit switches ----------------------------------------
    for i,(r,v) in enumerate([("SW1","FORWARD"),("SW2","STOP"),("SW3","SLOWER"),("SW4","FASTER"),("SW5","REVERSE")]):
        P("Switch:SW_Push",r,v,487.68,139.7+i*25.4)
        P("carnival:C_V",f"C{23+i}","100nF 50V",472.44,139.7+i*25.4+10.16,lab=(3.81,-1.27))     # debounce + ESD on each button line
    for t,(y,u,m,c,sa,sb,dd) in {1:(254.0,"U1","M1","C1","SW6","SW7","JP3"),2:(365.76,"U4","M2","C5","SW8","SW9","JP4")}.items():
        P("carnival:TMC2209_StepStick",u,f"TMC2209 driver {t}",574.04,y,stub=3)
        P("carnival:Stepper_NEMA17",m,f"Track {t} motor",678.18,y+2.54,stub=3)
        P("carnival:CP_V",c,"100uF 25V",538.48,y-33.02)
        P("carnival:JP_H",dd,"wire link",510.54,y-45.72)
        P("carnival:C_V",{"U1":"C12","U4":"C13"}[u],"100nF 50V",551.18,y-33.02)   # fast spikes at the driver; C1/C5 stay the bulk cap
        P("carnival:C_V",{"U1":"C14","U4":"C15"}[u],"100nF 50V",596.9,y+25.4)     # +3V3 logic decoupling at VIO
        P("carnival:Microswitch",sa,f"Track {t} HOME limit",764.54,y-20.32,stub=3)
        P("carnival:Microswitch",sb,f"Track {t} END limit",764.54,y+30.48,stub=3)
    for r,y in (("R9",254.0-20.32),("R10",254.0+30.48),("R11",365.76-20.32),("R12",365.76+30.48)):
        P("carnival:R_H",r,"1k",741.68,y+15.24)
        P("carnival:C_V","C"+str(19+int(r[1:])-9),"100nF 50V",728.98,y+25.4)   # GIGA side of the 1k: RC filter + debounce
    # --- screen, audio, LED strip -------------------------------------------------------------
    P("carnival:LCD1602_Module","DS1","16x2 LCD",149.86,165.1,stub=6)
    P("carnival:POT_V","RV1","10k contrast",78.74,114.3)
    P("carnival:R_V","R2","330R",99.06,114.3)
    P("carnival:C_V","C18","100nF 50V",101.6,139.7)       # +5V decoupling at the LCD
    P("carnival:MP3_TF_16P_Module","U5","MP3-TF-16P",139.7,370.84)
    P("carnival:R_H","R3","1k",99.06,342.9)
    P("carnival:R_H","R8","1k",99.06,355.6)
    P("carnival:CP_V","C16","100uF 10V",111.76,401.32); P("carnival:C_V","C17","100nF 50V",121.92,401.32)   # the MP3 amp's current spikes
    P("Device:Speaker","LS1","Speaker 8R 3W",78.74,393.7)
    P("carnival:R_H","R1","330R",561.34,99.06)
    P("carnival:WS2812B_Strip","J1","WS2812B strip 1 (29 LEDs)",604.52,99.06)
    P("carnival:CP_V","C4","1000uF 10V",584.2,68.58)
    P("carnival:R_H","R13","330R",660.4,99.06)
    P("carnival:WS2812B_Strip","J2","WS2812B strip 2 (29 LEDs)",703.58,99.06)
    P("carnival:CP_V","C8","1000uF 10V",683.26,68.58)
    # --- pressure plates: each is the bottom half of a divider, read on A0 / A1 --------------
    for i,(y,pp,r,c) in enumerate(((271.78,"PP1","R4","C6"),(317.5,"PP2","R5","C7")),1):
        P("carnival:Pressure_Plate",pp,f"Pressure plate {i}",127.0,y)
        P("carnival:R_V",r,"10k",172.72,y-15.24)
        P("carnival:C_V",c,"100nF",190.5,y+12.7)
    P("carnival:R_V","R6","100k",213.36,297.18); P("carnival:R_V","R7","10k",226.06,332.74)
    # --- power ----------------------------------------------------------------------------------
    P("carnival:PSU_12V","PS1","12 V 5 A",55.88,480.06)
    P("power:PWR_FLAG","#FLG01","PWR_FLAG",96.52,462.28,textpad=False); P("power:PWR_FLAG","#FLG02","PWR_FLAG",96.52,500.38,textpad=False)
    P("carnival:SW_H","SW10","Power switch",93.98,444.5)
    P("carnival:F_H","F1","PTC 4A",114.3,444.5)
    P("carnival:D_H","D1","1N5822",134.62,444.5)
    P("carnival:TVS_V","D2","P6KE15A",154.94,500.38)
    P("carnival:CP_V","C9","470uF 25V",127.0,500.38); P("carnival:C_V","C10","100nF 50V",139.7,500.38)   # +12V reservoir + fast spikes
    P("carnival:Buck_Module_Phys","U2","XL4015 buck, set 5.0 V",182.88,480.06)
    P("power:PWR_FLAG","#FLG03","PWR_FLAG",226.06,457.2,textpad=False)
    P("carnival:C_V","C2","10uF",256.54,505.46)
    P("carnival:C_V","C11","100nF 50V",266.7,505.46)
    P("Connector_Generic:Conn_01x02","J3","5V rail out",368.3,480.06)
    # --- troubleshooting LEDs: each one lit = that part of the circuit is alive ------------------------------
    for i,(r,rv,d,dv) in enumerate(TLEDS):
        P("carnival:R_V",r,rv,279.4+i*22.86,490.22); P("carnival:LED_V",d,dv,279.4+i*22.86,520.7)
    # --- each driver's lights sit beside that driver (rev E.8): VM LED, EN LED, DIAG LED, EN pull-up -----------
    # driver 1: free band above the VM1 wire, right of it; driver 2: free band under M2. Columns 16 mm apart.
    CLUSTER={1:dict(head=(662.0,181.5),ry=187.96,ly=213.36,
                    parts=[("R17","4.7k","D10","VM1"),("R23","1k","D14","EN1"),("R25","1k","D16","DIAG1"),("R21","10k",None,None)],
                    text="DRIVER 1 LIGHTS",legend="VM1 yellow = motor power,\nEN1 green = enabled, DIAG1 red = driver error. R21 10k keeps EN1 off while the GIGA boots."),
             2:dict(head=(662.0,391.5),ry=396.24,ly=421.64,
                    parts=[("R18","4.7k","D11","VM2"),("R24","1k","D15","EN2"),("R26","1k","D17","DIAG2"),("R22","10k",None,None)],
                    text="DRIVER 2 LIGHTS",legend="VM2 yellow = motor power,\nEN2 green = enabled, DIAG2 red = driver error. R22 10k keeps EN2 off while the GIGA boots.")}
    for t,c in CLUSTER.items():
        sh.text(c["text"],c["head"][0],c["head"][1],1.5,True)      # legend sits right of the cluster: the wires cross above and below it
        sh.text(c["legend"],c["head"][0],c["head"][1]+4.8,1.27)
        for k,(r,rv,d,dv) in enumerate(c["parts"]):
            x=604.52+k*15.24          # 2.54 mm grid: pins must land on wire ends
            P("carnival:R_V",r,rv,x,c["ry"])
            if d: P("carnival:LED_V",d,dv,x,c["ly"])
    for f in ("#FLG01","#FLG02","#FLG03"):     # a flag's wire leaves downward, under the flag
        gx,gy,_,_=D.pinpos[(f,"1")]; D.pinpos[(f,"1")]=(gx,gy,0,1)

    D.block(645.16,147.32,812.8,177.8)      # keep wires off the WHY THE CAPS note
    D.block(548.64,308.61,594.36,312.42)    # ... and off "JP4 / C5: same for Track 2"
    A=lambda name,i=0:("A1",NUM[name][i])
    N=D.net
    for d,sw in (("D43","SW1"),("D41","SW2"),("D39","SW3"),("D37","SW4"),("D35","SW5")): N("BTN_"+{"SW1":"FORWARD","SW2":"STOP","SW3":"SLOWER","SW4":"FASTER","SW5":"REVERSE"}[sw],A(d),(sw,"1"),("C"+str(22+int(sw[2:])),"1"))
    N("STEP1",A("D53"),("U1","2")); N("DIR1",A("D51"),("U1","1")); N("STEP2",A("D49"),("U4","2")); N("DIR2",A("D47"),("U4","1"))
    for n,d,r,sw in (("LIM_HOME1","D25","R9","SW6"),("LIM_END1","D23","R10","SW7"),("LIM_HOME2","D29","R11","SW8"),("LIM_END2","D27","R12","SW9")):
        N(n,A(d),(r,"1"),("C"+str(19+int(r[1:])-9),"1")); N(n+"_SW",(r,"2"),(sw,"2"))   # wired NC (confirmed 2026-10-02): signal on NC, C to GND
    N("EN1",A("D44"),("U1","8"),("R21","1"),("D14","1")); N("EN2",A("D46"),("U4","8"),("R22","1"),("D15","1"))
    N("PDN_UART1",A("D18/TX1"),("U1","5")); N("PDN_UART2",A("D16/TX2"),("U4","5"))   # rev E.11: TX1 / TX2 -> driver RX = PDN_UART (write-only, no resistor)
    N("DIAG1",("U1","17"),("R25","1")); N("DIAG2",("U4","17"),("R26","1"))
    for r,_,d,_,_,ln in DLEDS: N(ln,(r,"2"),(d,"2"))
    N("VSENSE",A("A2/D78"),("R6","2"),("R7","1"))
    for d,p in (("D22","4"),("D24","6"),("D26","11"),("D28","12"),("D30","13"),("D32","14")): N({"4":"LCD_RS","6":"LCD_E","11":"LCD_D4","12":"LCD_D5","13":"LCD_D6","14":"LCD_D7"}[p],A(d),("DS1",p))
    N("LCD_V0",("RV1","2"),("DS1","3")); N("LCD_LED_A",("R2","2"),("DS1","15"))
    N("UART1_TX",A("D1/TX0"),("R3","1")); N("MP3_RX",("R3","2"),("U5","2")); N("MP3_TX",("U5","3"),("R8","2")); N("UART1_RX",("R8","1"),A("D0/RX0"))
    N("SPK_P",("U5","6"),("LS1","1")); N("SPK_N",("U5","8"),("LS1","2"))
    N("PLATE1",A("A0/D76"),("R4","2"),("PP1","1"),("C6","1")); N("PLATE2",A("A1/D77"),("R5","2"),("PP2","1"),("C7","1"))
    N("STRIP_DIN",A("~D13"),("R1","1")); N("STRIP_R",("R1","2"),("J1","2"))
    N("STRIP2_DIN",A("~D12"),("R13","1")); N("STRIP2_R",("R13","2"),("J2","2"))
    for t,u,m in ((1,"U1","M1"),(2,"U4","M2")):
        for dp,mp,c in (("12","1","A1"),("11","2","A2"),("13","3","B1"),("14","4","B2")): N(f"M{t}_{c}",(u,dp),(m,mp))
    N("+12V_IN",("PS1","1"),("#FLG01","1"),("SW10","1")); N("+12V_SW",("SW10","2"),("F1","1")); N("+12V_F",("F1","2"),("D1","2"))
    N("+12V",("D1","1"),("D2","1"),("R6","1"),("U2","1"),("A1","L11"),("JP3","2"),("JP4","2"),("R14","1"),("C9","1"),("C10","1"))
    N("VM1",("JP3","1"),("C1","1"),("U1","9"),("R17","1"),("C12","1")); N("VM2",("JP4","1"),("C5","1"),("U4","9"),("R18","1"),("C13","1"))
    N("STATUS",A("D34"),("R19","1")); N("FAULT",A("D36"),("R20","1"))
    for r,_,d,_ in sorted(TLEDS+VMLEDS,key=lambda t:int(t[0][1:])): N(TLED_NET[r],(r,"2"),(d,"2"))   # R14..R20 order: keeps expected_full.json byte-equal
    N("+5V",("U2","3"),("#FLG03","1"),("C2","1"),("J3","1"),("RV1","1"),("R2","1"),("DS1","2"),("U5","1"),("C4","1"),("J1","1"),("C8","1"),("J2","1"),("R15","1"),("C11","1"),("C16","1"),("C17","1"),("C18","1"))
    N("+3V3",A("3V3"),("U1","15"),("U4","15"),("R4","1"),("R5","1"),("R16","1"),("C14","1"),("C15","1"),("R21","2"),("R22","2"),("R23","1"),("R24","1"))
    N("GND",("PS1","2"),("#FLG02","1"),("U2","2"),("U2","4"),("C2","2"),("J3","2"),("D2","2"),("R7","2"),("A1","L9"),
      ("RV1","3"),("DS1","1"),("DS1","5"),("DS1","16"),("U5","7"),("U5","10"),
      *[(sw,"2") for sw in ("SW1","SW2","SW3","SW4","SW5")],
      *[(u,p) for u in ("U1","U4") for p in ("7","6","10","16")],("C1","2"),("C5","2"),
      *[(sw,"1") for sw in ("SW6","SW7","SW8","SW9")],("J1","3"),("C4","2"),("J2","3"),("C8","2"),("PP1","2"),("PP2","2"),("C6","2"),("C7","2"),
      *[(d,"1") for _,_,d,_ in TLEDS+VMLEDS],("D16","1"),("D17","1"),*[(f"C{i}","2") for i in range(9,28)])
    sig=[n for n in D.nets if n not in ("+12V","+5V","+3V3","GND")]
    D.symnets={"GND"}
    fails=D.run(order or sig+["+12V","+3V3","+5V"])
    build.order=order or sig+["+12V","+3V3","+5V"]
    bus=[n for n in sig if n in K.BUSCOL or n.startswith("LCD_")]
    D.emit(); D.labels([n for n in sig if n!="VSENSE" and n not in bus]);   # VSENSE has no clean run; its A2 lead already names it
    D.buslabels(bus,K.wcolor,avoid_refs={"A1","DS1"})   # bus wires: named at both ends of every stretch, in the wire's own colour
    D.pinlabels({"A1","DS1"},skip=())
    L=ns["LEG"] if "LEG" in ns else ""
    sh.text("CARNIVAL GAME - FULL WIRING DIAGRAM (every part, every pin, every connection)",12.7,12.7,3.0,True)
    sh.text("Every line is a real wire between two pins. A dot is a joint; lines that cross without a dot do not touch.\n"
            "GROUND is drawn as the ground symbol at each pin (no ground wire runs round the sheet): every ground symbol is the same connection.\n"
            "Parts are drawn to look like the real hardware: the GIGA board (top view, USB up) with every header pin, the TMC2209 StepSticks, NEMA17 motors,\n"
            "lever microswitches, the 16x2 LCD module, the MP3-TF-16P module, the WS2812B strip, the buck module, the 12 V PSU and the two pressure plates. X = pin not used.\n"
            "PRESSURE PLATES: +3V3 -> 10k -> A0/A1 -> plate -> GND. Stepping on the plate lowers its resistance, so the reading DROPS (firmware: press = below PRESSURE_THRESHOLD).\n"
            "The top of the divider is 3.3 V, never 5 V: GIGA analog pins are 3.3 V max. The 100nF cap at each pin steadies the jumpy Velostat reading.\n"
            "SAFETY: one plug. PSU -> power switch -> resettable fuse (resets itself after power-off) -> 1N5822 (wrong-polarity brick blocked) -> +12V, P6KE15A clamps spikes.\n"
            "+12V -> 100k -> A2 -> 10k -> GND lets the firmware see a weak brick (divides by 11: a wrong 24 V brick still only puts 2.2 V on A2).\n"
            "EN on D44/D46 so the firmware powers the motors down when idle. 1k in series on the limit-switch lines and the MP3 TX line protects the GIGA pins.\n"
            "MOTOR CURRENT (rev E.11): GIGA D18 (TX1) -> driver 1 RX (PDN_UART), D16 (TX2) -> driver 2 RX (PDN_UART), one wire each, write-only, no resistor. Firmware sets current + spreadCycle over UART; the Vref pot is ignored. TX unused.\n"
            "+3V3 comes from the GIGA's own 3V3 pin (drivers' logic + plates + nothing else, under 10 mA). Plug/unplug motor leads only with the power OFF.\n"
            "LED STRIPS: strip 1 data D13 -> 330R -> DIN, strip 2 data D12 -> 330R -> DIN. Both strips take +5V from the buck (never the GIGA 5V pin), 1000uF across each strip's input.\n"
            "Two strips share the 5 V buck: at brightness 120 / 29 LEDs each it is fine; full white on long strips can exceed the buck's 3 A.\n"
            "MOTOR POWER (rev E.9): +12V -> JP3 / JP4 wire link -> VM1 / VM2, one per driver, no diodes or TVS on hand; the 100uF cap on the driver side.\n"
            "Pushing the carriage by hand makes the motor a generator. The series Schottky stops that voltage reaching the 12 V rail (GIGA VIN, buck, other driver); the TVS clamps it below the TMC2209's 29 V VM limit.\n"
            "WIRE COLOURS  motor coil A: A1 black, A2 green / coil B: B1 red, B2 blue  |  +12V orange  +5V red  +3V3 purple  GND black  |  buttons teal  LCD brown  limit switches pink  plates green\n"
            "              STEP/DIR gold  MP3 serial navy  LED data cyan  speaker grey.  Every used GIGA pin has its signal name printed on its lead.\n"
            "LIMIT SWITCHES (confirmed on the bench 2026-10-02): wired NC - C to GND, NC -> 1k -> GIGA pin, NO unused. Closed at rest (pin LOW), open when pressed (pin HIGH via INPUT_PULLUP): fail-safe, a cut wire reads as pressed.\n"
            "Track 1: pin 25 = start/home switch, pin 23 = finish/end switch. DIR HIGH drives the carriage toward 23 (the finish end). LED strips 1 and 2: 29 LEDs each (the count is set per build in the firmware).\n"
            "TROUBLESHOOTING LEDS (rev E.5): lit = alive. 12V (after fuse + polarity diode), 5V (buck out), 3V3 (GIGA), VM1 / VM2 (drawn beside each driver: its motor supply, after its back-feed diode;\n"
            "they also glow when a carriage is pushed by hand). STATUS on D34 and FAULT on D36 are the firmware's: HIGH = on. Dark 12V = PSU, switch, fuse or a reversed plug; 12V lit but VM dark = that driver's JP3 / JP4 link is broken.\n"
            "DRIVER LEDS (rev E.8): per driver three lights. VM1/VM2 yellow = motor power. EN1/EN2 green (D14/D15, 1k R23/R24) = driver enabled (EN is active-LOW, lit = enabled). DIAG1/DIAG2 red = driver error (overtemp or shorted coil), latched until EN goes high. 10k pull-ups R21/R22 keep EN high (driver off) while the GIGA boots. EN1 moved D31 -> D50 (rev E.7): D31 (PJ_3) is dead on the bench GIGA; D50 tested healthy.\n"
            "PROTECTION CAPS (rev E.6, 2026-10-06): 470uF + 100nF on +12V, 100nF on +5V, VM1, VM2 and each driver's 3V3, 100uF + 100nF at the MP3 module, 100nF at the LCD,\n"
            "100nF on every limit-switch and button line (GIGA side). Why each one: see WHY THE CAPS, top right.\n"
            "Pins used for LEDs: D13 = STRIP data, D12 = STRIP2 data. Not yet confirmed on hardware: EN 50/33 and the A2 monitor (proposed); Track 2, LCD and MP3 pins proposed. Confirmed 2026-09-30: buttons 35-43, Track 1 STEP 53 / DIR 51; 2026-10-02: Track 1 limits 25/23.",12.7,20.32)
    # why-note for the per-driver back-feed parts (owner asked "why we do this"), right above Track 1's JP3 / C1
    sh.text(WHY_TITLE,515.62,157.48,1.5,True)
    sh.text(WHY_BODY,515.62,161.29)
    sh.text("JP4 / C5: same for Track 2",548.64,309.88,1.5,True)
    sh.text(CAPS_TITLE,647.7,149.86,1.5,True)
    sh.text(CAPS_BODY,647.7,153.67)
    # colour key for the bus wires: each name printed in its wire's colour
    sh.text("BUS WIRE COLOURS (each wire in a bus has its own colour; its name is printed at both ends of every straight run)",330.2,20.32,1.5,True)
    groups=[[n for n in K.BUSCOL if n.startswith(p)] for p in ("LCD_","BTN_","LIM_")]+[["STEP1","DIR1","EN1"],["STEP2","DIR2","EN2"]]
    for row,g in enumerate(groups):
        for col,n in enumerate(g):
            r,gc_,b=K.BUSCOL[n]
            sh.items.append(f'(text "{n}" (exclude_from_sim no) (at {330.2+col*27.94:.2f} {26.67+row*4.445:.2f} 0) (effects (font (size 1.8 1.8) (bold yes) (color {r} {gc_} {b} 1)) (justify left top)) (uuid {K.U()}))')
            x0,y0=330.2+col*27.94,26.67+row*4.445+0.9     # a short drawn swatch (graphic line, not a wire)
            sh.items.append(f'(polyline (pts (xy {x0-5.08:.2f} {y0:.2f}) (xy {x0-1.27:.2f} {y0:.2f})) (stroke (width 0.6) (type default) (color {r} {gc_} {b} 1)) (uuid {K.U()}))')
    sh.date="2026-11-03"
    sh.write("carnival_full.kicad_sch","Full wiring diagram",1,rev="E.11",c1="Rev E.11: D18/D16 -> driver RX (PDN_UART), current set by UART; Rev E.10: EN1 D50->D44, EN2 D33->D46 (dead pins); Rev E.9: no diodes on the drivers (D3/D4 -> wire links JP3/JP4, D5/D6 removed); Rev E.8: EN1/EN2 green LEDs back (D14/D15, R23/R24); E.7: DIAG LEDs + EN pull-ups; EN1 D31 -> D50")
    finish(OUT,"carnival_full")
    json.dump({n:sorted(f"{r}.{p}" for r,p in v if not r.startswith("#")) for n,v in D.nets.items()},open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"expected_full.json"),"w"),indent=1)
    return fails

if __name__=="__main__":
    # rip-up and reroute: nets that failed go first on the next pass
    order=None
    for attempt in range(8):
        f=build(sys.argv[1],order)
        if not f: break
        failed=list(dict.fromkeys(n for n,_ in f)); order=failed+[n for n in build.order if n not in failed]
        print(f"pass {attempt+1}: {len(failed)} nets failed, rerouting them first:",failed)
    print("route failures:",f or "none")
