# Where every part sits (mm, KiCad Arduino_Mega template frame: GIGA spans y 46.6-100.1, the extension y 0-46.6).
# Row along the top edge: everything with a wire to the cabinet.
place("J4", "SCREW2", "12V IN", 108.3, 5.5, 180)      # 180: wire openings face the board edge
place("J5", "SCREW2", "POWER SWITCH", 119.8, 5.5, 180)
place("J6", "SCREW4", "BUCK 12V>5V", 141.2, 5.5, 180)
place("J3", "XH2", "5V OUT", 147.5, 5.0)
place("J1", "XH3", "LED STRIP 1", 155.9, 5.0)
place("J2", "XH3", "LED STRIP 2", 166.8, 5.0)
place("J7", "XH4", "MOTOR 1", 177.7, 5.0)
place("J8", "XH4", "MOTOR 2", 191.1, 5.0)
# Power path: switch -> PTC -> reverse-polarity Schottky -> +12V, TVS across it, VIN sense divider.
place("F1", "PTC", "MF-RG400 (4A hold)", 104.0, 25.0)
place("D1", "SCH", "1N5822", 116.0, 25.0)
place("D2", "TVS", "P6KE15A", 126.0, 25.0)
place("R6", "R", "100k", 106.0, 31.0)
place("R7", "R", "10k", 106.0, 34.5)
place("C2", "C", "10uF 25V", 139.0, 22.0)
place("C4", "CP10", "1000uF 10V", 113.0, 36.0)
place("C8", "CP10", "1000uF 10V", 127.0, 36.0)
place("R1", "R", "330R", 138.0, 30.0)
place("R13", "R", "330R", 138.0, 35.0)
# Drivers, each with its back-feed Schottky, VM TVS and 100uF right beside VM.
place("U1", "STEPSTICK", "TMC2209 driver 1", 150.0, 17.0)
place("U4", "STEPSTICK", "TMC2209 driver 2", 177.0, 17.0)
place("D3", "SCH", "1N5822", 170.0, 17.0, 270)
place("D5", "TVS", "P6KE18A", 170.0, 26.5, 270)
place("C1", "CP6", "100uF 25V", 170.0, 37.0, 270)
place("D4", "SCH", "1N5822", 197.5, 17.0, 270)
place("D6", "TVS", "P6KE18A", 197.5, 26.5, 270)
place("C5", "CP6", "100uF 25V", 197.5, 37.0, 270)
# Over the GIGA: panel, plates, MP3, LCD, limit switches.
place("J11", "XH6", "BUTTONS", 104.0, 55.0, 270)
place("J13", "XH4", "PLATES", 104.0, 74.0, 270)
place("R4", "R", "10k", 115.0, 76.0, 90)
place("R5", "R", "10k", 115.0, 83.0, 90)
place("C6", "C", "100nF", 119.0, 76.0, 90)
place("C7", "C", "100nF", 119.0, 83.0, 90)
place("U5", "MP3", "MP3-TF-16P", 124.0, 56.0)
place("R3", "R", "1k", 147.0, 57.0)
place("R8", "R", "1k", 147.0, 61.0)
place("J14", "XH2", "SPEAKER", 147.0, 70.0)
place("J12", "LCD", "16x2 LCD", 120.0, 91.0, 90)
place("RV1", "POT", "10k contrast", 128.0, 84.0)
place("R2", "R", "330R", 149.0, 87.0)
place("J9", "XH4", "LIMITS 1", 172.0, 60.0)
place("J10", "XH4", "LIMITS 2", 172.0, 82.0)
place("R9", "R", "1k", 186.0, 60.0, 90)
place("R10", "R", "1k", 189.5, 60.0, 90)
place("R11", "R", "1k", 186.0, 84.0, 90)
place("R12", "R", "1k", 189.5, 84.0, 90)


