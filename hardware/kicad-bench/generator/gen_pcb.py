# Shield PCB: plugs straight onto the GIGA's headers (like a Pi HAT), every off-board part on a connector.
# Run with KiCad's own Python (it has pcbnew):
#   /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen_pcb.py ../shield
# Nets come from expected_shield.json: the rev E.5 net list, frozen from expected_full.json at 2ea80f0, so a schematic
# rev (E.6 added C9-C27 with no footprints) cannot change the board until the shield is revised on purpose; pcb_map.json says which board
# pad stands for which schematic pin. Off-board parts (motors, switches, LCD, plates, PSU, buck) become connector pins.
import sys, os, json, pcbnew

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))
KI = "/Applications/KiCad/KiCad.app/Contents/SharedSupport"
FP = KI + "/footprints/"
MM = pcbnew.VECTOR2I_MM
IO = pcbnew.PCB_IO_KICAD_SEXPR()

# The GIGA uses the Mega 2560 header layout: KiCad's Arduino_Mega template has every header and hole in place.
board = pcbnew.LoadBoard(KI + "/template/Arduino_Mega/Arduino_Mega.kicad_pcb")
# template refs -> ours, so the header group reads as the GIGA
HDR = {"J1": "J101", "J3": "J102", "J5": "J103", "J2": "J104", "J4": "J105", "J6": "J106", "J7": "J107"}
for f in board.GetFootprints():
    r = f.GetReference()
    if r in HDR:
        f.SetReference(HDR[r]); f.SetValue({"J101": "GIGA power", "J102": "GIGA A0-A7", "J103": "GIGA A8-A15", "J104": "GIGA D8-D13",
                                             "J105": "GIGA D0-D7", "J106": "GIGA D14-D21", "J107": "GIGA D22-D53"}[HDR[r]])
    for p in f.Pads(): p.SetNetCode(0)

for d in board.GetDrawings():   # the template's Mega outline stays as a drawing: it shows where the GIGA sits
    if d.GetLayer() == pcbnew.Edge_Cuts: d.SetLayer(pcbnew.Dwgs_User)

GND_EXTRA = ["J101.7", "J104.4", "J107.1", "J107.2"]   # the GIGA's other GND pins, tied in

LIB = {"R": ("Resistor_SMD", "R_1206_3216Metric"), "C": ("Capacitor_SMD", "C_1206_3216Metric"),
       "CP6": ("Capacitor_THT", "CP_Radial_D6.3mm_P2.50mm"), "CP10": ("Capacitor_THT", "CP_Radial_D10.0mm_P5.00mm"),
       "SCH": ("Diode_THT", "D_DO-201AD_P5.08mm_Vertical_AnodeUp"), "TVS": ("Diode_THT", "D_DO-15_P3.81mm_Vertical_AnodeUp"),
       "PTC": ("Fuse", "Fuse_Bourns_MF-RG400"), "POT": ("Potentiometer_THT", "Potentiometer_Bourns_3266W_Vertical"),
       "SCREW2": ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal"),
       "SCREW4": ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal"),
       "LCD": ("Connector_PinSocket_2.54mm", "PinSocket_1x16_P2.54mm_Vertical"),
       "STEPSTICK": ("Module", "Pololu_Breakout-16_15.2x20.3mm"), "LED": ("LED_SMD", "LED_1206_3216Metric")}
for n in (2, 3, 4, 6): LIB[f"XH{n}"] = ("Connector_JST", f"JST_XH_B{n}B-XH-A_1x0{n}_P2.50mm_Vertical")

