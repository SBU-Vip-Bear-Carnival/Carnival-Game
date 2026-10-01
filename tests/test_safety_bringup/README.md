# Safety bring-up (GIGA R1)

Checks the power and every input **before** anything moves. Open the Serial Monitor at 9600 and type:

| Key | What it does | What a pass looks like |
|---|---|---|
| `s` | Reads the 12 V supply through the A2 monitor | `Supply: 12.xx V  OK` |
| `p` | Streams both plate readings (any key stops) | ~3000-4000 standing off, drops below the threshold when stepped on |
| `i` | Prints each button / limit switch as you press it | every switch shows `pressed` then `released` |
| `1` / `2` | Jogs that track 400 steps, slowly | `Stopped after 400 steps: done` |

**A jog refuses to start** if the supply is out of range or any limit switch is already pressed, and **stops early** on the STOP button, its own limit switch, or the supply sagging under load (a brownout means the brick is too small). Run `s` with the motors still before you try `1`.

**Extra wiring this test needs:**
- **12 V monitor:** +12V → 100k → A2 → 10k → GND. It divides by 11, so a wrong 24 V brick still only puts 2.2 V on the pin.
- **EN pins 31 / 33 (proposed):** today EN is tied to GND, so the motors stay powered and the EN lines do nothing until they are rewired.

Limit pins 25/23 are guessed and 29/27 proposed; `PLATE_THRESHOLD` (2000) is a placeholder until it is measured with `p` on the real plates. GIGA-only (`analogReadResolution`), so it has no `mega` profile and CI skips it, like `test_track_homing`.

```bash
arduino-cli compile --fqbn arduino:mbed_giga:giga tests/test_safety_bringup
arduino-cli upload  --fqbn arduino:mbed_giga:giga -p /dev/cu.usbmodem101 tests/test_safety_bringup
```
