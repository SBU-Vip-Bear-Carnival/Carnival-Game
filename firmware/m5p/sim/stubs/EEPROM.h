#pragma once
#include "Arduino.h"
// STM32duino's flash-emulated EEPROM (one 2 KB page), buffered API only: eeprom_write_byte() and EEPROM.put() erase the
// page for every byte, so the sim has neither. A flush is one page erase: the CPU stalls on the flash, interrupts or not.
inline uint8_t g_flash[2048], g_ebuf[2048];
inline int g_flashErases;
const unsigned FLASH_ERASE_US = 30000;
inline void eeprom_buffer_fill() { memcpy(g_ebuf, g_flash, sizeof g_ebuf); }
inline uint8_t eeprom_buffered_read_byte(uint32_t pos) { return g_ebuf[pos]; }
inline void eeprom_buffered_write_byte(uint32_t pos, uint8_t v) { g_ebuf[pos] = v; }
inline void eeprom_buffer_flush() {
  g_flashErases++;
  noInterrupts();
  advance(FLASH_ERASE_US);
  interrupts();
  memcpy(g_flash, g_ebuf, sizeof g_flash);
}
