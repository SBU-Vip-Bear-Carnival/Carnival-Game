#pragma once
// Light shows (the GIGA's game/lights.h) on two WS2812B strips (RGB1 PC11, RGB2 PC14, 35 LEDs each, 330R in each DIN), one per
// track, drawn from the game's own variables (the Lights Uno got them a line at a time over serial). LED 5 is at HOME and
// LED 34 at END. The first STATUS_LEDS LEDs show the track's state (statusLeds()); the shows run on the rest. HOME is the
// start, nearest the player; the LED beyond each end is
// a marker: the start in the difficulty colour (default LEDs: that is a status LED, so it is not drawn), and
// the gold goal, which is the END LED and the ones before it.
// Each frame is drawn fresh from the game state and the clock, so nothing here blocks or needs resetting.
// Carnival bulbs: bright, saturated colours on black (a dim wash turns blotchy at the low brightness
// of a bench), soft anti-aliased blobs that glide, layers blended with over() so overlaps keep their
// colour. White only in the staff tests.
// Flash-safe, because many players have epilepsy: <= 3 flashes in any second (the shows aim for 2),
// no full-strip on/off, no red strobing, sparkles fade in and out. firmware/m5p/sim checkFlashSafe() checks every show.

const int LED_COUNT = 35, STATUS_LEDS = 5;
const long TRACK_STEPS_BENCH = 33650;   // places the carriage until the track has been measured
const unsigned long HURRY_MS = 500, LED_FRAME_MS = 25;

// The light-show knobs (the GIGA's anim.h), fixed at their defaults.
#define X(g, n, group, label, type, lo, hi, def) A_##g##_##n,
enum {
#include "anim_table.h"
  A_N };
#undef X
#define X(g, n, group, label, type, lo, hi, def) def,
const uint16_t anim[A_N] = {
#include "anim_table.h"
};
#undef X
float pct(int i) { return anim[i] / 100.0f; }
#define LEVEL_HUE (anim + A_level_easy)   // Easy..Super
#define CHUNK_HUE (anim + A_paint_c1)     // the 5 stretches

Adafruit_NeoPixel strips[2] = {{LED_COUNT, PC11, NEO_GRB + NEO_KHZ800}, {LED_COUNT, PC14, NEO_GRB + NEO_KHZ800}};   // RGB1, RGB2
const uint16_t GOLD = 7500, AMBER = 8500, BLUE = 43690, GREEN = 21845;   // the knobs' hues: anim_table.h
const uint16_t TEST_HUE[3] = {0, GREEN, BLUE};   // the light test: red, green, blue
float fb[LED_COUNT][3];   // the frame being drawn: linear light, scaled and rounded in push()