# Troubleshooting LEDs, one row each in the open middle of the board: LED (cathode left, to GND), resistor, label.
DEBUG_LEDS = [("D7", "R14", "4.7k", "12V", "green"), ("D8", "R15", "1k", "5V", "green"), ("D9", "R16", "470R", "3V3", "green"),
              ("D10", "R17", "4.7k", "VM1", "yellow"), ("D11", "R18", "4.7k", "VM2", "yellow"),
              ("D12", "R19", "470R", "STATUS", "red"), ("D13", "R20", "470R", "FAULT", "red")]   # STATUS = D34, FAULT = D36
VM_R = {"R17": (174.5, 43.0), "R18": (197.5, 43.0)}
for i, (d, r, rv, what, colour) in enumerate(DEBUG_LEDS):
    place(d, "LED", f"{colour} LED", 155.5, 71.0 + i * 2.6)
    if r in VM_R: place(r, "R", rv, *VM_R[r])   # fed from VM: sits by its driver, so only a thin trace crosses the board
    else: place(r, "R", rv, 160.1, 71.0 + i * 2.6, 180)

# Pin names printed beside each connector pin: (names in pad order, where).
PINLABELS = {
    "J4": (["+12V", "GND"], "below"), "J5": (["SW OUT", "PSU+"], "below"),
    "J6": (["IN+", "IN-", "OUT+", "OUT-"], "below"),
    "J3": (["+5V", "GND"], "below"), "J1": (["+5V", "DIN", "GND"], "below"), "J2": (["+5V", "DIN", "GND"], "below"),
    "J7": (["BLK", "GRN", "RED", "BLU"], "below"), "J8": (["BLK", "GRN", "RED", "BLU"], "below"),
    "J9": (["HOME", "GND", "END", "GND"], "above"), "J10": (["HOME", "GND", "END", "GND"], "above"),
    "J11": (["FWD", "STOP", "SLOWER", "FASTER", "REV", "GND"], "right"),
    "J13": (["PLATE1", "GND", "PLATE2", "GND"], "right"), "J14": (["SPK+", "SPK-"], "above"),
}
HIDE_REFS = {*[d for d, *_ in DEBUG_LEDS], *[r for _, r, *_ in DEBUG_LEDS], "J1", "J2", "J3", "J4", "J5", "J6", "J7", "J8", "J9", "J10", "J11", "J12", "J13", "J14", "U5"}   # their titles carry the ref
# Free text: (x, y, text, size)
TEXTS = [
    (105.8, 18.0, "J4 12V IN", 1.0), (117.3, 18.0, "J5 POWER SW", 1.0), (133.6, 18.0, "J6 BUCK 12V > 5V", 1.0),
    (148.75, 13.0, "J3 5V", 0.8), (158.4, 13.0, "J1 LEDS 1", 0.8), (169.3, 13.0, "J2 LEDS 2", 0.8),
    (181.45, 13.0, "J7 MOTOR 1", 0.8), (194.85, 13.0, "J8 MOTOR 2", 0.8),
    (156.4, 40.0, "DRIVER 1 (EN/VM end up)", 0.9), (183.4, 40.0, "DRIVER 2 (EN/VM end up)", 0.9),
    (175.8, 65.5, "J9 TRACK 1 LIMITS", 0.9), (175.8, 87.5, "J10 TRACK 2 LIMITS", 0.9),
    (116.0, 53.5, "J11 BUTTONS", 0.9), (116.0, 72.5, "J13 PLATES", 0.9),
    (133.0, 79.0, "U5 MP3-TF-16P (SD card out)", 0.9), (148.25, 74.5, "J14 SPEAKER", 0.8), (138.0, 88.0, "J12 LCD, pin1 VSS", 0.9),
    (160.0, 68.2, "DEBUG LEDS", 0.8),
    *[(162.6 + 0.32 * len(what), 71.0 + i * 2.6, what, 0.8) for i, (_, _, _, what, _) in enumerate(DEBUG_LEDS)],
    (141.0, 44.5, "CARNIVAL GAME GIGA SHIELD rev A  -  12 V in, motors unplugged only with power off", 0.9),
]
