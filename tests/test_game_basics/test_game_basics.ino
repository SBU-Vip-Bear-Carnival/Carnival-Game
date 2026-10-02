#include <Arduino.h>
#include <LiquidCrystal.h>
#include <Adafruit_NeoPixel.h>
#include "config.h"
#include "track.h"
#include "inputs.h"
#include "ui.h"
#include "game.h"

void setup() { gameSetup(); }
void loop() { gameLoop(); }