// Hue h (0-65535) at intensity k (0-1, linear light) on LED i. A lower sat is paler; 0 = white.
// over() moves the LED toward it by alpha a, so layers keep their colour; add() brightens (a hot core).
void mix(int i, uint16_t h, float k, float a, uint8_t sat, bool brighten) {
  if (i < 0 || i >= LED_COUNT || a <= 0) return;
  uint32_t c = Adafruit_NeoPixel::gamma32(Adafruit_NeoPixel::ColorHSV(h, sat, 255));
  for (int j = 0; j < 3; j++) {
    float v = (c >> (16 - 8 * j) & 255) * k;
    fb[i][j] = brighten ? fb[i][j] + v : fb[i][j] + (v - fb[i][j]) * fminf(a, 1);
  }
}
void over(int i, uint16_t h, float k, float a = 1, uint8_t sat = 255) { mix(i, h, k, a, sat, false); }   // k = 0: dark
void add(int i, uint16_t h, float k, uint8_t sat = 255) { mix(i, h, k, 1, sat, true); }
float wave(float x) { return 0.5f - 0.5f * cosf(2 * PI * x); }      // 0 -> 1 -> 0 smoothly, period 1
float bump(float x) { return x > 0 && x < 1 ? sinf(PI * x) : 0; }   // fade in and out over 0..1
float unit(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
float slow() { return cfg.calm ? 0.5f : 1; }   // Calm: the same shows at half speed
uint32_t hash(uint32_t x) {
  x ^= x >> 16; x *= 0x7feb352dUL; x ^= x >> 15; x *= 0x846ca68bUL;
  return x ^ (x >> 16);
}

int along(int s, int i) { return i - STATUS_LEDS; }               // LEDs from HOME
int spanOf(int s) { return along(s, LED_COUNT - 1); }
int ledOf(int s, int a) { return STATUS_LEDS + a; }               // the LED a LEDs from HOME
float carriageAt(int s) {   // the carriage in LEDs from HOME, a float so it glides
  long m = tracks[s].maxPos > 0 ? tracks[s].maxPos : TRACK_STEPS_BENCH, p = tracks[s].pos;
  return (p < 0 ? 0 : p > m ? m : p) * (float)spanOf(s) / m;
}
int chunkAt(long pos, long span) {   // which press's stretch of the track
  long c = span > 0 ? pos * cfg.winPresses / span : 0;
  return c < 0 ? 0 : c >= cfg.winPresses ? cfg.winPresses - 1 : (int)c;
}
uint16_t chunkHue(int c) {   // red, orange, yellow, green, violet spread over the presses to win
  float x = c * 4.0f / (cfg.winPresses - 1);
  int a = x >= 4 ? 3 : (int)x;
  return CHUNK_HUE[a] + (int)(((long)CHUNK_HUE[a + 1] - CHUNK_HUE[a]) * (x - a));   // long: the Uno's int is 16 bits
}

// A soft blob `w` LEDs wide (cosine profile), centred `p` LEDs from HOME. hot: a pale core that adds light.
void blob(int s, float p, float w, uint16_t h, float k, uint8_t sat = 255, bool hot = false) {
  for (int a = (int)ceilf(p - w / 2); k > 0 && a <= (int)floorf(p + w / 2); a++) {
    float f = 0.5f + 0.5f * cosf(PI * (a - p) / (w / 2));
    if (hot) add(ledOf(s, a), h, k * f, sat); else over(ledOf(s, a), h, k, f, sat);
  }
}
// A comet moving toward `dir` (1 = END, -1 = HOME): a head `head` LEDs from HOME with a pale hot core (`core` strong, 0 = none),
// and a tail of len LEDs behind it fading out, its hue shifting by `spread` along the tail.
void comet(int s, float head, int dir, float len, uint16_t h, float k, uint16_t spread = 0, float core = 0.6f) {
  float end = head - dir * len;
  for (int a = (int)floorf(fminf(head, end)) - 1; a <= (int)ceilf(fmaxf(head, end)) + 1; a++) {
    float d = (head - a) * dir;   // LEDs behind the head; < 0: ahead of it, a 1 LED soft edge
    if (d < len && d > -1) over(ledOf(s, a), h + (int)(spread * d / len), k, d < 0 ? 1 + d : 1 - d / len);
  }
  blob(s, head, 2.5f, h, k * core, 110, true);
}
void beacon(int s, float at, uint16_t h, float k) {   // "you are here": a soft 3-LED blob with a hot core
  blob(s, at, 3, h, k);
  blob(s, at, 1.6f, h, k * 0.5f, 110, true);
}
void rainbow(int s, float ph, float k) {   // the whole track, one spectrum, ph spectra along toward END
  for (int i = 0; i < LED_COUNT; i++) over(i, (int32_t)((along(s, i) / (float)(spanOf(s) + 1) - ph) * 65536), k);
}
void paint(int s, float at, unsigned long now) {   // the progress: HOME up to the carriage, one hue per stretch
  unsigned long age = now - pressMs[s];            // with a ripple flowing toward the carriage; a new stretch flares
  int newest = chunkAt(fwdTarget[s] - 1, tracks[s].maxPos);
  for (int a = 0; a < at; a++) {
    int c = a * cfg.winPresses / (spanOf(s) + 1);
    float k = pct(A_paint_bright) * (1 + 0.15f * sinf(2 * PI * (now / 2000.0f - a / 10.0f)));
    if (presses[s] && c == newest) k += (1 - k) * unit((800 - (float)age) / 550);   // 100% for 250 ms, settling by 800
    over(ledOf(s, a), chunkHue(c), k, at - a);
  }
}
uint16_t playerHue(int s) { return anim[s ? A_vs_p2 : A_vs_p1]; }
void markers(int s, float gold, int n) {   // past HOME: the difficulty (VS: the player's colour); END and back: gold, n LEDs
  over(ledOf(s, -1), cfg.mode == MODE_VS ? playerHue(s) : LEVEL_HUE[cfg.level], pct(A_mark_start));   // on a status LED: gone
  for (int j = 0; j < n; j++) over(ledOf(s, spanOf(s) - j), GOLD, gold);
}
void pips(int s, int level, float k) {   // the difficulty: 1-4 steady LEDs at the start, then a gap
  for (int j = 0; j <= level + 1; j++) over(ledOf(s, j), LEVEL_HUE[level], j <= level ? k : 0);
}
// A press: two fronts race out both ways from the carriage, and confetti sparks light up as they pass. The fronts
// are wide enough that a 10 fps frame (fast moves) ramps an LED instead of blinking it, and each spark has an LED
// of its own, so an LED sees one front and one spark. Press 5 reaches both ends of the track.
void pop(int s, float at, unsigned long age, int n, uint16_t h, uint32_t seed) {
  float life = 450 + 150 * n, x = age / life, b = pct(A_pop_bright);
  float r = (2 + 2 * n) * pct(A_pop_size) * fmaxf(1, spanOf(s) / 10.0f), w = 3 + 200 * r / life;
  for (int i = 0; i <= n && !cfg.calm; i++) {   // confetti: one LED each, bright as the front passes, fading over 450 ms
    uint32_t q = hash(seed + i);
    float d = 1 + 2 * (i / 2) + (q & 1), t = age - life * unit(d / r);
    if (t >= 0 && t < 450) blob(s, at + (i % 2 ? d : -d), 2, q >> 16, b * (1 - t / 450), 190);
  }
  for (int d = -1; d <= 1 && x < 1; d += 2) {   // full strength for two thirds of their life, then fading
    float k = b * unit(3 * (1 - x)), c = at + d * r * x;
    blob(s, c, w, h, k, 90);   // pale: saturated red flashes are the risky kind
    blob(s, c, w / 2, h, k * 0.7f, 60, true);
  }
}

void attract(int s, unsigned long now) {   // carnival marquee. now: since the last pick or restart (draw() passes it)
  int span = spanOf(s), lv = cfg.level;
  float drift = now * anim[A_idle_speed] * slow() / 1000, base = pct(A_idle_rainbow);   // the bulbs drift toward HOME
  for (int n = (int)ceilf((drift - 1) / 4); 4 * n - drift <= span + 1; n++) {   // a bulb every 4 LEDs, 7 colours
    float lit = 0;   // a sparkle: a bulb flares to full and fades back over ~1 s (not in Calm)
    for (int e = 0; e < 2 && !cfg.calm; e++) {   // slots of 0.8 s: the last two can still be fading
      long q = now / 800 - e;
      uint32_t r = hash(q * 31 + 7);
      int pick = (int)ceilf((q * 0.8f * anim[A_idle_speed] - 1) / 4) + 1 + (int)((r >> 8) % (span / 4 + 1));
      float age = now - q * 800.0f;
      if (q >= 0 && r % 100 < anim[A_idle_twinkle] && pick == n) lit = fmaxf(lit, age < 150 ? age / 150 : 1 - (age - 150) / 1050);
    }
    blob(s, 4 * n - drift, 2, n * 9362, base + (1 - base) * lit);
    blob(s, 4 * n - drift, 2, n * 9362, lit * 0.5f, 110, true);
  }
  unsigned long dur = (600 + 30 * span) / slow(), cycle = anim[A_idle_comet_ms] > dur + 400 ? anim[A_idle_comet_ms] : dur + 400;
  float len = anim[A_idle_comet_len];   // every few s a comet runs from the finish toward the player: come play
  if (now % cycle < dur) comet(s, span + 3 - (span + 3 + len) * (now % cycle) / dur, -1, len, LEVEL_HUE[lv], 1, 40000);
  pips(s, lv, pct(A_mark_pip));
  markers(s, pct(A_mark_finish) * (0.4f + 0.6f * wave(now / (float)anim[A_mark_pulse_ms])), 1);
}

void countdown(int s, unsigned long now) {   // READY: the first third wipes in red from HOME; SET: the middle third in yellow
  int third = (spanOf(s) + 1) / 3;
  for (int j = 0; j < 2; j++) {
    float t = (float)((long)(now - goMs) + (2 - j) * (long)COUNT_STEP_MS);   // ms since this light came on
    for (int a = 0; a < third && t >= 0; a++)
      over(ledOf(s, j * third + a), anim[j ? A_count_set : A_count_ready], 0.7f, t * third * slow() / 250 - a);
  }
}
void goSurge(int s, float t) {   // GO (t ms): a thick green surge races HOME -> END, then the green drains toward the goal
  float head = t * (spanOf(s) + 8) / 500, drain = (t - 500) * (spanOf(s) + 3) / 700;
  for (int a = 0; a <= spanOf(s); a++) over(ledOf(s, a), anim[A_count_go], 0.7f, unit(head - a) * unit(a - drain));
  comet(s, head, 1, 8, anim[A_count_go], 1);
}
void runway(int s, float at, unsigned long now, bool last) {   // gold dots leave the carriage toward the goal
  float left = spanOf(s) + 1 - at;
  unsigned long period = last ? anim[A_last_pulse_ms] : (unsigned long)(1500 / slow());
  float v = last ? left * 1000 / period : 12 * slow(), step = v * period / 1000;   // LEDs a second; LEDs between dots
  for (float x = at + v * (now % period) / 1000; x <= spanOf(s) + 1; x += step)
    blob(s, x, 2, GOLD, last ? 0.45f : 0.3f * (1 - 0.5f * (x - at) / left));   // the last stretch: one dot per pulse
  for (int a = ((int)at / 3 + 1) * 3; last && a <= spanOf(s); a += 3) over(ledOf(s, a), GOLD, 0.18f);   // and runway lights, fixed on the strip
}

void gameStrip(int s, unsigned long now, bool running) {   // running: the carriage is moving (a preview fakes it)
  const Track &k = tracks[s], &o = tracks[1 - s];
  int chunk = chunkAt(k.pos, k.maxPos);
  bool last = chunk == cfg.winPresses - 1;
  float at = carriageAt(s), g = pct(A_mark_finish);
  g *= last ? 0.25f + 0.75f * wave(now / (float)anim[A_last_pulse_ms] + 0.5f) : 0.4f + 0.6f * wave(now / (float)anim[A_mark_pulse_ms]);
  uint16_t h = cfg.mode == MODE_VS ? playerHue(s) : chunkHue(chunk), lv = LEVEL_HUE[cfg.level];
  if (now >= goMs) paint(s, at, now);
  markers(s, g, last ? 3 : 2);   // the goal glows gold: its last LEDs pulse with the runway dots in the last stretch
  if (now < goMs) { countdown(s, now); return; }
  if (cfg.mode == MODE_VS && k.pos * o.maxPos > o.pos * k.maxPos)   // the leader: a gold halo round the beacon
    for (int d = -1; d <= 1; d += 2) blob(s, at + 2.5f * d, 3, GOLD, 0.3f + 0.25f * wave(now / 1200.0f));
  unsigned long idle = now - graceMs[s] + HURRY_MS, grace = LEVEL_GRACE_MS[cfg.level];
  if (gs[s] == GS_SLIDE) {   // sliding back: the difficulty colour, a tail dripping toward the start
    beacon(s, at, lv, 1);
    for (int j = 1; j <= 5 && (int)at >= j; j++)   // not past HOME: the start marker stays
      over(ledOf(s, (int)at - j), lv, 1, (1 - j / 6.0f) * (0.3f + 0.7f * wave(((int)at - j) / 4.0f - now / (float)anim[A_slide_pulse_ms])));
  } else if (cfg.level && gs[s] == GS_IDLE && k.pos > 0 && idle >= grace) {
    beacon(s, at, lv, 0.2f + 0.8f * wave((idle - grace) / (float)HURRY_MS));   // hurry: one 2 Hz pulse
  } else if (running) comet(s, at, 1, anim[A_game_len], h, pct(A_game_bright));
  else {   // waiting: "you are here", and gold dots showing the way to the goal
    runway(s, at, now, last);
    beacon(s, at, h, 0.7f + 0.3f * wave(now / 1200.0f));
  }
  if (presses[s]) pop(s, at, now - pressMs[s], presses[s] < 5 ? presses[s] : 5, chunkHue(chunkAt(fwdTarget[s] - 1, k.maxPos)), pressMs[s]);
  float t = (now - goMs) * slow();
  if (t < 1200) goSurge(s, t);
}

// The victory lap's rainbow phase in spectra after t s: 0.5 -> 1.2 spectra/s over the first two thirds
// of the show, then it slows to a drift of 0.1. Each LED sees a colour cycle at most 1.2 times a second.
float lapPhase(float t) {
  float t2 = FINALE_MS / 1500.0f, s = fminf(t, t2), r = fminf(fmaxf(t - t2, 0), 1);
  return 0.5f * s + 0.35f * s * s / t2 + 1.2f * r - 0.55f * r * r + 0.1f * fmaxf(t - t2 - 1, 0);
}
void finaleStrip(int s, unsigned long t, uint32_t seed) {   // time is stretched, never sped up: FINALE_MS >= 4000
  int f = cfg.calm ? 1 : finale, span = spanOf(s);   // Calm: only the lap, at half speed
  float sec = t / 1000.0f, ph = lapPhase(sec) * slow();
  if (t >= FINALE_MS) {   // two slow whole-strip rainbow breaths, never darker than 25%
    rainbow(s, ph, 0.25f + 0.55f * wave((t - FINALE_MS) / (float)BREATH_MS + (f == 1 ? 0.5f : 0)));
  } else if (f == 0) {   // fireworks: a rocket rises, bursts in two fronts and leaves glitter that falls and fades.
    unsigned long gap = anim[A_win_fire_ms];   // Bursts take turns on 2 lanes that do not overlap
    float rad = span / 7.0f;
    for (int rockets = 1; rockets >= 0; rockets--)   // the rockets first, the bursts over them: a rocket never dims a glitter
    for (unsigned long b = 0; b * gap <= t; b++) {
      uint32_t q = hash(seed + b);
      float peak = span * (0.45f + 0.4f * (b % 2)), rise = 150 + 9 * peak, e = t - b * (float)gap - rise;
      if ((e < 0) != rockets) continue;
      if (rockets) {   // a blue streak (too dark to count as a flash), the bang follows it
        float x = peak * (1 - e * e / (rise * rise));
        comet(s, x, 1, 3, BLUE, 0.9f, 0, 0);
        continue;
      }
      for (int a = (int)(peak - rad); a <= (int)(peak + rad); a++) {   // glitter: lights as the fronts pass, fades over
        float off = a - peak, g = (e - off * off / (rad * rad) * 350) / (900 - 250 * off / rad);   // ~0.9 s, longer on the HOME side
        if (g >= 0 && g < 1) over(ledOf(s, a), q >> 16, (0.45f + 0.55f * (hash(q + a) % 100) / 100) * (1 - g));
      }
      for (int d = -1; d <= 1; d += 2) blob(s, peak + d * rad * sqrtf(unit(e / 350)), 3, q >> 16, unit(1 - (e - 350) / 250));   // the fronts, full until they stop
      comet(s, peak, 1, 1.5f, q >> 16, 0.9f * unit(1 - e / 250));   // the bang: the rocket's head, fading
    }
  } else if (f == 1) {   // victory lap: the track a full rainbow flowing toward the goal, two runners lap it
    rainbow(s, ph, unit(sec * 2.5f));   // fades in over 0.4 s, not a full-strip jump
    float t2 = FINALE_MS / 1500.0f;   // the runners stop (fade out) when the rainbow settles
    for (int r = 0; r < 2 && sec < t2; r++)
      comet(s, fmodf(sec * 0.4f * slow() + r * 0.5f, 1) * (span + 5) - 2, 1, 5, GOLD, unit((t2 - sec) * 2));
  } else {   // confetti rain: pieces fall from the trophy glow over a soft rainbow, all at one speed so no LED gets two at once
    rainbow(s, sec * 0.1f, 0.35f * unit(sec * 2.5f));
    for (unsigned long b = 0; b * 600 <= t; b++) {
      float x = span + 1 - 10 * fmaxf(1, span / 27.0f) * (t - b * 600) / 1000;
      if (x > -1) blob(s, x, 2, hash(seed + b) >> 16, 0.9f);
    }
    blob(s, span + 1.0f, fmaxf(6, span / 4.0f), GOLD, 0.55f + 0.45f * wave(sec / 2));
  }
}

// LEDs 0-4, drawn last over whatever a show put there: dim blue idle (menu, attract, sleep, a track not in
// the game), yellow filling 1-5 through READY and SET, green playing, gold for the winner (a dim gold for
// the other track), red blinking the E-code N times, a pause, again (E0: steady). Everything else: off.
void statusLeds(int s, State st, unsigned long now, unsigned long t, bool playing) {
  memset(fb, 0, STATUS_LEDS * sizeof *fb);
  long left = (long)(goMs - now);   // ms to GO
  uint16_t h = BLUE;
  float k = 0.6f;
  int n = STATUS_LEDS;
  if (st == ST_ATTRACT || st == ST_SLEEP || st == ST_MENU || (st == ST_GAME && !playing)) k = 0.2f;
  else if (st == ST_GAME && left > 0) {
    h = anim[A_count_set];
    n = 1 + (int)(STATUS_LEDS * unit(1 - left / (2.0f * COUNT_STEP_MS)));
  } else if (st == ST_GAME) h = GREEN;
  else if (st == ST_WIN) { h = GOLD; k = s == winner - 1 ? 0.6f : 0.1f; }
  else if (st == ST_FAULT) {
    h = 0;
    unsigned long c = t % (800UL * faultCode + 1600);
    n = !faultCode || (c < 800UL * faultCode && c % 800 < 400) ? STATUS_LEDS : 0;
  } else n = 0;
  for (int i = 0; i < n; i++) over(i, h, k);
}

void push(int s, int bright) {   // scaled here with rounding: setBrightness truncates, which shows at low levels
  for (int i = 0; i < LED_COUNT; i++) {
    uint8_t c[3];
    for (int j = 0; j < 3; j++) c[j] = (uint8_t)(fminf(fb[i][j], 255) * bright / 255 + 0.5f);
    strips[s].setPixelColor(i, c[0], c[1], c[2]);
  }
  strips[s].show();
}

void draw(int s, unsigned long now) {
  memset(fb, 0, sizeof fb);
  unsigned long a = now, t = now - stateEnteredMs;
  bool running = motionOf(s);
  State st = (State)state;
  int bright = cfg.calm ? cfg.brightness / 2 : cfg.brightness, span = spanOf(s);
  float cp = carriageAt(s);
  bool playing = s < playingCount;
  switch (st) {
    case ST_BOOT: comet(s, t * (span + 12) / 700.0f - 4, 1, 10, 0, 1, 50000); break;   // a thick rainbow whoosh
    case ST_SELFTEST: case ST_SETTINGS: rainbow(s, now * 2e-5f, 0.2f); break;
    case ST_CALIBRATE:   // a scanner sweeping HOME <-> END with a short trail
      for (int n = 3; n >= 0; n--) {
        float x = fmodf((now - 70.0f * n) / 2500, 2);
        blob(s, (x < 1 ? x : 2 - x) * span, 4, anim[A_cal_hue], 1 - 0.3f * n);
      }
      break;
    case ST_MENU: {   // picking a difficulty: a bar in its colour, a quarter of the track (Easy) to all of it (Super)
      if (!pickLevel) { attract(s, a); break; }
      int len = (menuIndex + 1) * (span + 1) / 4;
      for (int j = menuIndex + 2; j < len; j++)
        over(ledOf(s, j), LEVEL_HUE[menuIndex], 0.6f * (1 + 0.2f * sinf(2 * PI * (now / 1500.0f - j / 8.0f))));
      blob(s, len - 1.5f, 3, LEVEL_HUE[menuIndex], 1);   // a brighter head at its end
      pips(s, menuIndex, pct(A_mark_pip));
      break;
    }
    case ST_ATTRACT: attract(s, a); break;
    case ST_SLEEP:   // one soft glow in the middle, blue <-> violet, breathing
      blob(s, span / 2.0f, fmaxf(4, span / 3.0f), BLUE + (int)(7000 * wave(a / 20000.0f)),
           pct(A_sleep_bright) * (0.3f + 0.7f * wave(a / (float)anim[A_sleep_breath_ms])));
      break;
    case ST_GAME: if (playing) gameStrip(s, now, running); else rainbow(s, now * 5e-5f, 0.3f); break;
    case ST_WIN:   // the winner's finale; every other strip a gentle happy rainbow (nobody "loses")
      if (s == winner - 1) finaleStrip(s, t, stateEnteredMs);
      else rainbow(s, now * 5e-5f, 0.3f);
      break;
    case ST_RESET:   // a comet rewinds to the start, clearing the painted rainbow behind it
      if (!playing) { rainbow(s, now * 5e-5f, 0.3f); break; }
      paint(s, cp, now);
      markers(s, pct(A_mark_finish) / 2, 1);
      comet(s, cp, -1, anim[A_rewind_len], now * 30, 1, 40000);
      break;
    case ST_LIGHTTEST:   // staff: the track LEDs all red, green, blue (1 s each), white, then one at a time
      if (t >= 3000) bright = 40;
      for (int i = STATUS_LEDS; i < LED_COUNT; i++)
        if (t < 4000 || i == (int)((t - 4000) / 250) + STATUS_LEDS) add(i, t < 3000 ? TEST_HUE[t / 1000] : 0, 1, t < 3000 ? 255 : 0);
      break;
    case ST_FAULT:   // the code as countable amber dots, a dark LED between each, a dark gap; the rest a slow red breath
      for (int i = 0; i < LED_COUNT; i++) {
        int d = along(s, i);
        if (d >= 0 && d <= 2 * faultCode) over(i, AMBER, d < 2 * faultCode && d % 2 == 0 ? 0.6f : 0);
        else over(i, 0, 0.05f + 0.35f * wave(now / (float)anim[A_fault_breath_ms]));
      }
      break;
    default: comet(s, cp, motionOf(s) == 2 ? -1 : 1, 3, BLUE, 0.5f);   // homing
  }
  statusLeds(s, st, now, t, playing);
  push(s, bright);
}

// A frame per strip every LED_FRAME_MS. A strip's show() switches interrupts off for ~1 ms, which would hold a step back:
// while a track moves, one strip a loop pass.
void lightsTick(unsigned long now) {
  static unsigned long last[2];
  int first = last[1] < last[0];   // the strip that has waited longest
  for (int n = 0; n < 2; n++) {
    int s = first ^ n;
    if (now - last[s] < LED_FRAME_MS) continue;
    last[s] = now;
    draw(s, now);
    if (tracks[0].running || tracks[1].running) break;
  }
}
