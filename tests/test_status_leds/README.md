# test_status_leds — bench check for the STATUS and FAULT LEDs

Flash it, then look at the two red LEDs: STATUS (D34) should blink slowly (1 s on, 1 s off), and FAULT (D36) should blink fast (150 ms on, 150 ms off).
A LED that stays dark means it is backwards (flip it) or its wire is in the wrong hole, so check the wire against schematic rev E.7 page 12.
Both stepper drivers stay off (EN high) the whole time, so nothing moves.
Serial Monitor at 9600 prints `status_leds: STATUS D34 slow, FAULT D36 fast, drivers off` once a second.
