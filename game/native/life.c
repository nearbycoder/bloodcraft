// A phone takes the screen away whenever it likes: a call, another app, the button at its side. The game is told in time
// to save, then rests without drawing until it is in front again. None of this ever happens on a computer.
#include "gl.h"
#include <SDL3/SDL.h>
#include <stdatomic.h>
void hs_mute(int32_t on);                      // in host.c
void (*hs_buzzer)(int32_t ms, float strength); // a phone that knows better than SDL how to shake sets these
void (*hs_anew)(void);
static _Atomic int away, lost, tight, theirs; // `theirs`: another app has the speakers, as during a call
static bool SDLCALL hear(void *x, SDL_Event *e) {
  (void)x;
  switch (e->type) {
    case SDL_EVENT_WILL_ENTER_BACKGROUND: case SDL_EVENT_DID_ENTER_BACKGROUND: away = 1; break;
    case SDL_EVENT_DID_ENTER_FOREGROUND: away = 0; break;
    case SDL_EVENT_RENDER_DEVICE_RESET: lost = 1; break; // everything on the card is gone
    case SDL_EVENT_LOW_MEMORY: tight = 1; break;
    default: break;
  }
  return true;
}
void hs_life(void) {
  SDL_SetHint(SDL_HINT_ANDROID_BLOCK_ON_PAUSE, "0"); // it would stop before the game had a chance to save
  SDL_AddEventWatch(hear, NULL);
}
void hs_hush(int32_t on) { theirs = on != 0; } // from any thread
// Whether the game was sent to the back. Asked once a frame.
int32_t hs_away(void) {
  static int muted; int m = theirs; if (m != muted) hs_mute(muted = m);
  return away;
}
// Waits without drawing until the game is in front again, and says how many milliseconds that took. Nothing pressed
// before counts afterwards.
int32_t hs_rest(void) {
  uint64_t t = SDL_GetTicks(); SDL_Event e; hs_mute(1);
#if WEB
  while (away && !lost) { hw_wait_picture(); SDL_PumpEvents(); } // which another tab in front makes slow
#else
  while (away) if (SDL_WaitEventTimeout(&e, 1000) && (e.type == SDL_EVENT_QUIT || e.type == SDL_EVENT_TERMINATING)) { away = 0; e.type = SDL_EVENT_QUIT; SDL_PushEvent(&e); break; }
#endif
  SDL_ResetKeyboard(); SDL_FlushEvents(SDL_EVENT_KEY_DOWN, SDL_EVENT_FINGER_CANCELED); hs_mute(theirs);
  // All that was drawn with is gone. Starting over is the one way to get back every piece of it.
  if (lost && hs_anew) hs_anew();
  t = SDL_GetTicks() - t; return t > 1000000000 ? 1000000000 : (int32_t)t;
}
// Screens of phones change their rate as they go, and are told what the game aims for, 0 for as much as there is. A new
// window, after the app was away, has to hear it again.
void (*hs_rater)(void *window, int32_t fps);
void hs_rate(int32_t fps) {
  static void *was; static int32_t said = -1; if (!hs_rater) return;
  void *w = SDL_GetPointerProperty(SDL_GetWindowProperties(SDL_GL_GetCurrentWindow()), SDL_PROP_WINDOW_ANDROID_WINDOW_POINTER, NULL);
  if (w && (w != was || fps != said)) { was = w; said = fps; hs_rater(w, fps); }
}
int32_t hs_tight(void) { return atomic_exchange(&tight, 0); } // whether the phone asked for memory back since last time
// 2 has 6 GB or more, which in a phone means a chip to match. BLOODCRAFT_PHONE makes a computer say it is one.
int32_t hs_phone(void) { const char *e = SDL_getenv("BLOODCRAFT_PHONE"); return e ? SDL_atoi(e) : WEB ? 2 : !PHONE ? 0 : SDL_GetSystemRAM() >= 5500 ? 2 : 1; }
// What a phone says about itself, a name and a value to a line. `memory` is in megabytes, `heat` from 0 cool to 6.
int32_t (*hs_teller)(char *o, size_t n); // the lines only the system knows
// How warm the phone says it is, from 0 cool over 3 severe to 6, or -1 where nobody knows. BLOODCRAFT_HEAT says it instead.
int32_t (*hs_warmth)(void);
int32_t hs_heat(void) {
  static uint64_t next; static int32_t now = -1; uint64_t t = SDL_GetTicks(); if (t < next) return now;
  next = t + 2000; const char *e = SDL_getenv("BLOODCRAFT_HEAT"); return now = e ? SDL_atoi(e) : hs_warmth ? hs_warmth() : -1;
}
extern int ha_firsts, ha_first_ms; // in art.c
int32_t hs_facts(uint8_t *o, size_t n) {
  char *b = (char *)o; size_t at = 0; int w = 0, h = 0; SDL_Window *win = SDL_GL_GetCurrentWindow(); if (win) SDL_GetWindowSizeInPixels(win, &w, &h);
  if (n < 800) return 0;
  at += (size_t)SDL_snprintf(b, 300, "drawing %.90s, %.90s\ndensity %.2f\nroom %d MB\npainting %d kinds in %d ms\n", (const char *)glGetString(GL_RENDERER), (const char *)glGetString(GL_VERSION), win ? SDL_GetWindowDisplayScale(win) : 0.0, SDL_GetSystemRAM(), ha_firsts, ha_first_ms);
  if (hs_teller) at += (size_t)hs_teller(b + at, n - at);
  return (int32_t)at;
}
// All of that with what was found out about the drawing: what to send when something looks wrong. No names and no places are in it.
extern const char *es_notes(void);
int32_t hs_report(uint8_t *o, size_t n) {
  int32_t at = hs_facts(o, n); GLint a = 0, b = 0, c = 0; glGetIntegerv(GL_MAX_ARRAY_TEXTURE_LAYERS, &a); glGetIntegerv(GL_MAX_COLOR_ATTACHMENTS, &b); glGetIntegerv(GL_MAX_DRAW_BUFFERS, &c); int w = SDL_snprintf((char *)o + at, n - (size_t)at, "layers %d, colors at once %d of %d\n%s", a, c, b, es_notes());
  return at + w < (int32_t)n ? at + w : (int32_t)n - 1;
}
void (*hs_sharer)(const char *text); // the page a phone has for giving something to another app
int32_t hs_share(const uint8_t *d, size_t n) { if (hs_sharer && n) { char *s = SDL_strndup((const char *)d, n); if (s) hs_sharer(s); SDL_free(s); } return hs_sharer != NULL; }
void hs_buzz(float strength, int32_t ms) {
  if (hs_buzzer) { hs_buzzer(ms, strength); return; }
  static SDL_Haptic *h; static int asked;
  if (!asked) { asked = 1; if (PHONE && SDL_InitSubSystem(SDL_INIT_HAPTIC)) { int n = 0; SDL_HapticID *all = SDL_GetHaptics(&n); if (all && n) h = SDL_OpenHaptic(all[0]); SDL_free(all); if (h && !SDL_InitHapticRumble(h)) h = NULL; } }
  if (h) SDL_PlayHapticRumble(h, strength, (Uint32)ms);
}