def mp3_footprint():
    # MP3-TF-16P / DFPlayer Mini: 2x8, 2.54 pitch, rows 18.0 mm apart (measured footprint, asitwouldseem/kicad-dfplayermini).
    # Pins 1-8 down the left (VCC first), 9-16 up the right, DIP style.
    f = pcbnew.FOOTPRINT(board); f.SetFPID(pcbnew.LIB_ID("carnival", "MP3_TF_16P"))
    for i in range(16):
        p = pcbnew.PAD(f); p.SetNumber(str(i + 1)); p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetShape(pcbnew.PAD_SHAPE_RECT if i == 0 else pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(MM(1.7, 1.7)); p.SetDrillSize(MM(1.0, 1.0)); p.SetLayerSet(pcbnew.PAD.PTHMask())
        p.SetPosition(MM(0, i * 2.54) if i < 8 else MM(18.0, (15 - i) * 2.54)); f.Add(p)
    for a, b in (((-1.0, -1.4), (19.0, -1.4)), ((19.0, -1.4), (19.0, 19.2)), ((19.0, 19.2), (-1.0, 19.2)), ((-1.0, 19.2), (-1.0, -1.4))):
        s = pcbnew.PCB_SHAPE(f); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(MM(*a)); s.SetEnd(MM(*b))
        s.SetLayer(pcbnew.F_SilkS); s.SetWidth(pcbnew.FromMM(0.15)); f.Add(s)
    return f

PARTS = {}
def place(ref, kind, value, x, y, rot=0):
    if kind == "MP3": f = mp3_footprint()
    else:
        lib, name = LIB[kind]; f = IO.FootprintLoad(FP + lib + ".pretty", name)
    f.SetReference(ref); f.SetValue(value); f.SetPosition(MM(x, y)); f.SetOrientationDegrees(rot)
    board.Add(f); PARTS[ref] = f
    if kind == "STEPSTICK":
        # Pololu pads: 1 top-left down to 8, 9 bottom-right up to 16. BTT TMC2209 order: DIR = 1 ... EN = 8 up the
        # left, VM = 9 ... GND = 16 down the right. Renumber so pad numbers are BTT's (EN and VM at the pad-1 end).
        for p in f.Pads():
            n = int(p.GetNumber()); p.SetNumber(str(9 - n if n <= 8 else 25 - n))
    if kind in ("STEPSTICK", "MP3"):   # the module plugs into two female 1x8 strips: show them, so they get ordered and soldered
        sockets(f, 12.7 if kind == "STEPSTICK" else 18.0)
    return f

SOCKET = "${KICAD10_3DMODEL_DIR}/Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x08_P2.54mm_Vertical.step"
def sockets(f, gap):
    f.Models().clear()
    for x in (0.0, gap):
        m = pcbnew.FP_3DMODEL(); m.m_Filename = SOCKET; m.m_Offset = pcbnew.VECTOR3D(x, 0, 0); f.Models().push_back(m)

exec(open(os.path.join(HERE, "pcb_layout.py")).read())   # place(...) calls: positions live apart from the logic

# --- nets -----------------------------------------------------------------------------------------------------
expected = json.load(open(os.path.join(HERE, "expected_shield.json")))
cmap = json.load(open(os.path.join(HERE, "pcb_map.json")))   # schematic "REF.PIN" -> board "REF.PIN" (gen_pcb_map.py)
def board_pad(sp):
    return tuple(cmap[sp].split(".", 1)) if sp in cmap else tuple(sp.split(".", 1))   # on-board parts keep their ref

def pad_of(ref, num):
    f = PARTS.get(ref) or board.FindFootprintByReference(ref)
    hits = [p for p in f.Pads() if p.GetNumber() == num]
    assert hits, (ref, num); return hits

NETS = {}
for net, pins in expected.items():
    ni = pcbnew.NETINFO_ITEM(board, net); board.Add(ni); NETS[net] = ni
    for sp in pins:
        for p in pad_of(*board_pad(sp)): p.SetNet(ni)
for rp in GND_EXTRA:
    for p in pad_of(*rp.split(".")): p.SetNet(NETS["GND"])

# --- net classes: wide copper where the amps are ----------------------------------------------------------------
ds = board.GetDesignSettings(); nsets = ds.m_NetSettings
def netclass(name, width, clearance, nets):
    nc = pcbnew.NETCLASS(name); nc.SetTrackWidth(pcbnew.FromMM(width)); nc.SetClearance(pcbnew.FromMM(clearance))
    nc.SetViaDiameter(pcbnew.FromMM(1.0 if width > 0.5 else 0.7)); nc.SetViaDrill(pcbnew.FromMM(0.5 if width > 0.5 else 0.35))
    nsets.SetNetclass(name, nc)
    for n in nets: nsets.SetNetclassPatternAssignment(n, name)
netclass("Power", 2.0, 0.3, ["+12V_IN", "+12V_SW", "+12V_F", "+12V"])
netclass("Power5V", 1.5, 0.3, ["+5V"])   # 2.0 mm cannot pass between XH pins; 1.5 mm still carries the 3 A buck
netclass("Motor", 1.0, 0.3, ["VM1", "VM2"] + [f"M{t}_{c}" for t in (1, 2) for c in ("A1", "A2", "B1", "B2")])
netclass("Ground", 0.5, 0.25, ["GND"])   # routed thin so every pin is joined; the pour (import_routes.py) carries the current
d = nsets.GetDefaultNetclass(); d.SetTrackWidth(pcbnew.FromMM(0.3)); d.SetClearance(pcbnew.FromMM(0.2))

# --- outline: the GIGA's footprint, extended 46.6 mm past the digital-header edge for drivers and power ---------------
X0, X1, Y0, Y1 = 99.92, 201.68, 0.0, 100.08
pts = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
for a, b in zip(pts, pts[1:] + pts[:1]):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(MM(*a)); s.SetEnd(MM(*b))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(pcbnew.FromMM(0.1)); board.Add(s)

def silk(x, y, t, sz, angle=0, left=False):
    s = pcbnew.PCB_TEXT(board); s.SetText(t); s.SetPosition(MM(x, y)); s.SetLayer(pcbnew.F_SilkS)
    s.SetTextSize(MM(sz, sz)); s.SetTextThickness(pcbnew.FromMM(sz * 0.15)); s.SetTextAngleDegrees(angle)
    if left: s.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(s)
for ref, (names, side) in PINLABELS.items():
    f = PARTS[ref]; body = f.GetBoundingBox(False)
    for i, name in enumerate(names, 1):
        x, y = (pcbnew.ToMM(v) for v in pad_of(ref, str(i))[0].GetPosition())
        if side == "right": silk(pcbnew.ToMM(body.GetRight()) + 0.6, y, name, 0.8, left=True)
        elif side == "below": silk(x, pcbnew.ToMM(body.GetBottom()) + 0.5 + 0.4 * len(name), name, 0.8, 90)
        else: silk(x, pcbnew.ToMM(body.GetTop()) - 0.5 - 0.4 * len(name), name, 0.8, 90)
for x, y, t, sz in TEXTS: silk(x, y, t, sz)
for r in HIDE_REFS: PARTS[r].Reference().SetVisible(False)
for r in ("D5", "D6"):   # rotated, the library's "A" mark lands on the body outline: move it clear
    for t in PARTS[r].GraphicalItems():
        if t.Type() == pcbnew.PCB_TEXT_T and t.GetText() == "A": t.Move(MM(-1.4, 0.6))

proj = os.path.join(OUT, "carnival_shield")
open(proj + ".kicad_dru", "w").write(
    '(version 1)\n(rule "GND pads are also routed, so one thermal spoke is enough"\n'
    '  (constraint min_resolved_spokes 1))\n')
board.SetFileName(proj + ".kicad_pcb")
pcbnew.SaveBoard(proj + ".kicad_pcb", board)
print("saved", proj + ".kicad_pcb", len(PARTS), "parts,", len(NETS), "nets")
