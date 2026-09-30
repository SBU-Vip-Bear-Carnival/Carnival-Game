# Carnival Game schematics (GIGA R1 WiFi, two tracks)

Two versions of the same wiring:

| Folder | What it is |
|---|---|
| `full/` | 11 pages. Page 1 is the master: buttons / screen / audio -> GIGA -> motor driver -> motor, with limit switches reporting back. Every other page is one subsystem. The GIGA is drawn as the real board with **every header pin** (from Arduino's ABX00063 full pinout). The StepStick, LCD, MP3 module, buck, stepper and microswitches are drawn to look like the real parts. Driver 1/2 and Track 1/2 are one page each, used twice. |
| `simplified/` | One page, only the pins in use. Same connections as `full/`. |

Open `full/carnival_full.kicad_pro` or `simplified/carnival_simple.kicad_pro` in KiCad 10. PDFs sit next to them.

**Wire colours:** motor coil A = black (A1) + green (A2), coil B = red (B1) + blue (B2), from the team's wiring table. +12V orange, +5V red, +3V3 purple, GND black.

**Pins not yet confirmed on hardware:** Track 1 limits 25/23 (guessed), Track 2 STEP 49 / DIR 47 / limits 29/27, LCD 22-32 (even), MP3 on Serial1 D0/D1. Confirmed on the bench 2026-09-30: buttons 35-43, Track 1 STEP 53 / DIR 51.

## generator/

The schematics are generated. `python3 gen4.py <outdir>` rebuilds both versions. `checknets.py` compares an exported netlist against the intended connection list:

```bash
kicad-cli sch export netlist --format kicadxml -o full.xml full/carnival_full.kicad_sch
python3 generator/checknets.py full.xml full    # needs num.json, which gen4.py's GIGA section produces
```

If you edit a schematic by hand in KiCad, the generator will overwrite that edit. Pick one or the other.
